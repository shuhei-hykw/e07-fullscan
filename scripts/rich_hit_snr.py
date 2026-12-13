#!/usr/bin/env python3
"""S/N of oriented hit statistics on twoview truth pieces.

Same truth pieces, random null and summary as image_track_snr.py (plain
mode), but the statistics come from the rich export
(scripts/export_rich.py) inside an L x W box and slices z +- DZ_SLICES:

  count     hits in the box (the "hits" kind of image_track_snr)
  nsum      sum of the occupied pixel count n
  orient    sum of n over hits whose cell orientation is within
            ANGLE_TOL_DEG of the box and whose cell elongation is at
            least ELONG_MIN (round grains count 0)
  orient_c  the same with the component orientation and elongation

  python scripts/rich_hit_snr.py DATASET_DIR [...] --events-per-set 10
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import image_track_snr as its                                 # noqa: E402
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import (                            # noqa: E402
  _ORIGIN_OFFSET, _PL_VARNAMES, _RICH_VARNAMES,
)

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results/rich_hit_snr"
RICH = REPO / "results/export_rich"
ANGLE_TOL_DEG = 15.0
ELONG_MIN = 0.5
PROCS = 10
COL = {k: i for i, k in enumerate(_PL_VARNAMES + _RICH_VARNAMES)}


def box_stats(tree, h, c, d, z, L, W):
  """(len(c), 4) count, nsum, orient, orient_c for every box."""
  r = np.hypot(L / 2, W / 2)
  n = np.stack([-d[:, 1], d[:, 0]], 1)
  box_ang = np.arctan2(d[:, 1], d[:, 0]) % np.pi
  tol = np.radians(ANGLE_TOL_DEG)
  out = np.zeros((len(c), 4))
  for i, nb in enumerate(tree.query_ball_point(c, r)):
    if not nb:
      continue
    q = h[nb]
    v = q[:, :2] - c[i]
    ok = ((np.abs(v @ d[i]) <= L / 2) & (np.abs(v @ n[i]) <= W / 2) &
          (np.abs(q[:, 2] - z[i]) <= its.DZ_SLICES))
    q = q[ok]
    w = q[:, COL["n"]]
    out[i, 0] = len(q)
    out[i, 1] = w.sum()
    for j, (a, e) in enumerate((("cell_ang", "cell_elong"),
                                ("comp_ang", "comp_elong"))):
      da = np.abs(q[:, COL[a]] - box_ang[i]) % np.pi
      da = np.minimum(da, np.pi - da)
      out[i, 2 + j] = w[(da <= tol) & (q[:, COL[e]] >= ELONG_MIN)].sum()
  return out


def run_event(job):
  ds, ev, seed = job
  truth = json.loads((ev / "truth.json").read_text())
  v0 = truth["vertices"][0]
  c0 = np.array([v0["col"], v0["row"]])
  h = np.load(RICH / f"{ds}_{ev.name}_rich.npy").astype(float)
  h[:, :3] -= _ORIGIN_OFFSET
  wlo, whi = c0 - tv.WINDOW_PX, c0 + tv.WINDOW_PX
  h = h[((h[:, :2] >= wlo) & (h[:, :2] < whi)).all(axis=1)]
  tree = cKDTree(h[:, :2])
  rng = np.random.default_rng(seed)
  lo, hi = c0 - tv.SCORE_PX, c0 + tv.SCORE_PX
  kinds = ("count", "nsum", "orient", "orient_c")
  rows = []
  for L in its.LENGTHS_PX:
    seg = its.truth_segments(truth, lo, hi, L)
    nc = rng.uniform(lo, hi, (its.N_NULL, 2))
    ang = rng.uniform(0, np.pi, its.N_NULL)
    nd = np.stack([np.cos(ang), np.sin(ang)], 1)
    nz = rng.uniform(its.DZ_SLICES, truth["n_slices"] - 1 - its.DZ_SLICES,
                     its.N_NULL)
    tc = np.array([s[0] for s in seg]).reshape(-1, 2)
    td = np.array([s[1] for s in seg]).reshape(-1, 2)
    tz = np.array([s[2] for s in seg])
    for W in its.WIDTHS_PX:
      null = box_stats(tree, h, nc, nd, nz, L, W)
      val = box_stats(tree, h, tc, td, tz, L, W)
      for k, kind in enumerate(kinds):
        med = np.median(null[:, k])
        sig = its.MAD_TO_SIGMA * np.median(np.abs(null[:, k] - med))
        if sig <= 0:
          sig = null[:, k].std() or 1.0
        for v, s in zip((val[:, k] - med) / sig, seg):
          rows.append({"dataset": ds, "event": ev.name, "kind": kind,
                       "L": L, "W": W, "truth": True, "name": s[3],
                       "snr": v})
        for v in (null[:, k] - med) / sig:
          rows.append({"dataset": ds, "event": ev.name, "kind": kind,
                       "L": L, "W": W, "truth": False, "name": "",
                       "snr": v})
  print(f"{ds}/{ev.name}: done", flush=True)
  return rows


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--events-per-set", type=int, default=10)
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  args.out.mkdir(parents=True, exist_ok=True)
  jobs = []
  for d in args.datasets:
    evs = sorted(e for e in d.glob("ev*") if e.is_dir())
    jobs += [(d.name, e, its.SEED + i) for i, e in
             enumerate(evs[:args.events_per_set])]
  with ProcessPoolExecutor(PROCS) as pool:
    rows = [r for o in pool.map(run_event, jobs) for r in o]
  d = pd.DataFrame(rows)
  d.to_csv(args.out / "segments.csv", index=False)
  text = (f"{len(jobs)} events; angle tol {ANGLE_TOL_DEG} deg, "
          f"elongation >= {ELONG_MIN}\n") + its.summary(d)
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
