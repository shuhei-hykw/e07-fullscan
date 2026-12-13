"""Image vs hit S/N along the twoview v26 truth tracks (Fable round:
image-level line finder, experiment b).

Each slice of the event window is turned into optical density
OD = -log((I + 1) / (B + 1)), B a BG_SIGMA_PX Gaussian background of
that slice (smooth correction only: no Otsu, no noise removal). A
segment test at centre p, xy direction d, length L and width W is the
mean OD over the L x W box minus the mean OD of the two parallel boxes
OFFSET_PX to each side; the best of the slices round(z) +- DZ_SLICES is
kept. The hit test is the number of export hits in the same box and
slices. Truth segments are consecutive L-long pieces of each signal
track (direction from the polyline); the null is N_NULL random
centres / directions / slices in the scored window, maximised over the
same slices. Both are normalised per event by the null median and MAD,
so values are in null sigmas, and the share of truth segments above the
pooled null quantiles QUANTILES is reported per particle, L and W.

  python scripts/image_track_snr.py DATASET_DIR ... [--events-per-set 10]
  # -> results/image_snr/{segments.csv,summary.txt}
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "results/image_snr"
HITS = REPO / "results/twoview_recall"
BG_SIGMA_PX = 40.0
LENGTHS_PX = (10, 20, 40)
WIDTHS_PX = (2, 6)
OFFSET_PX = 8.0
DZ_SLICES = 2
N_NULL = 6000
QUANTILES = (1e-3, 1e-4)
MAD_TO_SIGMA = 1.4826
SEED = 20261213
PROCS = 4
VIEW_PX = 2048


def od_stack(ev, lo, hi, n_slices):
  """Optical density of the window [lo, hi) for every slice."""
  out = []
  for k in range(n_slices):
    im = np.asarray(Image.open(ev / f"{k:04d}.png"), float)
    im = im[lo[1]:hi[1], lo[0]:hi[0]]
    bg = gaussian_filter(im, BG_SIGMA_PX)
    out.append(-np.log((im + 1.0) / (bg + 1.0)))
  return np.stack(out)


def box_offsets(L, W):
  """(along, across) sample offsets of an L x W box, 1 px spacing."""
  a = np.arange(L) - (L - 1) / 2
  b = np.arange(W) - (W - 1) / 2
  return np.array([(i, j) for i in a for j in b])


def image_stat(od, c, d, z, L, W):
  """Box OD minus side-box OD, best slice; c (k x 2 window px), d unit."""
  n = np.stack([-d[:, 1], d[:, 0]], 1)
  off = box_offsets(L, W)
  best = np.full(len(c), -np.inf)
  for dz in range(-DZ_SLICES, DZ_SLICES + 1):
    s = np.clip(np.round(z).astype(int) + dz, 0, od.shape[0] - 1)
    vals = []
    for side in (0.0, -OFFSET_PX, OFFSET_PX):
      pts = (c[:, None, :] + off[None, :, :1] * d[:, None, :] +
             (off[None, :, 1:] + side) * n[:, None, :])
      coords = np.stack([np.repeat(s[:, None], len(off), 1),
                         pts[..., 1], pts[..., 0]])
      vals.append(map_coordinates(od, coords, order=1,
                                  mode="nearest").mean(axis=1))
    best = np.maximum(best, vals[0] - (vals[1] + vals[2]) / 2)
  return best


def hit_stat(tree, hits, c, d, z, L, W):
  """Hits inside the box (and slices z +- DZ_SLICES)."""
  r = np.hypot(L / 2, W / 2)
  n = np.stack([-d[:, 1], d[:, 0]], 1)
  out = np.zeros(len(c))
  for i, nb in enumerate(tree.query_ball_point(c, r)):
    if not nb:
      continue
    h = hits[nb]
    v = h[:, :2] - c[i]
    ok = ((np.abs(v @ d[i]) <= L / 2) & (np.abs(v @ n[i]) <= W / 2) &
          (np.abs(h[:, 2] - z[i]) <= DZ_SLICES))
    out[i] = ok.sum()
  return out


def truth_segments(truth, lo, hi, L):
  """(centre, unit xy direction, slice, track name) per L-long piece."""
  rows = []
  for tr in truth["tracks"]:
    q = np.asarray(tr["polyline"], float)
    if len(q) < 2:
      continue
    q = q[tv.in_window(q, lo, hi, truth["n_slices"])]
    if len(q) < 2:
      continue
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(q[:, :2], axis=0),
                                            axis=1))]
    for a in np.arange(0.0, s[-1] - L + 1e-9, L):
      i, j = np.searchsorted(s, [a, a + L])
      j = min(j, len(q) - 1)
      v = q[j, :2] - q[i, :2]
      if np.linalg.norm(v) < L / 2:
        continue                          # steep: little xy motion
      rows.append(((q[i, :2] + q[j, :2]) / 2, v / np.linalg.norm(v),
                   (q[i, 2] + q[j, 2]) / 2, tr["name"]))
  return rows


def run_event(job):
  ds, ev, seed = job
  truth = json.loads((ev / "truth.json").read_text())
  v0 = truth["vertices"][0]
  c0 = np.array([v0["col"], v0["row"]])
  size = np.broadcast_to(np.asarray(truth.get("size_px", VIEW_PX), int),
                         (2,))
  wlo = np.maximum(np.floor(c0 - tv.WINDOW_PX), 0).astype(int)
  whi = np.minimum(np.ceil(c0 + tv.WINDOW_PX), size).astype(int)
  od = od_stack(ev, wlo, whi, truth["n_slices"])
  x = np.load(HITS / f"{ds}_{ev.name}_hits.npy").astype(float)
  x -= _ORIGIN_OFFSET
  x = x[((x[:, :2] >= wlo) & (x[:, :2] < whi)).all(axis=1)]
  tree = cKDTree(x[:, :2])
  rng = np.random.default_rng(seed)
  lo, hi = c0 - tv.SCORE_PX, c0 + tv.SCORE_PX
  rows = []
  for L in LENGTHS_PX:
    seg = truth_segments(truth, lo, hi, L)
    nc = rng.uniform(lo, hi, (N_NULL, 2))
    ang = rng.uniform(0, np.pi, N_NULL)
    nd = np.stack([np.cos(ang), np.sin(ang)], 1)
    nz = rng.uniform(DZ_SLICES, truth["n_slices"] - 1 - DZ_SLICES, N_NULL)
    tc = np.array([s[0] for s in seg]).reshape(-1, 2)
    td = np.array([s[1] for s in seg]).reshape(-1, 2)
    tz = np.array([s[2] for s in seg])
    for W in WIDTHS_PX:
      for kind, f in (("image", lambda cc, dd, zz: image_stat(
          od, cc - wlo, dd, zz, L, W)), ("hits", lambda cc, dd, zz:
          hit_stat(tree, x, cc, dd, zz, L, W))):
        null = f(nc, nd, nz)
        med = np.median(null)
        sig = MAD_TO_SIGMA * np.median(np.abs(null - med))
        if sig <= 0:
          sig = null.std() or 1.0
        val = (f(tc, td, tz) - med) / sig if len(seg) else np.zeros(0)
        for v, s in zip(val, seg):
          rows.append({"dataset": ds, "event": ev.name, "kind": kind,
                       "L": L, "W": W, "truth": True, "name": s[3],
                       "snr": v})
        for v in (null - med) / sig:
          rows.append({"dataset": ds, "event": ev.name, "kind": kind,
                       "L": L, "W": W, "truth": False, "name": "",
                       "snr": v})
  print(f"{ds}/{ev.name}: done", flush=True)
  return rows


def summary(d):
  lines = []
  for (kind, L, W), g in d.groupby(["kind", "L", "W"]):
    null = np.sort(g[~g.truth].snr.to_numpy())
    cut = {q: null[int((1 - q) * (len(null) - 1))] for q in QUANTILES}
    t = g[g.truth]
    parts = [f"{kind:5s} L {L:2d} W {W}: n {len(t)}, "
             f"cut(1e-3) {cut[QUANTILES[0]]:.1f} cut(1e-4) "
             f"{cut[QUANTILES[1]]:.1f} sigma"]
    for name, s in t.groupby("name"):
      parts.append(f"  {name:9s} n {len(s):5d} median {s.snr.median():6.1f}"
                   f"  >1e-3 {(s.snr > cut[QUANTILES[0]]).mean():.2f}"
                   f"  >1e-4 {(s.snr > cut[QUANTILES[1]]).mean():.2f}")
    lines += parts
  return "\n".join(lines) + "\n"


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
    rows = [r for o in pool.map(run_event, jobs) for r in o]
  d = pd.DataFrame(rows)
  d.to_csv(args.out / "segments.csv", index=False)
  text = (f"{len(jobs)} events; null {N_NULL} per event and setting; "
          f"OD with {BG_SIGMA_PX} px background; side boxes +-"
          f"{OFFSET_PX} px; best of +-{DZ_SLICES} slices\n")
  text += summary(d)
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
