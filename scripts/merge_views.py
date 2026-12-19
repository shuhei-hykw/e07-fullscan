#!/usr/bin/env python3
"""Merge lines found twice in overlapping views into one catalogue.

Views are 2048 px wide on a ~988 px stage step, so most of the plate is
seen by two to four views and o2 finds the same segment in each.
Two lines of neighbouring views are duplicates when at least
DUP_SHARE of the samples (every SAMPLE_UM along the line) of either of
them that lie inside the other view are within R_UM in xy and
DZ_TOL_UM in depth (after the pair's median depth offset) of a sample of
the other, at an angle under ANG_DEG. A line is dropped when it is
covered so by a line whose midpoint is farther from its own image
border (no transitive clusters: a long line in one view and its pieces
in the next do not chain into one).

Catalogue rules (discussion 2026-12-19):
- representatives whose midpoint is under EXCLUDE_PX from their own
  border are left out (border artefacts; the source files are kept);
- border_only: the representative's midpoint is under CENTRAL_PX from
  its border while some view sees that place at >= CENTRAL_PX and has
  no line covering it -- flagged, not dropped;
- in_tile: the midpoint lies in the tile of its own view (no
  neighbour stage closer), i.e. the place is seen most centrally there.
  The in_tile rows are the one-view-per-place catalogue; the other kept
  rows are lines a central view did not reproduce;
- this removes duplicates only. Fragments of one long track cut at view
  borders are not linked: rows count segments, not tracks.

A coverage grid (COVER_UM cells) records, per plate cell, the best
distance from a view border at which some view sees it, to serve as the
denominator at the plate rim.

Reads results/fullscan_oriented/{lines.parquet,views/*_lines.npz}.
Writes (--out, default the run) {dups.parquet,catalogue.parquet,
coverage.npz,catalogue.txt}.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import segment_repro as sr                                    # noqa: E402

RUN = REPO / "results/fullscan_oriented"
PROCS = 20
SAMPLE_UM = 2.0
R_UM = 2.5               # ~5 px; view residuals are <= 1.5 px
DZ_TOL_UM = 6.0          # about 2 sd of the pair depth scatter
DZ_PAIR_MAX_UM = 40.0    # first pass, before the pair offset
ANG_DEG = 10.0
DUP_SHARE = 0.5
WEAK_SHARE = 0.2         # kept for the double-count check only
IN_PX = 30               # samples this far inside the other view
MIN_IN = 3               # samples inside the other view to be tested
EXCLUDE_PX = 100
CENTRAL_PX = 300
COVER_UM = 50.0
CHECK_N = "10"           # cut of the null check
LONG_UM = 20.0           # long / short line cuts, as oriented_lines
Z_UM_PER_SLICE = 4.0     # seedfollow Config.um[2] of o2
K_NEAR = 4


def _key(stem):
  s = stem.split("_")
  return int(s[2][2:]), int(s[3][2:])


def _edge(px):
  """Distance (px) of points to the nearest image border."""
  return np.minimum(px.min(axis=1), (sr.IMAGE_PX - 1 - px).min(axis=1))


def _plate(t, stage_z):
  """Plate end points (n, 2, 3) in um; z from the view's stage z."""
  sl = np.arange(len(stage_z))
  z0 = np.interp(t.s0.to_numpy(), sl, stage_z)
  z1 = np.interp(t.s1.to_numpy(), sl, stage_z)
  return np.stack([np.c_[t.ux0, t.uy0, z0], np.c_[t.ux1, t.uy1, z1]], 1)


def _samples(ends):
  """Points every SAMPLE_UM along each line: (points, line index)."""
  d = ends[:, 1] - ends[:, 0]
  n = np.maximum(np.ceil(np.hypot(d[:, 0], d[:, 1]) / SAMPLE_UM), 1)
  n = n.astype(int) + 1
  idx = np.repeat(np.arange(len(ends)), n)
  f = np.concatenate([np.linspace(0, 1, k) for k in n])
  return ends[idx, 0] + f[:, None] * d[idx], idx


def _pair(a, b):
  """Duplicate pairs (global ids) between views a and b."""
  from scipy.spatial import cKDTree
  (ga, ea, sa, ua), (gb, eb, sb, ub) = a, b
  pa, ia = _samples(ea)
  pb, ib = _samples(eb)
  ina = _edge(sr.to_px(pa[:, :2], sb)) >= IN_PX
  inb = _edge(sr.to_px(pb[:, :2], sa)) >= IN_PX
  if ina.sum() == 0 or inb.sum() == 0:
    return np.empty((0, 3))
  tb = cKDTree(pb[:, :2])
  d, j = tb.query(pa[:, :2], k=K_NEAR, distance_upper_bound=R_UM)
  ok = (j < tb.n) & ina[:, None]
  jj = np.where(ok, j, 0)
  cos = np.abs((ua[ia][:, None, :] * ub[ib[jj]]).sum(-1))
  ok &= cos >= np.cos(np.radians(ANG_DEG))
  dz = pb[jj, 2] - pa[:, None, 2]
  ok &= np.abs(dz) <= DZ_PAIR_MAX_UM
  if not ok.any():
    return np.empty((0, 3))
  dz0 = np.median(dz[ok])
  ok &= np.abs(dz - dz0) <= DZ_TOL_UM
  r, c = np.nonzero(ok)
  hit = pd.DataFrame(dict(sa=r, a=ia[r], b=ib[jj[r, c]]))
  # share of A's inside samples near B's line, and the same from B's side
  na = np.bincount(ia[ina], minlength=len(ea))
  nb = np.bincount(ib[inb], minlength=len(eb))
  cnt_a = hit.drop_duplicates(["sa", "b"]).groupby(["a", "b"]).size()
  # B samples matched: reverse query restricted to candidate pairs
  ta = cKDTree(pa[:, :2])
  d2, j2 = ta.query(pb[:, :2], k=K_NEAR, distance_upper_bound=R_UM)
  ok2 = (j2 < ta.n) & inb[:, None]
  jj2 = np.where(ok2, j2, 0)
  cos2 = np.abs((ub[ib][:, None, :] * ua[ia[jj2]]).sum(-1))
  ok2 &= cos2 >= np.cos(np.radians(ANG_DEG))
  ok2 &= np.abs(pb[:, None, 2] - pa[jj2, 2] - dz0) <= DZ_TOL_UM
  r2, c2 = np.nonzero(ok2)
  hit2 = pd.DataFrame(dict(sb=r2, a=ia[jj2[r2, c2]], b=ib[r2]))
  cnt_b = hit2.drop_duplicates(["sb", "a"]).groupby(["a", "b"]).size()
  c = pd.concat([cnt_a.rename("ca"), cnt_b.rename("cb")], axis=1)
  c = c.fillna(0).reset_index()
  sha = c.ca / np.maximum(na[c.a], 1)
  shb = c.cb / np.maximum(nb[c.b], 1)
  da = (sha >= WEAK_SHARE) & (na[c.a] >= MIN_IN)    # a covered by b
  db = (shb >= WEAK_SHARE) & (nb[c.b] >= MIN_IN)    # b covered by a
  return np.r_[np.c_[ga[c.a[da]], gb[c.b[da]], sha[da]],
               np.c_[gb[c.b[db]], ga[c.a[db]], shb[db]]]


def _view_data(t, stage):
  ends = _plate(t, stage[1])
  d = ends[:, 1] - ends[:, 0]
  u = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
  u[:, 2] = 0                       # orientation test in xy only
  u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9)
  return t.gid.to_numpy(), ends, stage[0], u


def view_job(job):
  """Duplicate pairs of one view with its right/upper neighbours."""
  a_stem, a_t, nbrs, stages = job
  a = _view_data(a_t, stages[a_stem])
  out = [np.empty((0, 3))]
  for b_stem, b_t in nbrs:
    out.append(_pair(a, _view_data(b_t, stages[b_stem])))
  return np.concatenate(out)


def coverage(stages, pos):
  """Best border distance (px) at which some view sees each cell."""
  xy = np.array([s[0] for s in stages.values()])
  half = sr.IMAGE_PX / 2 * sr.UM_PER_PX
  lo, hi = xy.min(0) - half, xy.max(0) + half
  gx = np.arange(lo[0], hi[0], COVER_UM) + COVER_UM / 2
  gy = np.arange(lo[1], hi[1], COVER_UM) + COVER_UM / 2
  g = np.stack(np.meshgrid(gx, gy), -1).reshape(-1, 2)
  best = np.full(len(g), -np.inf)
  for s in stages.values():
    best = np.maximum(best, _edge(sr.to_px(g, s[0])))
  return gx, gy, best.reshape(len(gy), len(gx))


def best_edge(mid, stages, views_near):
  """Best border distance (px) of a plate point over the given views."""
  e = np.full(len(mid), -np.inf)
  for v in views_near:
    e = np.maximum(e, _edge(sr.to_px(mid, stages[v][0])))
  return e


def in_tile(mid, views, stages, near):
  """Midpoint in its own view's tile: no neighbour stage is closer."""
  out = np.zeros(len(mid), bool)
  for v in np.unique(views):
    sel = np.flatnonzero(views == v)
    d = np.stack([np.linalg.norm(mid[sel] - stages[b][0], axis=1)
                  for b in near[v]], 1)
    out[sel] = np.array(near[v])[d.argmin(axis=1)] == v
  return out


def tile_checks(t, cat, weak, share, stages, near):
  """Double counts and losses of the in_tile catalogue; null lines in
  the same tiles."""
  import json
  n = t.gid.max() + 1
  kept_tile = np.zeros(n, bool)
  kept_tile[cat.gid[cat.in_tile]] = True
  both = kept_tile[weak[:, 0]] & kept_tile[weak[:, 1]]
  dbl = np.unique(weak[both, 0])
  n_tile = kept_tile.sum()
  any_tile = t.in_tile & (t.mid_edge_px >= EXCLUDE_PX)
  lost = any_tile & t.dropped & ~kept_tile[t.gid]
  text = (f"  in_tile check: {n_tile} kept; linked (share >= "
          f"{WEAK_SHARE}) to another kept in_tile line {len(dbl)} "
          f"({len(dbl) / n_tile:.4f}); in-tile lines dropped for a line "
          f"outside its tile {lost.sum()} ({lost.sum() / any_tile.sum():.4f}"
          f")\n")
  cuts = json.loads((RUN / "cuts.json").read_text())["cuts"]
  um = np.array([sr.UM_PER_PX, sr.UM_PER_PX, Z_UM_PER_SLICE])
  cnt = {k: np.zeros(2) for k in ("real", "null")}
  for v in stages:
    z = np.load(RUN / "views" / f"{v}_lines.npz")
    for k in cnt:
      seg, sig = z[f"{k}_seg"], z[f"{k}_sig"]
      ln = np.linalg.norm((seg[1] - seg[0]).T * um, axis=1)
      cut = cuts[CHECK_N]
      ok = np.where(ln >= LONG_UM, sig >= cut[0], sig >= cut[1])
      mpx = ((seg[0, :2] + seg[1, :2]) / 2).T[ok]
      mid = stages[v][0] + (mpx - sr.CENTRE_PX) @ sr.PX_TO_UM.T
      tile = in_tile(mid, np.full(len(mid), v), stages, near)
      tile &= _edge(mpx) >= EXCLUDE_PX
      lng = ln[ok][tile] >= LONG_UM
      cnt[k] += [lng.sum(), (~lng).sum()]
  r, nl = cnt["real"], cnt["null"]
  text += (f"  N{CHECK_N} lines with the midpoint in the own tile (before "
           f"merging): real long {r[0]:.0f}, short {r[1]:.0f}; null long "
           f"{nl[0]:.0f}, short {nl[1]:.0f}; chance share long "
           f"{nl[0] / r[0]:.3f}, short {nl[1] / r[1]:.3f}\n")
  return text


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--procs", type=int, default=PROCS)
  ap.add_argument("--pick", nargs="*", type=int,
                  help="view indices VY*45+VX only (test)")
  ap.add_argument("--out", type=Path, default=RUN)
  args = ap.parse_args()
  args.out.mkdir(parents=True, exist_ok=True)
  t = pd.read_parquet(RUN / "lines.parquet", columns=[
      "view", "seg", "x0", "y0", "s0", "x1", "y1", "s1", "ux0", "uy0",
      "ux1", "uy1", "len_um", "score", "chance", "n_points", "dip_deg",
      "edge_px"])
  t["gid"] = np.arange(len(t))
  stems = sorted(t.view.unique())
  at = {_key(v): v for v in stems}
  if args.pick:
    keep = set()
    for i in args.pick:
      vx, vy = i % 45, i // 45
      keep |= {at[vx + dx, vy + dy] for dx in (-1, 0, 1)
               for dy in (-1, 0, 1) if (vx + dx, vy + dy) in at}
    stems = sorted(keep)
    at = {_key(v): v for v in stems}
    t = t[t.view.isin(keep)]
  stages = {}
  for v in stems:
    z = np.load(RUN / "views" / f"{v}_lines.npz")
    stages[v] = (z["stage_xy_um"], z["stage_z_um"])
  by = dict(tuple(t.groupby("view")))
  jobs = []
  for v in stems:
    x, y = _key(v)
    nb = [at[x + i, y + j] for i, j in ((1, -1), (1, 0), (1, 1), (0, 1))
          if (x + i, y + j) in at]
    jobs.append((v, by[v], [(b, by[b]) for b in nb],
                 {k: stages[k] for k in [v] + nb}))
  with ProcessPoolExecutor(args.procs) as pool:
    allp = np.concatenate(list(pool.map(view_job, jobs, chunksize=4)))
  np.savez_compressed(args.out / "pairs.npz", covered=allp[:, 0],
                      by=allp[:, 1], share=allp[:, 2])
  weak = allp[:, :2].astype(int)
  pairs = weak[allp[:, 2] >= DUP_SHARE]
  mid_px = np.c_[(t.x0 + t.x1) / 2, (t.y0 + t.y1) / 2]
  t["mid_edge_px"] = _edge(mid_px)
  n = t.gid.max() + 1
  edge = np.full(n, -np.inf)
  edge[t.gid] = t.mid_edge_px
  chance = np.zeros(n, int)
  chance[t.gid] = t.chance
  # covered (pairs[:, 0]) by a more central line (pairs[:, 1]) -> drop
  cov_by = pairs[edge[pairs[:, 1]] > edge[pairs[:, 0]]]
  drop = np.zeros(n, bool)
  drop[cov_by[:, 0]] = True
  deg = np.bincount(pairs.ravel(), minlength=n)
  best = chance.copy()
  np.minimum.at(best, cov_by[:, 1], chance[cov_by[:, 0]])
  t["dropped"] = drop[t.gid]
  t["n_dup"] = deg[t.gid]
  t["best_chance"] = best[t.gid]
  near = {}
  for v in stems:
    x, y = _key(v)
    near[v] = [at[x + i, y + j] for i in (-1, 0, 1) for j in (-1, 0, 1)
               if (x + i, y + j) in at]
  t["in_tile"] = in_tile(np.c_[(t.ux0 + t.ux1) / 2, (t.uy0 + t.uy1) / 2],
                         t.view.to_numpy(), stages, near)
  rep = t[~t.dropped].copy()
  mid = np.c_[(rep.ux0 + rep.ux1) / 2, (rep.uy0 + rep.uy1) / 2]
  rep["best_edge_px"] = np.nan
  for v, idx in rep.groupby("view").groups.items():
    sel = rep.index.get_indexer(idx)
    rep.iloc[sel, rep.columns.get_loc("best_edge_px")] = best_edge(
        mid[sel], stages, near[v])
  rep["border_only"] = ((rep.mid_edge_px < CENTRAL_PX) &
                        (rep.best_edge_px >= CENTRAL_PX))
  rep["excluded"] = rep.mid_edge_px < EXCLUDE_PX
  t[["view", "seg", "gid", "dropped", "n_dup", "mid_edge_px",
     "in_tile"]].to_parquet(
      args.out / "dups.parquet", index=False)
  cat = rep[~rep.excluded].drop(columns=["excluded"])
  cat.to_parquet(args.out / "catalogue.parquet", index=False)
  gx, gy, cov = coverage(stages, None)
  np.savez_compressed(args.out / "coverage.npz", gx=gx, gy=gy, best_px=cov)
  text = (f"{len(t)} lines, {len(pairs)} covered pairs, dropped "
          f"{t.dropped.sum()}, kept {len(rep)}; excluded "
          f"(< {EXCLUDE_PX} px) {rep.excluded.sum()};"
          f" catalogue {len(cat)}, in own tile {cat.in_tile.sum()}\n")
  for n_ in (100, 30, 10):
    c = cat[cat.best_chance <= n_]
    lng = c[c.len_um >= 20]
    text += (f"  N{n_}: {len(c)} segments, long {len(lng)}, in own "
             f"tile {c.in_tile.sum()} (long {lng.in_tile.sum()}), "
             f"border_only {c.border_only.mean():.3f}\n")
  size = rep.n_dup.clip(upper=4).value_counts(normalize=True)
  text += ("  kept lines by duplicate links (4 = 4+): "
           f"{size.sort_index().round(3).to_dict()}\n")
  text += (f"  coverage cells seen at >= {CENTRAL_PX} px: "
           f"{(cov >= CENTRAL_PX).mean():.3f}\n")
  text += tile_checks(t, cat, weak, allp[:, 2], stages, near)
  print(text, end="")
  (args.out / "catalogue.txt").write_text(text)
  return 0


if __name__ == "__main__":
  sys.exit(main())
