"""Hit-stage star score on the twoview v26 embedded truth.

A vertex is scored directly from the export hits, without a line
stage. Hits are first collapsed: a run of consecutive slices in one
CELL_PX cell becomes one point (depth-of-focus duplicates). All
coordinates are then in um.

For a centre c, every collapsed hit at R0_UM <= r <= RMAX_UM seeds an
outward ray. A ray counts the hits inside a fixed tube (TUBE_XY_UM
across in x, y and TUBE_Z_UM in z) and bins them in BIN_UM radial
steps from R0_UM; the arm length is the filled extent until two empty
bins in a row (occupancy, not counts, since hits clump). Arms are taken
greedily, longest first, at least ARM_SEP_DEG apart. Arms steeper than
STEEP_DEG are kept apart (n_steep) and not used in the scores:

  s2    2nd longest arm
  s3    3rd longest arm
  s2nc  longest arm not back-to-back (> B2B_DEG) with the first one
  s3m   3rd longest arm after each back-to-back pair is merged into
        one through-track (the longer length kept)

Every collapsed hit in the scored window is a centre; centres with
s2 >= REFINE_MIN_UM survive NMS_UM non-maximum suppression and are
refined by moving the centre +-JITTER_UM in x, y (1 um steps) and
+-1 slice. A final NMS gives the detections.

A detection within MATCH_UM in x, y and MATCH_SLICES of an in-view
truth vertex is a find; all others are false positives (real
background stars included). n_vis of a truth vertex counts its tracks
(daughters and parent) with hits on at least VIS_SHARE of their
points between R0_UM and RMAX_UM.

  python scripts/star_score.py DATASET_DIR ... [--r0 4] [--ceiling]
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results/star_score"
HITS = REPO / "results/twoview_recall"
CELL_PX = 6.0
R0_UM = 4.0
RMAX_UM = 30.0
BIN_UM = 3.0
TUBE_XY_UM = 2.0
TUBE_Z_UM = 4.0
ARM_SEP_DEG = 20.0
B2B_DEG = 160.0
STEEP_DEG = 60.0
MAX_ARMS = 8
REFINE_MIN_UM = 6.0
NMS_UM = 8.0
JITTER_UM = 3.0
MATCH_UM = 5.0
MATCH_SLICES = 2.0
VIS_SHARE = 0.5
VIS_MIN_POINTS = 3
VIEW_PX = 2048
THRESH_UM = (3, 6, 9, 12, 15, 18, 21, 24)
PROCS = 8
FEATS = ("s2", "s3", "s2nc", "s3m")


def collapse(x):
  """Merge consecutive-slice runs within one cell into their mean."""
  if not len(x):
    return x
  cx = np.round(x[:, 0] / CELL_PX).astype(np.int64)
  cy = np.round(x[:, 1] / CELL_PX).astype(np.int64)
  o = np.lexsort((x[:, 2], cy, cx))
  cx, cy, x = cx[o], cy[o], x[o]
  new = np.r_[True, (cx[1:] != cx[:-1]) | (cy[1:] != cy[:-1]) |
              (np.diff(x[:, 2]) > 1.5)]
  g = np.cumsum(new) - 1
  n = np.bincount(g)
  return np.stack([np.bincount(g, x[:, k]) / n for k in range(3)], 1)


def arms(c, pts):
  """Arm lengths, unit vectors and dips around centre c (um)."""
  d = pts - c
  r = np.linalg.norm(d, axis=1)
  d, r = d[(r >= R0_UM) & (r <= RMAX_UM)], r[(r >= R0_UM) &
                                             (r <= RMAX_UM)]
  if len(d) < 2:
    return []
  u = d / r[:, None]
  t = u @ d.T                                    # rays x points
  perp = d[None, :, :] - t[:, :, None] * u[:, None, :]
  inside = ((np.linalg.norm(perp[:, :, :2], axis=2) <= TUBE_XY_UM) &
            (np.abs(perp[:, :, 2]) <= TUBE_Z_UM) & (t >= R0_UM))
  nb = int(np.ceil((RMAX_UM - R0_UM) / BIN_UM))
  b = np.clip(((t - R0_UM) / BIN_UM).astype(int), 0, nb - 1)
  occ = np.zeros((len(d), nb + 2), bool)
  ri, pi = np.nonzero(inside)
  occ[ri, b[ri, pi]] = True
  e = ~occ
  stop = np.argmax(e[:, :-1] & e[:, 1:], axis=1)
  idx = np.arange(nb + 2)
  last = np.where(occ & (idx[None, :] < stop[:, None]), idx, -1).max(1)
  length = (last + 1) * BIN_UM
  out = []
  for j in np.argsort(-length):
    if length[j] <= 0 or len(out) >= MAX_ARMS:
      break
    if all(np.degrees(np.arccos(np.clip(u[j] @ a[1], -1, 1)))
           >= ARM_SEP_DEG for a in out):
      dip = np.degrees(np.arcsin(min(1.0, abs(u[j, 2]))))
      out.append((float(length[j]), u[j], dip))
  return out


def features(ar):
  flat = [a for a in ar if a[2] < STEEP_DEG]
  ls = [a[0] for a in flat] + [0.0, 0.0, 0.0]
  f = {"s2": ls[1], "s3": ls[2], "n_arms": len(flat),
       "n_steep": len(ar) - len(flat), "l1": ls[0]}
  ang = lambda a, b: np.degrees(np.arccos(np.clip(a[1] @ b[1], -1, 1)))
  f["s2nc"] = next((a[0] for a in flat[1:]
                    if ang(a, flat[0]) <= B2B_DEG), 0.0) if flat else 0.0
  used, merged = set(), []
  for i, a in enumerate(flat):
    if i in used:
      continue
    for j in range(i + 1, len(flat)):
      if j not in used and ang(a, flat[j]) > B2B_DEG:
        used.add(j)
        break
    merged.append(a[0])
  merged += [0.0, 0.0, 0.0]
  f["s3m"] = merged[2]
  return f


def nms(cand, key):
  """Greedy NMS in 3D um, highest key first."""
  o = np.argsort(-key)
  tree = cKDTree(cand)
  dead = np.zeros(len(cand), bool)
  keep = []
  for i in o:
    if dead[i]:
      continue
    keep.append(i)
    dead[tree.query_ball_point(cand[i], NMS_UM)] = True
  return np.array(keep, int)


def detect(pts, centres, dz):
  """Detections (positions, feature rows) from collapsed hits in um."""
  tree = cKDTree(pts)
  def score(c):
    near = pts[tree.query_ball_point(c, RMAX_UM)]
    return features(arms(c, near))
  rows = [score(c) for c in centres]
  s2 = np.array([r["s2"] for r in rows])
  sel = np.nonzero(s2 >= REFINE_MIN_UM)[0]
  if not len(sel):
    return np.zeros((0, 3)), []
  sel = sel[nms(centres[sel], s2[sel] + 1e-3 * np.arange(len(sel)))]
  steps = np.arange(-JITTER_UM, JITTER_UM + 0.5, 1.0)
  jit = np.array([[a, b, c] for a in steps for b in steps
                  for c in (-dz, 0.0, dz)])
  pos, out = [], []
  for i in sel:
    best = None
    for j in jit:
      f = score(centres[i] + j)
      k = f["s3m"] * 1e3 + f["s2nc"]
      if best is None or k > best[0]:
        best = (k, centres[i] + j, f)
    pos.append(best[1])
    out.append(best[2])
  pos = np.array(pos)
  key = np.array([f["s3m"] * 1e3 + f["s2nc"] for f in out])
  k = nms(pos, key)
  return pos[k], [out[i] for i in k]


def vis_arms(truth, v, hits_um, um):
  """Tracks at vertex v with hits on enough of their near part."""
  tree = cKDTree(hits_um)
  c = np.array([v["col"], v["row"], v["slice"]]) * um
  n = 0
  for tr in truth["tracks"]:
    if v["index"] not in (tr.get("vertex_start"), tr.get("vertex_end")):
      continue
    q = np.asarray(tr["polyline"], float) * um
    r = np.linalg.norm(q - c, axis=1)
    q = q[(r >= R0_UM) & (r <= RMAX_UM)]
    if len(q) < VIS_MIN_POINTS:
      continue
    d, _ = tree.query(q)
    n += int((d <= MATCH_UM).mean() >= VIS_SHARE)
  return n


def ceiling_hits(truth, x):
  """Hits within the hit-ceiling radius of any truth track."""
  tree = cKDTree(x[:, :2])
  keep = set()
  for tr in truth["tracks"]:
    for p, c in zip(tr["polyline"], tree.query_ball_point(
        np.asarray(tr["polyline"], float)[:, :2], tv.HIT_R_PX)):
      c = np.asarray(c, int)
      keep.update(c[np.abs(x[c, 2] - p[2]) <= tv.Z_TOL_SLICES].tolist())
  return x[sorted(keep)]


def run_event(job):
  ev, ceiling = job
  truth = json.loads((ev / "truth.json").read_text())
  x = np.load(HITS / f"{ev.parent.name}_{ev.name}_hits.npy")
  x = x.astype(float)
  x -= _ORIGIN_OFFSET          # export hits are 1-based in x, y, slice
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  x = x[(np.abs(x[:, :2] - c) < tv.WINDOW_PX).all(axis=1)]
  if ceiling:
    x = ceiling_hits(truth, x)
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  pts = collapse(x) * um
  inner = (np.abs(pts[:, :2] / um[:2] - c) < tv.SCORE_PX).all(axis=1)
  pos, feats = detect(pts, pts[inner], um[2])
  verts = [v for v in truth["vertices"] if v["in_view"] and
           (np.abs(np.array([v["col"], v["row"]]) - c) <
            tv.SCORE_PX).all()]
  vrows, drows = [], []
  vc = np.array([[v["col"], v["row"], v["slice"]] for v in verts]) * um
  match = np.full(len(pos), -1)
  for i, p in enumerate(pos):
    if not len(vc):
      break
    dxy = np.linalg.norm(vc[:, :2] - p[:2], axis=1)
    ok = (dxy <= MATCH_UM) & (np.abs(vc[:, 2] - p[2]) <=
                              MATCH_SLICES * um[2])
    if ok.any():
      match[i] = int(np.argmin(np.where(ok, dxy, np.inf)))
  for i, f in enumerate(feats):
    drows.append({**f, "x_um": pos[i, 0], "y_um": pos[i, 1],
                  "z_um": pos[i, 2], "vertex": match[i]})
  hum = collapse(x) * um
  for k, v in enumerate(verts):
    m = [feats[i] for i in np.nonzero(match == k)[0]]
    best = {f: max([d[f] for d in m], default=0.0) for f in FEATS}
    vrows.append({"vertex": v["index"], "type": v["type"],
                  "parent": v["parent"],
                  "n_vis": vis_arms(truth, v, hum, um), **best})
  tag = dict(dataset=ev.parent.name, event=ev.name)
  print(f"{ev.parent.name}/{ev.name}: {len(pos)} det, "
        f"{(match >= 0).sum()} matched", flush=True)
  return ([{**tag, **r} for r in vrows], [{**tag, **r} for r in drows])


def summary(vt, dt, n_win, win_px):
  """Recall and false positives per view against each threshold."""
  per_view = (VIEW_PX / (2 * win_px)) ** 2
  lines = []
  for f in FEATS:
    lines.append(f"[{f}] thr_um  rec_all  rec_vis3  rec_event  fp/view")
    for t in THRESH_UM:
      ra = (vt[f] >= t).mean()
      v3 = vt[vt.n_vis >= 3]
      r3 = (v3[f] >= t).mean() if len(v3) else np.nan
      re = vt.groupby(["dataset", "event"])[f].max().ge(t).mean()
      fp = ((dt.vertex < 0) & (dt[f] >= t)).sum() / n_win * per_view
      lines.append(f"  {t:6.0f}  {ra:7.3f}  {r3:8.3f}  {re:9.3f}  "
                   f"{fp:7.1f}")
  lines.append("")
  lines.append(vt.groupby("type").agg(n=("s3m", "size"),
                                      n_vis=("n_vis", "mean"),
                                      s2=("s2", "mean"),
                                      s3m=("s3m", "mean")).to_string(
                                        float_format="%.2f"))
  return "\n".join(lines) + "\n"


def main() -> int:
  global R0_UM
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--events", nargs="*", default=None)
  ap.add_argument("--r0", type=float, default=R0_UM)
  ap.add_argument("--ceiling", action="store_true",
                  help="use only hits near truth tracks")
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  R0_UM = args.r0
  args.out.mkdir(parents=True, exist_ok=True)
  evs = [e for d in args.datasets for e in sorted(d.glob("ev*"))
         if e.is_dir() and (not args.events or e.name in args.events)]
  vrows, drows = [], []
  with ProcessPoolExecutor(PROCS, initializer=_set_r0,
                           initargs=(R0_UM,)) as pool:
    for fut in as_completed([pool.submit(run_event, (e, args.ceiling))
                             for e in evs]):
      v, d = fut.result()
      vrows += v
      drows += d
  vt, dt = pd.DataFrame(vrows), pd.DataFrame(drows)
  vt.to_csv(args.out / "vertices.csv", index=False)
  dt.to_csv(args.out / "detections.csv", index=False)
  text = (f"{len(evs)} events, r0 {R0_UM} um, ceiling {args.ceiling}, "
          f"{len(vt)} in-window vertices\n")
  for half, par in (("even", 0), ("odd", 1)):
    ids = {(e.parent.name, e.name) for i, e in enumerate(evs)
           if i % 2 == par}
    vh = vt[[k in ids for k in zip(vt.dataset, vt.event)]]
    dh = dt[[k in ids for k in zip(dt.dataset, dt.event)]]
    text += f"\n== {half} events ({len(ids)}) ==\n"
    text += summary(vh, dh, len(ids), tv.SCORE_PX)
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


def _set_r0(r0):
  global R0_UM
  R0_UM = r0


if __name__ == "__main__":
  raise SystemExit(main())
