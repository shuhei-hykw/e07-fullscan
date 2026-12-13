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
LOOSE_N = 100
SCORE_Q = 4
EDGE_BINS_PX = (0, 100, 300, 600, 2048)
HIT_R_PX = 4.0
HIT_DK = 1.5
RICH = REPO / "results/export_rich"
CFG_DZ_UM = 4.0          # seedfollow Config.um z (line lengths, cuts)
DIP_BINS_DEG = (0, 30, 60, 90)


def load(ds, ev, cut, um):
  z = np.load(LINES / f"{ds}_{ev}_{VARIANT}.npz")
  seg, sig = z["seg"], z["sig"]
  ln = np.linalg.norm((seg[1] - seg[0]).T * um, axis=1)
  ok = np.where(ln >= MIN_LEN_UM, sig >= cut[0], sig >= cut[1])
  idx = np.flatnonzero(ok)
  polys = [seg[:, :, j] for j in idx]
  return sr.sample(polys), polys, sig[idx]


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
  um3 = np.array([um, um, CFG_DZ_UM])         # line lengths as the cuts
  trk = [t for t in truth["tracks"] if len(t["polyline"]) >= 2]
  sig_pts = np.concatenate([np.asarray(t["polyline"], float)[:, :2]
                            for t in trk])
  sig_name = np.concatenate([[t["name"]] * len(t["polyline"])
                             for t in trk])
  sig_tree = cKDTree(sig_pts)
  shift_b = (pair["dx_px"], pair["dy_px"])
  rows = []
  for n, cut in cuts.items():
    sa, pa, siga = load(ds_a, ev_a.name, cut, um3)
    if not len(sa):
      continue
    for match, cb in (("same", cut), ("loose", cuts[str(LOOSE_N)])):
      rows += match_rows(sa, pa, siga, load(ds_b, ev_b.name, cb, um3)[0],
                         pair, shift_b, um, zstep, sig_tree, sig_name,
                         dict(dataset=ds_a, event=ev_a.name,
                              chance=int(n), match=match))
  return rows


def edge_px(xy):
  """Distance (px) of a point to the nearest image border."""
  return float(min(xy.min(), (sr.IMAGE_PX - 1 - xy).min()))


def match_rows(sa, pa, siga, sb, pair, shift_b, um, zstep, sig_tree,
               sig_name, tag):
  """One row per A line with >= sr.MIN_OWN_UM inside the B image."""
  rows = []
  r_um = max(sr.MATCH_PX) * um
  if not len(sb):
    return rows
  sb = sb.copy()
  sb[:, 2] -= pair["dk_slices"]
  pb = plate(sb, shift_b, um, zstep)
  # A samples inside the B image (in the A frame), away from borders
  bx = sa[:, :2] - np.asarray(shift_b)
  inside = ((bx >= sr.EDGE_PX) & (bx < sr.IMAGE_PX - sr.EDGE_PX)).all(1)
  src = tuple(v[inside] for v in plate(sa, um=um, zstep=zstep))
  w, owner = sa[inside, 6], sa[inside, 5].astype(int)
  if not len(w):
    return rows
  dst = (cKDTree(pb[0]), pb[1], pb[2])
  dm, _ = sr.best_match(src, dst, r_um, sr.MATCH_DZ_UM)
  dc, _ = sr.best_match(src, dst, r_um, sr.MATCH_DZ_UM,
                        shift=(sr.CONTROL_SHIFT_UM, sr.CONTROL_SHIFT_UM))
  dn, jn = sig_tree.query(sa[inside, :2])
  on = dn <= SIGNAL_PX
  k = len(pa)
  tot = np.bincount(owner, w, k)
  f = np.bincount(owner, w * (dm <= r_um), k)
  fc = np.bincount(owner, w * (dc <= r_um), k)
  fs = np.bincount(owner, w * on, k)
  for j in np.flatnonzero(tot * um >= sr.MIN_OWN_UM):
    m = (owner == j) & on
    names, cnt = np.unique(sig_name[jn[m]], return_counts=True)
    mid = pa[j][:, :2].mean(axis=0)
    rows.append(dict(
      tag, edge_a=edge_px(mid),
      edge_b=edge_px(mid - np.asarray(shift_b)), score=siga[j],
      particle=names[cnt.argmax()] if len(cnt) else "",
      signal=bool(fs[j] / tot[j] >= ON_SIGNAL),
      len_um=tot[j] * um, dip=dip_deg(pa[j], um, zstep),
      repro=bool(f[j] / tot[j] >= sr.OWN_REPRO),
      control=bool(fc[j] / tot[j] >= sr.OWN_REPRO)))
  return rows


def hit_repro(datasets):
  """Share of A hits with a B hit within HIT_R_PX and HIT_DK slices,
  inside the B image: all hits and hits within SIGNAL_PX of a signal
  truth polyline (x, y and slice)."""
  rows = []
  for d in datasets:
    for ev in sorted(e for e in d.glob("ev*") if e.is_dir()):
      ds_b = d.name[:-1] + "B"
      fb = RICH / f"{ds_b}_{ev.name}_rich.npy"
      if not fb.exists():
        continue
      pair = json.loads((ev / "pair.json").read_text())
      truth = json.loads((ev / "truth.json").read_text())
      ha = np.load(RICH / f"{d.name}_{ev.name}_rich.npy")[:, :3]
      hb = np.load(fb)[:, :3].astype(float)
      hb[:, :2] += (pair["dx_px"], pair["dy_px"])
      hb[:, 2] -= pair["dk_slices"]
      bx = ha[:, :2] - (pair["dx_px"], pair["dy_px"])
      ins = ((bx >= sr.EDGE_PX) & (bx < sr.IMAGE_PX - sr.EDGE_PX)).all(1)
      ha = ha[ins].astype(float)
      tb = cKDTree(hb * (1, 1, HIT_R_PX / HIT_DK))
      dd, _ = tb.query(ha * (1, 1, HIT_R_PX / HIT_DK))
      ok = dd <= HIT_R_PX
      sp = np.concatenate([np.asarray(t["polyline"], float)
                           for t in truth["tracks"]
                           if len(t["polyline"]) >= 2])
      sp += 1.0                        # truth 0-based, hits 1-based
      ds_, _ = cKDTree(sp * (1, 1, SIGNAL_PX / HIT_DK)).query(
        ha * (1, 1, SIGNAL_PX / HIT_DK))
      on = ds_ <= SIGNAL_PX
      rows.append(dict(all=ok.mean(), signal=ok[on].mean() if on.any()
                       else np.nan, n_signal=int(on.sum())))
  return pd.DataFrame(rows).describe().loc[["count", "mean", "50%"]]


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
    g = t.groupby(["match", "chance", "signal", by], observed=True)
    text += g.agg(lines=("repro", "size"), repro=("repro", "mean"),
                  control=("control", "mean")).round(3).to_string()
    text += "\n\n"
  s = t[t.signal & (t.len_um >= MIN_LEN_UM)]
  text += "signal lines >= MIN_LEN_UM by particle\n"
  text += s.groupby(["match", "chance", "particle"]).agg(
    lines=("repro", "size"), repro=("repro", "mean")).round(3).to_string()
  b = t[t.len_um >= MIN_LEN_UM].copy()
  b["score_q"] = b.groupby(["match", "chance", "signal"]).score.transform(
    lambda v: pd.qcut(v, SCORE_Q, labels=False, duplicates="drop"))
  text += "\n\nlines >= MIN_LEN_UM by score quartile\n"
  text += b.groupby(["match", "chance", "signal", "score_q"]).agg(
    lines=("repro", "size"), score=("score", "median"),
    repro=("repro", "mean")).round(3).to_string()
  e = t[(t.len_um >= MIN_LEN_UM) & (t.match == "same")].copy()
  e["edge"] = pd.cut(np.minimum(e.edge_a, e.edge_b), EDGE_BINS_PX)
  text += "\n\nlines >= MIN_LEN_UM by distance to the nearer border\n"
  text += e.groupby(["chance", "signal", "edge"], observed=True).agg(
    lines=("repro", "size"), repro=("repro", "mean")).round(3).to_string()
  text += "\n\nhit reproduction A -> B (all hits / signal hits)\n"
  text += hit_repro(args.datasets).round(3).to_string() + "\n"
  print(text, end="")
  (args.out / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
