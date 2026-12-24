#!/usr/bin/env python3
"""Rank the V convergences with one fixed formula; evaluate once on v26.

Pairs of o2 lines that both end at a point (line_pairs V) with the arms
ANG apart are ordered by the sum of their two end distances, or by the
x, y gap of the lines if, on real views alone, the end distance does not
separate the excess from chance (FLAT). Thresholds are set on the real
in_tile views at K points per view and applied to the v26 events that
line_pairs recalled. Rule: discussion 2026-12-24.

  python scripts/line_pair_rank.py   # -> results/line_pair_rank/
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import line_pairs as pr                                       # noqa: E402

OUT = pr.vp.REPO / "results/line_pair_rank"
ANG = (40.0, 140.0)
FAR_BINS = (0, 2, 4, 6, 8, 10.01)
FLAT = 1.5
KS = (2, 8, 32)
K_RULE, GO, STOP = 8, 9, 5
ORDERS = ("dist", "gap")


def ranked(a, b, shift=None):
  """V pairs within ANG: midpoint, larger end distance, both orders."""
  c = pr.pairs(a, b, shift)
  n, u = np.linalg.norm(b - a, axis=1), pr.lp.unit(a, b)
  v = np.flatnonzero(c["V"])
  i, j, s, t = (c[k][v] for k in ("i", "j", "s", "t"))
  e1 = u[i] * np.where(s < n[i] / 2, 1, -1)[:, None]
  e2 = u[j] * np.where(t < n[j] / 2, 1, -1)[:, None]
  ang = np.degrees(np.arccos(np.clip((e1 * e2).sum(axis=1), -1, 1)))
  d1 = np.minimum(np.abs(s), np.abs(n[i] - s))
  d2 = np.minimum(np.abs(t), np.abs(n[j] - t))
  k = (ang >= ANG[0]) & (ang <= ANG[1])
  return dict(mid=c["mid"][v][k], far=np.maximum(d1, d2)[k],
              dist=(d1 + d2)[k], gap=c["gap_xy"][v][k])


def merged(r, order):
  """(points, keys) with the best of every MERGE_UM group kept."""
  k = pr.merge(r["mid"], r[order])
  return r["mid"][k], r[order][k]


def view(job):
  _, a, b, seed = job
  rng = np.random.default_rng(seed)
  o = rng.permutation(len(a))
  f = rng.uniform(0, 2 * np.pi)
  sh = pr.SHIFT_UM * np.array([np.cos(f), np.sin(f), 0])
  r, c = ranked(a[o], b[o]), ranked(a[o], b[o], sh)
  return (np.histogram(r["far"], FAR_BINS)[0],
          np.histogram(c["far"], FAR_BINS)[0],
          {k: merged(r, k)[1] for k in ORDERS})


def truth_keys(order):
  """Best key among the points matching each T1 / T2 vertex."""
  cut = json.loads(pr.vp.CUTS.read_text())["cuts"][pr.lc.CUT_N]
  t = pd.read_csv(pr.OUT / "vertices.csv")
  best = []
  for (ds, ev), g in t.groupby(["dataset", "event"]):
    truth = json.loads((pr.vp.cc.IMAGES / ds / ev / "truth.json")
                       .read_text())
    um = np.array([truth["pixel_um"], truth["pixel_um"],
                   truth["physical_dz_um"]])
    z = np.load(pr.vp.LINES / f"{ds}_{ev}_o2.npz")
    a, b = z["seg"][0].T * um, z["seg"][1].T * um
    ok = pr.ol.passes(z["sig"], np.linalg.norm(b - a, axis=1), cut)
    m, key = merged(ranked(a[ok], b[ok]), order)
    verts = {v["index"]: v for v in truth["vertices"]}
    for r in g.itertuples():
      v = verts[r.vertex]
      q = np.array([v["col"], v["row"], v["slice"]]) * um
      k = ((np.linalg.norm(m[:, :2] - q[:2], axis=1) <= pr.MATCH_XY_UM)
           & (np.abs(m[:, 2] - q[2]) <= pr.MATCH_Z_UM))
      best.append((ds, ev, key[k].min() if k.any() else np.inf, r.dark,
                   r.V))
  d = pd.DataFrame(best, columns=["dataset", "event", "key", "dark", "V"])
  return d.groupby(["dataset", "event"]).agg(
    key=("key", "min"), dark=("dark", "max"), V=("V", "max"))


def main() -> int:
  OUT.mkdir(parents=True, exist_ok=True)
  with ProcessPoolExecutor(pr.PROCS) as pool:
    out = list(pool.map(view, pr.real_jobs(), chunksize=8))
  nv = len(out)
  hr, hc = (sum(o[k] for o in out) / nv for k in (0, 1))
  lines = [f"{nv} real views, arms {ANG[0]:.0f}-{ANG[1]:.0f} deg; larger "
           "end distance (um): real, chance, excess/chance per view"]
  for lo, hi, x, y in zip(FAR_BINS[:-1], FAR_BINS[1:], hr, hc):
    lines.append(f"  {lo:2.0f}-{hi:<2.0f} {x:6.2f} {y:6.2f} "
                 f"{(x - y) / y:6.2f}")
  near = (hr[:2].sum() - hc[:2].sum()) / hc[:2].sum()
  far = (hr[3:].sum() - hc[3:].sum()) / hc[3:].sum()
  order = "dist" if near >= FLAT * far else "gap"
  lines.append(f"excess/chance 0-4 um {near:.2f}, 6-10 um {far:.2f} -> "
               f"order by {order}")
  real = np.sort(np.concatenate([o[2][order] for o in out]))
  e = truth_keys(order)
  old = e[e.V.astype(bool)]
  lines.append(f"{len(real) / nv:.1f} points per view; v26 events recalled"
               f" by line_pairs {len(old)}, still in after the angle cut "
               f"{np.isfinite(old.key).sum()}")
  got = {}
  for k in KS:
    s = real[min(int(k * nv), len(real) - 1)]
    hit = old.key <= s
    got[k] = int(hit.sum())
    all_hit = e.key <= s
    lines.append(f"  K {k:2d}/view (key <= {s:.2f} um): {got[k]} of "
                 f"{len(old)} (random {len(old) * k * nv / len(real):.1f})"
                 f"; all events {all_hit.mean():.2f}, with darkness 256 "
                 f"{(all_hit | e.dark.astype(bool)).mean():.2f} (alone "
                 f"{e.dark.mean():.2f})")
  g = got[K_RULE]
  lines.append(f"rule (K = {K_RULE}): " + (
    "GO" if g >= GO else "STOP" if g <= STOP else
    "WEAK, not continued"))
  e.to_csv(OUT / "events.csv")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
