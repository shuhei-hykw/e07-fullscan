"""Automated second stage on the two-view sim: does vertex topology from
the B' polylines (topo_features.py) cut the K_IN-per-view stage input
down to a few per view while keeping the captures?

Pool: all A + B' top B_TOP by darkness (oracle_rank.load with B_TOP
raised). Stage input: the top K_IN per view by present-first (present
in the other view at dz 30 um, then darkness). Stage score: HGB on the
review + presence features, with and without the topology features,
trained on the embedded captures (is_capture_12um) of the input,
GroupKFold by view pair; the held-out real twins give the chance.
Output: net capture at the final keep K per view (embedded - real),
the retained fraction of input captures, and far-AUC as leak check.

  python scripts/topo_stage.py
  # -> results/sim_eval/topo_stage.txt
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import oracle_rank as orc  # noqa: E402
import topo_features as tf  # noqa: E402

B_TOP = tf.B_TOP
K_INS = (256, 1024)
KS = (1, 2, 4, 8, 16, 32, 64)
LAB = "is_capture_12um"
N_FOLDS = 5
SEED = 20261128
OUT = orc.SIM / "topo_stage.txt"


def load(sets, real):
  parts = []
  for t in sets:
    name = t + ("_real" if real else "")
    d = orc.load(name, f"{t}_{'real' if real else 'emb'}.parquet")
    topo = pd.read_parquet(orc.SIM / f"{name}_topo.parquet")
    d = d.merge(topo, on=orc.KEY, how="left", validate="1:1")
    d["event"] = t + "/" + d.event
    parts.append(d)
  d = pd.concat(parts, ignore_index=True)
  d["pf"] = d.present_dz30 * orc.PRESENT_BONUS + \
    d.groupby("event").darkness.rank(pct=True).fillna(0)
  return d


def hgb():
  return HistGradientBoostingClassifier(
    max_iter=300, learning_rate=0.05, class_weight="balanced",
    random_state=SEED)


def at_k(d, score):
  rk = d.assign(s=score).groupby("event").s.rank(ascending=False,
                                                 method="first")
  best = rk.where(d[LAB]).groupby(d.event).min()
  return best.reindex(sorted(d.event.unique())).fillna(np.inf).to_numpy()


def main():
  orc.B_TOP = B_TOP
  sets = [t for t in orc.TWOVIEW
          if (orc.SIM / f"{t}_topo.parquet").exists()
          and (orc.SIM / f"{t}_real_topo.parquet").exists()]
  emb, real = load(sets, False), load(sets, True)
  base = orc.FEATURES + orc.PRESENCE
  lines = [f"sets {', '.join(sets)}: {emb.event.nunique()} views, pool A "
           f"+ B' top {B_TOP}; label {LAB}; final keep K = "
           + "/".join(map(str, KS))]
  for k_in in K_INS:
    ins = []
    for d in (emb, real):
      r = d.groupby("event").pf.rank(ascending=False, method="first")
      ins.append(d[r <= k_in].reset_index(drop=True))
    e, r = ins
    c_e = e.groupby("event")[LAB].any().mean()
    n_in = c_e - r.groupby("event")[LAB].any().mean()
    lines.append(f"\ninput top {k_in}/view by present-first: net capture "
                 f"{n_in:+.2f} (emb {c_e:.2f})")
    folds = list(GroupKFold(N_FOLDS).split(e, groups=e.group))
    variants = {"present_first": (e.pf.to_numpy(), r.pf.to_numpy())}
    for vname, feats in (("hgb", base), ("hgb+topo", base + tf.COLS)):
      se, sr = np.zeros(len(e)), np.zeros(len(r))
      for tr, te in folds:
        m = hgb().fit(e.iloc[tr][feats].to_numpy(), e[LAB].iloc[tr])
        ev = set(e.event.iloc[te])
        tr_r = r.event.isin(ev).to_numpy()
        se[te] = m.predict_proba(e.iloc[te][feats].to_numpy())[:, 1]
        sr[tr_r] = m.predict_proba(r[tr_r][feats].to_numpy())[:, 1]
      variants[vname] = (se, sr)
    for vname, (se, sr) in variants.items():
      be, br = at_k(e, se), at_k(r, sr)
      far_e, far_r = e.d_cap.to_numpy() > orc.FAR_UM, \
        r.d_cap.to_numpy() > orc.FAR_UM
      auc = roc_auc_score(np.r_[np.ones(far_e.sum()), np.zeros(far_r.sum())],
                          np.r_[se[far_e], sr[far_r]])
      net = [(be <= k).mean() - (br <= k).mean() for k in KS]
      lines.append(f"  {vname:14s} far-AUC {auc:.2f}  net " + " ".join(
        f"{v:+.2f}" for v in net) + "  emb " + " ".join(
        f"{(be <= k).mean():.2f}" for k in KS))
  print("\n".join(lines))
  OUT.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
  main()
