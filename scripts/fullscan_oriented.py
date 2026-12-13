#!/usr/bin/env python3
"""Oriented seed-follow (o2) lines on every full-scan view.

run    per view: the rich production export (as real_oriented_repro
       extract; the classifier is trained once into <out>/classifier.pkl
       and its hash goes to manifest.json with the commit and Config),
       o2 lines on its elongated cells and on their rot15 null, saved as
       <out>/views/<stem>_rich.npy and <stem>_lines.npz: for real and
       null every segment before any cut (seg, sig), its line id, point
       count and member rows of the rich export (flat, split at
       offsets), plus stage position, seed and run times. Files are
       written atomically, so a rerun skips finished views. Views with
       classifier training labels are run and flagged at the cut step.
cut    cuts from the pooled null of all finished views at N chance
       lines per twoview score window (long and short lines apart, as
       oriented_lines; N = 100 lets every long line through);
       cuts.json; lines.parquet: every real segment over the loosest
       cut, with view, pixel and plate (um) ends, score, 3D length, dip,
       point count, distance of its nearer end to its own view border
       (px), the tightest N it passes and the training-label flag. A
       plate line appears once per view that sees it (no merging);
       views.csv: per-view counts for quality checks.
support for every long line of lines.parquet, the share of its member
       hits (elongated cells) inside the neighbour view that places its
       midpoint farthest from that view's border, which have a
       neighbour elongated cell within HIT_R_PX in xy, DZ_TOL_UM in
       depth (after the pair's depth offset, the mode of xy-matched
       hit depth differences) and ANG_TOL_DEG in orientation (orepro;
       repro: position only), each with a CONTROL_UM shifted control;
       support.parquet (seg, view, other, edge_other_px, dz0_um, ...).

  python scripts/fullscan_oriented.py run [--first N] [--last N]
  python scripts/fullscan_oriented.py run --pick 0 44 1012 --out DIR
  python scripts/fullscan_oriented.py cut
  python scripts/fullscan_oriented.py support
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import multiprocessing as mp
import os
import pickle
import subprocess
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
import real_oriented_repro as ro                              # noqa: E402
import segment_repro as sr                                    # noqa: E402
from fullscan_bprime import VIEWS                             # noqa: E402
from module.matlab_export import _ORIGIN_OFFSET               # noqa: E402

OUT = REPO / "results/fullscan_oriented"
VARIANT = "o2"
PROCS = 16
SEED = 20261214
CUT_NS = (100, 30, 10)
EDGE_PX = 300            # border band of the edge share in views.csv
# support: hit support of each long line by the neighbour view that
# places its midpoint farthest from its own border
SUP_EDGE_PX = 30         # member hits this far inside the neighbour
HIT_R_PX = 4.0           # xy match radius (as twoview_hit_support)
DZ_TOL_UM = 4.5          # 1.5 stage steps of 3 um
DZ_PAIR_R_PX = 2.0       # xy radius of the pair depth-offset estimate
DZ_PAIR_N = 20000        # hits sampled for it
DZ_BIN_UM = 1.0
DZ_RANGE_UM = 40.0
ANG_TOL_DEG = 15.0
CONTROL_UM = 40.0        # shifted control, as segment_repro
K_NEAR = 8
MIN_MEMBERS = 10
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
_CLF = None


def labelled():
  return {f.name.split("__")[-2].split(".")[0]
          for f in sr.LABELS.glob("*.json")}


def _init(clf_path):
  global _CLF
  with open(clf_path, "rb") as fh:
    _CLF = pickle.load(fh)


def _save_npy(f, a):
  tmp = f.with_name(f.name + ".tmp.npy")
  np.save(tmp, a)
  os.replace(tmp, f)


def oriented(fr):
  """o2 input (0-based x, y, slice, cos 2a, sin 2a, n) of the elongated
  cells, and their row numbers in the rich export."""
  h = np.load(fr).astype(float)
  rows = np.flatnonzero(h[:, ol.COL["cell_elong"]] >= ol.ELONG_MIN)
  h = h[rows]
  h[:, :3] -= _ORIGIN_OFFSET
  a = 2.0 * h[:, ol.COL["cell_ang"]]
  return np.c_[h[:, :3], np.cos(a), np.sin(a), h[:, ol.COL["n"]]], rows


def run_one(job):
  path, seed, vdir = job
  from module.matlab_export import _GRAPH_CELL_PX, export_hits_grid
  from module.seedfollow import Finder
  fl = vdir / f"{path.stem}_lines.npz"
  if fl.exists():
    return f"{path.stem}: done"
  t0 = time.time()
  fr = vdir / f"{path.stem}_rich.npy"
  if not fr.exists():
    pl = export_hits_grid(path, cell=_GRAPH_CELL_PX,
                          denoise_method="classifier", classifier=_CLF,
                          mask="otsu", rich=True)
    _save_npy(fr, pl.astype(np.float32))
  t1 = time.time()
  x, rows = oriented(fr)
  um = np.array([sr.UM_PER_PX, sr.UM_PER_PX, ol.VARIANTS[VARIANT].um[2]])
  tile, shuf = ol.NULLS[ro.NULL]
  sets = {"real": x, "null": ol.rotate_tiles(
    x, np.random.default_rng(seed), um, tile, shuf)}
  stage_xy, stage_z = sr.stage_of(path)
  out = dict(n_rich=int(np.load(fr, mmap_mode="r").shape[0]),
             n_hits=len(x), export_sec=t1 - t0, seed=seed,
             stage_xy_um=stage_xy, stage_z_um=stage_z)
  for kind, h in sets.items():
    assert len(h) == len(x)
    t = time.time()
    seg, sig, det = Finder(h, ol.VARIANTS[VARIANT]).segments(detail=True)
    out[f"{kind}_seg"], out[f"{kind}_sig"] = seg, sig
    out[f"{kind}_sec"] = time.time() - t
    out[f"{kind}_line"] = det["line"]
    out[f"{kind}_npts"] = det["n_points"]
    out[f"{kind}_members"] = rows[det["members"]]   # rich export rows
    out[f"{kind}_offsets"] = det["offsets"]
  tmp = fl.with_name(fl.name + ".tmp.npz")
  np.savez_compressed(tmp, **out)
  os.replace(tmp, fl)
  return (f"{path.stem}: {len(x)} oriented hits, export {t1 - t0:.0f} s, "
          f"real {out['real_seg'].shape[2]} segs {out['real_sec']:.0f} s, "
          f"null {out['null_seg'].shape[2]} {out['null_sec']:.0f} s")


def provenance(args):
  """Trained classifier (once, shared by the workers) and manifest."""
  from module.track_classifier import build_training_set, train_classifier
  clf_path = args.out / "classifier.pkl"
  if not clf_path.exists():
    with open(clf_path, "wb") as fh:
      pickle.dump(train_classifier(*build_training_set(sr.LABELS)), fh)
  man = args.out / "manifest.json"
  if not man.exists():
    git = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(REPO), "status",
                            "--porcelain", "module", "scripts"],
                           capture_output=True, text=True).stdout
    man.write_text(json.dumps(dict(
      commit=git, dirty=bool(dirty.strip()), variant=VARIANT,
      config=dataclasses.asdict(ol.VARIANTS[VARIANT]), null=ro.NULL,
      seed=SEED, views=str(VIEWS),
      classifier_sha256=hashlib.sha256(clf_path.read_bytes()).hexdigest(),
      started=time.strftime("%Y-%m-%d %H:%M:%S %Z")), indent=1,
      default=str))
  return clf_path


def run(args):
  vdir = args.out / "views"
  vdir.mkdir(parents=True, exist_ok=True)
  for v in THREAD_VARS:
    os.environ[v] = "1"
  allv = sorted(VIEWS.glob("*.json"))
  pick = args.pick or range(len(allv))[args.first:args.last]
  vs = [(i, allv[i]) for i in pick]
  # the seed follows the view's index, so a pilot and the full run agree
  jobs = [(p, SEED + i, vdir) for i, p in vs
          if not (vdir / f"{p.stem}_lines.npz").exists()]
  print(f"{len(jobs)} of {len(vs)} views to run", flush=True)
  clf_path = provenance(args)
  # spawn: the export uses CUDA, which a forked worker cannot initialise
  with ProcessPoolExecutor(args.procs, mp_context=mp.get_context("spawn"),
                           initializer=_init,
                           initargs=(clf_path,)) as pool:
    for line in pool.map(run_one, jobs, chunksize=1):
      print(line, flush=True)


def cut(args):
  vdir = args.out / "views"
  files = sorted(vdir.glob("*_lines.npz"))
  um = np.array([sr.UM_PER_PX, sr.UM_PER_PX, ol.VARIANTS[VARIANT].um[2]])
  n_win = len(files) * ro.VIEW_AREA_PX2 / ro.WINDOW_AREA_PX2
  d = {f.name[:-len("_lines.npz")]: np.load(f) for f in files}
  null = [(ro.seg_len_um(z["null_seg"], um), z["null_sig"])
          for z in d.values()]
  ln = np.concatenate([a for a, _ in null])
  sg = np.concatenate([b for _, b in null])
  cuts = {}
  for n in CUT_NS:
    k = int(n * n_win)
    c = []
    for long in (True, False):
      v = np.sort(sg[(ln >= ol.MIN_LEN_UM) == long])[::-1]
      c.append(float(v[k]) if k < len(v) else -np.inf)
    cuts[n] = c
  (args.out / "cuts.json").write_text(json.dumps(
    dict(variant=VARIANT, views=len(files), cuts=cuts), indent=1))
  lab = labelled()
  rows = []
  for stem, z in d.items():
    seg, sig = z["real_seg"], z["real_sig"]
    lens = ro.seg_len_um(seg, um)
    best = np.zeros(len(sig), int)
    for n in sorted(CUT_NS):                       # tightest N last wins
      best[(best == 0) & ol.passes(sig, lens, cuts[n])] = n
    keep = np.flatnonzero(best > 0)
    dv = (seg[1] - seg[0]).T * um
    dip = np.degrees(np.arctan2(np.abs(dv[:, 2]),
                                np.hypot(dv[:, 0], dv[:, 1])))
    stage = z["stage_xy_um"]
    for j in keep:
      p = seg[:, :, j]                  # (2 ends, x y slice)
      xy = stage + (p[:, :2] - sr.CENTRE_PX) @ sr.PX_TO_UM.T
      rows.append(dict(
        view=stem, x0=p[0, 0], y0=p[0, 1], s0=p[0, 2],
        x1=p[1, 0], y1=p[1, 1], s1=p[1, 2],
        ux0=xy[0, 0], uy0=xy[0, 1], ux1=xy[1, 0], uy1=xy[1, 1],
        len_um=lens[j], score=sig[j], chance=best[j], seg=j,
        line=z["real_line"][j], n_points=z["real_npts"][j],
        dip_deg=dip[j],
        edge_px=min(ro.edge_px(p[0, :2]), ro.edge_px(p[1, :2])),
        labelled=stem in lab))
  t = pd.DataFrame(rows)
  t.to_parquet(args.out / "lines.parquet", index=False)
  per = []
  for stem, z in d.items():
    s = t[t.view == stem]
    nl = ro.seg_len_um(z["null_seg"], um)
    per.append(dict(
      view=stem, n_rich=int(z["n_rich"]), n_hits=int(z["n_hits"]),
      real_segs=z["real_sig"].size, null_segs=z["null_sig"].size,
      null_long_n10=int(ol.passes(z["null_sig"], nl, cuts[10])[
        nl >= ol.MIN_LEN_UM].sum()),
      real_n10=int((s.chance <= 10).sum()),
      edge_share_n10=float((s[s.chance <= 10].edge_px < EDGE_PX).mean())
      if (s.chance <= 10).any() else np.nan,
      sec=float(z["export_sec"] + z["real_sec"] + z["null_sec"])))
  pd.DataFrame(per).to_csv(args.out / "views.csv", index=False)
  msg = [f"{len(files)} views; cuts (long, short) " + ", ".join(
    f"N {n}: {c[0]:.2f}, {c[1]:.2f}" for n, c in cuts.items())]
  for n in CUT_NS:
    s = t[t.chance <= n] if len(t) else t
    msg.append(f"N {n}: {len(s)} lines, {len(s) / len(files):.0f} per "
               f"view, {(s.len_um >= ol.MIN_LEN_UM).sum()} long")
  sec = {k: np.mean([z[k] for z in d.values()])
         for k in ("export_sec", "real_sec", "null_sec")}
  msg.append("mean s per view: " + ", ".join(
    f"{k[:-4]} {v:.0f}" for k, v in sec.items()))
  text = "\n".join(msg) + "\n"
  print(text, end="")
  (args.out / "summary.txt").write_text(text)


def _plate_hits(vdir, stem, stage_xy, stage_z):
  """Elongated cells of a view: plate xy (um), z (um), plate angle."""
  h = np.load(vdir / f"{stem}_rich.npy").astype(float)
  rows = np.flatnonzero(h[:, ol.COL["cell_elong"]] >= ol.ELONG_MIN)
  h = h[rows]
  h[:, :3] -= _ORIGIN_OFFSET
  xy = stage_xy + (h[:, :2] - sr.CENTRE_PX) @ sr.PX_TO_UM.T
  z = np.interp(h[:, 2], np.arange(len(stage_z)), stage_z)
  a = h[:, ol.COL["cell_ang"]]
  d = np.c_[np.cos(a), np.sin(a)] @ sr.PX_TO_UM.T
  return rows, xy, z, np.arctan2(d[:, 1], d[:, 0]) % np.pi


def _pair_dz(xa, za, tree_b, zb, rng):
  """Depth offset b - a: mode of depth differences of xy-near hits."""
  pick = rng.choice(len(xa), min(DZ_PAIR_N, len(xa)), replace=False)
  r = DZ_PAIR_R_PX * sr.UM_PER_PX
  d, j = tree_b.query(xa[pick], k=K_NEAR, distance_upper_bound=r)
  ok = j < tree_b.n
  dz = (zb[np.where(ok, j, 0)] - za[pick][:, None])[ok]
  bins = np.arange(-DZ_RANGE_UM, DZ_RANGE_UM + DZ_BIN_UM, DZ_BIN_UM)
  n, e = np.histogram(dz, bins)
  return float(e[n.argmax()] + DZ_BIN_UM / 2) if n.any() else np.nan


def support_one(job):
  from scipy.spatial import cKDTree
  stem, sel, vdir, geo, nbrs = job
  z = np.load(vdir / f"{stem}_lines.npz")
  ga = geo[stem]
  rows_a, xa, za, aa = _plate_hits(vdir, stem, *ga)
  pos = np.full(int(z["n_rich"]), -1)
  pos[rows_a] = np.arange(len(rows_a))
  off, mem = z["real_offsets"], z["real_members"]
  rng = np.random.default_rng(SEED)
  tol = np.radians(ANG_TOL_DEG)
  r = HIT_R_PX * sr.UM_PER_PX
  out = []
  for other, grp in sel.groupby("other"):
    gb = geo[other]
    _, xb, zb, ab = _plate_hits(vdir, other, *gb)
    tb = cKDTree(xb)
    dz0 = _pair_dz(xa, za, tb, zb, rng)

    def hit(q, qz, qa, orient):
      d, j = tb.query(q, k=K_NEAR, distance_upper_bound=r)
      ok = j < tb.n
      jj = np.where(ok, j, 0)
      ok &= np.abs(zb[jj] - qz[:, None] - dz0) <= DZ_TOL_UM
      if orient:
        da = np.abs(ab[jj] - qa[:, None]) % np.pi
        ok &= np.minimum(da, np.pi - da) <= tol
      return ok.any(axis=1)

    for t in grp.itertuples():
      k = pos[mem[off[t.seg]:off[t.seg + 1]]]
      k = k[k >= 0]
      k = k[sr.inside(xa[k], gb[0], SUP_EDGE_PX)]
      rec = dict(view=stem, seg=t.seg, other=other,
                 edge_other_px=t.edge_other_px, dz0_um=dz0,
                 n_members=len(k))
      if len(k) >= MIN_MEMBERS and np.isfinite(dz0):
        q, qz, qa = xa[k], za[k], aa[k]
        sh = np.array([CONTROL_UM, CONTROL_UM])
        rec.update(repro=hit(q, qz, qa, False).mean(),
                   ctl=hit(q + sh, qz, qa, False).mean(),
                   orepro=hit(q, qz, qa, True).mean(),
                   octl=hit(q + sh, qz, qa, True).mean())
      out.append(rec)
  return out


def support(args):
  vdir = args.out / "views"
  t = pd.read_parquet(args.out / "lines.parquet")
  t = t[t.len_um >= ol.MIN_LEN_UM]
  stems = sorted(t.view.unique())
  geo = {}
  for v in stems:
    z = np.load(vdir / f"{v}_lines.npz")
    geo[v] = (z["stage_xy_um"], z["stage_z_um"])
  done = set(geo)
  key = {}
  for v in stems:                      # view grid position from the name
    parts = v.split("_")
    key[v] = (int(parts[2][2:]), int(parts[3][2:]))
  at = {k: v for v, k in key.items()}
  jobs = []
  for v, grp in t.groupby("view"):
    cx, cy = key[v]
    nb = [at[cx + i, cy + j] for i in (-1, 0, 1) for j in (-1, 0, 1)
          if (i or j) and (cx + i, cy + j) in at and
          at[cx + i, cy + j] in done]
    if not nb:
      continue
    mid = np.c_[(grp.ux0 + grp.ux1) / 2, (grp.uy0 + grp.uy1) / 2]
    e = np.stack([[ro.edge_px(p) for p in sr.to_px(mid, geo[b][0])]
                  for b in nb], 1)
    best = e.argmax(axis=1)
    g = grp.assign(other=[nb[i] for i in best],
                   edge_other_px=e[np.arange(len(e)), best])
    jobs.append((v, g, vdir, {k: geo[k] for k in [v] + nb}, nb))
  with ProcessPoolExecutor(args.procs) as pool:
    rows = [r for o in pool.map(support_one, jobs) for r in o]
  s = pd.DataFrame(rows)
  s.to_parquet(args.out / "support.parquet", index=False)
  m = t.merge(s, on=["view", "seg"])
  inner = (m.edge_px >= EDGE_PX) & (m.edge_other_px >= EDGE_PX)
  text = (f"{len(s)} long lines, {s.orepro.notna().sum()} with support; "
          f"dz0 median {s.dz0_um.median():.1f} um\n")
  for name, g in (("interior", m[inner]), ("other", m[~inner])):
    text += (f"{name}: {len(g)} lines, orepro median "
             f"{g.orepro.median():.3f}, control {g.octl.mean():.3f}, "
             f"share < .5 {(g.orepro < 0.5).mean():.3f}\n")
  print(text, end="")
  (args.out / "support.txt").write_text(text)


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("cmd", choices=("run", "cut", "support"))
  ap.add_argument("--out", type=Path, default=OUT)
  ap.add_argument("--first", type=int, default=0)
  ap.add_argument("--last", type=int, default=None)
  ap.add_argument("--procs", type=int, default=PROCS)
  ap.add_argument("--pick", type=int, nargs="+",
                  help="view indices (sorted order) instead of a range")
  args = ap.parse_args()
  dict(run=run, cut=cut, support=support)[args.cmd](args)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
