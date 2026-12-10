"""Real Xi-capture check of the crop CNN: the 9 known special events
(results/specials_0507, gt.json; single-view crops, so the other-view
channels are zero and the model must be trained with --view-drop).

Every candidate of the crop (all A + all B', specials_0507 features) is
scored; the event is found by candidates within TOL_UM in xy and whose
stage z interval is within TOL_Z_UM of the clicked vertex (as
special_realism.py). Reports the best rank of such a candidate under
CNN, darkness and n_tracks_max, the number of candidates, and the rank
rescaled to N_REF candidates per view (the two-view eval pool size).

  python scripts/crop_specials.py --name cropnet_v3
  # -> results/crop_cnn/specials_<name>.txt
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import crop_common as cc  # noqa: E402
from module.reader import load_spng  # noqa: E402

SIM = REPO / "results/sim_eval"
SPECIALS = REPO / "results/specials_0507"
OUT = REPO / "results/crop_cnn"
TOL_UM = 15.0
TOL_Z_UM = 30.0
PX_UM = 0.507
UM_PER_MM = 1000.0
N_REF = 5770      # all A (~770) + B' top 5000 per view
BATCH = 64
Z_ORDER = -1   # full-scan stacks have z decreasing with slice index


def candidates():
  parts = []
  for src, file in (("A", "methodA_production"), ("Bprime", "bprime")):
    c = pd.read_csv(SIM / f"specials_0507_{file}.csv",
                    usecols=["event", "vx_px", "vy_px", "z_mean", "z_min",
                             "z_max"])
    c["cand_id"] = c.groupby("event").cumcount()
    c["source"] = src
    parts.append(c)
  c = pd.concat(parts)
  f = pd.read_parquet(SIM / "specials_0507_features.parquet",
                      columns=["event", "source", "cand_id", "darkness",
                               "n_tracks_max"])
  return f.merge(c, on=["event", "source", "cand_id"], validate="1:1")


def main():
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--name", default="cropnet_v3")
  ap.add_argument("--z-order", type=int, default=Z_ORDER,
                  help="slice order to present (-1: z decreasing as in "
                  "the full-scan training stacks; 0: as stored)")
  args = ap.parse_args()
  dev = torch.device("cuda")
  model = cc.CropNet().to(dev)
  model.load_state_dict(torch.load(OUT / f"{args.name}.pt"))
  model.eval()
  d = candidates()
  lines = [f"{args.name} on the specials (one view, other view zeroed, "
           f"z order {args.z_order}): "
           f"best rank of a candidate within {TOL_UM:g} um / "
           f"{TOL_Z_UM:g} um; rescaled = rank x {N_REF} / N",
           f"  {'event':9s} {'N':>6s} {'n_near':>6s}  "
           f"{'cnn':>13s} {'darkness':>13s} {'n_tracks':>13s}"]
  for ev, g in d.groupby("event"):
    gt = json.loads((SPECIALS / ev / "gt.json").read_text())
    sp = load_spng(SPECIALS / ev / "image.json")
    z, stack = sp.z_positions(), sp.read_stack()
    if args.z_order and np.sign(np.diff(z).mean()) != args.z_order:
      z, stack = z[::-1], stack[::-1]   # training stacks: z decreasing
    pos = g[["vx_px", "vy_px", "z_mean"]].to_numpy()
    blank = np.zeros((cc.N_SLICES, cc.WIN_PX, cc.WIN_PX), np.uint8)
    sc = []
    for i in range(0, len(pos), BATCH):
      x = np.stack([cc.normalise(np.stack([
        cc.cut(stack, c, r, int(np.abs(z - zz).argmin())), blank]))
        for c, r, zz in pos[i:i + BATCH]])
      x[:, cc.N_SLICES:] = 0.0
      with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        sc.append(model(cc.to_tensor(x).to(dev)).float().cpu().numpy())
    g = g.assign(cnn=np.concatenate(sc))
    dxy = np.hypot(g.vx_px - gt["vx"], g.vy_px - gt["vy"]) * PX_UM
    lo = np.minimum(g.z_min, g.z_max).fillna(g.z_mean)
    hi = np.maximum(g.z_min, g.z_max).fillna(g.z_mean)
    dz = np.maximum(lo - gt["z_mm"], gt["z_mm"] - hi).clip(lower=0)
    near = ((dxy <= TOL_UM) & (dz * UM_PER_MM <= TOL_Z_UM)).to_numpy()
    row = f"  {ev:9s} {len(g):6d} {near.sum():6d} "
    for col in ("cnn", "darkness", "n_tracks_max"):
      rk = g[col].fillna(-np.inf).rank(ascending=False, method="first")
      b = rk[near].min() if near.any() else np.inf
      row += f" {b:6.0f} ({b * N_REF / len(g):5.0f})"
    lines.append(row)
    print(lines[-1], flush=True)
  tag = "" if args.z_order == Z_ORDER else f"_zorder{args.z_order}"
  (OUT / f"specials_{args.name}{tag}.txt").write_text("\n".join(lines) + "\n")
  print("\n".join(lines))


if __name__ == "__main__":
  main()
