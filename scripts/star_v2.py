#!/usr/bin/env python3
"""Star catalogue v2 from the definition chosen by star_rules.py.

Writes the chosen points (view, position, directions), their overlap
with the old eye labels (15 um x, y; slices ignored) by label, and the
share without an A / B' candidate within 10 / 30 um. --blind draws
random v2 points mixed with decoys moved 40 um; the key goes to
blind_key.csv and is not printed.

  python scripts/star_v2.py            # -> results/star_rules/stars.parquet
  python scripts/star_v2.py --blind    # -> results/star_rules/blind/
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import star_causes as ca                                      # noqa: E402
import star_check as sc                                       # noqa: E402
import star_feature as sf                                     # noqa: E402
import star_rules as ru                                       # noqa: E402

RULE, TOL, MIN_DIRS = "ends+short30", "5/15", 5


def catalogue(stage):
  d = pd.read_parquet(ru.OUT / "points.parquet")
  d = d[(d.rule == RULE) & (d.tol == TOL) & (d.chance == 0) &
        (d.dirs >= MIN_DIRS)].drop(columns=["rule", "tol", "chance"])
  d = d.sort_values("dirs", ascending=False).reset_index(drop=True)
  um = ru.pr.ol.VARIANTS["o2"].um
  d["x_px"], d["y_px"] = d.x_um / um[0], d.y_um / um[1]
  d["slice"], d["arms"], d["crossing"] = d.z_um / um[2], 4, False
  p = [sc.plate(r.view, np.array([r.x_px, r.y_px]), stage)
       for r in d.itertuples()]
  d[["px_um", "py_um"]] = np.array(p)
  d["pz_um"] = [np.interp(r.slice, np.arange(len(stage[r.view][1])),
                          stage[r.view][1]) for r in d.itertuples()]
  return d


def candidates(d, stage):
  """No A / B' candidate near: share, and for points moved 40 um."""
  u = pd.read_parquet(sf.UNION / "union.parquet",
                      columns=["view", "vx_px", "vy_px", "z_mean"])
  q = np.empty((len(u), 2))
  for v, k in u.groupby("view").indices.items():
    q[k] = sc.plate(v, u[["vx_px", "vy_px"]].to_numpy()[k], stage)
  tree, z = cKDTree(q), u.z_mean.to_numpy() * sc.sr.UM_PER_MM
  p, pz = d[["px_um", "py_um"]].to_numpy(), d.pz_um.to_numpy()

  def lone(p):
    return np.array([not (np.abs(z[k] - y) <= sc.CAND_Z_UM).any()
                     for k, y in zip(tree.query_ball_point(
                       p, sc.MATCH_XY_UM), pz)])

  d["no_cand"] = lone(p)
  return np.mean([lone(p + o).mean() for o in sc.shifts()[::4]])


def old_labels(d, stage):
  c = pd.concat([pd.read_csv(sc.REPO / "results" / f) for f in
                 ca.LABELS], ignore_index=True)
  c = pd.concat([c, c.filename.str.extract(sf.CROP).astype(
    dict(sl=float, x=float, y=float))], axis=1)
  p = np.array([sc.plate(r.view, np.array([r.x, r.y]), stage)
                for r in c.itertuples()])
  tree = cKDTree(d[["px_um", "py_um"]])

  def hit(p):
    return np.array([len(k) > 0 for k in tree.query_ball_point(
      p, ru.MATCH_XY_UM)])

  c["hit"] = hit(p)
  g = c.groupby("label").hit.agg(["sum", "size"])
  return g, np.mean([hit(p + o).mean() for o in sc.shifts()])


def main() -> int:
  if "--blind" in sys.argv[1:]:
    sc.st.OUT = ru.OUT
    sc.blind()
    return 0
  stage = ca.load_stage()
  d = catalogue(stage)
  ctl = candidates(d, stage)
  g, gc = old_labels(d, stage)
  d.to_parquet(ru.OUT / "stars.parquet", index=False)
  n = d.dirs.value_counts().sort_index().to_dict()
  text = (f"{len(d)} points, {RULE}, tolerance {TOL}; directions {n}\n"
          f"no A / B' candidate: {d.no_cand.sum()} "
          f"({d.no_cand.mean():.2f}; control {ctl:.2f})\n"
          f"old labels within {ru.MATCH_XY_UM:.0f} um (matched, all):\n"
          f"{g.to_string()}\nany label, control {gc:.3f}\n")
  print(text, end="")
  (ru.OUT / "stars.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
