"""Shared pieces of the crop CNN (crop_cnn.py, crop_eval.py): window
geometry, normalisation and the 2.5D network.

A window is WIN_PX x WIN_PX pixels and N_SLICES slices of both views of
a two-view pair, aligned so that the same window coordinates are the
same point (B(col, row, k + dk) = A(col + dx, row + dy, k)). The
network sees the 2 x N_SLICES slices as channels.
"""
import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

WIN_PX = 128
HALF_PX = WIN_PX // 2
N_SLICES = 31
HALF_SL = N_SLICES // 2
N_CH = 2 * N_SLICES
WIDTHS = (64, 96, 128, 192, 256)
DROPOUT = 0.3
EPS = 1.0


ROBUST = False          # set by load_model / crop_cnn --robust
MAD_TO_SIGMA = 1.4826


def normalise(win):
  """(2, N_SLICES, WIN_PX, WIN_PX) uint8 -> float32 channels, per view
  zero centre and unit spread: mean / std, or median / MAD when ROBUST
  (a dark blob then does not squash the tracks)."""
  x = win.astype(np.float32)
  if ROBUST:
    m = np.median(x, axis=(1, 2, 3), keepdims=True)
    s = MAD_TO_SIGMA * np.median(np.abs(x - m), axis=(1, 2, 3),
                                 keepdims=True)
  else:
    m = x.mean(axis=(1, 2, 3), keepdims=True)
    s = x.std(axis=(1, 2, 3), keepdims=True)
  return ((x - m) / (s + EPS)).reshape(N_CH, WIN_PX, WIN_PX)


def load_model(pt, dev):
  """CropNet from <name>.pt; its sidecar <name>.json (if any) sets
  ROBUST for normalise."""
  global ROBUST
  meta = Path(pt).with_suffix(".json")
  ROBUST = bool(json.loads(meta.read_text()).get("robust")) \
    if meta.exists() else False
  model = CropNet().to(dev)
  model.load_state_dict(torch.load(pt))
  model.eval()
  return model


def cut(stack, col, row, k):
  """Window of a full stack (slices, rows, cols) centred on (col, row,
  k), edge-padded where it leaves the stack."""
  c, r, k = int(round(col)), int(round(row)), int(round(k))
  pad = ((HALF_SL, HALF_SL), (HALF_PX, HALF_PX), (HALF_PX, HALF_PX))
  lo = [k - HALF_SL, r - HALF_PX, c - HALF_PX]
  hi = [k + HALF_SL + 1, r + HALF_PX, c + HALF_PX]
  shape = stack.shape
  if all(a >= 0 for a in lo) and all(b <= n for b, n in zip(hi, shape)):
    return stack[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
  sl = tuple(slice(max(a, 0), min(max(b, 0), n))
             for a, b, n in zip(lo, hi, shape))
  sub = stack[sl]
  before = [max(0, -a) for a in lo]
  after = [max(0, b - n) for b, n in zip(hi, shape)]
  if 0 in sub.shape:   # wholly outside the stack: a flat window
    return np.full([b - a for a, b in zip(lo, hi)], int(stack[0].mean()),
                   stack.dtype)
  return np.pad(sub, list(zip(before, after)), mode="edge")


def block(cin, cout, stride):
  return nn.Sequential(
    nn.Conv2d(cin, cout, 3, stride, 1, bias=False), nn.BatchNorm2d(cout),
    nn.ReLU(inplace=True),
    nn.Conv2d(cout, cout, 3, 1, 1, bias=False), nn.BatchNorm2d(cout),
    nn.ReLU(inplace=True))


class CropNet(nn.Module):
  def __init__(self):
    super().__init__()
    layers, cin = [], N_CH
    for i, w in enumerate(WIDTHS):
      layers.append(block(cin, w, 1 if i == 0 else 2))
      cin = w
    self.body = nn.Sequential(*layers)
    self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(),
                              nn.Dropout(DROPOUT), nn.Linear(cin, 1))

  def forward(self, x):
    return self.head(self.body(x)).squeeze(1)


def augment(x, rng):
  """Random flips (x, y and slice order of each view) and 90-degree
  rotation of a (C, H, W) array."""
  if rng.random() < 0.5:
    x = x.reshape(2, N_SLICES, WIN_PX, WIN_PX)[:, ::-1].reshape(
      N_CH, WIN_PX, WIN_PX)
  if rng.random() < 0.5:
    x = x[:, :, ::-1]
  if rng.random() < 0.5:
    x = x[:, ::-1, :]
  return np.rot90(x, rng.integers(4), axes=(1, 2))


def to_tensor(x):
  return torch.from_numpy(np.ascontiguousarray(x))
