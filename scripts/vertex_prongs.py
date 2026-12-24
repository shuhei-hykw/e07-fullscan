#!/usr/bin/env python3
"""Short prongs around a given centre, from oriented hits (v26 truth).

Upper bound of a vertex-conditioned search: how well do hits pointing at
a centre separate truth vertices from the other candidates of a view?

For a centre c, the elongated collapsed hits at R0_UM <= r <= RMAX_UM
whose x, y orientation is within ANG_DEG of the radial direction seed
outward rays. A ray collects such hits in a thin tube and its arm length
is the filled extent until two empty bins in a row. Arms are taken
greedily, longest first, ARM_SEP_DEG apart (star_score.features):

  s2, s3   2nd, 3rd longest arm
  s2nc     longest arm not back-to-back with the first
  s3m      3rd longest after merging back-to-back pairs
  sum3     summed length of the three longest

Every feature is maximised over the same grid of centres (+-JIT_UM,
+-JIT_SLICES) for truth vertices and candidates. Kinds:

  ori   orientation required
  perm  the same after permuting the orientations in the window (chance)
  star  no orientation (the earlier star score, same tube and hits)
  exc   ori minus the mean of the N_PERM perm values

Centres: in-window truth vertices (tier from cand_ceiling), the
candidates (A and B' darkness top B_TOP), and the convergences of two o2
lines. A candidate is a truth match within MATCH_UM, MATCH_Z_UM; other
candidates are the negatives. Even events choose the feature, odd events
evaluate.

  python scripts/vertex_prongs.py [--events N]   # then summary only:
  python scripts/vertex_prongs.py --summary
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import cand_ceiling as cc                                     # noqa: E402
import oriented_lines as ol                                   # noqa: E402
import star_score as ss                                       # noqa: E402
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402
from module.seedfollow import collapse                        # noqa: E402

OUT = REPO / "results/vertex_prongs"
LINES = REPO / "results/oriented_lines_realcut/lines"
CUTS = REPO / "results/fullscan_oriented/cuts.json"
CUT_N = "10"
B_TOP = 3000
R0_UM = 4.0
RMAX_UM = 25.0
BIN_UM = 3.0
TUBE_XY_UM = 1.2
TUBE_Z_UM = 4.0
ANG_DEG = 15.0
ARM_SEP_DEG = ss.ARM_SEP_DEG
JIT_UM = np.arange(-6.0, 6.1, 1.5)
JIT_SLICES = (-2, -1, 0, 1, 2)
N_PERM = 3
MATCH_UM = 6.0
MATCH_Z_UM = 30.0
CONV_GAP_UM = 3.0         # closest approach of two lines
CONV_END_UM = 15.0        # of both nearest line ends to the crossing
CONV_ANG_DEG = (20.0, 160.0)
CONV_NMS_UM = 6.0
FEATS = ("s2", "s3", "s2nc", "s3m", "sum3")
KINDS = ("ori", "exc", "star", "perm")
TAILS = (0.1, 0.01, 0.001)
TOP_KS = (2, 16, 256)
TIE_SEED = 20261224
PROCS = 22
GO, STOP = 0.30, 0.10


def arm_features(q, pts, ax):
  """Feature vector of one centre; ax: unit x, y axes or None."""
  d = pts - q
  r = np.linalg.norm(d, axis=1)
  ok = (r >= R0_UM) & (r <= RMAX_UM)
  if ax is not None:
    rho = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
    ok &= (np.abs((d[:, :2] * ax).sum(axis=1)) >=
           np.cos(np.radians(ANG_DEG)) * rho)
  d, r = d[ok], r[ok]
  if len(d) < 2:
    return np.zeros(len(FEATS))
  u = d / r[:, None]
  t = u @ d.T
  px = d[None, :, 0] - t * u[:, None, 0]
  py = d[None, :, 1] - t * u[:, None, 1]
  pz = d[None, :, 2] - t * u[:, None, 2]
  inside = ((px * px + py * py <= TUBE_XY_UM ** 2) &
            (np.abs(pz) <= TUBE_Z_UM) & (t >= R0_UM))
  nb = int(np.ceil((RMAX_UM - R0_UM) / BIN_UM))
  ri, pi = np.nonzero(inside)
  occ = np.zeros((len(d), nb + 2), bool)
  occ[ri, np.clip(((t[ri, pi] - R0_UM) / BIN_UM).astype(int), 0,
                  nb - 1)] = True
  stop = np.argmax(~occ[:, :-1] & ~occ[:, 1:], axis=1)
  idx = np.arange(nb + 2)
  last = np.where(occ & (idx < stop[:, None]), idx, -1).max(axis=1)
  length = (last + 1) * BIN_UM
  out, sep = [], np.cos(np.radians(ARM_SEP_DEG))
  for j in np.argsort(-length, kind="stable"):
    if length[j] <= 0 or len(out) >= ss.MAX_ARMS:
      break
    if all(u[j] @ a[1] <= sep for a in out):
      dip = np.degrees(np.arcsin(min(1.0, abs(u[j, 2]))))
      out.append((float(length[j]), u[j], dip))
  f = ss.features(out)
  f["sum3"] = f["l1"] + f["s2"] + f["s3"]
  return np.array([f[k] for k in FEATS])


def score_centre(c, pts, tree, axes, dz):
  """{kind_feature: value} maximised over the centre grid."""
  reach = RMAX_UM + np.hypot(JIT_UM.max(), JIT_UM.max()) + (
    max(JIT_SLICES) * dz)
  near = tree.query_ball_point(c, reach)
  p = pts[near]
  sets = [("star", None), ("ori", axes[0][near])]
  sets += [(f"perm{i}", a[near]) for i, a in enumerate(axes[1:])]
  best = {k: np.zeros(len(FEATS)) for k, _ in sets}
  for a in JIT_UM:
    for b in JIT_UM:
      for s in JIT_SLICES:
        q = c + np.array([a, b, s * dz])
        for k, ax in sets:
          best[k] = np.maximum(best[k], arm_features(q, p, ax))
  perm = np.mean([best.pop(f"perm{i}") for i in range(N_PERM)], axis=0)
  best["perm"], best["exc"] = perm, best["ori"] - perm
  return {f"{k}_{n}": v for k, a in best.items()
          for n, v in zip(FEATS, a)}


def convergences(ds, ev, um, c):
  """Crossings of two o2 lines near one end of each, um; NMS by gap."""
  z = np.load(LINES / f"{ds}_{ev}_o2.npz")
  seg, sig = z["seg"], z["sig"]
  a, b = seg[0].T * um, seg[1].T * um
  n = np.linalg.norm(b - a, axis=1)
  cut = json.loads(CUTS.read_text())["cuts"][CUT_N]
  ok = ol.passes(sig, n, cut) & (n > 0)
  a, b, u = a[ok], b[ok], ((b - a) / np.maximum(n, 1e-9)[:, None])[ok]
  i, j = np.triu_indices(len(a), 1)
  w, d = a[i] - a[j], (u[i] * u[j]).sum(1)
  den = 1 - d ** 2
  lo, hi = CONV_ANG_DEG
  ang = np.degrees(np.arccos(np.clip(d, -1, 1)))
  ang = np.minimum(ang, 180 - ang)
  k = (ang >= lo) & (den > 1e-6)
  i, j, w, d, den = i[k], j[k], w[k], d[k], den[k]
  p, q = (u[i] * w).sum(1), (u[j] * w).sum(1)
  x = a[i] + ((d * q - p) / den)[:, None] * u[i]
  y = a[j] + ((q - d * p) / den)[:, None] * u[j]
  m, gap = (x + y) / 2, np.linalg.norm(x - y, axis=1)
  end = np.maximum(*[np.minimum(np.linalg.norm(a[s] - m, axis=1),
                                np.linalg.norm(b[s] - m, axis=1))
                     for s in (i, j)])
  k = ((gap <= CONV_GAP_UM) & (end <= CONV_END_UM) &
       (np.abs(m[:, :2] / um[:2] - c) < tv.SCORE_PX).all(axis=1))
  m, gap = m[k], gap[k]
  if not len(m):
    return m
  tree, dead, keep = cKDTree(m), np.zeros(len(m), bool), []
  for s in np.argsort(gap):
    if not dead[s]:
      keep.append(s)
      dead[tree.query_ball_point(m[s], CONV_NMS_UM)] = True
  return m[keep]


def run_event(job):
  ds, ev, g, seed = job
  truth = json.loads((cc.IMAGES / ds / ev / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  x, _ = collapse(ol.oriented_hits(ds, ev, c))
  pts = x[:, :3] * um
  half = np.arctan2(x[:, 4], x[:, 3]) / 2
  ax = np.c_[np.cos(half), np.sin(half)]
  rng = np.random.default_rng(seed)
  axes = [ax] + [ax[rng.permutation(len(ax))] for _ in range(N_PERM)]
  tree = cKDTree(pts)
  raw = np.load(ss.HITS / f"{ds}_{ev}_hits.npy").astype(float)
  raw -= _ORIGIN_OFFSET
  raw = raw[(np.abs(raw[:, :2] - c) < tv.WINDOW_PX).all(axis=1)]
  hum = ss.collapse(raw) * um
  verts = [v for v in truth["vertices"] if v["in_view"] and (np.abs(
    np.array([v["col"], v["row"]]) - c) < tv.SCORE_PX).all()]
  vc = np.array([[v["col"], v["row"], v["slice"]]
                 for v in verts]).reshape(-1, 3) * um
  tier = [cc.tier_of(truth, v, hum, um)[0] for v in verts]
  base = dict(dataset=ds, event=ev)
  rows = [dict(base, pool="truth", vertex=v["index"], type=v["type"],
               tier=t, **score_centre(p, pts, tree, axes, um[2]))
          for v, t, p in zip(verts, tier, vc)]

  def matches(p):
    ok = ((np.linalg.norm(vc[:, :2] - p[:2], axis=1) <= MATCH_UM) &
          (np.abs(vc[:, 2] - p[2]) <= MATCH_Z_UM))
    return [int(verts[k]["index"]) for k in np.flatnonzero(ok)]

  xy = g[["vx_px", "vy_px"]].to_numpy()
  w = g[(np.abs(xy - c) < tv.SCORE_PX).all(axis=1)]
  pools = [("cand", w[["vx_px", "vy_px", "slice"]].to_numpy() * um,
            w.dark_rank_view.to_numpy()),
           ("conv", convergences(ds, ev, um, c), None)]
  for name, pos, rank in pools:
    for i, p in enumerate(pos):
      rows.append(dict(
        base, pool=name, match=json.dumps(matches(p)),
        dark_rank=np.nan if rank is None else rank[i],
        n_view=len(g), n_win=len(pos),
        **score_centre(p, pts, tree, axes, um[2])))
  print(f"{ds}/{ev}: {len(verts)} vertices, {len(w)} cands, "
        f"{len(pools[1][1])} convergences", flush=True)
  return pd.DataFrame(rows)


def tail_share(pos, neg, tail, rng):
  """Share of pos above the upper tail of neg, ties split at random."""
  neg = np.sort(neg + rng.uniform(0, 1e-6, len(neg)))
  thr = neg[int(np.ceil((1 - tail) * len(neg))) - 1]
  return float((pos + rng.uniform(0, 1e-6, len(pos)) > thr).mean())


def event_recall(cand, truth, key, k_view):
  """Events with a T1/T2 vertex matched in the window's share of the
  top k_view per view."""
  good = truth[truth.tier.isin(["T1", "T2"])]
  hit = []
  for (ds, ev), v in good.groupby(["dataset", "event"]):
    g = cand[(cand.dataset == ds) & (cand.event == ev)]
    neg = np.sort(cand.loc[cand.neg, key].to_numpy())
    per_view = g.n_view.iloc[0] if len(g) else 1
    # negatives above the score in a view, from the pooled tail
    fp = (len(neg) - np.searchsorted(neg, g[key].to_numpy(), "left"))
    fp = fp / len(neg) * per_view
    want = set(v.vertex.astype(int))
    hit.append(any(f < k_view and want & set(json.loads(m))
                   for f, m in zip(fp, g.match)))
  return float(np.mean(hit)), len(hit)


def summary():
  d = pd.read_parquet(OUT / "centres.parquet")
  d["odd"] = d.event.str.extract(r"(\d+)$")[0].astype(int) % 2 == 1
  d["neg"] = (d.pool != "truth") & (d.match == "[]")
  d["darkness"] = -d.dark_rank.fillna(0)       # A has no darkness rank
  rng = np.random.default_rng(TIE_SEED)
  t, cand = d[d.pool == "truth"], d[d.pool == "cand"]
  conv = d[d.pool == "conv"]
  lines = [f"{d.groupby(['dataset', 'event']).ngroups} events, "
           f"{len(t)} truth vertices {t.tier.value_counts().to_dict()}; "
           f"cands {len(cand)} ({cand.neg.sum()} negative), "
           f"convergences {len(conv)} ({conv.neg.sum()} negative)"]
  ok = t.tier.isin(["T1", "T2"])
  choice = {}
  for kind in KINDS:
    tab = {f: tail_share(t[ok & ~t.odd][f"{kind}_{f}"].to_numpy(),
                         cand[cand.neg & ~cand.odd][f"{kind}_{f}"]
                         .to_numpy(), 0.01, rng) for f in FEATS}
    choice[kind] = max(tab, key=tab.get)
    lines.append(f"tune, T1+T2 above the 1 % tail, {kind}: " + ", ".join(
      f"{k} {v:.2f}" for k, v in tab.items()) + f" -> {choice[kind]}")
  for pool, neg in (("cand", cand), ("conv", conv)):
    lines.append(f"\nevaluate (odd events), negatives = {pool}: share of"
                 " truth vertices above the tail")
    lines.append(f"{'kind':12s} {'tier':6s} {'n':>4s} " + " ".join(
      f"{x:>7.1%}" for x in TAILS))
    for kind in KINDS:
      key = f"{kind}_{choice[kind]}"
      nv = neg[neg.neg & neg.odd][key].to_numpy()
      for name, sel in (("T1", ["T1"]), ("T2", ["T2"]), ("T3", ["T3"]),
                        ("T1+T2", ["T1", "T2"])):
        p = t[t.tier.isin(sel) & t.odd][key].to_numpy()
        lines.append(f"{key:12s} {name:6s} {len(p):4d} " + " ".join(
          f"{tail_share(p, nv, x, rng):7.2f}" for x in TAILS))
  ce, te = cand[cand.odd], t[t.odd]
  lines.append("\nevent recall T1/T2 on odd events, candidates at their"
               " own position, by K per view")
  for key in ["darkness"] + [f"{k}_{choice[k]}" for k in KINDS]:
    r = [event_recall(ce, te, key, k) for k in TOP_KS]
    lines.append(f"{key:12s} " + "  ".join(
      f"K{k} {v[0]:.2f}" for k, v in zip(TOP_KS, r)) + f"  (n {r[0][1]})")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--events", type=int, help="first N events per set")
  ap.add_argument("--procs", type=int, default=PROCS)
  ap.add_argument("--summary", action="store_true")
  args = ap.parse_args()
  OUT.mkdir(parents=True, exist_ok=True)
  if not args.summary:
    jobs = []
    for ds in cc.SETS:
      f = cc.pools(ds)
      f = f[(f.source == "A") | (f.dark_rank_view <= B_TOP)]
      jobs += [(ds, ev, g) for ev, g in list(f.groupby("event"))[
        :args.events]]
    jobs = [(*j, TIE_SEED + i) for i, j in enumerate(jobs)]
    with ProcessPoolExecutor(args.procs) as pool:
      d = pd.concat(pool.map(run_event, jobs), ignore_index=True)
    d.to_parquet(OUT / "centres.parquet", index=False)
  summary()
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
