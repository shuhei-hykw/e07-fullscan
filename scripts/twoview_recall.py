"""Signal-track recall of B' polylines on the twoview embedded truth.

The e07-g4-hypernuclei twoview datasets (v26) embed simulated Xi-
capture events into real full-scan views at the true 0.507 um/px;
truth.json tracks[].polyline gives each signal track as (col, row,
slice) points 2 um apart. Background tracks are real and have no
truth, so only recall and over-run can be measured, not purity.

Per event, the production export hits (cached) are cut to a window of
WINDOW_PX around the first vertex, B' (segment_repro.run_bprime) runs
for each setting, and every signal track point inside the scored inner
window is checked against the polylines (COVER_PX in x, y and
Z_TOL_SLICES):

  rec       share of the track's points covered by any polyline
  best      share covered by the single best polyline
  n_frag    polylines that cover >= MIN_SHARE of the track's points
  overrun   of the polylines that cover the track, the share of their
            length farther than FAR_PX / FAR_SLICES from that track
            (bridging past its ends or onto other tracks)

  python scripts/twoview_recall.py DATASET_DIR [--events ev0000 ...] \
    [--settings base:1 xy1.75:1.75] [--out results/twoview_recall]
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import graphdet_pointcloud as gp                              # noqa: E402
import segment_repro as sr                                    # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results/twoview_recall"
WINDOW_PX = 384          # half width of the hit window around vertex 0
SCORE_PX = 320           # half width of the scored inner window
COVER_PX = 3.0
Z_TOL_SLICES = 2.0
FAR_PX = 6.0
FAR_SLICES = 3.0
STEP_PX = 1.0            # polyline resampling step in x, y
MIN_SHARE = 0.1
MIN_POINTS = 5           # track points inside the scored window
LEN_BINS_UM = (0, 20, 50, 100, np.inf)
PROCS = 4
DET_WORKERS = 4


def densify(polys):
  """Points every STEP_PX along each polyline, with polyline ids."""
  pts, ids = [], []
  for i, p in enumerate(polys):
    for a, b in zip(p[:-1], p[1:]):
      n = max(int(np.ceil(np.linalg.norm(b[:2] - a[:2]) / STEP_PX)), 1)
      t = np.linspace(0.0, 1.0, n, endpoint=False)[:, None]
      pts.append(a + t * (b - a))
      ids.append(np.full(n, i))
    pts.append(p[-1:])
    ids.append([i])
  if not pts:
    return np.zeros((0, 3)), np.zeros(0, int)
  return np.concatenate(pts), np.concatenate(ids).astype(int)


def near_ids(q, src, sid, r_xy, r_z):
  """For each query point, the set of polyline ids within r_xy, r_z."""
  tree = cKDTree(src[:, :2])
  out = []
  for i, cand in enumerate(tree.query_ball_point(q[:, :2], r_xy)):
    c = np.asarray(cand, int)
    c = c[np.abs(src[c, 2] - q[i, 2]) <= r_z]
    out.append(set(sid[c].tolist()))
  return out


def score_tracks(truth, polys, lo, hi):
  """Per signal track metrics inside the scored window [lo, hi)."""
  src, sid = densify(polys)
  rows = []
  for tr in truth["tracks"]:
    q = np.asarray(tr["polyline"], float)
    if len(q) == 0:
      continue
    ok = ((q[:, :2] >= lo) & (q[:, :2] < hi)).all(axis=1) & \
         (q[:, 2] >= 0) & (q[:, 2] < truth["n_slices"])
    q = q[ok]
    if len(q) < MIN_POINTS:
      continue
    hit = near_ids(q, src, sid, COVER_PX, Z_TOL_SLICES) if len(src) \
      else [set() for _ in q]
    cov = np.array([len(h) > 0 for h in hit])
    cnt = {}
    for h in hit:
      for j in h:
        cnt[j] = cnt.get(j, 0) + 1
    frag = [j for j, c in cnt.items() if c >= MIN_SHARE * len(q)]
    over = np.nan
    if frag:
      # Samples of the covering polylines far from this track
      sel = np.isin(sid, frag)
      s = src[sel]
      d, k = cKDTree(q[:, :2]).query(s[:, :2])
      far = (d > FAR_PX) | (np.abs(s[:, 2] - q[k, 2]) > FAR_SLICES)
      over = float(far.mean())
    rows.append({"track": tr["id"], "name": tr["name"],
                 "range_um": tr["range_um"], "n_points": len(q),
                 "rec": float(cov.mean()),
                 "best": max(cnt.values()) / len(q) if cnt else 0.0,
                 "n_frag": len(frag), "overrun": over})
  return rows


def run_event(job):
  ev, settings, out = job
  truth = json.loads((ev / "truth.json").read_text())
  fh = out / f"{ev.parent.name}_{ev.name}_hits.npy"
  if fh.exists():
    x = np.load(fh)
  else:
    x = gp.hits_for(ev, gp.PRODUCTION, None)
    np.save(fh, x.astype(np.float32))
  x = x.astype(float)
  v = truth["vertices"][0]
  c = np.array([v["col"], v["row"]]) + _ORIGIN_OFFSET
  lo = np.maximum(c - WINDOW_PX, _ORIGIN_OFFSET)
  keep = ((x[:, :2] >= lo) & (x[:, :2] < c + WINDOW_PX)).all(axis=1)
  # Shift the window to the export origin so the region grid starts
  # at its corner; results are shifted back to image pixels.
  sh = np.r_[lo - _ORIGIN_OFFSET, 0.0]
  xw = x[keep] - sh
  rows = []
  for name, s in settings:
    args = SimpleNamespace(xy_scale=s, z_scale=None)
    sr.WORKERS = DET_WORKERS
    _, polys = sr.run_bprime(xw, args)
    polys = [p + sh - _ORIGIN_OFFSET for p in polys]
    c0 = c - _ORIGIN_OFFSET
    for r in score_tracks(truth, polys, c0 - SCORE_PX, c0 + SCORE_PX):
      r.update(dataset=ev.parent.name, event=ev.name, setting=name)
      rows.append(r)
  print(f"{ev.parent.name}/{ev.name}: {len(rows)} rows", flush=True)
  return rows


def summary(df):
  df = df.copy()
  df["len_bin"] = pd.cut(df.range_um, LEN_BINS_UM, right=False)
  g = df.groupby(["setting", "len_bin"], observed=True)
  t = g.agg(n=("rec", "size"), rec=("rec", "mean"),
            best=("best", "mean"),
            best_good=("best", lambda b: (b >= 0.5).mean()),
            n_frag=("n_frag", "mean"), overrun=("overrun", "mean"))
  a = df.groupby("setting").agg(
    n=("rec", "size"), rec=("rec", "mean"), best=("best", "mean"),
    best_good=("best", lambda b: (b >= 0.5).mean()),
    n_frag=("n_frag", "mean"), overrun=("overrun", "mean"))
  return a, t


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--events", nargs="*", default=None)
  ap.add_argument("--settings", nargs="+",
                  default=["base:1", "xy1.75:1.75"],
                  help="name:xy_scale pairs")
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  args.out.mkdir(parents=True, exist_ok=True)
  settings = [(s.split(":")[0], float(s.split(":")[1]))
              for s in args.settings]
  evs = [e for d in args.datasets for e in sorted(d.glob("ev*"))
         if e.is_dir() and (not args.events or e.name in args.events)]
  jobs = [(e, settings, args.out) for e in evs]
  rows = []
  # Not multiprocessing.Pool: its daemonic workers cannot start the
  # detector's own worker processes.
  with ProcessPoolExecutor(PROCS) as pool:
    for f in as_completed([pool.submit(run_event, j) for j in jobs]):
      rows += f.result()
      pd.DataFrame(rows).to_csv(args.out / "tracks.csv", index=False)
  df = pd.DataFrame(rows)
  a, t = summary(df)
  text = (f"{len(evs)} events, cover {COVER_PX} px / {Z_TOL_SLICES} "
          f"slices, far {FAR_PX} px / {FAR_SLICES} slices\n"
          f"{a.to_string(float_format='%.3f')}\n\n"
          f"{t.to_string(float_format='%.3f')}\n")
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
