"""Star score at the darkness-ranked union candidates of twoview v26.

Fable round 6: the window-wide star search (star_score.py) cannot
separate vertices from the dense real background, so the star arms are
used only to re-rank the existing union candidates (all A, B' with
dark_rank_view <= B_TOP). Darkness is the reference ranker, as in
oracle_rank.py.

Per event (one view), the union candidates within SCORE_PX of truth
vertex 0 are scored with star_score.arms/features for each tube setting
in TUBES, maximised over a JITTER_UM grid around the candidate (the
same for every candidate). The in-window in-view truth vertices are
scored the same way at their true position. A candidate matches a
vertex within MATCH_XY_UM in x, y and MATCH_Z_UM in z.

  python scripts/star_at_cands.py   # -> results/star_score/cands_*.csv
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import star_score as ss                                       # noqa: E402
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SIM = REPO / "results/sim_eval"
IMAGES = REPO.parent / "e07-g4-hypernuclei/data/images"
OUT = REPO / "results/star_score"
SETS = ("twoview_v26_nagara30_A", "twoview_v26_nagara80_A")
B_TOP = 770
TUBES = {"t12": (1.2, 2.5, 3.0), "t10": (1.0, 2.0, 2.0)}
JITTER_STEPS_UM = (-3.0, -1.5, 0.0, 1.5, 3.0)
JITTER_SLICES = (-1, 0, 1)
MATCH_XY_UM = 12.0
MATCH_Z_UM = 30.0
PROCS = 8


def star(pts, tree, c, dz):
  """Max star features over the jitter grid, per tube setting."""
  out = {}
  for name, (xy, z, b) in TUBES.items():
    ss.TUBE_XY_UM, ss.TUBE_Z_UM, ss.BIN_UM = xy, z, b
    best = dict.fromkeys(ss.FEATS, 0.0)
    for a in JITTER_STEPS_UM:
      for bb in JITTER_STEPS_UM:
        for k in JITTER_SLICES:
          q = c + np.array([a, bb, k * dz])
          f = ss.features(ss.arms(q, pts[tree.query_ball_point(
            q, ss.RMAX_UM)]))
          for key in ss.FEATS:
            best[key] = max(best[key], f[key])
    out.update({f"{name}_{k}": v for k, v in best.items()})
  return out


def run_event(job):
  ds, ev, cands = job
  truth = json.loads((IMAGES / ds / ev / "truth.json").read_text())
  x = np.load(ss.HITS / f"{ds}_{ev}_hits.npy").astype(float)
  x -= _ORIGIN_OFFSET          # export hits are 1-based in x, y, slice
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  x = x[(np.abs(x[:, :2] - c) < tv.WINDOW_PX).all(axis=1)]
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  hum = ss.collapse(x) * um
  tree = cKDTree(hum)
  verts = [v for v in truth["vertices"] if v["in_view"] and
           (np.abs(np.array([v["col"], v["row"]]) - c) <
            tv.SCORE_PX).all()]
  vc = np.array([[v["col"], v["row"], v["slice"]] for v in verts]) * um
  w = cands[(np.abs(cands[["vx_px", "vy_px"]].to_numpy() - c) <
             tv.SCORE_PX).all(axis=1)].copy()
  pos = w[["vx_px", "vy_px", "slice"]].to_numpy() * um
  crow = []
  for i, p in enumerate(pos):
    m = -1
    if len(vc):
      dxy = np.linalg.norm(vc[:, :2] - p[:2], axis=1)
      ok = (dxy <= MATCH_XY_UM) & (np.abs(vc[:, 2] - p[2]) <= MATCH_Z_UM)
      if ok.any():
        m = verts[int(np.argmin(np.where(ok, dxy, np.inf)))]["index"]
    crow.append({"vertex": m, **star(hum, tree, p, um[2])})
  w = pd.concat([w.reset_index(drop=True), pd.DataFrame(crow)], axis=1)
  vrow = []
  for v, p in zip(verts, vc):
    vrow.append({"dataset": ds, "event": ev, "vertex": v["index"],
                 "type": v["type"], "parent": v["parent"],
                 "n_vis": ss.vis_arms(truth, v, hum, um),
                 **star(hum, tree, p, um[2])})
  print(f"{ds}/{ev}: {len(w)} cands, {len(verts)} vertices", flush=True)
  return w.assign(dataset=ds), pd.DataFrame(vrow)


def load(ds):
  f = pd.read_parquet(SIM / f"{ds}_features.parquet")
  f = f[(f.source == "A") | (f.dark_rank_view <= B_TOP)].copy()
  f["dark_rank"] = f.groupby("event").darkness.rank(
    ascending=False, method="first")
  pos = []
  for src, name in (("A", "methodA_production"), ("Bprime", "bprime")):
    p = pd.read_csv(SIM / f"{ds}_{name}.csv")
    p["cand_id"] = p.groupby("event").cumcount()
    pos.append(p[["event", "cand_id", "vx_px", "vy_px"]].assign(
      source=src))
  return f.merge(pd.concat(pos), on=["event", "source", "cand_id"],
                 how="left", validate="1:1")


def main() -> int:
  OUT.mkdir(parents=True, exist_ok=True)
  jobs = []
  for ds in SETS:
    f = load(ds)
    jobs += [(ds, ev, g) for ev, g in f.groupby("event")]
  cs, vs = [], []
  with ProcessPoolExecutor(PROCS) as pool:
    for fut in as_completed([pool.submit(run_event, j) for j in jobs]):
      c, v = fut.result()
      cs.append(c)
      vs.append(v)
  pd.concat(cs).to_csv(OUT / "cands_star.csv", index=False)
  pd.concat(vs).to_csv(OUT / "cands_vertices.csv", index=False)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
