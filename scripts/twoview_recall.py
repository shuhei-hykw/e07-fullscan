"""Signal-track recall of B' polylines on the twoview embedded truth.

The e07-g4-hypernuclei twoview datasets (v26) embed simulated Xi-
capture events into real full-scan views at the true 0.507 um/px;
truth.json tracks[].polyline gives each signal track as (col, row,
slice) points 2 um apart. Background tracks are real and have no
truth, so only recall and over-run can be measured, not purity.

Per event, the production export hits (cached) are cut to a window of
WINDOW_PX around the first vertex, B' (segment_repro.run_bprime) runs
for each setting, and every signal track point inside the scored inner
window is checked against the polylines (COVER_PX in x, y,
Z_TOL_SLICES and ANGLE_DEG in 3D):

  hit_rec   share of the track's points with an export hit within
            HIT_R_PX / Z_TOL_SLICES (the ceiling for any line stage)
  rec       share covered by any polyline; *_ctl is the same with the
            truth moved CONTROL_PX in x (chance level)
  rec_clean share covered by polylines with >= CLEAN_SHARE of their
            own length on this track (no bridges through it)
  best      share covered by the single best polyline
  n_frag    polylines that cover >= MIN_SHARE of the track's points
  overrun   of the polylines that cover the track, the share of their
            length farther than FAR_PX / FAR_SLICES from that track;
            overrun_sig is the part of it lying on another signal track
  dip_deg   track angle to the emulsion plane (first to last point)

Polylines are cached per event and setting (<event>_<setting>_poly.npz).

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
ANGLE_DEG = 15.0         # max angle between polyline and track
CONTROL_PX = 80.0        # truth shifted in x for the chance level
HIT_R_PX = 5.0           # hit ceiling radius (export cell is 6 px)
STEP_PX = 1.0            # polyline resampling step in x, y
MIN_SHARE = 0.1
CLEAN_SHARE = 0.5      # polyline share on the track for rec_clean
MIN_POINTS = 5           # track points inside the scored window
LEN_BINS_UM = (0, 20, 50, 100, np.inf)
DIP_BINS_DEG = (0, 30, 60, 90.01)
PROCS = 4
DET_WORKERS = 4
# Method A (per-slice Hough) merged into 3D chains: segments in slices
# up to LINK_DK apart may link when parallel within LINK_DEG, the later
# midpoint lies within LINK_PERP_PX of the earlier line and the two
# overlap or leave a gap of at most LINK_GAP_PX along it; links are
# greedy one-to-one (best perpendicular offset first).
LINK_DK = 2
LINK_DEG = 10.0
LINK_PERP_PX = 3.0
LINK_GAP_PX = 10.0
A_METHODS = ("A", "A3d")
# Oracle: per truth track, a straight line fitted to the export hits
# within HIT_R_PX / Z_TOL_SLICES of it -- the best a line stage could
# do with these hits, under the same scoring.
ORACLE = "oracle"
SF = "sf"              # seed-follow lines; value = min score
HY = "hy"              # seed-follow grown from B' base first (needs base)
SEG1 = "seg1"          # B' stage-1 segments (name prefix)


def densify(polys):
  """Points every STEP_PX along each polyline: points, polyline ids and
  the (unscaled) direction of the segment each point lies on."""
  pts, ids, dirs = [], [], []
  for i, p in enumerate(polys):
    for a, b in zip(p[:-1], p[1:]):
      n = max(int(np.ceil(np.linalg.norm(b[:2] - a[:2]) / STEP_PX)), 1)
      t = np.linspace(0.0, 1.0, n, endpoint=False)[:, None]
      pts.append(a + t * (b - a))
      ids.append(np.full(n, i))
      dirs.append(np.repeat((b - a)[None], n, axis=0))
  if not pts:
    return np.zeros((0, 3)), np.zeros(0, int), np.zeros((0, 3))
  return (np.concatenate(pts), np.concatenate(ids).astype(int),
          np.concatenate(dirs))


def unit(v, zs):
  v = v * np.array([1.0, 1.0, zs])
  return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def near_ids(q, qd, src, sid, sd, zs):
  """Per query point, the polyline ids within COVER_PX, Z_TOL_SLICES
  and ANGLE_DEG (directions in px with z scaled by zs)."""
  out = [set() for _ in q]
  if not len(src):
    return out
  tree = cKDTree(src[:, :2])
  cmin = np.cos(np.radians(ANGLE_DEG))
  qu, su = unit(qd, zs), unit(sd, zs)
  for i, cand in enumerate(tree.query_ball_point(q[:, :2], COVER_PX)):
    c = np.asarray(cand, int)
    c = c[np.abs(src[c, 2] - q[i, 2]) <= Z_TOL_SLICES]
    c = c[np.abs(su[c] @ qu[i]) >= cmin]
    out[i] = set(sid[c].tolist())
  return out


def in_window(q, lo, hi, n_slices):
  return ((q[:, :2] >= lo) & (q[:, :2] < hi)).all(axis=1) & \
    (q[:, 2] >= 0) & (q[:, 2] < n_slices)


def score_tracks(truth, polys, hits, lo, hi):
  """Per signal track metrics inside the scored window [lo, hi)."""
  zs = truth["physical_dz_um"] / truth["pixel_um"]
  src, sid, sd = densify(polys)
  tracks = []
  for tr in truth["tracks"]:
    q = np.asarray(tr["polyline"], float)
    if len(q) < 2:
      continue
    qd = np.gradient(q, axis=0)
    ok = in_window(q, lo, hi, truth["n_slices"])
    if ok.sum() >= MIN_POINTS:
      tracks.append((tr, q[ok], qd[ok]))
  if not tracks:
    return []
  sig_all = np.concatenate([t[1] for t in tracks])
  sig_tree = cKDTree(sig_all[:, :2])
  htree = cKDTree(hits[:, :2]) if len(hits) else None
  rows = []
  for tr, q, qd in tracks:
    hit = near_ids(q, qd, src, sid, sd, zs)
    qc = q + np.array([CONTROL_PX, 0.0, 0.0])
    ctl = near_ids(qc, qd, src, sid, sd, zs)
    cov = np.array([len(h) > 0 for h in hit])
    cnt = {}
    for h in hit:
      for j in h:
        cnt[j] = cnt.get(j, 0) + 1
    frag = [j for j, c in cnt.items() if c >= MIN_SHARE * len(q)]
    over = over_sig = np.nan
    if frag:
      # Samples of the covering polylines far from this track, and of
      # those the share that lies on another signal track
      s = src[np.isin(sid, frag)]
      d, k = cKDTree(q[:, :2]).query(s[:, :2])
      far = (d > FAR_PX) | (np.abs(s[:, 2] - q[k, 2]) > FAR_SLICES)
      over = float(far.mean())
      if far.any():
        d2, k2 = sig_tree.query(s[far, :2])
        on = (d2 <= FAR_PX) & \
          (np.abs(s[far, 2] - sig_all[k2, 2]) <= FAR_SLICES)
        over_sig = float(on.sum() / len(s))
    # Clean coverage: only polylines with >= CLEAN_SHARE of their own
    # samples on this track (FAR_PX / FAR_SLICES) count
    clean = set()
    if cnt:
      qt = cKDTree(q[:, :2])
      for j in cnt:
        s = src[sid == j]
        d, k = qt.query(s[:, :2])
        on = (d <= FAR_PX) & (np.abs(s[:, 2] - q[k, 2]) <= FAR_SLICES)
        if on.mean() >= CLEAN_SHARE:
          clean.add(j)
    rec_clean = float(np.mean([any(j in clean for j in h) for h in hit]))
    hit_rec = hit_ctl = np.nan
    if htree is not None:
      for tag, pts in (("rec", q), ("ctl", qc)):
        f = np.array([np.any(np.abs(hits[c, 2] - p[2]) <= Z_TOL_SLICES)
                      for p, c in zip(pts, htree.query_ball_point(
                        pts[:, :2], HIT_R_PX))])
        if tag == "rec":
          hit_rec = float(f.mean())
        else:
          hit_ctl = float(f.mean())
    dv = (q[-1] - q[0]) * np.array([truth["pixel_um"],
                                    truth["pixel_um"],
                                    truth["physical_dz_um"]])
    dip = float(np.degrees(np.arctan2(abs(dv[2]),
                                      np.linalg.norm(dv[:2]))))
    rows.append({"track": tr["id"], "name": tr["name"],
                 "range_um": tr["range_um"], "dip_deg": dip,
                 "n_points": len(q), "rec": float(cov.mean()),
                 "rec_ctl": float(np.mean([len(h) > 0 for h in ctl])),
                 "best": max(cnt.values()) / len(q) if cnt else 0.0,
                 "n_frag": len(frag), "overrun": over,
                 "overrun_sig": over_sig, "hit_rec": hit_rec,
                 "rec_clean": rec_clean,
                 "hit_ctl": hit_ctl})
  return rows


def a_segments(ev, out):
  """Method-A Hough segments of the whole view (x1, y1, x2, y2, slice),
  image pixels, cached."""
  import rank_specials as rs
  f = out / f"{ev.parent.name}_{ev.name}_A.parquet"
  if not f.exists():
    rs.tracks_of(ev / "image.json").to_parquet(f)
  a = pd.read_parquet(f, columns=["px1", "py1", "px2", "py2",
                                  "slice_idx"])
  return a.to_numpy(float)


def merge_a(seg, zs, labels=False):
  """Union per-slice segments into 3D lines (see LINK_*); each group
  becomes a 2-point polyline along its x, y principal axis."""
  n = len(seg)
  if n == 0:
    return []
  p1, p2, k = seg[:, :2], seg[:, 2:4], seg[:, 4]
  d = p2 - p1
  ln = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
  u, m = d / ln[:, None], (p1 + p2) / 2
  parent = np.arange(n)

  def find(i):
    while parent[i] != i:
      parent[i] = parent[parent[i]]
      i = parent[i]
    return i

  cmin = np.cos(np.radians(LINK_DEG))
  r_max = ln.max() + LINK_GAP_PX
  slices = {int(z): np.flatnonzero(k == z) for z in np.unique(k)}
  # Chains, not trees: each segment gets at most one successor and one
  # predecessor, the mutual best (smallest perpendicular offset) pair.
  # Free union over all compatible pairs percolates in the dense real
  # background (one group took ~80 % of the segments).
  succ = np.full(n, -1)
  pred = np.full(n, -1)
  for dk in range(1, LINK_DK + 1):
    for z, ia in slices.items():
      ib = slices.get(z + dk)
      if ib is None:
        continue
      tree = cKDTree(m[ib])
      pairs = []
      for i, cand in zip(ia, tree.query_ball_point(m[ia], r_max)):
        j = ib[np.asarray(cand, int)]
        if not len(j):
          continue
        dm = m[j] - m[i]
        along = np.abs(dm @ u[i])
        perp = np.abs(dm[:, 0] * u[i, 1] - dm[:, 1] * u[i, 0])
        ok = (np.abs(u[j] @ u[i]) >= cmin) & (perp <= LINK_PERP_PX) & \
          (along <= (ln[i] + ln[j]) / 2 + LINK_GAP_PX)
        pairs += [(perp[q], i, jj) for q, jj in zip(np.flatnonzero(ok),
                                                     j[ok])]
      for _, i, jj in sorted(pairs):
        if succ[i] < 0 and pred[jj] < 0:
          succ[i], pred[jj] = jj, i
          ra, rb = find(i), find(jj)
          if ra != rb:
            parent[rb] = ra
  root = np.array([find(i) for i in range(n)])
  if labels:
    return root
  polys = []
  for g in np.unique(root):
    idx = np.flatnonzero(root == g)
    pts = np.vstack([np.c_[p1[idx], k[idx]], np.c_[p2[idx], k[idx]]])
    # Axis from x, y only: a flat track repeats in several slices
    # (depth of focus), which would tilt a 3D fit; slice is then a
    # least-squares line in the position along that axis.
    c = pts[:, :2].mean(axis=0)
    ax = np.linalg.svd(pts[:, :2] - c, full_matrices=False)[2][0]
    t = (pts[:, :2] - c) @ ax
    if np.ptp(t) > 0:
      slope, icpt = np.polyfit(t, pts[:, 2], 1)
    else:
      slope, icpt = 0.0, pts[:, 2].mean()
    te = np.array([t.min(), t.max()])
    polys.append(np.c_[c + np.outer(te, ax), icpt + slope * te])
  return polys


def fit_line(pts):
  """2-point polyline: x, y principal axis, slice linear in position."""
  c = pts[:, :2].mean(axis=0)
  ax = np.linalg.svd(pts[:, :2] - c, full_matrices=False)[2][0]
  t = (pts[:, :2] - c) @ ax
  if np.ptp(t) > 0:
    slope, icpt = np.polyfit(t, pts[:, 2], 1)
  else:
    slope, icpt = 0.0, pts[:, 2].mean()
  te = np.array([t.min(), t.max()])
  return np.c_[c + np.outer(te, ax), icpt + slope * te]


def oracle_lines(truth, hits):
  """One fitted line per truth track from the hits near it."""
  if not len(hits):
    return []
  tree = cKDTree(hits[:, :2])
  polys = []
  for tr in truth["tracks"]:
    q = np.asarray(tr["polyline"], float)
    if len(q) < 2:
      continue
    idx = set()
    for p, c in zip(q, tree.query_ball_point(q[:, :2], HIT_R_PX)):
      c = np.asarray(c, int)
      idx.update(c[np.abs(hits[c, 2] - p[2]) <= Z_TOL_SLICES].tolist())
    if len(idx) >= 2:
      polys.append(fit_line(hits[sorted(idx)]))
  return polys


def sf_lines(fp, hits, k_min, proposals=()):
  """Seed-follow segments with score >= k_min (cached run); proposals
  are segments (2 x 3) grown first (the hybrid)."""
  if fp.exists():
    z = np.load(fp)
    seg, sig = z["seg"], z["sig"]
  else:
    from module.seedfollow import Finder
    seg, sig = Finder(hits).segments(proposals)
    np.savez_compressed(fp, seg=seg, sig=sig)
  return [seg[:, :, i] for i in np.nonzero(sig >= k_min)[0]]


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
    fp = out / f"{ev.parent.name}_{ev.name}_{name}_poly.npz"
    if name.startswith(HY):
      z = np.load(out / f"{ev.parent.name}_{ev.name}_base_poly.npz")
      base = np.split(z["xyz"], np.cumsum(z["n"])[:-1])
      prop = [pl[k:k + 2] for pl in base for k in range(len(pl) - 1)]
      polys = sf_lines(out / f"{ev.parent.name}_{ev.name}_{HY}_poly.npz",
                       x[keep] - _ORIGIN_OFFSET, s, prop)
    elif name.startswith(SF):
      polys = sf_lines(out / f"{ev.parent.name}_{ev.name}_{SF}_poly.npz",
                       x[keep] - _ORIGIN_OFFSET, s)
    elif fp.exists():
      z = np.load(fp)
      polys = np.split(z["xyz"], np.cumsum(z["n"])[:-1])
    elif name == ORACLE:
      polys = oracle_lines(truth, x[keep] - _ORIGIN_OFFSET)
    elif name in A_METHODS:
      a = a_segments(ev, out)
      mid = (a[:, :2] + a[:, 2:4]) / 2 + _ORIGIN_OFFSET
      a = a[((mid >= lo) & (mid < c + WINDOW_PX)).all(axis=1)]
      if name == "A":
        polys = [np.array([[r[0], r[1], r[4]], [r[2], r[3], r[4]]])
                 for r in a]
      else:
        polys = merge_a(a, truth["physical_dz_um"] / truth["pixel_um"])
    else:
      args = SimpleNamespace(xy_scale=s, z_scale=None)
      sr.WORKERS = DET_WORKERS
      seg, polys = sr.run_bprime(xw, args)
      if name.startswith(SEG1):
        # Stage-1 segments only, as 2-point polylines
        seg = np.asarray(seg)          # (endpoint, xyz, segment)
        polys = [seg[:, :, i] for i in range(seg.shape[2])]
      polys = [p + sh - _ORIGIN_OFFSET for p in polys]
      np.savez_compressed(
        fp, xyz=np.concatenate(polys) if polys else np.zeros((0, 3)),
        n=[len(p) for p in polys])
    c0 = c - _ORIGIN_OFFSET
    hits = x[keep] - _ORIGIN_OFFSET
    for r in score_tracks(truth, polys, hits, c0 - SCORE_PX,
                          c0 + SCORE_PX):
      r.update(dataset=ev.parent.name, event=ev.name, setting=name)
      rows.append(r)
  print(f"{ev.parent.name}/{ev.name}: {len(rows)} rows", flush=True)
  return rows


def summary(df):
  """Means per setting, and per setting x length / dip bin."""
  df = df.copy()
  df["len_bin"] = pd.cut(df.range_um, LEN_BINS_UM, right=False)
  df["dip_bin"] = pd.cut(df.dip_deg, DIP_BINS_DEG, right=False)
  agg = dict(n=("rec", "size"), hit_rec=("hit_rec", "mean"),
             hit_ctl=("hit_ctl", "mean"), rec=("rec", "mean"),
             rec_ctl=("rec_ctl", "mean"), best=("best", "mean"),
             best_good=("best", lambda b: (b >= 0.5).mean()),
             rec_clean=("rec_clean", "mean"),
             n_frag=("n_frag", "mean"), overrun=("overrun", "mean"),
             overrun_sig=("overrun_sig", "mean"))
  out = [df.groupby("setting").agg(**agg)]
  for col in ("len_bin", "dip_bin", "name"):
    out.append(df.groupby(["setting", col], observed=True).agg(**agg))
  return out


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--events", nargs="*", default=None)
  ap.add_argument("--settings", nargs="+",
                  default=["base:1", "xy1.75:1.75"],
                  help="name:xy_scale pairs")
  ap.add_argument("--out", type=Path, default=OUT)
  ap.add_argument("--procs", type=int, default=PROCS,
                  help="events in parallel (B' itself uses DET_WORKERS)")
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
  with ProcessPoolExecutor(args.procs) as pool:
    for f in as_completed([pool.submit(run_event, j) for j in jobs]):
      rows += f.result()
      pd.DataFrame(rows).to_csv(args.out / "tracks.csv", index=False)
  df = pd.DataFrame(rows)
  text = (f"{len(evs)} events, cover {COVER_PX} px / {Z_TOL_SLICES} "
          f"slices / {ANGLE_DEG} deg, control +{CONTROL_PX} px in x, "
          f"far {FAR_PX} px / {FAR_SLICES} slices, hits {HIT_R_PX} px\n")
  for t in summary(df):
    text += t.to_string(float_format="%.3f") + "\n\n"
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
