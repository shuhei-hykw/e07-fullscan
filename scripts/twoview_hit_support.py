#!/usr/bin/env python3
"""Hit support of oriented lines by the other twoview side.

For every o2 line >= MIN_LINE_UM of the twoview A side (results/
oriented_lines_realcut/lines, real-view cut at CHANCE), the A hits
along it (within PERP_PX in x, y and DK_LINE slices of the line) are
looked up in the B side's hits mapped into the A frame (pair.json):
  repro   a B hit within HIT_R_PX (slice axis scaled so DK_HIT slices
          count as HIT_R_PX);
  orepro  the same among elongated cells (>= ol.ELONG_MIN) whose
          orientation agrees within ANG_TOL_DEG;
each with a control where the A hits are shifted by CONTROL_PX.
Lines are split into signal (most hits within SIGNAL_PX of a truth
polyline) and the real background of the view, and binned by the
distance of their midpoint to the nearer image border.

  python scripts/twoview_hit_support.py DATASET_A_DIR [...]
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import oriented_lines as ol                                   # noqa: E402

RICH = REPO / "results/export_rich"
LINES = REPO / "results/oriented_lines_realcut/lines"
CUTS = REPO / "results/real_oriented/cuts.json"
OUT = REPO / "results/twoview_hit_support"
CHANCE = "10"
UM = np.array([0.507, 0.507, 4.0])      # seedfollow Config.um
IMAGE_PX = 2048
EDGE_PX = 30
MIN_LINE_UM = 50.0
MIN_HITS = 10
PERP_PX = 3.0
DK_LINE = 2.0
HIT_R_PX = 4.0
DK_HIT = 1.5
CONTROL_PX = 79.0                      # 40 um, as segment_repro
ANG_TOL_DEG = 15.0
SIGNAL_PX = 6.0
K_NEAR = 4
EDGE_BINS_PX = (0, 100, 300, 600, IMAGE_PX)
SUPPORT_CUTS = (0.3, 0.4, 0.5, 0.65, 0.8)
PROCS = 12


def edge_px(xy):
  return float(min(xy.min(), (IMAGE_PX - 1 - xy).min()))


def event_rows(ev):
  ds = ev.parent.name
  cut = json.loads(CUTS.read_text())["o2"][CHANCE]
  pair = json.loads((ev / "pair.json").read_text())
  truth = json.loads((ev / "truth.json").read_text())
  sh = np.array([pair["dx_px"], pair["dy_px"]], float)
  z = np.load(LINES / f"{ds}_{ev.name}_o2.npz")
  seg, sig = z["seg"], z["sig"]
  ln = np.linalg.norm((seg[1] - seg[0]).T * UM, axis=1)
  keep = (ln >= MIN_LINE_UM) & (sig >= cut[0])
  seg, sig = seg[:, :, keep], sig[keep]
  ra = np.load(RICH / f"{ds}_{ev.name}_rich.npy").astype(float)
  rb = np.load(RICH / f"{ds[:-1]}B_{ev.name}_rich.npy").astype(float)
  ha, hb = ra[:, :3] - 1.0, rb[:, :3] - 1.0       # 0-based
  hb[:, :2] += sh
  hb[:, 2] -= pair["dk_slices"]
  ea = ra[:, ol.COL["cell_elong"]] >= ol.ELONG_MIN
  eb = rb[:, ol.COL["cell_elong"]] >= ol.ELONG_MIN
  aa, ab = ra[:, ol.COL["cell_ang"]], rb[eb, ol.COL["cell_ang"]]
  bx = ha[:, :2] - sh
  inside = ((bx >= EDGE_PX) & (bx < IMAGE_PX - EDGE_PX)).all(axis=1)
  zs = np.array([1.0, 1.0, HIT_R_PX / DK_HIT])
  tb, tbo = cKDTree(hb * zs), cKDTree(hb[eb] * zs)
  tol = np.radians(ANG_TOL_DEG)

  def hit(q):
    return tb.query(q * zs)[0] <= HIT_R_PX

  def ohit(q, ang):
    _, j = tbo.query(q * zs, k=K_NEAR, distance_upper_bound=HIT_R_PX)
    ok = j < len(ab)
    da = np.abs(ab[np.where(ok, j, 0)] - ang[:, None]) % np.pi
    return (ok & (np.minimum(da, np.pi - da) <= tol)).any(axis=1)

  sp = np.concatenate([np.asarray(t["polyline"], float)[:, :2]
                       for t in truth["tracks"] if len(t["polyline"]) >= 2])
  onsig = cKDTree(sp).query(ha[:, :2])[0] <= SIGNAL_PX
  ctl = np.array([CONTROL_PX, CONTROL_PX, 0.0])
  rows = []
  for j in range(seg.shape[2]):
    a, b = seg[0, :, j], seg[1, :, j]
    d = b - a
    length = np.hypot(*d[:2])
    u = d[:2] / length
    v = ha[:, :2] - a[:2]
    s = v @ u
    perp = np.abs(v[:, 0] * u[1] - v[:, 1] * u[0])
    tz = a[2] + np.clip(s / length, 0, 1) * d[2]
    m = ((perp <= PERP_PX) & (s >= 0) & (s <= length) &
         (np.abs(ha[:, 2] - tz) <= DK_LINE) & inside)
    if m.sum() < MIN_HITS:
      continue
    mo = m & ea
    q, qo, ang = ha[m], ha[mo], aa[mo]
    mid = (a[:2] + b[:2]) / 2
    rows.append(dict(
      dataset=ds, event=ev.name, signal=bool(onsig[m].mean() > 0.5),
      hits=int(m.sum()), score=sig[j], len_um=length * UM[0],
      slice=(a[2] + b[2]) / 2, edge_a=edge_px(mid),
      edge_b=edge_px(mid - sh), repro=hit(q).mean(),
      ctl=hit(q + ctl).mean(),
      orepro=ohit(qo, ang).mean() if len(qo) else np.nan,
      octl=ohit(qo + ctl, ang).mean() if len(qo) else np.nan))
  return rows


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  args.out.mkdir(parents=True, exist_ok=True)
  evs = [e for d in args.datasets for e in sorted(d.glob("ev*"))
         if e.is_dir()]
  with ProcessPoolExecutor(PROCS) as pool:
    t = pd.DataFrame([r for o in pool.map(event_rows, evs) for r in o])
  t.to_csv(args.out / "lines.csv", index=False)
  t["edge"] = pd.cut(np.minimum(t.edge_a, t.edge_b), EDGE_BINS_PX)
  agg = dict(lines=("orepro", "size"), repro=("repro", "median"),
             ctl=("ctl", "mean"), orepro=("orepro", "median"),
             octl=("octl", "mean"),
             low=("orepro", lambda v: (v < SUPPORT_CUTS[2]).mean()))
  text = (f"o2 lines >= {MIN_LINE_UM:g} um, N {CHANCE}; hit support by "
          "the other side (medians; ctl: shifted control means)\n")
  text += t.groupby(["signal", "edge"], observed=True).agg(**agg).round(
    3).to_string() + "\n\npass rate of orepro >= cut, interior lines "
  inner = t[np.minimum(t.edge_a, t.edge_b) > EDGE_BINS_PX[2]]
  text += f"(> {EDGE_BINS_PX[2]} px from both borders)\n"
  text += pd.DataFrame({c: inner.groupby("signal").orepro.apply(
    lambda v, c=c: (v >= c).mean()) for c in SUPPORT_CUTS}).round(
      3).to_string() + "\n"
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
