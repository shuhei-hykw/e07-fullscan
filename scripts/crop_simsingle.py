"""Sim eval in the specials protocol (Fable round 6, diagnostic 2): one
view, other-view channels zeroed, the full pool (all A + B' top B_TOP),
no presence. Per embedded view, the capture-labelled candidates and a
random N_SAMPLE of the rest are scored; the best capture rank in the
full pool is estimated from the sampled scores and rescaled to N_REF
candidates, as crop_specials.py reports it. If sim stays near the top
here too, the sim-vs-specials gap is domain, not protocol.

  python scripts/crop_simsingle.py --name cropnet_v4
  # -> results/crop_cnn/simsingle_<name>.txt
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import crop_common as cc  # noqa: E402
import crop_eval as ce  # noqa: E402
import oracle_rank as orc  # noqa: E402
import topo_features as tf  # noqa: E402
from module.reader import load_spng  # noqa: E402

N_SAMPLE = 400
N_REF = 5770
LAB = "is_capture_12um"
CUTS = (16, 64, 256)
BATCH = 64
SEED = 20261210
SETS = [f"twoview_v26_nagara30_{s}" for s in ("A", "B")]


def main():
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--name", default="cropnet_v4")
  args = ap.parse_args()
  orc.B_TOP = ce.B_TOP
  dev = torch.device("cuda")
  model = cc.CropNet().to(dev)
  model.load_state_dict(torch.load(ce.OUT / f"{args.name}.pt"))
  model.eval()
  rng = np.random.default_rng(SEED)
  blank = np.zeros((cc.N_SLICES, cc.WIN_PX, cc.WIN_PX), np.uint8)
  res = {"cnn": [], "darkness": [], "n_tracks_max": []}
  for t in SETS:
    d = orc.load(t, f"{t}_emb.parquet").merge(tf.candidates(t),
                                              on=orc.KEY, validate="1:1")
    for ev, g in d.groupby("event"):
      if not g[LAB].any():
        continue
      pos = np.flatnonzero(g[LAB].to_numpy())
      neg = rng.choice(np.flatnonzero(~g[LAB].to_numpy()),
                       min(N_SAMPLE, (~g[LAB]).sum()), replace=False)
      sel = np.r_[pos, neg]
      sp = load_spng(ce.stack_path(t, ev, False))
      z, stack = sp.z_positions(), sp.read_stack()
      p = g[["vx_px", "vy_px", "z_mm"]].to_numpy()[sel]
      sc = []
      for i in range(0, len(p), BATCH):
        x = np.stack([cc.normalise(np.stack([
          cc.cut(stack, c, r, int(np.abs(z - zz).argmin())), blank]))
          for c, r, zz in p[i:i + BATCH]])
        x[:, cc.N_SLICES:] = 0.0
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
          sc.append(model(cc.to_tensor(x).to(dev)).float().cpu().numpy())
      sc = np.concatenate(sc)
      n, frac = len(g), len(neg) / max((~g[LAB]).sum(), 1)
      for col in res:
        v = sc if col == "cnn" else \
          g[col].fillna(-np.inf).to_numpy()[sel]
        best = v[:len(pos)].max()
        above = (v[len(pos):] > best).sum() / frac
        res[col].append((above + 1) * N_REF / n)
      print(t, ev, len(g), [round(r[-1]) for r in res.values()],
            flush=True)
  lines = [f"{args.name}, sim in the specials protocol ({', '.join(SETS)}"
           f"; embedded views with a capture-labelled candidate in the "
           f"pool, one view, full pool A + B' top {ce.B_TOP}, no "
           f"presence): share of views with the capture rescaled rank "
           f"within " + " / ".join(map(str, CUTS))]
  for col, r in res.items():
    r = np.array(r)
    lines.append(f"  {col:13s} n={len(r)} " + " / ".join(
      f"{(r <= k).mean():.2f}" for k in CUTS))
  print("\n".join(lines))
  (ce.OUT / f"simsingle_{args.name}.txt").write_text("\n".join(lines)
                                                     + "\n")


if __name__ == "__main__":
  main()
