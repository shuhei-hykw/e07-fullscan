#!/usr/bin/env python3
"""Blind human labelling of full-scan o2 lines: sample and render.

Lines are long (>= oriented_lines.MIN_LEN_UM) o2 segments of
results/fullscan_oriented (lines.parquet, support.parquet), from views
without classifier training labels. "Interior": >= EDGE_PX from its own
view border and from the border of the neighbour view used for its hit
support. Strata (n each), drawn without replacement, plate-distinct
(no two midpoints within DISTINCT_UM):
  int    interior, LEN_BINS_UM x support (orepro < / >= SUPPORT_CUT);
         the shortest bin also by score (hi: passes N = 10; mid: N = 30
         but not N = 10). Longer lines nearly all pass N = 10, so they
         have no mid cell.
  edge   own border < EDGE_PX, score hi: the neighbour sees it in its
         interior with low / high support (N_EDGE each), or near its
         border too (N_EDGE_BOTH)
  sub    interior, shortest bin, under the N = 30 cut
  decoy  rot15 null segments of the same views, interior of their own
         view, shortest bin, over the N = 30 cut (null segments that
         long hardly exist, so decoys test the shortest bin only)
  shift  real interior lines of the longer bins moved to a random
         place of the same view (length, direction, slices and crop
         size kept): the "a long line is drawn" yes-rate
practice PRACTICE further interior lines, rendered apart (practice/),
         not scored
REPEATS crops are shown again under new ids at least REPEAT_GAP later.
key.csv (never shown to the labeller) holds stratum, population count
of the stratum (for weighting), view, segment, score, support.

Each crop is centred on the segment midpoint, CROP_MIN_PX..CROP_MAX_PX
wide; <id>.png is the minimum projection over the segment's slices
(+- SLAB_SLICES), plain and with two rails RAIL_PX beside the segment
(the rails never cover it); <id>/sNN.png every slice plain, <id>/ov/
the same with the rails drawn where the segment is within RAIL_DK
slices of that slice (O key in the review page). START_FILE gives the
slice at the middle of the segment, which the page shows first.

  python scripts/label_lines.py sample
  python scripts/label_lines.py render
  python run.py review --crops results/label_lines/crops \\
    --labels results/label_lines/labels.csv \\
    --categories track,not_track,track_overrun,unclear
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

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import oriented_lines as ol                                   # noqa: E402
import real_oriented_repro as ro                              # noqa: E402
import segment_repro as sr                                    # noqa: E402
from fullscan_bprime import VIEWS                             # noqa: E402

RUN = REPO / "results/fullscan_oriented"
OUT = REPO / "results/label_lines"
SEED = 20261214
EDGE_PX = 300
LEN_BINS_UM = (20.0, 50.0, 100.0, np.inf)
SUPPORT_CUT = 0.5
N_INT = 15               # per interior cell (8)
N_EDGE = 15              # per edge cell with the neighbour interior (2)
N_EDGE_BOTH = 10
N_SHIFT = 12
SHIFT_MARGIN_PX = 100    # shifted line kept this far inside the image
PRACTICE = 5
N_SUB = 20
N_DECOY = 40
REPEATS = 20
REPEAT_GAP = 50
DISTINCT_UM = 30.0
CROP_MIN_PX = 160
CROP_MAX_PX = 600
CROP_MARGIN_PX = 40
DISPLAY_PX = 720         # crop width on screen
SLAB_SLICES = 3
RAIL_PX = 6.0
RAIL_DK = 1.5
RAIL = (0, 200, 255)     # BGR
STRETCH_PCT = (1, 99)
PROCS = 8
KEY_STAMP = "KEY_SHA256"
START_FILE = "start_slices.json"        # read by cli_review_crops.py


def _len_bin(v):
  return pd.cut(v, LEN_BINS_UM, right=False, labels=False)


def population():
  t = pd.read_parquet(RUN / "lines.parquet")
  s = pd.read_parquet(RUN / "support.parquet")
  t = t[(t.len_um >= ol.MIN_LEN_UM) & ~t.labelled]
  t = t.merge(s[["view", "seg", "other", "edge_other_px", "orepro",
                 "octl"]], on=["view", "seg"], how="left")
  t["lbin"] = _len_bin(t.len_um)
  t["inner"] = (t.edge_px >= EDGE_PX) & (t.edge_other_px >= EDGE_PX)
  t["kind"] = "real"
  return t


def null_population(views):
  cuts = {int(k): v for k, v in
          json.loads((RUN / "cuts.json").read_text())["cuts"].items()}
  um = np.array([sr.UM_PER_PX, sr.UM_PER_PX, ol.VARIANTS["o2"].um[2]])
  rows = []
  for v in views:
    z = np.load(RUN / "views" / f"{v}_lines.npz")
    seg, sig = z["null_seg"], z["null_sig"]
    ln = ro.seg_len_um(seg, um)
    ok = np.flatnonzero((ln >= ol.MIN_LEN_UM) &
                        ol.passes(sig, ln, cuts[30]))
    for j in ok:
      p = seg[:, :, j]
      xy = z["stage_xy_um"] + (p[:, :2] - sr.CENTRE_PX) @ sr.PX_TO_UM.T
      rows.append(dict(view=v, seg=j, kind="null", x0=p[0, 0],
                       y0=p[0, 1], s0=p[0, 2], x1=p[1, 0], y1=p[1, 1],
                       s1=p[1, 2], ux0=xy[0, 0], uy0=xy[0, 1],
                       ux1=xy[1, 0], uy1=xy[1, 1], len_um=ln[j],
                       score=sig[j],
                       edge_px=min(ro.edge_px(p[0, :2]),
                                   ro.edge_px(p[1, :2]))))
  t = pd.DataFrame(rows)
  t["lbin"] = _len_bin(t.len_um)
  return t[t.edge_px >= EDGE_PX]


def shifted(c, rng):
  """Lines moved to a random place of the same view (direction, length
  and slices kept), SHIFT_MARGIN_PX inside the image. A small
  perpendicular shift would leave the source track beside the rails."""
  c = c.copy()
  d = np.c_[c.x1 - c.x0, c.y1 - c.y0] / 2
  lo = SHIFT_MARGIN_PX + np.abs(d)
  hi = sr.IMAGE_PX - lo
  ok = (hi > lo).all(axis=1)
  c, d, lo, hi = c[ok], d[ok], lo[ok], hi[ok]
  mid = lo + rng.random(lo.shape) * (hi - lo)
  old = np.c_[(c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2]
  du = (mid - old) @ sr.PX_TO_UM.T       # the same move on the plate
  for e, sgn in (("0", -1), ("1", 1)):
    c["x" + e] = mid[:, 0] + sgn * d[:, 0]
    c["y" + e] = mid[:, 1] + sgn * d[:, 1]
    c["ux" + e] += du[:, 0]
    c["uy" + e] += du[:, 1]
  c["kind"] = "shift"
  return c


class Drawn:
  """Plate-distinct draws: no two midpoints within DISTINCT_UM."""

  def __init__(self):
    self.xy = []

  def ok(self, p):
    if not self.xy:
      return True
    return cKDTree(np.array(self.xy)).query(p)[0] > DISTINCT_UM

  def draw(self, pool, n, rng, stratum, out):
    pool = pool.sample(frac=1.0, random_state=rng.integers(2 ** 31))
    k = 0
    for r in pool.itertuples():
      if k == n:
        break
      p = np.array([(r.ux0 + r.ux1) / 2, (r.uy0 + r.uy1) / 2])
      if self.ok(p):
        self.xy.append(p)
        out.append(dict(r._asdict(), stratum=stratum,
                        stratum_pop=len(pool)))
        k += 1
    if k < n:
      print(f"warning: {stratum} only {k} of {n}")


def cmd_sample(args):
  rng = np.random.default_rng(SEED)
  t = population()
  t = t[t.orepro.notna() | (t.edge_px < EDGE_PX)]
  hi, mid = t.chance <= 10, (t.chance == 30)
  sub = t.chance > 30
  d, out = Drawn(), []
  inner = t[t.inner]
  for lb in range(len(LEN_BINS_UM) - 1):
    levels = (("hi", hi), ("mid", mid)) if lb == 0 else (("hi", hi),)
    for sup in (False, True):
      for sc, m in levels:
        c = inner[(inner.lbin == lb) & ((inner.orepro >= SUPPORT_CUT) ==
                                        sup) & m[inner.index]]
        d.draw(c, N_INT, rng, f"int_L{lb}_S{int(sup)}_{sc}", out)
  edge = t[(t.edge_px < EDGE_PX) & hi]
  far = edge[(edge.edge_other_px >= EDGE_PX) & edge.orepro.notna()]
  for sup in (False, True):
    c = far[(far.orepro >= SUPPORT_CUT) == sup]
    d.draw(c, N_EDGE, rng, f"edge_otherIn_S{int(sup)}", out)
  d.draw(edge[edge.edge_other_px < EDGE_PX], N_EDGE_BOTH, rng,
         "edge_otherEdge", out)
  d.draw(inner[sub[inner.index] & (inner.lbin == 0)], N_SUB, rng, "sub",
         out)
  n = null_population(sorted(t.view.unique()))
  d.draw(n[n.lbin == 0], N_DECOY, rng, "decoy_L0", out)
  d.draw(shifted(inner[(inner.lbin > 0) & hi[inner.index]], rng),
         N_SHIFT, rng, "shift", out)
  prac = []
  d.draw(inner[hi[inner.index]], PRACTICE, rng, "practice", prac)
  key = pd.DataFrame(out).drop(columns=["Index"])
  key = key.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
  rep = key[~key.stratum.str.startswith("decoy")].sample(
    REPEATS, random_state=SEED)
  order = list(key.index)
  for i in rep.index:                     # insert REPEAT_GAP+ later
    pos = order.index(i)
    lo = min(pos + REPEAT_GAP, len(order))
    order.insert(int(rng.integers(lo, len(order) + 1)), ("r", i))
  rows = []
  for k, o in enumerate(order):
    if isinstance(o, tuple):
      r = key.loc[o[1]].to_dict()
      r["repeat_of"] = f"{order.index(o[1]) + 1:03d}"
    else:
      r = key.loc[o].to_dict()
      r["repeat_of"] = ""
    r["crop_id"] = f"{k + 1:03d}"
    rows.append(r)
  k = pd.DataFrame(rows)
  args.out.mkdir(parents=True, exist_ok=True)
  if (args.out / "key.csv").exists() and not args.force:
    raise SystemExit("key.csv exists; --force to redraw")
  k.to_csv(args.out / "key.csv", index=False)
  p = pd.DataFrame(prac).drop(columns=["Index"])
  p["crop_id"] = [f"p{i + 1}" for i in range(len(p))]
  p.to_csv(args.out / "practice_key.csv", index=False)
  print(f"{len(k)} crops ({len(key)} distinct, {REPEATS} repeats); "
        "strata counts written to key.csv (not shown)")


def _crop(img, cx, cy, size):
  h = size // 2
  out = np.full((size, size), np.nan, np.float32)
  x0, y0 = int(round(cx)) - h, int(round(cy)) - h
  xs, ys = max(x0, 0), max(y0, 0)
  xe, ye = min(x0 + size, img.shape[1]), min(y0 + size, img.shape[0])
  if xe > xs and ye > ys:
    out[ys - y0:ye - y0, xs - x0:xe - x0] = img[ys:ye, xs:xe]
  return out


def _grey(a, lo, hi, scale):
  g = np.clip((np.nan_to_num(a, nan=hi) - lo) / max(hi - lo, 1e-6), 0, 1)
  g = cv2.cvtColor((g * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
  return cv2.resize(g, None, fx=scale, fy=scale,
                    interpolation=cv2.INTER_NEAREST)


def _rails(img, a, b, scale, t_range=(0.0, 1.0)):
  """Two lines RAIL_PX beside segment a-b (crop px), part t_range."""
  d = b - a
  n = np.array([-d[1], d[0]]) / max(np.hypot(*d), 1e-9)
  p, q = a + t_range[0] * d, a + t_range[1] * d
  for sgn in (-1, 1):
    o = sgn * RAIL_PX * n
    cv2.line(img, tuple(np.round((p + o) * scale).astype(int)),
             tuple(np.round((q + o) * scale).astype(int)), RAIL, 1,
             cv2.LINE_AA)


def render_view(job):
  view, rows, crops = job
  from module.reader import load_spng
  stack = load_spng(VIEWS / f"{view}.json").read_stack().astype(np.float32)
  for r in rows:
    a = np.array([r["x0"], r["y0"]])
    b = np.array([r["x1"], r["y1"]])
    size = int(np.clip(np.hypot(*(b - a)) + 2 * CROP_MARGIN_PX,
                       CROP_MIN_PX, CROP_MAX_PX))
    c = (a + b) / 2
    org = c - size // 2
    pa, pb = a - np.round(org), b - np.round(org)
    scale = DISPLAY_PX / size
    det = np.stack([_crop(s, *c, size) for s in stack])
    lo, hi = np.nanpercentile(det, STRETCH_PCT)
    s0, s1 = sorted((r["s0"], r["s1"]))
    k0 = max(int(np.floor(s0)) - SLAB_SLICES, 0)
    k1 = min(int(np.ceil(s1)) + SLAB_SLICES, len(stack) - 1)
    mip = np.fmin.reduce(det[k0:k1 + 1])
    plain = _grey(mip, lo, hi, scale)
    marked = plain.copy()
    _rails(marked, pa, pb, scale)
    cid = r["crop_id"]
    cv2.imwrite(str(crops / f"{cid}.png"), np.hstack([plain, marked]))
    sub = crops / cid
    (sub / "ov").mkdir(parents=True, exist_ok=True)
    for k, sl in enumerate(det):
      g = _grey(sl, lo, hi, scale)
      cv2.imwrite(str(sub / f"s{k:02d}.png"), g)
      # part of the segment within RAIL_DK slices of slice k
      dz = r["s1"] - r["s0"]
      if abs(dz) < 1e-6:
        tr = (0.0, 1.0) if abs(k - r["s0"]) <= RAIL_DK else None
      else:
        t = np.sort([(k - RAIL_DK - r["s0"]) / dz,
                     (k + RAIL_DK - r["s0"]) / dz])
        tr = (max(t[0], 0.0), min(t[1], 1.0))
        tr = tr if tr[1] > tr[0] else None
      if tr is not None:
        _rails(g, pa, pb, scale, tr)
      cv2.imwrite(str(sub / "ov" / f"s{k:02d}.png"), g)
  return f"{view}: {len(rows)} crops"


def cmd_render(args):
  _render(args.out / "key.csv", args.out / "crops")
  _render(args.out / "practice_key.csv", args.out / "practice")


def _render(key_path, crops):
  key = pd.read_csv(key_path, dtype={"crop_id": str, "repeat_of": str})
  crops.mkdir(parents=True, exist_ok=True)
  sha = hashlib.sha256(key_path.read_bytes()).hexdigest()
  stamp = crops / KEY_STAMP
  if stamp.exists() and stamp.read_text().strip() != sha:
    raise SystemExit(f"{crops} was rendered from a different key.csv")
  stamp.write_text(sha + "\n")
  mid = ((key.s0 + key.s1) / 2).round().clip(lower=0).astype(int)
  (crops / START_FILE).write_text(json.dumps(
    {c: f"s{k:02d}.png" for c, k in zip(key.crop_id, mid)}))
  jobs = [(v, [r for r in g.to_dict("records")
               if not (crops / f"{r['crop_id']}.png").exists()], crops)
          for v, g in key.groupby("view")]
  jobs = [j for j in jobs if j[1]]
  with ProcessPoolExecutor(PROCS) as pool:
    for m in pool.map(render_view, jobs):
      pass
  print(f"{len(list(crops.glob('*.png')))} crops in {crops}")


def main():
  global RUN
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("cmd", choices=["sample", "render"])
  ap.add_argument("--out", type=Path, default=OUT)
  ap.add_argument("--force", action="store_true")
  ap.add_argument("--run", type=Path, default=None,
                  help="fullscan_oriented output (cut, support done)")
  args = ap.parse_args()
  RUN = args.run or RUN
  {"sample": cmd_sample, "render": cmd_render}[args.cmd](args)


if __name__ == "__main__":
  main()
