#!/usr/bin/env python3
"""Star catalogue (line_stars) against known stars and old candidates.

Known stars: the eye-judged good stars found by method A, so the first
table is the share of A-found stars also in the o2 catalogue, not a
recall. A match is within MATCH_XY_UM and MATCH_Z_UM on the plate;
controls move the point by SHIFT_UM. The second table counts catalogue
stars without an A / B' candidate nearby, and by the darkness rank of
the best matching candidate in their own view.

--blind draws 4-arm points mixed with shifted decoys in random order as
contact sheets; the key goes to blind_key.csv and is not printed.

  python scripts/star_check.py            # -> check.txt, stars_plate
  python scripts/star_check.py --whole    # the same for line_stars_whole
  python scripts/star_check.py --blind    # -> blind/
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import line_stars as st                                       # noqa: E402
import segment_repro as sr                                    # noqa: E402
import star_sheets as sh                                      # noqa: E402

REPO = sr.REPO
KNOWN = REPO / "results/real_vertices_good_v6.csv"
UNION = REPO / "results/fullscan_union/union.parquet"
FEATURES = REPO / "results/fullscan_union/features.parquet"
VIEWS = REPO / "results/fullscan_oriented/views"
B_TOP = 770
MATCH_XY_UM, MATCH_Z_UM = 10.0, 15.0
CAND_Z_UM = 30.0
SHIFT_UM = 40.0
N_SHIFT = 8
ARMS = (3, 4, 5)
RANKS = (16, 256)
N_BLIND, N_DECOY = 40, 10
PER_SHEET = 25
SEED = 20261225


def plate(view, px, stage):
  return stage[view][0] + (px - sr.CENTRE_PX) @ sr.PX_TO_UM.T


def shifts():
  f = 2 * np.pi * np.arange(N_SHIFT) / N_SHIFT
  return SHIFT_UM * np.c_[np.cos(f), np.sin(f)]


def matched(q, z, tree, zt, dz):
  """Bool per point: a tree point within the match box."""
  return np.array([bool(len(k)) and bool(
    (np.abs(zt[k] - zz) <= dz).any()) for k, zz in zip(
      tree.query_ball_point(q, MATCH_XY_UM), z)])


def wilson(k, n):
  """68 % Wilson interval."""
  p = k / n
  c, h = (p + 0.5 / n) / (1 + 1 / n), np.sqrt(
    p * (1 - p) / n + 0.25 / n ** 2) / (1 + 1 / n)
  return f"{p:.2f} [{c - h:.2f}, {c + h:.2f}]"


def load_stars():
  s = pd.read_parquet(st.OUT / "stars.parquet").reset_index(drop=True)
  um = np.array(st.pr.ol.VARIANTS["o2"].um)
  s["x_px"], s["y_px"] = s.x_um / um[0], s.y_um / um[1]
  s["slice"] = s.z_um / um[2]
  return s


def blind():
  s = load_stars()
  s = s[(s.arms == 4) & ~s.crossing].sample(N_BLIND + N_DECOY,
                                            random_state=SEED)
  rng = np.random.default_rng(SEED)
  s["decoy"] = np.arange(len(s)) >= N_BLIND
  f = rng.uniform(0, 2 * np.pi, len(s))
  for k, d in (("x_px", np.cos(f)), ("y_px", np.sin(f))):
    s[k] += np.where(s.decoy, SHIFT_UM / sr.UM_PER_PX * d, 0)
  s = s.iloc[rng.permutation(len(s))]
  s.insert(0, "name", [f"b{i + 1:02d}" for i in range(len(s))])
  out = st.OUT / "blind"
  out.mkdir(exist_ok=True)
  s.to_csv(st.OUT / "blind_key.csv", index=False)
  jobs = {}
  for r in s.itertuples():
    jobs.setdefault(r.view, []).append(dict(
      name=r.name, x=r.x_px, y=r.y_px, s=r.slice))
  with ProcessPoolExecutor(sh.PROCS) as pool:
    img = dict(t for o in pool.map(sh.tiles, jobs.items()) for t in o)
  t = [img[n] for n in s.name]
  for p in range(0, len(t), PER_SHEET):
    q = t[p:p + PER_SHEET]
    cv2.imwrite(str(out / f"sheet{p // PER_SHEET + 1}.png"), np.vstack(
      [np.hstack(q[i:i + sh.COLS]) for i in range(0, len(q), sh.COLS)]))
  print(f"{len(s)} blind tiles in {out}")


def main() -> int:
  if "--whole" in sys.argv[1:]:
    st.OUT = st.OUT_WHOLE
  if "--blind" in sys.argv[1:]:
    blind()
    return 0
  stage = {}
  for f in VIEWS.glob("*_lines.npz"):
    z = np.load(f)
    stage[f.name[:-len("_lines.npz")]] = (z["stage_xy_um"],
                                          z["stage_z_um"])
  s, kn = load_stars(), pd.read_csv(KNOWN)
  for d in (s, kn):
    q = np.array([plate(r.view, np.array([r.x_px, r.y_px]), stage)
                  for r in d.itertuples()])
    d["px_um"], d["py_um"] = q.T
  s["pz_um"] = [np.interp(r.slice, np.arange(len(stage[r.view][1])),
                          stage[r.view][1]) for r in s.itertuples()]
  kn["pz_um"] = kn.z_best_mm * sr.UM_PER_MM
  lab = {f.name.split("AREA00__")[-1].split(".json")[0]
         for f in sr.LABELS.glob("*.json")}
  kn["train"] = kn.view.isin(lab)
  kq = kn[["px_um", "py_um"]].to_numpy()
  lines = [f"known good stars {len(kn)} (from method A; "
           f"{kn.train.sum()} in classifier-training views)",
           "share also in the o2 star catalogue (A-found stars only, "
           "biased high as a recall)"]
  for m in ARMS:
    c = s[s.arms >= m]
    tree, zt = cKDTree(c[["px_um", "py_um"]]), c.pz_um.to_numpy()
    hit = matched(kq, kn.pz_um, tree, zt, MATCH_Z_UM)
    ctl = np.mean([matched(kq + v, kn.pz_um, tree, zt, MATCH_Z_UM)
                   for v in shifts()])
    k = hit[~kn.train]
    lines.append(f"  >= {m} arms ({len(c)} points): {hit.sum()} = "
                 f"{wilson(hit.sum(), len(hit))}, control {ctl:.3f}, "
                 f"without training views {k.mean():.2f}")
    kn[f"in{m}"] = hit
  kn.to_csv(st.OUT / "known.csv", index=False)
  u = pd.read_parquet(UNION, columns=["view", "source", "vx_px", "vy_px",
                                      "z_mean"])
  f = pd.read_parquet(FEATURES, columns=["union_row", "darkness"])
  u.loc[f.union_row.to_numpy(), "darkness"] = f.darkness.to_numpy()
  g = u.groupby("view")
  u["rank"] = g.darkness.rank(ascending=False, method="first")
  u["rank_b"] = u.groupby(["view", "source"]).darkness.rank(
    ascending=False, method="first")
  u = u[(u.source == "A") | (u.rank_b <= B_TOP)]
  org = np.array([stage[v][0] for v in u.view.unique()])
  org = dict(zip(u.view.unique(), org))
  uq = (np.stack(u.view.map(org).to_numpy()) + (
    u[["vx_px", "vy_px"]].to_numpy() - sr.CENTRE_PX) @ sr.PX_TO_UM.T)
  uz, ur = u.z_mean.to_numpy() * sr.UM_PER_MM, u["rank"].to_numpy()
  uv = u.view.to_numpy()
  tree = cKDTree(uq)

  def best(q, z, view):
    """(any candidate, best darkness rank in the own view)."""
    a, b = np.zeros(len(q), bool), np.full(len(q), np.inf)
    for i, k in enumerate(tree.query_ball_point(q, MATCH_XY_UM)):
      k = np.array(k, int)
      k = k[np.abs(uz[k] - z[i]) <= CAND_Z_UM]
      a[i] = len(k) > 0
      k = k[uv[k] == view[i]]
      b[i] = ur[k].min() if len(k) else np.inf
    return a, b

  t = s[(s.arms >= min(ARMS[1:])) & ~s.crossing].copy()
  q, z, v = t[["px_um", "py_um"]].to_numpy(), t.pz_um.to_numpy(), (
    t.view.to_numpy())
  t["any_cand"], t["dark_rank"] = best(q, z, v)
  ctl = [best(q + d, z, v) for d in shifts()[::4]]
  lines.append("\ncatalogue stars without crossings, by existing "
               "candidates (control: star moved 40 um)")
  for m in ARMS[1:]:
    k = (t.arms >= m).to_numpy()
    a, r = t.any_cand.to_numpy()[k], t.dark_rank.to_numpy()[k]
    lines.append(f"  >= {m} arms, n {k.sum()}: no A / B' candidate "
                 f"{(~a).sum()} ({(~a).mean():.2f}; control "
                 f"{np.mean([(~c[0][k]).mean() for c in ctl]):.2f}); " +
                 "; ".join(
      f"outside darkness top {x}: {(r > x).sum()} ({(r > x).mean():.2f}; "
      f"control {np.mean([(c[1][k] > x).mean() for c in ctl]):.2f})"
      for x in RANKS))
  t.to_parquet(st.OUT / "stars_plate.parquet", index=False)
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (st.OUT / "check.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
