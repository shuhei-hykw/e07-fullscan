#!/usr/bin/env python3
"""Reproduction of oriented lines between the two twoview sides: the
ceiling (epsilon) for real-view reproduction.

v26 twoview events embed the same signal into two overlapping real
views A and B (pair.json: B(col, row, k + dk) = A(col + dx, row + dy,
k)). The o2 lines of both sides (oriented_lines.py --fixed-cuts
results/real_oriented/cuts.json --save-lines, run once per side) are
cut at each chance level, B is mapped into the A frame, and every A
line with >= sr.MIN_OWN_UM inside the B image is scored like
segment_repro: reproduced when >= sr.OWN_REPRO of its length has a B
line within the largest sr.MATCH_PX, sr.MATCH_DEG and sr.MATCH_DZ_UM
(z = stage z of the slice). A lines are split into signal lines
(>= ON_SIGNAL of their length within SIGNAL_PX of a signal truth
polyline in x, y) and the rest (the real background of the view); the
signal share is epsilon, the rest compares with the real-view R of
real_oriented_repro.py. A control shifts B by sr.CONTROL_SHIFT_UM.

  python scripts/twoview_epsilon.py DATASET_A_DIR [...]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import segment_repro as sr                                    # noqa: E402

LINES = REPO / "results/oriented_lines_realcut/lines"
CUTS = REPO / "results/real_oriented/cuts.json"
OUT = REPO / "results/twoview_epsilon"
VARIANT = "o2"
MIN_LEN_UM = 20.0
SIGNAL_PX = 4.0
ON_SIGNAL = 0.5
UM_PER_MM = 1000.0
LEN_BINS_UM = (0, 20, 50, 100, np.inf)
DIP_BINS_DEG = (0, 30, 60, 90)


def load(ds, ev, cut, um):
  z = np.load(LINES / f"{ds}_{ev}_{VARIANT}.npz")
  seg, sig = z["seg"], z["sig"]
  ln = np.linalg.norm((seg[1] - seg[0]).T * um, axis=1)
  ok = np.where(ln >= MIN_LEN_UM, sig >= cut[0], sig >= cut[1])
  polys = [seg[:, :, j] for j in np.flatnonzero(ok)]
  return sr.sample(polys), polys


def plate(s, shift_px=(0.0, 0.0), um=sr.UM_PER_PX, zstep=1.0):
  xy = (s[:, :2] + np.asarray(shift_px)) * um
  u = s[:, 3:5]
  return xy, s[:, 2] * zstep, u / np.linalg.norm(u, axis=1, keepdims=True)


def dip_deg(p, um, zstep):
  d = (p[-1] - p[0]) * np.array([um, um, zstep])
  return np.degrees(np.arctan2(abs(d[2]), np.hypot(d[0], d[1])))


def event_rows(ev_a, cuts):
  ds_a = ev_a.parent.name
  ds_b = ds_a[:-1] + "B"
  ev_b = ev_a.parent.parent / ds_b / ev_a.name
  pair = json.loads((ev_a / "pair.json").read_text())
  truth = json.loads((ev_a / "truth.json").read_text())
  um = truth["pixel_um"]
  zstep = abs(truth["stage_dz_mm"]) * UM_PER_MM
  um3 = np.array([um, um, zstep])
  sig_pts = np.concatenate([np.asarray(t["polyline"], float)[:, :2]
                            for t in truth["tracks"]
                            if len(t["polyline"]) >= 2])
  sig_tree = cKDTree(sig_pts)
  shift_b = (pair["dx_px"], pair["dy_px"])
  r_um = max(sr.MATCH_PX) * um
  rows = []
  for n, cut in cuts.items():
    sa, pa = load(ds_a, ev_a.name, cut, um3)
    sb, _ = load(ds_b, ev_b.name, cut, um3)
    if not len(sa) or not len(sb):
      continue
    sb = sb.copy()
    sb[:, 2] -= pair["dk_slices"]
    pb = plate(sb, shift_b, um, zstep)
    # A samples inside the B image (in the A frame), away from borders
    bx = sa[:, :2] - np.asarray(shift_b)
    inside = ((bx >= sr.EDGE_PX) & (bx < sr.IMAGE_PX - sr.EDGE_PX)).all(1)
    src = tuple(v[inside] for v in plate(sa, um=um, zstep=zstep))
    w, owner = sa[inside, 6], sa[inside, 5].astype(int)
    if not len(w):
      continue
    dst = (cKDTree(pb[0]), pb[1], pb[2])
    dm, _ = sr.best_match(src, dst, r_um, sr.MATCH_DZ_UM)
    dc, _ = sr.best_match(src, dst, r_um, sr.MATCH_DZ_UM,
                          shift=(sr.CONTROL_SHIFT_UM, sr.CONTROL_SHIFT_UM))
    on = sig_tree.query(sa[inside, :2])[0] <= SIGNAL_PX
    k = owner.max() + 1
    tot = np.bincount(owner, w, k)
    keep = np.flatnonzero(tot * um >= sr.MIN_OWN_UM)
    f = np.bincount(owner, w * (dm <= r_um), k)
    fc = np.bincount(owner, w * (dc <= r_um), k)
    fs = np.bincount(owner, w * on, k)
    for j in keep:
      rows.append(dict(
        dataset=ds_a, event=ev_a.name, chance=int(n),
        signal=bool(fs[j] / tot[j] >= ON_SIGNAL),
        len_um=tot[j] * um, dip=dip_deg(pa[j], um, zstep),
        repro=bool(f[j] / tot[j] >= sr.OWN_REPRO),
        control=bool(fc[j] / tot[j] >= sr.OWN_REPRO)))
  return rows


def main() -> int:
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("datasets", type=Path, nargs="+")
  ap.add_argument("--out", type=Path, default=OUT)
  args = ap.parse_args()
  args.out.mkdir(parents=True, exist_ok=True)
  cuts = json.loads(CUTS.read_text())[VARIANT]
  rows = []
  for d in args.datasets:
    for ev in sorted(e for e in d.glob("ev*") if e.is_dir()):
      if (LINES / f"{d.name[:-1]}B_{ev.name}_{VARIANT}.npz").exists():
        rows += event_rows(ev, cuts)
  t = pd.DataFrame(rows)
  t.to_csv(args.out / "lines.csv", index=False)
  t["len_bin"] = pd.cut(t.len_um, LEN_BINS_UM, right=False)
  t["dip_bin"] = pd.cut(t.dip, DIP_BINS_DEG, right=False)
  n_ev = t.groupby(["dataset", "event"]).ngroups
  text = f"{n_ev} events; {VARIANT} A lines " \
    f"reproduced by B (>= {sr.OWN_REPRO:.0%} of the overlap length)\n"
  for by in ("len_bin", "dip_bin"):
    g = t.groupby(["chance", "signal", by], observed=True)
    text += g.agg(lines=("repro", "size"), repro=("repro", "mean"),
                  control=("control", "mean")).round(3).to_string()
    text += "\n\n"
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
