"""Real-data check of the crop CNN on the eye-labelled full-scan vertex
crops: good (physical vertex / star) against bad (junk, fake crossing).

Labels: results/vertex_crops_v6_sp_nsl_labels.csv (good / bad /
unclear) and results/vertex_crops_v6_labels.csv (all bad). The window
is centred on the crop's (x, y) and display slice (sl) for both classes,
so no refined position of the goods leaks in. The other view comes
from the neighbour as in crop_stars.py. Reports ROC AUC of the CNN and
of the candidate size n (from the crop name) for good vs bad, within
the sp_nsl set and against all bad.

  python scripts/crop_realab.py --name cropnet_v10
  # -> results/crop_cnn/realab_<name>.txt
"""
import argparse
import re
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import crop_common as cc  # noqa: E402
import crop_stars as cs  # noqa: E402
from module.reader import load_spng  # noqa: E402

LABELS = {"sp_nsl": REPO / "results/vertex_crops_v6_sp_nsl_labels.csv",
          "all_bad": REPO / "results/vertex_crops_v6_labels.csv"}
NAME_RE = re.compile(r"\d+_(V\d+_L0_VX\d+_VY\d+_0_058)_n(\d+)_sl(\d+)"
                     r"_z\d+_x(\d+)_y(\d+)")
OUT = REPO / "results/crop_cnn"
PROCS = 6
BATCH = 64


def load_labels():
  rows = []
  for src, path in LABELS.items():
    for f, lab in pd.read_csv(path)[["filename", "label"]].itertuples(
        index=False):
      v, n, sl, x, y = NAME_RE.match(f).groups()
      rows.append(dict(src=src, label=lab, view=v, n=int(n),
                       sl=int(sl), x=float(x), y=float(y)))
  return pd.DataFrame(rows)


def job(args):
  view, g = args
  z = load_spng(cs.VIEWS / f"{view}.json").z_positions()
  cand = [(x, y, z[sl]) for x, y, sl in g]
  return cs.windows((view, cand))


def main():
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--name", required=True)
  args = ap.parse_args()
  d = load_labels()
  dev = torch.device("cuda")
  model = cc.CropNet().to(dev)
  model.load_state_dict(torch.load(OUT / f"{args.name}.pt"))
  model.eval()
  d["cnn"] = np.nan
  groups = {v: g for v, g in d.groupby("view")}
  jobs = [(v, g[["x", "y", "sl"]].to_numpy().astype(object).tolist())
          for v, g in groups.items()]
  for j in jobs:
    j[1][:] = [(x, y, int(sl)) for x, y, sl in j[1]]
  with Pool(PROCS) as pool:
    for view, win, valid in pool.imap_unordered(job, jobs):
      x = np.stack([cc.normalise(w) for w in win])
      x[~valid, cc.N_SLICES:] = 0.0
      sc = []
      with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        for i in range(0, len(x), BATCH):
          sc.append(model(cc.to_tensor(x[i:i + BATCH]).to(dev))
                    .float().cpu().numpy())
      d.loc[groups[view].index, "cnn"] = np.concatenate(sc)
  good = d[d.label == "good"]
  lines = [f"{args.name}: ROC AUC good vs bad (n = candidate size from "
           f"the crop name)"]
  for tag, bad in (("sp_nsl bad", d[(d.src == "sp_nsl")
                                     & (d.label == "bad")]),
                   ("all bad", d[d.label == "bad"])):
    t = pd.concat([good, bad])
    y = (t.label == "good").to_numpy()
    lines.append(f"  {tag:10s} {len(good)} vs {len(bad)}: cnn "
                 f"{roc_auc_score(y, t.cnn):.3f}  n "
                 f"{roc_auc_score(y, t.n):.3f}")
  print("\n".join(lines))
  (OUT / f"realab_{args.name}.txt").write_text("\n".join(lines) + "\n")
  d.to_parquet(OUT / f"realab_{args.name}.parquet", index=False)


if __name__ == "__main__":
  main()
