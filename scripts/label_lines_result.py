#!/usr/bin/env python3
"""Purity of o2 lines from the blind labels of label_lines.py.

Follows the analysis fixed in the discussion before any answer
(2026-12-14, 12-19, 12-25): strata weighted to their populations,
Jeffreys posteriors combined by sampling, 90 % intervals. P_track counts
track and track_overrun, P_clean track only; "unclear" is false (low),
left out (mid) or true (high). Decoys (rot15 null, shifted lines), repeat
agreement, support, edge strata, orientation, and the time per crop.
Prints strata and totals only, never single crops.

  python scripts/label_lines_result.py  # -> results/label_lines/result.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import label_lines as ll                                      # noqa: E402

DRAWS, SEED = 40000, 20261225
CI = (5, 95)
MAX_FALSE, MIN_AGREE = 0.1, 0.8
EDGE_NEAR_PX = 100
FAST_S = 1.5
CENTRE = (ll.sr.IMAGE_PX - 1) / 2


def load():
  key = pd.read_csv(ll.OUT / "key.csv", dtype=dict(crop_id=str,
                                                   repeat_of=str))
  lab = pd.read_csv(ll.OUT / "labels.csv")
  lab["crop_id"] = lab.filename.str.replace(".png", "", regex=False)
  d = key.merge(lab[["crop_id", "label", "seconds"]], on="crop_id",
                validate="1:1")
  assert len(d) == len(key) and d.label.notna().all()
  return d


def counts(g, clean=False):
  """(true, unclear, all)"""
  good = ["track"] if clean else ["track", "track_overrun"]
  return (g.label.isin(good).sum(), (g.label == "unclear").sum(), len(g))


def draws(c, how, rng):
  k, u, n = c
  if how == "low":
    k, n = k, n
  elif how == "mid":
    k, n = k, n - u
  else:
    k, n = k + u, n
  return rng.beta(k + 0.5, n - k + 0.5, DRAWS), k / n if n else np.nan


def pooled(d, names, how, rng, weights=None, clean=False):
  """Weighted purity: (point, draws)."""
  p, x, w = [], [], []
  for s in names:
    g = d[d.stratum == s]
    b, m = draws(counts(g, clean), how, rng)
    p.append(m)
    x.append(b)
    w.append(weights[s] if weights else g.stratum_pop.iloc[0])
  w = np.array(w) / np.sum(w)
  return float(w @ p), w @ np.array(x)


def text(p, x):
  lo, hi = np.percentile(x, CI)
  return f"{p:.2f} [{lo:.2f}, {hi:.2f}]"


def main() -> int:
  rng = np.random.default_rng(SEED)
  full = load()
  d = full[full.repeat_of.isna()]
  out = [f"{len(full)} answers, {len(d)} distinct; "
         f"{full.label.value_counts().to_dict()}",
         f"seconds per crop: median {full.seconds.median():.1f}, under "
         f"{FAST_S} s {(full.seconds < FAST_S).mean():.2f}", "",
         "stratum: true, unclear, all; P_track (unclear left out)"]
  for s, g in d.groupby("stratum"):
    c = counts(g)
    b, p = draws(c, "mid", rng)
    out.append(f"  {s:16s} {c[0]:3d} {c[1]:3d} {c[2]:3d}  {text(p, b)}")

  hi = [s for s in sorted(d.stratum.unique()) if s.endswith("_hi")]
  mid = [s for s in sorted(d.stratum.unique()) if s.endswith("_mid")]
  out += ["", "interior, weighted to the population"]
  keep = {}
  for name, st in (("N10", hi), ("N30", hi + mid)):
    for clean in (False, True):
      r = [pooled(d, st, h, rng, clean=clean)
           for h in ("low", "mid", "high")]
      keep[name, clean] = r
      out.append(f"  {name} {'P_clean' if clean else 'P_track'}: low "
                 f"{text(*r[0])}, mid {text(*r[1])}, high {text(*r[2])}")

  out += ["", "decoys called a track (unclear left out)"]
  f = {}
  for s in ("decoy_L0", "shift"):
    b, p = draws(counts(d[d.stratum == s]), "mid", rng)
    f[s] = p, b
    out.append(f"  {s}: {text(p, b)}")
  c = counts(d[d.stratum.isin(f)])
  b, p = draws(c, "mid", rng)
  f["both"] = p, b
  out.append(f"  both: {text(p, b)}")
  if max(v[0] for v in f.values()) > MAX_FALSE:
    out.append("  corrected (p - f) / (1 - f), decoy_L0 for 20-50 um and "
               "shift for longer lines:")
    for name, st in (("N10", hi), ("N30", hi + mid)):
      w = {s: d[d.stratum == s].stratum_pop.iloc[0] for s in st}
      tot = sum(w.values())
      pt, x = 0.0, np.zeros(DRAWS)
      for s in st:
        fp, fb = f["decoy_L0" if "_L0_" in s else "shift"]
        bb, m = draws(counts(d[d.stratum == s]), "mid", rng)
        pt += w[s] / tot * max((m - fp) / (1 - fp), 0)
        x += w[s] / tot * np.maximum((bb - fb) / (1 - fb), 0)
      out.append(f"    {name}: {text(pt, x)}")

  r = full[full.repeat_of.notna()].merge(
    full[["crop_id", "label"]], left_on="repeat_of", right_on="crop_id",
    suffixes=("", "_1"))
  same = (r.label == r.label_1).sum()
  out += ["", f"repeats: {same} of {len(r)} the same"
          f" ({'ok' if same / len(r) >= MIN_AGREE else 'widen errors'})"]

  def diff(a, b, title):
    pa, xa = pooled(d, a, "mid", rng)
    pb, xb = pooled(d, b, "mid", rng)
    out.append(f"  {title}: {text(pa, xa)} - {text(pb, xb)} = "
               f"{text(pa - pb, xa - xb)}")

  out += ["", "comparisons, P_track mid"]
  l0 = [s for s in hi if "_L0_" in s]
  diff(hi, mid, "interior N10 - 20-50 um failing N10")
  diff(l0, mid, "20-50 um: N10 - failing N10")
  diff(mid, ["sub"], "20-50 um failing N10 - under the N30 cut")
  diff([s for s in hi + mid if "_S1_" in s],
       [s for s in hi + mid if "_S0_" in s], "high - low support")
  for lb, t in enumerate(("20-50", "50-100", ">= 100")):
    p = pooled(d, [s for s in hi if f"_L{lb}_" in s], "mid", rng)
    out.append(f"  {t} um, N10: {text(*p)}")

  e = d[d.stratum.str.startswith("edge")].copy()
  i = d[d.stratum.isin(hi + mid)].copy()
  for g in (e, i):
    m = np.c_[(g.x0 + g.x1) / 2 - CENTRE, (g.y0 + g.y1) / 2 - CENTRE]
    v = np.c_[g.x1 - g.x0, g.y1 - g.y0]
    cos = np.abs((m * v).sum(1)) / np.maximum(
      np.hypot(*m.T) * np.hypot(*v.T), 1e-9)
    g["radial"] = cos >= np.sqrt(0.5)
  out += ["", "exploratory, unweighted, P_track mid"]
  near = e.edge_px < EDGE_NEAR_PX
  for t, g in (("interior radial", i[i.radial]),
               ("interior tangent", i[~i.radial]),
               ("edge < 100 px, tangent", e[near & ~e.radial]),
               ("edge < 100 px, radial", e[near & e.radial]),
               ("edge 100-300 px", e[~near])):
    b, p = draws(counts(g), "mid", rng)
    out.append(f"  {t} (n {len(g)}): {text(p, b)}")
  body = "\n".join(out) + "\n"
  print(body, end="")
  (ll.OUT / "result.txt").write_text(body)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
