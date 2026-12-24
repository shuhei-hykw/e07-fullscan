#!/usr/bin/env python3
"""What the V convergences of o2 lines are made of, above chance.

All real in_tile views, no truth. Each merged V point of line_pairs gets
  ang    angle between the two arms, pointing away from the point
  short  shorter line length (um)
  far    larger distance of the two line ends from the point (um)
  extra  further lines ending there, ANG_DEG or more off both lines
real is compared with the points found after moving one line of every
pair by SHIFT_UM (chance). For extra, chance is the count at the same
real points with every line moved.

  python scripts/line_pair_excess.py   # -> results/line_pair_excess/
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import line_pairs as pr                                       # noqa: E402

OUT = pr.vp.REPO / "results/line_pair_excess"
BINS = {"ang": np.arange(20, 161, 20),
        "short": (0, 15, 20, 30, 50, 100, np.inf),
        "far": (0, 2, 4, 6, 8, 10.01)}
KINK, MIDDLE = (140, 160), (60, 120)
KINK_RATIO = 1.5
MAX_EXTRA = 3


def extra_lines(m, u1, u2, own, a, b, u, n):
  """Lines ending at each point m, off both of its lines."""
  w = m[:, None] - a[None]
  s = (w * u[None]).sum(axis=2)
  foot = w - s[..., None] * u[None]
  cos = np.cos(np.radians(pr.ANG_DEG))
  ok = ((np.hypot(foot[..., 0], foot[..., 1]) <= pr.XY_UM) &
        (np.abs(foot[..., 2]) <= pr.Z_UM) &
        (np.minimum(np.abs(s), np.abs(n - s)) <= pr.END_UM) &
        (np.abs(u1 @ u.T) <= cos) & (np.abs(u2 @ u.T) <= cos))
  ok[np.arange(len(m))[:, None], own] = False
  return ok.sum(axis=1)


def view(job):
  name, a, b, seed = job
  rng = np.random.default_rng(seed)
  o = rng.permutation(len(a))
  a, b = a[o], b[o]
  f = rng.uniform(0, 2 * np.pi)
  sh = pr.SHIFT_UM * np.array([np.cos(f), np.sin(f), 0])
  n, u = np.linalg.norm(b - a, axis=1), pr.lp.unit(a, b)
  out = []
  for kind, shift in (("real", None), ("chance", sh)):
    c = pr.pairs(a, b, shift)
    v = np.flatnonzero(c["V"])
    v = v[pr.merge(c["mid"][v], c["size"][v])]
    i, j, s, t, m = (c[k][v] for k in ("i", "j", "s", "t", "mid"))
    # arm direction: from the end at the point to the other end
    e1 = u[i] * np.where(s < n[i] / 2, 1, -1)[:, None]
    e2 = u[j] * np.where(t < n[j] / 2, 1, -1)[:, None]
    d = pd.DataFrame(dict(
      view=name, kind=kind, x=m[:, 0], y=m[:, 1], z=m[:, 2], i=o[i],
      j=o[j], ang=np.degrees(np.arccos(np.clip((e1 * e2).sum(1), -1, 1))),
      short=np.minimum(n[i], n[j]),
      far=np.maximum(np.minimum(np.abs(s), np.abs(n[i] - s)),
                     np.minimum(np.abs(t), np.abs(n[j] - t)))))
    if kind == "real" and len(m):
      own = np.c_[i, j]
      d["extra"] = extra_lines(m, u[i], u[j], own, a, b, u, n)
      d["extra_chance"] = extra_lines(m, u[i], u[j], own, a + sh, b + sh,
                                      u, n)
    out.append(d)
  return pd.concat(out)


def main() -> int:
  OUT.mkdir(parents=True, exist_ok=True)
  with ProcessPoolExecutor(pr.PROCS) as pool:
    d = pd.concat(pool.map(view, pr.real_jobs(), chunksize=8),
                  ignore_index=True)
  d.to_parquet(OUT / "points.parquet", index=False)
  nv = d.view.nunique()
  r, c = d[d.kind == "real"], d[d.kind == "chance"]
  lines = [f"{nv} views; V per view real {len(r) / nv:.1f}, chance "
           f"{len(c) / nv:.1f}"]
  ratio = {}
  for k, bins in BINS.items():
    lines.append(f"\n{k}: per view   real  chance  excess  excess/chance")
    hr, hc = (np.histogram(x[k], bins)[0] / nv for x in (r, c))
    for lo, hi, x, y in zip(bins[:-1], bins[1:], hr, hc):
      lines.append(f"  {lo:5.0f}-{hi:<5.0f} {x:9.2f} {y:7.2f} {x - y:7.2f}"
                   f" {(x - y) / max(y, 1e-9):8.2f}")
    if k == "ang":
      for name, (lo, hi) in (("kink", KINK), ("middle", MIDDLE)):
        s = (bins[:-1] >= lo) & (bins[1:] <= hi)
        ratio[name] = (hr[s].sum() - hc[s].sum()) / hc[s].sum()
  cut = ratio["kink"] > KINK_RATIO * ratio["middle"]
  lines.append(f"\nangle rule: excess/chance {KINK} {ratio['kink']:.2f}, "
               f"{MIDDLE} {ratio['middle']:.2f} -> "
               f"{'keep 20-140 deg' if cut else 'no angle cut'}")
  lines.append("\nfurther lines at a V: points per view, chance")
  for m in range(1, MAX_EXTRA + 1):
    lines.append(f"  >= {m}: {(r.extra >= m).sum() / nv:7.3f} "
                 f"{(r.extra_chance >= m).sum() / nv:7.3f}")
  low = r[r.ang < KINK[0]]
  lines.append(f"  >= 1, first pair under {KINK[0]} deg: "
               f"{(low.extra >= 1).sum() / nv:.3f} "
               f"{(low.extra_chance >= 1).sum() / nv:.3f}")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
