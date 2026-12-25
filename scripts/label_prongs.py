#!/usr/bin/env python3
"""Can a person see short heavy prongs in the image? Blind crops (gate 0).

Places (GROUPS): synthetic vertices with a heavy prong of PRONG_UM (side
A of twoview_v26, signal embedded in real views), far ends of long
synthetic tracks, ends of long real o2 lines, real stars (old "good"
labels), all EDGE_PX or more from the view border and moved at random by
up to JITTER_UM. Rendering is that of label_stars.py. Practice crops
carry their answer in the name. key.csv is never shown to the labeller.

  python scripts/label_prongs.py sample
  python scripts/label_prongs.py render     # -> results/label_prongs/
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import label_stars as ls                                      # noqa: E402
import line_pairs as pr                                       # noqa: E402

REPO = ls.sc.REPO
OUT = REPO / "results/label_prongs"
IMAGES = pr.vp.cc.IMAGES
SETS = ("twoview_v26_nagara30_A", "twoview_v26_nagara80_A")
SEED = 20261228
GROUPS = {"vertex": 24, "far_end": 12, "line_end": 16, "star": 8}
PRACTICE = (("vertex", 3, "yes"), ("far_end", 1, "no"),
            ("line_end", 2, "no"))
HEAVY = ("alpha", "LLHe6", "hyperHe5", "triton")
PRONG_UM = (8.0, 20.0)
LONG_UM = 50.0
APART_UM = 40.0          # far end to any vertex
EDGE_PX = 530
JITTER_UM = 5.0
REPEATS, REPEAT_GAP = 6, 25
SLICES = (3, 54)         # keeps slices on both sides of the place
PX_UM = ls.sf.PX_UM


def inside(x, y, k):
  hi = ls.ll.sr.IMAGE_PX - 1 - EDGE_PX
  return (EDGE_PX <= x <= hi and EDGE_PX <= y <= hi and
          SLICES[0] <= k <= SLICES[1])


def synthetic():
  vert, far = [], []
  for f in sorted(f for s in SETS for f in
                  (IMAGES / s).glob("ev*/truth.json")):
    t = json.loads(f.read_text())
    view = str(f.parent / "image")
    v = {q["index"]: (q["col"], q["row"], q["slice"])
         for q in t["vertices"]}
    scale = np.array([PX_UM, PX_UM, t["physical_dz_um"]])
    for i, p in v.items():
      r = [k["range_um"] for k in t["tracks"]
           if k["vertex_start"] == i and k["name"] in HEAVY]
      r = [x for x in r if PRONG_UM[0] <= x <= PRONG_UM[1]]
      if r and inside(*p):
        vert.append((view, *p, max(r)))
    for k in t["tracks"]:
      e = k["end"]
      p = (e["col"], e["row"], e["slice"])
      if (k["vertex_end"] is not None or k["escaped"] or not
          k["charge"] or k["range_um"] < LONG_UM or not inside(*p)):
        continue
      d = [np.linalg.norm((np.array(p) - q) * scale)
           for q in v.values()]
      if min(d) >= APART_UM:
        far.append((view, *p, k["range_um"]))
  return vert, far


def real(rng):
  c = pd.read_parquet(pr.lp.RUN / "catalogue.parquet", columns=[
    "view", "x0", "y0", "s0", "x1", "y1", "s1", "chance", "in_tile",
    "len_um"])
  c = c[c.in_tile & (c.chance <= 10) & (c.len_um >= LONG_UM)]
  c = c.sample(2000, random_state=SEED)
  ends = [(r.view, *((r.x0, r.y0, r.s0) if rng.random() < 0.5 else
                     (r.x1, r.y1, r.s1)), r.len_um)
          for r in c.itertuples()]
  lab = pd.concat([pd.read_csv(REPO / "results" / f)
                   for f in ls.ca.LABELS])
  lab = lab[lab.label == "good"].reset_index(drop=True)
  e = lab.filename.str.extract(ls.sf.CROP)
  e = e.astype(dict(sl=float, x=float, y=float))
  star = [(r.view, r.x, r.y, r.sl, np.nan) for r in e.itertuples()]
  return ([q for q in ends if inside(*q[1:4])],
          [q for q in star if inside(*q[1:4])])


def sample(force):
  if (OUT / "key.csv").exists() and not force:
    raise SystemExit("key.csv exists; --force to redraw")
  rng = np.random.default_rng(SEED)
  vert, far = synthetic()
  ends, star = real(rng)
  d = {"vertex": vert, "far_end": far, "line_end": ends, "star": star}
  used = set()

  def draw(k, n):
    rows = []
    for i in rng.permutation(len(d[k])):
      view, x, y, s, size = d[k][i]
      if len(rows) == n:
        break
      if (k, view) in used:            # one place per view and kind
        continue
      used.add((k, view))
      r, f = JITTER_UM * np.sqrt(rng.random()), rng.uniform(0, 2 * np.pi)
      rows.append(dict(view=view, slice=s, size_um=size, stratum=k,
                       x_px=x + r * np.cos(f) / PX_UM,
                       y_px=y + r * np.sin(f) / PX_UM, pool=len(d[k])))
    assert len(rows) == n, k
    return rows

  main_rows = [r for k, n in GROUPS.items() for r in draw(k, n)]
  key = pd.DataFrame(main_rows).sample(
    frac=1, random_state=SEED).reset_index(drop=True)
  order = [(i, False) for i in range(len(key))]
  early = key[(key.stratum != "star") &
              (key.index < len(key) - REPEAT_GAP)]
  for i in early.sample(REPEATS, random_state=SEED).index:
    lo = order.index((i, False)) + REPEAT_GAP + 1
    order.insert(int(rng.integers(lo, len(order) + 1)), (i, True))
  out = [dict(key.loc[i], crop_id=f"{n + 1:03d}", repeat_of=(
    f"{order.index((i, False)) + 1:03d}" if rep else ""))
    for n, (i, rep) in enumerate(order)]
  prac = []
  for k, n, ans in PRACTICE:
    prac += [dict(r, crop_id=f"p{len(prac) + j + 1}_{ans}")
             for j, r in enumerate(draw(k, n))]
  OUT.mkdir(parents=True, exist_ok=True)
  pd.DataFrame(out).to_csv(OUT / "key.csv", index=False)
  pd.DataFrame(prac).to_csv(OUT / "practice_key.csv", index=False)
  print(f"{len(out)} crops ({len(key)} distinct); pools "
        f"{ {k: len(x) for k, x in d.items()} }")


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("cmd", choices=["sample", "render"])
  ap.add_argument("--force", action="store_true")
  args = ap.parse_args()
  if args.cmd == "sample":
    sample(args.force)
  else:
    ls.render(OUT / "key.csv", OUT / "crops")
    ls.render(OUT / "practice_key.csv", OUT / "practice")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
