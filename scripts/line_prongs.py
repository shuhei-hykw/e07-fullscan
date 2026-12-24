#!/usr/bin/env python3
"""Prongs at the end of an o2 line: v26 truth against real line ends.

Factor 2 of the line-seeded search (factor 1: line_coverage.py). From a
line end the centre moves along the line (+-ALONG_UM) and in depth
(+-2 slices). Oriented hits at 4-25 um pointing at the centre seed rays
at least OFF_DEG from the line (both ways); the score is the largest
share of the radial bins filled in one tube, ties broken by the hits in
it. Tubes: wide (primary) and thin.

Positives: v26 T1 / T2 vertices covered by a line, scored at the end of
the nearest covering line (at the foot if the line passes through).
Negatives: both ends of random in_tile catalogue lines of real views;
as a second set, line ends of the synthetic windows more than FAR_UM
from every truth vertex.

  python scripts/line_prongs.py   # -> results/line_prongs/
  python scripts/line_prongs.py --control   # ideal prongs only
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import line_coverage as lc                                    # noqa: E402
import oriented_lines as ol                                   # noqa: E402
import vertex_prongs as vp                                    # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402

RUN = vp.REPO / "results/fullscan_oriented"
OUT = vp.REPO / "results/line_prongs"
TUBES = {"wide": (2.0, 8.0, 30.0), "thin": (1.2, 4.0, 15.0)}
ALONG_UM = np.arange(-10.0, 10.1, 2.5)
OFF_DEG = 20.0
N_BIN = int(np.ceil((vp.RMAX_UM - vp.R0_UM) / vp.BIN_UM))
TIE = 1e-3               # weight of one hit, below one bin's share
TIE_MAX = 100
N_VIEWS = 40
N_LINES = 250
N_SYN = 60               # synthetic line ends per event
FAR_UM = 40.0
TAILS = (1e-1, 1e-2, 2e-3)
RULE = {1e-2: 0.30, 2e-3: 0.15}
STOP = 0.10
TOP_KS = (2, 16, 256)
N_TOTAL_VIEWS = 2025
N_CONTROL = 200
IDEAL_STEP_UM = 1.5        # spacing of the ideal hits
SEED = 20261224
PROCS = 20


def ray_score(q, u_line, pts, ax, tube):
  """Best ray of one centre: filled share + TIE * hits."""
  xy, zt, ang = tube
  d = pts - q
  r = np.linalg.norm(d, axis=1)
  rho = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
  ok = ((r >= vp.R0_UM) & (r <= vp.RMAX_UM) &
        (np.abs((d[:, :2] * ax).sum(axis=1)) >=
         np.cos(np.radians(ang)) * rho))
  d, r = d[ok], r[ok]
  if not len(d):
    return 0.0
  u = d / r[:, None]
  u = u[np.abs(u @ u_line) <= np.cos(np.radians(OFF_DEG))]
  if not len(u):
    return 0.0
  t = u @ d.T
  px = d[None, :, 0] - t * u[:, None, 0]
  py = d[None, :, 1] - t * u[:, None, 1]
  pz = d[None, :, 2] - t * u[:, None, 2]
  inside = ((px * px + py * py <= xy * xy) & (np.abs(pz) <= zt) &
            (t >= vp.R0_UM))
  ri, pi = np.nonzero(inside)
  occ = np.zeros((len(u), N_BIN), bool)
  occ[ri, np.clip(((t[ri, pi] - vp.R0_UM) / vp.BIN_UM).astype(int), 0,
                  N_BIN - 1)] = True
  n = np.minimum(inside.sum(axis=1), TIE_MAX)
  return float((occ.mean(axis=1) + TIE * n).max())


def score_end(e, u_line, pts, tree, ax, dz):
  reach = vp.RMAX_UM + ALONG_UM.max() + max(vp.JIT_SLICES) * dz
  k = tree.query_ball_point(e, reach)
  p, a = pts[k], ax[k]
  grid = [e + s * u_line + np.array([0, 0, j * dz])
          for s in ALONG_UM for j in vp.JIT_SLICES]
  return {name: max((ray_score(q, u_line, p, a, t) for q in grid))
          for name, t in TUBES.items()} if len(p) else dict.fromkeys(
            TUBES, 0.0)


def field(x, um):
  """Collapsed oriented points (um), their axes and the tree."""
  x, _ = vp.collapse(x)
  pts = x[:, :3] * um
  h = np.arctan2(x[:, 4], x[:, 3]) / 2
  return pts, np.c_[np.cos(h), np.sin(h)], cKDTree(pts)


def unit(a, b):
  d = b - a
  return d / np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-9)


def real_view(job):
  view, g = job
  h = np.load(RUN / "views" / f"{view}_rich.npy").astype(float)
  h[:, :3] -= _ORIGIN_OFFSET
  h = h[h[:, ol.COL["cell_elong"]] >= ol.ELONG_MIN]
  a2 = 2.0 * h[:, ol.COL["cell_ang"]]
  um = np.array(ol.VARIANTS["o2"].um)
  pts, ax, tree = field(np.c_[h[:, :3], np.cos(a2), np.sin(a2)], um)
  a = g[["x0", "y0", "s0"]].to_numpy() * um
  b = g[["x1", "y1", "s1"]].to_numpy() * um
  u = unit(a, b)
  return [dict(pool="real", dataset=view, event="", length=n,
               **score_end(e, v, pts, tree, ax, um[2]))
          for i, n in enumerate(g.len_um) for e, v in (
            (a[i], u[i]), (b[i], u[i]))]


def truth_event(job):
  ds, ev, g, cut, seed = job
  truth = json.loads((vp.cc.IMAGES / ds / ev / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  pts, ax, tree = field(vp.ol.oriented_hits(ds, ev, c), um)
  z = np.load(vp.LINES / f"{ds}_{ev}_o2.npz")
  a, b = z["seg"][0].T * um, z["seg"][1].T * um
  n = np.linalg.norm(b - a, axis=1)
  ok = ol.passes(z["sig"], n, cut)
  a, b, n = a[ok], b[ok], n[ok]
  u = unit(a, b)
  verts = {v["index"]: np.array([v["col"], v["row"], v["slice"]]) * um
           for v in truth["vertices"]}
  rows = []
  for r in g.itertuples():
    q = verts[r.vertex]
    cov = [i for i in range(len(a))
           if lc.touch(q, a[i:i + 1], b[i:i + 1])[0]]
    row = dict(pool="truth", dataset=ds, event=ev, vertex=r.vertex,
               tier=r.tier, covered=bool(cov), wide=0.0, thin=0.0)
    if cov:
      s = ((q - a[cov]) * u[cov]).sum(axis=1)
      perp = np.linalg.norm(q - a[cov] - s[:, None] * u[cov], axis=1)
      k = int(np.argmin(perp))
      i, s = cov[k], s[k]
      end = lc.touch(q, a[i:i + 1], b[i:i + 1])[1]
      e = (a[i] if s < n[i] / 2 else b[i]) if end else a[i] + s * u[i]
      row.update(end=end, length=n[i],
                 **score_end(e, u[i], pts, tree, ax, um[2]))
    rows.append(row)
  ends = np.concatenate([a, b])
  far = (np.linalg.norm(ends[:, None] - np.array(list(verts.values())),
                        axis=2).min(axis=1) > FAR_UM)
  far &= (np.abs(ends[:, :2] / um[:2] - c) < vp.tv.SCORE_PX).all(axis=1)
  k = np.flatnonzero(far)
  rng = np.random.default_rng(seed)
  for i in rng.choice(k, min(N_SYN, len(k)), replace=False):
    rows.append(dict(pool="syn", dataset=ds, event=ev,
                     length=n[i % len(a)], **score_end(
                       ends[i], u[i % len(a)], pts, tree, ax, um[2])))
  return rows


def control():
  """Code check on an empty field: one ideal prong OFF_DEG or more from
  the line must fill every bin, across-pointing hits none."""
  rng = np.random.default_rng(SEED)
  um = np.array(ol.VARIANTS["o2"].um)
  e, rows = np.zeros(3), []
  r = np.arange(vp.R0_UM, vp.RMAX_UM, IDEAL_STEP_UM)
  while len(rows) < N_CONTROL:
    u = unit(np.zeros((2, 3)), rng.normal(size=(2, 3)) * [1, 1, 0.3])
    if abs(u[0] @ u[1]) > np.cos(np.radians(OFF_DEG + 5)):
      continue
    pts = r[:, None] * u[1]
    ax = np.tile(unit(np.zeros(2), u[1, :2]), (len(r), 1))
    tree = cKDTree(pts)
    good = score_end(e, u[0], pts, tree, ax, um[2])
    bad = score_end(e, u[0], pts, tree, ax[:, ::-1] * [-1, 1], um[2])
    rows.append([good[k] for k in TUBES] + [bad[k] for k in TUBES])
  m = np.array(rows)
  text = f"{len(m)} ideal prongs, tubes {list(TUBES)}: score mean "
  text += f"{m[:, :2].mean(0).round(2)}, min {m[:, :2].min(0).round(2)}; "
  text += f"crosswise mean {m[:, 2:].mean(0).round(2)}\n"
  print(text, end="")
  (OUT / "control.txt").write_text(text)


def main() -> int:
  OUT.mkdir(parents=True, exist_ok=True)
  if "--control" in sys.argv[1:]:
    control()
    return 0
  rng = np.random.default_rng(SEED)
  cat = pd.read_parquet(RUN / "catalogue.parquet", columns=[
    "view", "x0", "y0", "s0", "x1", "y1", "s1", "len_um", "chance",
    "in_tile"])
  cat = cat[cat.in_tile & (cat.chance <= int(lc.CUT_N))]
  per_view = 2 * len(cat) / N_TOTAL_VIEWS
  views = rng.choice(np.sort(cat.view.unique()), N_VIEWS, replace=False)
  real = [(v, cat[cat.view == v].sample(N_LINES, random_state=SEED))
          for v in views]
  cut = json.loads(vp.CUTS.read_text())["cuts"][lc.CUT_N]
  syn = [(ds, ev, g, cut, SEED + i) for i, ((ds, ev), g) in enumerate(
    pd.read_csv(lc.TIERS).groupby(["dataset", "event"]))]
  with ProcessPoolExecutor(PROCS) as pool:
    f1, f2 = pool.map(real_view, real), pool.map(truth_event, syn)
    d = pd.DataFrame([r for f in (f1, f2) for o in f for r in o])
  d.to_parquet(OUT / "ends.parquet", index=False)
  t = d[(d.pool == "truth") & d.tier.isin(["T1", "T2"])]
  p = t[t.covered.astype(bool)]
  lines = [f"real ends {(d.pool == 'real').sum()}, synthetic far ends "
           f"{(d.pool == 'syn').sum()}, T1+T2 vertices {len(t)}, covered "
           f"{len(p)}; real in_tile ends per view {per_view:.0f}"]
  for tube in TUBES:
    lines.append(f"\n{tube}: mean score truth {p[tube].mean():.2f}, real "
                 f"{d[d.pool == 'real'][tube].mean():.2f}, synthetic far "
                 f"{d[d.pool == 'syn'][tube].mean():.2f}")
    for ref in ("real", "syn"):
      neg = d[d.pool == ref][tube].to_numpy()
      for name, s in (("T1+T2", p), ("T1", p[p.tier == "T1"]),
                      ("T2", p[p.tier == "T2"]),
                      ("ends only", p[p.end.astype(bool)])):
        v = [(s[tube] > np.quantile(neg, 1 - x)).mean() for x in TAILS]
        lines.append(f"  over {ref:4s} tails {TAILS}: {name:9s} n "
                     f"{len(s):3d}  " + "  ".join(f"{y:.2f}" for y in v))
        if ref == "real" and name == "T1+T2" and tube == "wide":
          got = dict(zip(TAILS, v))
    neg = d[d.pool == "real"][tube].to_numpy()
    top = t.groupby(["dataset", "event"])[tube].max()
    r = [(top > np.quantile(neg, max(1 - k / per_view, 0))).mean()
         for k in TOP_KS]
    lines.append("  event recall " + "  ".join(
      f"K{k} {y:.2f}" for k, y in zip(TOP_KS, r)) + f"  (n {len(top)})")
  verdict = ("STOP" if got[1e-2] < STOP else
             "GO" if all(got[k] >= x for k, x in RULE.items()) else
             "BETWEEN")
  lines.append(f"\nrule (wide, real ends, covered T1+T2): {verdict}")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
