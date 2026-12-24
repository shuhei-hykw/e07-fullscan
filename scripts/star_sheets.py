#!/usr/bin/env python3
"""Contact sheets of line_stars points, for a first look.

Tiles are minimum projections over +-SLAB slices around the point, SIDE
px wide, with short ticks at the tile edge pointing at the centre.
Groups: stars with >= 6 arms (all), 5 arms (random), pairs of lines
20-40 deg apart (line_pair_excess), and random places of the same views
as a reference. Not a labelling set.

  python scripts/star_sheets.py   # -> results/line_stars/sheets/
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import label_lines as ll                                      # noqa: E402
import line_stars as st                                       # noqa: E402

OUT = st.OUT / "sheets"
EXCESS = st.pr.vp.REPO / "results/line_pair_excess/points.parquet"
SIDE_PX = 200
SHOW_PX = 380
SLAB = 3
TICK_PX = 14
COLS = 5
N_FIVE, N_PAIR, N_RANDOM = 8, 10, 10
PAIR_ANG = (20, 40)
MARGIN_PX = 540          # random places stay in the view's own tile
SEED = 20261224
PROCS = 8


def tiles(job):
  view, rows = job
  from module.reader import load_spng
  stack = load_spng(ll.VIEWS / f"{view}.json").read_stack().astype(
    np.float32)
  out = []
  for r in rows:
    k0 = max(int(round(r["s"])) - SLAB, 0)
    k1 = int(round(r["s"])) + SLAB + 1
    m = np.fmin.reduce([ll._crop(x, r["x"], r["y"], SIDE_PX)
                        for x in stack[k0:k1]])
    lo, hi = np.nanpercentile(m, ll.STRETCH_PCT)
    g = ll._grey(m, lo, hi, SHOW_PX / SIDE_PX)
    c = SHOW_PX // 2
    for p, q in (((c, 0), (c, TICK_PX)), ((0, c), (TICK_PX, c)),
                 ((c, SHOW_PX), (c, SHOW_PX - TICK_PX)),
                 ((SHOW_PX, c), (SHOW_PX - TICK_PX, c))):
      cv2.line(g, p, q, ll.RAIL, 2)
    cv2.putText(g, r["name"], (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                ll.RAIL, 2)
    out.append((r["name"], cv2.copyMakeBorder(
      g, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(255, 255, 255))))
  return out


def main() -> int:
  OUT.mkdir(parents=True, exist_ok=True)
  um = np.array(st.pr.ol.VARIANTS["o2"].um)
  s = pd.read_parquet(st.OUT / "stars.parquet")
  p = pd.read_parquet(EXCESS)
  p = p[(p.kind == "real") & p.ang.between(*PAIR_ANG)].rename(
    columns=dict(x="x_um", y="y_um", z="z_um"))
  groups = {"star6": s[s.arms >= 6],
            "star5": s[s.arms == 5].sample(N_FIVE, random_state=SEED),
            "pair": p.sample(N_PAIR, random_state=SEED)}
  rng = np.random.default_rng(SEED)
  r = s.sample(N_RANDOM, random_state=SEED + 1).copy()
  for k, u in (("x_um", um[0]), ("y_um", um[1])):
    r[k] = rng.uniform(MARGIN_PX, 2048 - MARGIN_PX, len(r)) * u
  groups["random"] = r
  rows, index = {}, []
  for g, d in groups.items():
    for i, q in enumerate(d.itertuples()):
      name = f"{g}-{i + 1}"
      x, y, k = np.array([q.x_um, q.y_um, q.z_um]) / um
      rows.setdefault(q.view, []).append(dict(name=name, x=x, y=y, s=k))
      index.append((name, q.view, x, y, k, getattr(q, "arms", np.nan)))
  pd.DataFrame(index, columns=["name", "view", "x_px", "y_px", "slice",
                               "arms"]).to_csv(OUT / "index.csv",
                                               index=False)
  with ProcessPoolExecutor(PROCS) as pool:
    img = dict(t for o in pool.map(tiles, rows.items()) for t in o)
  for g, d in groups.items():
    t = [img[f"{g}-{i + 1}"] for i in range(len(d))]
    t += [np.zeros_like(t[0])] * (-len(t) % COLS)
    cv2.imwrite(str(OUT / f"{g}.png"), np.vstack(
      [np.hstack(t[i:i + COLS]) for i in range(0, len(t), COLS)]))
  print({g: len(d) for g, d in groups.items()})
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
