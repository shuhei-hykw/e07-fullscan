"""Real-data check of the crop CNN: rank of the 70 eye-good full-scan
stars (results/real_vertices_good_v6.csv) among their view's candidates.

Per star view: union candidates of the view (all A + B' 770 darkest),
stage input = top K_IN by present-first (n_match > 0 in
presence.parquet, then darkness percentile). Windows around every input
candidate in the view and in its VX+1 neighbour (VX-1 when missing),
with the offset measured by phase correlation (as e07-g4-hypernuclei
module/synth/twoview.measure_offset, copied: the packages shadow each
other). A star is matched by input candidates within R_UM in xy and
DZ_UM in z. Reports the fraction of stars whose best matched candidate
is in the top K by present-first and by CNN, and the random level.

  python scripts/crop_stars.py --name cropnet_v1
  # -> results/crop_cnn/stars_<name>.txt
"""
import argparse
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy.ndimage import gaussian_filter

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import crop_common as cc  # noqa: E402
import cross_view_presence as cv  # noqa: E402
from module.reader import load_spng  # noqa: E402

VIEWS = Path("/home/hayakawa/microscope-image/tohoku/fullscan/E07/MOD108/"
             "PL12/tohoku-v1/AREA00/IMAGE00_AREA00")
OUT = REPO / "results/crop_cnn"
K_IN = 256
KS = (1, 2, 4, 8, 16, 32, 64)
R_UM = 12.0
DZ_UM = 30.0
PX_UM = 0.507
UM_PER_MM = 1000.0
PRESENT_BONUS = 10.0
DETREND_SIGMA_PX = 8.0
DK_RANGE = 10
DK_SAMPLE_SLICES = 5
PROCS = 6
BATCH = 64


def detrend(img):
  a = img.astype(float)
  return gaussian_filter(a, DETREND_SIGMA_PX) - a


def overlap(a, b, dx, dy):
  n = a.shape[0]
  ax, bx = (slice(dx, n), slice(0, n - dx)) if dx >= 0 else \
    (slice(0, n + dx), slice(-dx, n))
  ay, by = (slice(dy, n), slice(0, n - dy)) if dy >= 0 else \
    (slice(0, n + dy), slice(-dy, n))
  return a[ay, ax], b[by, bx]


def corr(a, b):
  a, b = a - a.mean(), b - b.mean()
  return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum()))


def measure_offset(sa, sb):
  """(dx, dy, dk): B(col, row, k + dk) = A(col + dx, row + dy, k)."""
  k = len(sa) // 2
  a, b = detrend(sa[k]), detrend(sb[k])
  f = np.fft.fft2(a) * np.conj(np.fft.fft2(b))
  r = np.fft.ifft2(f / np.maximum(np.abs(f), 1e-9)).real
  r[0, 0] = 0.
  iy, ix = np.unravel_index(np.argmax(r), r.shape)
  n = a.shape[0]
  sx, sy = (ix + n // 2) % n - n // 2, (iy + n // 2) % n - n // 2
  _, dx, dy = max((corr(*overlap(a, b, x, y)), x, y)
                  for x in {sx, -sx} for y in {sy, -sy})
  ks = np.linspace(DK_RANGE, len(sa) - 1 - DK_RANGE,
                   DK_SAMPLE_SLICES).astype(int)
  da = {i: detrend(sa[i]) for i in ks}
  db = {j: detrend(sb[j]) for j in range(ks[0] - DK_RANGE,
                                          ks[-1] + DK_RANGE + 1)}
  sc = [np.mean([corr(*overlap(da[i], db[i + dk], dx, dy)) for i in ks])
        for dk in range(-DK_RANGE, DK_RANGE + 1)]
  return int(dx), int(dy), int(np.argmax(sc)) - DK_RANGE


def neighbour(view):
  """(neighbour json, sign): sign 1 when this view is A (neighbour at
  VX+1), -1 when it is B (neighbour at VX-1)."""
  _, vx, vy = cv_key(view)
  for step, sign in ((1, 1), (-1, -1)):
    hit = sorted(VIEWS.glob(f"*_L0_VX{vx + step:04d}_VY{vy:04d}_0_058.json"))
    if hit:
      return hit[0], sign
  return None, 0


def cv_key(view):
  parts = view.split("_")
  return parts[0], int(parts[2][2:]), int(parts[3][2:])


def windows(job):
  view, cand = job
  nb, sign = neighbour(view)
  this = load_spng(VIEWS / f"{view}.json")
  z, s_this = this.z_positions(), this.read_stack()
  out = np.zeros((len(cand), 2, cc.N_SLICES, cc.WIN_PX, cc.WIN_PX),
                 np.uint8)
  valid = np.zeros(len(cand), bool)
  s_nb = load_spng(nb).read_stack() if nb else None
  if nb:
    a, b = (s_this, s_nb) if sign > 0 else (s_nb, s_this)
    dx, dy, dk = measure_offset(a, b)
  for i, (c, r, zz) in enumerate(cand):
    k = int(np.abs(z - zz).argmin())
    out[i, 0] = cc.cut(s_this, c, r, k)
    if nb:
      c2, r2, k2 = c - sign * dx, r - sign * dy, k + sign * dk
      if 0 <= c2 < s_nb.shape[2] and 0 <= r2 < s_nb.shape[1]:
        out[i, 1] = cc.cut(s_nb, c2, r2, k2)
        valid[i] = True
  return view, out, valid


def main():
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("--name", default="cropnet_v1")
  args = ap.parse_args()
  st = pd.read_csv(cv.STARS)
  d = cv.load()
  p = pd.read_parquet(cv.OUT)
  d["present"] = (p.n_match.to_numpy() > 0).astype(float)
  d = d[d.view.isin(set(st.view))].copy()
  d["pf"] = d.present * PRESENT_BONUS + \
    d.groupby("view").darkness.rank(pct=True).fillna(0)
  d = d[d.groupby("view").pf.rank(ascending=False, method="first")
        <= K_IN].reset_index(drop=True)
  dev = torch.device("cuda")
  model = cc.CropNet().to(dev)
  model.load_state_dict(torch.load(OUT / f"{args.name}.pt"))
  model.eval()
  d["cnn"], d["other_ok"] = np.nan, False
  jobs = [(v, g[["vx_px", "vy_px", "z_mean"]].to_numpy())
          for v, g in d.groupby("view")]
  idx = {v: g.index.to_numpy() for v, g in d.groupby("view")}
  with Pool(PROCS) as pool:
    for n, (view, win, valid) in enumerate(
        pool.imap_unordered(windows, jobs), 1):
      x = np.stack([cc.normalise(w) for w in win])
      x[~valid, cc.N_SLICES:] = 0.0
      sc = []
      with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
        for i in range(0, len(x), BATCH):
          sc.append(model(cc.to_tensor(x[i:i + BATCH]).to(dev))
                    .float().cpu().numpy())
      d.loc[idx[view], "cnn"] = np.concatenate(sc)
      d.loc[idx[view], "other_ok"] = valid
      print(f"{n}/{len(jobs)} {view}", flush=True)
  for col in ("pf", "cnn"):
    d[f"rk_{col}"] = d.groupby("view")[col].rank(ascending=False,
                                                 method="first")
  best = {"pf": [], "cnn": []}
  n_lab = []
  for _, s in st.iterrows():
    g = d[d.view == s.view]
    dxy = np.hypot(g.vx_px - s.x_px, g.vy_px - s.y_px) * PX_UM
    m = g[(dxy <= R_UM)
          & ((g.z_mean - s.z_best_mm).abs() * UM_PER_MM <= DZ_UM)]
    n_lab.append(len(m) / max(len(g), 1))
    for col in best:
      best[col].append(m[f"rk_{col}"].min() if len(m) else np.inf)
  lines = [f"{args.name}: {len(st)} eye-good stars in {st.view.nunique()} "
           f"views; input top {K_IN}/view by present-first (union: A + "
           f"B' 770); other view available for {d.other_ok.mean():.2f}; "
           f"star in input {np.isfinite(best['pf']).mean():.2f}; "
           f"fraction of stars in the top K = " + "/".join(map(str, KS))]
  for col in best:
    b = np.array(best[col])
    lines.append(f"  {col:4s} " + " ".join(f"{(b <= k).mean():.2f}"
                                           for k in KS))
  nl = np.array(n_lab)
  lines.append("  random " + " ".join(
    f"{np.mean(1 - (1 - nl) ** k):.2f}" for k in KS))
  print("\n".join(lines))
  (OUT / f"stars_{args.name}.txt").write_text("\n".join(lines) + "\n")
  d.to_parquet(OUT / f"stars_{args.name}.parquet", index=False)


if __name__ == "__main__":
  main()
