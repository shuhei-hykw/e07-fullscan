"""Grid-free seed-and-follow line finder on export hits.

Hits (x px, y px, slice; 0-based) are collapsed per CELL_PX cell over
runs of consecutive slices and converted to um. All lengths are real
um; the search tube is elliptic, W_XY_UM across in x, y and W_Z_UM in
z (v26 truth hits: sigma ~1-1.5 um in x, y; z core ~1.2 slices).

Every unused point seeds a line: of its partners SEED_MIN_UM to
SEED_MAX_UM away, the one whose direction has the most points inside
the tube within PREFILTER_UM is kept. The line grows by tube runs:
the tube points are collected, the run with gaps <= GAP_UM around the
seed is kept, the direction is refitted (PCA in the space whitened by
the tube widths) and the search widened until the run stops growing.
Lines of at least SPARSE_MIN_UM grow once more with SPARSE_GAP_UM.
The ends are cut where the log-likelihood ratio of a track rate over
the chance rate peaks, then trimmed until their last TRIM_POINTS
points span at most TRIM_UM. Proposed segments (e.g. B' polyline
pieces) can seed lines before the points do.

Chance level: lam = rho * A * L, rho the local point density
(LOCAL_UM boxes), A the tube cross-section for the line's dip and L
its length. With p = P(Poisson(lam) >= n - 2) (the two seed points are
free), the expected number of chance lines is p * n_seeds; a line is
kept when n >= MIN_POINTS and score = -log10(p * n_seeds) >= K_MIN.
Lines sharing more than SHARE_MAX of their points with a longer kept
line are dropped. Gaps over GAP_UM end a line (no bridging).

Orientation (optional): hits may carry two more columns, cos 2a and
sin 2a of the in-plane orientation a of their grain cell (rich export).
With ANG_TOL_DEG > 0 a point joins a tube only if its orientation is
within ANG_TOL_DEG of the line's x, y direction, and the chance density
is scaled by the matching fraction 2 * ANG_TOL_DEG / 180.

Weights (optional): with WEIGHTED a sixth column is a per-hit weight
(e.g. the occupied pixel count n), summed over each collapsed run. The
line count n is then replaced by W / w_mean, the summed weight over
the mean weight of all points, in the Poisson tail (continuous form,
the regularised lower incomplete gamma). Calibrate the cut on a null.
WEIGHT_POW < 1 compresses the weights (0.5: square root) and
WEIGHT_CAP > 0 clips them at that multiple of their median, so that
one big blob does not count as many grains.

Output, like B' stage 1: one fitted segment (2 x 3, px / slice) per
line, split at the worst point while the RMS tube-normalised residual
exceeds SPLIT_RMS and both halves are at least SPLIT_MIN_UM long.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import uniform_filter
from scipy.spatial import cKDTree
from scipy.special import gammainc
from scipy.stats import poisson

CELL_PX = 6.0
RUN_GAP_SLICES = 1.5
SEED_POINTS = 2
N_TESTS = 2              # all points and heavy points
MAX_GROW = 40
TRACK_OVER_CHANCE = 3.0   # floor of the track rate in the end cut


@dataclass(frozen=True)
class Config:
  um: tuple = (0.507, 0.507, 4.0)
  w_xy_um: float = 2.0
  w_z_um: float = 6.0
  seed_min_um: float = 4.0
  seed_max_um: float = 10.0
  prefilter_um: float = 20.0
  gap_um: float = 10.0
  sparse_gap_um: float = 20.0
  sparse_min_um: float = 40.0
  trim_points: int = 3
  trim_um: float = 20.0
  max_len_um: float = 800.0
  local_um: float = 30.0
  min_points: int = 4
  use_heavy: bool = False   # heavy-point test (no gain on v26 yet)
  heavy_run: int = 3
  min_heavy_points: int = 3
  k_min: float = -1.0
  share_max: float = 0.7
  split_rms: float = 0.6
  split_min_um: float = 40.0
  ang_tol_deg: float = 0.0  # 0: ignore orientation columns
  weighted: bool = False    # score by the summed column-6 weight
  weight_pow: float = 1.0
  weight_cap: float = 0.0   # x median weight; 0: no cap


def collapse(x, with_group=False):
  """Merge consecutive-slice runs within one cell into their mean (of
  every column); with_group also returns input row -> collapsed point."""
  cx = np.round(x[:, 0] / CELL_PX).astype(np.int64)
  cy = np.round(x[:, 1] / CELL_PX).astype(np.int64)
  o = np.lexsort((x[:, 2], cy, cx))
  cx, cy, x = cx[o], cy[o], x[o]
  new = np.r_[True, (cx[1:] != cx[:-1]) | (cy[1:] != cy[:-1]) |
              (np.diff(x[:, 2]) > RUN_GAP_SLICES)]
  g = np.cumsum(new) - 1
  n = np.bincount(g)
  grp = np.empty(len(g), np.int64)
  grp[o] = g
  out = np.stack([np.bincount(g, x[:, k]) / n
                  for k in range(x.shape[1])], 1)
  return (out, n, grp) if with_group else (out, n)


def local_density(p, box):
  """Points per um^3 around each point (3 x 3 x 3 boxes of side box)."""
  lo = p.min(axis=0)
  idx = ((p - lo) / box).astype(int)
  shape = idx.max(axis=0) + 1
  cnt = np.zeros(shape)
  np.add.at(cnt, tuple(idx.T), 1.0)
  num = uniform_filter(cnt, 3, mode="constant")
  den = uniform_filter(np.ones(shape), 3, mode="constant")
  zext = min(box, np.ptp(p[:, 2]) + 1.0)     # stack depth bounds z
  return (num / den)[tuple(idx.T)] / (box * box * zext)


def _fit(q, w=None):
  """Centroid and unit direction; PCA in the space whitened by w (the
  per-axis position error), so the noisy z does not tilt the line."""
  m = q.mean(axis=0)
  if len(q) < 2:
    return m, None
  s = np.ones(3) if w is None else w[0] / np.asarray(w, float)
  _, _, vt = np.linalg.svd((q - m) * s, full_matrices=False)
  v = vt[0] / s
  return m, v / np.linalg.norm(v)


class Finder:
  def __init__(self, hits, cfg: Config = Config()):
    self.cfg = cfg
    self.um = np.asarray(cfg.um, float)
    self.w = np.array([cfg.w_xy_um, cfg.w_xy_um, cfg.w_z_um])
    p, run, self.group = collapse(np.asarray(hits, float), True)
    self.ang = None
    if cfg.ang_tol_deg > 0 and p.shape[1] >= 5:
      self.ang = 0.5 * np.arctan2(p[:, 4], p[:, 3]) % np.pi
    self.wt = None
    if cfg.weighted and p.shape[1] >= 6:
      wt = (p[:, 5] * run) ** cfg.weight_pow
      if cfg.weight_cap > 0:
        wt = np.minimum(wt, cfg.weight_cap * np.median(wt))
      self.wt = wt / max(wt.mean(), 1e-9)
    p = p[:, :3]
    self.p = p * self.um
    self.heavy = run >= cfg.heavy_run
    self.tree = cKDTree(self.p)
    self.rho = local_density(self.p, cfg.local_um)
    if self.ang is not None:
      self.rho = self.rho * 2.0 * cfg.ang_tol_deg / 180.0
    # density of heavy points, mapped onto every point
    rh = np.zeros(len(self.p))
    if self.heavy.any():
      tree_h = cKDTree(self.p[self.heavy])
      d, k = tree_h.query(self.p)
      rh = local_density(self.p[self.heavy], cfg.local_um)[k]
    self.rho_h = np.maximum(rh, 1e-9)

  def _perp(self, d, u):
    """Tube-normalised distance of offsets d (k x 3) from the axis u."""
    t = d @ u
    return np.linalg.norm((d - t[:, None] * u) / self.w, axis=1), t

  def _agree(self, idx, u):
    """Points idx whose orientation matches the x, y direction of u."""
    if self.ang is None:
      return np.ones(len(idx), bool)
    a = np.arctan2(u[1], u[0]) % np.pi
    da = np.abs(self.ang[idx] - a) % np.pi
    return np.minimum(da, np.pi - da) <= np.radians(self.cfg.ang_tol_deg)

  def _area(self, u):
    """Tube cross-section perpendicular to u (um^2)."""
    cosd = np.linalg.norm(u[:2])
    return np.pi * self.cfg.w_xy_um * np.hypot(self.cfg.w_z_um * cosd,
                                               self.cfg.w_xy_um *
                                               u[2])

  def _grow(self, i, u, gap, m=None, half=None):
    """Tube run through point i: collect tube points, keep the run with
    gaps <= gap around i, refit, and widen the search until stable."""
    c = self.cfg
    m = self.p[i] if m is None else m
    half = c.prefilter_um if half is None else half
    run = None
    for _ in range(MAX_GROW):
      cand = np.asarray(self.tree.query_ball_point(m, half + c.w_z_um),
                        int)
      r, t = self._perp(self.p[cand] - m, u)
      ok = (r <= 1.0) & self._agree(cand, u)
      cand, t = cand[ok], t[ok]
      if not len(cand):
        return []
      t0 = (self.p[i] - m) @ u
      o = np.argsort(t)
      cand, t = cand[o], t[o]
      k = int(np.searchsorted(t, t0))
      k = min(max(k, 0), len(t) - 1)
      big = np.diff(t) > gap
      lo = k - np.argmax(np.r_[big[:k][::-1], True]) if k else 0
      hi = k + np.argmax(np.r_[big[k:], True])
      new = cand[lo:hi + 1]
      if len(new) < SEED_POINTS:
        return list(new)
      m2, v = _fit(self.p[new], self.w)
      u = v if v @ u > 0 else -v
      grew = run is None or len(new) > len(run)
      run, m = new, m2
      span = np.ptp((self.p[run] - m) @ u)
      touching = span / 2 + gap >= half
      if not (grew and touching) or span > c.max_len_um:
        break
      half = span / 2 + c.prefilter_um
    order = np.argsort((self.p[run] - m) @ u)
    return [int(run[k]) for k in order]

  def _endcut(self, chain):
    """Keep the run of chain (ordered) that maximises the log-likelihood
    ratio of a track rate over the chance rate rho * A per um."""
    c = self.cfg
    if len(chain) < c.min_heavy_points:
      return chain
    q = self.p[chain]
    m, v = _fit(q, self.w)
    t = (q - m) @ v
    rb = max(self.rho[chain].mean() * self._area(v), 1e-6)
    mid = t[len(t) // 4:max(len(t) * 3 // 4, len(t) // 4 + 2)]
    rt = max((len(mid) - 1) / max(np.ptp(mid), 1e-6), TRACK_OVER_CHANCE * rb)
    s = np.log(rt / rb) * np.arange(len(t)) - (rt - rb) * t
    a = np.minimum.accumulate(s)
    ia = np.array([int(np.argmin(s[:k + 1])) for k in range(len(s))])
    b = int(np.argmax(s - a))
    return chain[ia[b]:b + 1]

  def _trim(self, chain):
    """Drop sparse ends: last TRIM_POINTS must span <= TRIM_UM."""
    c = self.cfg
    k = c.trim_points
    while len(chain) > k and np.linalg.norm(
        self.p[chain[k - 1]] - self.p[chain[0]]) > c.trim_um:
      chain = chain[1:]
    while len(chain) > k and np.linalg.norm(
        self.p[chain[-k]] - self.p[chain[-1]]) > c.trim_um:
      chain = chain[:-1]
    return chain

  def _seed(self, i, used):
    c = self.cfg
    nb = np.asarray(self.tree.query_ball_point(self.p[i], c.prefilter_um),
                    int)
    d = self.p[nb] - self.p[i]
    r = np.linalg.norm(d, axis=1)
    part = np.nonzero((r >= c.seed_min_um) & (r <= c.seed_max_um) &
                      ~used[nb])[0]
    if not len(part):
      return None
    best, bc = None, 0
    for j in part:
      u = d[j] / r[j]
      rr, _ = self._perp(d, u)
      n = int(((rr <= 1.0) & self._agree(nb, u)).sum())
      if n > bc:
        best, bc = (int(nb[j]), u), n
    if bc < c.min_points:
      return None
    return best

  def _score(self, chain, n_seeds):
    q = self.p[chain]
    m, v = _fit(q, self.w)
    t = (q - m) @ v
    area_len = self._area(v) * np.ptp(t)
    lam = max(self.rho[chain].mean() * area_len, 1e-9)
    if self.wt is None:
      p = poisson.sf(len(chain) - SEED_POINTS - 1, lam)
    else:
      k = self.wt[chain].sum() - SEED_POINTS
      p = gammainc(k, lam) if k > 0 else 1.0
    # the same with heavy points only (long z runs); two tests
    n_h = int(self.heavy[chain].sum())
    lam_h = max(self.rho_h[chain].mean() * area_len, 1e-9)
    p_h = poisson.sf(n_h - SEED_POINTS - 1, lam_h) if n_h else 1.0
    if self.cfg.use_heavy:
      p = N_TESTS * min(p, p_h)
    return -np.log10(max(p * n_seeds, 1e-300)), v, m

  def _big_enough(self, chain):
    c = self.cfg
    return len(chain) >= c.min_points or (
      c.use_heavy and len(chain) >= c.min_heavy_points and
      self.heavy[chain].sum() >= c.min_heavy_points)

  def _proposed(self, proposals):
    """(seed point, direction) per proposed segment (2 x 3, px / slice):
    the point nearest the segment's midpoint inside its tube."""
    out = []
    for e in proposals:
      a, b = np.asarray(e, float) * self.um
      u = b - a
      n = np.linalg.norm(u)
      if n <= 0:
        continue
      u = u / n
      mid = (a + b) / 2
      cand = np.asarray(self.tree.query_ball_point(
        mid, n / 2 + self.cfg.w_z_um), int)
      if not len(cand):
        continue
      r, t = self._perp(self.p[cand] - mid, u)
      ok = (r <= 1.0) & (np.abs(t) <= n / 2)
      if ok.any():
        k = np.nonzero(ok)[0][np.argmin(np.abs(t[ok]))]
        out.append((int(cand[k]), u))
    return out

  def lines(self, proposals=()):
    """[(point indices ordered along the line, score)]. Proposed
    segments (e.g. B' polyline pieces) are followed first, then every
    unused point seeds its own line."""
    c = self.cfg
    used = np.zeros(len(self.p), bool)
    n_seeds = len(self.p)
    out = []
    seeds = [(i, u) for i, u in self._proposed(proposals)]
    seeds += [(int(i), None) for i in np.argsort(-self.rho)]
    for i, u in seeds:
      if u is None:
        if used[i]:
          continue
        s = self._seed(i, used)
        used[i] = True
        if s is None:
          continue
        _, u = s
      chain = self._grow(i, u, c.gap_um)
      if self._big_enough(chain):
        q = self.p[chain]
        m, v = _fit(q, self.w)
        span = np.ptp((q - m) @ v)
        if span >= c.sparse_min_um:
          chain = self._grow(i, v if v @ u > 0 else -v, c.sparse_gap_um,
                             m, span / 2 + c.prefilter_um)
      chain = self._trim(self._endcut(chain))
      if not self._big_enough(chain):
        continue
      sc, _, _ = self._score(chain, n_seeds)
      if sc >= c.k_min:
        out.append((chain, sc))
        used[chain] = True
    return self._dedupe(out)

  def _dedupe(self, lines):
    c = self.cfg
    owner = np.zeros(len(self.p), bool)
    keep = []
    for chain, sc in sorted(lines, key=lambda a: -len(a[0])):
      if owner[chain].mean() > c.share_max:
        continue
      keep.append((chain, sc))
      owner[chain] = True
    return keep

  def _pieces(self, chain):
    """Straight pieces (end points, point indices) of an ordered chain,
    split at the worst point."""
    c = self.cfg
    chain = np.asarray(chain)
    q = self.p[chain]
    m, v = _fit(q, self.w)
    r, t = self._perp(q - m, v)
    length = np.ptp(t)
    if np.sqrt((r ** 2).mean()) > c.split_rms and \
        length >= 2 * c.split_min_um:
      along = t - t.min()
      ok = (along >= c.split_min_um) & (along <= length - c.split_min_um)
      if ok.any():
        k = int(np.argmax(np.where(ok, r, -1)))
        return self._pieces(chain[:k + 1]) + self._pieces(chain[k:])
    return [(np.stack([m + t.min() * v, m + t.max() * v]), chain)]

  def segments(self, proposals=(), detail=False):
    """(segments (2, 3, M) in px / slice, line score per segment).
    detail=True adds a dict: line id per segment and, per segment, the
    input rows of its points (members, flat, split at offsets)."""
    segs, scores, line, members = [], [], [], []
    for li, (chain, sc) in enumerate(self.lines(proposals)):
      for e, idx in self._pieces(chain):
        segs.append(e / self.um)
        scores.append(sc)
        line.append(li)
        members.append(idx)
    if not segs:
      out = np.zeros((2, 3, 0)), np.zeros(0)
    else:
      out = np.stack(segs, axis=2), np.array(scores)
    if not detail:
      return out
    inv = np.argsort(self.group, kind="stable")
    start = np.searchsorted(self.group[inv], np.arange(len(self.p)))
    stop = np.r_[start[1:], len(inv)]
    rows = [np.concatenate([inv[start[i]:stop[i]] for i in idx])
            if len(idx) else np.zeros(0, np.int64) for idx in members]
    n = np.array([len(r) for r in rows], np.int64)
    flat = np.concatenate(rows) if rows else np.zeros(0, np.int64)
    return out + (dict(line=np.array(line, np.int64),
                       n_points=np.array([len(i) for i in members]),
                       members=flat, offsets=np.r_[0, np.cumsum(n)]),)
