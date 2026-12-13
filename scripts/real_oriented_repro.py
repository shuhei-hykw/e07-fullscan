#!/usr/bin/env python3
"""Oriented seed-follow lines on real full-scan views: chance level and
reproduction by the overlapping view.

extract  rich production export (export_hits_grid(rich=True), classifier
         denoising, Otsu mask) of every view in the --vx / --vy block;
         views with classifier training labels are skipped.
lines    oriented_lines.VARIANTS (default o2) on the elongated cells of
         every view and on its rot15 null (oriented_lines.rotate_tiles);
         segments, scores and the run time per view are saved.
score    cuts per view set from the pooled null at N chance lines per
         twoview score window area (long >= MIN_LEN_UM and short
         separately, as oriented_lines); then, per neighbouring pair,
         segment_repro's matching: the share of each line (>= MIN_OWN_UM
         inside the overlap) reproduced by the other view's lines,
         for real lines, null lines (matched against the other view's
         null) and the shifted control, per length bin. The cuts
         go to cuts.json (oriented_lines.py --fixed-cuts).

  python scripts/real_oriented_repro.py extract
  python scripts/real_oriented_repro.py lines
  python scripts/real_oriented_repro.py score
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import oriented_lines as ol                                   # noqa: E402
import segment_repro as sr                                    # noqa: E402
import twoview_recall as tv                                   # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402
from module.seedfollow import Finder                          # noqa: E402

OUT = REPO / "results/real_oriented"
VX = (21, 23)
VY = (21, 23)
NULL = "rot15"
PROCS = 8
SEED = 20261214
# twoview score window (px) the chance levels are quoted for
WINDOW_AREA_PX2 = (2 * tv.SCORE_PX) ** 2
VIEW_AREA_PX2 = sr.IMAGE_PX ** 2
LEN_BINS_UM = (0, 20, 50, 100, np.inf)
_CLF = None


def views():
  labelled = {f.name.split("__")[-2].split(".")[0]
              for f in sr.LABELS.glob("*.json")}
  out = {}
  for k, p in sorted(sr.view_paths(VX, VY).items()):
    if p.stem in labelled:
      print(f"skip {p.stem} (classifier training labels)")
    else:
      out[k] = p
  return out


def _init():
  global _CLF
  from module.track_classifier import build_training_set, train_classifier
  _CLF = train_classifier(*build_training_set(sr.LABELS))


def extract_one(path):
  from module.matlab_export import _GRAPH_CELL_PX, export_hits_grid
  f = OUT / f"{path.stem}_rich.npy"
  if not f.exists():
    pl = export_hits_grid(path, cell=_GRAPH_CELL_PX,
                          denoise_method="classifier", classifier=_CLF,
                          mask="otsu", rich=True)
    np.save(f, pl.astype(np.float32))
  pl = np.load(f)
  ref = sr.OUT / f"{path.stem}_hits.npy"
  same = "no cache"
  if ref.exists():
    r = np.load(ref)
    same = str(len(r) == len(pl) and np.allclose(
      r, pl[:, :3] - _ORIGIN_OFFSET, atol=1e-3))
  return f"{path.stem}: {len(pl)} hits, matches segment_eval {same}"


def oriented(path):
  """0-based x, y, slice, cos 2a, sin 2a, n of the elongated cells."""
  h = np.load(OUT / f"{path.stem}_rich.npy").astype(float)
  h[:, :3] -= _ORIGIN_OFFSET
  h = h[h[:, ol.COL["cell_elong"]] >= ol.ELONG_MIN]
  a = 2.0 * h[:, ol.COL["cell_ang"]]
  return np.c_[h[:, :3], np.cos(a), np.sin(a), h[:, ol.COL["n"]]]


def lines_one(job):
  path, seed, names = job
  x = oriented(path)
  um = np.array([sr.UM_PER_PX, sr.UM_PER_PX, ol.VARIANTS["o2"].um[2]])
  tile, shuf = ol.NULLS[NULL]
  sets = {"real": x, "null": ol.rotate_tiles(
    x, np.random.default_rng(seed), um, tile, shuf)}
  out, msg = {}, []
  for name in names:
    for kind, h in sets.items():
      t0 = time.time()
      seg, sig = Finder(h, ol.VARIANTS[name]).segments()
      out[f"{name}_{kind}_seg"], out[f"{name}_{kind}_sig"] = seg, sig
      out[f"{name}_{kind}_sec"] = time.time() - t0
      msg.append(f"{name}/{kind} {seg.shape[2]} segs "
                 f"{out[f'{name}_{kind}_sec']:.0f} s")
  np.savez_compressed(OUT / f"{path.stem}_lines.npz", n_hits=len(x), **out)
  return f"{path.stem}: {len(x)} oriented hits; " + ", ".join(msg)


def seg_len_um(seg, um):
  return np.linalg.norm((seg[1] - seg[0]).T * um, axis=1)


def score(args):
  vs = {k: p for k, p in views().items()
        if (OUT / f"{p.stem}_lines.npz").exists()}
  geo = {k: sr.stage_of(p) for k, p in vs.items()}
  um = np.array([sr.UM_PER_PX, sr.UM_PER_PX, ol.VARIANTS["o2"].um[2]])
  d = {k: np.load(OUT / f"{p.stem}_lines.npz") for k, p in vs.items()}
  n_win = len(vs) * VIEW_AREA_PX2 / WINDOW_AREA_PX2
  rows, text, cuts = [], [], {}
  for name in args.variants:
    cuts[name] = {}
    for n in ol.CHANCE_PER_WINDOW:
      cut = []
      for long in (True, False):
        sc = []
        for z in d.values():
          seg, sig = z[f"{name}_null_seg"], z[f"{name}_null_sig"]
          ln = seg_len_um(seg, um)
          sc += list(sig[(ln >= ol.MIN_LEN_UM) == long])
        sc = np.sort(sc)[::-1]
        k = int(n * n_win)
        cut.append(float(sc[k]) if k < len(sc) else -np.inf)
      cuts[name][n] = cut
      sel = {}
      for kind in ("real", "null"):
        for v, z in d.items():
          seg, sig = z[f"{name}_{kind}_seg"], z[f"{name}_{kind}_sig"]
          ok = ol.passes(sig, seg_len_um(seg, um), cut)
          sel[kind, v] = [seg[:, :, j] for j in np.flatnonzero(ok)]
      per_win = {kind: np.array([len(sel[kind, v]) for v in d]) /
                 (VIEW_AREA_PX2 / WINDOW_AREA_PX2)
                 for kind in ("real", "null")}
      text.append(f"{name} N {n}: cut long {cut[0]:.2f} short "
                  f"{cut[1]:.2f}; lines per window real "
                  f"{per_win['real'].mean():.1f} null "
                  f"{per_win['null'].mean():.1f} (views "
                  f"{per_win['null'].min():.1f}-"
                  f"{per_win['null'].max():.1f})")
      rows += repro_rows(sel, geo, d, name, n)
  (OUT / "cuts.json").write_text(json.dumps(cuts, indent=1))
  out = pd.DataFrame(rows)
  out.to_csv(OUT / "repro.csv", index=False)
  g = out.groupby(["method", "chance", "kind", "len_bin"])
  tab = g.agg(lines=("lines", "sum"), repro=("repro", "mean"),
              control=("control", "mean")).round(3)
  sec = {k: float(np.mean([z[k] for z in d.values()]))
         for k in d[next(iter(d))].files if k.endswith("_sec")}
  text.append("mean run time per view (s): " + ", ".join(
    f"{k[:-4]} {v:.0f}" for k, v in sec.items()))
  text = "\n".join(text) + "\n\n" + tab.to_string() + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)


def repro_rows(sel, geo, d, name, n):
  rows = []
  pairs = [(a, b) for a in d for b in d if a != b and
           abs(a[0] - b[0]) <= 1 and abs(a[1] - b[1]) <= 1]
  r_um = max(sr.MATCH_PX) * sr.UM_PER_PX
  for kind in ("real", "null"):
    for a, b in pairs:
      sa, sb = sr.sample(sel[kind, a]), sr.sample(sel[kind, b])
      if not len(sa) or not len(sb):
        continue
      src, dst, w, owner = sr.overlap(sa, sb, geo[a], geo[b])
      if not len(w):
        continue
      dm, _ = sr.best_match(src, dst, r_um, sr.MATCH_DZ_UM)
      dc, _ = sr.best_match(src, dst, r_um, sr.MATCH_DZ_UM,
                            shift=(sr.CONTROL_SHIFT_UM,
                                   sr.CONTROL_SHIFT_UM))
      own, own_c = sr.owner_repro(owner, w, dm <= r_um, dc <= r_um)
      for lo, hi in zip(LEN_BINS_UM[:-1], LEN_BINS_UM[1:]):
        s = (own[1] >= lo) & (own[1] < hi)
        if s.any():
          rows.append(dict(method=name, chance=n, kind=kind, view=a,
                           other=b, len_bin=f"{lo:g}-{hi:g}",
                           lines=int(s.sum()), repro=own[0][s].mean(),
                           control=own_c[0][s].mean()))
  return rows


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("cmd", choices=("extract", "lines", "score"))
  ap.add_argument("--variants", nargs="+", default=["o2"])
  args = ap.parse_args()
  OUT.mkdir(parents=True, exist_ok=True)
  vs = views()
  if args.cmd == "extract":
    with ProcessPoolExecutor(min(PROCS, len(vs)),
                             initializer=_init) as pool:
      for line in pool.map(extract_one, vs.values()):
        print(line, flush=True)
  elif args.cmd == "lines":
    jobs = [(p, SEED + i, args.variants) for i, p in enumerate(vs.values())]
    with ProcessPoolExecutor(min(PROCS, len(vs))) as pool:
      for line in pool.map(lines_one, jobs):
        print(line, flush=True)
  else:
    score(args)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
