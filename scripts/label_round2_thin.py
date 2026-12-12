"""Round-2 labelling sheets with thin projections: instead of the
minimum over all slices, the top row shows the minimum over the
detected candidate's slice +- HALF_SLAB slices (150 um context and
the 50 um box), so tracks far above or below do not cross the vertex
in projection. The candidate slice is the display view's slice nearest
to the detected z (key.csv z_mm; stage z is absolute, so it carries
over to the neighbouring display view). The bottom grid shows every
slice; the slab slices are framed. Landscape layout for a monitor
(HEIGHT tall): the two projections stacked on the left, the slice grid
(COLS columns) on the right.

  python scripts/label_round2_thin.py OUTDIR [ID ...]
"""
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import label_round2 as lr  # noqa: E402

KEY = lr.OUT / "key.csv"
HALF_SLAB = 3
HEIGHT = 1080
PANEL = HEIGHT // 2
COLS = 10
GAP = 2
FRAME = 4
JPEG_QUALITY = 90
FONT_SCALE = 0.5
TEXT_XY = (4, 16)
WHITE = 255
PROCS = 8


def label(img, text, x, y):
  for col, th in ((WHITE, 2), (0, 1)):
    cv2.putText(img, text, (x + TEXT_XY[0], y + TEXT_XY[1]),
                cv2.FONT_HERSHEY_SIMPLEX, FONT_SCALE, col, th)


def sheet(stack, z, row):
  crop_px = int(round(lr.CROP_UM / lr.UM_PER_PX)) | 1
  ctx_px = int(round(lr.CONTEXT_UM / lr.UM_PER_PX)) | 1
  cx, cy = row.display_x_px, row.display_y_px
  det = np.stack([lr._crop(s, cx, cy, crop_px) for s in stack])
  k = int(np.abs(z - row.z_mm).argmin())
  a, b = max(k - HALF_SLAB, 0), min(k + HALF_SLAB + 1, len(stack))
  lo, hi = np.nanpercentile(det, lr.STRETCH_PCT)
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
  rows = -(-len(det) // COLS)
  tile = HEIGHT // rows
  grid = np.full((HEIGHT, COLS * tile), WHITE, np.uint8)
  for i, d in enumerate(det):
    t = cv2.resize(lr._grey(d, lo, hi, 1), (tile - GAP, tile - GAP),
                   interpolation=cv2.INTER_AREA)
    y, x = (i // COLS) * tile, (i % COLS) * tile
    grid[y:y + tile - GAP, x:x + tile - GAP] = t
    if a <= i < b:
      cv2.rectangle(grid, (x, y), (x + tile - GAP - 1, y + tile - GAP - 1),
                    0, FRAME)
    label(grid, f"s{i:02d}", x, y)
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
