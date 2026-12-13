#!/usr/bin/env python3
"""Upper bound for thin tracks: hits along the known 3D truth path.

For every twoview signal track, the truth polyline inside the scored
window is cut into pieces of 3D length L_UM (25 / 50 / 100 um). The
statistic is the number of hits within R_XY_UM of the piece in x, y and
DZ_SLICES of its slice, after shifting the piece by the track's median
hit z offset (hits within R_XY_UM and ZFIT_SLICES of the whole track).
Null: the same piece rotated about z by a random angle, moved to a
random centre in the scored window and shifted by a random number of
slices (kept inside the stack), redrawn while it passes within
EXCL_UM (x, y) of any signal truth track, so the null does not sample
the signal itself. Each truth piece gets the empirical p-value of its
count in the null of its event and length; the summary gives the
share of truth pieces with p below 1e-3 / 1e-4 / 1e-5 (N_NULL per
event, so 1e-4 and below rest on few null samples per event).

--side subtracts the local background: the statistic becomes the
tube count minus the mean count of the two copies shifted by
+-SIDE_UM in x, y perpendicular to the piece (same slices).

--cover replaces the hit count by the number of BIN_UM path bins that
hold at least one tube hit, so a dense clump crossed by the path counts
once per bin instead of once per hit.

--null-rotate counts the null pieces on a copy of the hits where every
TILE_UM tile is rotated about its centre (line_null.rotate_tiles), so
real background tracks no longer form the null tail: the null then
measures chance alignments only.

--hits picks the hit set: "prod" (the cached production hits, after
the classifier denoising) or a directory of export_rich.py outputs
(e.g. results/export_rich_raw, denoising off).

  python scripts/long_tube_snr.py DATASET_DIR [...] --events-per-set 10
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
from line_null import rotate_tiles                            # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402

REPO = Path(__file__).resolve().parents[1]
PROD = REPO / "results/twoview_recall"
OUT = REPO / "results/long_tube_snr"
L_UM = (25.0, 50.0, 100.0)
R_XY_UM = 1.5
DZ_SLICES = 2.0
ZFIT_SLICES = 4.0
STEP_UM = 1.0
EXCL_UM = 5.0
SIDE_UM = 5.0
TILE_UM = 15.0
BIN_UM = 2.5
MAX_DRAWS = 100
N_NULL = 6000
QUANTILES = (1e-3, 1e-4, 1e-5)
SEED = 20261214
PROCS = 10


def load_hits(ds, ev, hits_dir):
  if hits_dir is None:
    x = np.load(PROD / f"{ds}_{ev}_hits.npy").astype(float)
  else:
    x = np.load(hits_dir / f"{ds}_{ev}_rich.npy")[:, :3].astype(float)
  return x - _ORIGIN_OFFSET


def resample(q, um, step_um):
  """Points every step_um of 3D length along polyline q (px, slice)."""
  s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(q * um, axis=0),
                                          axis=1))]
  t = np.arange(0.0, s[-1], step_um)
  return np.stack([np.interp(t, s, q[:, k]) for k in range(3)], 1), t


def count(tree, x, pts, r_px, cover=False):
  """Hits within r_px in x, y and DZ_SLICES in slice of any point, or
  (cover) the number of BIN_UM bins of pts with such a hit."""
  hit, bins = set(), set()
  per_bin = max(int(round(BIN_UM / STEP_UM)), 1)
  for i, (p, nb) in enumerate(zip(pts, tree.query_ball_point(pts[:, :2],
                                                              r_px))):
    for k in nb:
      if abs(x[k, 2] - p[2]) <= DZ_SLICES:
        hit.add(k)
        bins.add(i // per_bin)
  return len(bins) if cover else len(hit)


def side_count(tree, x, pts, r_px, side_px):
  """Tube count minus the mean of the two side tubes at +-side_px."""
  d = np.gradient(pts[:, :2], axis=0)
  d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
  nrm = np.stack([-d[:, 1], d[:, 0]], 1)
  n0 = count(tree, x, pts, r_px)
  sides = []
  for sgn in (-1.0, 1.0):
    q = pts.copy()
    q[:, :2] += sgn * side_px * nrm
    sides.append(count(tree, x, q, r_px))
  return n0 - 0.5 * sum(sides)


def z_offset(tree, x, q, r_px):
  dz = []
  for p, nb in zip(q, tree.query_ball_point(q[:, :2], r_px)):
    dz += [x[k, 2] - p[2] for k in nb if abs(x[k, 2] - p[2]) <= ZFIT_SLICES]
  return float(np.median(dz)) if dz else 0.0


def run_event(job):
  ds, ev, seed, hits_dir, side, null_rotate, cover = job
  truth = json.loads((ev / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  n_sl = truth["n_slices"]
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  lo, hi = c - tv.SCORE_PX, c + tv.SCORE_PX
  x = load_hits(ds, ev.name, hits_dir)
  x = x[((x[:, :2] >= lo - tv.SCORE_PX) &
         (x[:, :2] < hi + tv.SCORE_PX)).all(axis=1)]
  tree = cKDTree(x[:, :2])
  r_px = R_XY_UM / um[0]
  rng = np.random.default_rng(seed)
  rows = []
  pieces = {L: [] for L in L_UM}
  allq = [np.asarray(tr["polyline"], float) for tr in truth["tracks"]]
  allq = np.concatenate([q for q in allq if len(q)])
  ttree = cKDTree(allq[:, :2])
  excl_px = EXCL_UM / um[0]
  xn = rotate_tiles(x, rng, um, TILE_UM) if null_rotate else x
  tn = cKDTree(xn[:, :2]) if null_rotate else tree

  def stat(p, t=tree, h=x):
    if side:
      return side_count(t, h, p, r_px, SIDE_UM / um[0])
    return count(t, h, p, r_px, cover)
  for tr in truth["tracks"]:
    q = np.asarray(tr["polyline"], float)
    if len(q) < 2:
      continue
    q = q[tv.in_window(q, lo, hi, n_sl)]
    if len(q) < 2:
      continue
    pts, t = resample(q, um, STEP_UM)
    pts[:, 2] += z_offset(tree, x, pts, r_px)
    for L in L_UM:
      for a in np.arange(0.0, t[-1] - L + 1e-9, L):
        seg = pts[(t >= a) & (t < a + L)]
        rows.append({"dataset": ds, "event": ev.name, "L": L,
                     "truth": True, "name": tr["name"],
                     "n": stat(seg)})
        pieces[L].append(seg)
  for L, segs in pieces.items():
    if not segs:
      continue
    for k in range(N_NULL):
      seg = segs[rng.integers(len(segs))]
      m = seg.mean(axis=0)
      p = seg.copy()
      for _ in range(MAX_DRAWS):
        a = rng.uniform(0, 2 * np.pi)
        rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        p[:, :2] = (seg[:, :2] - m[:2]) @ rot.T + rng.uniform(lo, hi)
        if not any(ttree.query_ball_point(p[:, :2], excl_px)):
          break
      zr = (p[:, 2].min(), p[:, 2].max())
      p[:, 2] += rng.uniform(-zr[0], n_sl - 1 - zr[1]) \
        if zr[1] - zr[0] < n_sl - 1 else 0.0
      rows.append({"dataset": ds, "event": ev.name, "L": L,
                   "truth": False, "name": "", "n": stat(p, tn, xn)})
  print(f"{ds}/{ev.name}: done", flush=True)
  return rows


def summary(d):
  """Share of truth pieces whose per-event empirical null p-value is
  below each QUANTILES level (integer counts with many zeros make a
  median / MAD scale unusable)."""
  out = []
  for _, g in d.groupby(["dataset", "event", "L"]):
    nu = np.sort(g[~g.truth].n.to_numpy())
    t = g[g.truth]
    p = 1.0 - np.searchsorted(nu, t.n.to_numpy(), side="left") / len(nu)
    out.append(t.assign(p=p))
  t = pd.concat(out)
  lines = []
  for L, g in t.groupby("L"):
    lines.append(f"L {L:.0f} um (null {N_NULL} per event)")
    for name, s in g.groupby("name"):
      lines.append(f"  {name:9s} n {len(s):5d} median hits "
                   f"{s.n.median():6.1f}" + "".join(
                     f"  p<{q:g} {(s.p < q).mean():.2f}"
                     for q in QUANTILES))
  return "\n".join(lines) + "\n"


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--events-per-set", type=int, default=10)
  ap.add_argument("--hits", default="prod")
  ap.add_argument("--side", action="store_true")
  ap.add_argument("--null-rotate", action="store_true")
  ap.add_argument("--cover", action="store_true")
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  hits_dir = None if args.hits == "prod" else Path(args.hits)
  args.out.mkdir(parents=True, exist_ok=True)
  jobs = []
  for d in args.datasets:
    evs = sorted(e for e in d.glob("ev*") if e.is_dir())
    jobs += [(d.name, e, SEED + i, hits_dir, args.side, args.null_rotate,
              args.cover) for i, e in
             enumerate(evs[:args.events_per_set])]
  with ProcessPoolExecutor(PROCS) as pool:
    rows = [r for o in pool.map(run_event, jobs) for r in o]
  d = pd.DataFrame(rows)
  d.to_csv(args.out / "pieces.csv", index=False)
  text = (f"{len(jobs)} events; hits {args.hits}; side {args.side}; "
          f"null rotate {args.null_rotate}; cover {args.cover}; "
          f"tube {R_XY_UM} um, "
          f"+-{DZ_SLICES} slices\n") + summary(d)
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
