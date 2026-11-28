"""Are the sim capture prongs in the B' polylines at all? (Fable round 5
check before giving up on polyline topology.)

For each embedded two-view event with the capture in view:
  * truth-prong recovery: each charged capture prong with range >=
    MIN_RANGE_UM is sampled every STEP_UM up to MAX_UM from the vertex;
    a prong is "found" when >= COVER_FRAC of its samples lie within
    TOL_UM of a polyline point, and "ends at vertex" when one such
    polyline has an end within R_END_UM of the vertex. The real twin
    (same positions, background-only polylines) gives the chance level.
  * paired twin features: topo_features.event_features at the truth
    vertex, embedded vs real twin, per-feature AUC with a bootstrap
    over events.

  python scripts/prong_recovery.py
  # -> results/sim_eval/prong_recovery.txt
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from sklearn.metrics import roc_auc_score

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
import topo_features as tf  # noqa: E402
from module.reader import load_spng  # noqa: E402

IMAGES = REPO.parent / "e07-g4-hypernuclei/data/images"
SETS = [f"twoview_v26_nagara30_{s}" for s in ("A", "B")]
OUT = tf.SIM / "prong_recovery.txt"
MIN_RANGE_UM = 3.0
STEP_UM = 1.0
MAX_UM = 30.0
TOL_UM = 3.0
COVER_FRAC = 0.5
R_END_UM = tf.R_END_UM
N_BOOT = 2000
SEED = 20261129


def truth_um(poly, z_mm):
  p = np.asarray(poly, float)
  z = np.interp(p[:, 2], np.arange(len(z_mm)), z_mm) * tf.UM_PER_MM
  return np.c_[p[:, :2] * tf.PX_UM, z]


def resample(p):
  seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
  s = np.r_[0, np.cumsum(seg)]
  t = np.arange(0, min(s[-1], MAX_UM) + 1e-9, STEP_UM)
  return np.c_[[np.interp(t, s, p[:, i]) for i in range(3)]].T


def prong_status(polys, vtx, prongs):
  """(found, ends_at_vertex) per prong."""
  if not polys:
    return [(False, False)] * len(prongs)
  allp = np.vstack(polys)
  own = np.repeat(np.arange(len(polys)), [len(p) for p in polys])
  tree = cKDTree(allp)
  end_ok = np.array([min(np.linalg.norm(p[0] - vtx),
                         np.linalg.norm(p[-1] - vtx)) <= R_END_UM
                     for p in polys])
  out = []
  for pr in prongs:
    d, i = tree.query(resample(pr))
    hit = d <= TOL_UM
    found = hit.mean() >= COVER_FRAC
    out.append((found, bool(found and end_ok[np.unique(own[i[hit]])].any())))
  return out


def main():
  rows, feats = [], {"emb": [], "real": []}
  for s in SETS:
    for ev in sorted((IMAGES / s).glob("ev*")):
      t = json.loads((ev / "truth.json").read_text())
      cap = [v for v in t["vertices"] if v["type"] == "capture"][0]
      if not cap["in_view"]:
        continue
      z_mm = load_spng(ev / "image.json").z_positions()
      vtx = truth_um([[cap["col"], cap["row"], cap["slice"]]], z_mm)[0]
      prongs = [truth_um(tr["polyline"], z_mm) for tr in t["tracks"]
                if tr["vertex_start"] == cap["index"] and tr["charge"]
                and tr["range_um"] >= MIN_RANGE_UM]
      for kind, sub in (("emb", s), ("real", s + "_real")):
        polys = tf.polylines(tf.POLYS / sub / f"{ev.name}.npz")
        st = prong_status(polys, vtx, prongs)
        rows.append((kind, s, ev.name, len(prongs),
                     sum(f for f, _ in st), sum(e for _, e in st)))
        feats[kind].append(
          tf.event_features(polys, vtx[None]).iloc[0].to_numpy())
  lines = [f"sets {', '.join(SETS)}; prongs: charged, range >= "
           f"{MIN_RANGE_UM:g} um, sampled to {MAX_UM:g} um; found = >= "
           f"{COVER_FRAC:.0%} of samples within {TOL_UM:g} um of a "
           f"polyline; at-vertex = a found polyline ends within "
           f"{R_END_UM:g} um"]
  for kind in ("emb", "real"):
    r = [x for x in rows if x[0] == kind]
    n = sum(x[3] for x in r)
    f = sum(x[4] for x in r)
    e = sum(x[5] for x in r)
    ge2 = np.mean([x[5] >= 2 for x in r])
    lines.append(f"  {kind:4s} {len(r)} events, {n} prongs: found "
                 f"{f / n:.2f}, ends at vertex {e / n:.2f}; events with "
                 f">= 2 prongs ending at vertex {ge2:.2f}")
  fe, fr = np.array(feats["emb"]), np.array(feats["real"])
  rng = np.random.default_rng(SEED)
  boot = rng.integers(0, len(fe), size=(N_BOOT, len(fe)))
  lines.append("\npaired features at the truth vertex, embedded vs real "
               "twin: mean emb / real, AUC [95 % bootstrap]")
  for j, c in enumerate(tf.COLS):
    a, b = np.nan_to_num(fe[:, j], nan=-1), np.nan_to_num(fr[:, j], nan=-1)
    y = np.r_[np.ones(len(a)), np.zeros(len(b))]
    auc = roc_auc_score(y, np.r_[a, b])
    bs = [roc_auc_score(y, np.r_[a[k], b[k]]) for k in boot[:200]]
    lo, hi = np.percentile(bs, (2.5, 97.5))
    lines.append(f"  {c:14s} {np.nanmean(fe[:, j]):7.2f} / "
                 f"{np.nanmean(fr[:, j]):7.2f}  AUC {auc:.2f} "
                 f"[{lo:.2f}, {hi:.2f}]")
  print("\n".join(lines))
  OUT.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
  main()
