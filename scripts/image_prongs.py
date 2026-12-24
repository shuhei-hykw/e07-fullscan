#!/usr/bin/env python3
"""Dark rays in the image at the end of an o2 line (last v26 test).

As line_prongs.py, with the image instead of oriented hits. From a line
end the centre moves along the line (+-ALONG_UM) and in depth (JIT). A
ray covers R0-RMAX um, RAY_W px wide, every STEP_DEG, with its far end
up to TILTS slices off, and at least OFF_DEG from the line both ways.
Score of a ray: mean optical density in it minus the mean of the two
flanks; best ray over the centres, divided by the robust spread of
single rays at random places of the same image. Positives: covered v26
T1 / T2 vertices; negatives: real in_tile line ends and synthetic line
ends far from the truth. Synthetic images favour the signal, so only a
negative result is decisive.

  python scripts/image_prongs.py             # -> results/image_prongs/
  python scripts/image_prongs.py --control   # drawn rays in noise
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

import label_lines as ll
import line_prongs as lp
from module.reader import load_spng

lc, ol, vp = lp.lc, lp.ol, lp.vp
OUT = vp.REPO / "results/image_prongs"
VIEWS = ll.VIEWS
DEV = "cuda" if torch.cuda.is_available() else "cpu"
STEP_DEG = 5
RAY_PX = (-2.5, 0.0, 2.5)         # sampling across a 7 px wide ray
FLANK_PX = (-10.0, -8.0, 8.0, 10.0)
R_STEP_PX = 2.0
TILTS = (-4, -2, 0, 2, 4)
BG_PX = 81                        # box background, about sigma 40
SMOOTH_PX = 3
N_REAL_LINES = 100
N_RANDOM = 400
BATCH = 128
READERS = 16
N_CONTROL = 60
CONTROL_OD, CONTROL_NOISE = 0.30, 0.15
SEED = 20261224


def density(stack):
  """Optical density over a box background, lightly smoothed."""
  out = torch.empty(stack.shape, dtype=torch.float16, device=DEV)
  for i, im in enumerate(stack):
    x = torch.as_tensor(im, device=DEV).float()[None, None]
    bg = x
    for _ in range(2):
      bg = F.avg_pool2d(F.pad(bg, [BG_PX // 2] * 4, mode="reflect"),
                        BG_PX, 1)
    od = -torch.log((x + 1) / (bg + 1))
    out[i] = F.avg_pool2d(od, SMOOTH_PX, 1, SMOOTH_PX // 2)[0, 0]
  return out


class Rays:
  """Sampling offsets of all rays around one centre."""

  def __init__(self, um):
    r = np.arange(vp.R0_UM / um[0], vp.RMAX_UM / um[0], R_STEP_PX)
    f = np.radians(np.arange(0, 360, STEP_DEG))
    self.dir = torch.tensor(np.c_[np.cos(f), np.sin(f)],
                            dtype=torch.float32, device=DEV)
    w = np.array(RAY_PX + FLANK_PX)
    rr, ww = np.meshgrid(r, w, indexing="ij")
    x = np.cos(f)[:, None, None] * rr - np.sin(f)[:, None, None] * ww
    y = np.sin(f)[:, None, None] * rr + np.cos(f)[:, None, None] * ww
    self.x, self.y = (torch.tensor(v, dtype=torch.float32, device=DEV)
                      for v in (x, y))
    dz = np.array(TILTS)[:, None] * r[None] / r.max()
    self.dz = torch.tensor(np.round(dz), dtype=torch.long, device=DEV)
    self.wt = torch.tensor(
      [1 / len(RAY_PX)] * len(RAY_PX) +
      [-1 / len(FLANK_PX)] * len(FLANK_PX), device=DEV)

  def score(self, od, c):
    """(centres, tilts, directions) contrast of centres c (px, slice)."""
    n, h, w = od.shape
    c = torch.as_tensor(c, dtype=torch.float32, device=DEV)
    x = (c[:, 0, None, None, None] + self.x).round().long()
    y = (c[:, 1, None, None, None] + self.y).round().long()
    ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
    flat = y.clamp(0, h - 1) * w + x.clamp(0, w - 1)
    k0 = c[:, 2].round().long()
    out = []
    for dz in self.dz:
      k = (k0[:, None, None, None] + dz[None, None, :, None]).clamp(
        0, n - 1)
      v = od.reshape(-1)[k * (h * w) + flat].float() * ok
      out.append((v * self.wt).sum(-1).mean(-1))
    return torch.stack(out, 1)


def ends_score(od, rays, e, u, um, rng, box):
  """Best normalised ray of every line end (e um, unit direction u)."""
  lo, hi = box
  q = np.c_[rng.uniform(lo[0], hi[0], N_RANDOM),
            rng.uniform(lo[1], hi[1], N_RANDOM),
            rng.integers(0, od.shape[0], N_RANDOM)]
  r = torch.cat([rays.score(od, q[i:i + BATCH]).flatten()
                 for i in range(0, len(q), BATCH)])
  med = r.median()
  sd = 1.4826 * (r - med).abs().median()
  off = np.array([[s, j] for s in lp.ALONG_UM for j in vp.JIT_SLICES])
  c = e[:, None] + off[None, :, :1] * u[:, None]
  c = c / um
  c[..., 2] += off[None, :, 1]
  h = u[:, :2] / np.maximum(np.linalg.norm(u[:, :2], axis=1,
                                           keepdims=True), 1e-9)
  h = torch.tensor(h, dtype=torch.float32, device=DEV)
  free = (h @ rays.dir.T).abs() <= np.cos(np.radians(lp.OFF_DEG))
  own = torch.arange(len(e), device=DEV).repeat_interleave(len(off))
  flat, best = c.reshape(-1, 3), []
  for i in range(0, len(flat), BATCH):
    s = rays.score(od, flat[i:i + BATCH])
    s = s.masked_fill(~free[own[i:i + BATCH]][:, None], -1e3)
    best.append(s.flatten(1).max(1).values)
  b = torch.cat(best).reshape(len(e), -1).max(1).values
  return ((b - med) / sd).cpu().numpy()


def read(paths):
  with ThreadPoolExecutor(READERS) as pool:
    return np.stack(list(pool.map(
      lambda p: cv2.imread(str(p), cv2.IMREAD_GRAYSCALE), paths)))


def read_view(view):
  r = load_spng(VIEWS / f"{view}.json")
  with ThreadPoolExecutor(READERS) as pool:
    return np.stack(list(pool.map(r.read, range(len(r)))))


def real_rows(view, g, rng):
  um = np.array(ol.VARIANTS["o2"].um)
  a = g[["x0", "y0", "s0"]].to_numpy() * um
  b = g[["x1", "y1", "s1"]].to_numpy() * um
  u = lp.unit(a, b)
  od = density(read_view(view))
  size = od.shape[1]
  lo, hi = [size * .25] * 2, [size * .75] * 2
  s = ends_score(od, Rays(um), np.r_[a, b], np.r_[u, u], um, rng,
                 (lo, hi))
  return [dict(pool="real", dataset=view, score=x) for x in s]


def truth_rows(ds, ev, g, cut, seed):
  """Same vertices, line choice and far ends as lp.truth_event."""
  rng = np.random.default_rng(seed)
  d = vp.cc.IMAGES / ds / ev
  truth = json.loads((d / "truth.json").read_text())
  um = np.array([truth["pixel_um"], truth["pixel_um"],
                 truth["physical_dz_um"]])
  v0 = truth["vertices"][0]
  c = np.array([v0["col"], v0["row"]])
  z = np.load(vp.LINES / f"{ds}_{ev}_o2.npz")
  a, b = z["seg"][0].T * um, z["seg"][1].T * um
  n = np.linalg.norm(b - a, axis=1)
  ok = ol.passes(z["sig"], n, cut)
  a, b, n = a[ok], b[ok], n[ok]
  u = lp.unit(a, b)
  verts = {v["index"]: np.array([v["col"], v["row"], v["slice"]]) * um
           for v in truth["vertices"]}
  rows, es, us = [], [], []
  for r in g.itertuples():
    q = verts[r.vertex]
    cov = [i for i in range(len(a))
           if lc.touch(q, a[i:i + 1], b[i:i + 1])[0]]
    row = dict(pool="truth", dataset=ds, event=ev, vertex=r.vertex,
               tier=r.tier, covered=bool(cov), score=-np.inf)
    if cov:
      s = ((q - a[cov]) * u[cov]).sum(axis=1)
      k = int(np.argmin(np.linalg.norm(
        q - a[cov] - s[:, None] * u[cov], axis=1)))
      i, s = cov[k], s[k]
      end = lc.touch(q, a[i:i + 1], b[i:i + 1])[1]
      es.append((a[i] if s < n[i] / 2 else b[i]) if end
                else a[i] + s * u[i])
      us.append(u[i])
      row.update(end=end, at=len(es) - 1)
    rows.append(row)
  ends = np.concatenate([a, b])
  far = np.linalg.norm(ends[:, None] - np.array(list(verts.values())),
                       axis=2).min(axis=1) > lp.FAR_UM
  far &= (np.abs(ends[:, :2] / um[:2] - c) < vp.tv.SCORE_PX).all(axis=1)
  k = np.flatnonzero(far)
  for i in rng.choice(k, min(lp.N_SYN, len(k)), replace=False):
    es.append(ends[i])
    us.append(u[i % len(a)])
    rows.append(dict(pool="syn", dataset=ds, event=ev,
                     at=len(es) - 1))
  if es:
    od = density(read([d / f"{i:04d}.png"
                       for i in range(truth["n_slices"])]))
    w = vp.tv.SCORE_PX
    s = ends_score(od, Rays(um), np.array(es), np.array(us), um, rng,
                   (c - w, c + w))
    for row in rows:
      if "at" in row:
        row["score"] = s[row.pop("at")]
  return rows


def control():
  """A drawn ray in white noise against noise alone."""
  um = np.array(ol.VARIANTS["o2"].um)
  rng = np.random.default_rng(SEED)
  rays, size, nz = Rays(um), 400, 21
  got = {"ray": [], "noise": []}
  for i in range(N_CONTROL):
    od = rng.normal(0, CONTROL_NOISE, (nz, size, size)).astype(
      np.float32)
    f = np.radians(rng.uniform(lp.OFF_DEG + 5, 155 - lp.OFF_DEG))
    if i % 2 == 0:
      for r in np.arange(0, vp.RMAX_UM / um[0], 0.5):
        k = nz // 2 + int(round(2 * r * um[0] / vp.RMAX_UM))
        x, y = 200 + r * np.cos(f), 200 + r * np.sin(f)
        od[k, int(y) - 2:int(y) + 3, int(x) - 2:int(x) + 3] = CONTROL_OD
    s = ends_score(torch.tensor(od, device=DEV), rays,
                   np.array([[200, 200, nz // 2]]) * um,
                   np.array([[1.0, 0, 0]]), um, rng, ([60] * 2,
                                                      [340] * 2))
    got["noise" if i % 2 else "ray"].append(s[0])
  text = "control: " + ", ".join(
    f"{k} median {np.median(v):.1f} min {min(v):.1f} max {max(v):.1f}"
    for k, v in got.items()) + "\n"
  print(text, end="")
  (OUT / "control.txt").write_text(text)


def main() -> int:
  OUT.mkdir(parents=True, exist_ok=True)
  if "--control" in sys.argv[1:]:
    control()
    return 0
  rng = np.random.default_rng(lp.SEED)
  cat = pd.read_parquet(lp.RUN / "catalogue.parquet", columns=[
    "view", "x0", "y0", "s0", "x1", "y1", "s1", "chance", "in_tile"])
  cat = cat[cat.in_tile & (cat.chance <= int(lc.CUT_N))]
  per_view = 2 * len(cat) / lp.N_TOTAL_VIEWS
  views = rng.choice(np.sort(cat.view.unique()), lp.N_VIEWS,
                     replace=False)
  cut = json.loads(vp.CUTS.read_text())["cuts"][lc.CUT_N]
  rows = []
  for v in views:
    rows += real_rows(v, cat[cat.view == v].sample(
      N_REAL_LINES, random_state=lp.SEED), rng)
  for i, ((ds, ev), g) in enumerate(pd.read_csv(lc.TIERS).groupby(
      ["dataset", "event"])):
    rows += truth_rows(ds, ev, g, cut, lp.SEED + i)
  d = pd.DataFrame(rows)
  d.to_parquet(OUT / "ends.parquet", index=False)
  t = d[(d.pool == "truth") & d.tier.isin(["T1", "T2"])]
  p = t[t.covered.astype(bool)]
  neg = {k: d[d.pool == k].score.to_numpy() for k in ("real", "syn")}
  lines = [f"real ends {len(neg['real'])}, synthetic far ends "
           f"{len(neg['syn'])}, T1+T2 vertices {len(t)}, covered {len(p)}",
           f"median score: truth {p.score.median():.2f}, real "
           f"{np.median(neg['real']):.2f}, synthetic far "
           f"{np.median(neg['syn']):.2f}"]
  for ref, x in neg.items():
    for name, s in (("T1+T2", p), ("T1", p[p.tier == "T1"]),
                    ("T2", p[p.tier == "T2"]),
                    ("ends only", p[p.end.astype(bool)])):
      v = [(s.score > np.quantile(x, 1 - q)).mean() for q in lp.TAILS]
      lines.append(f"  over {ref:4s} tails {lp.TAILS}: {name:9s} n "
                   f"{len(s):3d}  " + "  ".join(f"{y:.2f}" for y in v))
      if ref == "real" and name == "T1+T2":
        got = dict(zip(lp.TAILS, v))
  top = t.groupby(["dataset", "event"]).score.max()
  r = [(top > np.quantile(neg["real"], max(1 - k / per_view, 0))).mean()
       for k in lp.TOP_KS]
  lines.append("event recall " + "  ".join(
    f"K{k} {y:.2f}" for k, y in zip(lp.TOP_KS, r)) + f"  (n {len(top)})")
  verdict = ("STOP" if got[1e-2] < lp.STOP else
             "GO" if all(got[k] >= x for k, x in lp.RULE.items()) else
             "BETWEEN")
  lines.append(f"rule (real ends, covered T1+T2): {verdict}")
  text = "\n".join(lines) + "\n"
  print(text, end="")
  (OUT / "summary.txt").write_text(text)
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
