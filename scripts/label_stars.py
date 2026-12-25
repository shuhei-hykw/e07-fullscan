#!/usr/bin/env python3
"""Blind human labelling of the star catalogue v2: sample and render.

Strata (GROUPS) of plate-distinct places in their own view's tile: v2
points with an A / B' candidate (5, >= 6 directions) and without one,
the next tier, A candidates outside v2, random places. Places near old
labels or the Claude preview are left out. REPEATS crops are shown again
at least REPEAT_GAP later. key.csv (never shown to the labeller) holds
stratum, pool size, view and position.

<id>.png: minimum projection of all slices, WIDE_PX wide, and of +-SLAB
slices, SIDE_PX wide, with a ring of RING_UM on the second. <id>/sNN.png:
the slices within DEPTH slices of the point; <id>/ov/ the same with the
ring (O key).

  python scripts/label_stars.py sample
  python scripts/label_stars.py render
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import label_lines as ll                                      # noqa: E402
import star_causes as ca                                      # noqa: E402
import star_check as sc                                       # noqa: E402
import star_feature as sf                                     # noqa: E402
import star_rules as ru                                       # noqa: E402

OUT = sc.REPO / "results/label_stars"
SEED = 20261226
GROUPS = {"v2_cand_5": 25, "v2_cand_6up": 20, "v2_new": 20,
          "next_tier": 15, "a_not_v2": 10, "random": 5}
NEXT_RULE, NEXT_TOL, NEXT_DIRS = "ends+short20", "3/8", 4
N_PRACTICE = 4
REPEATS, REPEAT_GAP = 10, 30
SEEN_UM = 15.0
DISTINCT_UM = 100.0
N_RANDOM_POOL = 500
SIDE_PX, WIDE_PX, SHOW_PX = 200, 400, 600
RING_UM = 15.0
SLAB, DEPTH = 3, 12
PROCS = 8


def to_plate(d, stage):
  p = np.empty((len(d), 2))
  for v, k in d.groupby("view").indices.items():
    p[k] = sc.plate(v, d[["x_px", "y_px"]].to_numpy()[k], stage)
  d["px_um"], d["py_um"] = p[:, 0], p[:, 1]
  return d


def pools(stage, rng):
  um = ru.pr.ol.VARIANTS["o2"].um
  cols = ["view", "x_px", "y_px", "slice"]
  v2 = pd.read_parquet(ru.OUT / "stars.parquet")
  t = pd.read_parquet(ru.OUT / "points.parquet")
  t = t[(t.rule == NEXT_RULE) & (t.tol == NEXT_TOL) & (t.chance == 0) &
        (t.dirs >= NEXT_DIRS)].copy()
  t["x_px"], t["y_px"] = t.x_um / um[0], t.y_um / um[1]
  t["slice"] = t.z_um / um[2]
  s = pd.read_parquet(sf.UNION / "features.parquet",
                      columns=["union_row", "source", "slice"])
  u = pd.read_parquet(sf.UNION / "union.parquet",
                      columns=["view", "vx_px", "vy_px"])
  a = s[s.source == "A"].merge(
    u.rename(columns=dict(vx_px="x_px", vy_px="y_px")),
    left_on="union_row", right_index=True).reset_index(drop=True)
  half, mid = sc.st.TILE_PX, sc.st.CENTRE_PX
  a = a[((a[["x_px", "y_px"]] - mid).abs() <= half).all(axis=1)]
  r = v2.sample(N_RANDOM_POOL, random_state=SEED)[cols].copy()
  for k in ("x_px", "y_px"):
    r[k] = rng.uniform(mid - half, mid + half, len(r))
  d = {"v2_cand_5": v2[~v2.no_cand & (v2.dirs == 5)],
       "v2_cand_6up": v2[~v2.no_cand & (v2.dirs >= 6)],
       "v2_new": v2[v2.no_cand], "next_tier": t, "a_not_v2": a,
       "random": r}
  d = {k: to_plate(x[cols + (["dirs"] if "dirs" in x else [])]
                   .reset_index(drop=True), stage) for k, x in d.items()}
  old = pd.concat([pd.read_csv(sc.REPO / "results" / f)
                   for f in ca.LABELS])
  old = old.filename.str.extract(sf.CROP).astype(dict(x=float, y=float))
  old = old.rename(columns=dict(x="x_px", y="y_px")).reset_index(
    drop=True)
  seen = [to_plate(old, stage)]
  for f in (ru.OUT, sc.REPO / "results/line_stars"):
    seen.append(to_plate(pd.read_csv(f / "blind_key.csv"), stage))
  seen = cKDTree(pd.concat(seen)[["px_um", "py_um"]])
  inv2 = cKDTree(to_plate(v2, stage)[["px_um", "py_um"]])
  for k, x in d.items():
    p = x[["px_um", "py_um"]]
    ok = seen.query(p)[0] > SEEN_UM
    if not k.startswith("v2"):
      ok &= inv2.query(p)[0] > SEEN_UM
    d[k] = x[ok]
  return d


def cmd_sample(force):
  if (OUT / "key.csv").exists() and not force:
    raise SystemExit("key.csv exists; --force to redraw")
  rng = np.random.default_rng(SEED)
  d = pools(ca.load_stage(), rng)
  xy, rows = [], []

  def draw(k, n, stratum):
    got = 0
    for r in d[k].sample(frac=1, random_state=rng.integers(2 ** 31)
                         ).to_dict("records"):
      if got == n:
        break
      p = (r["px_um"], r["py_um"])
      if xy and cKDTree(xy).query(p)[0] <= DISTINCT_UM:
        continue
      xy.append(p)
      rows.append(dict(r, stratum=stratum, pool=len(d[k])))
      got += 1
    assert got == n, k

  for k, n in GROUPS.items():
    draw(k, n, k)
  n_main = len(rows)
  draw("v2_cand_5", N_PRACTICE - 1, "practice")
  draw("a_not_v2", 1, "practice")
  key = pd.DataFrame(rows[:n_main]).sample(
    frac=1, random_state=SEED).reset_index(drop=True)
  order = [(i, False) for i in range(n_main)]
  early = key[(key.stratum != "random") &
              (key.index < n_main - REPEAT_GAP)]
  for i in early.sample(REPEATS, random_state=SEED).index:
    lo = order.index((i, False)) + REPEAT_GAP + 1
    order.insert(int(rng.integers(lo, len(order) + 1)), (i, True))
  out = []
  for n, (i, rep) in enumerate(order):
    first = order.index((i, False)) + 1
    out.append(dict(key.loc[i], crop_id=f"{n + 1:03d}",
                    repeat_of=f"{first:03d}" if rep else ""))
  OUT.mkdir(parents=True, exist_ok=True)
  pd.DataFrame(out).to_csv(OUT / "key.csv", index=False)
  p = pd.DataFrame(rows[n_main:])
  p["crop_id"] = [f"p{i + 1}" for i in range(len(p))]
  p.to_csv(OUT / "practice_key.csv", index=False)
  print(f"{len(out)} crops ({n_main} distinct); pools "
        f"{ {k: len(x) for k, x in d.items()} }")


def ring(g, side):
  c = SHOW_PX // 2
  r = int(round(RING_UM / sf.PX_UM * SHOW_PX / side))
  cv2.circle(g, (c, c), r, ll.RAIL, 1, cv2.LINE_AA)
  return g


def render_view(job):
  view, rows, crops = job
  from module.reader import load_spng
  stack = load_spng(ll.VIEWS / f"{view}.json").read_stack().astype(
    np.float32)
  for r in rows:
    k = int(round(r["slice"]))
    det = np.stack([ll._crop(s, r["x_px"], r["y_px"], SIDE_PX)
                    for s in stack])
    wide = np.fmin.reduce([ll._crop(s, r["x_px"], r["y_px"], WIDE_PX)
                           for s in stack])
    slab = np.fmin.reduce(det[max(k - SLAB, 0):k + SLAB + 1])

    def grey(a, side):
      lo, hi = np.nanpercentile(a, ll.STRETCH_PCT)
      return ll._grey(a, lo, hi, SHOW_PX / side)

    cid = r["crop_id"]
    lo, hi = np.nanpercentile(det, ll.STRETCH_PCT)
    (crops / cid / "ov").mkdir(parents=True, exist_ok=True)
    for i in range(max(k - DEPTH, 0), min(k + DEPTH + 1, len(stack))):
      g = ll._grey(det[i], lo, hi, SHOW_PX / SIDE_PX)
      cv2.imwrite(str(crops / cid / f"s{i:02d}.png"), g[..., 0])
      cv2.imwrite(str(crops / cid / "ov" / f"s{i:02d}.png"),
                  ring(g, SIDE_PX))
    cv2.imwrite(str(crops / f"{cid}.png"), np.hstack(
      [grey(wide, WIDE_PX), ring(grey(slab, SIDE_PX), SIDE_PX)]))


def render(key_path, crops):
  key = pd.read_csv(key_path, dtype=dict(crop_id=str))
  crops.mkdir(parents=True, exist_ok=True)
  sha = hashlib.sha256(key_path.read_bytes()).hexdigest()
  stamp = crops / ll.KEY_STAMP
  if stamp.exists() and stamp.read_text().strip() != sha:
    raise SystemExit(f"{crops} was rendered from a different key.csv")
  stamp.write_text(sha + "\n")
  (crops / ll.START_FILE).write_text(json.dumps(
    {c: f"s{int(round(k)):02d}.png" for c, k in
     zip(key.crop_id, key.slice)}))
  jobs = [(v, g.to_dict("records"), crops)
          for v, g in key.groupby("view")]
  with ProcessPoolExecutor(PROCS) as pool:
    list(pool.map(render_view, jobs))
  print(f"{len(list(crops.glob('*.png')))} crops in {crops}")


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("cmd", choices=["sample", "render"])
  ap.add_argument("--force", action="store_true")
  args = ap.parse_args()
  if args.cmd == "sample":
    cmd_sample(args.force)
  else:
    render(OUT / "key.csv", OUT / "crops")
    render(OUT / "practice_key.csv", OUT / "practice")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
