#!/usr/bin/env python3
"""Orientation-gated seed-follow lines, calibrated on a rotation null.

Per twoview event, the rich export (scripts/export_rich.py) of the
twoview_recall.py window is cut to the elongated cells (cell elongation
>= ELONG_MIN, i.e. oriented points) and seedfollow runs with the
orientation gate (Config.ang_tol_deg) for every VARIANTS entry. The
same runs on a null where every TILE_UM tile is rotated by a random
angle about its centre, the cell orientations rotated with it.

Score cuts are set so that the null keeps at most N lines >= MIN_LEN_UM
per window (N in CHANCE_PER_WINDOW); at each cut the per-track metrics
of twoview_recall.score_tracks (x, y angle only) are written, with the
plain sf lines of results/twoview_recall_lines at the rotate-null cuts
of SF_CUTS for comparison.

  python scripts/oriented_lines.py DATASET_DIR [...] --events-per-set 10
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import (                            # noqa: E402
  _ORIGIN_OFFSET, _PL_VARNAMES, _RICH_VARNAMES,
)
from module.seedfollow import Config, Finder                  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
RICH = REPO / "results/export_rich"
LINES = REPO / "results/twoview_recall_lines"
OUT = REPO / "results/oriented_lines"
COL = {k: i for i, k in enumerate(_PL_VARNAMES + _RICH_VARNAMES)}
ELONG_MIN = 0.5
TILE_UM = 15.0
MIN_LEN_UM = 20.0
ANG_TOL_DEG = 15.0
VARIANTS = {"o2": Config(ang_tol_deg=ANG_TOL_DEG),
            "o3": Config(ang_tol_deg=ANG_TOL_DEG, w_xy_um=3.0)}
CHANCE_PER_WINDOW = (100, 30, 10, 3, 1)
# plain sf cuts from the rotate null (results/line_null_rot, 10 events)
SF_CUTS = {100: 8.22, 30: 13.05, 10: 17.4, 3: 23.64, 1: 28.0}
SEED = 20261213
PROCS = 10


def oriented_hits(ds, ev, c):
  """0-based x, y, slice, cos 2a, sin 2a of the elongated cells in the
  window around c (0-based)."""
  h = np.load(RICH / f"{ds}_{ev}_rich.npy").astype(float)
  h[:, :3] -= _ORIGIN_OFFSET
  lo = np.maximum(c - tv.WINDOW_PX, 0.0)
  h = h[((h[:, :2] >= lo) & (h[:, :2] < c + tv.WINDOW_PX)).all(axis=1)]
  h = h[h[:, COL["cell_elong"]] >= ELONG_MIN]
  a = 2.0 * h[:, COL["cell_ang"]]
  return np.c_[h[:, :3], np.cos(a), np.sin(a)]


def rotate_tiles(x, rng, um):
  """Rotate positions and orientations of every TILE_UM tile."""
  t = TILE_UM / um[0]
  key = np.floor(x[:, :2] / t).astype(np.int64)
  _, inv = np.unique(key, axis=0, return_inverse=True)
  ang = rng.uniform(0, 2 * np.pi, inv.max() + 1)[inv]
  ctr = (key + 0.5) * t
  v = x[:, :2] - ctr
  y = x.copy()
  y[:, 0] = ctr[:, 0] + v[:, 0] * np.cos(ang) - v[:, 1] * np.sin(ang)
  y[:, 1] = ctr[:, 1] + v[:, 0] * np.sin(ang) + v[:, 1] * np.cos(ang)
  a2 = np.arctan2(x[:, 4], x[:, 3]) + 2.0 * ang
  y[:, 3], y[:, 4] = np.cos(a2), np.sin(a2)
  return y


def in_score(seg, c, um):
  """(mask of segments with midpoint in the scored window, length um)."""
  mid = seg.mean(axis=0)[:2].T
  ok = (np.abs(mid - c) < tv.SCORE_PX).all(axis=1)
  length = np.linalg.norm((seg[1] - seg[0]).T * um, axis=1)
  return ok, length


def run_event(job):
  ds, ev, seed = job
  truth = json.loads((ev / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  x = oriented_hits(ds, ev.name, c)
  null = rotate_tiles(x, np.random.default_rng(seed), um)
  res = {}
  for name, cfg in VARIANTS.items():
    for kind, h in (("real", x), ("null", null)):
      res[name, kind] = Finder(h, cfg).segments()
  sf = np.load(LINES / f"{ds}_{ev.name}_sf_poly.npz")
  res["sf", "real"] = (sf["seg"], sf["sig"])
  print(f"{ds}/{ev.name}: {len(x)} oriented hits", flush=True)
  return ds, ev, c, um, res


def score(truth, segs, c):
  t = dict(truth, physical_dz_um=1e-9)       # x, y angle only
  polys = [segs[:, :, j] for j in range(segs.shape[2])]
  return tv.score_tracks(t, polys, np.zeros((0, 3)), c - tv.SCORE_PX,
                         c + tv.SCORE_PX)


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
    jobs += [(d.name, e, SEED + i) for i, e in
             enumerate(evs[:args.events_per_set])]
  with ProcessPoolExecutor(PROCS) as pool:
    out = list(pool.map(run_event, jobs))
  n_win = len(out)
  cuts = {("sf", n): k for n, k in SF_CUTS.items()}
  for name in VARIANTS:
    sc = []
    for _, _, c, um, res in out:
      seg, sig = res[name, "null"]
      ok, length = in_score(seg, c, um)
      sc += list(sig[ok & (length >= MIN_LEN_UM)])
    sc = np.sort(sc)[::-1]
    for n in CHANCE_PER_WINDOW:
      k = n * n_win
      cuts[name, n] = sc[k] if k < len(sc) else -np.inf
  rows = []
  for ds, ev, c, um, res in out:
    truth = json.loads((ev / "truth.json").read_text())
    for (name, n), cut in cuts.items():
      seg, sig = res[name, "real"]
      sel = seg[:, :, sig >= cut]
      ok, length = in_score(sel, c, um)
      for r in score(truth, sel, c):
        r.update(dataset=ds, event=ev.name, method=name, chance=n,
                 cut=cut, lines=int((ok & (length >= MIN_LEN_UM)).sum()))
        rows.append(r)
  d = pd.DataFrame(rows)
  d.to_csv(args.out / "tracks.csv", index=False)
  g = d.groupby(["method", "chance"])
  text = f"{n_win} events; rec_clean, x, y angle; cut per chance level\n"
  text += g.agg(cut=("cut", "first"), rec=("rec", "mean"),
                clean=("rec_clean", "mean"),
                ctl=("rec_ctl", "mean")).round(3).to_string() + "\n\n"
  text += d.pivot_table(index=["method", "chance"], columns="name",
                        values="rec_clean").round(2).to_string() + "\n"
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
