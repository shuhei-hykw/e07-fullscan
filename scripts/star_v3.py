#!/usr/bin/env python3
"""Star catalogue v3: fitted vertex, score against the local chance.

Rejected on 2026-12-25 (v2 stays); kept for the record.

Seeds and lines are those of star_rules.py. For each seed the vertex is
refitted to the lines that end there or stop up to REACH_UM short
(coordinates in units of SIGMA_UM, soft weights). Score: over directions
SAME_DEG or more apart, seed pair excluded, the sum of log(normal density
/ chance density), the chance density being the number of lines of the
same kind around the place (RING_UM). Chance catalogues keep the seed
pair, move all other lines by 40 um and pass the same procedure: DECIDE
azimuths for the decision, the others held out. v2 is counted with the
same azimuths. Modes "nofit" and "flat" (no refit; one density per view)
are for reference. Acceptance rule: discussion 2026-12-25.

  python scripts/star_v3.py              # -> results/star_v3/
  python scripts/star_v3.py --views 40   # timing test, no files
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import star_rules as ru                                       # noqa: E402

pr, st = ru.pr, ru.st
OUT = pr.vp.REPO / "results/star_v3"
SIGMA_UM = np.array([2.0, 2.0, 6.0])
TUBE, FIT_TUBE, WIDE = 2.5, 3.5, 6.0   # in sigma
REACH_UM = 30.0
KIND_UM = (10.0, 20.0, REACH_UM)       # ends / short / shorter
RING_UM = (30.0, 100.0)
GRID_UM = np.array([20.0, 20.0, 20.0])
PRIOR_NODES = 20.0                     # weight of the view mean
NEAR = 16                              # lines kept per seed
STEPS = 5
RIDGE = 1e-6
N_AZ, DECIDE = 8, (0, 2, 4, 6)
MODES = ("full", "nofit", "flat")
V2_TOL, V2_REACH, V2_DIRS = (5.0, 15.0), 30.0, 5
MIN_DIRS = 3
GAIN, MORE, N_SD, MIN_KNOWN, TOP_VIEWS = 0.05, 1.3, 2, 0.23, 0.01
AT_ONCE = 512


def offsets(m, a, v, n, um):
  """Distance (sigma) and gap to the nearest end (um); broadcasts."""
  w = m - a
  s = (w * v).sum(axis=-1)
  r = np.sqrt(np.maximum((w * w).sum(axis=-1) - s * s, 0))
  return r, np.maximum(-s, s - n) * um


def kind(g):
  """0, 1, 2 for a line that stops here, -1 otherwise."""
  k = np.where(np.abs(g) <= KIND_UM[0], 0, -1)
  k = np.where((g > KIND_UM[0]) & (g <= KIND_UM[1]), 1, k)
  return np.where((g > KIND_UM[1]) & (g <= KIND_UM[2]), 2, k)


def chance_map(a, v, n, um, lo, hi):
  """Tree of grid nodes (um) and lines per tube by kind at each node."""
  ax = [np.arange(l, h + g, g) for l, h, g in zip(lo, hi, GRID_UM)]
  q = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
  c = np.zeros((len(q), 3))
  for i in range(0, len(q), AT_ONCE):
    r, g = offsets((q[i:i + AT_ONCE] / SIGMA_UM)[:, None], a[None],
                   v[None], n, um)
    k = np.where(r <= TUBE, kind(g), -1)
    c[i:i + AT_ONCE] = np.stack([(k == j).sum(1) for j in range(3)], 1)
  return cKDTree(q), c


def density(tree, c, m_um):
  mean = c.mean(axis=0) + 1.0 / len(c)
  out = np.empty((len(m_um), 3))
  far = tree.query_ball_point(m_um, RING_UM[1])
  near = tree.query_ball_point(m_um, RING_UM[0])
  for i, (f, k) in enumerate(zip(far, near)):
    n = len(f) - len(k)
    s = c[f].sum(axis=0) - c[k].sum(axis=0)
    out[i] = (s + PRIOR_NODES * mean) / (n + PRIOR_NODES)
  return out, mean


def scored(m, r, g, lines, u, lam):
  """Score and directions; the seed pair is in the first two columns."""
  k = np.where(r <= TUBE, kind(g), -1)
  llr = np.log(TUBE ** 2 / 2) - r ** 2 / 2 - np.log(
    np.take_along_axis(lam, np.maximum(k, 0), axis=1))
  score, dirs = np.zeros(len(m)), np.zeros(len(m), int)
  good = (k[:, :2] >= 0).all(axis=1) & (k[:, 2:] >= 0).any(axis=1)
  for e in np.flatnonzero(good):
    out = [u[lines[e, 0]], u[lines[e, 1]]]
    for j in np.argsort(-llr[e, 2:]) + 2:
      if k[e, j] < 0 or llr[e, j] <= 0:
        continue
      w = u[lines[e, j]]
      if all(abs(w @ o) <= ru.COS_SAME for o in out):
        out.append(w)
        score[e] += llr[e, j]
    dirs[e] = len(out)
  return score, dirs


def catalogue(m0, ij, a, v, n, um, u, move, cmap, modes):
  """{mode: merged rows (x, y, z, dirs, score)} for one set of lines."""
  got = {k: [] for k in modes}
  b = a + move / SIGMA_UM
  for at in range(0, len(m0), AT_ONCE):
    m, p = m0[at:at + AT_ONCE] / SIGMA_UM, ij[at:at + AT_ONCE]
    own = np.arange(len(m))[:, None]
    r, g = offsets(m[:, None], b[None], v[None], n, um)
    r = np.where((kind(g) >= 0) | (np.abs(g) <= 2 * REACH_UM), r, np.inf)
    r[own, p] = np.inf
    near = np.argpartition(r, NEAR, axis=1)[:, :NEAR]
    use = (r[own, near] <= WIDE).any(axis=1)
    m, p, near = m[use], p[use], near[use]
    if not len(m):
      continue
    lines = np.c_[p, near]
    q = np.concatenate([a[p], b[near]], axis=1)
    vv, nn, uu = v[lines], n[lines], um[lines]
    proj = np.eye(3) - vv[..., None] * vv[..., None, :]
    pq = np.einsum("qlij,qlj->qli", proj, q)

    def at_point(x):
      return offsets(x[:, None], q, vv, nn, uu)

    x = m.copy()
    if "full" in modes or "flat" in modes:
      for _ in range(STEPS):
        r, g = at_point(x)
        w = np.where((r <= FIT_TUBE) & (kind(g) >= 0),
                     np.exp(-r ** 2 / 4), 0.0)
        w[:, :2] = np.maximum(w[:, :2], RIDGE)
        aa = np.einsum("ql,qlij->qij", w, proj) + RIDGE * np.eye(3)
        bb = np.einsum("ql,qli->qi", w, pq) + RIDGE * m
        x = np.linalg.solve(aa, bb[..., None])[..., 0]
    for mode in modes:
      y = m if mode == "nofit" else x
      ok = np.linalg.norm(y - m, axis=1) <= WIDE
      lam, mean = density(*cmap, y * SIGMA_UM)
      if mode == "flat":
        lam = np.broadcast_to(mean, lam.shape)
      s, d = scored(y, *at_point(y), lines, u, lam)
      k = ok & (d >= MIN_DIRS)
      got[mode].append(np.c_[y[k] * SIGMA_UM, d[k], s[k]])
  out = {}
  for mode, v_ in got.items():
    t = np.concatenate(v_) if v_ else np.empty((0, 5))
    out[mode] = t[ru.merged(t[:, :3], t[:, 4])] if len(t) else t
  return out


def v2_points(m, ij, a, u, n, move):
  """Merged v2 points (5 directions) with the other lines moved."""
  rows = []
  for at in range(0, len(m), AT_ONCE):
    q, p = m[at:at + AT_ONCE], ij[at:at + AT_ONCE]
    own = np.arange(len(q))[:, None]
    x = ru.geometry(q, a + move, u, n, V2_TOL)
    w = q[:, None] - a[p]
    s = (w * u[p]).sum(axis=2)
    x[own, p] = np.maximum(-s, s - n[p])
    ok = (np.abs(x) <= ru.END_UM) | ((x > 0) & (x <= V2_REACH))
    full = ok[own, p].all(axis=1) & (ok.sum(axis=1) >= V2_DIRS)
    for e in np.flatnonzero(full):
      d = ru.count(p[e], np.flatnonzero(ok[e]), u, ok[e], False)
      if d >= V2_DIRS:
        rows.append((*q[e], d, d))
  t = np.array(rows, float).reshape(-1, 5)
  return t[ru.merged(t[:, :3], t[:, 3])] if len(t) else t


def view(job):
  name, a, b, score, seed = job
  k = st.unique_lines(a, b, score)
  k = k[np.argsort(-score[k], kind="stable")]
  a, b = a[k], b[k]
  f = np.random.default_rng(seed).uniform(0, 2 * np.pi)
  n, u = np.linalg.norm(b - a, axis=1), pr.lp.unit(a, b)
  if len(a) <= NEAR:
    return []
  m, ij = ru.seeds(a, b, u, n, V2_TOL)
  sa, sb = a / SIGMA_UM, b / SIGMA_UM
  sn, v = np.linalg.norm(sb - sa, axis=1), pr.lp.unit(sa, sb)
  both = np.r_[a, b]
  cmap = chance_map(sa, v, sn, n / sn, both.min(0), both.max(0))
  rows = []
  for az in range(-1, N_AZ):
    t = f + 2 * np.pi * az / N_AZ
    move = (pr.SHIFT_UM * np.array([np.cos(t), np.sin(t), 0])
            if az >= 0 else np.zeros(3))
    modes = MODES if az < 0 or az in DECIDE else MODES[:1]
    got = catalogue(m, ij, sa, v, sn, n / sn, u, move, cmap, modes)
    got["v2"] = v2_points(m, ij, a, u, n, move)
    for mode, x in got.items():
      rows += [(name, mode, az, *r) for r in x]
  return rows


def known_share(d):
  """Share of the 70 known stars within the match box, and control."""
  import star_causes as ca
  import star_check as sc
  stage = ca.load_stage()
  um = pr.ol.VARIANTS["o2"].um
  kn = pd.read_csv(st.OUT / "known.csv")
  p, z = np.empty((len(d), 2)), np.empty(len(d))
  for v, k in d.groupby("view").indices.items():
    w = d.iloc[k]
    p[k] = sc.plate(v, w[["x_um", "y_um"]].to_numpy() / um[0], stage)
    sz = stage[v][1]
    z[k] = np.interp(w.z_um / um[2], np.arange(len(sz)), sz)
  tree = cKDTree(p)

  def share(off):
    near = tree.query_ball_point(kn[["px_um", "py_um"]] + off,
                                 ru.MATCH_XY_UM)
    return np.mean([bool((np.abs(z[k] - y) <= ru.MATCH_Z_UM).any())
                    for k, y in zip(near, kn.pz_um)])

  return share(0), np.mean([share(o) for o in sc.shifts()])


def top_share(d, n_views):
  c = np.sort(d.groupby("view").size().to_numpy())[::-1]
  return c[:int(round(n_views * TOP_VIEWS))].sum() / len(d)


def at_ratio(real, chance, target):
  """Largest count of best points with chance / real <= target."""
  s = np.sort(real)[::-1]
  c = len(chance) - np.searchsorted(np.sort(chance), s, side="left")
  ok = np.flatnonzero(c / np.arange(1, len(s) + 1) <= target)
  return ok[-1] + 1 if len(ok) else 0


def summary(d, n_views):
  real = {k: g for k, g in d[d.az < 0].groupby("mode")}
  sets = {"decide": DECIDE,
          "held out": [i for i in range(N_AZ) if i not in DECIDE]}
  v2 = real["v2"]
  lines, res = [f"{n_views} views; v2 {len(v2)} points"], {}
  for name, azs in sets.items():
    base = np.array([((d["mode"] == "v2") & (d.az == i)).sum()
                     for i in azs]) / len(v2)
    lines.append(f"[{name}] v2 chance share {base.mean():.3f} "
                 f"(sd {base.std(ddof=1):.3f})")
    for mode in MODES if name == "decide" else MODES[:1]:
      r = real[mode].score.to_numpy()
      cut = np.sort(r)[-len(v2)]
      c = [d.score[(d["mode"] == mode) & (d.az == i)].to_numpy()
           for i in azs]
      ratio = np.array([(x >= cut).sum() for x in c]) / len(v2)
      num = np.array([at_ratio(r, x, base.mean()) for x in c])
      lines.append(
        f"  {mode}: at the v2 count {ratio.mean():.3f} (sd "
        f"{ratio.std(ddof=1):.3f}); at the v2 share {num.mean():.0f} "
        f"points (sd {num.std(ddof=1):.0f})")
      if name == "decide" and mode == MODES[0]:
        res = dict(cut=cut, gain=base - ratio, num=num)
  top = real[MODES[0]][real[MODES[0]].score >= res["cut"]]
  k3, k2 = known_share(top), known_share(v2)
  t3, t2 = top_share(top, n_views), top_share(v2, n_views)
  g, m = res["gain"], res["num"] / len(v2)
  c1 = g.mean() >= GAIN and g.mean() > N_SD * g.std(ddof=1)
  c2 = m.mean() >= MORE and m.mean() - 1 > N_SD * m.std(ddof=1)
  side = k3[0] >= MIN_KNOWN and t3 <= t2
  lines += [
    f"at the v2 count: known stars v3 {k3[0]:.2f} (control {k3[1]:.3f}),"
    f" v2 {k2[0]:.2f} ({k2[1]:.3f}); top 1 % of views hold v3 {t3:.3f},"
    f" v2 {t2:.3f}",
    f"directions, v3 at the v2 count: "
    f"{top.dirs.astype(int).value_counts().sort_index().to_dict()}",
    f"(1) lower share {c1}, (2) more points {c2}, side conditions {side}"
    f" -> {'ACCEPT' if (c1 or c2) and side else 'v2 stays'}"]
  return "\n".join(lines) + "\n"


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--views", type=int, help="timing test on N views")
  n = ap.parse_args().views
  jobs = pr.real_jobs(score=True)
  jobs = jobs[::max(len(jobs) // n, 1)][:n] if n else jobs
  t0 = time.time()
  with ProcessPoolExecutor(pr.PROCS) as pool:
    out = list(pool.map(view, jobs, chunksize=2))
  d = pd.DataFrame([r for o in out for r in o], columns=[
    "view", "mode", "az", "x_um", "y_um", "z_um", "dirs", "score"])
  print(f"{time.time() - t0:.0f} s")
  if n:
    print(d.groupby(["mode", "az"]).size().unstack())
    return 0
  OUT.mkdir(parents=True, exist_ok=True)
  d.to_parquet(OUT / "points.parquet", index=False)
  text = summary(d, len(jobs))
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
