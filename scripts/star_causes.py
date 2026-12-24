#!/usr/bin/env python3
"""Why o2 lines miss the known stars, and purity from old eye labels.

Lines (in_tile, N = 30 cut) aimed at a known star: the line, prolonged
up to REACH_UM, passes within PERP_UM in x, y and DEPTH_UM in depth.
  ends     nearest end within END_UM of the star along the line
  short    stops END_UM..REACH_UM before the star
  through  the star lies more than END_UM inside the line
Then the stars reached by MIN_DIR or more directions SAME_DEG apart when
short and through lines are added, with stars moved 40 um as control.
Second part: earlier judged crops of method A within MATCH_UM (x, y
only, the crops have no depth) of a catalogue point, by arms.

  python scripts/star_causes.py   # -> results/line_stars/causes.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import star_check as sc                                       # noqa: E402

LABELS = ("vertex_crops_v6_labels.csv",
          "vertex_crops_v6_sp_nsl_labels.csv")
CROP = re.compile(r"\d+_(V\d+_L0_VX\d+_VY\d+_0_058)_n(\d+)_.*"
                  r"_x(\d+)_y(\d+)\.png")
PERP_UM, DEPTH_UM = 5.0, 15.0
END_UM, REACH_UM = 10.0, 50.0
GAP_BINS = (10, 20, 30, 40, 50)
SAME_DEG = 20.0
MIN_DIR = 3
MATCH_UM = 10.0
NEAR_UM = 1000.0         # line midpoints searched around a star


def load_stage():
  out = {}
  for f in sc.VIEWS.glob("*_lines.npz"):
    z = np.load(f)
    out[f.name[:-len("_lines.npz")]] = (z["stage_xy_um"],
                                        z["stage_z_um"])
  return out


def load_lines(stage):
  c = pd.read_parquet(sc.REPO / "results/fullscan_oriented"
                      "/catalogue.parquet", columns=[
                        "view", "ux0", "uy0", "ux1", "uy1", "s0", "s1",
                        "chance", "in_tile", "score"])
  c = c[c.in_tile & (c.chance <= 30)].reset_index(drop=True)
  z = np.empty((len(c), 2))
  for v, k in c.groupby("view").indices.items():
    sz = stage[v][1]
    for j, s in enumerate(("s0", "s1")):
      z[k, j] = np.interp(c[s].to_numpy()[k], np.arange(len(sz)), sz)
  a, b = c[["ux0", "uy0"]].to_numpy(), c[["ux1", "uy1"]].to_numpy()
  o = np.argsort(-c.score.to_numpy(), kind="stable")
  return a[o], b[o], z[o]


def aimed(p, pz, a, b, z):
  """(kind, gap, undirected angle) of the lines aimed at p, by score."""
  k = (np.abs((a + b) / 2 - p) < NEAR_UM).all(axis=1)
  a, b, z = a[k], b[k], z[k]
  d = b - a
  n = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
  u = d / n[:, None]
  w = p - a
  s = (w * u).sum(axis=1)
  perp = np.abs(w[:, 0] * u[:, 1] - w[:, 1] * u[:, 0])
  zz = z[:, 0] + s / n * (z[:, 1] - z[:, 0])
  gap = np.maximum(-s, s - n)                # > 0 beyond the ends
  ok = (perp <= PERP_UM) & (np.abs(zz - pz) <= DEPTH_UM) & (
    gap <= REACH_UM)
  g = gap[ok]
  kind = np.where(np.abs(g) <= END_UM, "ends",
                  np.where(g > 0, "short", "through"))
  return pd.DataFrame(dict(kind=kind, gap=g, ang=np.degrees(
    np.arctan2(u[ok, 1], u[ok, 0])) % 180))


def directions(ang):
  out = []
  for x in ang:
    if all(min(abs(x - y), 180 - abs(x - y)) >= SAME_DEG for y in out):
      out.append(x)
  return len(out)


RULES = {"ends": lambda d: d.kind == "ends",
         "ends + through": lambda d: d.kind != "short",
         "ends + short 20": lambda d: (d.kind != "through") &
         (d.gap <= 20),
         "ends + short 30": lambda d: (d.kind != "through") &
         (d.gap <= 30),
         "all, short 30": lambda d: d.gap <= 30,
         "all, short 50": lambda d: d.gap <= 50}


def causes(stage, lines):
  kn = pd.read_csv(sc.st.OUT / "known.csv")
  geo = load_lines(stage)
  sets = {"star": [(0.0, 0.0)], "control": list(sc.shifts())}
  cnt, reach = {}, {}
  for name, sh in sets.items():
    d = [aimed(np.array([r.px_um, r.py_um]) + v, r.pz_um, *geo)
         for v in sh for r in kn.itertuples()]
    n = len(d)
    row = {k: sum((x.kind == k).sum() for x in d) / n
           for k in ("ends", "through")}
    for lo, hi in zip(GAP_BINS[:-1], GAP_BINS[1:]):
      row[f"short {lo}-{hi}"] = sum(
        ((x.gap > lo) & (x.gap <= hi)).sum() for x in d) / n
    cnt[name] = row
    m = {k: np.array([directions(x.ang[f(x)]) for x in d])
         for k, f in RULES.items()}
    reach[name] = {k: (v >= MIN_DIR).mean() for k, v in m.items()}
    if name == "star":
      none = np.mean([len(x) == 0 for x in d])
  lines.append(f"{len(kn)} known stars; lines aimed at one (mean), "
               "control moved 40 um")
  for k in cnt["star"]:
    lines.append(f"  {k:12s} {cnt['star'][k]:5.2f} "
                 f"{cnt['control'][k]:5.2f}")
  lines.append(f"  no aimed line at all: {none:.2f} of the stars")
  lines.append(f"share of stars with >= {MIN_DIR} directions, control")
  for k in RULES:
    lines.append(f"  {k:16s} {reach['star'][k]:.2f} "
                 f"{reach['control'][k]:.3f}")


def old_labels(stage, lines):
  rows = []
  for f in LABELS:
    for r in pd.read_csv(sc.REPO / "results" / f).itertuples():
      m = CROP.match(r.filename)
      q = sc.plate(m[1], np.array([float(m[3]), float(m[4])]), stage)
      rows.append((f, m[1], *q, r.label))
  d = pd.DataFrame(rows, columns=["set", "view", "x", "y", "label"])
  s = sc.load_stars()
  q = np.array([sc.plate(r.view, np.array([r.x_px, r.y_px]), stage)
                for r in s.itertuples()])
  tree = sc.cKDTree(q)
  arms = s.arms.to_numpy()
  p = d[["x", "y"]].to_numpy()

  def best(p):
    return np.array([arms[k].max() if k else 0
                     for k in tree.query_ball_point(p, MATCH_UM)])

  d["arms"] = best(p)
  lines.append(f"\njudged crops {len(d)}: {d.label.value_counts().to_dict()}"
               f"; catalogue point within {MATCH_UM:.0f} um (x, y)")
  for m in (3, 4, 5):
    g = d[d.arms >= m]
    c = np.mean([(best(p + v) >= m).mean() for v in sc.shifts()])
    share = {k: f"{(d[d.label == k].arms >= m).mean():.2f}"
             for k in ("good", "unclear", "bad")}
    lines.append(f"  >= {m} arms: judged {len(g)} "
                 f"{g.label.value_counts().to_dict()}; share matched by "
                 f"label {share}, control {c:.3f}")
  v = s.view.isin(d.view.unique())
  lines.append(f"  judged views {d.view.nunique()}: catalogue points "
               f"there " + ", ".join(
                 f">= {m}: {(v & (s.arms >= m)).sum()}" for m in (3, 4,
                                                                  5)))


def main() -> int:
  stage, lines = load_stage(), []
  causes(stage, lines)
  old_labels(stage, lines)
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (sc.st.OUT / "causes.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
