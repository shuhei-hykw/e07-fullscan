"""Score the crop CNN (crop_cnn.py) on the two-view eval events and
compare it with present-first, as topo_stage.py does.

Per view (each side of each event of oracle_rank.TWOVIEW, embedded and
its real twin): pool all A + B' top B_TOP, stage input = top K_IN by
present-first; a window is cut around every input candidate in this
view and, through pair.json, in the other view (zeros when the point
lies outside the other view). Output: net capture at final K (embedded
- real twin) for present_first, cnn, and cnn + present (present
first, then cnn), and the scores per candidate.

  python scripts/crop_eval.py --name cropnet_v1
  # -> results/crop_cnn/eval_<name>.txt, eval_<name>.parquet
"""
import argparse
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import torch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import crop_common as cc  # noqa: E402
import oracle_rank as orc  # noqa: E402
import topo_features as tf  # noqa: E402
from module.reader import load_spng  # noqa: E402

IMAGES = REPO.parent / "e07-g4-hypernuclei/data/images"
OUT = REPO / "results/crop_cnn"
B_TOP = 5000
K_IN = 256
KS = (1, 2, 4, 8, 16, 32, 64)
LAB = "is_capture_12um"
PROCS = 6
BATCH = 64


def other_side(t):
  return t[:-1] + ("B" if t.endswith("A") else "A")


def stack_path(t, ev, real):
  d = IMAGES / t / ev
  if real:
    return Path(json.loads((d / "truth.json").read_text())
                ["background_view"])
  return d / "image.json"


def inputs(t, real):
  """Top K_IN per event by present-first, with view px and z (mm)."""
  name = t + ("_real" if real else "")
  d = orc.load(name, f"{t}_{'real' if real else 'emb'}.parquet")
  d["pf"] = d.present_dz30 * orc.PRESENT_BONUS + \
    d.groupby("event").darkness.rank(pct=True).fillna(0)
  d = d[d.groupby("event").pf.rank(ascending=False, method="first")
        <= K_IN]
  xyz = tf.candidates(name)
  return d.merge(xyz, on=orc.KEY, validate="1:1")


def windows(job):
  """(2, N, N_SLICES, WIN, WIN) uint8 windows of one view's candidates."""
  t, ev, real, cand = job
  pair = json.loads((IMAGES / t / ev / "pair.json").read_text())
  sign = 1 if pair["this"] == "A" else -1
  this = load_spng(stack_path(t, ev, real))
  other = load_spng(stack_path(other_side(t), ev, real))
  z_this, z_other = this.z_positions(), other.z_positions()
  s_this, s_other = this.read_stack(), other.read_stack()
  out = np.zeros((len(cand), 2, cc.N_SLICES, cc.WIN_PX, cc.WIN_PX),
                 np.uint8)
  valid = np.zeros(len(cand), bool)
  n_sl, n_row, n_col = s_other.shape
  for i, (c, r, z) in enumerate(cand):
    k = int(np.abs(z_this - z).argmin())
    out[i, 0] = cc.cut(s_this, c, r, k)
    c2 = c - sign * pair["dx_px"]
    r2 = r - sign * pair["dy_px"]
    k2 = k + sign * pair["dk_slices"]
    if 0 <= c2 < n_col and 0 <= r2 < n_row:
      out[i, 1] = cc.cut(s_other, c2, r2, k2)
      valid[i] = True
  del z_other
  return t, ev, real, out, valid


def at_k(d, score):
  rk = d.assign(s=score).groupby("event").s.rank(ascending=False,
                                                 method="first")
  best = rk.where(d[LAB]).groupby(d.event).min()
  return best.reindex(sorted(d.event.unique())).fillna(np.inf).to_numpy()


def main():
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--name", default="cropnet_v1")
  ap.add_argument("--sets", nargs="*", default=orc.TWOVIEW)
  args = ap.parse_args()
  orc.B_TOP = B_TOP
  dev = torch.device("cuda")
  model = cc.CropNet().to(dev)
  model.load_state_dict(torch.load(OUT / f"{args.name}.pt"))
  model.eval()
  parts, jobs = [], []
  for t in args.sets:
    for real in (False, True):
      d = inputs(t, real)
      d["set"], d["real"] = t, real
      parts.append(d)
      for ev, g in d.groupby("event"):
        jobs.append((t, ev, real,
                     g[["vx_px", "vy_px", "z_mm"]].to_numpy()))
  d = pd.concat(parts, ignore_index=True)
  key = {(t, ev, real): g.index.to_numpy()
         for (t, ev, real), g in d.groupby(["set", "event", "real"])}
  d["cnn"], d["other_ok"] = np.nan, False
  with Pool(PROCS) as p:
    for n, (t, ev, real, win, valid) in enumerate(
        p.imap_unordered(windows, jobs), 1):
      x = np.stack([cc.normalise(w) for w in win])
      x[~valid, cc.N_SLICES:] = 0.0
      sc = []
      with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        for i in range(0, len(x), BATCH):
          sc.append(model(cc.to_tensor(x[i:i + BATCH]).to(dev))
                    .float().cpu().numpy())
      idx = key[(t, ev, real)]
      d.loc[idx, "cnn"] = np.concatenate(sc)
      d.loc[idx, "other_ok"] = valid
      print(f"{n}/{len(jobs)} {t} {ev} {'real' if real else 'emb'}",
            flush=True)
  d["event"] = d.set + "/" + d.event
  d.drop(columns=["group"]).to_parquet(OUT / f"eval_{args.name}.parquet",
                                       index=False)
  e, r = d[~d.real].reset_index(drop=True), d[d.real].reset_index(drop=True)
  c_e = e.groupby("event")[LAB].any().mean()
  c_r = r.groupby("event")[LAB].any().mean()
  lines = [f"{args.name} on {', '.join(args.sets)}: {e.event.nunique()} "
           f"views; input top {K_IN}/view by present-first (A + B' top "
           f"{B_TOP}); net capture of the input {c_e - c_r:+.2f} (emb "
           f"{c_e:.2f}); other view available for {e.other_ok.mean():.2f}"
           f" of candidates; final K = " + "/".join(map(str, KS))]
  rank = {"present_first": "pf", "cnn": "cnn"}
  e["pf_cnn"] = e.present_dz30 * orc.PRESENT_BONUS + \
    e.groupby("event").cnn.rank(pct=True)
  r["pf_cnn"] = r.present_dz30 * orc.PRESENT_BONUS + \
    r.groupby("event").cnn.rank(pct=True)
  rank["present, then cnn"] = "pf_cnn"
  for vname, col in rank.items():
    be, br = at_k(e, e[col]), at_k(r, r[col])
    lines.append(f"  {vname:18s} net " + " ".join(
      f"{(be <= k).mean() - (br <= k).mean():+.2f}" for k in KS)
      + "  emb " + " ".join(f"{(be <= k).mean():.2f}" for k in KS))
  print("\n".join(lines))
  (OUT / f"eval_{args.name}.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
  main()
