"""Stage 1 (no CNN) on the real full scan: recall of the 70 eye-good
stars when only the top 1 % / 5 % of all union candidates of their
views are kept (Fable round 8 metric; unlabelled candidates are taken
as mostly negative, so no new eye labels are needed).

Candidates: every union candidate of the 67 star views, with the
features of features.parquet, blob.parquet and presence.parquet. A
star is matched by candidates within R_UM in xy and DZ_UM in z (as
crop_stars.py); its rank is the best matched candidate's rank. Views
are split in two halves (dev / hold) by a fixed seed; the learned
rankers (logistic, gradient boosting) are fitted on dev with y = 1
for matched candidates, and every ranker is scored on hold (and on
dev for reference). Bootstrap over hold stars gives the spread.

  python scripts/stage1_eval.py
  # -> results/stage1/stage1_eval.txt, candidates.parquet
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

REPO = Path(__file__).resolve().parents[1]
UN = REPO / "results/fullscan_union"
STARS = REPO / "results/real_vertices_good_v6.csv"
OUT = REPO / "results/stage1"
R_UM = 12.0
DZ_UM = 30.0
PX_UM = 0.507
UM_PER_MM = 1000.0
TOPS = (0.01, 0.05, 0.20)
SEED = 20261211
N_BOOT = 1000
FEATS = ["n_tracks_max", "n_slices", "mean_intens", "angle_spread_best",
         "angle_spread_max", "darkness", "edge_px", "z_span_um",
         "dist_other_um", "mult", "n_bp_20px", "blob_thick_px",
         "blob_area_px", "blob_fill", "n_cover", "n_match"]
SINGLE = {"darkness": 1, "n_tracks_max": 1, "review_score": 1,
          "blob_thick_px": -1, "blob_area_px": -1, "n_match": 1}


def load(views):
  u = pd.read_parquet(UN / "union.parquet",
                      columns=["view", "vx_px", "vy_px", "z_mean"])
  keep = u.view.isin(views).to_numpy()
  f = pd.read_parquet(UN / "scores_full.parquet")[keep]
  d = pd.concat([u[keep].reset_index(drop=True),
                 f.drop(columns=["view"]).reset_index(drop=True)], axis=1)
  for name in ("blob", "presence"):
    t = pd.read_parquet(UN / f"{name}.parquet").set_index("union_row")
    d = d.join(t, on="union_row")
  return d


def match(d, st):
  """Star index (or -1) of every candidate."""
  d["star"] = -1
  for i, s in st.iterrows():
    g = d.view == s.view
    dxy = np.hypot(d.vx_px - s.x_px, d.vy_px - s.y_px) * PX_UM
    dz = (d.z_mean - s.z_best_mm).abs() * UM_PER_MM
    d.loc[g & (dxy <= R_UM) & (dz <= DZ_UM), "star"] = i
  return d


def star_frac(d, col, sign):
  """Best rank fraction (rank / candidates in the view) per star."""
  r = (sign * d[col]).fillna(-np.inf).groupby(d.view).rank(
    ascending=False, method="first") / d.groupby("view").view.transform(
      "size")
  return r[d.star >= 0].groupby(d.star[d.star >= 0]).min()


def report(name, fr, n_star, rng):
  fr = fr.reindex(range(n_star)).fillna(np.inf).to_numpy()
  cells = []
  for t in TOPS:
    hit = fr <= t
    bs = [hit[rng.integers(0, len(hit), len(hit))].mean()
          for _ in range(N_BOOT)]
    cells.append(f"{hit.mean():.2f} [{np.percentile(bs, 5):.2f},"
                 f"{np.percentile(bs, 95):.2f}]")
  return f"  {name:16s} " + "  ".join(cells)


def main():
  OUT.mkdir(parents=True, exist_ok=True)
  st = pd.read_csv(STARS)
  d = match(load(set(st.view)), st)
  views = np.array(sorted(st.view.unique()))
  rng = np.random.default_rng(SEED)
  hold_v = set(rng.choice(views, len(views) // 2, replace=False))
  d["hold"] = d.view.isin(hold_v)
  X = d[FEATS].replace([np.inf, -np.inf], np.nan).fillna(0).to_numpy()
  y = (d.star >= 0).to_numpy()
  dev = ~d.hold.to_numpy()
  models = {
    "logistic": make_pipeline(StandardScaler(),
                              LogisticRegression(max_iter=2000)),
    "gboost": HistGradientBoostingClassifier(max_iter=300,
                                             learning_rate=0.05,
                                             random_state=SEED)}
  for name, m in models.items():
    m.fit(X[dev], y[dev])
    d[name] = m.predict_proba(X)[:, 1]
  rankers = dict(SINGLE, logistic=1, gboost=1)
  lines = [f"{len(st)} eye-good stars in {len(views)} views, "
           f"{len(d)} candidates ({d.groupby('view').size().median():.0f}"
           f"/view); star matched by a candidate: "
           f"{d[d.star >= 0].star.nunique()}/{len(st)}",
           "recall of stars kept in the top " + " / ".join(
             f"{t:.0%}" for t in TOPS) + " of their view (90 % "
           "bootstrap); unmatched stars count as misses"]
  for part, mask in (("hold", d.hold), ("dev", ~d.hold)):
    sub = d[mask]
    idx = st.index[st.view.isin(set(sub.view))]
    lines.append(f" {part}: {len(idx)} stars")
    for col, sign in rankers.items():
      fr = star_frac(sub, col, sign)
      fr.index = [list(idx).index(i) for i in fr.index]
      lines.append(report(col, fr, len(idx), rng))
  print("\n".join(lines))
  (OUT / "stage1_eval.txt").write_text("\n".join(lines) + "\n")
  d.to_parquet(OUT / "candidates.parquet", index=False)


if __name__ == "__main__":
  main()
