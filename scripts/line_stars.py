#!/usr/bin/env python3
"""Points of the real plate where several o2 lines end (star catalogue).

Per view (in_tile lines, N = 30 cut), lines of one track found twice are
first reduced to the one with the higher score: within SAME_DEG,
SAME_XY_UM sideways, SAME_Z_UM in depth and overlapping by SAME_SHARE of
the shorter length. Seeds are the V points of line_pairs. Arms are the
lines ending at the point, the seed pair first and then by score, each
SAME_DEG or more from every arm taken. Opposite arms (THROUGH_DEG) are
counted as through pairs; a point made only of two of them is a
crossing. Chance: the seed pair is kept and all other lines are moved by
SHIFT_UM. Points within MERGE_STAR_UM are merged, most arms first.

--whole uses every line of the view instead of the in_tile ones (a star
near a tile edge otherwise loses the arms whose midpoint is outside) and
keeps the stars that lie in the view's own tile (TILE_PX half width).

  python scripts/line_stars.py           # -> results/line_stars/
  python scripts/line_stars.py --whole   # -> results/line_stars_whole/
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import line_pairs as pr                                       # noqa: E402

OUT = pr.vp.REPO / "results/line_stars"
OUT_WHOLE = pr.vp.REPO / "results/line_stars_whole"
SAME_DEG = 20.0
SAME_XY_UM = 3.0
SAME_Z_UM = 8.0
SAME_SHARE = 0.5
THROUGH_DEG = 160.0
MERGE_STAR_UM = 10.0
MIN_ARMS = 3
MAX_ARMS = 6
CHUNK = 8
CENTRE_PX = 1023.5
REACH_PX = 120.0         # arms of a star in the tile end within this of it
TILE_PX = 494.0          # half the 988 px stage step


def unique_lines(a, b, score):
  """Rows kept after removing second detections of one track."""
  n, u = np.linalg.norm(b - a, axis=1), pr.lp.unit(a, b)
  mid = (a + b) / 2
  o = np.argsort(-score, kind="stable")
  dead, keep = np.zeros(len(a), bool), []
  for k in o:
    if dead[k]:
      continue
    keep.append(k)
    c = np.abs(u @ u[k]) >= np.cos(np.radians(SAME_DEG))
    s1, s2 = (a - a[k]) @ u[k], (b - a[k]) @ u[k]
    over = (np.minimum(np.maximum(s1, s2), n[k]) -
            np.maximum(np.minimum(s1, s2), 0))
    sm = np.clip((s1 + s2) / 2, 0, n[k])
    off = mid - a[k] - ((mid - a[k]) @ u[k])[:, None] * u[k]
    dead |= (c & (over >= SAME_SHARE * np.minimum(n, n[k])) &
             (np.hypot(off[:, 0], off[:, 1]) <= SAME_XY_UM) &
             (np.abs(off[:, 2]) <= SAME_Z_UM) & (sm >= 0))
  return np.array(sorted(keep), int)


def arms_at(m, first, a, b, u, n, score, skip):
  """Arm directions (outward) at m, starting from those in first."""
  w = m - a
  s = (w * u).sum(axis=1)
  foot = w - s[:, None] * u
  ok = ((np.hypot(foot[:, 0], foot[:, 1]) <= pr.XY_UM) &
        (np.abs(foot[:, 2]) <= pr.Z_UM) &
        (np.minimum(np.abs(s), np.abs(n - s)) <= pr.END_UM))
  ok[skip] = False
  out, cos = list(first), np.cos(np.radians(SAME_DEG))
  k = np.flatnonzero(ok)
  for i in k[np.argsort(-score[k], kind="stable")]:
    d = u[i] if s[i] < n[i] / 2 else -u[i]
    if all(d @ e <= cos for e in out):
      out.append(d)
  return np.array(out)


def whole_jobs():
  """As line_pairs.real_jobs with every N = 30 line of each view."""
  t = pd.read_parquet(pr.lp.RUN / "lines.parquet", columns=[
    "view", "x0", "y0", "s0", "x1", "y1", "s1", "chance", "score"])
  t = t[t.chance <= int(pr.lc.CUT_N)]
  um = np.array(pr.ol.VARIANTS["o2"].um)
  return [(v, g[["x0", "y0", "s0"]].to_numpy() * um,
           g[["x1", "y1", "s1"]].to_numpy() * um, g.score.to_numpy(),
           pr.SEED + i, True) for i, (v, g) in enumerate(
             t.groupby("view"))]


def view(job):
  name, a, b, score, seed, *whole = job
  k = unique_lines(a, b, score)
  n_all, n_kept = len(a), len(k)
  a, b, score = a[k], b[k], score[k]
  if whole:            # drop lines with no end near the tile (speed only)
    lim = (TILE_PX + REACH_PX) * pr.ol.VARIANTS["o2"].um[0]
    c0 = CENTRE_PX * pr.ol.VARIANTS["o2"].um[0]
    k = np.any([(np.abs(e[:, :2] - c0) <= lim).all(axis=1)
                for e in (a, b)], axis=0)
    a, b, score = a[k], b[k], score[k]
  rng = np.random.default_rng(seed)
  f = rng.uniform(0, 2 * np.pi)
  sh = pr.SHIFT_UM * np.array([np.cos(f), np.sin(f), 0])
  n, u = np.linalg.norm(b - a, axis=1), pr.lp.unit(a, b)
  c = pr.pairs(a, b)
  v = np.flatnonzero(c["V"])
  v = v[pr.merge(c["mid"][v], c["size"][v])]
  if whole:
    px = c["mid"][v][:, :2] / pr.ol.VARIANTS["o2"].um[0]
    v = v[(np.abs(px - CENTRE_PX) <= TILE_PX).all(1)]
  rows = []
  for x in v:
    i, j, m = c["i"][x], c["j"][x], c["mid"][x]
    first = [u[i] * (1 if c["s"][x] < n[i] / 2 else -1),
             u[j] * (1 if c["t"][x] < n[j] / 2 else -1)]
    d = arms_at(m, first, a, b, u, n, score, [i, j])
    e = arms_at(m, first, a + sh, b + sh, u, n, score, [i, j])
    g = d @ d.T
    through = int((np.triu(g, 1) <= np.cos(np.radians(THROUGH_DEG)))
                  .sum())
    rows.append((name, *m, len(d), len(e), through))
  r = pd.DataFrame(rows, columns=["view", "x_um", "y_um", "z_um", "arms",
                                  "arms_chance", "through"])
  if len(r):
    tree = pr.cKDTree(r[["x_um", "y_um", "z_um"]].to_numpy())
    dead, keep = np.zeros(len(r), bool), []
    for q in np.argsort(-r.arms.to_numpy(), kind="stable"):
      if not dead[q]:
        keep.append(q)
        dead[tree.query_ball_point(tree.data[q], MERGE_STAR_UM)] = True
    r["kept"] = np.isin(np.arange(len(r)), keep)
  return r, (n_all, n_kept)


def main() -> int:
  whole = "--whole" in sys.argv[1:]
  out_dir = OUT_WHOLE if whole else OUT
  out_dir.mkdir(parents=True, exist_ok=True)
  jobs = whole_jobs() if whole else pr.real_jobs(score=True)
  with ProcessPoolExecutor(pr.PROCS) as pool:
    out = list(pool.map(view, jobs, chunksize=CHUNK))
  r = pd.concat([o[0] for o in out], ignore_index=True)
  nl = np.array([o[1] for o in out])
  nv = len(out)
  r["crossing"] = (r.arms == 4) & (r.through == 2)
  lines = [f"{nv} views; lines per view {nl[:, 0].mean():.0f} -> "
           f"{nl[:, 1].mean():.0f} after removing second detections; V "
           f"points {len(r) / nv:.1f} per view",
           "arms   V points on the plate, chance, ratio;  merged stars, "
           "of them crossings"]
  for m in range(MIN_ARMS, MAX_ARMS + 1):
    x, y = (r.arms >= m).sum(), (r.arms_chance >= m).sum()
    s = r[r.kept.astype(bool) & (r.arms >= m)]
    lines.append(f">= {m}  {x:7d} {y:7d} {x / max(y, 1):6.1f}   {len(s):7d}"
                 f" {int(s.crossing.sum()):6d}")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (out_dir / "summary.txt").write_text(text)
  s = r[r.kept.astype(bool) & (r.arms >= MIN_ARMS)]
  s.drop(columns=["kept", "arms_chance"]).sort_values(
    "arms", ascending=False).to_parquet(out_dir / "stars.parquet", index=False)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
