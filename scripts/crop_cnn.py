"""Train the crop CNN on the peer's two-view training crops
(e07-g4-hypernuclei data/crops/<set>, rendered from train_nagara.root on
non-eval train view pairs).

Each sample gives an embedded patch and its exact real twin for both
views (A and B aligned). Item = one window centred within JITTER_PX
(xy) and JITTER_SL (slices) of the capture vertex: the embedded window
is a positive, the real twin at the same window a negative. Optional
hard-negative sets (--hardneg, same format) contribute embedded windows
as negatives. With --view-drop P the other-view channels are zeroed
with probability P in training, so the model also works on one view
(the specials, candidates outside the overlap). The split for early
stopping is by view_a.

  python scripts/crop_cnn.py [--set crops_v26_train] [--hardneg SET]
  # -> results/crop_cnn/<name>.pt, <name>.log
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score
from torch.utils.data import DataLoader, Dataset

import crop_common as cc

REPO = Path(__file__).resolve().parents[1]
CROPS = REPO.parent / "e07-g4-hypernuclei/data/crops"
OUT = REPO / "results/crop_cnn"
JITTER_PX = 24          # = 12 um, the candidate label radius
JITTER_SL = 10         # specials z centring is looser
VAL_FRAC = 0.2
EPOCHS = 25
BATCH = 32
LR = 1e-3
WEIGHT_DECAY = 1e-4
WORKERS = 8
SEED = 20261210


def anchor(meta):
  """Capture vertex, or the anchor (first vertex) of a hard negative."""
  vs = meta["truth_a"]["vertices"]
  return next((v for v in vs if v["type"] == "capture"), vs[0])


class Pairs(Dataset):
  """Items (x, y): embedded windows (y = pos) and real-twin windows."""

  def __init__(self, files, ys, train, seed, view_drop=0.0, twin=True):
    self.files, self.ys, self.train = files, ys, train
    self.twin = twin
    self.view_drop = view_drop
    self.seed = seed
    self.epoch = 0

  def __len__(self):
    return (2 if self.twin else 1) * len(self.files)

  def __getitem__(self, i):
    j, real = (i // 2, i % 2) if self.twin else (i, 0)
    f = self.files[j]
    rng = np.random.default_rng(
      (self.seed, self.epoch if self.train else 0, j))
    meta = json.loads(f.with_suffix(".json").read_text())
    centre = anchor(meta)
    d = np.load(f)
    size = d["real_a"].shape[1]
    col = np.clip(centre["col"] + rng.uniform(-JITTER_PX, JITTER_PX),
                  cc.HALF_PX, size - cc.HALF_PX)
    row = np.clip(centre["row"] + rng.uniform(-JITTER_PX, JITTER_PX),
                  cc.HALF_PX, size - cc.HALF_PX)
    k = centre["slice"] + rng.uniform(-JITTER_SL, JITTER_SL)
    kind = "real" if real else "emb"
    win = np.stack([cc.cut(d[f"{kind}_{v}"], col, row, k) for v in "ab"])
    x = cc.normalise(win)
    if self.train:
      x = cc.augment(x, rng)
      if rng.random() < self.view_drop:
        x = x.copy()
        x[cc.N_SLICES:] = 0.0
    y = 0.0 if real else float(self.ys[j])
    return cc.to_tensor(x), torch.tensor(y)


def val_views(roots):
  """Validation view_a set, drawn from the union of all sets' views."""
  views = np.array(sorted(set().union(
    *(pd.read_csv(r / "index.csv").view_a for r in roots))))
  rng = np.random.default_rng(SEED)
  return set(rng.choice(views, int(len(views) * VAL_FRAC), replace=False))


def kind(npz):
  """negative.kind of a hard-negative sample (None for captures)."""
  meta = json.loads(npz.with_suffix(".json").read_text())
  return (meta.get("negative") or {}).get("kind")


def split(root, val_v, kinds=None, pos_kinds=(), all_pos=False):
  """(train, val), each (files, ys): ys = 1 for captures (all_pos) and
  for hard negatives whose kind is in pos_kinds."""
  idx = pd.read_csv(root / "index.csv")
  files = [root / f"s{s:05d}.npz" for s in idx["sample"]]
  kk = [None if all_pos else kind(f) for f in files]
  if kinds and not all_pos:
    keep = np.array([k in kinds for k in kk])
    idx = idx[keep]
    files = [f for f, k in zip(files, keep) if k]
    kk = [k for k, ok in zip(kk, keep) if ok]
  ys = [1.0 if all_pos or k in pos_kinds else 0.0 for k in kk]
  is_val = idx.view_a.isin(val_v).to_numpy()
  part = [([f for f, v in zip(files, is_val) if v == w],
           [y for y, v in zip(ys, is_val) if v == w]) for w in (0, 1)]
  return part[0], part[1]


def evaluate(model, loader, dev):
  model.eval()
  ys, ss = [], []
  with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
    for x, y in loader:
      ss.append(model(x.to(dev)).float().cpu().numpy())
      ys.append(y.numpy())
  return roc_auc_score(np.concatenate(ys), np.concatenate(ss))


def main():
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--set", default="crops_v26_train",
                  help="capture set (positives); \"\" for none")
  ap.add_argument("--hardneg", default=None)
  ap.add_argument("--hardneg-kinds", nargs="*", default=None,
                  help="keep only these negative.kind values")
  ap.add_argument("--pos-kinds", nargs="*", default=[],
                  help="hard-negative kinds relabelled as positives")
  ap.add_argument("--no-twin", action="store_true",
                  help="drop real-twin windows (rendered vs rendered)")
  ap.add_argument("--pos", nargs="*", default=[],
                  help="extra positive sets (e.g. crops_v27/prong3)")
  ap.add_argument("--neg", nargs="*", default=[],
                  help="extra negative sets (e.g. crops_v27/layer)")
  ap.add_argument("--name", default="cropnet_v1")
  ap.add_argument("--epochs", type=int, default=EPOCHS)
  ap.add_argument("--view-drop", type=float, default=0.0)
  args = ap.parse_args()
  OUT.mkdir(parents=True, exist_ok=True)
  torch.manual_seed(SEED)
  dev = torch.device("cuda")
  roots = ([CROPS / args.set] if args.set else []) + \
    ([CROPS / args.hardneg] if args.hardneg else []) + \
    [CROPS / r for r in args.pos + args.neg]
  val_v = val_views(roots)
  tw = not args.no_twin
  sets, vsets = [], []
  if args.set:
    tr, va = split(CROPS / args.set, val_v, all_pos=True)
    sets.append(Pairs(*tr, True, SEED, args.view_drop, tw))
    vsets.append(Pairs(*va, False, SEED, twin=tw))
  for i, (r, y) in enumerate([(r, 1.0) for r in args.pos]
                             + [(r, 0.0) for r in args.neg]):
    tr, va = split(CROPS / r, val_v, all_pos=True)
    tr, va = (tr[0], [y] * len(tr[0])), (va[0], [y] * len(va[0]))
    sets.append(Pairs(*tr, True, SEED + 2 + i, args.view_drop, tw))
    vsets.append(Pairs(*va, False, SEED + 2 + i, twin=tw))
  if args.hardneg:
    htr, hva = split(CROPS / args.hardneg, val_v, args.hardneg_kinds,
                     tuple(args.pos_kinds))
    sets.append(Pairs(*htr, True, SEED + 1, args.view_drop, tw))
    vsets.append(Pairs(*hva, False, SEED + 1, twin=tw))
  train = torch.utils.data.ConcatDataset(sets)
  val = torch.utils.data.ConcatDataset(vsets)
  dl = DataLoader(train, BATCH, shuffle=True, num_workers=WORKERS,
                  drop_last=True, persistent_workers=False)
  vl = DataLoader(val, BATCH, num_workers=WORKERS)
  model = cc.CropNet().to(dev)
  opt = torch.optim.AdamW(model.parameters(), LR, weight_decay=WEIGHT_DECAY)
  sched = torch.optim.lr_scheduler.OneCycleLR(
    opt, LR, total_steps=args.epochs * len(dl))
  lossf = torch.nn.BCEWithLogitsLoss()
  log = open(OUT / f"{args.name}.log", "w")
  best = -1.0
  print(f"train {len(train)} items, val {len(val)} items "
        f"({len(val_v)} val views)", file=log, flush=True)
  for ep in range(args.epochs):
    for s in sets:
      s.epoch = ep
    model.train()
    t0, tot = time.time(), 0.0
    for x, y in dl:
      with torch.autocast("cuda", dtype=torch.bfloat16):
        loss = lossf(model(x.to(dev)).float(), y.to(dev))
      opt.zero_grad()
      loss.backward()
      opt.step()
      sched.step()
      tot += loss.item()
    auc = evaluate(model, vl, dev)
    msg = (f"epoch {ep} loss {tot / len(dl):.4f} val AUC {auc:.4f} "
           f"{time.time() - t0:.0f} s")
    print(msg, file=log, flush=True)
    if auc > best:
      best = auc
      torch.save(model.state_dict(), OUT / f"{args.name}.pt")
  print(f"best val AUC {best:.4f}", file=log, flush=True)


if __name__ == "__main__":
  main()
