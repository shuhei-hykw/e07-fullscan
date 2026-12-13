#!/usr/bin/env python3
"""Orientation-gated seed-follow lines, calibrated on a rotation null.

Per twoview event, the rich export (scripts/export_rich.py) of the
twoview_recall.py window is cut to the elongated cells (cell elongation
>= ELONG_MIN, i.e. oriented points) and seedfollow runs with the
orientation gate (Config.ang_tol_deg) for every VARIANTS entry. The
same runs on every NULLS entry: each tile (side in um) is rotated by
a random angle about its centre, the cell orientations rotated with
it, and with "shuf" the orientations are then permuted over the
points (lines inside one tile do not survive that).

Score cuts are set per null so that it keeps at most N lines >=
MIN_LEN_UM per window, and separately at most N shorter lines (N in
CHANCE_PER_WINDOW); at each pair of cuts the
per-track metrics of twoview_recall.score_tracks (x, y angle only) are
written. The plain sf lines and the B' polylines of
results/twoview_recall_lines at their rotate-null cuts (SF_CUTS on the
score, BASE_CUTS on the length; results/line_null_rot) are added for
comparison under the null name "rot15" (their short lines dropped).

  python scripts/oriented_lines.py DATASET_DIR [...] --events-per-set 10
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import (                            # noqa: E402
  _ORIGIN_OFFSET, _PL_VARNAMES, _RICH_VARNAMES,
)
from module.seedfollow import Config, Finder                  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
RICH = REPO / "results/export_rich"
LINES = REPO / "results/twoview_recall_lines"
OUT = REPO / "results/oriented_lines"
COL = {k: i for i, k in enumerate(_PL_VARNAMES + _RICH_VARNAMES)}
ELONG_MIN = 0.5
TILE_UM = 15.0
MIN_LEN_UM = 20.0
ANG_TOL_DEG = 15.0
SHORT_MIN_POINTS = 2
WEIGHT_CAP = 3.0          # x median weight
SQRT = 0.5
_W2 = dict(ang_tol_deg=ANG_TOL_DEG, weighted=True,
           min_points=SHORT_MIN_POINTS)
VARIANTS = {
  "o2": Config(ang_tol_deg=ANG_TOL_DEG),
  "o2wm2": Config(**_W2),
  "o2wcm2": Config(**_W2, weight_cap=WEIGHT_CAP),
  "o2wsm2": Config(**_W2, weight_pow=SQRT),
}
N_BOOT = 1000
# name: (tile side um, permute orientations)
NULLS = {"rot15": (15.0, False), "rot5": (5.0, False),
         "rot15shuf": (15.0, True)}
CHANCE_PER_WINDOW = (100, 30, 10, 3, 1)
# plain sf cuts from the rotate null (results/line_null_rot, 10 events)
SF_CUTS = {100: 8.22, 30: 13.05, 10: 17.4, 3: 23.64, 1: 28.0}
# B' polyline length cuts (um) from the same null and windows
BASE_CUTS = {100: 136.7, 30: 188.5, 10: 240.1, 3: 341.7, 1: 491.9}
SEED = 20261213
PROCS = 10


def oriented_hits(ds, ev, c):
  """0-based x, y, slice, cos 2a, sin 2a, n of the elongated cells in
  the window around c (0-based)."""
  h = np.load(RICH / f"{ds}_{ev}_rich.npy").astype(float)
  h[:, :3] -= _ORIGIN_OFFSET
  lo = np.maximum(c - tv.WINDOW_PX, 0.0)
  h = h[((h[:, :2] >= lo) & (h[:, :2] < c + tv.WINDOW_PX)).all(axis=1)]
  h = h[h[:, COL["cell_elong"]] >= ELONG_MIN]
  a = 2.0 * h[:, COL["cell_ang"]]
  return np.c_[h[:, :3], np.cos(a), np.sin(a), h[:, COL["n"]]]


def rotate_tiles(x, rng, um, tile_um=TILE_UM, shuf=False):
  """Rotate positions and orientations of every tile_um tile; with
  shuf permute the orientations over the points afterwards."""
  t = tile_um / um[0]
  key = np.floor(x[:, :2] / t).astype(np.int64)
  _, inv = np.unique(key, axis=0, return_inverse=True)
  ang = rng.uniform(0, 2 * np.pi, inv.max() + 1)[inv]
  ctr = (key + 0.5) * t
  v = x[:, :2] - ctr
  y = x.copy()
  y[:, 0] = ctr[:, 0] + v[:, 0] * np.cos(ang) - v[:, 1] * np.sin(ang)
  y[:, 1] = ctr[:, 1] + v[:, 0] * np.sin(ang) + v[:, 1] * np.cos(ang)
  a2 = np.arctan2(x[:, 4], x[:, 3]) + 2.0 * ang
  y[:, 3], y[:, 4] = np.cos(a2), np.sin(a2)
  if shuf:
    y[:, 3:5] = y[rng.permutation(len(y)), 3:5]
  return y


def in_score(polys, c, um):
  """(mask of lines with midpoint in the scored window, 3D length um)."""
  if not polys:
    return np.zeros(0, bool), np.zeros(0)
  mid = np.array([(q[0, :2] + q[-1, :2]) / 2 for q in polys])
  ok = (np.abs(mid - c) < tv.SCORE_PX).all(axis=1)
  length = np.array([np.linalg.norm(np.diff(q * um, axis=0), axis=1).sum()
                     for q in polys])
  return ok, length


def run_event(job):
  ds, ev, seed, names, nulls, refs, save = job
  truth = json.loads((ev / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  x = oriented_hits(ds, ev.name, c)
  rng = np.random.default_rng(seed)
  sets = {"real": x}
  for k in nulls:
    sets[k] = rotate_tiles(x, rng, um, *NULLS[k])
  res = {}
  for name in names:
    cfg = VARIANTS[name]
    for kind, h in sets.items():
      seg, sig = Finder(h, cfg).segments()
      res[name, kind] = (as_polys(seg), sig)
      if save is not None and kind == "real":
        np.savez_compressed(save / f"{ds}_{ev.name}_{name}.npz",
                            seg=seg, sig=sig)
  if refs:
    sf = np.load(LINES / f"{ds}_{ev.name}_sf_poly.npz")
    res["sf", "real"] = (as_polys(sf["seg"]), sf["sig"])
    base = base_polys(ds, ev.name)
    res["base", "real"] = (base, in_score(base, c, um)[1])
  print(f"{ds}/{ev.name}: {len(x)} oriented hits", flush=True)
  return ds, ev, c, um, res


def base_polys(ds, ev):
  """B' polylines (k x 3, px / slice) of the event."""
  z = np.load(LINES / f"{ds}_{ev}_base_poly.npz")
  return [q for q in np.split(z["xyz"], np.cumsum(z["n"])[:-1])
          if len(q) >= 2]


def as_polys(seg):
  """Segments (2, 3, M) as a list of 2 x 3 polylines."""
  return [seg[:, :, j] for j in range(seg.shape[2])]


def score(truth, polys, c):
  t = dict(truth, physical_dz_um=1e-9)       # x, y angle only
  return tv.score_tracks(t, polys, np.zeros((0, 3)), c - tv.SCORE_PX,
                         c + tv.SCORE_PX)


def passes(sig, length, cut):
  """Lines over the long or the short cut, by their length."""
  return np.where(length >= MIN_LEN_UM, sig >= cut[0], sig >= cut[1])


def halves(d):
  """rec_clean on the even and odd events (choose on one, check on the
  other) and an event-bootstrap 68 % interval on all."""
  d = d.copy()
  d["half"] = d.event.str[-1].astype(int) % 2
  key = ["null", "method", "chance"]
  ev = d.groupby(key + ["dataset", "event"]).rec_clean.agg(["sum", "size"])
  rng = np.random.default_rng(SEED)
  rows = []
  for k, g in ev.groupby(level=[0, 1, 2]):
    s, m = g["sum"].to_numpy(), g["size"].to_numpy()
    b = rng.integers(0, len(s), (N_BOOT, len(s)))
    r = s[b].sum(axis=1) / m[b].sum(axis=1)
    rows.append(dict(zip(key, k), lo=np.quantile(r, 0.16),
                     hi=np.quantile(r, 0.84)))
  out = d.groupby(key + ["half"]).rec_clean.mean().unstack("half")
  out.columns = ["even", "odd"]
  out = out.join(pd.DataFrame(rows).set_index(key))
  return "rec_clean by event half, bootstrap 68 %\n" + \
    out.round(3).to_string()


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--events-per-set", type=int, default=10)
  ap.add_argument("--out", type=Path, default=OUT)
  ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
  ap.add_argument("--save-lines", action="store_true",
                  help="write <out>/lines/<ds>_<ev>_<variant>.npz")
  ap.add_argument("--fixed-cuts", type=Path, default=None,
                  help="JSON {variant: {N: [long, short]}}: use these "
                  "cuts (null name 'fixed'), run no null, no sf / B'")
  args = ap.parse_args()
  fixed = (json.loads(args.fixed_cuts.read_text()) if args.fixed_cuts
           else None)
  nulls = [] if fixed else list(NULLS)
  save = args.out / "lines" if args.save_lines else None
  if save is not None:
    save.mkdir(parents=True, exist_ok=True)
  args.out.mkdir(parents=True, exist_ok=True)
  jobs = []
  for d in args.datasets:
    evs = sorted(e for e in d.glob("ev*") if e.is_dir())
    jobs += [(d.name, e, SEED + i, args.variants, nulls, not fixed, save)
             for i, e in
             enumerate(evs[:args.events_per_set])]
  with ProcessPoolExecutor(PROCS) as pool:
    out = list(pool.map(run_event, jobs))
  n_win = len(out)
  cuts = {}
  if fixed:
    cuts = {(name, "fixed", int(n)): tuple(v)
            for name, cn in fixed.items() if name in args.variants
            for n, v in cn.items()}
  else:
    cuts = {("sf", "rot15", n): (k, np.inf) for n, k in SF_CUTS.items()}
    cuts.update({("base", "rot15", n): (k, np.inf)
                 for n, k in BASE_CUTS.items()})
  for name in args.variants:
    for null in nulls:
      sc = ([], [])
      for _, _, c, um, res in out:
        polys, sig = res[name, null]
        ok, length = in_score(polys, c, um)
        sc[0].extend(sig[ok & (length >= MIN_LEN_UM)])
        sc[1].extend(sig[ok & (length < MIN_LEN_UM)])
      sc = [np.sort(v)[::-1] for v in sc]
      for n in CHANCE_PER_WINDOW:
        k = n * n_win
        cuts[name, null, n] = tuple(v[k] if k < len(v) else -np.inf
                                    for v in sc)
  cnt = []
  for (name, null, n), cut in cuts.items():
    kinds = (("real",) if name in ("sf", "base") or null == "fixed"
             else ("real", null))
    for kind in kinds:
      for _, _, c, um, res in out:
        polys, sig = res[name, kind]
        ok, length = in_score(polys, c, um)
        ok &= passes(sig, length, cut)
        cnt.append(dict(method=name, null=null, chance=n,
                        kind="real" if kind == "real" else "null",
                        short=int((ok & (length < MIN_LEN_UM)).sum()),
                        long=int((ok & (length >= MIN_LEN_UM)).sum())))
  cnt = pd.DataFrame(cnt).groupby(["null", "method", "chance", "kind"])[
    ["short", "long"]].mean().unstack("kind").round(1)
  rows = []
  for ds, ev, c, um, res in out:
    truth = json.loads((ev / "truth.json").read_text())
    for (name, null, n), cut in cuts.items():
      polys, sig = res[name, "real"]
      _, length = in_score(polys, c, um)
      sel = [q for q, k in zip(polys, passes(sig, length, cut)) if k]
      ok, length = in_score(sel, c, um)
      for r in score(truth, sel, c):
        r.update(dataset=ds, event=ev.name, method=name, null=null,
                 chance=n, cut=cut[0], cut_short=cut[1],
                 lines=int((ok & (length >= MIN_LEN_UM)).sum()))
        rows.append(r)
  d = pd.DataFrame(rows)
  d.to_csv(args.out / "tracks.csv", index=False)
  g = d.groupby(["null", "method", "chance"])
  text = f"{n_win} events; rec_clean, x, y angle; cut per chance level\n"
  text += g.agg(cut=("cut", "first"), cut_s=("cut_short", "first"),
                rec=("rec", "mean"),
                clean=("rec_clean", "mean"),
                ctl=("rec_ctl", "mean"),
                lines=("lines", "mean")).round(3).to_string() + "\n\n"
  text += d.pivot_table(index=["null", "method", "chance"],
                        columns="name",
                        values="rec_clean").round(2).to_string() + "\n"
  text += "\nlines per window at the cut (short < MIN_LEN_UM)\n"
  text += cnt.to_string() + "\n\n" + halves(d) + "\n"
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
