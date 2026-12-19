#!/usr/bin/env python3
"""Residual map of hit matching between neighbouring views.

Question: is the weak neighbour-view support of lines near the image
border (fullscan_oriented support: orepro median .47 there against .62
inside) image degradation or geometry (lens distortion, field
curvature)?

For a random sample of neighbour pairs (B to the right of or above A),
elongated hits of A that fall inside B are matched to the nearest
elongated hit of B within a loose box (xy, depth after the pair offset
dz0, orientation). Per pair the median dx, dy is removed (stage offset).
On an 8 x 8 grid of image position (in A and, separately, in B) we
report the match rate, the rate of a 40 um shifted control, and the
median residual dx, dy (px) and dz (um).

Flat residuals with a falling rate near the border = degradation;
residuals growing toward the border = geometry (correctable).

--single: no matching; per image-position cell of a random sample of
views, the hit density, elongated share, and the orientation of
elongated hits and of long lines (N = 10 cut) relative to the radial
direction from the image centre (4 bins of 22.5 degrees; isotropic =
.25 each). Aberration would align them radially or tangentially.

Reads results/fullscan_oriented/views/ only. Writes
results/view_residual_map/{matches.parquet,grid.csv,summary.txt,*.png}
and, with --single, single.csv and single.txt.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import fullscan_oriented as fo                                # noqa: E402
import segment_repro as sr                                    # noqa: E402

RUN = REPO / "results/fullscan_oriented"
OUT = REPO / "results/view_residual_map"
SEED = 20261219
N_PAIRS = 200            # per direction
PROCS = 20
LOOSE_R_PX = 6.0
LOOSE_DZ_UM = 7.5
ANG_TOL_DEG = 15.0
EDGE_IN_PX = 30          # hits this far inside the other view
CONTROL_UM = 40.0
MAX_HITS = 60000         # A hits per pair (random subset)
GRID = 8
CELL = sr.IMAGE_PX / GRID
K_NEAR = 8
N_SINGLE = 100           # views of the single-view statistics
CUT_N = "10"             # chance lines per window of the long-line cut
RAD_BINS = 4             # 0-90 degrees from radial
OTHER_MIN_PX = 500       # support table: neighbour sees the line inside
EDGE_BINS_PX = (0, 100, 300, 500, 1024)
SUPPORT_LOW = 0.5


def _grid():
  """(VX, VY) -> stem for every finished view."""
  at = {}
  for p in (RUN / "views").glob("*_lines.npz"):
    stem = p.name[:-len("_lines.npz")]
    s = stem.split("_")
    at[int(s[2][2:]), int(s[3][2:])] = stem
  return at


def _load(stem):
  z = np.load(RUN / "views" / f"{stem}_lines.npz")
  sxy, sz = z["stage_xy_um"], z["stage_z_um"]
  _, xy, zz, ang = fo._plate_hits(RUN / "views", stem, sxy, sz)
  return sxy, xy, zz, ang


def _match(xa, za, aa, tb, zb, ab, dz0, shift):
  """Nearest B hit in the loose box; (index or -1, distance)."""
  r = LOOSE_R_PX * sr.UM_PER_PX
  d, j = tb.query(xa + shift, k=K_NEAR, distance_upper_bound=r)
  ok = j < tb.n
  jj = np.where(ok, j, 0)
  ok &= np.abs(zb[jj] - za[:, None] - dz0) <= LOOSE_DZ_UM
  da = np.abs(ab[jj] - aa[:, None]) % np.pi
  ok &= np.minimum(da, np.pi - da) <= np.radians(ANG_TOL_DEG)
  d = np.where(ok, d, np.inf)
  k = d.argmin(axis=1)
  best = jj[np.arange(len(jj)), k]
  return np.where(np.isfinite(d.min(axis=1)), best, -1)


def pair_one(job):
  from scipy.spatial import cKDTree
  a, b, direction, seed = job
  rng = np.random.default_rng(seed)
  sa, xa, za, aa = _load(a)
  sb, xb, zb, ab = _load(b)
  keep = sr.inside(xa, sb, EDGE_IN_PX)
  xa, za, aa = xa[keep], za[keep], aa[keep]
  if len(xa) > MAX_HITS:
    pick = rng.choice(len(xa), MAX_HITS, replace=False)
    xa, za, aa = xa[pick], za[pick], aa[pick]
  tb = cKDTree(xb)
  dz0 = fo._pair_dz(xa, za, tb, zb, rng)
  if not np.isfinite(dz0) or not len(xa):
    return None
  j = _match(xa, za, aa, tb, zb, ab, dz0, 0.0)
  jc = _match(xa, za, aa, tb, zb, ab, dz0, np.array([CONTROL_UM] * 2))
  ok = j >= 0
  dxy = np.full((len(xa), 2), np.nan)
  dxy[ok] = (xb[j[ok]] - xa[ok]) @ sr.UM_TO_PX.T
  dz = np.full(len(xa), np.nan)
  dz[ok] = zb[j[ok]] - za[ok] - dz0
  pa, pb = sr.to_px(xa, sa), sr.to_px(xa, sb)
  med = np.nanmedian(dxy, axis=0) if ok.any() else np.zeros(2)
  return pd.DataFrame(dict(
      a=a, b=b, dir=direction, dz0=dz0,
      ax=pa[:, 0].astype(np.float32), ay=pa[:, 1].astype(np.float32),
      bx=pb[:, 0].astype(np.float32), by=pb[:, 1].astype(np.float32),
      matched=ok, ctl=jc >= 0,
      dx=(dxy[:, 0] - med[0]).astype(np.float32),
      dy=(dxy[:, 1] - med[1]).astype(np.float32),
      dz=dz.astype(np.float32)))


def grid_table(m):
  rows = []
  for frame in ("a", "b"):
    gx = np.clip((m[f"{frame}x"] // CELL).astype(int), 0, GRID - 1)
    gy = np.clip((m[f"{frame}y"] // CELL).astype(int), 0, GRID - 1)
    for (d, i, k), g in m.groupby([m.dir, gx, gy]):
      mm = g[g.matched]
      rows.append(dict(frame=frame, dir=d, gx=i, gy=k, n=len(g),
                       rate=g.matched.mean(), ctl=g.ctl.mean(),
                       dx=mm.dx.median(), dy=mm.dy.median(),
                       dz=mm.dz.median(), dz_mad=(mm.dz - mm.dz.median())
                       .abs().median(), dxy_mad=np.hypot(mm.dx, mm.dy)
                       .median()))
  return pd.DataFrame(rows)


def plot(t, path):
  import matplotlib
  matplotlib.use("Agg")
  import matplotlib.pyplot as plt
  qs = ("rate", "ctl", "dx", "dy", "dz", "dz_mad")
  fig, ax = plt.subplots(4, len(qs), figsize=(3 * len(qs), 12))
  for r, (fr, d) in enumerate([(f, d) for f in "ab"
                               for d in ("right", "up")]):
    g = t[(t.frame == fr) & (t.dir == d)]
    for c, q in enumerate(qs):
      im = np.full((GRID, GRID), np.nan)
      im[g.gy, g.gx] = g[q]
      h = ax[r, c].imshow(im, origin="upper", cmap="viridis")
      fig.colorbar(h, ax=ax[r, c], shrink=0.7)
      ax[r, c].set_title(f"{q} ({fr}, B {d})", fontsize=9)
      ax[r, c].set_xticks([])
      ax[r, c].set_yticks([])
  fig.tight_layout()
  fig.savefig(path, dpi=80)


def unsupported(out):
  """Where are the long lines without support?"""
  s = pd.read_parquet(RUN / "support.parquet")
  t = pd.read_parquet(RUN / "lines.parquet",
                      columns=["view", "seg", "len_um"])
  t = t[t.len_um >= fo.ol.MIN_LEN_UM].merge(s, on=["view", "seg"],
                                            how="left")
  t["missing"] = t.orepro.isna()
  t["vx"] = t.view.str.split("_").str[2].str[2:].astype(int)
  t["vy"] = t.view.str.split("_").str[3].str[2:].astype(int)
  lo, hi = t.vx.min(), t.vx.max()
  rim = t.vx.isin([lo, hi]) | t.vy.isin([t.vy.min(), t.vy.max()])
  text = f"long lines {len(t)}, without support {t.missing.sum()}\n"
  for name, g in (("plate rim views", t[rim]), ("inner views", t[~rim])):
    text += f"  {name}: {len(g)} lines, missing {g.missing.mean():.4f}\n"
  few = t.n_members.notna() & (t.n_members < fo.MIN_MEMBERS)
  text += (f"  of the missing: fewer than {fo.MIN_MEMBERS} members inside"
           f" the neighbour {few.sum()}, no neighbour/record "
           f"{t.n_members.isna().sum()}\n")
  return text


def _radial_bin(xy, ang):
  """Bin of the angle to the radial direction, 0 radial .. 3 tangent."""
  r = np.arctan2(xy[:, 1] - sr.CENTRE_PX, xy[:, 0] - sr.CENTRE_PX)
  d = np.abs(ang - r) % np.pi
  d = np.minimum(d, np.pi - d)
  return np.minimum((d / (np.pi / 2) * RAD_BINS).astype(int),
                    RAD_BINS - 1)


def _cell(xy):
  return np.clip((xy // CELL).astype(int), 0, GRID - 1)


def single_one(job):
  """Counts per (gx, gy, kind, radial bin) of one view."""
  stem, long_cut = job
  vd = RUN / "views"
  h = np.load(vd / f"{stem}_rich.npy").astype(float)
  z = np.load(vd / f"{stem}_lines.npz")
  xy = h[:, :2] - fo._ORIGIN_OFFSET
  el = h[:, fo.ol.COL["cell_elong"]] >= fo.ol.ELONG_MIN
  c = _cell(xy)
  rows = [dict(gx=c[:, 0], gy=c[:, 1], kind="hit", rb=-1),
          dict(gx=c[el, 0], gy=c[el, 1], kind="elong",
               rb=_radial_bin(xy[el], h[el, fo.ol.COL["cell_ang"]]))]
  seg, sig = z["real_seg"], z["real_sig"]
  d = seg[1, :2] - seg[0, :2]
  ln = np.hypot(*d) * sr.UM_PER_PX
  ok = (ln >= fo.ol.MIN_LEN_UM) & (sig >= long_cut)
  mid = ((seg[0, :2] + seg[1, :2]) / 2).T[ok]
  cm = _cell(mid)
  rows.append(dict(gx=cm[:, 0], gy=cm[:, 1], kind="line",
                   rb=_radial_bin(mid, np.arctan2(d[1], d[0])[ok])))
  out = pd.concat([pd.DataFrame(r) for r in rows])
  return out.groupby(["kind", "gx", "gy", "rb"]).size().rename("n")


def support_by_radial():
  """orepro of long N = 10 lines seen centrally by the neighbour, by own
  border distance and angle to radial."""
  t = pd.read_parquet(RUN / "lines.parquet", columns=[
      "view", "seg", "x0", "y0", "x1", "y1", "len_um", "chance",
      "edge_px"])
  t = t[(t.len_um >= fo.ol.MIN_LEN_UM) & (t.chance <= int(CUT_N))]
  s = pd.read_parquet(RUN / "support.parquet", columns=[
      "view", "seg", "edge_other_px", "orepro", "octl"])
  m = t.merge(s, on=["view", "seg"])
  m = m[m.orepro.notna() & (m.edge_other_px >= OTHER_MIN_PX)]
  mid = np.c_[(m.x0 + m.x1) / 2, (m.y0 + m.y1) / 2]
  m["rb"] = _radial_bin(mid, np.arctan2(m.y1 - m.y0, m.x1 - m.x0))
  m["eb"] = pd.cut(m.edge_px, EDGE_BINS_PX, right=False)
  g = m.groupby(["eb", "rb"], observed=True)
  return pd.DataFrame(dict(
      n=g.size(), orepro_med=g.orepro.median(),
      low=g.orepro.apply(lambda x: (x < SUPPORT_LOW).mean()),
      ctl=g.octl.mean())).round(3)


def single(args):
  import json
  cut = json.loads((RUN / "cuts.json").read_text())
  long_cut = _long_cut(cut)
  at = _grid()
  rng = np.random.default_rng(SEED)
  stems = sorted(at.values())
  pick = rng.choice(len(stems), min(N_SINGLE, len(stems)), replace=False)
  with ProcessPoolExecutor(args.procs) as pool:
    parts = list(pool.map(single_one,
                          [(stems[i], long_cut) for i in pick]))
  t = pd.concat(parts).groupby(level=[0, 1, 2, 3]).sum().reset_index()
  t.to_csv(OUT / "single.csv", index=False)
  n = t.groupby(["kind", "gx", "gy"]).n.sum().unstack("kind")
  text = f"{len(pick)} views; per cell per view:\n"
  for name, col in (("hits", n["hit"]), ("elongated share",
                    n["elong"] / n["hit"]), ("long lines", n["line"])):
    v = col / (1 if "share" in name else len(pick))
    text += f"{name}\n{v.unstack('gx').round(3).to_string()}\n"
  for kind in ("elong", "line"):
    g = t[t.kind == kind]
    ring = np.floor(np.maximum(np.abs(g.gx - (GRID - 1) / 2),
                               np.abs(g.gy - (GRID - 1) / 2))).astype(int)
    f = g.groupby([ring, g.rb]).n.sum().unstack("rb")
    f = f.div(f.sum(axis=1), axis=0)
    text += (f"{kind}: share by angle to radial (rows: ring"
             f" 0 = centre .. {GRID // 2 - 1} = border; cols 0 radial .."
             f" 3 tangent)\n"
             f"{f.round(3).to_string()}\n")
  text += (f"orepro of long N = {CUT_N} lines with the neighbour edge >= "
           f"{OTHER_MIN_PX} px, by own edge (px) and angle to radial:\n"
           f"{support_by_radial().to_string()}\n")
  print(text, end="")
  (OUT / "single.txt").write_text(text)


def _long_cut(cut):
  """The long-line cut at CUT_N chance lines per window."""
  return float(cut["cuts"][CUT_N][0])


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--pairs", type=int, default=N_PAIRS)
  ap.add_argument("--procs", type=int, default=PROCS)
  ap.add_argument("--single", action="store_true",
                  help="single-view statistics, no matching")
  args = ap.parse_args()
  OUT.mkdir(parents=True, exist_ok=True)
  if args.single:
    single(args)
    return 0
  at = _grid()
  rng = np.random.default_rng(SEED)
  jobs = []
  for d, (i, k) in (("right", (1, 0)), ("up", (0, 1))):
    cand = [(v, at[x + i, y + k]) for (x, y), v in at.items()
            if (x + i, y + k) in at]
    for n in rng.choice(len(cand), min(args.pairs, len(cand)),
                        replace=False):
      jobs.append((*cand[n], d, SEED + len(jobs)))
  with ProcessPoolExecutor(args.procs) as pool:
    parts = [p for p in pool.map(pair_one, jobs) if p is not None]
  m = pd.concat(parts, ignore_index=True)
  m.to_parquet(OUT / "matches.parquet", index=False)
  t = grid_table(m)
  t.to_csv(OUT / "grid.csv", index=False)
  plot(t, OUT / "grid.png")
  text = (f"{len(parts)} pairs, {len(m)} A hits, matched "
          f"{m.matched.mean():.3f}, control {m.ctl.mean():.3f}\n")
  text += unsupported(OUT)
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  sys.exit(main())
