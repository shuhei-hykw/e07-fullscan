"""Candidate-stage ceiling on twoview v26: net recall against the
number of candidates per view, per visible-topology tier.

Each in-view truth vertex within SCORE_PX of vertex 0 gets a tier from
its tracks (daughters and parent) between R0_UM and RMAX_UM of it
(star_score constants):

  visible   hits (collapsed export hits) within MATCH_UM of at least
            VIS_SHARE of the track's points there
  T1        >= 3 visible tracks
  T2        2 visible tracks, not back-to-back (<= B2B_DEG)
  T3        the rest (not findable as a vertex)

n_true counts the tracks there regardless of hits. A candidate pool
(A, B' darkness top N, their union) recalls a vertex if a candidate
lies within R_UM in x, y and DZ_UM in z; the control repeats this with
the vertex moved CONTROL_PX in x. Event recall: any T1/T2 vertex of
the event recalled.

  python scripts/cand_ceiling.py   # -> results/star_score/ceiling.txt
"""
from __future__ import annotations

import json
import sys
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
B_TOPS = (770, 1500, 3000, 6000, 10000, 20000)
R_UM = (6.0, 12.0)
DZ_UM = 30.0
CONTROL_PX = 80.0


def tier_of(truth, v, hum, um):
  """Tier, n_visible and n_true of truth vertex v."""
  tree = cKDTree(hum)
  c = np.array([v["col"], v["row"], v["slice"]]) * um
  dirs, n_true = [], 0
  for tr in truth["tracks"]:
    if v["index"] not in (tr.get("vertex_start"), tr.get("vertex_end")):
      continue
    q = np.asarray(tr["polyline"], float) * um
    r = np.linalg.norm(q - c, axis=1)
    q = q[(r >= ss.R0_UM) & (r <= ss.RMAX_UM)]
    if len(q) < ss.VIS_MIN_POINTS:
      continue
    n_true += 1
    d, _ = tree.query(q)
    if (d <= ss.MATCH_UM).mean() >= ss.VIS_SHARE:
      u = (q - c).mean(axis=0)
      dirs.append(u / np.linalg.norm(u))
  n = len(dirs)
  if n >= 3:
    t = "T1"
  elif n == 2 and np.degrees(np.arccos(np.clip(
      dirs[0] @ dirs[1], -1, 1))) <= ss.B2B_DEG:
    t = "T2"
  else:
    t = "T3"
  return t, n, n_true


def pools(ds):
  f = pd.read_parquet(SIM / f"{ds}_features.parquet",
                      columns=["event", "source", "cand_id", "slice",
                               "dark_rank_view"])
  pos = []
  for src, name in (("A", "methodA_production"), ("Bprime", "bprime")):
    p = pd.read_csv(SIM / f"{ds}_{name}.csv")
    p["cand_id"] = p.groupby("event").cumcount()
    pos.append(p[["event", "cand_id", "vx_px", "vy_px"]].assign(
      source=src))
  return f.merge(pd.concat(pos), on=["event", "source", "cand_id"],
                 validate="1:1")


def main() -> int:
  rows = []
  for ds in SETS:
    f = pools(ds)
    for ev, g in f.groupby("event"):
      truth = json.loads((IMAGES / ds / ev / "truth.json").read_text())
      um = np.array([truth["pixel_um"], truth["pixel_um"],
                     truth["physical_dz_um"]])
      v0 = truth["vertices"][0]
      c = np.array([v0["col"], v0["row"]])
      x = np.load(ss.HITS / f"{ds}_{ev}_hits.npy").astype(float)
      x -= _ORIGIN_OFFSET          # export hits are 1-based in x, y, slice
      x = x[(np.abs(x[:, :2] - c) < tv.WINDOW_PX).all(axis=1)]
      hum = ss.collapse(x) * um
      p = g[["vx_px", "vy_px", "slice"]].to_numpy() * um
      is_a = (g.source == "A").to_numpy()
      rank = np.where(is_a, 0, g.dark_rank_view.to_numpy())
      for v in truth["vertices"]:
        if not v["in_view"] or (np.abs(np.array(
            [v["col"], v["row"]]) - c) >= tv.SCORE_PX).any():
          continue
        t, n, n_true = tier_of(truth, v, hum, um)
        r = {"dataset": ds, "event": ev, "vertex": v["index"],
             "type": v["type"], "tier": t, "n_vis": n,
             "n_true": n_true}
        for tag, sh in (("", 0.0), ("ctl_", CONTROL_PX)):
          q = (np.array([v["col"], v["row"], v["slice"]]) +
               [sh, 0, 0]) * um
          dxy = np.linalg.norm(p[:, :2] - q[:2], axis=1)
          dz = np.abs(p[:, 2] - q[2])
          for R in R_UM:
            ok = (dxy <= R) & (dz <= DZ_UM)
            r[f"{tag}A_{R:.0f}"] = bool((ok & is_a).any())
            for top in B_TOPS:
              b = ok & ~is_a & (rank <= top)
              r[f"{tag}B{top}_{R:.0f}"] = bool(b.any())
              r[f"{tag}U{top}_{R:.0f}"] = bool((b | (ok & is_a)).any())
        rows.append(r)
    print(ds, len(rows), flush=True)
  d = pd.DataFrame(rows)
  d.to_csv(OUT / "ceiling_vertices.csv", index=False)
  n_a = {ds: (pools(ds).source == "A").groupby(
    pools(ds).event).sum().mean() for ds in SETS}
  lines = [f"{len(d)} vertices, {d.groupby(['dataset', 'event']).ngroups}"
           f" events; A per view {np.mean(list(n_a.values())):.0f}",
           pd.crosstab(d.tier, d.type).to_string(),
           "n_vis x n_true:", pd.crosstab(d.n_vis, d.n_true).to_string(),
           ""]
  cols = ["A"] + [f"B{t}" for t in B_TOPS] + [f"U{t}" for t in B_TOPS]
  ev_ok = d.tier.isin(["T1", "T2"])
  for R in R_UM:
    lines.append(f"R {R:.0f} um, z {DZ_UM:.0f} um: recall (control), "
                 "net = recall - control")
    lines.append(f"{'pool':8s} {'T1':>13s} {'T2':>13s} {'T3':>13s} "
                 f"{'event T1/T2':>13s}")
    for col in cols:
      k, kc = f"{col}_{R:.0f}", f"ctl_{col}_{R:.0f}"
      cell = []
      for t in ("T1", "T2", "T3"):
        s = d[d.tier == t]
        cell.append(f"{s[k].mean():.2f} ({s[kc].mean():.2f})")
      e = d[ev_ok].groupby(["dataset", "event"])[[k, kc]].any()
      cell.append(f"{e[k].mean():.2f} ({e[kc].mean():.2f})")
      lines.append(f"{col:8s} " + " ".join(f"{c:>13s}" for c in cell))
    lines.append("")
  n_ev = d.groupby(["dataset", "event"]).ngroups
  lines.append(f"events with a T1/T2 vertex: "
               f"{d[ev_ok].groupby(['dataset', 'event']).ngroups} / "
               f"{n_ev}")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (OUT / "ceiling.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
