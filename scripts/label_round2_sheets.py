"""One JPEG sheet per round-2 crop for labelling outside the review
app (e.g. on Google Drive): the overview (<id>.png) on top and every
slice of the 50 um box below in a grid, each tile numbered.

  python scripts/label_round2_sheets.py OUTDIR
"""
import sys
from pathlib import Path

import cv2
import numpy as np

CROPS = Path(__file__).resolve().parents[1] / "results/label_round2/crops"
WIDTH = 1200
COLS = 8
TILE = WIDTH // COLS
GAP = 2
JPEG_QUALITY = 90
FONT_SCALE = 0.5
TEXT_XY = (4, 16)
WHITE = 255


def sheet(cid):
  top = cv2.imread(str(CROPS / f"{cid}.png"), cv2.IMREAD_GRAYSCALE)
  top = cv2.resize(top, (WIDTH, round(top.shape[0] * WIDTH
                                      / top.shape[1])),
                   interpolation=cv2.INTER_AREA)
  sl = sorted((CROPS / cid).glob("s*.png"))
  rows = -(-len(sl) // COLS)
  grid = np.full((rows * TILE, WIDTH), WHITE, np.uint8)
  for i, f in enumerate(sl):
    t = cv2.resize(cv2.imread(str(f), cv2.IMREAD_GRAYSCALE),
                   (TILE - GAP, TILE - GAP), interpolation=cv2.INTER_AREA)
    y, x = (i // COLS) * TILE, (i % COLS) * TILE
    grid[y:y + TILE - GAP, x:x + TILE - GAP] = t
    cv2.putText(grid, f.stem, (x + TEXT_XY[0], y + TEXT_XY[1]),
                cv2.FONT_HERSHEY_SIMPLEX, FONT_SCALE, WHITE, 2)
    cv2.putText(grid, f.stem, (x + TEXT_XY[0], y + TEXT_XY[1]),
                cv2.FONT_HERSHEY_SIMPLEX, FONT_SCALE, 0, 1)
  bar = np.full((GAP * 4, WIDTH), WHITE, np.uint8)
  return np.vstack([top, bar, grid])


def main():
  out = Path(sys.argv[1])
  out.mkdir(parents=True, exist_ok=True)
  for f in sorted(CROPS.glob("*.png")):
    cv2.imwrite(str(out / f"{f.stem}.jpg"), sheet(f.stem),
                [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])


if __name__ == "__main__":
  main()
