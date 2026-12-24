#!/usr/bin/env python3
"""Share of v26 truth vertices touched by an o2 line (line-seeded bound).

A vertex is covered if an o2 line over the N = CUT_N cut passes within
PERP_UM in x, y (perpendicular) and DEPTH_UM in depth, with the foot on
the line or up to END_UM beyond an end. "ends": the foot is within
END_UM of an end; otherwise "through". Control: every vertex moved by
SHIFT_UM in N_SHIFT directions (those that stay in the hit window).
Tiers T1 / T2 / T3 are those of cand_ceiling. The rule fixed in the
discussion (2026-12-24) reads the event-level T1/T2 coverage.

  python scripts/line_coverage.py   # -> results/line_coverage/
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cand_ceiling as cc                                     # noqa: E402
import oriented_lines as ol                                   # noqa: E402
import twoview_recall as tv                                   # noqa: E402
import vertex_prongs as vp                                    # noqa: E402

OUT = vp.REPO / "results/line_coverage"
TIERS = vp.REPO / "results/star_score/ceiling_vertices.csv"
CUT_N = "30"
PERP_UM = 3.0
DEPTH_UM = 8.0
END_UM = 10.0
SHIFT_UM = 40.0
N_SHIFT = 8
GO, STOP, MAX_CONTROL = 0.40, 0.20, 1 / 3
N_BOOT = 2000
SEED = 20261224


def touch(q, a, b):
  """(covered, ends, through) of point q by segments a-b, um."""
  d = b[:, :2] - a[:, :2]
  n = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
  u = d / n[:, None]
  w = q[:2] - a[:, :2]
  s = (w * u).sum(axis=1)
  perp = np.abs(w[:, 0] * u[:, 1] - w[:, 1] * u[:, 0])
  z = a[:, 2] + np.clip(s / n, 0, 1) * (b[:, 2] - a[:, 2])
  ok = ((perp <= PERP_UM) & (np.abs(q[2] - z) <= DEPTH_UM) &
        (s >= -END_UM) & (s <= n + END_UM))
  end = np.minimum(np.abs(s), np.abs(n - s)) <= END_UM
  return bool(ok.any()), bool((ok & end).any()), bool((ok & ~end).any())


def main() -> int:
  OUT.mkdir(parents=True, exist_ok=True)
  cut = json.loads(vp.CUTS.read_text())["cuts"][CUT_N]
  rows = []
  phi = 2 * np.pi * np.arange(N_SHIFT) / N_SHIFT
  for (ds, ev), g in pd.read_csv(TIERS).groupby(["dataset", "event"]):
    truth = json.loads((cc.IMAGES / ds / ev / "truth.json").read_text())
    um = np.array([truth["pixel_um"], truth["pixel_um"],
                   truth["physical_dz_um"]])
    z = np.load(vp.LINES / f"{ds}_{ev}_o2.npz")
    a, b = z["seg"][0].T * um, z["seg"][1].T * um
    length = np.linalg.norm(b - a, axis=1)
    ok = ol.passes(z["sig"], length, cut)
    a, b = a[ok], b[ok]
    verts = {v["index"]: v for v in truth["vertices"]}
    v0 = truth["vertices"][0]
    c = np.array([v0["col"], v0["row"]]) * um[:2]
    for r in g.itertuples():
      v = verts[r.vertex]
      q = np.array([v["col"], v["row"], v["slice"]]) * um
      row = dict(dataset=ds, event=ev, vertex=r.vertex, tier=r.tier,
                 type=r.type, n_lines=len(a))
      row["cov"], row["ends"], row["through"] = touch(q, a, b)
      for i, f in enumerate(phi):
        p = q + SHIFT_UM * np.array([np.cos(f), np.sin(f), 0])
        inside = (np.abs(p[:2] - c) < tv.WINDOW_PX * um[:2]).all()
        row[f"ctl{i}"] = float(touch(p, a, b)[0]) if inside else np.nan
      rows.append(row)
  d = pd.DataFrame(rows)
  d.to_csv(OUT / "vertices.csv", index=False)
  ctl = [f"ctl{i}" for i in range(N_SHIFT)]
  good = d[d.tier.isin(["T1", "T2"])]
  lines = [f"{d.groupby(['dataset', 'event']).ngroups} events, lines per "
           f"window {d.n_lines.mean():.0f} (N = {CUT_N})",
           f"{'vertices':10s} {'n':>4s} {'cov':>5s} {'ctl':>5s} "
           f"{'ends':>5s} {'through':>7s}"]
  for name, s in [(t, d[d.tier == t]) for t in ("T1", "T2", "T3")] + [
      ("T1+T2", good)]:
    lines.append(f"{name:10s} {len(s):4d} {s['cov'].mean():5.2f} "
                 f"{np.nanmean(s[ctl]):5.2f} {s.ends.mean():5.2f} "
                 f"{s.through.mean():7.2f}")
  e = good.groupby(["dataset", "event"])[["cov", "ends"] + ctl].max()
  rng = np.random.default_rng(SEED)
  x = e["cov"].to_numpy(float)
  boot = x[rng.integers(0, len(x), (N_BOOT, len(x)))].mean(axis=1)
  lo, hi = np.percentile(boot, [16, 84])
  cv, ct = x.mean(), np.nanmean(e[ctl].to_numpy(float))
  verdict = ("INVALID (control too high)" if ct > MAX_CONTROL * cv else
             "GO" if cv >= GO else "STOP" if cv < STOP else
             "ONLY WITH A STRONG FACTOR 2")
  lines.append(f"events with a T1/T2 vertex {len(e)}: coverage {cv:.2f} "
               f"[{lo:.2f}, {hi:.2f}], control {ct:.2f}, ends "
               f"{e.ends.mean():.2f} -> {verdict}")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
