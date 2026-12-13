"""Hit statistics along the twoview v26 truth tracks (Fable step 0
before the new line finder): what the hits of a real track look like.

Per event (cached export hits, the window of twoview_recall.py) and
signal track (polyline points STEP 2 um apart, inside the scored
window):

  residuals  hits within ASSIGN_PX / ASSIGN_SLICES of the track, their
             x, y distance to the nearest track point and z offset (um);
             the same with the track moved CONTROL_PX in x gives the
             background level
  gaps       a track point is covered if a hit lies within HIT_R_PX /
             Z_TOL_SLICES; gaps are runs of uncovered points (um)
  gap-cut    the oracle-line coverage when the track is cut at every
             gap longer than G (GAPS_UM): covered runs joined through
             gaps <= G, kept if they span at least MIN_SPAN_UM
  z runs     runs of consecutive slices in one CELL_PX cell; isolated
             runs (no other hit within ISO_CELLS cells and the run's
             slices +-1) give the depth of field, track runs its
             length per dip

  python scripts/line_truth_stats.py DATASET_DIR ...
  # -> results/line_stats/{tracks.csv,residuals.npz,runs.npz,summary.txt}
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
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results/line_stats"
HITS = REPO / "results/twoview_recall"
CELL_PX = 6.0
ASSIGN_PX = 10.0
ASSIGN_SLICES = 3.0
CONTROL_PX = 80.0
GAPS_UM = (4, 6, 10, 15, 20, 30, np.inf)
MIN_SPAN_UM = 4.0
ISO_CELLS = 2
STEP_UM = 2.0
PROCS = 8
DIP_BINS = (0, 30, 60, 90.01)


def runs(x):
  """(cell x, cell y, first slice, length, mean x, mean y) per run."""
  cx = np.round(x[:, 0] / CELL_PX).astype(np.int64)
  cy = np.round(x[:, 1] / CELL_PX).astype(np.int64)
  o = np.lexsort((x[:, 2], cy, cx))
  cx, cy, x = cx[o], cy[o], x[o]
  new = np.r_[True, (cx[1:] != cx[:-1]) | (cy[1:] != cy[:-1]) |
              (np.diff(x[:, 2]) > 1.5)]
  g = np.cumsum(new) - 1
  n = np.bincount(g)
  first = x[new, 2]
  return np.stack([cx[new], cy[new], first, n,
                   np.bincount(g, x[:, 0]) / n,
                   np.bincount(g, x[:, 1]) / n], 1)


def isolated(r):
  """Runs with no other run within ISO_CELLS cells over their slices."""
  tree = cKDTree(r[:, :2])
  iso = np.ones(len(r), bool)
  for i, nb in enumerate(tree.query_ball_point(r[:, :2], ISO_CELLS,
                                               p=np.inf)):
    lo, hi = r[i, 2] - 1, r[i, 2] + r[i, 3]
    for j in nb:
      if j != i and r[j, 2] <= hi and r[j, 2] + r[j, 3] - 1 >= lo:
        iso[i] = False
        break
  return iso


def cover_runs(cov, gap_pts):
  """Points inside covered runs joined through gaps <= gap_pts."""
  idx = np.nonzero(cov)[0]
  out = np.zeros(len(cov), bool)
  if not len(idx):
    return out
  cut = np.nonzero(np.diff(idx) - 1 > gap_pts)[0]
  for a, b in zip(np.r_[0, cut + 1], np.r_[cut, len(idx) - 1]):
    if (idx[b] - idx[a]) * STEP_UM >= MIN_SPAN_UM:
      out[idx[a]:idx[b] + 1] = True
  return out


def run_event(job):
  ds, ev = job
  truth = json.loads((ev / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  x = np.load(HITS / f"{ds}_{ev.name}_hits.npy").astype(float)
  x -= _ORIGIN_OFFSET          # export hits are 1-based in x, y, slice
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  x = x[(np.abs(x[:, :2] - c) < tv.WINDOW_PX).all(axis=1)]
  tree = cKDTree(x[:, :2])
  lo, hi = c - tv.SCORE_PX, c + tv.SCORE_PX
  rows, res, trun = [], {"sig": [], "ctl": []}, []
  r = runs(x)
  for tr in truth["tracks"]:
    q = np.asarray(tr["polyline"], float)
    if len(q) < 2:
      continue
    q = q[tv.in_window(q, lo, hi, truth["n_slices"])]
    if len(q) < tv.MIN_POINTS:
      continue
    dv = (q[-1] - q[0]) * um
    dip = float(np.degrees(np.arctan2(abs(dv[2]),
                                      np.linalg.norm(dv[:2]))))
    for tag, sh in (("sig", 0.0), ("ctl", CONTROL_PX)):
      qq = q + [sh, 0, 0]
      qt = cKDTree(qq * um)
      near = np.unique(np.concatenate(
        [np.asarray(a, int) for a in
         tree.query_ball_point(qq[:, :2], ASSIGN_PX)] + [np.zeros(0, int)]))
      if not len(near):
        continue
      h = x[near]
      _, k = cKDTree(qq[:, :2]).query(h[:, :2])
      dz = h[:, 2] - qq[k, 2]
      ok = np.abs(dz) <= ASSIGN_SLICES
      dxy = np.linalg.norm((h[ok, :2] - qq[k[ok], :2]) * um[:2], axis=1)
      res[tag].append(np.stack([dxy, dz[ok] * um[2],
                                np.full(ok.sum(), dip)], 1))
    cov = np.array([np.any(np.abs(x[a, 2] - p[2]) <= tv.Z_TOL_SLICES)
                    for p, a in zip(q, tree.query_ball_point(
                      q[:, :2], tv.HIT_R_PX))])
    gaps, n = [], 0
    for f in cov:
      if f and n:
        gaps.append(n * STEP_UM)
        n = 0
      elif not f:
        n += 1
    row = {"dataset": ds, "event": ev.name, "track": tr["id"],
           "name": tr["name"], "range_um": tr["range_um"], "dip_deg": dip,
           "n_points": len(q), "hit_rec": cov.mean(),
           "max_gap_um": max(gaps, default=0.0),
           "n_gaps": len(gaps)}
    for g in GAPS_UM:
      key = "inf" if np.isinf(g) else f"{g:g}"
      gp = len(q) if np.isinf(g) else int(g / STEP_UM)
      row[f"cut_{key}"] = cover_runs(cov, gp).mean()
    rows.append(row)
    # z-run lengths of the runs on this track
    d, k = cKDTree(q[:, :2]).query(r[:, 4:6])
    on = (d <= tv.HIT_R_PX) & (np.abs(r[:, 2] - q[k, 2]) <= tv.Z_TOL_SLICES)
    trun.append(np.stack([r[on, 3], np.full(on.sum(), dip)], 1))
  iso = isolated(r)
  cat = lambda a: np.concatenate(a) if a else np.zeros((0, 3))
  print(f"{ds}/{ev.name}: {len(rows)} tracks", flush=True)
  return (rows, cat(res["sig"]), cat(res["ctl"]),
          np.concatenate(trun) if trun else np.zeros((0, 2)),
          np.bincount(r[iso, 3].astype(int), minlength=60)[:60],
          np.bincount(r[:, 3].astype(int), minlength=60)[:60])


def summary(df, sig, ctl, trun, iso, allr):
  lines = [f"{len(df)} tracks"]
  q = (50, 68, 90, 95)
  for name, a, b in (("xy residual um", sig[:, 0], ctl[:, 0]),
                     ("|z| residual um", np.abs(sig[:, 1]),
                      np.abs(ctl[:, 1]))):
    lines.append(f"{name}: signal pct {q} "
                 f"{np.round(np.percentile(a, q), 2).tolist()}, "
                 f"control {np.round(np.percentile(b, q), 2).tolist()}; "
                 f"n {len(a)} vs {len(b)}")
  for lo, hi in zip(DIP_BINS[:-1], DIP_BINS[1:]):
    m = (sig[:, 2] >= lo) & (sig[:, 2] < hi)
    lines.append(f"  dip {lo}-{hi:.0f}: xy pct "
                 f"{np.round(np.percentile(sig[m, 0], q), 2).tolist()}, "
                 f"|z| pct "
                 f"{np.round(np.percentile(np.abs(sig[m, 1]), q), 2)}")
  df = df.copy()
  df["dip_bin"] = pd.cut(df.dip_deg, DIP_BINS, right=False)
  cols = ["hit_rec", "max_gap_um", "n_gaps"] + \
    [c for c in df.columns if c.startswith("cut_")]
  lines.append("")
  lines.append(df.groupby("name")[cols].mean().assign(
    n=df.groupby("name").size()).to_string(float_format="%.2f"))
  lines.append(df.groupby("dip_bin", observed=True)[cols].mean().assign(
    n=df.groupby("dip_bin", observed=True).size()).to_string(
      float_format="%.2f"))
  lines.append(df[cols].mean().to_frame("all").T.to_string(
    float_format="%.2f"))
  lines.append("")
  lines.append("z-run length (slices) share, 1..8:")
  for name, h in (("isolated", iso), ("all runs", allr)):
    lines.append(f"  {name:9s} " + " ".join(
      f"{v:.3f}" for v in h[1:9] / h.sum()) + f"  n {h.sum()}")
  for lo, hi in zip(DIP_BINS[:-1], DIP_BINS[1:]):
    m = (trun[:, 1] >= lo) & (trun[:, 1] < hi)
    h = np.bincount(trun[m, 0].astype(int), minlength=9)
    lines.append(f"  track dip {lo}-{hi:.0f} " + " ".join(
      f"{v:.3f}" for v in h[1:9] / max(h.sum(), 1)) + f"  n {h.sum()}")
  return "\n".join(lines) + "\n"


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  args.out.mkdir(parents=True, exist_ok=True)
  jobs = [(d.name, e) for d in args.datasets for e in sorted(d.glob("ev*"))
          if e.is_dir()]
  with ProcessPoolExecutor(PROCS) as pool:
    out = list(pool.map(run_event, jobs))
  df = pd.DataFrame([r for o in out for r in o[0]])
  sig = np.concatenate([o[1] for o in out])
  ctl = np.concatenate([o[2] for o in out])
  trun = np.concatenate([o[3] for o in out])
  iso = sum(o[4] for o in out)
  allr = sum(o[5] for o in out)
  df.to_csv(args.out / "tracks.csv", index=False)
  np.savez_compressed(args.out / "residuals.npz", sig=sig, ctl=ctl)
  np.savez_compressed(args.out / "runs.npz", track=trun, iso=iso,
                      all=allr)
  text = summary(df, sig, ctl, trun, iso, allr)
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
