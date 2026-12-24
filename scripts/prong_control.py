#!/usr/bin/env python3
"""Positive control of vertex_prongs: the arm along each true prong.

At the true vertex position (no centre maximisation) the arm length of
vertex_prongs is measured along the true direction of every prong with
points between R0_UM and RMAX_UM, along random directions of the same
dip at the same vertex, and, as a check of the code, along the true
direction after ideal hits were injected on the prong (must be full).

  python scripts/prong_control.py   # -> results/vertex_prongs/control.*
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vertex_prongs as vp                                    # noqa: E402

N_RANDOM = 20
IDEAL_STEP_UM = 1.5
PROCS = 20


def ray_length(q, u, pts, ax):
  """Filled extent (um) from q along unit u; ax None: no orientation."""
  d = pts - q
  t = d @ u
  p = d - t[:, None] * u
  ok = ((np.hypot(p[:, 0], p[:, 1]) <= vp.TUBE_XY_UM) &
        (np.abs(p[:, 2]) <= vp.TUBE_Z_UM) & (t >= vp.R0_UM) &
        (t <= vp.RMAX_UM))
  if ax is not None:
    rho = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
    ok &= (np.abs((d[:, :2] * ax).sum(axis=1)) >=
           np.cos(np.radians(vp.ANG_DEG)) * rho)
  nb = int(np.ceil((vp.RMAX_UM - vp.R0_UM) / vp.BIN_UM))
  occ = np.zeros(nb + 2, bool)
  occ[np.minimum(((t[ok] - vp.R0_UM) / vp.BIN_UM).astype(int),
                 nb - 1)] = True
  stop = np.argmax(~occ[:-1] & ~occ[1:])
  k = np.flatnonzero(occ[:stop])
  return (k[-1] + 1) * vp.BIN_UM if len(k) else 0.0


def run_event(job):
  ds, ev, seed = job
  truth = json.loads((vp.cc.IMAGES / ds / ev / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  x, _ = vp.collapse(vp.ol.oriented_hits(ds, ev, c))
  pts = x[:, :3] * um
  half = np.arctan2(x[:, 4], x[:, 3]) / 2
  ax = np.c_[np.cos(half), np.sin(half)]
  rng = np.random.default_rng(seed)
  rows = []
  for v in truth["vertices"]:
    if not v["in_view"] or (np.abs(np.array([v["col"], v["row"]]) - c)
                            >= vp.tv.SCORE_PX).any():
      continue
    q = np.array([v["col"], v["row"], v["slice"]]) * um
    for tr in truth["tracks"]:
      if v["index"] not in (tr.get("vertex_start"), tr.get("vertex_end")):
        continue
      p = np.asarray(tr["polyline"], float) * um - q
      r = np.linalg.norm(p, axis=1)
      k = (r >= vp.R0_UM) & (r <= vp.RMAX_UM)
      if k.sum() < vp.ss.VIS_MIN_POINTS:
        continue
      reach = float(r[k].max())
      u = p[k].mean(axis=0)
      u /= np.linalg.norm(u)
      row = dict(particle=tr.get("particle", tr.get("name", "?")),
                 reach=reach, dip=np.degrees(np.arcsin(abs(u[2]))))
      s = np.arange(vp.R0_UM, reach, IDEAL_STEP_UM)
      ip = np.r_[pts, q + s[:, None] * u]
      uxy = u[:2] / max(np.hypot(*u[:2]), 1e-9)
      row["ideal"] = ray_length(q, u, ip, np.r_[ax, np.tile(
        uxy, (len(s), 1))])
      for name, a in (("ori", ax), ("star", None)):
        row[name] = ray_length(q, u, pts, a)
        f = rng.uniform(0, 2 * np.pi, N_RANDOM)
        rho = np.hypot(u[0], u[1])
        row[f"{name}_rand"] = np.mean([ray_length(q, np.array(
          [rho * np.cos(g), rho * np.sin(g), u[2]]), pts, a) for g in f])
      rows.append(row)
  return rows


def main() -> int:
  jobs = [(ds, p.name, i) for ds in vp.cc.SETS for i, p in enumerate(
    sorted((vp.cc.IMAGES / ds).glob("ev*")))]
  with ProcessPoolExecutor(PROCS) as pool:
    d = pd.DataFrame([r for o in pool.map(run_event, jobs) for r in o])
  d.to_csv(vp.OUT / "control.csv", index=False)
  span = np.ceil((d.reach - vp.R0_UM).clip(lower=vp.BIN_UM) / vp.BIN_UM
                 ) * vp.BIN_UM
  cols = ["ideal", "ori", "ori_rand", "star", "star_rand"]
  f = d[cols].div(span, axis=0).clip(upper=1)
  f["particle"], f["steep"] = d.particle, d.dip >= vp.ss.STEEP_DEG
  text = f"{len(d)} prongs; mean filled share of the prong's own span\n"
  text += f[cols].mean().round(3).to_string() + "\n"
  for by in ("steep", "particle"):
    g = f.groupby(by)[cols].mean().round(2)
    g["n"] = f.groupby(by).size()
    text += g.sort_values("n", ascending=False).head(12).to_string() + "\n"
  print(text, end="")
  (vp.OUT / "control.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
