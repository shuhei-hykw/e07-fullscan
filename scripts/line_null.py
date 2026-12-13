"""Shuffled-null purity check of the line stages on twoview v26 windows.

Per event, the export hits of the twoview_recall.py window are split
into runs (one CELL_PX cell, consecutive slices) and every run is moved
as a whole by a random x, y offset of up to SHIFT_UM: the local density
and the depth-of-field runs survive, real lines do not. B' (base), the
seed-follow finder (sf) and the hybrid grown from B' (hy) run on the
real and on the shuffled hits; lines with their midpoint in the scored
window are counted per length bin. null / real estimates the chance
share of the lines (a lower bound: bridges between real blobs are not
broken by the shuffle).

  python scripts/line_null.py DATASET_DIR ... [--events-per-set 10]
  # -> results/line_null/{lines.csv,summary.txt}
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import json
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import segment_repro as sr                                    # noqa: E402
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402
from module.seedfollow import Finder                          # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results/line_null"
HITS = REPO / "results/twoview_recall"
CELL_PX = 6.0
SHIFT_UM = 15.0
LEN_BINS_UM = (0, 20, 50, 100, np.inf)
SEED = 20261213
PROCS = 5
DET_WORKERS = 4
K_MIN = (-1.0, 2.0)
TILE_UM = 15.0


def shuffle_runs(x, rng, um, shift_um=SHIFT_UM):
  """Move every (cell, consecutive-slice) run by one random x, y offset."""
  cx = np.round(x[:, 0] / CELL_PX).astype(np.int64)
  cy = np.round(x[:, 1] / CELL_PX).astype(np.int64)
  o = np.lexsort((x[:, 2], cy, cx))
  x = x[o]
  new = np.r_[True, (cx[o][1:] != cx[o][:-1]) | (cy[o][1:] != cy[o][:-1])
              | (np.diff(x[:, 2]) > 1.5)]
  g = np.cumsum(new) - 1
  off = rng.uniform(-shift_um, shift_um, (g[-1] + 1, 2)) / um[:2]
  y = x.copy()
  y[:, :2] += off[g]
  return y


def rotate_tiles(x, rng, um, tile_um=TILE_UM):
  """Rotate the hits of every TILE_UM x, y tile by one random angle
  about the tile centre: local clumps survive, alignments across tiles
  do not."""
  t = tile_um / um[0]
  key = np.floor(x[:, :2] / t).astype(np.int64)
  _, inv = np.unique(key, axis=0, return_inverse=True)
  ang = rng.uniform(0, 2 * np.pi, inv.max() + 1)[inv]
  ctr = (key + 0.5) * t
  v = x[:, :2] - ctr
  y = x.copy()
  y[:, 0] = ctr[:, 0] + v[:, 0] * np.cos(ang) - v[:, 1] * np.sin(ang)
  y[:, 1] = ctr[:, 1] + v[:, 0] * np.sin(ang) + v[:, 1] * np.cos(ang)
  return y


def lengths(polys, um, c, scores=None):
  """(3D length um, score) of the lines with their midpoint in the
  window."""
  out = []
  for i, p in enumerate(polys):
    p = np.asarray(p, float)
    mid = p[[0, -1]].mean(axis=0)
    if (np.abs(mid[:2] - c) < tv.SCORE_PX).all():
      out.append((np.linalg.norm(np.diff(p * um, axis=0), axis=1).sum(),
                  np.nan if scores is None else scores[i]))
  return out


def run_event(job):
  ds, ev, seed, shift_um, mode = job
  truth = json.loads((ev / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  x = np.load(HITS / f"{ds}_{ev.name}_hits.npy").astype(float)
  x -= _ORIGIN_OFFSET                         # 0-based x, y, slice
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  lo = np.maximum(c - tv.WINDOW_PX, 0.0)
  x = x[((x[:, :2] >= lo) & (x[:, :2] < c + tv.WINDOW_PX)).all(axis=1)]
  rng = np.random.default_rng(seed)
  rows = []
  sr.WORKERS = DET_WORKERS
  args = SimpleNamespace(xy_scale=1.0, z_scale=None)
  null = rotate_tiles(x, rng, um) if mode == "rotate" else \
    shuffle_runs(x, rng, um, shift_um)
  for kind, h in (("real", x), ("null", null)):
    h = h[((h[:, :2] >= lo) & (h[:, :2] < c + tv.WINDOW_PX)).all(axis=1)]
    # B' wants export coordinates with the window at the origin
    sh = np.r_[lo, 0.0]
    _, base = sr.run_bprime(h - sh + _ORIGIN_OFFSET, args)
    base = [p + sh - _ORIGIN_OFFSET for p in base]
    prop = [p[k:k + 2] for p in base for k in range(len(p) - 1)]
    found = {"base": (base, None)}
    for name, pr in (("sf", ()), ("hy", prop)):
      seg, sc = Finder(h).segments(pr)
      found[name] = ([seg[:, :, i] for i in range(seg.shape[2])], sc)
    for name, (polys, sc) in found.items():
      ks = [None] if sc is None else K_MIN
      for k in ks:
        keep = [True] * len(polys) if k is None else list(sc >= k)
        sel = [p for p, f in zip(polys, keep) if f]
        ssel = None if sc is None else sc[np.array(keep, bool)]
        tag = name if k is None else f"{name}{k:g}"
        for length, score in lengths(sel, um, c, ssel):
          rows.append({"dataset": ds, "event": ev.name, "kind": kind,
                       "method": tag, "length_um": length,
                       "score": score})
  print(f"{ds}/{ev.name}: done", flush=True)
  return rows


def summary(d):
  d = d.copy()
  d["len_bin"] = pd.cut(d.length_um, LEN_BINS_UM, right=False)
  n = d.groupby(["method", "len_bin", "kind"], observed=True).size(
    ).unstack("kind").fillna(0)
  L = d.groupby(["method", "len_bin", "kind"], observed=True).length_um.sum(
    ).unstack("kind").fillna(0)
  t = n.assign(null_over_real=n.null / n.real.clip(lower=1),
               len_real=L.real, len_null=L.null,
               len_ratio=L.null / L.real.clip(lower=1))
  tot = d.groupby(["method", "kind"]).length_um.agg(["size", "sum"]).unstack()
  return (t.to_string(float_format="%.3f") + "\n\ntotals\n" +
          tot.to_string(float_format="%.0f") + "\n")


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--events-per-set", type=int, default=10)
  ap.add_argument("--shift-um", type=float, default=SHIFT_UM)
  ap.add_argument("--mode", choices=("shift", "rotate"), default="shift",
                  help="shift runs, or rotate TILE_UM tiles")
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  args.out.mkdir(parents=True, exist_ok=True)
  jobs = []
  for d in args.datasets:
    evs = sorted(e for e in d.glob("ev*") if e.is_dir())
    jobs += [(d.name, e, SEED + i, args.shift_um, args.mode) for i, e in
             enumerate(evs[:args.events_per_set])]
  with ProcessPoolExecutor(PROCS) as pool:
    rows = [r for o in pool.map(run_event, jobs) for r in o]
  d = pd.DataFrame(rows)
  d.to_csv(args.out / "lines.csv", index=False)
  text = (f"{len(jobs)} events, null {args.mode} (shift {args.shift_um} "
          f"um, tile {TILE_UM} um)\n")
  text += summary(d)
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
