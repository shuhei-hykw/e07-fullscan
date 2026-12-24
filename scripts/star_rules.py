#!/usr/bin/env python3
"""Star catalogue v2: which way of counting line directions to use.

Seeds are the closest points of pairs of in_tile o2 lines (N = 30 cut,
second detections removed). At a point a line within the tolerance ends
(+-END_UM), stops short (up to 20 / 30 / 50 um before it) or passes
through. Directions are axes SAME_DEG or more apart in 3D, best score
first, so a broken track or a passing line counts once. RULES maps a
name to (largest gap, through lines allowed); "capped" needs two
stopping directions and adds at most one passing line. Chance: the seed
pair stays and all other lines move by 40 um. Points within MERGE_UM are
merged, most directions first, the chance ones in the same way.

Choice fixed in the discussion (2026-12-24): chance / real <=
MAX_CHANCE, then the largest share of the known stars minus control.

  python scripts/star_rules.py              # -> results/star_rules/
  python scripts/star_rules.py --views 40   # timing test, no files
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import line_stars as st                                       # noqa: E402

pr = st.pr
OUT = pr.vp.REPO / "results/star_rules"
TOLS = {"3/8": (3.0, 8.0), "5/15": (5.0, 15.0)}
RULES = {"ends": (10.0, False), "ends+through": (10.0, True),
         "ends+short20": (20.0, False), "ends+short30": (30.0, False),
         "all30": (30.0, True), "all50": (50.0, True),
         "capped": (30.0, True)}
END_UM, REACH_UM = 10.0, 50.0
COS_SAME = np.cos(np.radians(st.SAME_DEG))
MERGE_UM = 10.0
DIRS = (3, 4, 5)
MAX_CHANCE = 0.25
MATCH_XY_UM, MATCH_Z_UM = 15.0, 30.0
SEEDS_AT_ONCE = 256


def seeds(a, b, u, n, tol):
  """Closest points (um) of line pairs, with the two lines."""
  i, j = np.triu_indices(len(a), 1)
  d = (u[i] * u[j]).sum(axis=1)
  k = np.abs(d) <= COS_SAME
  i, j, d = i[k], j[k], d[k]
  w, den = a[i] - a[j], 1 - d ** 2
  p, q = (u[i] * w).sum(axis=1), (u[j] * w).sum(axis=1)
  s, t = (d * q - p) / den, (q - d * p) / den
  k = ((np.maximum(-s, s - n[i]) <= REACH_UM) &
       (np.maximum(-t, t - n[j]) <= REACH_UM))
  i, j, s, t = i[k], j[k], s[k], t[k]
  x, y = a[i] + s[:, None] * u[i], a[j] + t[:, None] * u[j]
  k = ((np.hypot(*(x - y)[:, :2].T) <= tol[0]) &
       (np.abs((x - y)[:, 2]) <= tol[1]))
  return (x[k] + y[k]) / 2, np.c_[i[k], j[k]]


def geometry(m, a, u, n, tol):
  """(points, lines) gap to the nearest end; inf outside the tube."""
  w = m[:, None] - a[None]
  s = (w * u).sum(axis=2)
  f = w - s[..., None] * u
  g = np.maximum(-s, s - n)
  bad = ((np.hypot(f[..., 0], f[..., 1]) > tol[0]) |
         (np.abs(f[..., 2]) > tol[1]) | (g > REACH_UM))
  return np.where(bad, np.inf, g)


def count(first, rest, u, stop, capped):
  """Directions of the seed lines and then the rest (score order)."""
  out, n_stop, passed = [], 0, False
  order = list(first) + [r for r in rest if r not in first]
  if capped:                   # stopping lines first, then one passing
    order.sort(key=lambda r: not stop[r])
  for r in order:
    if capped and not stop[r] and (n_stop < 2 or passed):
      continue
    if all(abs(u[r] @ u[o]) <= COS_SAME for o in out):
      out.append(r)
      n_stop += bool(stop[r])
      passed |= not stop[r]
  return 0 if capped and n_stop < 2 else len(out)


def merged(m, c):
  """Rows kept, most directions first."""
  tree, dead, keep = cKDTree(m), np.zeros(len(m), bool), []
  for q in np.argsort(-c, kind="stable"):
    if not dead[q]:
      keep.append(q)
      dead[tree.query_ball_point(m[q], MERGE_UM)] = True
  return np.array(keep, int)


def view(job):
  name, a, b, score, seed = job
  k = st.unique_lines(a, b, score)
  k = k[np.argsort(-score[k], kind="stable")]
  a, b = a[k], b[k]
  f = np.random.default_rng(seed).uniform(0, 2 * np.pi)
  sh = pr.SHIFT_UM * np.array([np.cos(f), np.sin(f), 0])
  n, u = np.linalg.norm(b - a, axis=1), pr.lp.unit(a, b)
  rows = []
  for tname, tol in TOLS.items():
    m, ij = seeds(a, b, u, n, tol)
    got = {(r, c): [] for r in RULES for c in (0, 1)}
    for at in range(0, len(m), SEEDS_AT_ONCE):
      q, p = m[at:at + SEEDS_AT_ONCE], ij[at:at + SEEDS_AT_ONCE]
      own = np.arange(len(q))[:, None]
      gap = geometry(q, a, u, n, tol)
      moved = geometry(q, a + sh, u, n, tol)
      # the seed lines define the point: keep them inside the tube
      w = q[:, None] - a[p]
      s = (w * u[p]).sum(axis=2)
      g0 = np.maximum(-s, s - n[p])
      gap[own, p] = g0
      moved[own, p] = g0
      for rule, (reach, through) in RULES.items():
        for c, x in enumerate((gap, moved)):
          stop = np.abs(x) <= END_UM
          stop |= (x > 0) & (x <= reach)
          ok = stop | (through & (x < 0))
          full = ok[own, p].all(axis=1) & (ok.sum(axis=1) >= DIRS[0])
          for e in np.flatnonzero(full):
            v = count(p[e], np.flatnonzero(ok[e]), u, stop[e],
                      rule == "capped")
            if v >= DIRS[0]:
              got[rule, c].append((*q[e], v))
    for (rule, c), v in got.items():
      if v:
        v = np.array(v)
        for r in v[merged(v[:, :3], v[:, 3])]:
          rows.append((name, tname, rule, c, *r))
  return rows, len(a)


def table(d):
  import star_causes as ca
  import star_check as sc
  stage = ca.load_stage()
  kn = pd.read_csv(st.OUT / "known.csv")
  q, z = kn[["px_um", "py_um"]].to_numpy(), kn.pz_um.to_numpy()
  um = pr.ol.VARIANTS["o2"].um
  p = np.empty((len(d), 3))
  for v, k in d.groupby("view").indices.items():
    w = d.iloc[k]
    p[k, :2] = sc.plate(v, w[["x_um", "y_um"]].to_numpy() / um[0], stage)
    sz = stage[v][1]
    p[k, 2] = np.interp(w.z_um / um[2], np.arange(len(sz)), sz)
  d[["px_um", "py_um", "pz_um"]] = p

  def share(e, off):
    tree, ez = cKDTree(e[["px_um", "py_um"]]), e.pz_um.to_numpy()
    return np.mean([bool((np.abs(ez[k] - y) <= MATCH_Z_UM).any())
                    for k, y in zip(tree.query_ball_point(
                      q + off, MATCH_XY_UM), z)])

  rows = []
  for (tol, rule), g in d.groupby(["tol", "rule"], sort=False):
    for m in DIRS:
      e = g[(g.dirs >= m) & (g.chance == 0)]
      c = ((g.dirs >= m) & (g.chance == 1)).sum()
      rows.append(dict(
        tol=tol, rule=rule, dirs=m, real=len(e), chance=c,
        ratio=c / max(len(e), 1), known=share(e, 0),
        control=np.mean([share(e, o) for o in sc.shifts()])))
  t = pd.DataFrame(rows)
  t["net"] = t.known - t.control
  return t


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--views", type=int, help="timing test on N views")
  n = ap.parse_args().views
  jobs = pr.real_jobs(score=True)
  jobs = jobs[::max(len(jobs) // n, 1)][:n] if n else jobs
  with ProcessPoolExecutor(pr.PROCS) as pool:
    out = list(pool.map(view, jobs, chunksize=4))
  d = pd.DataFrame([r for o in out for r in o[0]], columns=[
    "view", "tol", "rule", "chance", "x_um", "y_um", "z_um", "dirs"])
  if n:
    print(d.groupby(["tol", "rule", "chance"]).size().unstack() / n)
    return 0
  OUT.mkdir(parents=True, exist_ok=True)
  t = table(d)
  d.to_parquet(OUT / "points.parquet", index=False)
  t.to_csv(OUT / "table.csv", index=False)
  ok = t[t.ratio <= MAX_CHANCE]
  text = f"{len(out)} views; merged points on the plate\n"
  text += t.round(3).to_string(index=False) + "\n"
  if len(ok):
    b = ok.loc[ok.net.idxmax()]
    text += (f"chosen: {b.rule}, tolerance {b.tol}, >= {b.dirs} directions:"
             f" {b.real} points, chance share {b.ratio:.2f}, known "
             f"{b.known:.2f} (control {b.control:.3f}, tuning value)\n")
  else:
    text += "no combination under the chance limit: v1 stays\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
