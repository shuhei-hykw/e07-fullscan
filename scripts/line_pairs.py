#!/usr/bin/env python3
"""Vertices from pairs of o2 lines that end at a common point.

Two lines (N = CUT_N cut) converge if their closest points lie within
XY_UM in x, y and Z_UM in depth, the angle between them is ANG_DEG or
more (either way), and
  V  both have an end within END_UM of that point along the line;
  T  one ends there and the other passes through.
Points within MERGE_UM are merged, smallest gap first.

v26: event recall of T1 / T2 vertices (match: MATCH_XY_UM, MATCH_Z_UM),
with the vertices moved SHIFT_UM in 8 directions as control, and the
share of recalled events missed by the darkness top DARK_K. Real views:
points per view from the in_tile catalogue, and the chance count after
moving the second line of every pair by SHIFT_UM. The rule fixed in the
discussion (2026-12-24) reads the V shape.

  python scripts/line_pairs.py   # -> results/line_pairs/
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
import line_prongs as lp                                      # noqa: E402
import oriented_lines as ol                                   # noqa: E402
import vertex_prongs as vp                                    # noqa: E402

OUT = vp.REPO / "results/line_pairs"
XY_UM = 3.0
Z_UM = 8.0
END_UM = 10.0
ANG_DEG = 20.0
MERGE_UM = 6.0
MATCH_XY_UM = 6.0
MATCH_Z_UM = 10.0
SHIFT_UM = 40.0
DARK_K = 256
DARK_Z_UM = 30.0
SHAPES = ("V", "T")
RECALL_GO, RECALL_STOP = 0.25, 0.10
PER_VIEW_STRONG, PER_VIEW_GO, PER_VIEW_STOP = 10, 50, 200
MISSED_MIN = 0.5
MAX_CONTROL = 1 / 3
SEED = 20261224
PROCS = 20


def pairs(a, b, shift=None):
  """Converging pairs of lines a-b as a dict of arrays: lines i < j,
  positions s, t (um) of the closest points along them, their midpoint,
  distance, and the masks V and T; shift moves line j of every pair."""
  n = np.linalg.norm(b - a, axis=1)
  u = lp.unit(a, b)
  i, j = np.triu_indices(len(a), 1)
  d = (u[i] * u[j]).sum(axis=1)
  k = np.abs(d) <= np.cos(np.radians(ANG_DEG))
  i, j, d = i[k], j[k], d[k]
  aj = a[j] + (0 if shift is None else shift)
  w, den = a[i] - aj, 1 - d ** 2
  p, q = (u[i] * w).sum(axis=1), (u[j] * w).sum(axis=1)
  s, t = (d * q - p) / den, (q - d * p) / den
  x, y = a[i] + s[:, None] * u[i], aj + t[:, None] * u[j]
  gap = np.linalg.norm(x[:, :2] - y[:, :2], axis=1)
  k = (gap <= XY_UM) & (np.abs(x[:, 2] - y[:, 2]) <= Z_UM)
  i, j, s, t, x, y, gap = (v[k] for v in (i, j, s, t, x, y, gap))

  def ends(v, length):
    return np.minimum(np.abs(v), np.abs(length - v)) <= END_UM

  ei, ej = ends(s, n[i]), ends(t, n[j])
  ini, inj = (s > 0) & (s < n[i]) & ~ei, (t > 0) & (t < n[j]) & ~ej
  return dict(i=i, j=j, s=s, t=t, mid=(x + y) / 2, gap_xy=gap,
              size=np.linalg.norm(x - y, axis=1), V=ei & ej,
              T=(ei & inj) | (ej & ini))


def convergences(a, b, shift=None):
  """{shape: merged points (um)} of lines a-b."""
  c = pairs(a, b, shift)
  return {k: c["mid"][c[k]][merge(c["mid"][c[k]], c["size"][c[k]])]
          for k in SHAPES}


def merge(m, key):
  """Rows kept after merging points within MERGE_UM, smallest key first."""
  if not len(m):
    return np.zeros(0, int)
  tree, dead, keep = cKDTree(m), np.zeros(len(m), bool), []
  for k in np.argsort(key):
    if not dead[k]:
      keep.append(k)
      dead[tree.query_ball_point(m[k], MERGE_UM)] = True
  return np.array(keep, int)


def near(q, pts, dz):
  return bool(((np.linalg.norm(pts[:, :2] - q[:2], axis=1) <=
                MATCH_XY_UM) & (np.abs(pts[:, 2] - q[2]) <= dz)).any())


def real_view(job):
  view, a, b, seed = job
  rng = np.random.default_rng(seed)
  o = rng.permutation(len(a))              # which line moves is random
  f = rng.uniform(0, 2 * np.pi)
  sh = SHIFT_UM * np.array([np.cos(f), np.sin(f), 0])
  r, c = convergences(a[o], b[o]), convergences(a[o], b[o], sh)
  return dict(view=view, n_lines=len(a), **{k: len(r[k]) for k in SHAPES},
              **{f"{k}_chance": len(c[k]) for k in SHAPES}), [
                (view, k, *p) for k in SHAPES for p in r[k]]


def real_jobs(score=False):
  """(view, line starts, line ends[, scores], seed) of the in_tile
  catalogue, um."""
  cat = pd.read_parquet(lp.RUN / "catalogue.parquet", columns=[
    "view", "x0", "y0", "s0", "x1", "y1", "s1", "chance", "in_tile",
    "score"])
  cat = cat[cat.in_tile & (cat.chance <= int(lc.CUT_N))]
  um = np.array(ol.VARIANTS["o2"].um)
  return [(v, g[["x0", "y0", "s0"]].to_numpy() * um,
           g[["x1", "y1", "s1"]].to_numpy() * um,
           *([g.score.to_numpy()] if score else []), SEED + i)
          for i, (v, g) in enumerate(cat.groupby("view"))]


def truth_rows():
  cut = json.loads(vp.CUTS.read_text())["cuts"][lc.CUT_N]
  tiers = pd.read_csv(lc.TIERS)
  phi = 2 * np.pi * np.arange(lc.N_SHIFT) / lc.N_SHIFT
  dark = {ds: vp.cc.pools(ds).query("dark_rank_view <= @DARK_K")
          for ds in vp.cc.SETS}
  rows = []
  for (ds, ev), g in tiers[tiers.tier.isin(["T1", "T2"])].groupby(
      ["dataset", "event"]):
    truth = json.loads((vp.cc.IMAGES / ds / ev / "truth.json")
                       .read_text())
    um = np.array([truth["pixel_um"], truth["pixel_um"],
                   truth["physical_dz_um"]])
    z = np.load(vp.LINES / f"{ds}_{ev}_o2.npz")
    a, b = z["seg"][0].T * um, z["seg"][1].T * um
    ok = ol.passes(z["sig"], np.linalg.norm(b - a, axis=1), cut)
    conv = convergences(a[ok], b[ok])
    w = dark[ds]
    w = w[w.event == ev][["vx_px", "vy_px", "slice"]].to_numpy() * um
    verts = {v["index"]: v for v in truth["vertices"]}
    for r in g.itertuples():
      v = verts[r.vertex]
      q = np.array([v["col"], v["row"], v["slice"]]) * um
      row = dict(dataset=ds, event=ev, vertex=r.vertex, tier=r.tier,
                 dark=near(q, w, DARK_Z_UM))
      for k in SHAPES:
        row[k], row[f"{k}_win"] = near(q, conv[k], MATCH_Z_UM), len(
          conv[k])
        for m, f in enumerate(phi):
          row[f"{k}_ctl{m}"] = near(q + SHIFT_UM * np.array(
            [np.cos(f), np.sin(f), 0]), conv[k], MATCH_Z_UM)
      rows.append(row)
  return pd.DataFrame(rows)


def verdict(rec, ctl, per_view, missed):
  if ctl > MAX_CONTROL * rec:
    return "INVALID (control too high)"
  if rec < RECALL_STOP or (rec < RECALL_GO and per_view > PER_VIEW_STOP):
    return "STOP"
  if rec >= RECALL_GO and per_view <= PER_VIEW_GO:
    return "STRONG GO" if per_view <= PER_VIEW_STRONG else "GO"
  return ("BETWEEN: go on with a second-stage ranker"
          if missed >= MISSED_MIN else "BETWEEN: stop (darkness has them)")


def main() -> int:
  OUT.mkdir(parents=True, exist_ok=True)
  t = truth_rows()
  t.to_csv(OUT / "vertices.csv", index=False)
  with ProcessPoolExecutor(PROCS) as pool:
    out = list(pool.map(real_view, real_jobs(), chunksize=8))
  r = pd.DataFrame([o[0] for o in out])
  r.to_csv(OUT / "views.csv", index=False)
  pd.DataFrame([p for o in out for p in o[1]], columns=[
    "view", "shape", "x_um", "y_um", "z_um"]).to_parquet(
      OUT / "points.parquet", index=False)
  e = t.groupby(["dataset", "event"]).max(numeric_only=True)
  lines = [f"v26: {len(e)} events, {len(t)} T1/T2 vertices; darkness top "
           f"{DARK_K} event recall {e.dark.mean():.2f}; real: {len(r)} "
           f"views, {r.n_lines.mean():.0f} in_tile lines each"]
  for k in SHAPES:
    rec = e[k].mean()
    ctl = e[[f"{k}_ctl{m}" for m in range(lc.N_SHIFT)]].to_numpy(
      float).mean()
    hit = e[e[k].astype(bool)]
    missed = 1 - hit.dark.mean() if len(hit) else 0.0
    v = t.groupby("tier")[k].mean().round(2).to_dict()
    lines.append(f"{k}: event recall {rec:.2f} (control {ctl:.2f}), "
                 f"vertices {v}, v26 points per window "
                 f"{e[f'{k}_win'].mean():.1f}; real per view "
                 f"{r[k].mean():.1f} (sd {r[k].std():.1f}), chance "
                 f"{r[f'{k}_chance'].mean():.1f}; missed by darkness "
                 f"{missed:.2f} of {len(hit)}")
    lines.append(f"   -> {verdict(rec, ctl, r[k].mean(), missed)}" +
                 (" (rule)" if k == "V" else " (secondary)"))
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
