"""Round-2 labelling sheets with thin projections (Fable advice,
2026-12-12): the centre slice is the darkest slice of the box centre
(radius CORE_UM, smoothed over SMOOTH slices) within SEARCH slices of
the detected z (key.csv z_mm, nearest display-view slice; stage z is
absolute), kept at the detected slice when that minimum is shallower
than MIN_GAIN grey levels. Left: minimum over centre +- HALF_SLAB
slices (about one grain depth FWHM) for the 150 um context and the
50 um box. Right: the single slices centre +- SHOW (the slab framed,
the detected slice marked "det").

  python scripts/label_round2_thin.py OUTDIR [ID ...]
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import label_round2 as lr  # noqa: E402

KEY = lr.OUT / "key.csv"
HALF_SLAB = 2
SEARCH = 6
SHOW = 8
CORE_UM = 5.0
SMOOTH = 3
CORE_PCT = 5
MIN_GAIN = 3.0
HEIGHT = 1080
PANEL = HEIGHT // 2
COLS = 6
GAP = 2
FRAME = 4
JPEG_QUALITY = 90
FONT_SCALE = 0.5
TEXT_XY = (4, 16)
WHITE = 255
PROCS = 8


def centre(det, kdet):
  """Darkest slice of the box centre within SEARCH of kdet."""
  n = det.shape[1]
  r = int(round(CORE_UM / lr.UM_PER_PX))
  yy, xx = np.ogrid[:n, :n]
  core = (yy - n // 2) ** 2 + (xx - n // 2) ** 2 <= r * r
  prof = uniform_filter1d(
    np.array([np.nanpercentile(d[core], CORE_PCT) for d in det]), SMOOTH)
  a, b = max(kdet - SEARCH, 0), min(kdet + SEARCH + 1, len(det))
  k = a + int(np.argmin(prof[a:b]))
  return k if prof[kdet] - prof[k] >= MIN_GAIN else kdet


def label(img, text, x, y):
  for col, th in ((WHITE, 2), (0, 1)):
    cv2.putText(img, text, (x + TEXT_XY[0], y + TEXT_XY[1]),
                cv2.FONT_HERSHEY_SIMPLEX, FONT_SCALE, col, th)


def sheet(stack, z, row):
  crop_px = int(round(lr.CROP_UM / lr.UM_PER_PX)) | 1
  ctx_px = int(round(lr.CONTEXT_UM / lr.UM_PER_PX)) | 1
  cx, cy = row.display_x_px, row.display_y_px
  det = np.stack([lr._crop(s, cx, cy, crop_px) for s in stack])
  kdet = int(np.abs(z - row.z_mm).argmin())
  lo, hi = np.nanpercentile(det, lr.STRETCH_PCT)
  k = centre(det, kdet)
  a, b = max(k - HALF_SLAB, 0), min(k + HALF_SLAB + 1, len(stack))
  ctx = np.fmin.reduce([lr._crop(s, cx, cy, ctx_px) for s in stack[a:b]])
  c = lr._grey(ctx, *np.nanpercentile(ctx, lr.STRETCH_PCT),
               lr.CONTEXT_SCALE)
  p = (ctx_px - crop_px) // 2 * lr.CONTEXT_SCALE
  q = p + crop_px * lr.CONTEXT_SCALE
  cv2.rectangle(c, (p, p), (q, q), WHITE, 1)
  mip = lr._grey(np.fmin.reduce(det[a:b]), lo, hi, lr.UPSCALE)
  left = np.vstack([cv2.resize(im, (PANEL, PANEL),
                               interpolation=cv2.INTER_AREA)
                    for im in (c, mip)])
  label(left, f"s{a:02d}-s{b - 1:02d}", 0, 0)
  show = range(max(k - SHOW, 0), min(k + SHOW + 1, len(det)))
  rows = -(-(2 * SHOW + 1) // COLS)
  tile = HEIGHT // rows
  grid = np.full((HEIGHT, COLS * tile), WHITE, np.uint8)
  for n, i in enumerate(show):
    t = cv2.resize(lr._grey(det[i], lo, hi, 1), (tile - GAP, tile - GAP),
                   interpolation=cv2.INTER_AREA)
    y, x = (n // COLS) * tile, (n % COLS) * tile
    grid[y:y + tile - GAP, x:x + tile - GAP] = t
    if a <= i < b:
      cv2.rectangle(grid, (x, y), (x + tile - GAP - 1, y + tile - GAP - 1),
                    0, FRAME)
    label(grid, f"s{i:02d}" + (" det" if i == kdet else ""), x, y)
  bar = np.full((HEIGHT, GAP * 4), WHITE, np.uint8)
  return np.hstack([left, bar, grid])


def job(args):
  view, recs, out = args
  img = lr.load_spng(lr.VIEWS / f"{view}.json")
  stack, z = img.read_stack(), img.z_positions()
  for row in (pd.Series(r) for r in recs):
    cv2.imwrite(str(out / f"{row.crop_id}.jpg"), sheet(stack, z, row),
                [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
  return len(recs)


def main():
  out = Path(sys.argv[1])
  out.mkdir(parents=True, exist_ok=True)
  key = pd.read_csv(KEY, dtype={"crop_id": str, "repeat_of": str})
  if len(sys.argv) > 2:
    key = key[key.crop_id.isin(sys.argv[2:])]
  jobs = [(v, g.to_dict("records"), out)
          for v, g in key.groupby("display_view")]
  with Pool(PROCS) as pool:
    print(sum(pool.imap_unordered(job, jobs)), "sheets in", out)


if __name__ == "__main__":
  main()
