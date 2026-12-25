#!/usr/bin/env python3
"""Star catalogue v4: which lines to use, then the check of "nofit".

Stage 1 counts v2 stars (star_v3.v2_points) with three sets of in_tile
lines: "base" (N = 30), "no_short" (without lines under 20 um) and
"weak" (base plus lines of 20 um or more up to N = 100), against chance
catalogues at 40 um. Stage 2 builds v2 and the "nofit" score of star_v3
(seed point kept, score against the local chance) on the chosen lines
and compares them on new chance catalogues at 40 and 60 um. Rules fixed
in the discussion (2026-12-25).

  python scripts/star_v4.py              # -> results/star_v4/
  python scripts/star_v4.py --views 40   # timing test, no files
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import star_v3 as s3                                          # noqa: E402

ru, pr, st = s3.ru, s3.pr, s3.st
OUT = pr.vp.REPO / "results/star_v4"
SEED = 20261225
SETS = ("base", "no_short", "weak")
SHORT_UM, BASE_N, WEAK_N = 20.0, 30, 100
N_AZ, SHIFTS_1, SHIFTS_2 = 4, (40.0,), (40.0, 60.0)
SHARE_STEP, COUNT_STEP = 0.03, 0.10
MODE = "nofit"


def load_jobs():
  cat = pd.read_parquet(pr.lp.RUN / "catalogue.parquet", columns=[
    "view", "x0", "y0", "s0", "x1", "y1", "s1", "chance", "in_tile",
    "score", "len_um"])
  cat = cat[cat.in_tile & (cat.chance <= WEAK_N)]
  um = np.array(pr.ol.VARIANTS["o2"].um)
  return [(v, g[["x0", "y0", "s0"]].to_numpy() * um,
           g[["x1", "y1", "s1"]].to_numpy() * um, g.score.to_numpy(),
           g.len_um.to_numpy(), g.chance.to_numpy(), SEED + i)
          for i, (v, g) in enumerate(cat.groupby("view"))]


def chosen(name, length, chance):
  base = chance <= BASE_N
  if name == "no_short":
    return base & (length >= SHORT_UM)
  if name == "weak":
    return base | (length >= SHORT_UM)
  return base


def view(job, stage, sets):
  name, a0, b0, score, length, chance, seed = job
  rng = np.random.default_rng([seed, stage])
  moves = [(0.0, np.zeros(3))]
  for d in SHIFTS_1 if stage == 1 else SHIFTS_2:
    f = rng.uniform(0, 2 * np.pi)
    moves += [(d, d * np.array([np.cos(t), np.sin(t), 0]))
              for t in f + 2 * np.pi * np.arange(N_AZ) / N_AZ]
  rows = []
  for which in sets:
    sel = chosen(which, length, chance)
    a, b, s = a0[sel], b0[sel], score[sel]
    if len(a) <= s3.NEAR:
      continue
    k = st.unique_lines(a, b, s)
    k = k[np.argsort(-s[k], kind="stable")]
    a, b = a[k], b[k]
    if len(a) <= s3.NEAR:
      continue
    n, u = np.linalg.norm(b - a, axis=1), pr.lp.unit(a, b)
    m, ij = ru.seeds(a, b, u, n, s3.V2_TOL)
    if stage == 2:
      sa, sb = a / s3.SIGMA_UM, b / s3.SIGMA_UM
      sn, v = np.linalg.norm(sb - sa, axis=1), pr.lp.unit(sa, sb)
      both = np.r_[a, b]
      cmap = s3.chance_map(sa, v, sn, n / sn, both.min(0), both.max(0))
    for az, (dist, move) in enumerate(moves):
      got = {"v2": s3.v2_points(m, ij, a, u, n, move)}
      if stage == 2:
        got |= s3.catalogue(m, ij, sa, v, sn, n / sn, u, move, cmap,
                            (MODE,))
      for mode, x in got.items():
        rows += [(name, which, mode, dist, az - 1, *r) for r in x]
  return rows


def run(jobs, stage, sets):
  with ProcessPoolExecutor(pr.PROCS) as pool:
    out = list(pool.map(partial(view, stage=stage, sets=sets), jobs,
                        chunksize=2))
  return pd.DataFrame([r for o in out for r in o], columns=[
    "view", "lines", "mode", "shift", "az", "x_um", "y_um", "z_um",
    "dirs", "score"])


def choose(d):
  n, c, lines = {}, {}, ["[stage 1] v2 rule, chance at 40 um"]
  for w in SETS:
    g = d[d.lines == w]
    n[w] = (g.az < 0).sum()
    c[w] = np.array([(g.az == i).sum() for i in range(N_AZ)]) / n[w]
    lines.append(f"  {w}: {n[w]} points, chance share {c[w].mean():.3f} "
                 f"(sd {c[w].std(ddof=1):.3f})")
  best = "base"
  if (c["base"].mean() - c["no_short"].mean() >= SHARE_STEP and
      n["no_short"] >= (1 - COUNT_STEP) * n["base"]):
    best = "no_short"
  if (c["weak"].mean() - c["base"].mean() < SHARE_STEP and
      n["weak"] >= (1 + COUNT_STEP) * n["base"]):
    best = "weak" if best == "base" else "both rules met: " + best
  lines.append(f"  lines used: {best}")
  return best, lines


def judge(d, n_views):
  real = d[d.az < 0]
  v2, x = real[real["mode"] == "v2"], real[real["mode"] == MODE]
  r = x.score.to_numpy()
  cut = np.sort(r)[-len(v2)]
  rows = []
  for (dist, az), g in d[d.az >= 0].groupby(["shift", "az"]):
    c = g.score[g["mode"] == MODE].to_numpy()
    rows.append((dist, (g["mode"] == "v2").sum() / len(v2),
                 (c >= cut).sum() / len(v2), c))
  target = np.mean([q[1] for q in rows])
  num = np.array([s3.at_ratio(r, q[3], target) for q in rows]) / len(v2)
  t = pd.DataFrame([q[:3] for q in rows], columns=["shift", "v2", "new"])
  t["times"] = num
  out = [f"[stage 2] v2 {len(v2)} points; {MODE} against v2"]
  for name, g in [*t.groupby("shift"), ("all", t)]:
    out.append(
      f"  {name}: chance share v2 {g.v2.mean():.3f} (sd "
      f"{g.v2.std(ddof=1):.3f}), new at the same count {g.new.mean():.3f}"
      f" ({g.new.std(ddof=1):.3f}); count at the v2 share "
      f"{g.times.mean():.2f} times ({g.times.std(ddof=1):.2f})")
  gain, more = t.v2 - t.new, t.times - 1
  c1 = gain.mean() >= s3.GAIN and gain.mean() > s3.N_SD * gain.std()
  c2 = more.mean() >= s3.MORE - 1 and more.mean() > s3.N_SD * more.std()
  top = x[x.score >= cut]
  kn, k2 = s3.known_share(top), s3.known_share(v2)
  tv, t2 = s3.top_share(top, n_views), s3.top_share(v2, n_views)
  side = kn[0] >= s3.MIN_KNOWN and tv <= t2
  ok = (c1 or c2) and side
  # final list: the pooled chance share equals the one of v2
  pool = np.concatenate([q[3] for q in rows])
  s = np.sort(r)[::-1]
  c = (len(pool) - np.searchsorted(np.sort(pool), s)) / len(rows)
  n = np.flatnonzero(c / np.arange(1, len(s) + 1) <= target)
  n = n[-1] + 1 if len(n) else 0
  new = x.sort_values("score", ascending=False).head(n)
  kf = s3.known_share(new)
  out += [
    f"  same count: known stars {kn[0]:.3f} ({kn[1]:.3f}), v2 {k2[0]:.3f}"
    f" ({k2[1]:.3f}); top 1 % of views {tv:.3f}, v2 {t2:.3f}",
    f"  same share: {n} points, known {kf[0]:.3f} ({kf[1]:.3f}), "
    f"directions "
    f"{new.dirs.astype(int).value_counts().sort_index().to_dict()}",
    f"  (1) {c1}, (2) {c2}, side {side} -> "
    f"{'ACCEPT' if ok else 'v2 stays'}"]
  return new, out


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--views", type=int, help="timing test on N views")
  k = ap.parse_args().views
  jobs = load_jobs()
  jobs = jobs[::max(len(jobs) // k, 1)][:k] if k else jobs
  t0 = time.time()
  d1 = run(jobs, 1, SETS)
  print(f"stage 1: {time.time() - t0:.0f} s", flush=True)
  if k:
    print(d1.groupby(["lines", "az"]).size().unstack())
    run(jobs, 2, ("base",))
    print(f"both: {time.time() - t0:.0f} s")
    return 0
  OUT.mkdir(parents=True, exist_ok=True)
  best, text = choose(d1)
  print("\n".join(text), flush=True)
  if best not in SETS:
    return 1
  d2 = run(jobs, 2, (best,))
  d2.to_parquet(OUT / "points.parquet", index=False)
  new, more = judge(d2, len(jobs))
  new.to_parquet(OUT / "stars.parquet", index=False)
  print("\n".join(more), f"\n{time.time() - t0:.0f} s")
  (OUT / "summary.txt").write_text("\n".join(text + more) + "\n")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
