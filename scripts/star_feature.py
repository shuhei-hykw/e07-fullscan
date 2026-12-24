#!/usr/bin/env python3
"""Do o2 line directions add to the existing score on old eye labels?

The 404 judged crops of method A, good against unclear + bad. Base:
review_score and darkness of the nearest A candidate; added: number of
line directions aimed at the crop (star_causes.RULES). Views are split
even / odd: logistic fits and the choice of one feature on the even
side, one evaluation on the odd side. Metric: share of the good crops in
the top TOP of the ranking; bootstrap over views.

  python scripts/star_feature.py   # -> results/line_stars/feature.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import star_causes as ca                                      # noqa: E402
import star_check as sc                                       # noqa: E402

UNION = sc.REPO / "results/fullscan_union"
CROP = (r"\d+_(?P<view>V\d+_L0_VX\d+_VY\d+_0_058)_n\d+_sl(?P<sl>\d+)_"
        r"z\d+_x(?P<x>\d+)_y(?P<y>\d+)")
PX_UM, SLICE_UM = 0.507, 4.0
MATCH_UM = 10.0
FEATURES = ("ends", "ends + short 30", "all, short 30")
BASE = ["review_score", "darkness"]
TOP = 1 / 3
MIN_GAIN = 0.10
INTERVAL = (5, 95)
N_BOOT = 4000
N_CLASS = 3              # classes of the base score for the overlap check
SEED = 20261224


def load_crops(stage):
  d = pd.concat([pd.read_csv(sc.REPO / "results" / f).assign(
    source=i) for i, f in enumerate(ca.LABELS)], ignore_index=True)
  d = pd.concat([d, d.filename.str.extract(CROP).astype(
    dict(sl=float, x=float, y=float))], axis=1)
  s = pd.read_parquet(UNION / "scores_full.parquet", columns=[
    "union_row", "source", "slice"] + BASE)
  s = s[s.source == "A"].drop(columns="source")
  u = pd.read_parquet(UNION / "union.parquet",
                      columns=["view", "vx_px", "vy_px"])
  u = u[u.view.isin(d.view.unique())]
  c = s.merge(u, left_on="union_row", right_index=True)
  groups = dict(list(c.groupby("view")))
  rows = []
  for r in d.itertuples():
    g = groups[r.view]
    xy = np.hypot(g.vx_px - r.x, g.vy_px - r.y) * PX_UM
    k = np.hypot(xy, (g.slice - r.sl) * SLICE_UM).to_numpy().argmin()
    m = g.iloc[k]
    sz = stage[r.view][1]
    rows.append(dict(dist=xy.iloc[k], dslice=m.slice - r.sl,
                     **{b: m[b] for b in BASE},
                     pz=np.interp(r.sl, np.arange(len(sz)), sz)))
  d = pd.concat([d, pd.DataFrame(rows)], axis=1)
  p = np.array([sc.plate(r.view, np.array([r.x, r.y]), stage)
                for r in d.itertuples()])
  d["px"], d["py"] = p[:, 0], p[:, 1]
  d["good"] = (d.label == "good").astype(int)
  return d


def model():
  return make_pipeline(StandardScaler(), LogisticRegression())


def top_share(score, good):
  k = int(round(TOP * len(score)))
  top = np.argsort(-score, kind="stable")[:k]
  return good[top].sum() / max(good.sum(), 1)


def main() -> int:
  stage = ca.load_stage()
  d = load_crops(stage)
  geo = ca.load_lines(stage)
  aim = [ca.aimed(np.array([r.px, r.py]), r.pz, *geo)
         for r in d.itertuples()]
  for f in FEATURES:
    d[f] = [ca.directions(x.ang[ca.RULES[f](x)]) for x in aim]
  far = d.dist > MATCH_UM
  lines = [f"crops {len(d)}, no A candidate within {MATCH_UM:.0f} um "
           f"{far.sum()} (dropped); |candidate slice - crop slice| "
           f"median {d.dslice[~far].abs().median():.1f}, 90 % "
           f"{d.dslice[~far].abs().quantile(.9):.1f}"]
  d = d[~far].reset_index(drop=True)
  odd = (d.view.str[1:9].astype(int) % 2 == 1).to_numpy()
  ev, od = d[~odd], d[odd].reset_index(drop=True)
  lines.append(f"even {len(ev)} ({ev.good.sum()} good), odd {len(od)} "
               f"({od.good.sum()} good)")
  base = model().fit(ev[BASE], ev.good)
  g = ev.good.to_numpy()
  pick = {}
  lines.append("even side (fitted here): top-third share, AUC")
  for f in (None,) + FEATURES:
    cols = BASE + ([f] if f else [])
    p = model().fit(ev[cols], g).predict_proba(ev[cols])[:, 1]
    pick[f] = (top_share(p, g), roc_auc_score(g, p))
    lines.append(f"  base{' + ' + f if f else '':18s} {pick[f][0]:.2f} "
                 f"{pick[f][1]:.3f}")
  best = max(FEATURES, key=pick.get)
  full = model().fit(ev[BASE + [best]], g)
  g = od.good.to_numpy()
  p0 = base.predict_proba(od[BASE])[:, 1]
  p1 = full.predict_proba(od[BASE + [best]])[:, 1]
  gain = top_share(p1, g) - top_share(p0, g)
  rng = np.random.default_rng(SEED)
  idx = [v for v in od.groupby("view").indices.values()]
  boot = []
  for _ in range(N_BOOT):
    k = np.concatenate([idx[i] for i in
                        rng.integers(0, len(idx), len(idx))])
    boot.append(top_share(p1[k], g[k]) - top_share(p0[k], g[k]))
  lo, hi = np.percentile(boot, INTERVAL)
  verdict = "ADOPT" if gain >= MIN_GAIN and lo > 0 else "NO EVIDENCE"
  lines.append(f"odd side, once: chosen '{best}'\n"
               f"  top-third share of the good: base "
               f"{top_share(p0, g):.2f}, with lines {top_share(p1, g):.2f}"
               f", gain {gain:+.2f} [{lo:+.2f}, {hi:+.2f}] -> {verdict}\n"
               f"  AUC base {roc_auc_score(g, p0):.3f}, with lines "
               f"{roc_auc_score(g, p1):.3f}, lines alone "
               f"{roc_auc_score(g, od[best]):.3f}")
  lines.append("overlap: good share by class of the base score, odd side"
               " (0, 1, >= 2 directions; n)")
  q = pd.qcut(p0, N_CLASS, labels=False, duplicates="drop")
  for c in range(N_CLASS):
    m = od[q == c]
    n = np.minimum(m[best], 2)
    lines.append(f"  class {c}: " + "  ".join(
      f"{m.good[n == i].mean():.2f} ({(n == i).sum()})"
      for i in range(3)))
  s = od.source == 1
  lines.append(f"secondary, sp x nsl set only ({s.sum()}): AUC base "
               f"{roc_auc_score(g[s], p0[s]):.3f}, with lines "
               f"{roc_auc_score(g[s], p1[s]):.3f}")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (sc.st.OUT / "feature.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
