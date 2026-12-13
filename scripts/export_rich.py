#!/usr/bin/env python3
"""Production hits with per-hit shape columns, for twoview events.

Runs export_hits_grid(rich=True) with the production settings
(classifier denoising, Otsu mask, graph cell) and writes
<out>/<dataset>_<event>_rich.npy: the 6 export columns (1-based x, y,
slice; n; sheet; id) followed by matlab_export._RICH_VARNAMES. The
first four columns must equal the cached production hits of
twoview_recall; the script checks that when the cache exists.
--denoise off writes the same columns before the noise filter.

  python scripts/export_rich.py DATASET_DIR [...] --events-per-set 10
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_pointcloud as ep                                  # noqa: E402
from module.matlab_export import (                            # noqa: E402
  _GRAPH_CELL_PX, _PL_VARNAMES, _RICH_VARNAMES, export_hits_grid,
)
from module.track_classifier import (                         # noqa: E402
  build_training_set, train_classifier,
)

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results/export_rich"
CACHE = REPO / "results/twoview_recall"
PROCS = 10
N_CHECK_COLS = 4

_CLF = None


def _init():
  global _CLF
  _CLF = train_classifier(*build_training_set(ep._LABELS_DIR))


def run_event(job):
  ev, out, denoise = job
  f = out / f"{ev.parent.name}_{ev.name}_rich.npy"
  if not f.exists():
    pl = export_hits_grid(ev / "image.json", cell=_GRAPH_CELL_PX,
                          denoise_method=denoise, classifier=_CLF,
                          mask="otsu", rich=True)
    np.save(f, pl.astype(np.float32))
  pl = np.load(f)
  c = CACHE / f"{ev.parent.name}_{ev.name}_hits.npy"
  same = "no cache"
  if c.exists() and denoise == "classifier":
    ref = np.load(c)
    k = min(N_CHECK_COLS, ref.shape[1])
    same = str(ref.shape[0] == len(pl) and
               np.allclose(ref[:, :k], pl[:, :k], atol=1e-3))
  return f"{ev.parent.name}/{ev.name}: {len(pl)} hits, matches cache {same}"


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", nargs="+", type=Path)
  ap.add_argument("--events-per-set", type=int, default=None)
  ap.add_argument("--denoise", default="classifier",
                  help="export denoise_method (off: before denoising)")
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  args.out.mkdir(parents=True, exist_ok=True)
  jobs = [(e, args.out, args.denoise) for d in args.datasets
          for e in sorted(d.glob("ev*"))[:args.events_per_set]]
  print("columns:", _PL_VARNAMES + _RICH_VARNAMES, flush=True)
  with ProcessPoolExecutor(PROCS, initializer=_init) as pool:
    for line in pool.map(run_event, jobs):
      print(line, flush=True)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
