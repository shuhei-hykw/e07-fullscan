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
         null; pnull: tiles fixed on the plate, so both views get the
         same null) and the shifted control, per length and score bin;
         "loose" matches against the other view's lines at LOOSE_N. The cuts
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
PLATE_TILE_UM = 15.0
HASH_A, HASH_B, HASH_C = 12.9898, 78.233, 43758.5453
LOOSE_N = 100            # chance level of the loose cut on the other view
KINDS = ("real", "null", "pnull")
SCORE_Q = 4
EDGE_BINS_PX = (0, 100, 300, 600, 2048)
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


def tile_angle(key):
  """Pseudo-random angle per plate tile, the same in every view."""
  h = np.sin(key[:, 0] * HASH_A + key[:, 1] * HASH_B) * HASH_C
  return 2 * np.pi * (h - np.floor(h))


def plate_rotate(x, stage_xy):
  """rot15 null with tiles fixed on the plate: positions and
  orientations of every PLATE_TILE_UM tile rotated by tile_angle, so
  overlapping views get the same null."""
  xy = stage_xy + (x[:, :2] - sr.CENTRE_PX) @ sr.PX_TO_UM.T
  key = np.floor(xy / PLATE_TILE_UM)
  ang = tile_angle(key)
  ctr = (key + 0.5) * PLATE_TILE_UM
  c, s = np.cos(ang), np.sin(ang)
  v = xy - ctr
  xy2 = ctr + np.c_[v[:, 0] * c - v[:, 1] * s, v[:, 0] * s + v[:, 1] * c]
  a = 0.5 * np.arctan2(x[:, 4], x[:, 3])
  d = np.c_[np.cos(a), np.sin(a)] @ sr.PX_TO_UM.T
  d = np.c_[d[:, 0] * c - d[:, 1] * s, d[:, 0] * s + d[:, 1] * c]
  d = d @ sr.UM_TO_PX.T
  a2 = 2 * np.arctan2(d[:, 1], d[:, 0])
  y = x.copy()
  y[:, :2] = (xy2 - stage_xy) @ sr.UM_TO_PX.T + sr.CENTRE_PX
  y[:, 3], y[:, 4] = np.cos(a2), np.sin(a2)
  return y


def lines_one(job):
  path, seed, names = job
  x = oriented(path)
  um = np.array([sr.UM_PER_PX, sr.UM_PER_PX, ol.VARIANTS["o2"].um[2]])
  tile, shuf = ol.NULLS[NULL]
  sets = {"real": x, "null": ol.rotate_tiles(
    x, np.random.default_rng(seed), um, tile, shuf),
          "pnull": plate_rotate(x, sr.stage_of(path)[0])}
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
  rows, text, cuts, sels = [], [], {}, {}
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
      for kind in KINDS:
        if f"{name}_{kind}_seg" not in d[next(iter(d))].files:
          continue
        for v, z in d.items():
          seg, sig = z[f"{name}_{kind}_seg"], z[f"{name}_{kind}_sig"]
          ok = np.flatnonzero(ol.passes(sig, seg_len_um(seg, um), cut))
          sel[kind, v] = ([seg[:, :, j] for j in ok], sig[ok])
      kinds = sorted({k for k, _ in sel})
      per_win = {kind: np.array([len(sel[kind, v][0]) for v in d]) /
                 (VIEW_AREA_PX2 / WINDOW_AREA_PX2) for kind in kinds}
      text.append(f"{name} N {n}: cut long {cut[0]:.2f} short "
                  f"{cut[1]:.2f}; lines per window " + ", ".join(
                    f"{k} {per_win[k].mean():.1f} ({per_win[k].min():.1f}"
                    f"-{per_win[k].max():.1f})" for k in kinds))
      sels[name, n] = sel
  for (name, n), sel in sels.items():
    loose = sels.get((name, LOOSE_N), sel)
    for kind in {k for k, _ in sel}:
      rows += repro_rows(sel, sel, geo, d, name, n, kind, "same")
      rows += repro_rows(sel, loose, geo, d, name, n, kind, "loose")
  (OUT / "cuts.json").write_text(json.dumps(cuts, indent=1))
  out = pd.DataFrame(rows)
  out.to_csv(OUT / "repro.csv", index=False)
  out["len_bin"] = pd.cut(out.len_um, LEN_BINS_UM, right=False)
  g = out.groupby(["method", "chance", "match", "kind", "len_bin"],
                  observed=True)
  tab = g.agg(lines=("repro", "size"), repro=("repro", "mean"),
              control=("control", "mean")).round(3).to_string()
  e = out[(out.len_um >= ol.MIN_LEN_UM) & (out.match == "same")].copy()
  e["edge"] = pd.cut(np.minimum(e.edge_a, e.edge_b), EDGE_BINS_PX)
  tab += "\n\nlines >= MIN_LEN_UM by distance to the nearer border\n"
  tab += e.groupby(["method", "chance", "kind", "edge"],
                   observed=True).agg(lines=("repro", "size"),
                                      repro=("repro", "mean")).round(3
                                      ).to_string()
  # by score quartile of the real lines >= MIN_LEN_UM (same match)
  r = out[(out.kind == "real") & (out.len_um >= ol.MIN_LEN_UM)].copy()
  r["score_q"] = r.groupby(["method", "chance", "match"]).score.transform(
    lambda v: pd.qcut(v, SCORE_Q, labels=False, duplicates="drop"))
  tab += "\n\nreal lines >= MIN_LEN_UM by score quartile\n"
  tab += r.groupby(["method", "chance", "match", "score_q"]).agg(
    lines=("repro", "size"), score=("score", "median"),
    repro=("repro", "mean"), control=("control", "mean")).round(3
    ).to_string()
  sec = {k: float(np.mean([z[k] for z in d.values()]))
         for k in d[next(iter(d))].files if k.endswith("_sec")}
  text.append("mean run time per view (s): " + ", ".join(
    f"{k[:-4]} {v:.0f}" for k, v in sec.items()))
  text = "\n".join(text) + "\n\n" + tab + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)


def edge_px(xy):
  """Distance (px) of a point to the nearest image border."""
  return float(min(xy.min(), (sr.IMAGE_PX - 1 - xy).min()))


def repro_rows(src_sel, dst_sel, geo, d, name, n, kind, match):
  """One row per source line with >= sr.MIN_OWN_UM in the overlap:
  reproduced (>= sr.OWN_REPRO of it matched by dst lines) and control."""
  rows = []
  pairs = [(a, b) for a in d for b in d if a != b and
           abs(a[0] - b[0]) <= 1 and abs(a[1] - b[1]) <= 1]
  r_um = max(sr.MATCH_PX) * sr.UM_PER_PX
  for a, b in pairs:
    (pa, siga), (pb, _) = src_sel[kind, a], dst_sel[kind, b]
    sa, sb = sr.sample(pa), sr.sample(pb)
    if not len(sa) or not len(sb):
      continue
    src, dst, w, owner = sr.overlap(sa, sb, geo[a], geo[b])
    if not len(w):
      continue
    dm, _ = sr.best_match(src, dst, r_um, sr.MATCH_DZ_UM)
    dc, _ = sr.best_match(src, dst, r_um, sr.MATCH_DZ_UM,
                          shift=(sr.CONTROL_SHIFT_UM, sr.CONTROL_SHIFT_UM))
    k = len(pa)
    tot = np.bincount(owner, w, k)
    f = np.bincount(owner, w * (dm <= r_um), k)
    fc = np.bincount(owner, w * (dc <= r_um), k)
    mid = np.array([q[:, :2].mean(axis=0) for q in pa])
    mid_b = sr.to_px(geo[a][0] + (mid - sr.CENTRE_PX) @ sr.PX_TO_UM.T,
                     geo[b][0])
    for j in np.flatnonzero(tot * sr.UM_PER_PX >= sr.MIN_OWN_UM):
      rows.append(dict(edge_a=edge_px(mid[j]), edge_b=edge_px(mid_b[j]),
                       method=name, chance=n, kind=kind, match=match,
                       view=a, other=b, len_um=tot[j] * sr.UM_PER_PX,
                       score=siga[j],
                       repro=f[j] / tot[j] >= sr.OWN_REPRO,
                       control=fc[j] / tot[j] >= sr.OWN_REPRO))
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
