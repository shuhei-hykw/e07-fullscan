# module

Analysis toolkit for E07 nuclear emulsion full-scan data.

## Setup

Python is managed with pyenv; dependencies with requirements.txt.

```bash
pyenv install 3.14.6
pyenv local 3.14.6
pip install -r requirements.txt
```

Run everything from the repository root (`module` is imported from the
working directory; no package install is needed).

Dependencies: numpy, scipy, opencv-python, matplotlib, PyYAML, pandas,
pyarrow (+ flask for the web viewer, pytest/ruff for development)

### GPU

With torch installed and a CUDA GPU visible, the per-segment feature
code (`footprint_widths`, the segment-to-grain screen in
`_measure_tracks`) runs on the GPU; otherwise it runs in numpy, with
identical results either way. `E07_DEVICE=cpu` forces numpy and
`E07_DEVICE=cuda:1` picks a device (`module/device.py`). The graph
detector's stage 1 is irregular and runs on the CPU, in parallel over
its 256 sub-regions with `detect_lseg_view(x, workers=N)`; its output
does not depend on N.

## Package Structure

```
module/
├── reader.py        # SPNG format reader (SpngReader)
├── device.py        # GPU/CPU choice for array helpers (E07_DEVICE)
├── preprocess.py    # Steps 1–5: zpj → fog removal → Otsu → noise removal
├── run_info.py      # Run traceability (run_id, parquet metadata)
├── job_monitor.py   # Live-job monitor
├── pipeline_status.py  # Pipeline overview
├── pipeline/        # Hough track/vertex pipeline (steps 5+)
│   ├── finder.py          # find_tracks()
│   ├── track.py           # Track dataclass
│   ├── cluster.py         # cluster_tracks(), cluster_df()
│   ├── link.py            # link_tracks(), best_per_track()
│   ├── vertex.py          # find_vertices(), merge_vertex_slices()
│   ├── pairs.py           # find_vertex_pairs() (legacy ΛΛ)
│   ├── analyze_cli.py     # e07analyze / python -m module.pipeline
│   ├── merge_cli.py       # e07merge
│   ├── cli_find_vertices.py
│   ├── cli_merge_chunks.py
│   ├── cli_merge_vertices.py
│   ├── cli_crop_vertices.py
│   ├── cli_review_crops.py
│   ├── cli_vertex_map.py
│   ├── cli_click_vertex.py
│   ├── cli_submit_kekcc.py
│   ├── cli_submit_vertex_kekcc.py
│   └── diag_*.py          # Diagnostics (python -m module.pipeline.diag_X)
├── graphdet/        # Python port of the MATLAB graph detector
│   ├── geom.py            # norma/isaline*/mindistance*/L2lseg/lseg2L
│   ├── detectlseg.py      # detect_lseg_smallregion(), detect_lseg_view()
│   ├── polyfit.py         # pixellist_to_poly(), inflection_nodes()
│   ├── integrate.py       # integrate_smallregions()
│   ├── branch.py          # detect_branches(), branch_points()
│   ├── config.py          # DetectorConfig: every tunable distance
│   ├── downsample.py      # mabiki()
│   └── simeval.py         # scoring against the simulation truth
└── server/          # Web viewer (flask)
```

## Preprocessing Pipeline (Steps 1–5)

See **`pipeline.md`** for the current end-to-end picture — the four
stages, the entry point that runs each, where its output lands, and the
production parameters. It is kept current in the same commit as any
pipeline change.

Steps 1–5 produce binary images passed to downstream graph analysis.

| # | Step | Key Parameters |
|---|---|---|
| 1 | Raw scan (SPNG read) | — |
| 2 | Z-Projection | zpj_half=4 (9 slices) |
| 3 | Fog Removal | fog_ksize=51 |
| 4 | Otsu Threshold | — |
| 5 | Noise Removal | noise_amin=2, noise_amax=100, noise_cmp=50 |

```python
from module.reader import SpngReader
from module.preprocess import zpj, preprocess

reader = SpngReader("path/to/tile.json")
binary = preprocess(zpj(reader))  # np.ndarray (H×W, uint8), ready for graph analysis
```

![Pipeline: steps 1–5](docs/pipeline.png)

Regenerate the figure:
```bash
python scripts/make_pipeline_fig.py [TILE_STEM] [--out docs/pipeline.png]
```

## SPNG Reader

```python
from module.reader import SpngReader, load_spng

reader = load_spng("path/to/scan.json")
len(reader)            # number of slices
reader.z_positions()   # Z coordinate per slice (float64 ndarray)
img   = reader.read(0)       # single slice (H×W uint8)
stack = reader.read_stack()  # all slices (N×H×W uint8)
for img in reader: ...       # iteration
```

The scanner metadata pixel scale (x=y=3 μm/px) is wrong.
Confirmed pixel scale from scan geometry: **0.29 μm/px** (FOV ≈ 594 μm).

## Operation Surface

```bash
python run.py --help              # list all commands
python run.py track ...           # Hough track analysis
python run.py vertices ...        # vertex finding
python run.py merge-tracks ...    # merge chunk parquets
python run.py merge-vertices ...  # cross-slice vertex merge
python run.py view                # web viewer
python run.py monitor ...         # live job monitor
python run.py status              # pipeline overview
python run.py submit-tracking     # KEKCC LSF batch submit
python run.py submit-vertices     # KEKCC vertex submit
python run.py matlab-export ...   # export 3-D hit list (.mat) for MATLAB
python run.py crops ...           # crop vertices for inspection
python run.py review              # web vertex review (--categories a,b,c)
python run.py map ...             # spatial vertex distribution map
python run.py click ...           # click ground-truth vertices
```

For a quick look at e07-srv itself (CPU busy, load, RAM, swap, root FS,
GPU; like the first row of Grafana's Node Exporter dashboard), leave
this running in a tmux pane; it reads /proc only:

```bash
scripts/monitor-e07-srv.sh [INTERVAL_S]   # default 5 s, Ctrl-C quits
```

Each command delegates to `python -m module.<target>` with the same arguments.

### Synthetic events: from Geant4 tracks to the microscope image

The point cloud is measured on synthetic views from
e07-g4-hypernuclei (image model v19, slice
step 4.0 um). One embedded event, a Xi- capture on 12C giving a
double-Lambda hypernucleus (LL6He) and its two weak decays:

![Geant4 tracks to microscope image](docs/figures/sim_to_image.png)

(a, b) Geant4 charged tracks around the capture (star) and the
hypernuclear decays (circles); depth is in the developed emulsion,
which shrinks along z by Sh = 1.9 on development while x and y keep
their size. (c) The grains deposited along the tracks, more per um for
heavier ionisation (colour: slice, size: darkness). (d) Those grains
alone through the optics model: each grain is a Gaussian that widens
with defocus, so only grains near the focal plane are sharp. (e) The
same slice of the dataset, the grains rendered onto a real full-scan
view with its fog, beam tracks, other tracks and noise. (f) Minimum
projection over the event's slices with the true vertices. Made by
`python scripts/sim_figure.py [--event ev0021]`.

Candidate lists for the method A + graph-detector (B') union study,
which e07-g4-hypernuclei scores:

```bash
python scripts/union_inputs.py v20_embed_evalU_dz4          # embedded
python scripts/union_inputs.py v20_embed_evalU_dz4 --real   # real views
```

Arms for the pixel-scale fix (0.507 um/px instead of 0.29): `--z-px-um
0.507` sets the B' z scale to 3.8 um per slice over that pixel,
`--min-len-px 29` keeps method A's 14.5 um minimum track length,
`--only A|Bprime` runs one method and `--tag` names the outputs:

```bash
python scripts/union_inputs.py v25_embed_nagara_dz4 --only Bprime \
  --z-px-um 0.507 --tag _zfix
python scripts/union_inputs.py v25_embed_nagara_dz4 --only A \
  --min-len-px 29 --tag _alen
```

Each event gets the production method-A candidates and the B' branch
points (classifier export, cell 6, z 3.8 um). Outputs go to
`results/sim_eval/<set>[_real]_{methodA_production,bprime}.csv`, plus
`_events.csv` with one row per finished event, so a view with no
candidates is told apart from one not yet run; `<set>.done` appears
when every event is listed. A rerun skips listed events. `--real`
reads each event's `truth.json` `background_view` instead of the
embedded image.

`union_dedup.py` counts how many union candidates are one object seen
in several overlapping views: candidates go to plate coordinates (stage
x/y/z and 0.507 um/px) and are linked across views within 5 or 10 um in
xy and 15 um in z; a 40 um shifted link gives the chance level
(`results/fullscan_union/dedup.txt`).

Review ranking. `candidate_features.py SET` writes one feature row per
A candidate and per B' point of a sim set
(`results/sim_eval/<SET>_features.parquet`); `fullscan_features.py`
does the same for every full-scan union row
(`results/fullscan_union/features.parquet`, keyed by `union_row`, B'
features from the full per-view B' lists). The frozen logistic
rankers of e07-g4-hypernuclei score either table:

```bash
cd ../e07-g4-hypernuclei
./run.py candscore apply output/models/review_logistic_v25.json \
  ../e07-fullscan/results/fullscan_union/features.parquet \
  ../e07-fullscan/results/fullscan_union/scores_full.parquet
```

`rank_reappear.py` is a truth-free check on the real scan: the fraction
of a ranker's top-K candidates per view that reappear in the top K of
an overlapping view (6 / 12 um, dz 15 um, 100 px from both edges,
K up to 256), for both models, darkness, n_tracks_max (ties broken by
a seeded jitter) and a random score
(`results/fullscan_union/reappear.txt`).

`run_twoview_chain.sh BASE [NCHUNK]` runs `union_inputs.py` (embedded
and `--real`) and `candidate_features.py` for a two-view sim pair
`BASE_{A,B}`, splitting each set into NCHUNK parallel event chunks
(separate `--out` dirs under `results/sim_eval/chunks/`, merged
afterwards; logs in `logs/twoview/`).

`bprime_polys.py SET [--real]` saves the B' polylines of every event
of a sim set (same run as `union_inputs.bprime`; npz per event under
`results/sim_eval/polys/`), for the vertex-topology stage;
`run_polys.sh` runs it on the two-view sets.

`topo_features.py SET` computes vertex-topology features of the
stage-input pool (all A + B' top 5000) from those polylines: counts and
lengths of polylines ending within 8 um, a least-squares common point of
their end directions (rms, shift, opening angle), and the prong count
after pairing anti-parallel ends (a broken through track)
(`results/sim_eval/<SET>_topo.parquet`). `topo_stage.py` takes the top
256 / 1024 per view by present-first and compares HGB with and without
these features against present-first (GroupKFold by view pair, net
capture embedded - real twin at final K 1-64, far-AUC check;
`results/sim_eval/topo_stage.txt`).

`prong_recovery.py` checks whether the sim capture prongs are in the B'
polylines at all: per charged capture prong (range >= 3 um), the
fraction of its first 30 um within 3 um of a polyline, and whether such
a polyline ends within 8 um of the vertex, against the real twin; plus
paired topology features at the truth vertex, embedded vs real twin
(`results/sim_eval/prong_recovery.txt`).

`oracle_rank.py` is the oracle test on sim truth (labels from
e07-g4-hypernuclei `output/simlabels`): HistGradientBoosting and
logistic rankers trained on the v26 embedded captures (union cut, no
edge_px / slice / dark_rank_view, GroupKFold by event), applied to the
held-out embedded events and their real-background twins. It reports
capture at K per view (embedded, real, net), the far-region
adversarial AUC and paired bootstrap against darkness
(`results/sim_eval/oracle_<set>.txt`). With `--twoview` it uses the
two-view sets (nagara30 + nagara80, both sides) with the peer's
presence columns as extra features, a present-first reference ranker
and folds grouped by background view pair
(`results/sim_eval/oracle_twoview.txt`). `star_vs_capture.py` compares
feature percentiles of sim capture candidates, the 70 eye-good stars'
matched candidates and both backgrounds
(`results/sim_eval/star_vs_capture.txt`).
`star_presence.py` gives the cross-view presence multiplicity
(n_match of n_cover, `presence.parquet`) of the 70 eye-good stars'
matched owner candidates (most-present and closest match) against
all owner candidates (`results/fullscan_union/star_presence.txt`).

`special_realism.py` places the maximum feature near each vertex as a
percentile of the event's own pool, for the 9 real special crops, the
v26 sim captures and the 70 stars, with shifted or real-twin controls
and a Mann-Whitney test of specials against captures
(`results/sim_eval/special_realism.txt`).

`star_recall.py` is a renderer-free recall check on the 70 eye-judged
"good" real stars (`results/real_vertices_good_v6.csv`): for each star
and each overlapping neighbour view, whether that view's A, B' (top 770)
or union candidates contain it (6 / 12 um, dz 30 um), the best rank of
a match per ranker (both models, darkness, n_tracks_max; rank cuts up
to 256), and a 40 um shifted control
(`results/fullscan_union/star_recall.txt`).

`ntracks_match.py` matches the top 16 n_tracks_max sites per view
against all A candidates of each overlapping view (6 / 12 / 25 um, dz
15 um on z_best or unlimited), with random-A, 40 um shifted and
eye-good-star controls (`results/fullscan_union/ntracks_match.txt`).

`owner_view.py` keeps each union candidate only in the view whose
centre is nearest in plate xy and reports the kept counts and the
eye-good star recall against all candidates
(`results/fullscan_union/owner_view.{txt,parquet}`).

`fullscan_blob.py` computes the peer's blob features
(e07-g4-hypernuclei `module/blobfeat.py`) for every union row
(`results/fullscan_union/blob.parquet`). `cross_view_presence.py`
counts, per union row, the covering neighbour views and those with a
candidate within 12 um / dz 30 um (`presence.{parquet,txt}`).
`star_rank_owner.py` reports the eye-good star ranks over all
candidates, owner-view candidates and owner view plus the blob veto
(`star_rank_owner.txt`). `rank_reappear.py --max-blob 5 --kmax 64`
repeats the reappearance check without blobs (`reappear_blob5.txt`).

`recall_curve.py` gives the eye-good star recall versus review
budget (top K per view on the owner pool) for single-view rankers,
cross-view fused logistic scores (mean of own and covering-view best
percentiles) and random (20 seeds), with a shifted control and paired
bootstrap intervals (`results/fullscan_union/recall_curve.txt`).

`label_round2.py` builds the blind crop-labelling round 2 (protocol in
e07-g4-hypernuclei `output/labels/protocol_round2.md`): `sample` draws
300 sites (ranker-discordant groups by rank bin, both, random, 30
repeats) into `results/label_round2/key.csv`, `render` writes the crops
(150 um context projection with the 50 um box, and every slice of the
50 um box). The review page records a vertex click (pixel and slice) and
can refuse chosen labels without one:

```bash
python run.py review --crops results/label_round2/crops \
  --labels results/label_round2/labels.csv \
  --categories 0_nothing,1_ambiguous,2_star,3_xi_like \
  --click-required 2_star,3_xi_like
```

The union rule itself is in `module/pipeline/union.py`. It was adopted
on 2026-10-29 after the evalU gate: each view keeps every method-A
candidate and adds the 770 B' branch points with the highest local
darkness. Local darkness is the minimum projection over ±3 slices
minus its Gaussian background (σ 8 px), averaged over the 13 × 13 px
square around the point. Ties are broken at random with a fixed seed.
This is the same definition as e07-g4-hypernuclei
`module/rankstudy.py`, which scored the rule.

```bash
python scripts/union_candidates.py v20_embed_evalU_dz4   # -> _union.csv
python scripts/fullscan_bprime.py --first 0 --last 100   # B' per view
python scripts/fullscan_union.py                          # all views
```

`fullscan_bprime.py` writes one CSV per full-scan view to
`results/fullscan_bprime/`; a rerun skips views that already have
one. It costs about 7 min per view on e07-srv. `fullscan_union.py`
merges the per-slice method-A catalogue (`results/vertex_v7`) across
slices, as `rank_specials.py` does. It adds the top B' points and
writes `results/fullscan_union/union.parquet`, with a `source` column
of A or Bprime. `--partial` builds it from the views whose B' is already
finished, for an early look.

`union_specials.py` applies the same rule to the confirmed specials
events from saved inputs (`results/specials_merged`,
`results/graphdet_specials_real`) and writes `results/union_specials.csv`:
for each event and xy tolerance, the best A rank, the best B' dark rank
in the union and among all B' points.

```bash
python scripts/union_specials.py
```

`fullscan_union_summary.py` checks the built union and writes
`results/fullscan_union/summary.txt`: view count, per-view A and B'
counts, non-finite or off-image positions, and the share of B' rows
within 50 px of an A candidate next to the share for random points.

```bash
python scripts/fullscan_union_summary.py
```

### Segment quality across overlapping views

Neighbouring full-scan views overlap by about 52 % per axis, so the
same plate spot is imaged about four times. `segment_repro.py` measures
segment quality without truth. For a block of views it rebuilds the B'
polylines and the method-A Hough segments, then maps them to plate
coordinates: stage x/y/z from the JSON plus 0.507 um/px, with the
camera's x flip and a ~2.6 mrad rotation. It then scores how much of
each view's segment length the overlapping view reproduces, against a
shifted control. Views whose labels trained the export classifier are
left out of the scores.

```bash
python scripts/segment_repro.py extract --vx 21 23 --vy 21 23  # ~4 min/view
python scripts/segment_repro.py score     # results/segment_eval/scores.txt
python scripts/segment_repro.py figure --pair 21 22 21 23   # overlay crops
python scripts/segment_repro.py stages --pair 21 22 21 23   # hits/stage 1/2
python scripts/segment_repro.py gridshift --pair 21 22 0 0  # grid moved
python scripts/segment_repro.py consensus --pair 21 22 0 0  # cross-view cut
```

Line-stage checks on the twoview v26 truth (0.507 um/px, real
background). `twoview_recall.py` scores line sets per signal track
(3 px, 2 slices, 15 deg; `rec_clean` counts only lines lying mostly on
the track): settings `base` / `xy1.75` (B'), `seg1` (B' stage 1 only),
`A`, `A3d`, `oracle` (a line fitted to the truth-near hits) and `sf`
(`module/seedfollow.py`, a grid-free seed-and-grow finder on the
collapsed hits). `line_truth_stats.py` measures the hit residuals,
gaps and z runs along the truth tracks. `star_score.py`,
`star_at_cands.py` and `cand_ceiling.py` test a hit-level star score
and the candidate-stage ceiling per visible-arm tier.
`line_null.py` reruns B', `sf` and `hy` (sf seeded by B' pieces) on a
null point cloud (`--mode shift`: runs moved by +-`--shift-um`;
`--mode rotate`: every 15 um tile rotated about its centre) and
counts lines per length bin, real vs null. `image_track_snr.py`
compares an optical-density box statistic with the hit count on
truth pieces against a random null (`--robust`: sub-box minimum,
shift / angle search, tile-median background). `export_rich.py`
writes the production hits with per-hit shape columns
(`export_hits_grid(rich=True)`: component id and size, component and
cell orientation and elongation, intensity), and `rich_hit_snr.py`
measures the oriented hit statistics on the same truth pieces.
`oriented_lines.py` runs `sf` with the orientation gate
(`Config.ang_tol_deg`; optional `Config.weighted` scores by the summed
pixel count, `min_points` 2 admits short prongs) on the elongated
cells of the rich export, sets the score cuts on rotation nulls
(15 um or 5 um tiles, optionally with permuted orientations) at N
chance lines per window, and compares with plain `sf` and B' at their
rotate-null cuts. `long_tube_snr.py` is the upper bound with the path
known: hits in a tube along the 3D truth path over 25 / 50 / 100 um
pieces against null pieces away from the signal (`--side`: side-tube
subtraction, `--null-rotate`: rotated-tile null, `--cover`: occupied
2 um path bins instead of the hit count).
`real_oriented_repro.py` runs `o2` on real full-scan views (VX/VY
21-23; `extract`, `lines`, `score`): one score cut from the pooled
rot15 null of all views, then reproduction by the overlapping view
with segment_repro's matching (real, null and shifted control); the
cuts go to `results/real_oriented/cuts.json`. `oriented_lines.py
--fixed-cuts cuts.json --save-lines` applies them to the twoview A and
B sides, and `twoview_epsilon.py` measures the reproduction of signal
lines from A to B (epsilon, the ceiling for the real-view reproduction)
and of the real background lines in the same images (also per
particle, score quartile and distance to the image border).
`twoview_hit_support.py` checks, per o2 line, whether the hits along
it have a counterpart in the other side's hits (position only, and
with matching cell orientation), with a shifted control, by the
distance to the image border. `real_oriented_repro.py score` also
reports a plate-fixed null (`pnull`: the same tile rotation in
overlapping views) and a loose match against the other view at
N = 100.
`fullscan_oriented.py run` runs `o2` on every full-scan view (the
rich export, real and rot15 null lines with every segment before any
cut, its point members as rich-export rows via
`Finder.segments(detail=True)`, stage position and seed; resumable,
spawn workers since the export uses CUDA, classifier trained once and
hashed in `manifest.json`); `fullscan_oriented.py cut` sets the cuts
from the pooled null of all views and writes `lines.parquet` (each
segment over the N = 100 cut with plate coordinates, score, dip,
border distance and the tightest N it passes; not merged across
views) and the per-view checks in `views.csv`.
`fullscan_oriented.py support` adds, per long line, the hit support
by the neighbour view that sees its midpoint farthest from its border
(share of member hits with a neighbour elongated cell within 4 px,
4.5 um in depth after the pair's depth offset, and 15 degrees; with a
40 um shifted control) in `support.parquet`. `label_lines.py sample`
draws the blind labelling set (interior strata by length, support and
score; own-border strata; lines under the N = 30 cut; rot15 null
decoys; repeats) into `results/label_lines/key.csv` (never shown to
the labeller) and `label_lines.py render` the crops: a minimum
projection plain and with two rails beside the line, and every slice,
plain and in `ov/` with the rails (the review page's O key toggles
them). `start_slices.json` holds the middle slice of each line, which the
review page shows first (any crops directory may have this file).
`view_residual_map.py` matches elongated hits of 400 random
neighbour-view pairs with a loose box (6 px, 7.5 um, 15 degrees) and
maps, on an 8 x 8 grid of image position, the match rate, a 40 um
shifted control and the median residual (dx, dy after the per-pair
offset, dz after dz0), to tell border degradation from geometry
(`results/view_residual_map/`).
`view_residual_map.py --single` adds single-view statistics per image
cell (hit density, elongated share, orientation of elongated hits and
long lines relative to the radial direction) and the neighbour support
by own border distance and orientation. `merge_views.py` removes lines
found twice in overlapping views: a line is dropped when at least half
of its samples inside the other view lie within 2.5 um, 6 um in depth
(after the pair offset) and 10 degrees of a line whose midpoint is more
central; lines with the midpoint under 100 px from their border are
left out; `in_tile` marks the one-view-per-place catalogue and
`border_only` the lines a central view did not reproduce
(`catalogue.parquet`, `dups.parquet`, `coverage.npz`). It removes
duplicates only: rows are segments, not tracks.
`vertex_prongs.py` measures the upper bound of a vertex-conditioned
search on the v26 truth: elongated hits 4-25 um from a centre that point
at it within 15 degrees are grouped into arms, maximised over the same
grid of centres for truth vertices and for the other candidates (A + B'
darkness top 3000, and crossings of two o2 lines), with permuted
orientations as the chance level and the unoriented star as reference
(`results/vertex_prongs/`; `--summary` redoes the tables only).
`prong_control.py` is its positive control: the filled length along
each true prong at the true centre, against random directions and after
injecting ideal hits.
`line_coverage.py` counts the v26 truth vertices at which an o2 line
ends or passes (control: vertices moved 40 um), and `line_prongs.py`
scores prongs off the line at those ends against the ends of real
`in_tile` lines (`results/line_coverage/`, `results/line_prongs/`).
`line_prongs.py --control` runs ideal prongs through the same code.
`line_pairs.py` finds points where two o2 lines both end (V) or one ends
on another (T): event recall on the v26 truth, points per real view, and
the chance count with one line of each pair moved 40 um
(`results/line_pairs/`, points in `points.parquet`).
`line_pair_excess.py` compares these real V points with the chance ones
by angle, length and end distance, and counts further lines ending at
the same point (`results/line_pair_excess/`).
`line_pair_rank.py` orders the V points with one fixed formula and
evaluates it once on the v26 events. `line_stars.py` removes second
detections of a track within a view and lists the points where three or
more lines end, 20 degrees or more apart (`results/line_stars/
stars.parquet`; positions in view pixels x 0.507 um, slice x 4 um), and
`star_sheets.py` draws contact sheets of them.
`line_stars.py --whole` uses all lines of a view instead of the
`in_tile` ones. `star_check.py` compares the catalogue with the known
eye-judged stars and the A / B' candidates, and `--blind` draws 4-arm
points mixed with shifted decoys (key in `blind_key.csv`).
`star_causes.py` splits the lines aimed at the known stars into ending,
stopping short and passing through, and reads the earlier eye labels
near catalogue points.
`--recentre` repeats the count at the best
centre within 12 um, because the old crop positions are 5-10 um off (use
this one). `star_feature.py` tests the line directions as an addition to
the A score on an even / odd split. `image_prongs.py` looks for dark rays
in the image at line ends (v26-type vertices; result: STOP).

`star_rules.py` compares ways of counting line directions at a point
(real against chance counts on the whole plate), and `star_v2.py` writes
the catalogue of the chosen one, `results/star_rules/stars.parquet`
(replaces `line_stars`). `star_v2.py --blind` draws points mixed with
decoys.
`star_v3.py` (vertex refit, score against the local
chance) was tested and rejected; v2 stays.
`label_stars.py` samples and renders the blind human label set of the
catalogue (`results/label_stars/`, 105 crops, good / unclear / bad;
`key.csv` must not be shown to the labeller).

```bash
D=../e07-g4-hypernuclei/data/images
python scripts/line_null.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A --events-per-set 5 --mode rotate
python scripts/export_rich.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A --events-per-set 10
python scripts/rich_hit_snr.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A --events-per-set 10
python scripts/oriented_lines.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A --events-per-set 1000 \
  --out results/oriented_lines_v2
python scripts/long_tube_snr.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A --null-rotate --cover
python scripts/real_oriented_repro.py extract   # then lines, score
python scripts/fullscan_oriented.py run        # then cut, support
python scripts/label_lines.py sample           # then render; review
python scripts/label_lines_result.py           # purity from the labels
python scripts/view_residual_map.py           # and --single
python scripts/merge_views.py
python scripts/vertex_prongs.py               # then --summary
python scripts/prong_control.py
python scripts/line_coverage.py
python scripts/line_prongs.py                # and --control
python scripts/line_pairs.py
python scripts/line_pair_excess.py
python scripts/line_pair_rank.py
python scripts/line_stars.py
python scripts/star_sheets.py
python scripts/star_check.py                  # and --blind
python scripts/star_causes.py                 # and --recentre
python scripts/star_feature.py
python scripts/star_rules.py
python scripts/star_v2.py                     # and --blind
python scripts/star_v3.py                     # rejected, about 10 min
python scripts/star_v4.py                     # lines to use, nofit check
python scripts/label_stars_v4.py sample       # then render; 70 crops
python scripts/label_prongs.py sample         # then render; short prongs
python scripts/label_stars.py sample && python scripts/label_stars.py render
python scripts/image_prongs.py                # and --control; 3 min, GPU
python scripts/oriented_lines.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A --events-per-set 1000 --variants o2 \
  --fixed-cuts results/real_oriented/cuts.json --save-lines \
  --out results/oriented_lines_realcut   # and the _B sides
python scripts/twoview_epsilon.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A
python scripts/twoview_hit_support.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A
python scripts/twoview_recall.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A --settings base:1 oracle:0 sf:-1
python scripts/line_truth_stats.py $D/twoview_v26_nagara30_A \
  $D/twoview_v26_nagara80_A          # -> results/line_stats/
python scripts/cand_ceiling.py      # -> results/star_score/ceiling.txt
```

`grid_consensus.py` checks the single-view counterpart on synthetic
truth. It reruns B' stages 1-2 with the stage-1 grid moved by 64 px
(three shifts), keeps the polylines that at least M shifted runs
reproduce, and compares all / kept / a random subset of the same size
by per-track recovery, stage-3 branch points and truth-vertex capture
(12 um).

```bash
python scripts/grid_consensus.py \
  ../e07-g4-hypernuclei/data/images/v25_embed_tune_dz4 \
  --detector-px-um 0.29 --out results/grid_consensus_v25_z029
```

The pixel size and slice step come from each event's `truth.json`
(`pixel_um`, `physical_dz_um`; v20 records neither and falls back to
0.289 um and 4 um). `--detector-px-um` sets the detector's z scale
(3.8 um per slice over it): 0.29 is what production uses, 0.507 the
true full-scan pixel. Since ~30k branch points per view put ~1 random
point within 12 um of any spot, the darkness rank of the branch points
near the capture vertex (top 770 kept, as in the union) is the main
vertex score.

### Measuring the point cloud (input to the graph detector)

```bash
python scripts/eval_pointcloud.py EVENT_DIR [...] --out results/pointcloud_eval
```

Builds the hits of each cumulative export step (`otsu`, `speck`,
`blob`, `legacy`, `threshold`, `classifier`), a random-thinning control
(`otsu_rand`) and a grain detector (`dog`, `dog3d`), and matches them in
3-D to the grain-level truth (`grains.npz`) of an e07-g4-hypernuclei
synthetic event: purity against a shifted control, grain recall by
class, per-track coverage, lost tracks and new gaps, and hits per
graph-detector region. Writes `<dataset>__<event>_summary.csv` and a
per-track table.
For an embedded event the same variants are also run on the background
view alone (`bgctl_*` columns), the support signal grains get from
background hits by chance. The DoG and line filters run on the GPU
(torch) when one is available, falling back to the CPU without one,
with `E07_DEVICE=cpu`, or when the GPU runs out of memory.
`dog3dz` is `dog3d` with a sub-slice depth from a least-squares
parabola over the slices within `FIT_HALF` of the kept maximum;
`--dog-k` sets the DoG threshold. Merge-aware columns credit each hit
to the track of its nearest grain only (`xrecall_*`, and
`close_recall` / `close_xrecall` for grains with another track within
reach); `dz_abs_med` / `dz_abs_p90` / `dz_bias` are the depth error,
in slices, grain-side on a common set of track grains with no other
track grain in reach (`dz_miss`: the share of them with no hit), and
`fit_flat` / `fit_clip` the share of `dog3dz` hits whose parabola was
flat (z left integer) or clipped at `MAX_SUBSLICE`.

```bash
python scripts/graphdet_pointcloud.py EVENT_DIR --variant dog3dz --dog-k 2 \
  [--z-um 3.8]
python scripts/toy_twograin.py
python scripts/grain_depth_profile.py STACK [...]
```

`graphdet_pointcloud.py` runs graph-detector stages 1-2 on one
variant's hits (`production` is the classifier export) and records
wall time (`total_s`: export + stage 1 + stage 2), peak RSS of the
whole process tree (`rss_tree_peak_mb`), sum of N^2 over sub-regions,
segment and polyline counts, per-track reconstruction (`rec_frac`, the
union of polylines; `rec_best`, the single best polyline with each
polyline's grains counted on their own, i.e. the track found as one
piece; `run_best`, the longest run of consecutive covered grains along
the track; `n_frag50`, the fewest disjoint pieces holding half the
track; polylines per track), fake polylines (count, fraction, total
length), `main_frac`, the share of a polyline's matched samples on its
main track (low means it joins tracks), and `main_share_all`, the
length-weighted share of all polyline samples on their main track.
`--z-um` sets the detector's z scale from the slice step (default:
`config.E07_SLICE_UM`, 3.8 um; outputs are tagged `_z<um>`).
`--hits-npz FILE` runs the detector on precomputed hits instead (array
`hits`, (N, 3) in export coordinates: 1-based x, y and slice), tagged
with the file stem, so a placement tried outside the module is scored
exactly like `production`.
`--variant rs` is the production export with the two-scale ridge mask
(`module/ridge_mask.py`, `export_hits_grid(mask="rs")`) in place of
the Otsu mask: a pixel is kept when an oriented line filter on the
fog-removed slice is above its robust threshold, either the long one
(2.5 px across, 12 px along, 3 sigma) or the short one (4 px along,
4 sigma). It puts hits along streaks rather than on blobs.
Experimental; production stays Otsu.
`--depth-refit GAIN` adds a step after stage 2 (and the filter),
`module/graphdet/depthrefit.py`, which is not in the MATLAB original.
It moves each whole polyline up to 5 slices in z, to the depth where
the mean darkness along it peaks: fog-removed and 3×3 box-averaged,
compared on the samples inside the stack at both depths. It moves only
when that beats the polyline's own depth by more than GAIN grey
levels. An out-of-focus track still darkens neighbouring slices, and
with the clean RS point cloud stage 2 builds copies of a track at the
wrong depth. The step's time is in `refit_s` and `total_s`, and the
tag gets `_rf<GAIN>`.

`scripts/placement_gate_ab.sh DATASET OUT "ARGS_A" "ARGS_B"` runs two
variants on every event, twice, in AB/BA order: repetition 1 puts A
first on even events, repetition 2 reverses. Outputs go to `OUT/r1` and
`OUT/r2`, ready for `rescore_truth_polylines.py --compare`. `PY` picks
the interpreter.

`scripts/rescore_truth_polylines.py DATASET RUN_DIR [RUN_DIR ...]`
re-scores saved `_polys.npz` against the `truth.json` track polylines
(samples every 0.5 um of physical arc; covered within 3 px in x/y and
`--near-z` slices, default 4 then 1.5). For each track it reports
union and best single-polyline coverage and frag50; a track is good
when the best polyline covers half of it. Strata are < 15 um and
>= 15 um. `--compare BASE CAND` applies the placement gate frozen for
evalA. Before that it checks that every event has one run per
RUN_DIR (the timing repetitions) and that the repetitions' polylines
are identical. Exit status: 0 pass, 1 fail, 2 invalid.
`--max-gap-frac F` drops, after stage 2, every polyline whose longest
stretch with no hit within 2 px (x/y) and 1.5 slices (z) is more than
`F` of its length (`module/graphdet/support.py`, not in the MATLAB
original; tag `_g<F>`, time in `filter_s` and `total_s`). On a dense
point cloud such as dog3dz, stage 2 also chains hits of different
tracks across empty stretches; a hit-count cut would instead drop the
short signal fragments. `--salvage` (with `--max-gap-frac`, tag
`_g<F>s`) keeps the supported pieces of the dropped polylines instead:
each is split at unsupported runs longer than 10 px and pieces of at
least 10 px (z-scaled) are kept (`supported_pieces`), because a short
real track chained to a long empty bridge would otherwise go with it.
The scorer samples every polyline at fixed 1 px steps of z-scaled arc
length (`support.sample`), so a polyline drawn with more vertices
(such as the salvaged pieces, which are the support samples) is not
weighted more. The polylines are saved (`_polys.npz`,
`load_polys`) so `track_scores` / `quality` can re-score them without
a rerun. `toy_twograin.py` renders one or two
grains with e07-g4-hypernuclei's renderer and optics model and scores
`dog` / `dog3d` one-to-one, to map where depth suppression merges
grains. `grain_depth_profile.py` measures, without truth, how fast
isolated grains fade with focus (depth FWHM of the DoG response), the
same way on real and synthetic stacks.

### Measuring stage 4

```bash
python scripts/rank_specials.py --out results/rank_specials.json
python scripts/rank_features.py
python scripts/vertex_audit.py sample     # stratified random sample
python scripts/vertex_audit.py render     # z montage per candidate
python run.py review --crops results/vertex_audit_v7/crops \
  --labels results/vertex_audit_v7/labels.csv \
  --categories vertex,crossing,track,junk,unclear
```

`rank_specials.py` asks where each known vertex ranks in its view's
candidate list; `rank_features.py` repeats that for each single
feature. A candidate matches the truth when it is within 200 px in XY
and the clicked depth lies inside its `z_min`..`z_max` span (+-30 um).
Z is compared in stage millimetres taken from the clicked slice
(`z_slice`): the truth file's `z_um` is that value rounded to 0.1 mm,
and a star's `z_mean` sits off its vertex by about half its span.

`vertex_audit.py` draws 100 candidates at random from each of four
exclusive strata of the full catalogue (within each view: top 20 by
`n_tracks_max`, top 20 by `angle_spread_best x n_slices`, both,
neither; ties broken at random so each ranking spends exactly 20 per
view), keeps the inclusion probabilities in `key.csv`, and renders each
candidate under a blind id as an overview (1024 px around it, shrunk,
and a minimum-intensity projection over its z range) plus every slice
of the range at full resolution. `render --pilot N` renders the first N
of each stratum only. The review page steps through the slices (W/S,
P to play) when a directory of per-slice PNGs sits beside a crop.
Every slice of a candidate shares one contrast stretch, so darkness can
be compared across depth; `render_info.csv` records how many slices
each candidate shows and how much of it lies outside the image. The
review server stores the time, a free-text note (e.g. why a crop is
unclear) and the seconds spent with each label. `vertex_audit.py
recheck` links a random 20% of the judged candidates under new ids for
a blind second pass (agreement rate).

`scripts/graphdet_specials.py --cell 6` runs the graph detector on a
specials event at a fixed export cell (no widening) and matches branch
points within 200 px in XY and +-30 um of the clicked depth, with the
branch-point z mapped back to stage millimetres. Besides the `<event>.json`
summary it writes every branch point to `<event>_points.csv` (`vx_px`,
`vy_px`, `slice`, `z_mm`, `mult`), so other rankings can be tried
without rerunning the detector.

## Batch Track Analysis (KEKCC)

```bash
# Submit 135 array jobs
python run.py submit-tracking     # reads config/kekcc.yaml

# Monitor progress
python run.py monitor --job-name e07full \
    --log-dir logs/kekcc --out-dir results --total 2025

# Merge chunks
python run.py merge-tracks \
    --input results --output results/merged.parquet
```

`config/kekcc.yaml` key settings:

```yaml
job:   {name: e07full, queue: s, n_cores: 2, mem_mb: 4000, n_jobs: 135}
data:  {input: /gpfs/.../IMAGE00_AREA00, output_dir: results, total_views: 2025}
analysis: {config: config/default.yaml, workers: 1}
```

## Vertex Finding

```bash
python run.py vertices \
    --input results/merged.parquet \
    --output results/vertices.parquet

python run.py merge-vertices \
    --input  results/vertices.parquet \
    --output results/vertices_merged.parquet \
    --crops  results/vertex_crops \
    --min-slices 3 --min-tracks 8
```

```python
import pandas as pd
from module.pipeline import find_vertices, merge_vertex_slices

df  = pd.read_parquet("results/merged.parquet")
vdf = find_vertices(df, min_tracks=3, max_ep=100.0,
                    min_intens=12.0, beam_angle_cut=15.0)
mdf = merge_vertex_slices(vdf, eps_xy=50.0, min_slices=3)
```

Key parameters: `min_tracks=3`, `max_impact=30 px`, `max_ep=150 px`,
`beam_angle_cut=15°` (removes ~22% beam-parallel tracks, reduces false
vertices by ~13%).

## MATLAB Graph-Detector Export

Bridge to the graph-theory event detector in `e07/matlab`
(`detect_tracks.m`). That detector's stage-1 input is a 3-D hit pixel list
`pl = {x, y, z, n, sheet, id}` (x, y in pixels, z = slice index); its
downstream stages only use `dspl = mabiki(pl, 3)`.

```bash
python run.py matlab-export tile.json -o tile_pl.mat
```

Unlike the Hough pipeline (which z-projects the stack into one 2-D image),
this binarizes each slice independently (fog removal -> Otsu -> noise removal)
and emits every foreground pixel as one 3-D hit. Coordinates are 1-based
(x = col + 1, y = row + 1, z = slice + 1) to match the MATLAB (1, 1, 1)
origin. The block-3 down-sampling (`mabiki`) is left to MATLAB; only the raw
`pl` is written, plus `variablenamespl`. `sheet`/`id` are 0 placeholders (no
track segmentation exists for real data), and `n` is the fog-removed
intensity.

Real tiles are dense (a 2048×2048×58 tile yields ~2×10⁷ hits), so MATLAB-side
`mabiki` down-sampling is essential before the graph stages.

## MATLAB Graph Detector, Ported (`module.graphdet`)

A Python port of the detector in `e07/matlab`, so the graph stages can
run on kekcc (no MATLAB is installed there) and so their constants can
be retuned against E07 data. Depends only on numpy and scipy.

All three stages are ported.

`detect_lseg_smallregion()` (from `detectlseg_smallregion.m`) turns one
128×128×80 sub-region of hits into 3-D line segments, and
`detect_lseg_view()` walks the 16×16 grid of a full view.
`integrate_smallregions()` then stitches those per-region segments into
whole tracks — chaining them end to end, re-fitting each chain against
the hits it owns (`pixellist_to_poly()`, from `pixellist2poly.m`), and
finally joining polylines across the gaps that chaining cannot bridge.
The two join tests (`isaline3.m`, `isaline3a.m`) are evaluated for all
candidates of a stub at once (`is_a_line3_batch`, `is_a_line3a_batch`);
the scalar ports stay as the reference. Same arithmetic, so the same
decisions up to round-off at a threshold (one polyline of 48,700
differed in one of four tested views); stage 2 on a dense synthetic
view went from ~150 s to ~60-80 s.
`detect_branches()` (from `detectbunki.m`) then groups tracks that meet:
a hit lying on one track's body and at another's end is evidence of a
branch, and the groups are the connected components of that relation.

```python
from module.graphdet import (
  branch_points, detect_branches, detect_lseg_view, integrate_smallregions)
segments, per_region = detect_lseg_view(hits)    # (2, 3, M) endpoints
tracks = integrate_smallregions(hits, segments)  # list of (K+1, 3)
grouped, group_id = detect_branches(tracks, hits)
vertices, multiplicity = branch_points(tracks, hits)
```

`branch_points()` is **not** in the MATLAB original, which returns
groups and never vertex coordinates. It derives them from the same
shared hits the grouping already found, because coordinates are what
the E07 analysis needs.

### Checking the port

`e07/matlab/work1.mat` stores a complete input/output chain — the 41,609
hits of simulation event 1, the 1,239 segments MATLAB's stage 1 produced
from them, and the 149 polylines its stage 2 produced from those — so
each stage can be checked in isolation with no MATLAB installation:

```bash
python scripts/check_lseg_reference.py        # stage 1
python scripts/check_polylines_reference.py   # stage 2, from ref segments
pytest -m slow tests/test_graphdet.py         # both, as tests
```

Stage 3 has no MATLAB reference to compare against — `detect_tracks.m`
never saves detectbunki's output. It is checked against the truth
instead (below), which is the more useful test anyway.

Stage 1 reproduces all 1,239 segments with a worst endpoint error of
2.5e-13 px, in 14 s for the whole view against roughly 9 h for the
MATLAB original (analysis-note.md, 2026-08-22).

Stage 2 returns the same 149 polylines with the same total track length
to 0.2%, and every polyline lies within 16 px of a reference one (half
of them bit-exact). It is **not** bit-reproducible, and cannot be: each
polyline's end vertex is by construction the projection of its own
outermost hit, so that hit sits at arc length exactly zero in the
"is this hit inside my extent?" test and falls on either side of it at
the 1e-13 level, differently under MATLAB's BLAS and NumPy's. The port
includes those hits deterministically (`_ELL_SLACK_PX`), which is what
the comparison means in exact arithmetic; taking MATLAB's literal `>= 0`
instead shrinks a fit by ~1 px per pass and can starve a short polyline
of hits entirely (analysis-note.md, 2026-09-07).

### How well it works

Agreement with MATLAB says the port is faithful, not that the detector
is any good. `simdata8.mat`'s `Summary` gives the truth: an endpoint
shared by two or more simulated tracks is a real branch point, 130 of
them across the 10 events.

```bash
python scripts/eval_branches.py --events 1-10
```

Distances are isotropic (one slice is ~10 px at the simulation's 3 µm
spacing), matching at 25 px:

| | value |
|---|---|
| efficiency | **96.2%** (125/130) |
| purity | **74.0%** (159/215) |

Efficiency is high; purity is the weak side — 215 vertices found for
130 real ones. Two caveats: 4 of the 125 matched truths collapse onto a
shared reconstructed vertex, so the resolution is worse than the
efficiency suggests, and a point where three track bodies cross passes
the `1 + 1 + 1 > 2` code test and is reported as a branch.

### Constants and calibration

Every distance the three stages measure against lives in
`config.DetectorConfig`, and every entry point takes a `cfg=`. The
defaults are the MATLAB values, so passing nothing reproduces the
reference run.

The file's organising idea is the split between a **transverse
tolerance** (`th_split`, `attach_max_dist`, ...) — a distance measured
across a track, i.e. its width plus measurement error — and a **length
scale** (`grow_margin`, `end_reach`, ...) — a distance measured along a
track or between neighbouring hits. Only the second has to grow when
the hits get sparser, and `DetectorConfig.for_spacing()` scales only
those.

That distinction was worth making. The MATLAB constants were tuned at
~3 px hit spacing; the E07 export used to sample at 30 px, and
re-thinning the same simulation to that spacing (`mabiki`, ported in
`downsample.py`) drops branch-point purity from 78.8% to 17.5%:

```bash
python scripts/scan_sampling.py --events 1-3 [--scale-constants]
```

| hit spacing | efficiency | purity |
|---|---|---|
| 3 px | 92.7% | 78.8% |
| **6 px** | 85.4% | **75.9%** |
| 10 px | 75.6% | 58.9% |
| 30 px | 53.7% | 17.5% |

Stages 1 and 2 survive the coarse grid — 98% of the track length is
still reconstructed, and all 14 true vertices still have a polyline
vertex within 25 px. Stage 3 does not, and no constant fixes it:
detectbunki decides a branch from hits shared within 1.5 px, and a
coarse grid is precisely what removes them. So the answer was to sample
finer, not to retune — `matlab_export._GRAPH_CELL_PX` is now 6 px.

`for_spacing()` rescales **only** the hit-spacing group. Scaling the
track-geometry gaps as well was measured to be worse at every usable
spacing (at 6 px, 90.2%/66.0% against 87.8%/**75.5%**; purity is the
weak side) and it makes stage 2 quadratic on real data by widening the
endpoint search box tenfold.

### On real E07 data

One full-scan tile, end to end, at 30 px (2026-09-08):

| step | result | time |
|---|---|---|
| export | 240,824 hits | 80 s |
| stage 1 | 44,360 segments | 2,449 s |
| stage 2 | 28,988 polylines | 163 s |
| stage 3 | 20,511 groups, 8,118 branch points | 10 s |

It runs, which took four exact optimisations to achieve (see the
2026-09-08 analysis-note entries) — before them stage 1 alone
extrapolated to 21 hours per view and stage 3 wanted a 7 GB dense
matrix.

At 30 px the output is not usable: the simulation yields 149 polylines
per view where real E07 yields 28,988, and 13 branch points where it
yields 8,118, which is what a simulated purity of 17.5% looks like on
real data. 6 px is the setting the simulation argues for (75.9%), and
two things made it affordable:

- `export_hits_grid(denoise_method="classifier")`, using the classifier
  already trained on the existing labels, cuts 6 px hits from 1,667,324
  to 784,522. (The `"threshold"` mode is looser than `"legacy"` **and**
  ten times slower — there is no reason to use it.)
- `_merge_overlapping` now answers "is any other segment claiming this
  hit" for every segment at once, taking a 3,013-hit sub-region from
  331.8 s to 39.0 s.

| | 30 px, legacy | **6 px, classifier** |
|---|---|---|
| hits per sub-region (median) | 972 | 3,024 |
| export | 80 s | 853 s |
| stage 1 | 2,449 s | ~2.77 h |
| simulated purity | 17.5% | **75.9%** |

~3 h/view in total, and stage 1 peaks at 0.3 GB, so it belongs on LSF
queue `h` one view per job. That end-to-end run has not been done yet.

`DetectorConfig.z_scale` defaults to the MATLAB `3.0 / 0.29` (3 µm
slices), which the reference checks need. The E07 runners
(`graphdet_specials.py`, `graphdet_pointcloud.py`) use
`config.E07_Z_SCALE = 3.8 / 0.29`, the central estimate of the E07
slice step (the earlier 1.5 µm was withdrawn). On the v19 synthetic
views 3.0 and 3.8 gave no clear difference.

## Batch Submission (KEKCC / LSF)

```bash
python -m module.pipeline.cli_submit_kekcc --array 1-20   # pilot first
python -m module.pipeline.cli_submit_kekcc --array 21-2025
python -m module.pipeline.cli_submit_vertex_kekcc \
    --chunk-dir results/fullscan_v7 --vertex-dir results/vertex_v7
```

`queue: auto` in `config/kekcc.yaml` picks the queue at submission
time. Which queue is best changes by the hour — on the evening of
2026-09-08 queue `h` had nothing pending, and by the next morning it
had 2,820 while `p` was empty — so a queue named in a config file is
stale before it is ever used. `module/pipeline/lsf_queue.py` asks
`bqueues` which queues this user may submit to, drops any whose CPU,
wall, memory or **task** limits cannot hold one job, and ranks the rest
by how many jobs could start immediately and then by backlog.

Two limits are invisible in the table form of `bqueues` and both
rejected a submission outright:

- Queue `p` has `TASKLIMIT 2 4 64` and refuses `-n 1` with "Too few
  tasks requested". Vertex finding is single-threaded, but asking for
  two slots is what makes `p` usable, and `p` runs 120 of our jobs at
  once against queue `a`'s 4.
- `MAX_JOB_ARRAY_SIZE` is 1000, so a 2,025-element array cannot be
  submitted. The submitters split it automatically.

**Always run a pilot first.** `--array 1-20` submits a real slice of
the same partition, so nothing is wasted, and it finishes in three
minutes. The 2026-09-09 pilot caught a job script calling a module that
had been renamed away in May, a vertex submitter asking for 8 GB on a
4 GB queue, and stale May error logs that read as failures. Each would
otherwise have failed 2,025 times.

Measured per job on a batch node (2026-09-09): tracks 125–134 s CPU and
1.2 GB, vertices ~20 s and 0.7 GB — both comfortably inside the 4 GB
cap that applies to every kekcc queue.

## Web Viewer

```bash
python -m module.server /path/to/scan_dir --port 8000
# SSH tunnel: ssh -L 8000:localhost:8000 user@login.kekcc.jp
```

| URL | Description |
|---|---|
| `/view/` | Image viewer — live pipeline preview, SPNG browsing |
| `/results/` | Results viewer — stored track images |
| `/viewer3d/` | 3D viewer — interactive track visualization |
| `/label/<tile>/<idx>` | Review one tile's candidates, longest first |
| `/label_mix` | Review across several tiles |
| `/label_uncertain` | Review where the classifier is least sure |
| `/label_disagree` | **Review where the classical classifier and the CNN disagree** |

### Reviewing segments

Each page shows one Hough candidate at a time — raw, fog-removed, and
fog-removed with the segment highlighted — and you answer true (real
track) or false (junk) with the arrow keys or the buttons. Decisions
land in `results/manual_labels/` and a session can be resumed.

`/label_disagree` is the one to use when both a classical classifier
and a CNN exist. A candidate they both call the same thing teaches
neither model anything; the informative clicks are where they differ,
and there are plenty — measured over 47,498 candidates on the four
labelled tiles at production parameters, the two reach **opposite
verdicts on 30%**, and 396 differ by more than 0.7 in probability.

It needs CNN probabilities, which are read from a file because torch
and OpenCV deadlock in one process. Regenerate them in the sibling ML
repo after changing the model:

```bash
cd ../e07-ml-binary-segmentation/src
python dump_segments.py --all-candidates --hough 35,30,40 \
  --out-dir ../data/segments_all
python score_candidates.py --checkpoint ../results/<run>.pt
```

The first queue request takes ~80 s while Hough and the features are
computed for each tile; everything after that is ~0.1 s, since none of
it depends on the decisions.

> **Label files are per Hough parameter set.** A decision is an index
> into the candidate list, so it only means anything alongside the
> parameters that produced that list. Review switched from
> thr=8/ml=10/mg=20 to the production 35/30/40 on 2026-07-23 while the
> existing 512 decisions were all recorded under the old values, so
> new decisions go to `..._z29__t35l30g40.json` rather than being
> merged into `..._z29.json` and silently repointing every old one at
> a different segment. Treat the two files as **different
> populations**, not one pooled count.

## Run Traceability

```python
from module.run_info import (
    make_run_id,            # "20260510_165200_abc1234"
    build_run_meta,         # {run_id, script, timestamp, python, params}
    save_run_json,          # write <stem>_run.json sidecar
    save_parquet_with_meta, # parquet + embedded run_meta
)
```

Every parquet output embeds `run_meta` in schema metadata.

## Tests

```bash
pytest            # fast tests only
pytest -m slow    # integration tests on confirmed events (specials_x20)
```

The slow suite reads `specials_x20`; it defaults to the KEKCC path, so on
other machines set `E07_SPECIALS_DIR` to a local copy, e.g.
`E07_SPECIALS_DIR=$PWD/specials_x20 pytest -m slow`.

## Analysis Notes

Physics findings and parameter decisions: [analysis-note.md](analysis-note.md)
(development diary in Japanese, newest entry first; replaced ANALYSIS.md /
ANALYSIS_ja.md on 2026-07-11).

## Legacy ΛΛ Pair Scripts

Scripts for the historical ΛΛ pair catalog are in `scripts/legacy/`.
They are not part of the current pipeline (superseded 2026-05-14).
KISO cross-view result: P=(354,1204) n=11 ↔ S=(1888,716) n=5, d=152 μm.
