#!/usr/bin/env python3
"""Blind human labelling of the star list of star_v4.py against v2.

Strata (GROUPS): places in both lists, in the new list only, in v2 only,
A candidates in neither, and points of the chance catalogues that pass
the cut of the new list and lie near no point of either list. Rendering,
distances and exclusions are those of label_stars.py. key.csv is never
shown to the labeller.

  python scripts/label_stars_v4.py sample
  python scripts/label_stars_v4.py render   # -> results/label_stars_v4/
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import label_stars as ls                                      # noqa: E402
import star_v4 as s4                                          # noqa: E402

OUT = ls.sc.REPO / "results/label_stars_v4"
SEED = 20261227
GROUPS = {"both": 24, "new_only": 18, "v2_only": 8, "a_neither": 6,
          "chance": 8}
PRACTICE = (("both", 3), ("a_neither", 1))
REPEATS, REPEAT_GAP = 6, 30
XY = ["px_um", "py_um"]


def pools(stage):
  um = s4.pr.ol.VARIANTS["o2"].um
  new = pd.read_parquet(s4.OUT / "stars.parquet")
  t = pd.read_parquet(s4.OUT / "points.parquet")
  v2 = t[(t["mode"] == "v2") & (t.az < 0)]
  c = t[(t["mode"] == s4.MODE) & (t.az >= 0) &
        (t.score >= new.score.min())]
  d = {}
  for k, x in (("new", new), ("v2", v2), ("chance", c)):
    x = x.reset_index(drop=True).copy()
    x["x_px"], x["y_px"] = x.x_um / um[0], x.y_um / um[1]
    x["slice"] = x.z_um / um[2]
    d[k] = ls.to_plate(x[["view", "x_px", "y_px", "slice", "dirs",
                          "score"]], stage)
  old = ls.pools(stage, np.random.default_rng(SEED))  # seen ones removed
  seen = seen_places(stage)

  def near(x, y):
    return cKDTree(y[XY]).query(x[XY])[0] <= ls.SEEN_UM

  n, v = d["new"], d["v2"]
  a, c = old["a_not_v2"], d["chance"]
  out = {"both": n[near(n, v)], "new_only": n[~near(n, v)],
         "v2_only": v[~near(v, n)], "a_neither": a[~near(a, n)],
         "chance": c[~near(c, n) & ~near(c, v)]}
  return {k: x[~near(x, seen)] for k, x in out.items()}


def seen_places(stage):
  o = pd.concat([pd.read_csv(ls.sc.REPO / "results" / f)
                 for f in ls.ca.LABELS])
  o = o.filename.str.extract(ls.sf.CROP).astype(dict(x=float, y=float))
  o = o.rename(columns=dict(x="x_px", y="y_px")).reset_index(drop=True)
  rows = [ls.to_plate(o, stage)]
  for f in (ls.ru.OUT, ls.sc.REPO / "results/line_stars"):
    rows.append(ls.to_plate(pd.read_csv(f / "blind_key.csv"), stage))
  return pd.concat(rows)


def sample(force):
  if (OUT / "key.csv").exists() and not force:
    raise SystemExit("key.csv exists; --force to redraw")
  rng = np.random.default_rng(SEED)
  d = pools(ls.ca.load_stage())
  xy, rows = [], []

  def draw(k, n, stratum):
    got = 0
    for r in d[k].sample(frac=1, random_state=rng.integers(2 ** 31)
                         ).to_dict("records"):
      if got == n:
        return
      p = [r[c] for c in XY]
      if xy and cKDTree(xy).query(p)[0] <= ls.DISTINCT_UM:
        continue
      xy.append(p)
      rows.append(dict(r, stratum=stratum, pool=len(d[k])))
      got += 1
    assert got == n, k

  for k, n in GROUPS.items():
    draw(k, n, k)
  main_n = len(rows)
  for k, n in PRACTICE:
    draw(k, n, "practice")
  key = pd.DataFrame(rows[:main_n]).sample(
    frac=1, random_state=SEED).reset_index(drop=True)
  order = [(i, False) for i in range(main_n)]
  early = key[key.index < main_n - REPEAT_GAP]
  for i in early.sample(REPEATS, random_state=SEED).index:
    lo = order.index((i, False)) + REPEAT_GAP + 1
    order.insert(int(rng.integers(lo, len(order) + 1)), (i, True))
  out = [dict(key.loc[i], crop_id=f"{n + 1:03d}", repeat_of=(
    f"{order.index((i, False)) + 1:03d}" if rep else ""))
    for n, (i, rep) in enumerate(order)]
  OUT.mkdir(parents=True, exist_ok=True)
  pd.DataFrame(out).to_csv(OUT / "key.csv", index=False)
  p = pd.DataFrame(rows[main_n:])
  p["crop_id"] = [f"p{i + 1}" for i in range(len(p))]
  p.to_csv(OUT / "practice_key.csv", index=False)
  print(f"{len(out)} crops ({main_n} distinct); pools "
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
