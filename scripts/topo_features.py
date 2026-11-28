"""Vertex-topology features of the stage-input candidates of a sim set,
from the B' polylines (bprime_polys.py).

Input pool per event: every method-A candidate and the B' points with
dark_rank_view <= B_TOP (peer ceiling a1c7e8b: +57 % net at 5000).
For each candidate P (xy in um, z in stage um) the polylines are split
into those with an END within R_END_UM of P and those passing with
their BODY within R_END_UM. Features:
  n_end, n_body              counts
  n_end_long                 ends with length >= LONG_UM (a stopping
                             incoming track or a long prong)
  n_end_short                ends with SHORT_UM <= length < LONG_UM
                             (short heavy prongs of a capture star)
  len_max, len_2nd, len_sum  lengths (um) of the ending polylines
  dca_rms                    RMS distance of the ending polylines' end
                             directions (lines through the last
                             DIR_POINTS points) from their least-squares
                             common point; NaN with fewer than 2 ends
  vtx_shift                  distance from P to that common point
  open_angle                 largest angle between two end directions
  n_through                  pairs of ending polylines whose end
                             directions are anti-parallel (cos <
                             THROUGH_COS): one track broken at P
  n_prong                    n_end - 2 n_through (genuine prongs)
  n_prong_short              prongs with SHORT_UM <= length < LONG_UM

  python scripts/topo_features.py SET
  # -> results/sim_eval/<SET>_topo.parquet
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[1]
SIM = REPO / "results/sim_eval"
POLYS = SIM / "polys"
PX_UM = 0.507
UM_PER_MM = 1000.0
B_TOP = 5000
R_END_UM = 8.0
SHORT_UM = 3.0
LONG_UM = 40.0
DIR_POINTS = 3
THROUGH_COS = -0.9
COLS = ["n_end", "n_body", "n_end_long", "n_end_short", "len_max",
        "len_2nd", "len_sum", "dca_rms", "vtx_shift", "open_angle",
        "n_through", "n_prong", "n_prong_short"]


def to_um(a):
  a = np.asarray(a, float)
  return np.c_[a[:, :2] * PX_UM, a[:, 2] * UM_PER_MM]


def polylines(npz):
  d = np.load(npz)
  xyz, off = to_um(d["xyz"]), d["offsets"]
  return [xyz[off[i]:off[i + 1]] for i in range(len(off) - 1)]


def common_point(p, u):
  """Least-squares point closest to lines p + t u (unit u)."""
  m = np.zeros((3, 3))
  b = np.zeros(3)
  for pi, ui in zip(p, u):
    q = np.eye(3) - np.outer(ui, ui)
    m += q
    b += q @ pi
  x = np.linalg.lstsq(m, b, rcond=None)[0]
  r = [np.linalg.norm((np.eye(3) - np.outer(ui, ui)) @ (x - pi))
       for pi, ui in zip(p, u)]
  return x, float(np.sqrt(np.mean(np.square(r))))


def through_pairs(u):
  """Greedy anti-parallel pairs among unit end directions u: (n, used)."""
  c = u @ u.T
  used = np.zeros(len(u), bool)
  n = 0
  for i, j in sorted(zip(*np.where(np.triu(c < THROUGH_COS, 1))),
                     key=lambda ij: c[ij]):
    if not (used[i] or used[j]):
      used[i] = used[j] = True
      n += 1
  return n, used


def event_features(polys, cand):
  """Topology features (DataFrame, COLS) for candidate points cand (um)."""
  n = len(polys)
  lens = np.array([np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
                   for p in polys])
  ends, dirs, owner = [], [], []
  for i, p in enumerate(polys):
    for e, inner in ((p[0], p[min(DIR_POINTS, len(p) - 1)]),
                     (p[-1], p[max(-DIR_POINTS - 1, -len(p))])):
      v = e - inner
      nv = np.linalg.norm(v)
      ends.append(e)
      dirs.append(v / nv if nv > 0 else np.zeros(3))
      owner.append(i)
  ends, dirs, owner = np.array(ends), np.array(dirs), np.array(owner)
  allpts = np.vstack(polys) if n else np.zeros((0, 3))
  ptown = np.repeat(np.arange(n), [len(p) for p in polys])
  t_end, t_all = cKDTree(ends), cKDTree(allpts)
  out = np.full((len(cand), len(COLS)), np.nan)
  for k, c in enumerate(cand):
    ie = t_end.query_ball_point(c, R_END_UM)
    pe = np.unique(owner[ie])
    pb = np.setdiff1d(np.unique(ptown[t_all.query_ball_point(c, R_END_UM)]),
                      pe)
    l = np.sort(lens[pe])[::-1]
    row = [len(pe), len(pb), (l >= LONG_UM).sum(),
           ((l >= SHORT_UM) & (l < LONG_UM)).sum(),
           l[0] if len(l) else 0.0, l[1] if len(l) > 1 else 0.0, l.sum(),
           np.nan, np.nan, np.nan, 0, len(pe), 0]
    # one end per polyline (the closest to P) for the prong count
    if len(pe):
      dd = np.linalg.norm(ends[ie] - c, axis=1)
      first = {}
      for k2 in np.argsort(dd):
        first.setdefault(owner[ie][k2], ie[k2])
      sel = np.array(list(first.values()))
      nt, used = through_pairs(dirs[sel])
      lp = lens[owner[sel][~used]]
      row[10:] = [nt, len(sel) - 2 * nt,
                  ((lp >= SHORT_UM) & (lp < LONG_UM)).sum()]
    if len(ie) >= 2:
      x, rms = common_point(ends[ie], dirs[ie])
      cosm = np.clip(dirs[ie] @ dirs[ie].T, -1, 1).min()
      row[7:10] = [rms, np.linalg.norm(x - c), np.degrees(np.arccos(cosm))]
    out[k] = row
  return pd.DataFrame(out, columns=COLS)


def candidates(name):
  """Stage-input pool rows with xyz (um), keyed like features.parquet."""
  f = pd.read_parquet(SIM / f"{name}_features.parquet",
                      columns=["event", "source", "cand_id",
                               "dark_rank_view"])
  f = f[(f.source == "A") | (f.dark_rank_view <= B_TOP)]
  parts = []
  for src, file, zc in (("A", "methodA_production", "z_best"),
                        ("Bprime", "bprime", "z_mean")):
    c = pd.read_csv(SIM / f"{name}_{file}.csv",
                    usecols=["event", "vx_px", "vy_px", zc])
    c["cand_id"] = c.groupby("event").cumcount()
    c["source"] = src
    parts.append(c.rename(columns={zc: "z_mm"}))
  c = pd.concat(parts)
  return f.merge(c, on=["event", "source", "cand_id"], validate="1:1")


def main():
  ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
  ap.add_argument("set")
  args = ap.parse_args()
  d = candidates(args.set)
  out = []
  for ev, g in d.groupby("event"):
    npz = POLYS / args.set / f"{ev}.npz"
    if not npz.exists():
      sys.exit(f"missing {npz}")
    xyz = to_um(g[["vx_px", "vy_px", "z_mm"]].to_numpy())
    t = event_features(polylines(npz), xyz)
    t.insert(0, "event", ev)
    t.insert(1, "source", g.source.to_numpy())
    t.insert(2, "cand_id", g.cand_id.to_numpy())
    out.append(t)
    print(ev, len(g), flush=True)
  path = SIM / f"{args.set}_topo.parquet"
  pd.concat(out, ignore_index=True).to_parquet(path, index=False)
  print(f"wrote {path}")


if __name__ == "__main__":
  main()
