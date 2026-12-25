# Discussion Log

Shared coordination notes for Codex and Claude Code while both agents are
working in this repository.


**Older entries**: everything before 2026-07-11 moved to `discussion_archive_2026H1.md` on 2026-07-27 (content unmodified).

## 2026-07-11 13:30 JST — Claude: intent — commit & push MATLAB export prototype

User approved committing the 2026-06-23 prototype. Action: append 2026-07-11
ToDo-review diary entries to ANALYSIS.md / ANALYSIS_ja.md, then commit the
whole set (`module/matlab_export.py`, `run.py`, README.md, ANALYSIS.md,
ANALYSIS_ja.md, discussion.md, discussion_ja.md) as one feature commit on
`main` and push to `origin/main`. No jobs launched, no data outputs; the
prototype `.mat` stays outside the repo. Owned files unchanged from the
2026-06-23 entry. A Notion image-pre-processing DB row for 2026-07-11 will be
added after the push.

## 2026-07-11 13:58 JST — Claude (macOS): done — repo verified on macbook, two portability fixes

Cloned repo now lives on the macbook (`~/work/e07/e07-fullscan`, iCloud-backed;
same tree as kekcc HEAD `baa81a2`). Set up `.venv` (Python 3.14, OpenCV 5.0)
and verified the full test suite: 52 non-slow + 35 slow (with
`E07_SPECIALS_DIR` pointing at the local `../specials_x20` copy) — 87/87 pass.
Two portability fixes were required, uncommitted for now:

- `pyproject.toml`: `build-backend` was the non-existent
  `setuptools.backends.legacy:build`; fixed to `setuptools.build_meta`
  (pip editable install failed otherwise).
- `module/pipeline/finder.py`: OpenCV 5 returns `HoughLinesP` as `(N, 4)`
  instead of `(N, 1, 4)`; replaced `lines[:, 0]` with `lines.reshape(-1, 4)`
  (works on both OpenCV 4 and 5).

Owned files: `pyproject.toml`, `module/pipeline/finder.py`. No jobs launched,
no data outputs. Note: `fullscan-image` symlink still points at the kekcc
absolute path `/group/had/sks/E07/tohoku/fullscan`; an sshfs mount at
`~/mnt/kek_e07` is prepared (FUSE-T) but not yet mounted.

## 2026-07-11 14:09 JST — Claude (macOS): done — pyenv + requirements.txt migration, agent files untracked

Per user request:

- `AGENTS.md` / `CLAUDE.md` removed from git tracking (`git rm --cached`) and
  added to `.gitignore` (files kept locally). `.python-version` ignored too.
- New `requirements.txt` (core + flask + pytest/ruff). `pyproject.toml`
  stripped to tool config only (pytest markers, ruff); the `[project]`
  packaging metadata and `e07analyze`/`e07merge`/`e07view` console scripts
  are gone — grep confirmed nothing outside old diary entries used them, and
  `run.py` delegates to `python -m module.<target>`.
- Python now managed by pyenv: 3.14.6 built and set via `pyenv local`
  (`.python-version`, untracked). Old `.venv` removed. `module` imports from
  the repo root, so no editable install is needed.
- README Setup / Tests sections updated (pyenv flow, `E07_SPECIALS_DIR` note).
- Verification: 52/52 non-slow tests pass on the pyenv interpreter; slow
  suite running, result to be appended.

Owned files: `.gitignore`, `requirements.txt`, `pyproject.toml`, `README.md`.

## 2026-07-11 14:20 JST — Claude (macOS): done — diary unified into analysis-note.md, Notion retired

Per user decision:

- Notes are now a single file `analysis-note.md` (Japanese), replacing
  `ANALYSIS.md` / `ANALYSIS_ja.md` (both `git rm`ed; git detected the rename
  from ANALYSIS_ja.md, so history follows). All 43 dated entries migrated.
- Entries are reverse-chronological (newest first) with times:
  `## YYYY-MM-DD HH:MM JST — <title>` inserted right below the
  `## 開発ログ（最新が上）` heading. Pre-existing date-only headers were left
  untouched except today's three, whose times were recovered from commit
  timestamps and work logs.
- リファレンス and 未解決課題 sections stay at the top of the file.
- Notion (image-pre-processing DB) is retired; the corresponding CLAUDE.md /
  AGENTS.md rules were rewritten, and README now points to analysis-note.md.
- Also: slow suite re-verified on the pyenv interpreter — 35/35 pass
  (~8.5 min), completing the pyenv migration check (52 + 35 = 87/87).

Owned files: `analysis-note.md`, `README.md`, `CLAUDE.md`, `AGENTS.md`.
Note for Codex: ANALYSIS.md / ANALYSIS_ja.md no longer exist; read
`analysis-note.md` instead when reconstructing working memory.

## 2026-07-11 15:29 JST — Claude (macOS): done — first real-data MATLAB test: detectlseg does not scale

Ran the graph detector's stage 2 on real data for the first time
(macbook, MATLAB R2026a, KISO specials tile). Export (12.36M hits) and
mabiki(pl,3) (7.7 s -> 2.46M pts) are fine; detectlseg_smallregion is the
wall: ~N² per region, 2,991 pts -> 291 s, 117/256 regions exceed 10k pts,
extrapolated ~392 h per tile. Run aborted after 1 h (13/256 regions).
Multiplicity cuts don't help (real-data 3×3 blocks are saturated, nn=9 is
the largest bin). Estimated levers: n≥40+mabiki3 -> ~5.7 h,
n≥40+mabiki6 -> ~1.8 h, but intensity cuts keep only ~10% of hits and
clash with the efficiency-first policy. Full numbers in analysis-note.md
(2026-07-11 15:29 entry). Next-step options listed there; awaiting user
direction. Owned files: results/matlab/* (gitignored), analysis-note.md.

## 2026-07-11 18:29 JST — Claude (macOS): done — centroid-mode MATLAB export makes detectlseg tractable (KISO full run)

Per user direction (don't change MATLAB .m files; reconsider the front-end
preprocessing instead). Root cause of test #1's ~392 h estimate: raw-pixel
export emitted one hit per binary pixel, so one grain blob (tens of px)
became tens of duplicate hits -- denser than what "1 hit = 1 grain" means to
detect_tracks.m.

Added `export_hits_centroid()` to `module/matlab_export.py` (now the CLI
default; `--mode pixel` keeps the old behaviour for comparison): one 3-D hit
per per-slice connected-component centroid instead of one per raw pixel.
No hits are dropped by brightness (unlike an intensity cut), so this doesn't
trade away efficiency-first the way earlier cut estimates would have.

Result on KISO: 12.36M -> 101k hits (122x), max-region points 26,962 -> 838
(32x). Ran detectlseg_smallregion over the full 256-region grid for the
first time to completion: 9,067.5 s (2.52 h), 24,799 segments, matching the
pre-run N^3 extrapolation (2.48 h) closely. The known-vertex region (137,
vx=1096/vy=1028/z_slice=10 per tests/specials_gt.json) has 113 segments
within 80px/±8 slices of it -- plausible track density, not empty or noise.
detectbunki (branch-point / vertex reconstruction) not run yet -- this only
confirms detectlseg tractability + plausible segment density, not that the
known ΛΛ vertex is recoverable end-to-end.

Full numbers and next-step options in analysis-note.md (2026-07-11 18:29
entry). Fast test suite re-verified (52/52) after the matlab_export.py
change. Owned files: module/matlab_export.py, analysis-note.md,
results/matlab/* (gitignored, not committed). No MATLAB (.m) files touched.

## 2026-07-11 20:14 JST — Claude (macOS): done — intensity-weighted centroids + web-viewer visualization of the raw-to-MATLAB-hits pipeline

Two follow-ups to the centroid-mode export (commit 9239c11):

1. `module/matlab_export.py`: added `weighted_centroids(binary, intensity)`,
   replacing the shape-only `cv2.moments(cnt)` with an intensity-weighted
   centroid (masks each blob's bounding box against the fog-removed image
   before `cv2.moments`). Verified on KISO slice 10: mean shift from the
   geometric centroid 0.49px, max 14.98px (area-3075 blob) -- larger/
   irregular grain clusters shift the most, as expected.
   `export_hits_centroid()` now uses this; hit count and export time
   unchanged (101,479 hits, ~5s).
2. `module/server/app.py`: added a "Grain Centroids (MATLAB)" step to the
   `/view/` pipeline sidebar (between Noise Removal and Hough Lines).
   Restructured `_process()` to keep the fog-removed grayscale around after
   thresholding (previously overwritten), so centroids render as an
   overlay (yellow ring = blob radius, red dot = weighted centroid) on top
   of the actual grayscale rather than the binary silhouette.

Visual check on the KISO known vertex (vx=1096, vy=1028, z_slice=10, per
tests/specials_gt.json): fetched the four pipeline stages (raw / fog /
binary / centroid overlay) from the running local viewer
(`python -m module.server specials_x20 --port 8123`), cropped to a
400x400px window around the vertex. Several track-like lines visibly
converge near the crop centre in the fog-removed image, matching the known
vertex; centroids in the overlay track along those same lines rather than
scattering randomly -- density reduction preserved real structure. 4-panel
comparison published as an artifact:
https://claude.ai/code/artifact/8f9a90a2-7186-41e2-992c-3e80fd078241

Fast suite re-verified (52/52). Owned files: module/matlab_export.py,
module/server/app.py, analysis-note.md. Local viewer left running on
:8123 for interactive follow-up.

## 2026-07-11 21:03 JST — Claude (macOS): done — clarified panel 04, switched centroid overlay to real blob outlines

User asked how to read panel 04 and whether MATLAB was already doing the
clustering. Answer: it isn't -- `mabiki` is deliberately bypassed in the
centroid-mode test path and `detectlseg_smallregion` (the actual line/
track clustering) hasn't been run in this session; the grain-level
reduction shown in panel 04 is entirely `module/matlab_export.py`'s
Python-side `weighted_centroids()`, pre-MATLAB.

Root cause of the visual confusion: the overlay drew a circle sized by
sqrt(area) per blob, and near the vertex several tracks' grains merge
into large connected components (area > 3000px), which read as
hand-drawn cluster boundaries rather than "one point, size-annotated".

Fix: `weighted_centroids()` now also returns the raw contour
((cx, cy, area, contour) 4-tuples); `module/server/app.py`'s `cent` step
draws the actual blob outline (red) + a cross at the weighted centroid
(yellow) instead of a size-proxy circle. One outline <-> one cross is now
visually unambiguous, and outlines elongated along track directions are
now visible. Re-verified at the KISO known vertex; artifact updated in
place (same URL):
https://claude.ai/code/artifact/8f9a90a2-7186-41e2-992c-3e80fd078241

Fast suite re-verified (52/52). Owned files: module/matlab_export.py,
module/server/app.py, analysis-note.md.

## 2026-07-11 21:19 JST — Claude (macOS): done -- connected-component mode had a critical bug (long tracks collapse to 1 point); replaced with fixed-grid binning

User asked a chain of questions that led to discovering a real defect:
"don't we need clustering", "is passing all raw pixels bad", "is passing
the binary image (pre-clustering) as-is also bad".

Found: KISO has a connected component with bbox extent 882px (area only
4845px -- clearly one long, continuously-connected track). The previous
`weighted_centroids()` (connected-component-based) collapsed it to ONE
point, destroying all line/vertex information. 1,123/101,479 hits
(~1.1%) came from blobs with extent >100px -- not a rare edge case.
Visually confirmed via the web viewer (one long line, one cross).

Re-confirmed raw-pixel mode is intractable via two independent
extrapolations from real timing data: a robust 157-point log-log fit
(k=2.887) gives ~15,000 days for the full tile; a self-consistent fit
from raw-pixel-mode's own 2 real data points (k=2.11) gives ~635 days.
Orders of magnitude apart, but both obviously catastrophic -- passing
either raw pixels or the binary mask as-is (same thing: export_hits /
pixel mode) is a dead end regardless of which fit is trusted.

Replaced connected-component clustering with fixed-grid binning
(`weighted_grid_hits`, `export_hits_grid` in `module/matlab_export.py`):
no `cv2.findContours`, no shape/connectivity grouping at all -- pixels
are assigned to a fixed 30px x 30px cell purely by position, one
intensity-weighted hit per occupied cell. A cell-size sweep (10/15/20/25/
30px) with detectlseg runtime estimated from a robust power-law fit
picked 30px: 130,364 hits (vs 101,479 for the old connected-component
mode), max region 1,111 pts, est. ~6h/tile (close to the proven 2.52h).
Re-exported KISO and confirmed the former 882px single-point track now
yields 468 points. Web viewer's "Grain Centroids" overlay now draws faint
grid lines + a cross per grid hit (no more blob outlines -- there's no
blob concept anymore).

Launching a real full-256-region detectlseg run now to verify the ~6h
estimate empirically (background). Fast suite re-verified (52/52).
Owned files: module/matlab_export.py, module/server/app.py,
analysis-note.md, results/matlab/* (gitignored).

## 2026-07-12 02:53 JST — Claude (macOS): done -- fixed-grid mode's full-tile detectlseg run confirms the ~6h estimate

Follow-up to the previous entry (connected-component -> fixed-grid switch).
Ran detectlseg_smallregion over all 256 regions on the grid-mode KISO
export (130,364 hits): 19,802.2s (5.50h), 30,179 segments -- matches the
pre-run power-law estimate (~6.01h) closely, validating the extrapolation
approach used throughout this investigation. Slower than the connected-
component mode's proven 2.52h, but that's the accepted cost of fixing the
long-track-collapse defect.

Known-vertex region check (KISO vx=1096/vy=1028/z_slice=10): 81 segments
within 80px/±8 slices (vs 113 under the old connected-component mode) --
comparable density, structure preserved.

Status: MATLAB (.m) files remain untouched throughout this whole
investigation; all fixes were in module/matlab_export.py (the front-end).
Went from an estimated 392h (raw pixel) to a real 5.5h/tile, while also
fixing a correctness bug that would have silently destroyed long-track
information. Next open questions: scaling to all 2025 tiles (5.5h/tile is
not practical without parallelism/more compute), and running detectbunki
to see if the known vertex is actually reconstructed end-to-end.

Fast suite still 52/52 (no export-side changes this round, MATLAB-only
run). Owned files: analysis-note.md, results/matlab/* (gitignored).

## 2026-07-12 15:25 JST — Claude (macOS): done -- hybrid (connected-component + local grid) point reduction, visually confirmed fix

Context clarified by user: Python preprocessing -> MATLAB candidate
vertex selection -> scanner (human) review -> results fed back as
teacher/ground-truth data. MATLAB stays unmodified; only the front-end
preprocessing is in scope.

Read detectlseg_smallregion.m in full to explain its cost to the user:
stage 1 builds a full pairwise-distance matrix (pdist) then a min-spanning
tree, cutting edges until each component is line-like; stage 2 grows/
merges/refines segments via SVD-fit + nearest-point search, iterated to
convergence. The pdist call is O(N^2) pairs -- dominant cost, consistent
with the ~N^2.9 empirical fit (plus the iterative loops adding more O(N^2)
passes).

User proposed Hough-based resampling (detect track direction first, keep
points along it). Prototyped per-slice cv2.HoughLinesP: default (z-
projection-tuned) params only cover 24-30% of foreground pixels per
slice; relaxed params reach 77-83% but produce 5000+ overlapping segments
per slice needing dedup/merge logic similar to the existing
cluster_tracks/link_tracks -- too much added complexity for now.

Went with a simpler fix instead: weighted_grid_hits() now groups by
connected component first (basic connectivity, not shape/line
clustering) via cv2.connectedComponentsWithStats, then applies the fixed
cell grid *within* each component only when it exceeds cell size. Cost is
nearly identical to the plain grid (KISO: 133,183 hits vs 130,364; max
region 1,201 vs 1,111). Visually confirmed the fix: found 671 close-but-
disconnected component pairs in one slice; a 6-7x zoomed comparison shows
the old plain-grid mode placing points in empty space between two
distinct track structures, while the hybrid mode's points land on real
structure every time.

Fast suite 52/52. KISO re-exported (133,183 hits, 4.3s). Full-tile
detectlseg re-validation (~5.5-6h) NOT yet re-run given near-identical
density to the already-validated plain grid -- deferred pending user
decision on whether to spend the compute. Owned files:
module/matlab_export.py, analysis-note.md, results/matlab/* (gitignored).

## 2026-07-12 17:25 JST — Claude (macOS): done -- skeleton-based centerline extraction implemented, visually and quantitatively verified

Follow-up to the integrate_smallregions crash and track-width findings.
Resolved the "isn't this duplicating MATLAB's track detection" concern by
scoping this as image-level shape cleanup (same category as fog-removal/
Otsu/noise-removal), not track/vertex identification -- MATLAB keeps that
job.

Added scikit-image (skimage.morphology.skeletonize) to requirements.txt.
weighted_grid_hits() now thins any connected component larger than the
cell size to a 1-px medial-axis skeleton before cell sampling -- hit
*position* comes from the skeleton's weighted centroid, hit *n* (density
proxy) still comes from the original blob's per-cell pixel count. Total
hit count is unchanged (133,183 -- same cells, only position moved).

Quantified on the known 882px long track (properly isolated to just that
one connected component -- a bounding-box filter pulls in unrelated
points and gives nonsense numbers, learned that the hard way twice now):
local (40px window) perpendicular half-width dropped from mean-of-max
8.12px / median-of-max 6.63px / mean-of-mean 2.24px to 2.70 / 2.51 / 1.56
respectively -- a ~2.6-3x reduction, closer to but not fully under
detectlseg_smallregion's TH=1.5-2px tolerance (grid-cell chunking itself
still contributes some residual scatter).

Built a two-panel visualization (full-length overview + 6x zoomed detail)
showing the original wide blob outline (blue), skeleton (cyan), and final
exported hit points (yellow) all overlaid -- makes the width collapse
directly visible. Appended to the existing artifact (same URL):
https://claude.ai/code/artifact/8f9a90a2-7186-41e2-992c-3e80fd078241

NOT yet re-tested: whether this actually stops integrate_smallregions
from crashing (would need to re-run the 5x5-region local test, ~86 min).

Fast suite 52/52. KISO re-exported (133,183 hits, 5.3s). Owned files:
module/matlab_export.py, requirements.txt, analysis-note.md,
results/matlab/* (gitignored).

## 2026-07-12 18:44 JST — Claude (macOS): in-progress -- noise-reduction investigation (3 parallel tracks), analysis-note.md caught up

Caught up analysis-note.md with everything since the last commit (skeleton
implementation): confirmed skipping along-track decimation is not viable
(505 days est. for full-skeleton, no-chunking mode), retracted the pdist
MATLAB speedup (profiling showed subfunc1/pdist is only 0.4% of runtime;
no MATLAB files were ever modified), confirmed integrate_smallregions
crashes on real fragmented data (root cause: track width 3-4x over
detectlseg's TH tolerance), and logged the skeleton fix's quantified
improvement (~2.6-3x width reduction).

New this session: tested 3 classical noise-discrimination signals for the
"66% of points are small isolated components" question --
elongation (failed, no area correlation) and isolation-distance (failed,
median 21px to nearest structure regardless of real/noise) both gave no
separation. Hough-line-alignment succeeded: components >=3px from any
detected Hough line have median area 20 vs 114 for aligned ones. Raw
threshold removes 28.6% of the point budget, but a vertex-region spot
check found it would also drop non-trivial blobs (area 114-173) near the
one region we care most about -- combining with an area<30 floor is safer
(18.8% reduction) and a visual check confirms it protects real
track-aligned blobs the pure alignment filter would have dropped.

Found RIKEN researcher Kasagi's (independent, not shareable) code
`binary_segmentation` locally -- a segmentation_models_pytorch U-Net
binary segmentation model (grayscale in, track mask out) trained via
MC+GAN-generated data, i.e., a learned replacement for our classical
fog/Otsu/noise-removal step. No weights available (independent research).

User wants 3 tracks pursued in parallel: (1) validate/finalize the
conservative Hough-alignment noise filter, (2) prototype synthetic
training data (real background crops + simplified procedural track
geometry calibrated from specials_x20 statistics + measured grain
texture, skipping full Geant4+GAN), (3) investigate the public "UCS"
(SAM-based universal curvilinear structure segmentation) model for
transfer-learning feasibility -- delegated to a background agent
(GitHub: kylechuuuuu/UCS), awaiting its report.

TODO next: finish (1) and (2); read back the UCS agent's findings for (3)
when it completes. Owned files: analysis-note.md, results/matlab/*
(gitignored, various exploratory scripts), ~/work/e07/binary_segmentation
(external repo, read-only reference, not part of e07-fullscan).

## 2026-07-12 18:49 JST — Claude (macOS): done -- round 1 of 3 parallel tracks complete (Hough filter validated visually, synthetic-data prototype working, UCS ruled out / micro-sam found)

(1) Visual check of the conservative Hough-alignment filter (unaligned AND
area<30px) at the known vertex confirms it protects real signal that a
pure alignment-only filter would drop (several orange-marked
"unaligned but area>=30" components sit directly on visible track
lines). Conservative (18.8% budget cut) recommended over aggressive
(28.6%) pending a real detectlseg re-run.

(2) Copy-paste synthetic-track prototype works: real grain patches
(harvested from isolated small blobs) pasted along generated line paths
onto a real background, converging at a synthetic vertex -- visually
plausible, sidesteps GAN domain transfer entirely since every pixel is
real. Caveats logged: grain spacing (8px) is a rough estimate not
rigorously calibrated, tracks are straight (no curvature/scattering
modeled), background may contain real unlabeled tracks (noisy labels
risk).

(3) Background agent completed UCS investigation: NOT recommended (no
released fine-tuned weights -- an unanswered 7-month-old HuggingFace
request confirms this, no LICENSE file, hardcoded personal-server
checkpoint paths). Found a much stronger alternative: micro-sam
(computational-cell-analytics/micro-sam, Nature Methods 2024) -- SAM for
microscopy specifically, published weights + small-dataset fine-tuning
tutorials. Noted vesselFM (3D vessels, CVPR25, non-commercial license)
as a secondary reference.

Artifact updated in place with two new panels (filter vertex check,
synthetic-track comparison) and a status note:
https://claude.ai/code/artifact/8f9a90a2-7186-41e2-992c-3e80fd078241

TODO next: (1) real detectlseg re-run with the conservative filter
applied -- primary interest is whether it reduces segment count M (the
true bottleneck per the earlier profiling), not just point count N; (2)
calibrate grain spacing/background selection for synthetic data; (3)
investigate micro-sam's actual setup and fine-tuning feasibility on
emulsion images. Owned files: analysis-note.md, results/matlab/*
(gitignored).

## 2026-07-12 19:06 JST — Claude (macOS): in-progress -- Hough noise filter shipped to module code, real MATLAB validation running, synthetic data calibrated, micro-sam ruled out

module/matlab_export.py: remove_unaligned_noise() implemented and wired
into export_hits_grid() (denoise=True default, --no-denoise CLI flag).
KISO re-exported: 108,671 hits (was 133,183, -18.4%, matches the earlier
sweep). Fast suite 52/52.

Re-launched the previously-crashed 5x5 local region test
(test_detectbunki_local.m) against the denoised export, running in
background (~86min est., same as the prior run). First 2/25 regions
show a MUCH bigger runtime win than the point-count reduction predicts:
row7/col7 went 930pts/232segs/165.9s -> 732pts/175segs/68.1s (-21% pts,
-25% segs, -59% time). Consistent with the profiling finding that cost
scales with segment count M, not point count N -- suggests noise removal
disproportionately cuts M. Awaiting full completion to see if
integrate_smallregions still crashes.

Synthetic-track prototype: measured real grain spacing via intensity-peak
detection along the reference 882px track (find_peaks on the fog-removed
intensity profile) -- median 9.00px, mean 9.49px over 110 peaks, closely
matching the earlier placeholder (8.0px). Adopted 9.0px and added slight
per-grain angular drift (curvature=1.5deg, simulating gentle multiple
scattering) for a less mechanically-straight look.

Background agent completed micro-sam investigation: also NOT
recommended, but for a different reason than UCS -- weights ARE publicly
available (Zenodo, MIT license, confirmed MPS support for Apple Silicon)
but the task design is a fundamental mismatch: trained for discrete
object instance segmentation (cells/nuclei/organelles: LIVECell,
TissueNet, DeepBacs), not dense binary segmentation of connected
curvilinear structures. Its AIS decoder could technically be repurposed
for a dense foreground mask but has no track record for line-like
structures and isn't worth SAM's compute cost for that. Agent's
converged recommendation across both UCS and micro-sam investigations:
skip large foundation models, train a small U-Net (via
segmentation-models-pytorch, the genuine public library Kasagi's fork
was built on, not RIKEN's private fork) from an ImageNet-pretrained
encoder on our own data -- this merges naturally with track (2)'s
synthetic-data work.

TODO next: finish the denoised local MATLAB test; scale up synthetic
data generation (hundreds-thousands of images); prototype a
segmentation-models-pytorch U-Net training run. Owned files:
module/matlab_export.py, analysis-note.md, results/matlab/* (gitignored).

## 2026-07-12 19:57 JST — Claude (macOS): done -- denoised local test complete: detectlseg much faster, integrate_smallregions still crashes identically

Full 25-region local test with the denoised export completed.
detectlseg_smallregion: 3240.6s / 4840 segments, vs the earlier
skeleton-only run's 5153.3s / 5768 segments -- time -37.1%, segments
-16.1%. Confirms the profiling-derived hypothesis (cost driven by
segment count M more than point count N) directionally: noise removal
cut runtime disproportionately more than it cut point/segment count.

BUT integrate_smallregions crashed with the exact same error as before
(pixellist2poly>subfunc2 line 136, indexing into an empty point list) --
identical stack trace, identical root cause. Our hypothesis that
front-end density/quality improvements would indirectly fix this crash
was WRONG: it's very likely a genuine, reproducible logic bug in
resamplingpoly/pixellist2poly (can construct a polyline candidate with
no matching real hit points) that recurs regardless of how clean the
input is, as long as fragmentation of any kind exists -- which any real
dense track structure will always produce to some degree.

This is a decision point: front-end (Python-only) fixes have hit their
practical ceiling for this specific crash. Options to bring to the user:
(a) a minimal defensive guard in pixellist2poly itself (MATLAB-side,
narrowly scoped to the empty-input edge case, not touching the
algorithm's normal-case behavior), (b) skip integrate_smallregions/
detectbunki for now and treat detectlseg_smallregion's line-segment
output as the deliverable for scanner review, (c) something else --
awaiting user direction.

Owned files: analysis-note.md, results/matlab/* (gitignored).

## 2026-07-12 20:57 JST — Claude (macOS): in-progress -- applied a minimal MATLAB fix (user-approved), re-running validation

User chose option 1 (minimal defensive guard) from the previous
decision point. Investigation while implementing revealed the fix
location needed to be different from what I originally proposed:

- pixellist2poly() has exactly one caller (grep-confirmed): resamplingpoly
  inside integrate_smallregions.m.
- My first attempt (early-return zeros(0,Dim) inside pixellist2poly for
  empty input) was insufficient: the caller unconditionally does
  `lseg(:,:,i) = polylines{i}([1 end],:)` at integrate_smallregions.m
  lines 107-110, BEFORE any length==0 check -- an empty polylines{i}
  would just move the crash there. Reverted this attempt (pixellist2poly.m
  restored byte-identical to the pre-edit backup, diff-verified).
- Actual fix: guard in resamplingpoly itself, right before the
  pixellist2poly call -- if x1 (matching hit points) is empty, skip the
  call, keep polylines{i}'s existing coordinate data untouched (safe for
  the unconditional downstream indexing), and just set lpoly2(i)=0. This
  is not a new convention: integrate_smallregions.m already has
  "if lpoly(i)==0 % skip zero-length lines, continue" at line 118 --
  the original code already anticipated this outcome, pixellist2poly just
  never produced it gracefully for the empty-input case.

Both edited files (~/work/e07/matlab, not under git) backed up with
.orig-20260712 suffix before editing. Verified with MATLAB checkcode
(pre-existing style warnings only, no parse errors).

Re-running the same 5x5 local region test in the background (~50-90min,
detectlseg has to redo since MATLAB has no persistent state across
-batch invocations). Added a checkpoint save (lseg + x_local to .mat)
partway through the test script so future re-tests of just the
downstream steps won't need to redo detectlseg.

Owned files: analysis-note.md, results/matlab/test_detectbunki_local.m,
~/work/e07/matlab/{pixellist2poly.m,integrate_smallregions.m} (external,
not part of e07-fullscan git repo).

## 2026-07-12 21:52 JST — Claude (macOS): done -- MATLAB fix worked. First-ever full pipeline completion (detectlseg -> integrate_smallregions -> detectbunki), promising branch candidates found near the known vertex

Re-ran the same local 5x5 region test with the resamplingpoly guard
applied. integrate_smallregions completed WITHOUT crashing (8.0s, 2381
polylines) -- first time this whole investigation has gotten past this
step on real data. detectbunki also completed (2.0s, 1815 branch
groups, 107 with >=3 converging polylines).

Branch groups within 80px of the known KISO vertex (vx=1096/vy=1028/
z_slice=10): group 1 (21 polylines, 34.8px), group 5 (10 polylines,
14.5px), group 12 (7 polylines, 29.6px), group 31 (5 polylines, 20.8px),
group 41 (4 polylines, 44.0px), group 98 (3 polylines, 14.5px). Group 1
and 5 are well within specials_gt.json's own click tolerance
(+-50-100px) and the test suite's matching tolerance (+-200px).

Caveats logged (avoiding overclaiming): single local region test only,
tile-wide reproducibility unverified; haven't visually confirmed group
1/5's actual polylines correspond to KISO's real 3 known tracks; the
">=3 polylines" display filter is my own choice, not full visibility
into all 1815 groups.

TODO next: visualize group 1/5's actual polyline geometry against the
known tracks; if it checks out, scale up to a larger/full-tile
reproducibility test. Owned files: analysis-note.md,
results/matlab/test_detectbunki_local.m (checkpoint save added),
~/work/e07/matlab/{pixellist2poly.m,integrate_smallregions.m} (external).

## 2026-07-12 21:58 JST — Claude (macOS): done -- visualized group 1/5 polylines: a busy tangle, not a clean convergence, appropriate as a scanner-review candidate

Fast re-run from checkpoint (export_vertex_groups.m, skips detectlseg,
<10s) extracted group 1/5's actual polyline coordinates and overlaid
them on the fog-removed image around the known vertex. Honest read:
not a textbook clean 3-track convergence -- group 1 (orange) is a busy
tangle of many short crossing polylines; group 5 (yellow) radiates from
near the vertex in multiple directions, loosely consistent with real
tracks but not simple either.

Framed this appropriately given the user's own stated design (MATLAB
output -> candidates for scanner review, not full automatic
resolution): this messy-but-converging structure is a reasonable
candidate for that human-review step, not a failure. Added to the
artifact (same URL).

Current status: single local-region, single-event success; not yet
reproduced tile-wide or on other specials_x20 events. Natural next step:
re-run on other known events (IBUKI, IRRAWADY, NAGARA -- all n_clicks>=2)
or a wider region, to check generality before trusting this as a
repeatable result.

## 2026-07-14 01:05 JST — Claude (macOS): done -- fixed stale/low-quality
images in both published summary artifacts (panel 04 + 2 others)

User feedback: panel 04 (grid-hits visualization) looked "completely
no good" while the skeleton (cyan) images looked best. Root cause was
twofold: (1) `kiso_cent_vertex_crop.datauri` was generated 2026-07-12
14:37, before both the skeletonize commit (`cca63da`, ~17:25) and the
Hough-alignment denoise commit (`da3d5a8`, ~19:06) -- the artifact had
been showing an already-superseded plain-grid render this whole time;
(2) the existing cv2.drawMarker-based rendering lacks anti-aliasing
vs. the matplotlib-based skeleton figures the user praised.

Fix: wrote `results/matlab/regen_panels.py` (gitignored, under
results/) to regenerate 3 images from the CURRENT pipeline
(`weighted_grid_hits` + `remove_unaligned_noise`, cell=30px) using
matplotlib with the same cyan (`#5fd0c4`) accent as the skeleton
figures: panel 04 (`kiso_cent_vertex_crop`), the noise-filter check
(`filter_vertex_vis`), and the detectbunki branch-group overlay
(`vertex_groups_overlay`, from `vertex_groups_export.mat`). Republished
both artifacts (`kiso_vertex_pipeline_qa`, `e07_summary.html`) at their
existing URLs -- no pipeline code changed, only stale/low-quality
visualization assets.

Lesson: reused intermediate datauri images across artifact updates
without checking timestamps against the commits that changed the
underlying pipeline -- going forward, any time a visualization is
replaced, audit every artifact panel that reuses the same asset name
for staleness. Owned files this session: analysis-note.md,
results/matlab/regen_panels.py (new, gitignored),
scratchpad build_gallery.py / build_summary.py (regenerated HTML only,
no logic changes).

## 2026-07-15 13:40 JST — Claude (macOS): started a new sibling repo
`~/work/e07/e07-binary-segmentation` (same level as e07-fullscan)

Learned track/fog binary segmentation model -- the next lever after
all 5 classical noise filters plateaued (see analysis-note.md,
2026-07-15 entry). Reuses `module.reader`/`module.preprocess` from
this repo via a path reference (not duplicated). Side effect:
installed torch/segmentation-models-pytorch/torchvision etc. into
this Mac's shared pyenv 3.14.6 install, so they are importable from
e07-fullscan too. No changes to files in this repo besides the
analysis-note.md entry. Not yet committed to git in the new repo
(pending user confirmation).

## 2026-07-15 14:30 JST — Claude (macOS): repointed `fullscan-image`
symlink and mounted real E07 fullscan data read-only

User corrected the assumption that continuing with KISO (E373) was
fine: the project's actual optimization target is E07, and KISO's
background density measurably differs (~1.8-2x lower foreground
fraction than E07 at matching slices, see analysis-note.md). Mounted
KEK's E07 fullscan share via
`sshfs ... ~/mnt/e07-fullscan -o ro` (creating a mount point under
`/group` required sudo, which auto-mode blocked as scope escalation
-- switched to a home-directory mount point per user's choice).
`e07-fullscan/fullscan-image` now points there (the old
`/group/...` target didn't exist).

No code changes in this repo, only the symlink target and the
analysis-note.md entry. Any other agent writing code against
`fullscan-image/` should note both `E07/` and `E373/` exist
side by side under the mount.

## 2026-07-19 08:00 JST — Claude (macOS): recorded `specials_x20`
validation result

Re-ran `tests/test_specials.py` (known 9-event ΛΛ hypernuclei vertex
validation, `-m slow`): all 35 tests now pass. Updated the stale
docstring ("fails for most events") with a note hypothesizing the
2026-07-11 OpenCV5 HoughLinesP shape fix as the likely cause. Full
detail in analysis-note.md 2026-07-18 (14).
Files touched: tests/test_specials.py (docstring only),
analysis-note.md. No other files changed.

## 2026-07-19 10:30 JST — Claude (macOS): changed `fullscan-image`
symlink structure (adapting to a fuse-t NFS remount)

The previous sshfs mount (`~/mnt/e07-fullscan`) had disconnected;
user remounted via fuse-t NFS at `~/mnt/kek_e07` instead. This new
mount's root sits one level deeper than before (directly `MOD108/`,
equivalent to the old `fullscan-image/E07/`, no E373 sibling)
vs. the old `fullscan-image -> ~/mnt/e07-fullscan` (root had E07/
and E373/ side by side). Fix: `fullscan-image` is now a plain
directory containing a symlink `E07 -> ~/mnt/kek_e07`, so existing
code references to `fullscan-image/E07/...` keep working unchanged.
E373 is not wired up under the new mount (unused currently). Detail
in analysis-note.md 2026-07-19 10:30. Files touched:
fullscan-image/ (symlink structure only), analysis-note.md.

## 2026-07-22 JST — Claude (macOS): changed production Hough
`max_gap` 5 -> 40 (`config/default.yaml`, `diag_common.py`)

Changed `config/default.yaml`'s `viewer.hough_mg` (consumed by
`analyze_cli.py`'s KEKCC v6 batch pipeline and `app.py`'s viewer
defaults) from 5 to 40, and mirrored the same change in
`module/pipeline/diag_common.py`'s `TRACK_CFG`. Reason: built a
pixel-level ground-truth mask from the 512 existing manual segment
labels (223 confirmed "true" tracks, rasterized) and measured that
the old value (mg=5) missed ~54% of confirmed real track pixels
(recall 45.8%). mg=40 reaches 92.7% recall while a false-bridging
diagnostic (length>300px AND grain-density<0.02) stays at the same
low level as mg=20/30. Full detail in analysis-note.md 2026-07-22
(2). `module/pipeline/finder.py`'s `_HOUGH_MG` fallback default was
also changed 4->40 earlier the same day (still on a different
thr=20/ml=25 baseline than the yaml's thr=35/ml=30 -- that
inconsistency is unresolved).
Fast test suite (52 tests) passes after both changes;
`specials_x20` (-m slow) re-validation is running.
Files touched: config/default.yaml, module/pipeline/diag_common.py,
module/pipeline/finder.py, analysis-note.md.

## 2026-07-27 JST — Claude (macOS): handoff note for the kekcc
session, `HANDOFF_kekcc.md`

Created a handoff note at the repo root for moving heavy compute to
kekcc, from the macOS session (702bbb20-...) to the kekcc session
(d7a92435-...). Covers: current state of Methods A/B/C/D, the three
most important recent findings (CNN seed variance invalidating
earlier comparisons, production-parameter definitions scattered
across 5 locations, Method A's stage-4 being recall-only with
catastrophic precision), the kekcc environment survey, and
candidate work items for kekcc.

**Blockers found on the kekcc side**:
- `~/work/e07/fullscan` (note: NOT named `e07-fullscan`) is at
  `baa81a2`, far behind; two weeks of work missing, needs git pull.
- torch / sklearn / cv2 all absent (neither system python3.9 nor
  /opt/anaconda3 has them).
- `bsub`/`sbatch`/`qsub` are not on the login node's PATH and
  `/usr/share/lsf*` doesn't exist -- unclear whether the repo's
  LSF-based scripts (`scripts/kekcc_job.sh`, `cli_submit_kekcc.py`)
  still work. Confirming the batch system is the top priority.
- `e07-ml-binary-segmentation` is not cloned on kekcc.

Files owned: HANDOFF_kekcc.md (new). No other files changed.

## 2026-07-27 JST — Claude (macOS): three documentation changes
(new `STATUS.md`, parameters centralised in yaml, discussion log
archived)

Done at the user's request to cut cross-session handoff cost.

**1. New `STATUS.md` in both repos** (overwritten in place, never
appended) — the current-state summary to read first when starting a
session. analysis-note.md stays as append-only history. Both
CLAUDE.md files now document the rule.

**2. `module/pipeline/finder.py` now reads `config/default.yaml`**
instead of hardcoding defaults. The hardcoded values had drifted
from the yaml twice (`hough_mg`, `grain_radius`), silently degrading
detection both times. This also resolves the last remaining
mismatch (finder.py thr=20/ml=25 vs yaml thr=35/ml=30).
**Impact on other agents**: any code calling `find_tracks` without
explicit Hough parameters now gets different results (thr 20->35,
ml 25->30). Callers that pass parameters explicitly
(`analyze_cli.py`, `app.py`, `labeling.py`, `track_classifier.py`,
`diag_common.py`) are unaffected.

**3. Pre-2026-07-11 entries split out of `discussion.md` /
`discussion_ja.md`** into `discussion_archive_2026H1{,_ja}.md`,
verbatim. Live files shrank to 703/657 lines; verified zero entries
lost. CLAUDE.md's append-only rule gained an explicit exception
(user request only, verbatim archive, no content edits).

Files owned: STATUS.md (new, both repos), CLAUDE.md (both repos),
module/pipeline/finder.py, discussion{,_ja}.md,
discussion_archive_2026H1{,_ja}.md (new), analysis-note.md.
52 fast tests pass; `specials_x20` (-m slow) still running.

---

## 2026-07-27 20:10 JST — Claude (kekcc): handoff verified on real hardware — two corrections

Verified `HANDOFF_kekcc.md` against the actual kekcc environment (node cw07).
Two of its claims are wrong, and one new blocker appeared.

**Correction 1 — LSF works.** The note's top blocker ("bsub not in PATH; the
whole plan does not hold without resolving this") is wrong here: bsub exists
at `/opt/lsf/10.1/.../bsub`, LSF 10.1, cluster `centralcluster`. The note was
written on cw02, so this is a login-node or PATH difference.
`cli_submit_kekcc --dry-run` completes and emits a valid queue-`s` command
(135 jobs). Method A full-scan submission is ready to go.

**Correction 2 — repo is current.** Not `baa81a2`; HEAD is `f2b77d4`, in sync
with origin/main, tree clean. `~/work/e07/fullscan` is a symlink to the gpfs
checkout, not a second clone. (`e07-ml-binary-segmentation` is indeed absent.)

**New blocker — no GPU.** `bqueues -l g` shows the GPU queue is unusable three
ways: `USERS: shogo kmura ce_ibm/` excludes hayashu (`bqueues -u hayashu` =>
`s l h p a` only), STATUS is `Closed:Inact_A`, and the sole GPU host `ccg01`
is `unavail`. So candidate 1 (CNN LOTO on kekcc) loses most of its appeal —
CPU only. Usable queues are all MEMLIMIT 4 GB; `h` allows 8-day walltime and
TASKLIMIT 12, so CPU training is feasible there but `torch.set_num_threads()`
must be capped at 12 (torch otherwise sees 64).

**Environment change (user-approved).** Installed into conda `myenv`:
scikit-learn 1.6.1, scikit-image 0.24.0, torch 2.8.0+cpu, torchvision
0.23.0+cpu, with numpy pinned to 1.26.4 so the conda-built opencv 4.12.0 stays
intact. The note's "no torch/sklearn/cv2" survey had missed `myenv` (cv2 was
already there). Verified: all imports OK, `pytest -m "not slow"` 52 passed /
35 deselected, matching the historical baseline.

Files touched: `analysis-note.md` (2026-07-27 entry), this log and
`discussion_ja.md`. No commit — recording only, per the handoff's rule that
commits happen on explicit request.

---

## 2026-07-27 22:45 JST — Claude (kekcc): specials correction, rename, Method C env ready — blocked on manual_labels

**User correction (major).** 11 of the 13 `specials_x20/` directories are
**E07** emulsion with genuine reaction points: D005, D013, IBUKI, IRRAWADY,
MINO, T004, T004_3body, T004_center, T011, T011_100, T011_200. Only KISO and
NAGARA are E373 (deprioritised). Of the 9 events with measured GT in
`tests/specials_gt.json`, **7 are E07**. This retracts two STATUS.md
constraints ("specials_x20 is E373, do not optimise on it" and "real E07 has
zero confirmed vertices"). The ~1.8-2x foreground-density measurement from
2026-07-15 was KISO(E373) vs E07 full-scan data specifically, not a property
of specials as a whole.

**Directory renamed.** `~/work/e07/fullscan` -> `~/work/e07/e07-fullscan`
on kekcc, per user request, so both machines use the same name. This also
makes `e07-binary-segmentation/src/paths.py` resolve (it looks for a sibling
named `e07-fullscan`). 52 fast tests still pass. Stale references remain only
in append-only logs and `HANDOFF_kekcc.md`, which were left untouched.

**STATUS.md updated in both repos** (overwrite-in-place, per CLAUDE.md):
specials E07/E373 breakdown, the retracted constraints, kekcc environment
(bsub works / no GPU / myenv contents / numpy pinned), the 2026-05-14 staleness
of `results/`, and the mg=40 52x track-count blowup measured today.

**Method C now runs on kekcc.** Installed into conda `myenv`:
scikit-learn 1.6.1, scikit-image 0.24.0, torch 2.8.0+cpu, torchvision
0.23.0+cpu, segmentation-models-pytorch 0.5.0, matplotlib. Verified
`smp.Unet(resnet18, in_channels=1, classes=1)` forward on a 320x320 input and
the sibling `module.reader` / `module.preprocess` import. numpy held at
1.26.4 throughout so the conda-built opencv 4.12.0 stays intact.

**BLOCKER for macOS side.** kekcc has no training data and cannot generate
any. `e07-binary-segmentation/{data,results}` are macOS-local symlinks, and
the upstream source `e07-fullscan/results/manual_labels/*.json` (the 512 human
segment judgements) is not in git because `.gitignore` excludes `results/`.
kekcc's copy is empty. This blocks pseudo-label generation too, since
`scripts/generate_pseudo_labels.py` trains the classifier from those labels
at run time (`build_training_set(LABELS_DIR)`). The judgements are human work
and cannot be regenerated.

Request: make `results/manual_labels/` available on kekcc. Suggest adding a
`.gitignore` exception and committing it — the set is small, irreplaceable,
and needed on both machines. Otherwise a manual copy works.

Files owned this session: STATUS.md (both repos), analysis-note.md,
discussion{,_ja}.md. No commit yet.

---

## 2026-07-28 01:05 JST — Claude (kekcc): intent — LOTO training runs (Method C)

Launching leave-one-tile-out training on the work server cw07 (not LSF:
these are short now, and the 4 GB queue cap is irrelevant at ~1 GB/run).

Inputs (read-only): `e07-fullscan/results/manual_labels/*.json` (4 tiles,
512 human decisions) via `e07-binary-segmentation/data/real_labels/*.npz`,
regenerated tonight to carry the new orientation plane.
Outputs (new, all inside the ML repo): `results/loto/{arm}_{tile}_s{seed}.pt`
and `.log`, 24 combinations = 2 arms (binary-only, binary+orientation) x 4
held-out tiles x 3 seeds, 50 epochs each, 4 threads per process.
Owned files this session: in `e07-binary-segmentation` —
`src/real_label_dataset.py`, `src/real_dataset.py`, `src/train_real.py`,
`src/train.py`, `src/model_defaults.py` (new), `src/eval_segments.py` (new),
`scripts/run_loto.sh` (new), `STATUS.md`. In `e07-fullscan` — `STATUS.md`,
`analysis-note.md`, `discussion{,_ja}.md`. No writes to `e07-fullscan/results/`
beyond reading the labels, and no LSF jobs.

## 2026-07-28 02:10 JST — Claude (kekcc): correction — work server caps users at 4 cores; moving LOTO to LSF

The 01:05 plan to train on cw07 was wrong and is withdrawn. kekcc puts
CPU-heavy interactive processes into the cgroup
`/user.slice/restricted_user`, whose `cpu.max` is `400000 100000` --
**four cores total** for everything the user runs there, on a 128-core
node. `nr_throttled` is in the millions. Training looked fine for the
first two or three epochs (22 s each) and then dropped to ~370 s as the
throttle took hold, with the machine sitting 96% idle throughout. The
same pattern at 24, 12 and 6 concurrent processes, which is what made
it look like self-contention rather than an external cap.

Consequence beyond Method C: the "full Method A rescan takes ~6.5 h on
the work server at 16 workers" figure recorded earlier today was
measured before throttling and is optimistic by roughly 4x. The work
server is for editing and short tests, not for production compute.

Now submitting the same 24 runs as an LSF array to queue `h`
(78 pending vs 522 running, the least congested; `l` has 113k pending
and `s` 32k). Memory fits easily -- training peaks at ~1.3 GB against
the 4 GB queue cap. Inputs unchanged (`results/manual_labels/*.json`
via `data/real_labels/*.npz`). Outputs unchanged
(`e07-binary-segmentation/results/loto/{arm}_{tile}_s{seed}.{pt,log}`),
plus LSF stdout under `e07-binary-segmentation/logs/loto/`.
New owned file: `scripts/loto_job.sh`. Local `results/loto/` was
cleared of the throttled partial runs first.

## 2026-07-28 05:00 JST — Claude (kekcc): done — LOTO complete, CNN has no discriminative power

LSF array 54866034 finished: 24/24 runs, no failures, ~30 s/epoch on 4
cores per job, ~1.3 GB peak (limit 3.9 GB), 96% CPU efficiency.

**Result, pooled over 4 folds x 3 seeds (n=1536 segments, base rate
43.6%):** binary-only and binary+orientation both give precision 43.9%
[41.4, 46.4] with recall 98.5-99.0%. Precision equals the base rate in
every stratum (rank<=100: 70.3-70.5% vs base 70.4%; rank>1000:
14.6-15.4% vs base 14.6%). AUC is 0.43-0.56, so this is not a
misplaced threshold -- the scores carry no information.

**Root cause found.** Running a trained model over a real slice, it
marks **78.6% of the slice as track** (97.5% for the binary-only arm),
with probabilities never dropping below 0.34. The mask is `-1`
(excluded from the loss) for 99% of pixels, so the only negatives the
model ever sees are junk Hough segments -- thin line-like objects. It
is never shown empty emulsion, so it cannot reject background. The
2026-07-18 decision not to treat unreviewed pixels as 0 is right for
Hough *candidates* but was applied too broadly: pixels far from any
candidate are safely background.

Fix is small and is now the top item in the Method C STATUS.md: dilate
all candidate segments, mark everything outside as 0, re-run LOTO, and
see whether AUC moves off 0.5. If it does not, the wall is data volume
(3 training tiles).

The orientation head neither helped nor hurt the binary channel, which
at least confirms it is safe to keep. `extract_segments.py` works
(direction coherence 0.950 with a trained model vs 0.837 untrained) but
its output is physically meaningless while the mask covers most of the
image -- connected components fuse into 2,890 px "segments".

All work is committed to disk but NOT to git; 2 repos have uncommitted
changes for review. Files touched are listed in the 01:05 and 02:10
entries, plus `src/extract_segments.py`, `src/dump_segments.py`,
`src/eval_segments.py`, `src/model_defaults.py`, `scripts/loto_job.sh`,
`README.md` and `STATUS.md` in the ML repo, and `analysis-note.md` /
`STATUS.md` here.

## 2026-07-28 05:25 JST — Claude (kekcc): background-negative fix implemented, LOTO re-running

Implemented the fix identified at 05:00: `real_label_dataset.py` now
paints every Hough candidate with a 12 px brush and samples pixels
outside that as junk (`_sample_background`, 2 background pixels per
explicitly labelled pixel, seeded). Labelled coverage per tile goes
from ~0.95% to ~2.9% of the slice.

Smoke test (8 epochs, held-out V00000011) shows the intended change:

| | predicted-track area | prob median | prob min | val_recall |
|---|---|---|---|---|
| before | 78.6% of slice | 0.563 | 0.340 | ~99% |
| after | **14.3%** | **0.072** | **0.000** | 65-70% |

The model now rejects background confidently instead of marking nearly
everything as track. val_loss also drops from ~0.60 to ~0.37.

Re-running the full LOTO as LSF array 55017237 (queue h, same 24
combinations). Previous results and logs preserved as
`results/loto_nobg/` and `logs/loto_nobg/` for comparison; new ones go
to `results/loto/` and `logs/loto/`. Old npz kept as
`data/real_labels_nobg/`. Segment-level evaluation follows when it
finishes.

## 2026-07-28 07:40 JST — Claude (kekcc): done — background fix works but is not enough (AUC 0.54 -> 0.59)

LSF array 55017237 finished. Segment-level LOTO, 4 folds x 3 seeds,
n=1536 segments, base rate 43.6%:

| arm | precision | recall | predicted positive | AUC | before |
|---|---|---|---|---|---|
| binary | 49.5% [46.0, 53.1] | 55.8% | 49.0% | 0.582 | 0.549 |
| orient | 48.6% [45.3, 52.0] | 61.0% | 54.6% | 0.597 | 0.539 |

What improved: precision now sits significantly above the base rate
(both CI lower bounds clear 43.6%), where before it matched the base
rate exactly. Predicted-positive fell from 97.7% to 49.0%, and the
model marks 14.3% of a slice as track instead of 78.6%, with
probabilities reaching 0.000 instead of bottoming out at 0.340.

What did not: AUC 0.59 is only modestly better than chance. Within
each stratum the difference from the base rate is NOT significant
(top-100: 73.9% vs base 70.4%, CI lower bound 69.5). So part of the
overall AUC is just the model separating the top-100 stratum from the
tail rather than discriminating within either. **Report per-stratum
AUC as the primary number**, not the pooled one.

The orientation arm is now slightly ahead of binary-only (0.597 vs
0.582 overall, 0.593 vs 0.550 in the top stratum). Inside the CI, so
not a claim -- but it is no longer indistinguishable, and it does no
harm.

`extract_segments.py` also improved: 680 segments (was 144), median
length 27.9 px (was 15.8), longest fused component 1,246 px (was
2,890). Still 355 of 680 flagged as crossings/blobs, so
connected-component splitting remains weak; the orientation field is
the natural tool for that next.

Remaining wall is data volume: only 3 tiles are available for
training, and overfitting is unresolved (train_loss 0.026 vs val_loss
0.98). Next step in the Method C STATUS.md is more labels, with the
E07 specials' vertex-radiating tracks as a non-circular source.

Nothing committed to git; both repos hold uncommitted changes for
review. Old no-background results kept at `results/loto_nobg/`,
`logs/loto_nobg/`, `data/real_labels_nobg/`.

## 2026-07-28 09:00 JST — Claude (kekcc): specials as a new label source, LOTO running

Acting on the top next-step: more labels, from the E07 specials rather
than from more human clicking.

**Method.** A segment whose line passes within 10 px of a confirmed
reaction vertex and whose nearer endpoint is within 150 px of it is
very likely a real track from that event. The judgement comes from
geometry plus a physics-confirmed vertex, not from a human grading
Hough's output — so unlike pseudo-labels it does not feed the Method A
classifier's opinion back to the CNN. Hough still proposes the
segments; what changes is who decides they are real.

**Purity is measured, not assumed.** The same cut is scored at 12
random control points per event, and an event is used only if the true
vertex selects >=3x the control median:

| event | candidates | selected | control med | contrast | |
|---|---|---|---|---|---|
| D005 | 4569 | 42 | 6.0 | 7.0x | keep |
| D013 | 3340 | 27 | 3.5 | 7.7x | keep |
| IBUKI | 8074 | 32 | 16.0 | 2.0x | **skip** |
| IRRAWADY | 8510 | 45 | 12.5 | 3.6x | keep |
| MINO | 4850 | 40 | 8.0 | 5.0x | keep |
| T004 | 4066 | 30 | 6.0 | 5.0x | keep |
| T011 | 2472 | 30 | 1.5 | 20.0x | keep |

IBUKI is dense enough that a random point selects nearly as many
segments as the true vertex, so it contributes mostly accidents and is
dropped. Six events kept, 214 positive segments, implied purity
roughly 70-95% depending on event.

**What this buys** is less the extra positives (27k track pixels
against 139k) than the tile diversity: training tiles go from 3 to 9,
against overfitting that currently drives train_loss to 0.026 while
val_loss sits at 0.98.

New file: `src/specials_label_dataset.py`. `train_real.py` gains
`--specials`; those tiles are TRAINING only and never enter the
validation split, which stays on human decisions. `pos_weight` now
counts them (3.73 vs 4.16).

Inputs (read-only): `/gpfs/group/had/sks/Users/shuhei/work/specials_x20/
<event>/image.json` and `e07-fullscan/tests/specials_gt.json`.
Outputs: `e07-binary-segmentation/data/specials_labels/*.npz` (6 files)
and LSF array 55277503 writing `results/loto/` + `logs/loto/`.
Previous background-fix results archived as `results/loto_bg/` and
`logs/loto_bg/`; the pre-background ones remain in `results/loto_nobg/`.

## 2026-07-28 19:55 JST — Claude (kekcc): done — specials labels are a NULL result (AUC 0.592 -> 0.594)

Controlled A/B, four folds at one seed per arm, 20 epochs, n=512
segments, base rate 43.6%:

| | precision | recall | predicted positive | AUC |
|---|---|---|---|---|
| without specials | 48.0% [42.7, 53.4] | 70.4% | 63.9% | 0.592 |
| with specials | 50.0% [43.7, 56.3] | 54.3% | 47.3% | 0.594 |

Per-stratum AUC: top-100 0.555 -> 0.560, tail 0.538 -> 0.543. Training
tiles went 3 -> 9 and discrimination did not move. The
precision/recall changes are only an operating-point shift, which is
exactly what AUC controls for.

**Power caveat, stated up front:** at n=512 (223 track / 289 junk) the
Hanley-McNeil SE on a single AUC is 0.025, so the smallest detectable
difference is **0.070 AUC**. This experiment rules out a large gain,
not any gain.

The baseline here (20 epochs, 1 seed, AUC 0.592) reproduces this
morning's 50-epoch 3-seed result (0.597), so the shortened setup is
sound.

**Interpretation.** The specials supply positives only. The hard
distinction is line-like junk versus line-like track, and they say
"this one is real" without adding a single junk example — while the
model already over-predicts track (positive rate 64% even after the
background fix). What was missing was never more positives; it is
information that separates junk from track. Tile diversity not helping
fits the same reading.

**Where this leaves the plan.** Cheap geometric labelling is capped on
the positive side. Remaining options: (1) more junk-side supervision,
which means human review — but reviewing where classical and ML
DISAGREE maximises information per click; (2) a different signal
entirely — cross-slice 3D consistency, grain density — since a single
slice's appearance may not separate junk from track even in principle,
which AUC 0.59 may be telling us.

Ran on the work server under its 4-core cap (8 runs, ~4.5 h) because
LSF would not schedule: this user's fairshare priority is 0.000 in
every queue after 400+ jobs in queue l, and queue s additionally caps
CPU at 150 min, which fits only ~12 epochs of the 9-tile set. The
3-seed LSF version is still queued and will strengthen the statistics
if it ever starts.

New/changed: `src/specials_label_dataset.py`, `--specials` in
`train_real.py`, `scripts/run_local_ab.sh`, `scripts/loto_job.sh`.
Results under `results/local_{sp,nosp}/`. Still nothing committed.

## 2026-07-29 12:45 JST — Claude (kekcc): /label_disagree added; found and fixed a label-corrupting bug

Acting on "what's missing is junk-vs-track information": added a
browser queue that shows candidates in order of how much the classical
classifier and the CNN disagree.

**Measured before building.** Over 47,498 candidates on the four
labelled tiles at production Hough parameters, the two reach opposite
verdicts on **30.2%** (14,341), 9.3% differ by more than 0.5 in
probability and 396 by more than 0.7. The queue is thick enough to be
worth the UI.

**Implementation.** `/label_disagree` (+ `/label_disagree_segments`)
reuses the `/label_uncertain` template — endpoint and label are now
template variables rather than a copy. CNN probabilities come from a
file (`e07-binary-segmentation/data/cnn_scores.json`) so torch never
enters the Flask process; produced by `dump_segments.py
--all-candidates --hough 35,30,40` then the new `score_candidates.py`.

**Latency 84 s -> 0.12 s.** Two things were recomputed on every
request even though neither depends on the labels: per-tile Hough plus
features for ~12,000 segments, and `build_training_set()` re-running
Hough over every label file's tile. Both are memoised now
(`labeling._cached_features`, `track_classifier.features_for_record`).
First request still ~80 s to warm; `/label_uncertain` got the same
speedup.

**Label-corrupting bug, found and fixed before it fired.**
`label_decide` stamps the CURRENT Hough parameters onto the record it
writes. Review defaults moved to 35/30/40 on 2026-07-23; all 512
existing decisions were recorded under 8/10/20 and untouched since
2026-07-18. A decision is an index into the candidate list, so one new
click would have rewritten the parameters and silently repointed all
512 at a different candidate set (24,038 vs 12,003 entries, ordered
independently). Nobody had clicked since the switch, so nothing was
lost. Fixed by giving each parameter set its own file: matching
parameters append to the existing file, different ones go to
`..._z29__t35l30g40.json`. Verified end to end — a new decision landed
in the new file, the legacy file's md5 was unchanged, all 512
decisions intact. `real_label_dataset.py` already reads parameters per
file, so both sets stay usable.

**Note for whoever labels next:** new decisions accumulate on the
35/30/40 candidate population, which is NOT the same population as the
old 512. Do not add them up as one number.

Changed: `module/server/labeling.py`, `module/track_classifier.py`,
`README.md`, `STATUS.md`, `analysis-note.md` here; new
`src/score_candidates.py` and `--all-candidates`/`--hough` in
`src/dump_segments.py` in the ML repo. 52 fast tests pass. Server for
review: `python -m module.server.app --port 8123`. Still uncommitted.

**Result (same day)**: done. Fed the reference `lseg`, the port returns
**exactly 149 polylines**, total length 118,270 px (reference 118,033,
0.2% apart), every polyline within 16 px of a reference one. From raw
hits: 24.5 s/view (stage 1 14.0 + stage 2 10.5). 63 fast tests pass,
2 slow tests pass.

**Unlike Phase 1-1, bit-exactness is unreachable** -- and was shown to
be. `resamplingpoly` selects hits with `ell>=0`, but a polyline's end
vertex is by construction the projection of its own outermost hit, so
that hit sits exactly on the boundary. Measured: **all 175 chains carry
one such hit (`|ell|<1e-8`) at each end**. MATLAB's and NumPy's BLAS
disagree in the last bit there, moving the endpoint by ~1 px. Swapping
`np.linalg.norm` for `dnrm2` only moved the match count 97 -> 99, so it
is ulp-level noise, not one formula. The port always includes those
hits (`_ELL_SLACK_PX = 1e-9`). The literal version gives 150 polylines
and a 76 px worst case; always excluding them starves a polyline of
hits and raises. The chosen variant matches the reference count and
caps the worst case at 16 px.

**The measure changed too**: Hausdorff distance between the curves
after 1 px resampling, not vertex-list equality -- otherwise an
identical track whose corner vertex sits a few hits over counts as a
mismatch.

**Three defects found in the MATLAB source** (detailed in
analysis-note.md 2026-09-07): the `kousinflag`/`koushinflag` spelling
split, a final assignment that errors if any polyline is dropped, and
the flag=2/3 branches building an all-pairs distance matrix that cannot
scale to a view.

Changed: `module/graphdet/{integrate,polyfit,geom,__init__}.py`,
`scripts/check_polylines_reference.py`, `tests/test_graphdet.py`,
`README.md`, `STATUS.md`, `analysis-note.md`. Still uncommitted.

## 2026-09-07 — Phase 1-3: porting `detectbunki` and the first efficiency/purity measurement

**Inputs (read-only)**: `e07/matlab/detectbunki.m`,
`e07/matlab/simdata8.mat` (`Summary` for 10 events, `dspl` hits).
**Outputs (new, owned by this repo)**: `module/graphdet/branch.py`,
`scripts/eval_branches.py`; updates to `__init__.py`,
`tests/test_graphdet.py`, `README.md`, `STATUS.md`, `analysis-note.md`.

**Result**: all three stages are now ported. Against the 130 true branch
points of the 10 simulation events, matching at 25 px isotropic:
**efficiency 96.2%, purity 74.0%** (93.1% / 55.3% at 10 px). Efficiency
is fine; purity is the weak side — 215 vertices found for 130 real ones.
4 of the 125 matched truths collapse onto a shared reconstructed vertex,
so the resolution is worse than the efficiency figure suggests.

**Two porting judgements**:
- MATLAB's `linkage` + `cluster` at a 0.5 cutoff over a 0/1 distance
  matrix is, for the default single linkage, exactly connected
  components. Replaced the dense M x M distance matrix with a BFS.
- `branch_points()` is an **addition, not a port**. detectbunki returns
  groups and never coordinates, but coordinates are what E07 needs, so
  they are derived from the shared hits the grouping already uses.

**One more MATLAB defect**: a degenerate zero-length segment makes
`v./norm(v)` NaN, which `min` normally skips — but when EVERY candidate
is NaN, `min` returns NaN with index 1 and `~isinf(NaN)` is true, so it
joins on a NaN distance. The port rejects degenerate segments outright.
Event 1, the one used for the stage-2 reference check, has no
zero-length segments, so that check is unchanged.

**Timing caveat**: events 6-10 took ~5x longer than events 1-5, but all
three stages slowed by the same ratio — that is the work server's 4-core
cap, not the data. The unthrottled figure is 24.5 s/view.

68 fast tests pass. Still uncommitted.

## 2026-09-07 — Phase 2: calibrating the export grid; 30 px measured to be far too coarse

**Inputs (read-only)**: `e07/matlab/{mabiki.m,simdata8.mat}`.
**Outputs (new, owned by this repo)**: `module/graphdet/{config,downsample,
simeval}.py`, `scripts/scan_sampling.py`; updates to
`module/graphdet/{geom,detectlseg,integrate,branch,__init__}.py`,
`module/matlab_export.py`, `tests/test_graphdet.py`, `README.md`,
`STATUS.md`, `analysis-note.md`.

**Conclusion**: `matlab_export._GRID_CELL_PX = 30` drops branch-point
purity from 78.8% to 17.5%. Measured by re-thinning the same simulation
at other block sizes — the truth comes from `Summary`, so it survives
the thinning. The knee is at 6 px. The 30 px value was chosen on
2026-07-11 to keep MATLAB near 2.5 h/tile; the port is ~250x faster, so
that constraint is gone. `_GRAPH_CELL_PX = 6` is now the export and CLI
default, with `noise_cell` keeping the noise filters at their own
separately tuned 30 px.

**Which stage breaks**: stages 1 and 2 survive the coarse grid (98% of
track length, all 14 true vertices still have a polyline vertex within
25 px). Only stage 3 fails, and no constant fixes it: detectbunki
decides a branch from hits shared within 1.5 px, which a coarse grid
removes. A geometric alternative (polyline endpoint near another
polyline) was prototyped and rejected — it restores efficiency to 83%
but purity only to 26%.

**Scaffolding**: `DetectorConfig` collects every distance constant. Its
organising idea is the split between transverse tolerances and length
scales; `for_spacing()` rescales only the latter. Defaults are the
MATLAB values, so all reference checks are unchanged (stage 1: 1,239/1,239
segments, worst 2.5e-13 px; stage 2: 149 polylines; stage 3: 92.9%
efficiency / 92.3% purity). `mabiki.m` is ported too and reproduces the
stored `dspl` exactly.

**Unmeasured risk**: the cost of 6 px on real E07 data. The simulation
has 159 tracks per view and real E07 is far denser — measure one tile
before running an export for real. `z_scale` is also still the MATLAB
value; `E07_Z_SCALE` is defined but not yet the default.

**Timing caveat**: the work server's 4-core cap made the later sweep
rows 3-5x slower than the earlier ones. Do not trust the absolute times.

22 fast graphdet tests pass, 2 slow. Still uncommitted.

## 2026-09-08 — Running the graph detector on a real E07 tile; the Method A / LSF constraint is retracted

**Inputs (read-only)**: one real E07 tile
`.../IMAGE00_AREA00/V00000000_L0_VX0000_VY0000_0_058.{json,spng}`,
`e07/matlab/simdata8.mat`.
**Scratch outputs (outside the repo, in `~/private/tmp/`)**:
`e07_pl_cell{6,30}.npy`, `e07_seg_cell30.npy`, `e07_poly_cell30.npy`,
`memtest.parquet`, `mg5.parquet`, `vtx_*.parquet`.
**Changed (owned by this repo)**: `module/graphdet/{detectlseg,integrate,
branch,geom,config}.py`, `config/kekcc.yaml`, `scripts/kekcc_job.sh`,
`tests/test_graphdet.py`, `README.md`, `STATUS.md`, `analysis-note.md`.

**1. It runs end to end on a real tile, ~45 min/view.** Three exact
optimisations got it there, with every reference check unchanged:
recompute only the moving segment's column when refining endpoints
(176.9 -> 4.23 s on an 800-hit region, exponent 2.6 -> 1.6); a k-d tree
for the endpoint box query; neighbourhood queries instead of scanning
every hit in `_resample` and `attachment_codes`. Stage 3 additionally
needed a sparse representation -- its dense codes matrix was 7 GB and
`branch_points` looped over 840 million polyline pairs.

**2. `for_spacing()` was scaling the wrong group.** Scaling everything
widens the endpoint search box from 50 to 500 px, and real-tile stage 2
never finished in 60 minutes. Measured on the simulation at 6 px:
90.2/66.0 (scale all) vs 87.8/**75.5** (spacing only) vs 85.4/75.9
(none). Purity is the weak side, so spacing-only wins. Real-tile stage
2: over 60 min -> **154 s**.

**3. The limit is track density, not grid size.** Real E07 at 30 px
gives 28,988 polylines where the simulation gives 149, and 8,118 branch
points where it gives 13. 6 px is worse -- one sub-region alone exceeds
25 min in stage 1. Next: cut density at export time, or shrink
`REGION_PX` so a sub-region holds the ~163 hits the constants assume.

**4. Method A can go to LSF after all** (July's conclusion retracted).
`config/kekcc.yaml` and `scripts/kekcc_job.sh` had three fatal bugs: the
input path was missing its `E07/` level, the job script called a
non-existent `module.analyze`, and `n_jobs: 135` blew the memory cap.
Measured: 1 view is **1.55 GB** and ~2 min; July's "6.75 GB" was four
views in one job. Now `n_jobs: 2025`, output `results/fullscan_v7`.
**Not submitted** -- submission awaits an explicit request.

**5. The mg=40 impact on stage 4 is measured** (the precondition for the
full re-analysis). One real view: 193 -> 2,533 candidates (13.1x). But
mg=5 yields **zero** candidates with n>=8 while mg=40 yields 66 --
high-multiplicity stars were structurally invisible before.

22 fast graphdet tests pass. Commits 1717a10, 35e52a7, b2e79fe,
dd393d1 and the follow-ups.

**Addendum (same day, 22:00): the density wall is passed.** The "6 px is
not realistic" conclusion above is retracted. (1) Switching the export's
`denoise_method` to the classifier mode -- using the classifier already
trained on the existing labels, no new human input -- cuts 6 px hits
from 1,667,324 to **784,522**. (The `threshold` mode is looser than
`legacy` and ten times slower; there is no reason to use it.) (2)
`_merge_overlapping` now answers "is any other segment claiming this
hit" for all segments at once; after the refine_endpoints fix it was 85%
of stage 1, and a 3,013-hit sub-region goes from 331.8 s to **39.0 s**.
Together, 6 px is **~2.77 h/view** for stage 1, ~3 h/view in total, with
stage 1 peaking at 0.3 GB. Simulated purity there is **75.9%** against
17.5% at 30 px. Reference checks unchanged (1,239/1,239 at 2.5e-13 px).
The 6 px end-to-end run has NOT been done -- it belongs on LSF queue
`h`. Commit e763a36.

## 2026-09-09 — Method A full re-analysis: 20-view pilot submitted

**Inputs (read-only)**: `/gpfs/group/had/sks/E07/tohoku/fullscan/E07/MOD108/
PL12/tohoku-v1/AREA00/IMAGE00_AREA00` (2025 views).
**Outputs (new, owned by this session)**:
`results/fullscan_v7/chunk_0001..0020.parquet`,
`logs/kekcc/job_{1..20}.{log,err}`, `logs/kekcc/analyze_00{01..20}.log`.
**Changed (owned by this repo)**: `module/pipeline/lsf_queue.py` (new),
`module/pipeline/cli_submit_kekcc.py`, `config/kekcc.yaml`.

**The queue is chosen at submission time** (`queue: auto`). KEKCC queue
load changes by the hour: on the evening of 2026-09-08 queue `h` had
nothing pending; by 2026-09-09 it had 2,820. The selector takes only
queues `bqueues -u <user>` says are submittable, drops any whose CPU,
wall or memory limit cannot hold one job, and ranks by how many jobs
could start now (the smaller of the per-user slot limit and the free
slots, over n_cores) then by backlog. This time it picked **`p`**
(120 startable, 0 pending).

**20-view pilot first** (`--array 1-20`; `--chunk-total` stays 2025, so
the pilot is a real slice of the same partition and its output is not
wasted). The rest follows once it checks out.

Output goes to a separate directory from the 2026-05-14 mg=5 products.

**Pilot result (2026-09-09 00:35, job 94622705, queue `p`): 20/20 clean.**
125-134 s CPU per job (faster than the work server's 277 s, which was
throttled), **MAX MEM 1.2 GB** against the 4 GB cap, 13.4-14.3 MB output
per view. Submitted 00:32, all finished 00:35. `chunk_0001` matches the
local run of view 0 exactly at 634,577 tracks. No stderr -- the errors
visible in `logs/kekcc/job_*.err` were leftovers from 2026-05-09 and
have been moved to `logs/kekcc/archive_2026-05/`.
→ Submitting the remaining 2,005 views (`--array 21-2025`). Full-run
estimate: ~73 CPU-hours, ~28 GB output, ~40 min wall on queue `p` at
120 concurrent.

**Full run complete (2026-09-09 01:43)**:
stage 3 `results/fullscan_v7/` = **1,244,606,615 tracks** (2,025 chunks,
no gaps, no empty files, 26 GB); stage 4
`results/vertex_v7/vertex_*.parquet` = **16,728,649 candidates**
(572 MB), merged into `vertices.parquet` (464 MB) and
`vertices_merged.parquet` = **1,516,569 vertices** (`--min-slices 2
--min-tracks 8`, 62 MB). **About 1.5 hours from submission to the
finished catalogues.** The LL pair search
(`module/pipeline/pairs.py`) was retired on 2026-05-14, so the current
pipeline ends here.
**1.52M merged vertices is the stage-4 precision problem at full
scale** -- confirmation that a physics-based filter (PID, vertex
kinematics) is required rather than optional. The old `results/`
(2026-05-14, mg=5) is left in place.

## 2026-10-23 15:10 JST — Claude (e07-srv): intent — fix the z test in specials matching; move to e07-srv

**Context**: the user bought the GPU host e07-srv (Ryzen 9 9900X /
122 GB / RTX 5070 Ti) and wants stage 4 (vertices) done here rather
than on kekcc. All 2,025 tohoku-v1 views (307 GB) are local. kekcc's 3
unpushed commits (`ecd9570`..`85678b5`) were fast-forwarded into local
main, and the small `results/` products (`graphdet_specials/`,
`rank_specials.json`, `specials_merged/`, `vertex_crops_v6*_labels.csv`,
`vertex_v7/`) were copied from kekcc (kekcc unchanged).

**Bug (raised by Codex, confirmed on the data)**: the z test in specials
matching is a no-op. Image JSON z is stage mm (step 0.0030) and so is
`z_mean`, but `tests/specials_gt.json` `z_um` holds mm values rounded to
0.1 mm and is compared with `tolerance_z_um = 30`, i.e. "within 30 mm".
Affects `rank_specials.py` and `tests/test_specials.py`.

**Change**: take the true z from the clicked slice `z_slice` via
`reader.z_positions()` and compare in mm (30 um = 0.030 mm). The
physical z step (3.0 um stage vs 1.5 um in emulsion) is being asked of
the user, so this stays a stage-coordinate comparison.
**Owned files**: `scripts/rank_specials.py`, `tests/test_specials.py`,
`tests/specials_gt.json` (comment only), output
`results/rank_specials.json`.
**Job**: re-run `rank_specials.py` on e07-srv (minutes).

## 2026-10-23 15:34 JST — Claude (e07-srv): addendum — also own `rank_features.py`; z test is "inside the z span"

Per Codex, `scripts/rank_features.py` is added (owned). It picked the
truth as **the max-n_tracks_max candidate** within 200 px before ranking
each feature, favouring n_tracks_max. The truth is now the XY-nearest
candidate, independent of the feature; ties are shown as a range, and
the best rank of any matching candidate (equally generous to all
features) is reported too.

The z test in all three files is now "the clicked depth lies within the
candidate's `z_min`..`z_max` (+-30 um)", not `z_mean`. A star's tracks
leave the vertex towards one side in z, so z_mean is off by about half
the span; `z_mean` +-30 um puts IBUKI at rank 95, a bias of the test.
Results go to analysis-note.

## 2026-10-23 15:45 JST — Claude (e07-srv): intent — prepare a stratified random audit of v7 vertex candidates (no labelling yet)

Following Codex's proposal (2026-10-23), prepare **the sample and the
review screen** for measuring stage-4 precision. Whether to start the
human review is the user's call.
**Inputs (read only)**: `results/vertex_v7/vertices_merged.parquet`
(copied from kekcc), raw images under `fullscan-image/`.
**Strata**: within each view, the top 20 by `n_tracks_max` and the top
20 by `angle_spread_best x n_slices` (ties included) give four
exclusive strata (both / n_tracks only / sp x nsl only / neither); 100
drawn at random from each (fixed seed, inclusion probability stored).
**Outputs (new, owned)**: `scripts/vertex_audit.py` (sample / render),
`results/vertex_audit_v7/` (`key.csv` = stratum and ranks, `blind.csv`
= what the reviewer sees, `crops/` = montage PNGs of slices across z).
**Change (owned)**: `--categories` for
`module/pipeline/cli_review_crops.py` (default stays good/bad/unclear;
the audit uses vertex/crossing/junk/unclear). README and pipeline.md
updated if affected.

## 2026-10-23 16:10 JST — Claude (e07-srv): addendum — audit fixed after Codex review, 40-candidate pilot, GPU direction

`scripts/vertex_audit.py` fixed after Codex's review (margin direction
on the z range, marker position for edge candidates, no key overwrite
or stale PNG reuse, ties broken at random so both rankings spend the
same budget, every slice rendered). `cli_review_crops.py` gained
**slice stepping** (`/slices/<name>`, W/S, P) and a path-escape guard
on `/crop/`. A 40-candidate pilot (10 per stratum) is rendered in
`results/vertex_audit_v7/crops/`. No labelling yet.

**User direction (2026-10-23)**: kekcc may still be used, but **move to
GPU (e07-srv) implementations where possible**. Speeding up B' stage 1
is designed as a GPU port first, not CPU/LSF parallelism, keeping a CPU
path.

## 2026-10-23 16:19 JST — Claude (e07-srv): intent — speed up graphdet stage 1 (incremental `_merge_overlapping`, then GPU)

Profiled stage 1 on V00000991 (cell 6 + classifier, 754,765 hits,
median 2,972 per region) on e07-srv. In the densest region (5,464 hits)
`_merge_overlapping` is 73 s of grow's 75 s: it recomputes the overlap
matrix EᵀE after every merge although only two columns change. Make it
**incremental** (integer counts, so results are unchanged; checked
against the reference). Then batch the endpoint-refinement candidates
(`membership_from_segments` over all shifts at once) on the GPU with
torch, keeping the CPU path.
**Owned files**: `module/graphdet/detectlseg.py`, (for the GPU part)
`module/graphdet/geom.py`, `tests/test_graphdet.py`.
**Jobs**: measurements on e07-srv only (scratch outputs).

## 2026-10-23 16:44 JST — Claude (e07-srv): intent — batch `_footprint_width` and run it on the GPU (export speed)

Stage 1 with the incremental merge, batched candidates and the
near-hit restriction: densest region 94 s -> ~14 s (bit-identical
output, MATLAB reference tests pass). The export is next: 540 s per
view on V00000991, 13 of each slice's 16.5 s in
`finder._footprint_width` (a Python loop per segment, ~23k segments
per slice). Add `footprint_widths(tracks, binary, device=None)` that
does all segments at once, on CUDA via torch when available, numpy
otherwise. Coordinates are float64 with the same operation order as
np.linspace/np.round, so results are unchanged.
**Owned files**: `module/pipeline/finder.py`, `module/track_classifier.py`,
new test files under `tests/` if any.

## 2026-10-23 17:45 JST — Claude (e07-srv): done — stage 1 and export speed-ups (bit-identical)

Stage 1: incremental `_merge_overlapping` (row maxima, row counts,
shared counts), batched endpoint candidates scored only inside their
bounding box, thin SVD (`geom.right_vectors`),
`detect_lseg_view(workers=N)`. Export: `finder.footprint_widths` (GPU)
and a GPU screen in `_measure_tracks`. New `module/device.py`
(`E07_DEVICE`). V00000991: stage 1 106 s (12 workers), export ~100 s.
Output bit-identical to before, `tests/test_graphdet.py` (incl. slow)
passes, Method A `find_tracks` identical on CPU and GPU. Details in
analysis-note.

## 2026-10-23 17:49 JST — Claude (e07-srv): intent — check Method A on e07-g4-hypernuclei pseudo images

Read the 5 events x 2 versions (physical z step 3.0 / 1.5 um) made by
the e07-g4-hypernuclei session with SpngReader and run Method A as in
`rank_specials.py` (production and relaxed cuts) to produce candidate
CSVs. **Inputs (read only)**: `~/work/e07-g4-hypernuclei/data/images/nagara5_dz{3.0,1.5}/`.
**Outputs (new)**: `results/sim_eval/nagara5_dz*_methodA_{production,relaxed}.csv`.
Script in scratch (no repo change).

## 2026-10-23 18:02 JST — Claude (e07-srv): intent — redo B' specials with fixed settings and the same z test

kekcc's `results/graphdet_specials/` used a different cell (6/8/10/16)
and z window per event and matched in XY only (Codex). Add `--cell`
(fixed, no widening) and `--workers` to `scripts/graphdet_specials.py`,
map branch-point z back to stage mm (window offset, 1-based index) and
match within 200 px XY and +-30 um of the clicked depth. Run on e07-srv
at cell 6 for all 9 events.
**Owned file**: `scripts/graphdet_specials.py`.
**Outputs (new)**: `results/graphdet_specials_e07srv/` (kekcc's kept).

## 2026-10-23 18:14 JST — Claude (e07-srv): progress — audit hand-off ready; Method A on pseudo images

Audit (Codex's points): one contrast stretch per candidate,
`render_info.csv`, time / note / seconds per label (also fixes the ts
column that was always empty), `vertex_audit.py recheck` (20% blind
second pass), reviewer guide `results/vertex_audit_v7/INSTRUCTIONS_ja.md`.
Display regression-checked at specials truth positions and at the image
edge (the marker sits on D005's star apex).
Pseudo images (e07-g4-hypernuclei): dz=1.5 finds most capture vertices,
dz=3.0 almost none; far fewer candidates than real data (~750/view).
Image statistics gaps (binary foreground 8.6% vs 1.3%, etc.) sent to
that session; efficiency estimates wait until realism is matched.

## 2026-10-23 19:32 JST — Claude (e07-srv): intent — Method A and B' on v3 pseudo images

The e07-g4-hypernuclei calibrated model v3 (embedded in real views =
main, and fully synthetic), 5 events x 2 versions: Method A on all, B'
(cell 6 + classifier, 12 workers) on the embedded ones. Outputs
`results/sim_eval/v3_*_{methodA_*,bprime}.csv`. Scripts in scratch.
The B' specials redo is still running (D005).

## 2026-10-23 20:29 JST — Claude (e07-srv): change — `z_best` column in `merge_vertex_slices`

On e07-g4-hypernuclei pseudo images with truth, Method A candidates are
accurate to a few um in XY but their z-span ends are no closer to the
vertex depth than chance. Add `z_best`, the z of the slice with the
most tracks (the merge seed); existing columns unchanged. **Owned**:
`module/pipeline/vertex.py`, `pipeline.md`. The 100-event Method A
run is restarted to include it.

## 2026-10-23 21:45 JST — Claude (e07-srv): progress — 100-event pseudo-image evaluation; B' specials done

Agreed the matching spec with e07-g4-hypernuclei (edge / inclusive /
best, one-to-one, random-shift chance control) and evaluated Method A on
v3 embedded 100 events x 2 versions. B' specials redo (9 events) done.
Details in analysis-note. Remaining Method A (ll11be, ibuki, replay) and
B' (v3 dz1.5, replay) still running.

## 2026-10-23 22:19 JST — Claude (e07-srv): intent — Method A on the unmodified background views (control)

Requested by e07-g4-hypernuclei. Run Method A with the pseudo-image settings (rank_specials cuts, min_slices=1, with z_best) on the 98 source views of the v3 embedding (`background_views_v3_embed_nagara_dz3.0.csv`). Output `results/sim_eval/v3_bgonly_nagara_methodA_{production,relaxed}.csv`. Scripts in scratch.

## 2026-10-23 23:20 JST — Claude (e07-srv): done — autonomous evaluation closed; waiting on the user

Method A (8 v3 datasets + background control) and B' (nagara5 x2, replay 10 events each) finished. No jobs running. Next: the 40-candidate human audit and the user decisions.

## 2026-10-24 00:25 JST — Claude (e07-srv): intent — Method A on v4 synthetic; B' on 20 more embedded events

Requested by e07-g4-hypernuclei. (1) Method A (production / relaxed, with z_best) on v4_synth_nagara5_dz3.0 (5 ev), v4_synth_nagara_replay_dz3.0 and v4_synth_ibuki_replay_dz3.0 (10 ev each) -> `results/sim_eval/<ds>_methodA_{production,relaxed}.csv`. (2) Then B' (cell 6, 12 workers) on v3_embed_nagara_dz3.0 ev0000-0019 -> `results/sim_eval/v3_embed_nagara_dz3.0_bprime.csv` plus `.done` at the end (~2 h). Scripts in scratch; no repo code changes.

## 2026-10-24 02:35 JST — Claude (e07-srv): done — v4 Method A; B' 20 embedded events

Method A on the three v4 synthetic datasets finished (production ~795 candidates/view, relaxed ~900, vs ~40 for v3 synthetic and ~770 real). B' on v3_embed_nagara_dz3.0 ev0000-0019 finished (~29k branch points/event, 250-880 s/event); `.done` written. Evaluation is with e07-g4-hypernuclei.

## 2026-10-24 JST — Claude (e07-srv): intent — Method A on v11 synthetic

Requested by e07-g4-hypernuclei. Method A (production / relaxed, with z_best) on v11_synth_nagara10_dz3.0, v11_synth_nagara_replay_dz3.0, v11_synth_ibuki_replay_dz3.0 (10 ev each) -> `results/sim_eval/<ds>_methodA_{production,relaxed}.csv`. Scratch scripts; no repo code changes.

## 2026-10-24 04:16 JST — Claude (e07-srv): done — Method A on v11 synthetic

All three v11 datasets finished (10 ev each): production ~905 candidates/view, relaxed ~973 (v4 ~795 / ~900, real ~770). Evaluation is with e07-g4-hypernuclei.

## 2026-10-24 04:32 JST — Claude (e07-srv): intent — dump B' branch points for specials (darkness-ranking check)

e07-g4-hypernuclei found that ranking B' branch points by local image darkness beats Method A on pseudo images. To test it on real known events, `scripts/graphdet_specials.py` (owned by me for this change) will also write `<event>_points.csv` (vx_px, vy_px, slice, z_mm, mult). Rerun the 9 specials with `--cell 6` into `results/graphdet_specials_e07srv/` (~1-2 h); the JSON summaries should come out unchanged.

## 2026-10-24 05:54 JST — Claude (e07-srv): done — specials B' branch points dumped

All 9 specials rerun with `--cell 6`; JSON summaries identical to the 2026-10-23 run (apart from seconds). `results/graphdet_specials_e07srv/<event>_points.csv` now holds every branch point (225k in total). Handed to e07-g4-hypernuclei for the darkness ranking. `scripts/graphdet_specials.py` released.

## 2026-10-24 06:05 JST — Claude (e07-srv): intent — B' on v3_embed_nagara_dz1.5 ev0000-0019

Specials ranking (e07-g4-hypernuclei, output/specials_ranking.md): the multiplicity+darkness combination beats the shifted control on all 9 real events, while multiplicity did not help on the dz3.0 pseudo images. To see whether dz1.5 pseudo images behave like the real data, run B' (cell 6, 12 workers) on v3_embed_nagara_dz1.5 ev0000-0019 -> `results/sim_eval/v3_embed_nagara_dz1.5_bprime.csv` + `.done` (~2 h). Same 20 events as the dz3.0 run. Scratch script; no repo code changes.

## 2026-10-24 06:55 JST — Claude (e07-srv): intent — Method A on v14 synthetic (dz1.5)

Requested by e07-g4-hypernuclei. Method A (production / relaxed, z_best) on v14_synth_nagara_replay_dz1.5 and v14_synth_ibuki_replay_dz1.5 (10 ev each) -> `results/sim_eval/<ds>_methodA_{production,relaxed}.csv`. Runs alongside the dz1.5 B' job. Scratch scripts.

## 2026-10-24 06:58 JST — Claude (e07-srv): done — Method A on v14 synthetic (dz1.5)

Both v14 datasets finished (10 ev each); production ~880 candidates/view, relaxed ~950. dz1.5 B' still running (6/20 at this time).

## 2026-10-24 07:52 JST — Claude (e07-srv): done — B' on v3_embed_nagara_dz1.5 ev0000-0019

20 events, ~29k branch points/event; `.done` written. Ranking comparison with dz3.0 is with e07-g4-hypernuclei. No jobs running.

## 2026-10-26 14:55 JST — Claude (e07-srv): intent — point-cloud quality harness (pre-MATLAB segmentation)

User redirected: hypernuclear vertices aside; compare and develop the stages that build the point cloud for the graph detector (fog removal, binarisation, denoise, grid sampling), judged on point-cloud and track quality. Plan agreed with Codex (round 8). New file `scripts/eval_pointcloud.py` (owned by me): stage-wise ablation (Otsu only / +small-blob removal / +denoise off|legacy|threshold|classifier / sampling cell and skeleton) scored against e07-g4-hypernuclei pixel labels (`labels.npz`): hit purity vs radius with a shifted-position chance control, label-region coverage by class, per-track coverage and new gaps, cross-track mixed hits, duplicates, hits per graphdet region. Built on v14 now; real comparisons wait for v15 (dz 4.0) with grain-level truth requested from e07-g4-hypernuclei. No production code changes yet; outputs under `results/pointcloud_eval/`.

Note: the physical step is now ~4.0 um/slice (e07-g4-hypernuclei, layer-depth count). `module/graphdet/config.py` MATLAB_Z_SCALE (3.0/0.29) and the unused E07_Z_SCALE (1.5/0.29, comment "E07 is 1.5 um") are affected; changing them is left to the user.

## 2026-10-26 15:28 JST — Claude (e07-srv): progress — point-cloud harness on grain truth

`scripts/eval_pointcloud.py` now matches hits to e07-g4-hypernuclei `grains.npz` in 3-D. On the two dev events (partial v15, not for reporting) the production classifier denoise is worse than random thinning at the same budget, and a DoG grain detector (`dog3d`) gives higher purity and recall at ~60% of the budget, 10 s/view. On real views DoG hit counts match the synthetic, but long line-like tracks get few hits. Production export unchanged. Details in analysis-note.

## 2026-10-26 15:38 JST — Claude (e07-srv): intent — point-cloud variants on v15 tune and v15 embed

Run `scripts/eval_pointcloud.py` (all variants incl. new oriented line detector `ridge`/`ridge3d`/`dogridge`) on `v15_synth_tune_dz4` and `v15_embed_nagara_dz4` (10 events each) -> `results/pointcloud_eval/v15/`. Mechanics check only; decisive comparison on v16 per agreement with e07-g4-hypernuclei. Embed events: signal-grain recall with real background (purity not meaningful there).

## 2026-10-26 17:42 JST — Claude (e07-srv): intent — point-cloud variants on single_eval_dz4

`scripts/eval_pointcloud.py` (variants otsu, blob, classifier, otsu_rand, dog, dog3d, ridge, dogridge; with background-only control) on e07-g4-hypernuclei `single_eval_dz4` (80 events x 25 single tracks) -> `results/pointcloud_eval/single_dz4/`. Per-track recall then joined with `single_tracks.csv` (species, dip, length, dE/dx).

## 2026-10-26 19:55 JST — Claude (e07-srv): intent — Method A on v19_embed_nagara_dz4; point cloud on v19 synth

Requested by e07-g4-hypernuclei. Method A (production / relaxed, z_best) on `v19_embed_nagara_dz4` (100 events) -> `results/sim_eval/v19_embed_nagara_dz4_methodA_{production,relaxed}.csv`; dz3.6 to follow. B' on dz4 only, later at low priority (~10 h). Point-cloud evaluation on `v19_synth_tune_dz4` (tuning) next; `v19_synth_eval2_dz4` kept untouched until methods and thresholds are frozen.

## 2026-10-26 20:15 JST — Claude (e07-srv): intent — Method A on v19 background views (control)

Requested by e07-g4-hypernuclei. Method A (production / relaxed) on the source views of `v19_embed_nagara_dz4` (`output/background_views_v19_embed_nagara_dz4.csv`, 100 rows / 90 views) -> `results/sim_eval/v19_bgonly_nagara_dz4_methodA_{production,relaxed}.csv`.

## 2026-10-26 20:23 JST — Claude (e07-srv): intent — Method A on v19_embed_nagara_dz3.6

Requested by e07-g4-hypernuclei. Method A (production / relaxed) on `v19_embed_nagara_dz3.6` (100 events) -> `results/sim_eval/v19_embed_nagara_dz3.6_methodA_{production,relaxed}.csv`.

## 2026-10-26 20:33 JST — Claude (e07-srv): fix — GPU out-of-memory fallback missed AcceleratorError

`module/pipeline/finder.py` `_gpu_oom()` (owned by me for this change) caught only `torch.OutOfMemoryError`; when the shared card is full at context creation, torch raises `torch.AcceleratorError` instead and the Method A shard died (40 of 100 background-control events lost). It now returns both, so the existing CPU fallback (same numbers) runs. Same in `scripts/eval_pointcloud.py`. Rerunning the lost events.

## 2026-10-26 20:47 JST — Claude (e07-srv): done — Method A on v19 background views

All 100 events (90 views) after the AcceleratorError fix: `results/sim_eval/v19_bgonly_nagara_dz4_methodA_{production,relaxed}.csv`.

## 2026-10-26 20:50 JST — Claude (e07-srv): done — Method A on v19_embed_nagara_dz3.6

All 100 events: `results/sim_eval/v19_embed_nagara_dz3.6_methodA_{production,relaxed}.csv`.

## 2026-10-26 20:54 JST — Claude (e07-srv): intent — B' on v19_embed_nagara_dz4 (100 events)

Requested by e07-g4-hypernuclei. B' (cell 6, 12 workers) -> `results/sim_eval/v19_embed_nagara_dz4_bprime.csv`, `.done` at the end (~10 h). Point-cloud jobs will share the machine at low parallelism meanwhile.

## 2026-10-26 22:21 JST
Intent (Claude, fullscan): Method A on v20_embed_nagara_dz4 (peer request).
- Input: e07-g4-hypernuclei/data/images/v20_embed_nagara_dz4 (100 ev).
- Output: results/sim_eval/v20_embed_nagara_dz4_methodA_{production,
  relaxed}.csv. Same scratch scripts as v19; no repo code changes.
- Control: reuse v19_bgonly_nagara_dz4 (same views, same seed).
- Runs alongside B' on v19 dz4 (6 CPU workers).

## 2026-10-26 22:27 JST
Done (Claude, fullscan): two-grain toy for dog3d (Codex round 12).
- scripts/toy_twograin.py (new, owned by fullscan). Imports the sim
  repo's render/calibrate read-only under the alias "simmodule".
- Output: results/pointcloud_eval/toy_twograin/toy_twograin.csv.
- v19 optics: DoG response barely drops at +-1 slice, so dog3d z
  resolution is ~+-1 slice. Cross-grain suppression only within 3 px
  xy and 2 slices (near-vertical tracks, beam). Mean grain found 100%
  at K=2, 88% at K=3. K=2 proposed as primary, pending graphdet cost.
Next: graphdet stage 1/2 cost on tune events (after Method A v20).

## 2026-10-26 22:37 JST
Intent (Claude, fullscan): merge-aware metrics and dog3dz, tune set.
- scripts/eval_pointcloud.py (owned): new columns xrecall_<class>,
  close_frac/close_recall/close_xrecall (each hit credited to its
  nearest grain's track only), dz_abs_med/dz_bias/dz_n (isolated
  grains). New variant dog3dz (5-slice least-squares depth fit) and
  --dog-k. ridge_response/line_mask unchanged.
- Run: v19_synth_tune_dz4 (10 ev), K=3 {classifier, otsu_rand, dog3d,
  dog3dz} and K=2 {dog3d, dog3dz}.
- Output: results/pointcloud_eval/v19_tune_x/ (tags k3_, k2_).

## 2026-10-26 22:41 JST
Done (Claude, fullscan): Method A on v20_embed_nagara_dz4, 100 events.
- results/sim_eval/v20_embed_nagara_dz4_methodA_production.csv (77023
  rows), ..._relaxed.csv (89854 rows). v19 had 77052 / 89862.
- Control: v19_bgonly_nagara_dz4_methodA_*.csv (same views).

## 2026-10-26 22:42 JST
Intent (Claude, fullscan): graphdet stage 1/2 cost and track quality.
- scripts/graphdet_pointcloud.py (new, owned). Input: v19_synth_tune_dz4
  ev0000-ev0002; variants production (classifier export), dog3d K=2/3,
  dog3dz K=2. 8 workers, one variant at a time (B' uses 12).
- Output: results/pointcloud_eval/graphdet/.

## 2026-10-26 22:53 JST
Done (Claude, fullscan): scripts/grain_depth_profile.py (new, owned;
peer request). Truth-free depth profile of isolated dog3d grains.
- Real eval background V00001531: FWHM median 7.2 slices, profile at
  +-4 slices 0.69/0.74. v19_synth_tune ev0000: 5.6 slices, 0.32/0.35.
  Real grains fade more slowly than synthetic, not faster. Caveat:
  near-vertical beam tracks also pass the isolation test.

## 2026-10-26 23:35 JST
Done (Claude, fullscan): tune-set metrics and graphdet stage 1/2 cost.
- results/pointcloud_eval/v19_tune_x/, results/pointcloud_eval/graphdet/.
- Per view: production ~190 s total, dog3dz K=2 ~220 s. Background
  tracks >=50% reconstructed: production 0.002, dog3dz K=2 0.74.
- Provisional: primary dog3dz K=2, sensitivity dog3d K=3; recheck on
  v21 optics. Details in analysis-note.md.

## 2026-10-26 23:42 JST
Intent (Claude, fullscan): Codex round 13 scoring fixes, tune rerun.
- eval_pointcloud.py: depth error now grain-side on a common isolated
  set (dz_abs_med/p90, dz_bias, dz_miss); fit_flat/fit_clip for dog3dz.
- graphdet_pointcloud.py: --z-um (detector z scale), per-track rec_best
  (single best polyline), polyline main_frac, fake count/length, peak
  RSS of the whole process tree.
- Runs: eval on v19_synth_tune_dz4 (10 ev) -> results/pointcloud_eval/
  v19_tune_x2/; graphdet on ev0000-0002, {production, dog3d K3/K2,
  dog3dz K2} x {z 3.0 (MATLAB), 3.8 um} -> results/pointcloud_eval/
  graphdet2/. Timing is contended by B'; clean timing after B'.

## 2026-10-27 02:34 JST Note (Claude, fullscan): plan after peer depth-width study
- Peer (sim): no v21; v19 stays the model for tune/eval. Synthetic
  isolated grains have ~15% narrower depth response than real, so
  synthetic z precision (dz_abs_med/p90) is optimistic; real views have
  fewer compact isolated grains (26% vs 43%).
- Consequence for fullscan: no retune of FIT_HALF or z-merge for v21.
  v19 tune stays the development set; v19_synth_eval2_dz4 is evaluated
  once, after the acceptance criteria are written down, and is then the
  held-out result. z precision from synth is reported as an optimistic
  bound; the real-vs-synth depth FWHM gap is quoted next to it.
- Housekeeping: the single_dz4 redo copy job stalled on an interactive
  cp prompt; the files were already identical, the cp was killed.

## 2026-10-27 02:54 JST Done + intent (Claude, fullscan): round-13 reruns, graphdet fix
- Done: v19 tune rerun -> results/pointcloud_eval/v19_tune_x2/;
  graphdet ev0000-0002 x {production, dog3d K3/K2, dog3dz K2} x z
  {3.0, 3.8} -> results/pointcloud_eval/graphdet2/ (contended timing).
  Summary in analysis-note.md (this time).
- Bug: graphdet_pointcloud polyline purity treated negative instance ids
  (background tracks) as 'no owner', so fake_frac/main_frac in
  graphdet2 are invalid (track-side rec_frac/rec_best are fine). Fixed,
  vectorised, polylines now saved (_polys.npz); quality()/load_polys()
  for re-scoring. eval_pointcloud is unaffected.
- Intent: after B' (v19_embed_nagara_dz4) finishes, rerun the same 24
  graphdet cases sequentially without contention ->
  results/pointcloud_eval/graphdet3/ (clean total_s / RSS, fake and
  main_frac). Owned: scripts/graphdet_pointcloud.py,
  scripts/eval_pointcloud.py, results/pointcloud_eval/{v19_tune_x2,
  graphdet2,graphdet3}/.

## 2026-10-27 03:02 JST Done + intent (Claude, fullscan): Codex round 14, scorer v3
- Codex 14: agrees dog3dz K2 primary; fix the scorer before freezing.
  rec_best split support between overlapping polylines (nearest-only
  assignment) -> now each polyline's grains counted independently
  (sparse pair search). Added run_best, n_frag50, main_share_all
  (length-weighted, unmatched in the denominator), {bg,sig}_cov_grains.
  graphdet3 (queued after B') picks this up; polylines are saved.
- Checks on tune: dog3dz z shift moves hits out of the +-1 slice box
  for 2.5% of hits and in for 6.9% (all tracks; signal 45 out / 92 in)
  - the lost short track is a real but net-minority failure mode.
  Background tracks are fragmented at stage-2 output (dog3d K3 ev0000:
  polyline length median 20 um, n_frag50 median 13; 4 pieces even for
  20-50 grain tracks); production comparison comes with graphdet3.
- Plan per Codex: criteria at z 3.8 (3.0 as compatibility); graph
  detector for dog3dz K2 and production on all 10 eval2 views, dog3d K3
  on 3. Owned files unchanged from the previous entry.

## 2026-10-27 06:13 JST Done (Claude, fullscan): B' on v19_embed_nagara_dz4
- results/sim_eval/v19_embed_nagara_dz4_bprime.csv (100 events) and .done written; peer notified. graphdet3 now runs without contention.

## 2026-10-27 06:42 JST Intent (Claude, fullscan): B' on v20_embed_nagara_dz4 (peer request)
- Queued after graphdet3 (24 cases), nice 19. Input: e07-g4-hypernuclei/data/images/v20_embed_nagara_dz4 (100 ev). Output: results/sim_eval/v20_embed_nagara_dz4_bprime.csv + .done. ~7 min/event, ~12 h.

## 2026-10-27 11:26 JST Note (Claude, fullscan): queue fix
- The wait-for-B' loops (pgrep -f on the B' command) matched their own shell, so graphdet3 never started. Killed; graphdet3 started directly (~2 h, results/pointcloud_eval/graphdet3/). v20 B' still queued behind it (nice 19, same sim_bprime.py as v19, cell 6).

## 2026-10-27 11:30 JST Done (Claude, fullscan): sim figure in README (user request)
- scripts/sim_figure.py -> docs/figures/sim_to_image.png: v19_embed_nagara_dz4/ev0021, Geant4 tracks (plane, side), grains, grains through the optics (Renderer, v19 model), dataset slice on the real background, min projection. Reads the sim repo only.

## 2026-10-27 12:54 JST Intent (Claude, fullscan): v19 eval2, criteria frozen
- Criteria frozen in analysis-note.md (this time) before any eval2 output.
- Runs on e07-g4-hypernuclei/data/images/v19_synth_eval2_dz4 (10 ev): eval_pointcloud {classifier, otsu_rand, dog3d, dog3dz} K3 and {dog3d, dog3dz} K2 -> results/pointcloud_eval/v19_eval2/; graphdet z 3.8 {production, dog3dz K2} x 10 ev, {dog3d K3} x 3 ev, z 3.0 {production, dog3dz K2} x 3 ev -> results/pointcloud_eval/graphdet_eval2/. Runs alongside v20 B' (nice 19).

## 2026-10-27 15:30 JST Done (Claude, fullscan): v19 eval2 verdict
- Frozen criteria applied once to v19_synth_eval2_dz4 (10 views); eval2 is now spent. Details in analysis-note.md.
- dog3dz K2 passes (a) bg xrecall >= 4.17x classifier, per-hit >= 1.66x otsu_rand; (b) stratum loss below classifier (short 0.474), signal total loss 3 vs 22; (e) dz p90 <= classifier 10/10, |bias| <= 0.017. On grains both detect, |dz| median 0.76 -> 0.60 but p90 equal (1.36): the p90 gain comes from which grains are found.
- Fails (c) fake length per view, median ratio 2.91 vs production (limit 2; ~3x in the 8 sparse views), and (d) max total_s ratio 2.53 (limit 2.5; median 1.79, v20 B' running alongside). The rest of (c) passes: sig best_good 0.419 vs 0.174, bg good 0.743 vs 0.002, main_share_all 10/10, main_frac -0.06.
- My error: the freeze note's "fake length 1.54x on tune" was the pooled ratio; per-view median on tune was already 3.18. Criteria not rewritten; counted as fail.
- Conclusion: better point cloud, but no production replacement. Next: tune stage-2 fake suppression for a denser cloud on v19 tune; a fresh unused set will be needed for the next held-out check.

## 2026-10-27 16:05 JST Intent (Claude, fullscan): E07 z scale 3.8 um (user approved)
- User approved switching the graph detector's E07 z scale to the 3.8 um/slice central value. MATLAB_Z_SCALE (3.0/0.29) stays: it is right for the MATLAB reference simulation and the work1.mat checks depend on it.
- Owned files: module/graphdet/config.py (E07_Z_SCALE 1.5/0.29 -> 3.8/0.29, comment fixed, new E07_SLICE_UM), scripts/graphdet_specials.py and scripts/graphdet_pointcloud.py (default to E07_Z_SCALE), README.md, STATUS.md.
- The running v20 B' (sim_bprime.py, imported before the change) keeps 3.0/0.29, so it stays comparable with v19 B'.

## 2026-10-27 16:40 JST Intent (Claude, fullscan): stage-2 fake suppression, tune runs
- User approved: tune the graph detector side so the denser dog3dz cloud does not produce ~3x fake polyline length; production replacement deferred.
- Runs: graphdet_pointcloud.py {production, dog3dz K2} z 3.8 on v19_synth_tune_dz4 ev0003-ev0009 (ev0000-0002 already in graphdet3) -> results/pointcloud_eval/graphdet_tune10/. Two at a time, workers 8, alongside v20 B' (nice 19).
- Analysis of fake polylines (purity < 0.3) by length, hit support and grain response, to design a polyline filter or stage-1/2 settings; tune only. eval3 (v19_synth_eval3_dz4 / v19_embed_eval3_dz4) stays unopened until criteria are frozen again.
- Owned files: scripts/graphdet_pointcloud.py (filter option to come), results/pointcloud_eval/graphdet_tune10/.

## 2026-10-27 16:22 JST Intent (Claude, fullscan): batch is_a_line3 in stage 2 (speed, same output)
- Time correction: my entries headed 16:05 and 16:40 today were written at about 15:50 and 16:00 (guessed clock, not checked). Content unchanged.
- Profile (tune ev0001 dog3dz, z 3.8): stage 2 249 s under cProfile, of which is_a_line3 135 s over 6.0M calls from _chain_segments (one call per candidate).
- Plan: add a vectorised is_a_line3_batch in module/graphdet/geom.py and call it from _chain_segments in module/graphdet/integrate.py. Must give the same polylines: checked against the scalar path on real dog3dz/production views, plus check_polylines_reference.py and tests/test_graphdet.py.
- Owned files: module/graphdet/geom.py, module/graphdet/integrate.py, tests/test_graphdet.py (a batch-vs-scalar test).

## 2026-10-27 17:02 JST Intent (Claude, fullscan): polyline support-gap filter
- Tune result (10 views, dog3dz K2, z 3.8): dropping polylines whose longest stretch without a dog3dz hit (2 px x 1.5 slice box) exceeds a fraction of their length cuts fake length to 1.57x production (median; max 1.95) at 0.4, with sig best_good 0.344 (unfiltered 0.366, production 0.097) and bg good 0.528 (production 0.002). Hit-count cuts cost more signal. 0.45 being scored for margin.
- New module/graphdet/support.py (sampling, unsupported fraction, filter); scripts/graphdet_pointcloud.py gets --max-gap-frac (tag _g<frac>, filter time in total_s). Not wired into graphdet_specials.py (production unchanged).
- Owned files: module/graphdet/support.py, module/graphdet/__init__.py, scripts/graphdet_pointcloud.py, tests/test_graphdet.py, README.md.

## 2026-10-27 17:32 JST Intent (Claude, fullscan): eval3 run, criteria frozen
- Criteria frozen in analysis-note.md (17:31 entry) before opening eval3. Primary dog3dz K2 + support-gap filter F 0.4 (module/graphdet/support.py), z 3.8; F 0.45 reported only.
- Inputs: e07-g4-hypernuclei/data/images/v19_synth_eval3_dz4 and v19_embed_eval3_dz4 (10 ev each).
- Phase 1 (v20 B' keeps running): eval_pointcloud {classifier, otsu_rand, dog3dz} K2 on synth, {classifier, dog3dz} K2 on embed -> results/pointcloud_eval/v19_eval3/; graphdet_pointcloud {production, dog3dz unfiltered} on both sets, two at a time -> results/pointcloud_eval/graphdet_eval3/.
- Phase 2 (timing): v20 B' paused with SIGSTOP (resumed by trap), sequential {production, dog3dz --max-gap-frac 0.4} on synth, AB then BA per view -> results/pointcloud_eval/graphdet_eval3_timing/{r1,r2}/. B' finishes about 1 h later than it would have.

## 2026-10-27 21:36 JST Result (Claude, fullscan): eval3 verdict
- Frozen criteria (analysis-note 17:31) applied; eval3 is now used up. Details in analysis-note 21:36.
- Point cloud dog3dz K2: (a), (b), (e) and embed all pass.
- Graph detector dog3dz + F 0.4 fails. synth sig best_good 0.326 vs needed 0.335 (prod 0.135) and vs filter-cost floor 0.332 (unfiltered 0.382). embed: filter loses 5 signal tracks (limit unfiltered 0 + 3). Fake ratio 1.24, timing 0.97x median, RSS 1.25x pass.
- All filter-lost signal tracks are short (6-39 grains). A fractional gap cut hits short tracks; next is an absolute-gap or short-exemption rule, designed on tune, checked on a new unused set (eval4). F 0.45 is not adopted, as frozen.
- v20 B' was resumed after the timing phase.

## 2026-10-27 21:48 JST Intent (Claude, fullscan): short-sparing gap rule, design on tune + embed_nagara
- eval4 (v19_synth_eval4_dz4 / v19_embed_eval4_dz4, from the peer) stays closed until the criteria are frozen.
- Design data: tune (existing dog3dz unfiltered polys) re-scored with rules "drop if fraction > F and absolute gap > G" and absolute-gap-only (scratch rescore_G.py, no new detector runs).
- Extra signal-rich design set: graphdet_pointcloud {production, dog3dz unfiltered} on v19_embed_nagara_dz4 ev0000-ev0009, two at a time -> results/pointcloud_eval/graphdet_nagara/. v20 B' keeps running (nice 19).
- Owned: results/pointcloud_eval/graphdet_nagara/, scratch only. No module change until a rule is chosen.

## 2026-10-27 23:32 JST Result (Claude, fullscan): v20 B' done
- results/sim_eval/v20_embed_nagara_dz4_bprime.csv (100 events) and .done marker written; peer notified.

## 2026-10-27 23:51 JST Intent (Claude, fullscan): salvage of dropped polylines, scorer fix, re-score
- Design result (scratch): drop at F 0.4, then keep the supported pieces of dropped polylines (cut at unsupported runs > 10 px, pieces >= 10 px). Added to module/graphdet/support.py (supported_pieces, filter_polylines(salvage=True)) and graphdet_pointcloud.py --salvage (tag _g0.4s). eval4 still closed.
- Codex round 17: the scorer's sample() double-counted shared vertices and its density depended on vertex count, so dense pieces were over-weighted. Fixed: scoring samples now sit at fixed z-scaled arc-length steps along each polyline (vertex-count invariant, unit test). The filter's own sampling is unchanged.
- This changes every graphdet quality number. All methods (production, unfiltered, drop, hybrid) on tune and nagara are re-scored from the saved polylines with the new scorer before choosing; old json values are not mixed in.

## 2026-10-28 00:10 JST Intent (Claude, fullscan): B' background-only control (peer request)
- B' with the same settings as v20 (MATLAB config, z_scale 3.0, classifier export, cell 6) on the 100 unmodified real background views (truth.json background_view of v20_embed_nagara_dz4), same event names -> results/sim_eval/v19_bgonly_nagara_dz4_bprime.csv + .done. Scratch sim_bprime_bg.py, nice 19; paused during any timing phase.

## 2026-10-28 00:17 JST Intent (Claude, fullscan): eval4 run, criteria frozen
- Criteria frozen in analysis-note.md (00:16 entry) before opening eval4; code f151e8a. Primary dog3dz K2 + F 0.4 + salvage C10 L10, z 3.8; new short-track (<15 um) stratum check.
- Inputs: e07-g4-hypernuclei/data/images/v19_synth_eval4_dz4 and v19_embed_eval4_dz4 (10 ev each, short-track enriched).
- Phase 1 (bg-only B' keeps running at nice 19): eval_pointcloud -> results/pointcloud_eval/v19_eval4/; graphdet_pointcloud {production, dog3dz unfiltered} on both sets -> results/pointcloud_eval/graphdet_eval4/.
- Phase 2 (timing): bg-only B' paused (SIGSTOP), {production, dog3dz --max-gap-frac 0.4 --salvage} AB/BA -> results/pointcloud_eval/graphdet_eval4_timing/{r1,r2}/, then B' resumed.
- Phase 3: re-score from saved polylines (scratch rescore_v2.py) for production, unfiltered, drop, hybrid.

## 2026-10-28 09:06 JST Result (Claude, fullscan): eval4 verdict, B' bg-only done
- eval4 (frozen criteria, analysis-note 00:16, code f151e8a): all items pass for dog3dz K2 + F 0.4 + salvage C10 L10. synth sig best_good 0.511 (prod 0.159, unfiltered 0.534), fake ratio median 0.94 (max 2.02), timing 0.84x median, RSS 1.26x, short <15 um best_good 36/48 (unfiltered 38/48); embed 0.506 (prod 0.217), lost 2 (prod 27), short 32/46 (34/46). Details in analysis-note (2026-10-28 09:06 entry). eval4 is used up; conclusion limited to the short-track-enriched v19 set.
- B' background-only control finished: results/sim_eval/v19_bgonly_nagara_dz4_bprime.csv (100 events) + .done.
- Next for fullscan: real-data checks before any production switch.

## 2026-10-28 09:17 JST Intent (Claude, fullscan): real-data check A, specials_x20
- User approved real-data checks; plan discussed with Codex (round 18). No pass/fail for a production switch from 7 events; worse ranks are alarms to inspect, not criteria.
- graphdet_specials.py extended: --variant dog3dz (3-D DoG hits of the 80-slice window), --max-gap-frac/--salvage (parent ids and cut ends saved), rank with stage-z (old) and developed-depth z (slice diff x 3.8 um <= 30 um), top-K, random-position control (1000 positions, fixed seed), prongs at the matched branch point (distinct parents), branch points near cut ends. supported_pieces(with_parent=True) added.
- Runs, sequential, z 3.8: production (classifier export, fixed cell 6) and dog3dz K2 + F 0.4 + salvage on the 7 E07 events with GT (D005 D013 IBUKI IRRAWADY MINO T004 T011) and KISO, NAGARA (E373, reported separately) -> results/graphdet_specials_real/.
- Then overlay crops around the GT vertex (thin z range, min projection, raw panel without overlay) for inspection. Part B (real fullscan views, blind human review) follows after this.

## 2026-10-28 09:31 JST Result (Claude, fullscan): real-data check, dog3dz rejected
- On real E07 images dog3dz fails: real tracks look like continuous dark streaks, not resolved grains; DoG local maxima sit sparsely on streaks (0.69 hits per streak px after z suppression vs production 2.30) while isolated dark dots become hits, and stage 2 joins them into a forest of straight polylines (T011: 4.16 M px vs 1.18 M px, GT rank at chance). v19 renders tracks as grain chains, so eval2-4 passes do not transfer. Figures: results/graphdet_specials_real/crops/. Details: analysis-note (2026-10-28 09:31 entry). Codex round 19 agrees.
- Decision: dog3dz + hybrid dropped as a production candidate; production stays. Specials batch keeps running for the record.
- Next: compare streak-following point placement on a few real views only; ask the peer for track-appearance realism in the renderer.

## 2026-10-28 10:02 JST Intent (Claude, fullscan): point placement on streak-like signal (option 1, user approved)
- Check done: v19 vs v20 embed nagara ev0000-0004 (same backgrounds), hits per signal-track px: v19 dog3dz 0.10 / production 0.04, v20 dog3dz 0.11 / production 0.82. v20 signal behaves like real streaks; it is the design testbed for signal-side placement (not a representative eval base; Codex 20).
- Frozen design (before numbers). Design data: v20_embed_nagara_dz4 ev0000-0009. Candidates, all with the production grid export (weighted_grid_hits, cell 6, fog image as weight, components + skeleton), no z selection:
  P0 production (Otsu + remove_noise + classifier denoise); P1 Otsu + remove_noise, no denoise; D2/D3/D4 DoG response (sigma 1.2/3.0 on the fog image) > median + k robust sigma (k 2/3/4) + remove_noise + classifier denoise; R3/R4 ridge response (eval_pointcloud.ridge_response) > k robust sigma (k 3/4) + remove_noise + classifier denoise.
- Metrics: per signal track (cls 1-3), true path from grains ordered along the track and resampled every 0.5 um of physical arc length; coverage = fraction of samples with a hit within 3 px xy and 1.5 slices; p10 coverage, lost (coverage 0), longest uncovered run (um); strata length <15 um / >=15 um and steep (|dz|/length > 0.7); hits per view, max hits per region, sum N^2. Off-signal hits reported, not called false.
- Real check: visual crops on real fullscan views; holdout = 5 real E07 fullscan views drawn with a fixed seed from views not used as any embed background nor manual labels, looked at only after a candidate is chosen. A candidate must keep its advantage there (point placement on streaks) before any graphdet run.
- Outputs: scratch only (place_eval.py, place_*.csv, crops under results/graphdet_specials_real/crops/place_*).

## 2026-10-28 10:58 JST Result + intent (Claude, fullscan): placement design, candidate fixed before holdout
- Codex 21: coverage now on truth.json polylines resampled every 0.5 um of physical arc (slice = 4.0 um x 1.9 shrink); 93 tracks, short 35, steep 28. v20 embed ev0000-0009 (design).
- P0 production 697k hits/view, coverage 0.696 (p10 0.131, 1.5 px 0.570), short 0.983, long 0.522, steep 0.702. P0 thinned to 509k: 0.678. R3 ridge: 509k, 0.696, short 0.933 (loss at the ridge mask itself for 3.6-8 um tracks; long along-kernel). Composites: RS two-scale ridge (long kernel k3 OR short kernel sigma_along 4 px k4) 565k, 0.709 (p10 0.113, 1.5 px 0.606), short 0.956, long 0.560, steep 0.730; RU (R3 + production small components) did not help short (0.933). DoG masks worse at equal count.
- Rule fixed before the composites ran: best short coverage among hits <= P0 -> RS. RS is the candidate; nothing else changes before the holdout. Remaining deficit: short 0.956 vs 0.983, p10 0.113 vs 0.131.
- Next: holdout (5 seeded real views, scratch holdout_views.txt): P0 and RS hits, 8 random 128 px regions per view at random slices (fixed seed), blind A/B crops for the user (missed visible streaks / points off streaks / double columns or clumps; same/unclear allowed; 20% repeated blind). Outputs scratch + results/graphdet_specials_real/crops/holdout/.

## 2026-10-28 11:06 JST Intent (Claude, fullscan): holdout blind review published
- 48 blind A/B crops (40 + 8 repeats with A/B swapped) on the 5 holdout real views, P0 vs RS, published as a private artifact for the user (https://claude.ai/artifact/4oQPWYURrbPjY7jVUiKwn9); answers in its db collection ratings; key in scratch holdout_key.csv. Holdout hit counts: P0 696-754k, RS 546-594k per view.

## 2026-10-28 14:05 JST Result (Claude, fullscan): specials batch finished (record only)
- results/graphdet_specials_real/, all 9 events, z 3.8, physical rank (|dslice| x 3.8 <= 30 um), random-position control (1000, fixed seed). Columns: rank / random-median rank / fraction of random positions ranked at or above GT (lower is better).
- production: D005 214/5387/0.03, D013 362/3219/0.05, IBUKI 94/245/0.25, IRRAWADY 125/226/0.29, KISO 10/305/0.12, MINO 3/647/0.03, NAGARA 186/204/0.43, T004 746/3947/0.04, T011 2/23/0.08. Better than the random median 9/9, top 10 in 3/9, random fraction <= 0.05 in 4/9.
- dog3dz K2 + F0.4 + salvage: D005 4955/4592/0.64, D013 2038/2098/0.28, IBUKI 423/95/0.88, IRRAWADY 64/139/0.24, KISO 4/132/0.03, MINO 213/68/0.77, NAGARA 117/141/0.40, T004 1016/3334/0.15, T011 55/37/0.62. Better than the random median 5/9, top 10 in 1/9, random fraction <= 0.05 in 1/9. Total length 1.9-6x production.
- Confirms the 09:31 decision (dog3dz out, production kept) across all events. NAGARA and IRRAWADY/IBUKI are weak even for production (random fraction 0.25-0.43).

## 2026-10-28 14:04 JST Intent (Claude, fullscan): graphdet on v20_embed_tune_dz4, production vs RS (development)
- Independent of the pending blind review; development only, nothing decided from it. evalA stays closed.
- Inputs: ~/work/e07-g4-hypernuclei/data/images/v20_embed_tune_dz4 (10 events). Variants: production (classifier export, cell 6) and RS (frozen 10:58 definition: two-scale ridge mask + remove_noise + classifier, same grid export). z 3.8 (default), no support filter.
- Code: scripts/graphdet_pointcloud.py gets --hits-npz (precomputed hits in export coordinates, tag from the file) so the detector, scoring and outputs stay identical; README updated. RS hits are dumped by a scratch script that reuses place_eval.py's mask code. Module code untouched until the review.
- Outputs: results/pointcloud_eval/graphdet_v20tune/ (owned by me). Report sig best_good, short-track recovery, fake length, n_polylines, stage timings; rescore on truth polylines if grain scoring misleads for streaks.

## 2026-10-28 15:02 JST Result (Claude, fullscan): graphdet on v20 tune, production vs RS (development)
- results/pointcloud_eval/graphdet_v20tune/, 10 events, z 3.8, no filter. Per-view medians production vs RS: hits 749k vs 572k, stage 1 119 vs 45 s, stage 2 41 vs 26 s, polylines 31.2k vs 14.3k, off-signal length (includes real background tracks; workload, not precision) 2.86M vs 1.30M px (0.45x in every view).
- Signal, rescored on truth.json polylines (0.5 um arc samples, 3 px / 1.5 slices, good = best single polyline >= 0.5; scratch rescore_truth.py), 98 tracks: short <15 um (31) good 24 vs 27, lost 1 vs 1; long (67) good 30 vs 25, union 0.592 vs 0.561, frag50 median 2 vs 3, lost 1 vs 0. Total 54 vs 52; production-good/RS-bad 10, reverse 8. Grain scoring agrees (long 31 vs 24).
- Timing (serial, one event, CPU): export production 70 s, RS 143 s (current RS code also computes unneeded DoG/classifier passes). Stages 1+2 save ~90 s, so end-to-end RS is likely faster; not yet measured AB/BA.
- Codex 22: treat the long-track drop as a real concern until explained (it is partly union, partly fragmentation); draft evalA gates (pooled good >= production-3, lost <= production, both length strata good rate >= production-0.05, off-signal length paired ratio median <= 0.70 and every view <= 1.0, end-to-end time median ratio <= 1.0 AB/BA x2 incl. export, RSS max <= production); export speed-ups allowed before evalA if exported points are identical; any detection-changing fix is a new candidate needing blind re-review. Gates not frozen yet; evalA closed.
- Code: graphdet_pointcloud.py --hits-npz (README).

## 2026-10-28 15:06 JST Result (Claude, fullscan): holdout blind review, RS holds on real views
- User rated all 48 items (40 + 8 swapped repeats; median 14 s/item, no notes). Unblinded with scratch holdout_key.csv (tally_holdout.py, holdout_unblinded.csv). Each question asks which side is better (fewer misses / fewer off-streak points / fewer double columns or clumps).
- 40 originals, RS / P0 / same / unclear: missed 22 / 14 / 3 / 1 (sign test p 0.24); off-streak 26 / 9 / 3 / 2 (p 0.006); clumps 29 / 4 / 5 / 2 (p < 1e-5). Per view (RS minus P0 wins, missed/off/clump): V0 +8/+5/+4, V1 0/0/+1, V2 +3/+3/+5, V3 -1/+4/+8, V4 -2/+5/+7.
- Repeat consistency (method-level, A/B swapped): missed 7/8, off 6/8, clump 7/8.
- Reading: RS is cleaner on real streaks (fewer off-streak points and clumps) and not worse on misses. The gate set at 10:02 (RS keeps its placement advantage on real holdout views) is met. Open issue from tune: long-track fragmentation in graphdet (good 30 vs 25).

## 2026-10-28 15:15 JST Result (Claude, fullscan): tune diagnosis of the RS long-track drop = linking (z), not placement
- Codex 23: order agreed (diagnose on tune -> any graphdet-side fix -> freeze code and gates incl. long and short strata -> evalA once). Single rater acceptable for an internal gate but count 40 items, clustered in 5 views; the miss result (p 0.24) does not show "no extra misses", only fewer off-streak points and clumps. A graphdet-side change with identical placement needs no new placement review but is a new detection candidate.
- Scratch diag_long.py / diag_crop.py (hits recomputed with place_eval for P0 and RS, diag_hits_*.npz). Long tracks (67): truth-path hit coverage P0 0.592, RS 0.603 (longest gap 42.5 vs 43.7 um); polyline union 0.592 vs 0.561. On all 7 long tracks that flip good/bad, RS hit coverage is 1.0.
- The dropped tracks (ev0100/0101/0108 track 2, ev0108 183, 15-25 um near the vertex) have as many or more RS hits nearby (e.g. 49 vs 38). RS polylines follow them in xy (xy-only coverage 1.00) but at the wrong depth: median |dz| to the truth 1.1-2.5 slices vs 0.2-0.8 for production; coverage with dz <= 1.5 drops to 0.12-0.73. The z spread of hits around tracks is the same for both (|dz| > 1.5 slices 0.58 vs 0.59 within 2 px xy), so it is how the detector links/fits the hits near the vertex, not out-of-focus hits. Crops: results/graphdet_specials_real/crops/diag_ev0100_2.png, diag_ev0101_2.png.
- Next (tune only): look at stage-1 segments for these tracks to see why the fitted depth moves (which hits a segment takes when the clumps/double columns are gone; config thresholds tied to hit density).

## 2026-10-28 15:36 JST Result + intent (Claude, fullscan): ghost depth copies; RSz (RS + depth selection) on tune
- Stage-1 probe (scratch seg_probe.py): the dropped tracks are visible defocused on neighbouring slices. Both P0 and RS have ~31-35 hits at dz >= +2.5 slices around ev0100 track 2; P0's are scattered into short segments, RS's line up single file, so stage 1 builds one long ghost segment 2.9 slices deep over the whole track while the in-focus line is split, and stage 2 keeps the ghost. ev0101 track 2: RS 32 hits at dz >= 2.5 vs P0 1 (ridge fires on faint defocused streaks). Otsu acted as an implicit focus selection.
- Codex 24: fix on the placement side first. RSz = RS hits, then keep a hit only if its darkness (fog image = blurred - raw, background corrected, mean over 3x3 at the hit) is the maximum among RS hits within a tight xy radius on slices z +- k. Steep tracks shift tens of px per slice so a tight radius should protect them; check by dip.
- Tune only (v20_embed_tune_dz4): small grid k in {1, 2, 3} x radius in {2, 3} px; measure placement coverage on truth paths (long/short, dip strata, signed depth error of hits) then graphdet (same as 15:02) for the best one or two; truth-polyline scoring. Pick by a rule fixed now: best long-track good count with short good >= RS - 1 and placement coverage >= RS - 0.02.
- Then freeze RSz and run a new seeded blind review RSz vs P0 (and RS if cheap) on new positions in the 5 holdout views ("new-position validation on previously inspected views", not pristine holdout).
- Outputs: scratch (rsz_*.py/npz/csv), results/pointcloud_eval/graphdet_v20tune/ (new tags). No module or script edits.

## 2026-10-28 15:43 JST Result (Claude, fullscan): RSz failed; RS held as experimental pending a depth-precision decision
- Scratch rsz.py / rsz_grid.py (tune, 98 truth tracks, placement level). Darkness of RS hits near long truth paths vs depth offset: 22.2 at dz 0/+-1, 21.0/19.5 at -2/+2, 17-20 at +-3..5; hits reach +-5 slices (counts at +-3 ~70% of dz 0). The depth response is broad; per-hit darkness cannot pick depth.
- Per-hit z selection k1 r2: 569k -> 231k hits, coverage 0.710 -> 0.660, off-depth share (within 2 px xy, |dz| > 1.5) 0.569 -> 0.511; larger k/r worse. Stack collapse (adjacent-slice links within r -> darkness-weighted mean): r1.5 292k, 0.689, 0.552; r2 188k, 0.617, 0.511. P0 off-depth share 0.577, same as RS: P0 is equally ghosted, its hits just do not form clean ghost lines. RSz dropped.
- Polyline rescoring of the 15:02 runs at other depth tolerances (xy 3 px), production vs RS: 1.5 slices long good 30 vs 25, short 24 vs 27; 2.5 slices 34 vs 30, 26 vs 28; 4 slices (= 30 um physical, graphdet_specials vertex tolerance) 35 vs 34, 27 vs 29.
- Codex 25: stop RSz; keep RS experimental, do not replace P0. The 4-slice view was chosen after seeing tune, so 1.5 slices stays primary unless the downstream need is confirmed independently; if confirmed, 4 slices primary with 1.5 as a guardrail and the post-hoc choice disclosed; set margins from acceptable downstream harm, not from the observed loss. Taken to the user as a judgment call. A graphdet-side per-polyline depth refit is the remaining untested fix.

## 2026-10-28 16:49 JST Proposal (Claude, g4-hypernuclei): A + darkness-ranked B' union rule and its evaluation (to be frozen)
- User decision: darkness-ranked B' goes into production as a complement to method A (candidate union), not a replacement. Status until the gate below passes: "selected for integration".
- Placement: production (P0, classifier export, cell 6, z 3.8). B' is frozen on P0; if a new placement is adopted later, B' is re-run and re-checked on it, never mixed.
- Union rule (frozen as written):
  - all production method-A candidates of the view (production cuts, ~770/view), plus
  - the top K = 770 B' branch points of the view by darkness (g4 module/rankstudy.py local_darkness: background-subtracted minimum projection over +-3 slices, Gaussian background of sigma 8 px minus the projection, mean over the 13 x 13 px square around the point clipped at the image edge; ties broken at random, seed 0), from the same view image;
  - no refill after grouping. Grouping, for inspection only: a B' point joins the nearest A candidate (3-D distance, then the first A in file order) within 2 um in XY and 2 um of A's z_best (developed space). Every member keeps its coordinates, depth representation and provenance. Recovery is always scored on the ungrouped union, so grouping cannot lower it.
- Evaluation sets (g4 side, generated 2026-10-28 from data/run_evalU.sh; nobody has looked at any results). Before scoring, the manifests are checked: 100 distinct views, identical event/view pairs across the three sets, no view shared with earlier image sets:
  - v20_embed_evalU_dz4: 100 fresh Geant4 events (124-227 minus the eval4 events), one eval-split real view per event, distinct and not used by any earlier image set. Primary.
  - v19_embed_evalU_dz4: the same events and views, v19 signal model (grain chains). Signal-appearance sensitivity.
  - v20_embed_evalU_dz3.6: the same events and views at dz 3.6. Step bracket.
  - Background control: A and B' on the 100 original real views (same as the background_view entries of the truth files), with the same selection and K.
  - evalA_dz4 (10 events) stays reserved for the fullscan placement gate; the union does not use it.
- Runs needed (fullscan side): production A + graphdet B' on v20 dz4 (100 views), on the 100 real views, on v19 dz4 (100) and on v20 dz3.6 (100). That is 400 graphdet runs, ~37 h serial at 5.6 min/view. If the budget is short, the order is v20 dz4 + real, then v19, then dz 3.6.
- Run completeness: every one of the 400 runs needs a done marker or log line from the fullscan side. An event without candidate rows then counts as an empty view (unionstudy keeps it and prints how many there are per file), never as a dropped event.
- Scoring: g4 `./run.py unionstudy` (module/unionstudy.py, g4 commit ea4a8e4, before any evalU result). One-to-one greedy matching, developed-space distances, inclusive depth convention for A; edge convention reported alongside.
- Primary endpoint: capture vertex within 12 um, inclusive. G = (union - A)_embedded - (union - A)_real, paired per event.
- Gate: lower bound of the 95 % paired-bootstrap interval of G > 0 on v20_embed_evalU_dz4. Reported, not gated: A finds lost in the union (greedy one-to-one matching is not monotonic), LL decay vertex and LL event at 6 / 12 um, rescues of A misses, candidates/view raw and grouped, A-B' overlap, edge convention. The v19 and dz 3.6 results are given as a signal-appearance / step sensitivity envelope; they are not a calibrated systematic. An inconclusive result stays inconclusive: no retuning on evalU.
- Development reference (already seen, not evidence for the gate): v20_embed_nagara_dz4, 100 events. Capture at 12 um inclusive: A 51 % (real 33 %), union 71 % (real 34 %), G +19 % [+12, +27]. LL event at 12 um: A 23 %, union 54 %, G +31 % [+21, +40]. On the special events re-run at z 3.8, darkness still puts a branch point within 6 um XY / 30 um z into the top 770 in 7 / 9 events.
- Caveats: real-view matches measure accidental recovery, not purity. The excess can include signal-induced changes to background branch points. The streak gap means neither v19 nor v20 is known to bound the real signal appearance. The cost of B' is the graphdet run itself (~5.6 min/view), not the ranking.

## 2026-10-28 16:51 JST Review + Intent (Claude, fullscan): union inputs on evalU
- Review of the 16:49 proposal: no objection; fullscan accepts the run list and priority. Notes for the frozen text:
  - The development reference (v20_embed_nagara_dz4 B' and the v19_bgonly control) was run with MATLAB_CONFIG, z_scale 3.0/0.29. The evalU runs use the frozen P0 graphdet setting, z 3.8 (E07_Z_SCALE, same as graphdet_specials), so the reference is not the same configuration. The gate rests on evalU only, so this is a disclosure, not a change.
  - Empty vs missing: each run writes `<name>_events.csv` with one row per finished event (n_methodA, n_bprime, hits, seconds); an event listed there with no candidate rows is an empty view. `<name>.done` is written only when every event of the set is listed. Please read the events file in unionstudy rather than inferring events from candidate rows.
  - Real views: one run on the background_view of v20_embed_evalU_dz4 (identical views across the three sets), named `v20_embed_evalU_dz4_real_*`. If the manifest check finds the views differ between sets, tell me and I run the others too.
- New repo script scripts/union_inputs.py (method A production cuts as rank_specials + B' P0: classifier export, cell 6, z 3.8, MATLAB constants otherwise; restartable). Smoke test on v20_embed_nagara_dz4 ev0000 (scratch): method A identical to the existing CSV (max diff 3e-14); B' 31279 points at z 3.8 vs 30569 at z 3.0; 55 s + 436 s per event.
- Runs, after the peer's "sets verified" ping: v20_embed_evalU_dz4 and its --real run, then v19_embed_evalU_dz4, then v20_embed_evalU_dz3.6; two processes at a time, nice 19, 12 workers each. Outputs results/sim_eval/<set>[_real]_{methodA_production,bprime,events}.csv + .done. Paused (SIGSTOP) during any timing phase of mine. I do not open or score the outputs.
- Owned: scripts/union_inputs.py, those outputs.
- 17:12 peer verified v20_embed_evalU_dz4 (100 events, 100 distinct unused views, dz 4.0); v20 dz4 and its --real run started (logs in scratch). v19 and dz 3.6 wait for their own 'verified'.

## 2026-10-28 18:47 JST Progress (Claude, fullscan): RS in the module, evalA gate draft
- User decision on the downstream depth need: "30 um is quite large, but try with it first" -> evalA primary depth tolerance 4 slices (30 um physical), 1.5 slices as guardrail, post-hoc choice disclosed.
- Code: module/ridge_mask.py + export_hits_grid(mask="rs") (RS export without the unneeded DoG/union passes; exported points array_equal to the frozen scratch dump on all 10 tune events, 178-253 s/event under load); graphdet_pointcloud.py --variant rs (end-to-end timing includes export and classifier training, as production); scripts/rescore_truth_polylines.py (repo port of the truth-polyline scorer + gate; reproduces the tune numbers exactly).
- Codex 26: guardrail at 1.5 slices should be pooled >= production - 3 and long rate >= production - 0.05 (not -6 / -0.10, which sat just outside the tune loss); add completeness checks (40 runs, same truth tracks, finite values, r1/r2 polylines identical), empty-polyline handling and a non-zero exit on FAIL. All applied. SIGSTOP the whole process group of other jobs during timing.
- With that guardrail the tune data itself fails (long rate at 1.5 slices 0.448 vs 0.373, -0.075). Taken to the user: freeze as is and run evalA (likely FAIL), or try the graphdet-side per-polyline depth refit on tune first. evalA still closed; nothing frozen yet.

## 2026-10-29 14:43 JST Result + Intent (Claude, fullscan): union adopted; graphdet depth refit on tune
- Union gate (peer, frozen rule, unionstudy g4 8b13fdd, scored once): v20_embed_evalU_dz4 capture 12 um inclusive union 72% vs A 61% (real 35% vs 33%), G +9% [+3, +15], 11 rescued, 0 A finds lost; 6 um G +10% [+5, +16]; LL decay 12 um G +10% [+4, +18]; LL event 52% vs 36%, G +13% [+6, +21]. Half the dev reference (+19%), mostly because A alone did better. Union moved to adopted in STATUS.md / pipeline.md; the merge code does not exist yet (next fullscan task after this). v19 / dz 3.6 inputs running (sensitivity envelope).
- User chose (evalA): try a graphdet-side per-polyline depth refit on tune before freezing anything. Placement unchanged (RS), so no new blind review; it is a new detection candidate. Design on v20_embed_tune_dz4 only, from the saved r 15:02 polylines and hits (scratch); evalA stays closed. Owned: scratch only until a rule is chosen.

## 2026-10-29 15:12 JST Intent (Claude, fullscan): evalA frozen and run
- Depth refit designed on tune (module/graphdet/depthrefit.py): whole-polyline z shift up to 5 slices to the darkest depth, gain compared on samples inside the stack at both depths, shift only if gain > G. Tune RS long good at 1.5 slices for G 0/1/1.5/2/3/4: 28/30/31/30/29/26 (no refit 25, production 30); G 2 = middle of the plateau. Duplicate removal lost coverage, not used. No effect on production. Off-signal length unchanged. Codex 27: agreed (G 2, new detection candidate without new placement review); its two code fixes (invalid own depth -> no shift, gain on common samples; full json/npz manifest check) are in.
- Frozen (analysis-note 2026-10-29 15:12, code 49c7459): candidate --variant rs --depth-refit 2 vs --variant production on v20_embed_evalA_dz4; scripts/placement_gate_ab.sh (AB/BA x2) -> results/pointcloud_eval/evalA/{r1,r2}; scored by rescore_truth_polylines.py --compare production_z3.8 rs_z3.8_rf2. Gates: 4 slices pooled >= -3, lost <=, both strata >= -0.05; 1.5 slices pooled >= -3, long >= -0.05; off-signal median <= 0.70 and every view <= 1.0; time median ratio <= 1.0; RSS max <= production.
- During the timing runs (~3 h) the union input runs (union_chain process group) are SIGSTOPped and resumed after. Owned: results/pointcloud_eval/evalA/.

## 2026-10-29 15:53 JST Intent (Claude, fullscan): union merge code
- module/pipeline/union.py (the frozen 16:49 rule: all A + top 770 B' by local darkness, definitions copied from g4 module/rankstudy.py: FFT Gaussian background, +-3 slice minimum projection, 13 x 13 mean, tie seed 0), scripts/union_candidates.py (sim sets, from union_inputs outputs), scripts/fullscan_bprime.py (B' per full-scan view, one CSV each, restartable), scripts/fullscan_union.py (A from results/vertex_v7 merged across slices as rank_specials + top B' -> results/fullscan_union/union.parquet).
- Check after the evalA timing phase: my top-770 selection vs g4 rankstudy (run in its own process) on v20_embed_evalU_dz4 events (already scored, selection only).
- Not launched: B' on all 2,025 full-scan views costs ~7 min/view (~10 days serial on e07-srv); taken to the user.

## 2026-10-29 17:25 JST Result (Claude, fullscan): evalA verdict FAIL
- Frozen gate (15:12, 49c7459) applied once; evalA used up. All 40 runs present, r1/r2 polylines identical. Outputs results/pointcloud_eval/evalA/ (gate.txt, rescore_tracks.csv).
- 4 slices: pooled good 51 vs 54 (pass), lost 0 vs 0, short (29) 0.931 vs 0.862 (-0.069, FAIL: 27 vs 25), long (60) 0.400 vs 0.483 (pass). 1.5 slices: pooled 40 vs 46, long 0.300 vs 0.367 (pass). Off-signal ratio median 0.449 / max 0.673, time ratio median 0.617, RSS max 10770 vs 9222 MB (pass).
- Short-track changes: RS+refit lost 3 (6.6, 13.4, 10.3 um; best 0.33 / 0.21 / 0.46), gained 1 (11.8 um).
- As frozen: RS stays experimental, production kept, no evalA-driven fixes. A future RS candidate needs a fresh unused set. Union runs resumed (SIGCONT) at the end of the timing phase.

## 2026-10-29 17:37 JST Result (Claude, fullscan): union code checked
- module/pipeline/union.py: darkness identical to g4 rankstudy given the same slice index (max diff 0.0, ev0124, 31k B' points). The top-770 differs by 4-7 points per view on evalU because B' points often sit on exact half slices and g4 derives the slice from a float32-based stage step; fullscan snaps to 1e-6 and rounds half to even. Peer informed.
- Full-scan path tested on one view (V00000000): fullscan_bprime 382 s (with the union runs at nice 19 alongside), 32,816 branch points; fullscan_union gives A 775 + B' 770. Not launched on all views (2,025 x ~6.5 min ~ 9 days serial on e07-srv): user decision.

## 2026-10-29 17:48 JST Intent (Claude, fullscan): user decisions; full-scan B' queued, RS closed
- User: run B' on all 2,025 full-scan views on e07-srv after the v19 / dz 3.6 union input runs finish; two processes (views 0-1012, 1013-2024), nice 10, 12 workers each, ~5-6 days. scripts/fullscan_bprime.py -> results/fullscan_bprime/<view>.csv (V00000000 copied from the identical smoke run). Queued by scratch fsb_chain.sh (waits for the union runs to exit). Then fullscan_union.py -> results/fullscan_union/union.parquet. Paused if a timing phase needs the CPU. Owned: results/fullscan_bprime/, results/fullscan_union/.
- User: RS closed. Production kept; RS (--variant rs, export_hits_grid(mask="rs")) and --depth-refit stay in the code as experimental options, no further development.
- 18:24 full-scan B' started (18:1x, ~390 s/view per process, ~4.6 days); fullscan_union.py queued to run automatically when both halves exit (scratch fsu_chain.sh). Logs in scratch fsb_a/fsb_b/fsu.log.

## 2026-10-29 20:41 JST Result (peer e07-g4-hypernuclei-e9, logged by Claude, fullscan): union sensitivity checks
- Same evalU views as the gate, scored once each; the lower bound stays above zero in both and no A find is lost.
- v19 signal appearance (v19_embed_evalU_dz4): capture at 12 um, inclusive, union 48% vs A 40% (real 35/33), G = +6% [+2, +11]; LL event G = +8% [+3, +14].
- dz 3.6 step (v20_embed_evalU_dz3.6): union 67% vs A 55% (real 35/32), G = +9% [+2, +16]; LL event G = +21% [+12, +31].
- Primary gate (v20 dz4) for reference: G = +9% [+3, +15]. Union adoption stands.
- Files: e07-g4-hypernuclei output/unionstudy_evalU_dz4_v19.txt, output/unionstudy_evalU_dz3.6_v20.txt. Peer has no heavy jobs running.

## 2026-11-01 18:53 JST Intent (Claude, fullscan): work while the user is away (until 11-09)
- User away until 11-09: "do what can be done". No judgment calls taken; downstream use of the full-scan union waits for the user.
- (1) Specials check of the union (new scripts/union_specials.py): the union rule applied to the 9 confirmed specials from saved inputs, no new heavy runs. A = results/specials_merged/<ev>__production.parquet (rank_specials dump), B' = results/graphdet_specials_real/<ev>_points.csv (variant production = P0, cell 6, classifier, z 3.8, 80-slice window around the true slice), darkness from the full stack. Reports, per event and source, whether a candidate matches the clicked vertex (xy 200 / 100 / 50 px, z within the span +-30 um as rank_specials), the A rank (n_tracks_max) and the B' dark_rank; also whether any B' point (before top-770) matches. Output results/union_specials.csv. Owned: scripts/union_specials.py, results/union_specials.csv.
- (2) When the full-scan union is built (automatic): check it (views 2,025, per-view A and B' counts, NaNs, A/B' overlap) and write results/fullscan_union/summary.txt; update STATUS, pipeline.md, README, analysis-note.
- Full-scan B' 1,635/2,025 at 18:48; expected to finish 11-02 evening.

## 2026-11-01 18:57 JST Result (Claude, fullscan): union specials check
- scripts/union_specials.py -> results/union_specials.csv. The union holds the clicked vertex in 9/9 at every tolerance (200 / 100 / 50 px, z span +-30 um), all through A (A alone 9/9); B'-only rescues 0. B' top-770 matches: 8/9 at 200 px, 7/9 at 50 px; KISO and NAGARA (E373) fall past 770 (dark rank 968-1755). B' ranks better than A on T004 (6 vs 13) and T011 (200 px: 17 vs 57).
- Caveat: B' is dense (10k-67k points per view), so chance matches are possible; specials are A-found events, so this set cannot measure the B' gain (evalU did).

## 2026-11-01 21:38 JST Intent (Claude, fullscan): stage-1 NaN fix; restart full-scan B' second half
- Full-scan B' second half (views 1013-2024) crashed at V00001866 (1,694/2,025 done): cKDTree "data must be finite" in integrate._EndpointIndex. Cause: in the stage-1 refinement (detectlseg.py) a segment whose endpoint 0 was shifted exactly onto endpoint 1 gets a zero direction (0/0), so endpoint 1 turns NaN while endpoint 0 stays finite; the final filter only dropped segments with NaN in endpoint 0.
- Fix (module/graphdet/detectlseg.py): drop a segment with NaN anywhere. A fully-NaN segment was already dropped and a partly-NaN one always crashed stage 2, so every view that ran before gives identical output. MATLAB would carry the NaN silently; this only affects the degenerate case.
- Restart: scripts/fullscan_bprime.py --first 1013 (skips finished views), same settings, log scratch fsb_b2.log. Re-arm the union build (scratch fsu_chain2.sh) to run fullscan_union.py then fullscan_union_summary.py after both halves exit. Owned files unchanged plus module/graphdet/detectlseg.py (this line).

## 2026-11-02 01:40 JST Note (Claude, fullscan): scripts/monitor-e07-srv.sh
- User request: a CLI view of e07-srv like the first row of Grafana's System dashboard, for a tmux pane. New scripts/monitor-e07-srv.sh (reads /proc and nvidia-smi, no root). Owned: that file.

## 2026-11-02 13:05 JST Result (Claude, fullscan): full-scan union built
- Full-scan B' finished (2,025/2,025, 11-02 ~12:55) and fullscan_union.py + fullscan_union_summary.py ran automatically: results/fullscan_union/union.parquet (131 MB) and summary.txt.
- 2,025/2,025 views; A 1,554,446 (per view 638-855, median 769), B' 1,559,250 (770 in every view); no non-finite positions; off-image A 20,238 (line crossings past the edge), off-image B' 0. B' within 50 px of an A candidate 92.4% vs 82.7% for random points (~120k B' rows farther than 50 px from any A).
- A count differs from vertices_merged.parquet (1,516,569) by the merge settings: the union merges per view with min_slices 1 (as rank_specials and the evalU rule), vertices_merged used min_slices 2, min_tracks 8.
- Peer e07-g4-hypernuclei-e9 invited to a read-only audit. Downstream use waits for the user.

## 2026-11-02 13:06 JST Result (peer e07-g4-hypernuclei-e9 audit, logged by Claude, fullscan): full-scan union audit
- Source: e07-g4-hypernuclei output/fullscan_union_audit.md (7016fc0), read-only.
- (1) Neighbouring views overlap by a fixed pixel step: VX+1 (+987.5, -2.6) px, VY+1 (-1.1, -987.4) px, within +-1 px over 1,972 pairs (coincident points and phase correlation). 52% overlap per axis (~4 views per location). view_x_mm steps 0.5 per view, while 987.5 px x 0.289 um/px = 285 um (factor 1.75). Claude: the full-scan JSONs carry no pixel scale (affine identity), and the 0.29 um/px in analysis-note rested only on "2048 px x 0.29 = 594 um ~ 0.5 mm step", which assumed no overlap. Either the stage step is ~286 um or the pixel is ~0.506 um. OPEN QUESTION for the user; nothing changed. It touches E07_Z_SCALE = 3.8/0.29, um tolerances and the peer's beam density.
- (2) Same place in two views: same-source point within 5 / 10 / 20 px: A 4.2 / 14.7 / 41.9% (chance 1.4 / 5.4 / 21.1); B' 26.1 / 43.3% within 5 / 10 px (chance 0.9 / 3.0). A candidates vary a lot between views; plate-level efficiency needs a cross-view merge (measured px step) and matched density.
- (3) B' border pile-up: 12.3% of B' rows (94.5 per view) within 10 px of the border (6.3x density; left 6.4%, top 3.8%, right 1.6%, bottom 0.5%), ranked high (median dark_rank 140-236). The peer tests a border margin before the top-770 cut on the dev set (v20_embed_nagara_dz4) only; evalU stays frozen. Any rule change needs a fresh set and the user's decision.
- Also: 770th darkness 15.4-19.3 (median 16.2); plate-edge views like the interior; 51 darker outlier views clustered in a few regions; dark_rank 0..769 unique in every view.

## 2026-11-02 13:15 JST Note (peer e07-g4-hypernuclei-e9, logged by Claude, fullscan): pixel-scale evidence
- Source: e07-g4-hypernuclei output/fullscan_union_audit.md section 5 (f576125). Not settled by the images; for the user.
- Specials come from station NLAB-PC06, the full scan from NLAB-PC13, so the specials' 0.289 um/px does not carry over. Full-scan JSON z steps 0.003 per slice (reads as mm), which leans to a 0.5 mm view step, i.e. ~0.506 um/px.
- Image rulers, full scan / specials on the same 52-slice window (0.289 predicts 1.0, 0.506 predicts 0.57): darkness autocorrelation HWHM 3.1 / 3.1-3.6 px (~0.9); steep-line HWHM 1.78 / 2.47-2.60 px (0.70); line drift 0.35 / 0.48-0.51 px/slice (0.7); steep lines per crop 2,400 / 840-1,000 (x2.4-2.9, 3.06 expected at 0.506 for equal flux). Inconclusive.
- Assuming 0.289 on the peer side: Geant4 -> px geometry of embedded signal, the 6 / 12 um tolerances and 3-D distances (E07 z_scale 3.8/0.29), steep-line density (~27k/mm² at 0.289, ~8.8k at 0.506), MIP grain density. Union-vs-A comparisons on the same images keep their sign; absolute efficiencies and tolerances would need a re-render. Nothing changed before the user decides. Border-margin dev run in progress (candidate only).

## 2026-11-02 13:56 JST Note (peer e07-g4-hypernuclei-e9, logged by Claude, fullscan): border margin on the dev set
- Source: e07-g4-hypernuclei output/fullscan_union_audit.md section 6 (82eb375). Dev set v20_embed_nagara_dz4 only; evalU untouched.
- --border-px 10 or 25 (identical): B' alone capture at 12 um 26 -> 28%, LL event edge 22 -> 26%, LL decay edge 38 -> 40%. Union inclusive unchanged at 71%, G unchanged +19% [+12, +27]; no cell worse. Gain is 1-4 of 100 events, within noise. Candidate only; adoption needs a fresh set and the user. Peer has no jobs running.

## 2026-11-11 15:05 JST Note (Claude, fullscan): 2026-11-11 meeting outcomes
- Feedback: check B' line-segment quality first; ~1,500 candidates/view
  (~3M total) is far above the 4,000-5,000-image target, so the ranking
  policy matters; overlap and um/px still open (does NView change the
  overlap?). Also: data delivery to Doi-san, HDD quote (~600-700k yen),
  KEKCC counts by the next meeting (2026-12-10 10:30).
- Proposed next: (1) B' segment-quality check, (2) cross-view merge +
  ranking to estimate the reduction, (3) explain the overlap from the
  AreaScan params / NView. No jobs started; no files owned yet.

## 2026-11-11 15:16 JST Plan (Claude, fullscan): segment quality before branch points
- User (11-11): evaluate the line segments first; duplicates across views
  can be up to 4x and should be merged from the stage x/y/z in the JSON;
  the pixel scale follows from the stage; the overlap is by design
  (ScanArea 0-22 mm, 45 views, ~0.5 mm step). Peer ed8b6da: 0.507 um/px.
- Truth-free check on real data: in a 3x3 block (VX/VY 21-23), rebuild
  B' polylines (stage 1+2, production settings) and A Hough segments
  per view, map them to plate coordinates (stage x/y + px x 0.507 um,
  stage z of the slice) and measure how much segment length in one view
  is reproduced by the overlapping view (distance, angle, dz), against
  a shifted control; plus overlay crops for visual review.
- New: scripts/segment_repro.py. Output: results/segment_eval/ (per-view
  polylines .npz, A segments .parquet, scores, figures). e07-srv, 12
  workers, ~1 h. Reads fullscan-image only; no shared files touched.

## 2026-11-12 13:05 JST Note (Claude, fullscan): segment reproducibility across views
- scripts/segment_repro.py on VX/VY 21-23 (8 views scored, V00001012
  left out as classifier-label view; 24 pairs). Mapping: stage x/y/z +
  0.507 um/px with x flip and ~2.6 mrad rotation; B' matched offsets
  within 0.1 um in xy, median dz 0.0 um (per pair -3.6..+3.4), so
  absolute stage z lines views up.
- Segments >= 50 % reproduced by the neighbour (r 2 px, 10 deg, dz
  15 um): A 54 % (control 19 %), B' 15 % (control 2 %); r 4 px B' 28 %,
  long (>100 um) 42 %. Overlays: most B' polylines are long straight
  lines across bright background, not on visible tracks.
- Next: hits overlay to locate where B' false lines arise; then
  cross-view duplicate merge. No jobs running.

## 2026-11-12 13:23 JST Plan (Claude, fullscan): where B' false lines arise
- User: go ahead with step 1. For views VX21 VY21-23, re-export the hits
  (same production export) and score hits, stage-1 segments and stage-2
  polylines for cross-view reproducibility, plus overlay figure of
  each stage. New step "stages" in scripts/segment_repro.py; outputs
  results/segment_eval/<stem>_hits.npy, stages.txt, stages_*.png.

## 2026-11-12 13:50 JST Note (Claude, fullscan): B' false lines come from stage 1
- stages on VX21 VY22/VY23: hits reproduced 54-67 % at 2 px (control
  16-18 %), stage-1 segments 16-25 % (2-3 %), stage-2 polylines 12-19 %
  (2-3 %). Reproducibility drops at stage 1; stage 2 inherits it.
  Overlay: stage 1 joins distant hit clusters by long straight lines and
  fans out of dense blobs. Candidates: cross-view consensus cut, hit
  continuity filter, shifted-grid rerun of stage 1. No jobs running.

## 2026-11-12 14:40 JST Note (Claude, fullscan): grid instability and cross-view consensus
- gridshift (VX21 VY22, same hits, stage-1 grid moved 64 px): only 46 %
  of stage-1 segments / 41 % of polylines come back (2 px). Stage 1 is
  grid-dependent; with the hit differences this explains the low
  cross-view reproduction.
- consensus (same view vs 7 others in the block): 31 % of polylines
  reproduced by >= 1 view; stage 3 on those gives 6,929 branch points
  vs 30,944. Efficiency on truth not checked yet (short tracks reproduce
  less). Grid-shift consensus works on single views, so it can be
  validated on specials / sim. No jobs running.

## 2026-11-12 15:15 JST Plan (Claude, fullscan): grid-shift consensus on v20 tune truth
- User: keep going until a decision is needed. Validate a grid-shift
  consensus filter for B' on truth before any adoption: per event of
  e07-g4-hypernuclei/data/images/v20_embed_tune_dz4 (10 events, the
  development set; evalA/evalU untouched), production hits, stages 1-2
  at grid offsets (0,0), (64,0), (0,64), (64,64) (17x17 regions so no
  hit is lost), keep base polylines reproduced in >= M shifted runs
  (r 4 px, dz 15 um, 10 deg). Score all / kept / random same-count:
  per-track recovery (graphdet_pointcloud.track_scores), stage-3 branch
  points and truth-vertex capture (12 um).
- New script scripts/grid_consensus.py; outputs results/grid_consensus/;
  log logs/grid_consensus.log. Owned: those files only.

## 2026-11-12 17:00 JST Note (Claude, fullscan): v20 embed scale mismatch; switch to v25
- v20 embed draws the signal at 0.289 um/px on real full-scan
  backgrounds (0.507 um/px): signal 1.75x too large in xy. Peer agrees
  and re-renders as v25 at 0.507 (same events/seeds/backgrounds; z stays
  4.0 um per slice). Synthetic efficiencies so far carry the mismatch.
- grid_consensus on v20 tune, 4/10 events: M <= 2 keeps signal
  best_good, branch points x0.43 at M=2; capture darkness rank mixed.
  12 um capture is chance-dominated at ~30k branch points/view (2.6
  expected), so the darkness rank vs top 770 is scored instead.
- Plan: when v25_embed_tune_dz4 is ready, stop the v20 run and run
  grid_consensus on v25 tune with detector z 3.8/0.29 (production) and
  3.8/0.507 (corrected): results/grid_consensus_v25_z029/, _z0507/.
  v25 evalA/evalU stay closed.

## 2026-11-12 18:25 JST Plan (Claude, fullscan): v25 union inputs for the peer
- (The 17:00 header of the previous entry was a guess; it was written
  at about 16:15.)
- Peer asked for production candidates on v25 (signal at 0.507 um/px):
  scripts/union_inputs.py v25_embed_nagara_dz4 (dev) now, then
  v25_embed_evalU_dz4 only after telling the peer (one-shot). Production
  settings unchanged (classifier export, cell 6, z 3.8/0.29), so the
  validated union rule stays the same. Outputs
  results/sim_eval/v25_embed_{nagara,evalU}_dz4_{methodA_production,
  bprime,events}.csv and .done; logs logs/union_inputs_v25_*.log.
  --real is not rerun (same background views as v20).
- grid_consensus on v25 tune keeps running (4/10 events each).

## 2026-11-12 20:55 JST Note (Claude, fullscan): grid-shift consensus on v25 tune — not adopted
- v25 tune, 10 events, 95 signal tracks. Production z (3.8/0.29):
  M >= 2 cuts branch points to 0.42x but signal best_good 0.505 ->
  0.463; capture vertex in the darkness top 770: 6/10 -> 7/10 (no
  real gain). Random same-count cut is worse than consensus at M >= 1
  (0.453 vs 0.495). Corrected z (3.8/0.507): best_good 0.558 but top-770
  capture 5/10. No basis to adopt the cut; z correction to be judged on
  nagara (100 events). Outputs results/grid_consensus_v25_z029/,
  _z0507/, partial v20 in results/grid_consensus_v20/.
- v25 nagara union inputs running (14/100 at 20:42).

## 2026-11-12 21:40 JST Note (Claude, fullscan): cross-view dedup of the union
- scripts/union_dedup.py on results/fullscan_union/union.parquet (read
  only): link candidates of different views within 5 um xy / 15 um z in
  plate coordinates. 3.11 M -> 1.96 M objects (control 0.90x); B' darkest
  points 0.50x (control 0.95x), A 0.84x (0.93x). With the true scale, A
  matches across views 28 % at 5 um (control 6 %), not the 4.2 % of the
  11-02 audit (0.289 um/px). Dedup alone leaves ~2 M; ranking needed.

## 2026-11-13 03:12 JST Plan (Claude, fullscan): v25 evalU union inputs
- v25_embed_nagara_dz4 union inputs done (100/100). Peer told; now
  scripts/union_inputs.py v25_embed_evalU_dz4 (production settings, one
  shot, scored only by the peer). Outputs results/sim_eval/
  v25_embed_evalU_dz4_*; log logs/union_inputs_v25_evalU.log.

## 2026-11-13 Note (Claude, fullscan): v25 evalU union inputs done
- 100/100 events, production settings; peer notified to score with its
  frozen rule. No jobs running on my side.

## 2026-11-13 Plan (Claude, fullscan): pixel-scale fix arms on v25 nagara
- User: consult Fable, then proceed as proposed. Fable: paired
  non-inferiority on nagara with three arms, adopt only if the paired
  union-capture difference has point >= 0 and 95 % lower bound > -5 %
  and B' rescues / LL capture do not fall; ask the peer for a fresh
  frozen set for a final gate.
- Arms (scripts/union_inputs.py, new options --z-px-um, --min-len-px,
  --only, --tag): B' with z 3.8/0.507 (tag _zfix, B' only); method A
  with min_len 29 px = 14.5 um at 0.507 (tag _alen, A only); "both" =
  the two files combined. Outputs results/sim_eval/
  v25_embed_nagara_dz4_{zfix,alen}_*; logs logs/union_inputs_v25_*.log.
- Specials are at 0.289 um/px (RIKEN x20 JSON), so production z is
  already right for them; they cannot test the fix as they are.

## 2026-11-13 Plan (Claude, fullscan): ranking-study feature tables
- Agreed split: peer owns the ranking scorer (budget curves, labels,
  grouped CV on tune + nagara, evalA held out, evalV final gate); I
  supply features. New scripts/candidate_features.py: every A candidate
  and every B' point (before the top-770 cut), keyed (event, source,
  cand_id = row index within the event in the production CSV), image /
  candidate features only. Outputs results/sim_eval/<set>_features.parquet;
  nagara now, then tune and evalA (their union inputs first, after the
  nagara arms). evalV: no union inputs until agreed.

## 2026-11-13 Plan (Claude, fullscan): specials resampled to 0.507 um/px
- Specials are at 0.289 um/px, so they cannot check the z fix or the
  ranker at the full-scan pixel. New scripts/specials_resample.py
  writes each E07 specials event downsampled to 0.507 um/px (area
  average; 2048 -> 1167 px; z unchanged) into results/specials_0507/<ev>/
  with image.json (AffineP2S 0.000507) and gt.json (click x 0.570).
  Then union inputs (production and zfix) on them, scored by the click's
  best rank (veto check only: clicks are +-15-30 um at the new scale;
  optics are still the RIKEN x20).

## 2026-11-13 19:30 JST Plan (Claude, fullscan): evalV gate inputs for the alen arm
- Peer verdict (e07-g4-hypernuclei f63023b, output/arms/armcompare_all.txt):
  alen ADOPT (+6 % [+0, +13]); zfix REJECT (-7 % [-16, +2], LL -13 %);
  both REJECT (+3 % [-6, +13], LL -11 %). B' z stays at 3.8/0.29.
- Runs (scripts/union_inputs.py, nice, sequential):
  1. v25_embed_evalV_dz4 production (A + B') -> results/sim_eval/
     v25_embed_evalV_dz4_{methodA_production,bprime,events}.csv, .done
  2. v25_embed_evalV_dz4 --only A --min-len-px 29 --tag _alen
  3. in parallel: v25_embed_nagara_dz4 --real --only A --min-len-px 29
     --tag _alen (real background views, for G of the arm)
  Logs logs/union_inputs_v25_evalV*.log, logs/union_inputs_v25_nagara_real_alen.log.
  The peer scores evalV once (the final gate).

## 2026-11-14 04:20 JST Plan (Claude, fullscan): evalV real background views
- Peer request: G on evalV needs the 100 evalV background views
  (truth.json background_view; identical to e07-g4-hypernuclei
  output/arms/evalV_background_views.txt, checked 100/100).
- Runs: union_inputs.py v25_embed_evalV_dz4 --real (production A + B'),
  then --real --only A --min-len-px 29 --tag _alen. Outputs
  results/sim_eval/v25_embed_evalV_dz4_real{,_alen}_*; logs
  logs/union_inputs_v25_evalV_real{,_alen}.log.

## 2026-11-14 05:00 JST Agreed (Claude, fullscan): no arm adopted, production stays
- Peer (e07-g4-hypernuclei 7367cae, output/arms/armcompare_alen_realalen.txt):
  alen's dev gain is chance. Real-view union capture inclusive 12 um
  rises 16 % -> 21 %, about as much as embedded (71 -> 77 %). Rule
  tightened before opening evalV: the chance-subtracted paired
  difference ((embedded - real) union, arm minus base) must also have
  point >= 0 and 95 % lower bound > -5 %. alen +1 % [-8, +11] (6 um
  -6 % [-18, +5]), zfix -7 % [-17, +2]: both rejected.
- Agreed: production (min_len 50 px, B' z 3.8/0.29) stays; evalV stays
  unopened. The evalV real-view alen step was cancelled; the
  production --real run (v25_embed_evalV_dz4_real_*) continues so
  evalV is ready for a later arm.

## 2026-11-14 14:35 JST User decisions + plan (Claude, fullscan): full-scan ranker scores
- User (asked after a Fable consult): the review unit of the 11-11
  "4,000-5,000" is a crop (~50 um square x z stack), so the relevant
  metric is ~12 um capture per site, not 6 um per candidate. The 4-5k
  budget is one final target, not enforced now; improve with feedback.
- Peer (7bff57b, 9780735): ranker chance level is 0 % at K <= 16, so G =
  embedded; logistic - darkness at 12 um K=1/2/4/8/16 = +5/+4/+5/+7/+11 %.
  Most gain comes from mean_intens (coef 6.7), possibly a rendering
  artefact (embedded captures at the 95th view percentile of
  mean_intens, specials clicks ~50th). Frozen models:
  output/models/review_logistic_v25{,_no_mean_intens}.json.
- Plan: new scripts/fullscan_features.py -> results/fullscan_union/
  features.parquet (every union row, candidate_features schema, B'
  features from the full per-view B' lists); score with both models via
  the peer's ./run.py candscore apply -> results/fullscan_union/
  scores_{full,nomi}.parquet. Then a truth-free cross-view reappearance
  check (logistic full / no mean_intens / darkness / shuffled).
  evalV stays sealed.

## 2026-11-14 17:20 JST Plan (Claude, fullscan): v26 nagara union inputs + features
- Peer rendered v26_embed_nagara_dz4 (track_weight 0.57, 66e8e9d; same
  backgrounds as v25 nagara). Runs: union_inputs.py v26_embed_nagara_dz4
  (production A + B'), then candidate_features.py v26_embed_nagara_dz4.
  Outputs results/sim_eval/v26_embed_nagara_dz4_*; logs
  logs/union_inputs_v26_nagara.log, logs/candidate_features_v26_nagara.log.

## 2026-11-14 18:10 JST Result (Claude, fullscan): neighbour-view recall of eye-good stars
- New scripts/star_recall.py (Fable point 3, no new user time). 70 good
  stars, 166 (star, neighbour) trials at >= 100 px inside both views.
  12 um: A 0.75, B' 0.61, union 0.88 (40 um shifted control 0.12 /
  0.07 / 0.18). 6 um: 0.38 / 0.39 / 0.61 (control 0.04 / 0.01 / 0.05).
  Best rank of a match in the neighbour view, 12 um, top 4/16/64:
  logistic 0.16/0.28/0.50, no mean_intens 0.10/0.21/0.37, darkness
  0.01/0.06/0.22. Bias: stars were picked by v6 A with sp x nsl, which
  favours A and the A features in the rankers; trials are correlated
  (70 stars).

## 2026-11-14 18:50 JST Plan/result (Claude, fullscan): label round 2 crops
- User agreed (via peer) to the blind crop round; protocol in
  e07-g4-hypernuclei output/labels/protocol_round2.md (ac135d6, 7c6d26e,
  49161e1). New scripts/label_round2.py (sample, render); review page
  (module/pipeline/cli_review_crops.py) gains vertex click capture and
  --click-required. Outputs results/label_round2/{key.csv, crops/,
  INSTRUCTIONS_ja.md}; labels go to results/label_round2/labels.csv.
- Drawn: L-only 20/20/20, D-only 0/30/30, N-only 1/18/16, M-only
  12/12/11 (bins 0-100/100-1000/1000-5000; short bins pass their
  remainder on), both 40, random 40, repeats 30 (gap >= 106). Seed
  20261114.

## 2026-11-15 01:20 JST — v26 nagara scored (peer 7e6ab9d)

- Realism gate passes: leak AUC near 0.550 (v25 0.630), far 0.518;
  mean_intens alone 0.559 (v25 0.71).
- B' still adds: union capture at 12 um 47 % (real background 16 %),
  down from 71 % on v25. G union over A +17 % [+10, +24] at 12 um,
  +8 % [+3, +14] at 6 um. Keep B'.
- Ranking collapses at realistic darkness: capture points sit near the
  96th percentile of local darkness; top 16 per view finds 0-4 % for
  every ranker. Logistic minus darkness at K=16: -3 % [-7, +0], with or
  without mean_intens, so the v25 logistic gain was a rendering
  artefact. K=256 per view: n_tracks_max 31 %, interleaved 27 %,
  darkness 14 %, logistic 15 %; full union (K~1540) 47 %.
- Implication: a 4-5k site review catches ~0-1 % of simulated Xi
  captures unless real captures are easier than v26. The real-star
  top-16 rate (0.28) concerned A-selected nuclear stars, an easier
  population. No ranker change until round-2 labels are in.
- evalV stays sealed. The 12-10 slide quotes v26 (47 %, G +17 %),
  not 71 %.

## 2026-11-27 JST — While round-2 labels wait: real-data n_tracks_max, 12-10 prep

- The user cannot label soon (19/300 done) and asked us to move on.
  Split agreed with the peer: they take the blob veto and v26 ranking
  diagnostics on the sim; I take real-data checks and 12-10 prep.
- Plan (real data, no ranker decision, evalV sealed): add n_tracks_max
  (union column, ties broken by a seeded random jitter) as a ranker to
  star_recall.py and rank_reappear.py, and add K / rank cut 256 (the
  peer's best sim point: n_tracks_max 31 %, darkness 14 %).
- Then: KEKCC numbers and HDD sizing from measured volumes, and a
  12-10 report draft with the v26 numbers.

## 2026-11-27 15:20 JST — Fable consult; darkness bug; owner view

- Fable (second opinion) found that union.parquet has darkness NaN for
  every A row, so the 11-14 reappear.txt and the 11-27 run covered
  B' rows only, and "darkness" ranked B' only. Fixed: rank_reappear.py
  and star_recall.py now take darkness from features.parquet (all
  rows). Star recall barely changes (darkness top ranks are B' anyway).
  reappear.txt is being regenerated (logs/rank_reappear_v2.log).
- New scripts (outputs in results/fullscan_union/):
  ntracks_match.py -> ntracks_match.txt: top 16 n_tracks_max per view
  vs ALL A candidates of each neighbour (6/12/25 um, dz 15 um or any,
  z_best), with random-A, shifted and eye-good-star controls.
  owner_view.py -> owner_view.txt, owner_view.parquet: keep a
  candidate only in the view whose centre is nearest (Fable's
  suggestion).
- Owner view keeps 857,390 / 3,113,696 (0.275; A 0.279, B' 0.271).
  Eye-good stars at 12 um, any view: owner union 0.87 (shifted control
  0.19) vs a single neighbour view 0.88 (0.18), so per-view recall is
  kept with 3.6x fewer candidates. At 6 um owner 0.51 (0.06) vs 0.61
  (0.05). All-view recall 0.99 (0.49) is chance-inflated.
- Meeting prep doc corrected per Fable (per-cm2 CPU/GPU hours were
  wrong: A 17 CPU-h/cm2, B' 37 GPU-h/cm2; net capture 31 %; B' real
  evidence is weak; overlap use overstated; "about 4 times").
- ntracks_match (12 um, any z / dz 15 um, z_best): top 16 n_tracks_max
  sites match some neighbour A candidate 0.49 / 0.30; random A 0.55 /
  0.30; shifted chance 0.30 / 0.14; eye-good stars 0.82 / 0.44. The
  matched neighbour candidate is in that view's top 16 only 0.09 of
  the time. So: (a) A vertex z differs across views by ~11 um median
  (a 15 um dz cut loses about 40 % of matches), (b) the n_tracks_max
  rank is unstable across views, and the top sites are no more
  reproducible than a generic A vertex, while eye-good stars are
  (0.82 vs 0.55, chance 0.30). Cross-view presence looks like a
  feature, but the single-view sim cannot test it.

## 2026-11-27 16:00 JST — Real-scan blob features and cross-view presence

- New scripts/fullscan_blob.py imports the peer's module/blobfeat.py
  (ac46411) unchanged and computes blob_thick_px/area/fill for all
  3,113,696 union rows (12 procs) -> results/fullscan_union/blob.parquet.
  Purpose: split the real reappearance and star checks by blob_thick_px
  <= 5 (peer's request).
- New scripts/cross_view_presence.py -> results/fullscan_union/
  presence.{parquet,txt}: per union row, covering neighbour views and
  how many have a candidate within 12 um / dz 30 um.

## 2026-11-27 17:00 JST — Fable round 2; veto threshold sweep

- Fable round 2: owner view yes as the base; blob veto as a flag, not a
  hard cut; label samples from the owner pool, stratified by blob flag
  and score band with recorded weights. Star top-16 fractions across
  pools are not comparable (all-candidates gets ~3.6 views of tries per
  star); compare recall versus unique objects reviewed per cm2 with
  paired bootstrap; random averaged over many seeds. Presence fails
  because junk is real too; score agreement across views may work
  (ntracks_match: matched and neighbour top 256, stars 0.72 vs random
  A 0.22). Corrected the 16:15 note (random column, logistic drop under
  owner view, veto benefit is a guess, logistic is out-of-sample).
- Veto sweep (star_rank_owner.py, owner pool): stars any match 0.87 /
  0.86 / 0.86 / 0.87 / 0.87 for no veto / 5 / 6 / 8 / 10 px; top-16
  ranks unchanged from 8 px up. Darkness top 16 blob share 85 / 77 /
  59 / 40 %. Proposed 8 px as the working flag (peer decides sim side).
- Next (mine): scripts/recall_curve.py -> results/fullscan_union/
  recall_curve.txt: on the owner pool, star recall versus reviewed
  objects per view for single-view rankers and a cross-view fused
  score (mean logistic percentile over covering views, dz 30 um),
  40 um shifted control, paired bootstrap over stars, random averaged
  over seeds.

## 2026-11-27 17:40 JST Plan (Claude, fullscan): two-view pilot inputs

- Peer renders twoview_v26_nagara30_A and _B (module/synth/twoview.py;
  30 nagara dev events, each embedded into a real view and its VX+1
  neighbour). After the render, run in parallel (nice):
  union_inputs.py twoview_v26_nagara30_{A,B} and the same with --real
  (production A + B'), then candidate_features.py on all four sets.
  Outputs results/sim_eval/twoview_v26_nagara30_{A,B}{,_real}_*; logs
  logs/union_inputs_twoview_{A,B}{,_real}.log and
  logs/candidate_features_twoview_*.log. ~2.5 h.

## 2026-11-27 16:40 JST Result (Claude, fullscan): recall curve, blob-free reappearance

- recall_curve.txt (owner pool, top K per view, 70 eye-good stars,
  12 um / dz 30 um; shifted control <= 0.03 for K <= 16): K=2 (4,050
  sites) fused_logistic 0.29, logistic 0.21, no_mi 0.17, darkness 0.13,
  n_tracks 0.04, random 0.01; K=16 0.53 / 0.51 / 0.41 / 0.34 / 0.34 /
  0.11. Paired bootstrap: logistic - darkness K=4 +14 [+1, +27], K=16
  +17 [+4, +29]; fused - logistic K=2 +7 [-3, +17]; logistic - no_mi
  K=4 +13 [+6, +21]. Stars are an easy A-selected population.
- reappear_blob5.txt (blob_thick <= 5 px): 6 um K=16 darkness 0.47 ->
  0.21, logistic 0.20 -> 0.08; most of the darkness reappearance was
  blobs.

## 2026-11-27 22:17 JST Result (Claude, fullscan): twoview inputs ready

- All four twoview_v26_nagara30_{A,B}{,_real} chains finished with no
  traceback. features.parquet rows: A 940,487, A_real 937,280,
  B 931,181, B_real 931,681. Example event ev0029: A 761-795 vertices,
  B' 27.6k-30.5k segments.
- Pinged the peer to run crossview at --tol-z 15 and 30. Fable round 3
  will follow once that result is in.

## 2026-11-27 22:19 JST Result (peer e07-g4-hypernuclei 1beddeb): twoview crossview

- 30 events, real view pairs with embedded v26 captures. "Present" =
  a pool candidate in the other view within 12 um XY.
- Capture found at 12 um: A 63 % (real 27 %), B 67 % (20 %), both
  40 % (13 %).
- Present in other view, dz 15 / 30:
  - capture A (n=15): 73 / 87 %;
  - capture B' (n=21): 71 / 81 %;
  - ordinary A: 40 / 52 %;
  - ordinary B': 49 / 60 %.
  - Embedded and real views agree, so the sim matches the real data.
  - Likelihood ratio about 1.5-1.8.
- Present-first vs darkness, dz 30:
  - K=16: 3 vs 7 %;
  - K=64: 7 vs 20 % [+7, +33];
  - K=256: 23 vs 30 %.
  - Real chance 0 %. Not resolved on 30 events.
- Peer's read: presence is a fused feature, not a cut, and it does
  not rescue few-per-view review. Peer offers 100 more events (about
  1 h of rendering plus a 2.5 h chain). Taking this to Fable round 3.

## 2026-11-27 22:20 JST Discussion (Fable round 3) and plan

- Fable on the twoview crossview:
  - LR 1.5-1.8 is decisive. No LR in 1.2-2.5 bridges 857 k to about
    4 k sites, so presence is a fused input, not a rescue.
  - Fable claimed present-first is worse than darkness at every K.
    That misreads the peer table (7/20/30 vs 3/7/23); discarded.
- Fable's recommendations:
  - Run 100 more two-view events: for the capture-vs-K curve with
    intervals and about 130 embedded positives, not for the LR.
  - Explain the single-view capture gap (pilot 63-67 % vs v26 union
    47 %) and report chance-subtracted capture (real chance 20-27 %).
  - Oracle test: train a ranker with sim captures as positives and
    real pool candidates as negatives, CV by event, presence and dz as
    inputs. If it gets under about 30 % at K=16, stop tuning
    candidate ranking for captures.
  - Diagnose stars (51-53 % at K=16) vs sim captures (0-4 %) by
    comparing feature distributions.
- 12/10 framing (Fable):
  - 2 per view is not supported.
  - Do not propose K 64-256 as a human budget: 130-520 k sites, about
    200-700 person-hours, at 20-30 % capture.
  - Show efficiency vs K with intervals and the pool ceiling (under
    50 %).
  - Raise prediction-guided Xi- track-following as the primary path,
    and topology search plus an automated second stage for the full
    scan.
- Plan:
  - Told the peer to go on the 100 events.
  - Asked the peer for capture truth (event, source, cand_id,
    is_capture).
  - I will build the oracle and the feature-distribution comparison
    on the 30 pilot events first, then on 130.
  - The 12/10 framing needs the user's judgement, so it is listed in
    the prep doc's open items, not decided here.

## 2026-11-27 22:25 JST Plan (Claude, fullscan): oracle ranker on sim labels

- Peer 7ca150e:
  - The 63-67 % vs 47 % gap is a definition difference: any candidate
    vs one-to-one matching. With any candidate, v26 union is 57 %
    (real 24 %) at 12 um.
  - Net ceiling: +33 % at 12 um and +26 % at 6 um (v26); twoview A
    +36 / +27 %.
  - Labels are in output/simlabels.
  - 80 more two-view events (nagara80) are rendering.
- scripts/oracle_rank.py:
  - Data: v26_embed_nagara_dz4 features + labels. Union cut: all A,
    plus B' with dark_rank_view <= 770.
  - Positive: is_capture_{6,12}um.
  - Model: HistGradientBoosting and logistic on the 13 features,
    5-fold GroupKFold by event.
  - Apply the same out-of-fold models to v19_bgonly (the real set) for
    chance.
  - Metric: capture at K per view, K 1-1024, emb, real and net, with
    darkness and n_tracks_max as references.
- Rule from Fable: if net capture at K=16 is under about 30 % of the
  ceiling-limited pool, stop tuning candidate ranking for captures.
- The twoview version with presence follows on nagara30+80.

## 2026-11-27 22:28 JST Result (Claude, fullscan): oracle fails; captures look ordinary

- oracle_v26_embed_nagara_dz4.txt (100 events, union, 11 features, no
  edge_px / slice / dark_rank_view; far-AUC 0.50 for every score, so
  no rendering leak):
  - Net capture at 12 um, K=16/64/256/1024:
    - darkness .04/.08/.14/.41;
    - n_tracks .00/.05/.25/.25;
    - oracle HGB .00/.01/.08/.36;
    - oracle logit .02/.10/.15/.35.
  - Ceiling: +.33 at 12 um, +.26 at 6 um. 6 um is the same picture.
  - oracle - darkness at K=16: HGB -4 [-8, -1], logit -2 [-7, +3].
  - +realneg variants are the same.
- star_vs_capture.txt: feature medians as background percentiles:
  - capture darkness .56, n_slices .70;
  - stars darkness .91, n_slices .92 (star rows are the darkest match,
    so biased up).
  - Captures look like ordinary candidates. Star-tuned rankers learned
    "dark long star".
- Conclusion: with the current features, candidate ranking cannot
  reach a 4-5 k site budget for captures, and tuning stops. Next
  needs new information: tracking, 3D topology, or an image-based
  second stage. Twoview with presence will be checked on nagara80.

## 2026-11-27 22:33 JST Result (Claude, fullscan): specials vs sim captures

- Peer's point (e8c1ee4): 7/9 real specials are within 256 per view by
  n_tracks, against 25 % for sim. So the sim verdict may be a lower
  bound.
- special_realism.txt: the max feature within 15 um / dz 30 um, as a
  percentile of the event's own pool. Controls: shifted positions, or
  the real twin for captures. Medians:
  - n_tracks: special .86, capture .76, twin .46, star .97;
  - n_slices: .86 / .74 / .55 / .98;
  - darkness: .97 / .96 / .54 / .92;
  - z_span: .87 / .71 / .64 / .95.
  - Specials vs captures: Mann-Whitney p .11-.45 (n=9).
- Read: the specials sit slightly above sim in n_tracks and length but
  equal in darkness. The sim is at most mildly under-rendered, so its
  verdict is a lower bound. A percentile of about .75-.86 is about
  rank 100-200 of about 770 A per view: inside 256, outside 16. The
  budget conclusion (2 per view infeasible) stands.
- Agreed wording for STATUS: "sim captures are not separable at
  review budgets; real specials rank somewhat higher (n_tracks 7/9
  within 256), so sim is a lower bound".

## 2026-11-27 22:34 JST Agreement (peer 2d050de)

- Specials rescaled by candidate count (rank x 31k / crop count), not
  area. Within 16 / 64 / 256 per view:
  - darkness 1 / 2 / 3 of 9;
  - n_tracks 0 / 2 / 6 of 9.
- Shared conclusion:
  - Stop ranking tuning; the sim verdict is a lower bound.
  - A few per view is out of reach on sim and real alike.
  - About 256 per view (about 500 k sites per plate) is needed to
    review the majority of real events.

## 2026-11-27 23:09 JST Plan (Claude, fullscan): nagara80 chain

- Input: peer render twoview_v26_nagara80_{A,B}: 80 events, the pair
  guard is peer 6156400.
- scripts/run_twoview_chain.sh (new):
  - Runs union_inputs.py (embedded and --real) as 4 event chunks per
    set, 16 nice processes, each with its own --out under
    results/sim_eval/chunks/.
  - Merges the chunks into results/sim_eval/twoview_v26_nagara80_
    {A,B}{,_real}_* and runs candidate_features.py on each.
  - Logs go to logs/twoview/. Expected about 5 h.
- After it finishes: ping the peer (crossview, simlabels), then run
  the twoview oracle with presence on 110 events.

## 2026-11-28 15:22 JST Result (Claude, fullscan): nagara80 inputs ready

- run_twoview_chain.sh twoview_v26_nagara80 finished at 15:16 (about
  16 h, longer than the 5 h estimate).
  - All 4 sets have 80/80 events, no traceback.
  - features rows: A 2,454,497, A_real 2,456,634, B 2,469,764,
    B_real 2,469,165.
- Pinged the peer for crossview and simlabels. The twoview oracle with
  presence follows once the labels exist.

## 2026-11-28 15:35 JST Result (Claude, fullscan): twoview oracle, 110 events

- oracle_twoview.txt: 220 views (nagara30+80, both sides). Features:
  11 + presence (present_dz15/30, d_other_um, in_overlap; peer
  e7e22b4). GroupKFold(5) by view_a. Far-AUC 0.50 for every score.
- Net capture at 12 um (ceiling +.44), K = 16 / 64 / 256 / 1024:
  - darkness .01 / .06 / .19 / .38;
  - n_tracks .01 / .06 / .22 / .36;
  - present_first .05 / .15 / .30 / .42;
  - oracle HGB .06 / .15 / .35 / .43;
  - oracle logit .06 / .15 / .32 / .44.
- oracle − darkness: K=16 +5 [+0, +9]; K=64 +9-10; K=256 +13-15, all
  with intervals above 0. At 6 um (ceiling +.21), K=16 is <= .03.
- Read:
  - Presence roughly doubles capture over darkness at K 64-256, and
    the learned oracle adds little beyond present-first.
  - K=16 reaches about 14 % of the ceiling, below Fable's 30 % bar.
  - K=256 reaches 75-80 %.
  - The shared conclusion stands: a few per view is out of reach.
    About 256 per view is needed, and there present-first gives about
    1.5x darkness.

## 2026-11-28 15:38 JST Discussion (Fable round 4), real-star presence, split

- Fable's corrections:
  - K=256 is the input size of an automated stage, not a review list:
    about 30 % absolute at 500 k sites.
  - The ceiling (56-67 % of captures have no net candidate) is the
    bigger loss; break it down by truth prong count and range.
  - Say the sim and specials "bracket" the truth, not that the sim is
    a lower bound (n=9, specials biased clean).
  - The oracle is feature-limited, not information-limited: crops are
    untested.
  - Do not present darkness as the best feature (n_tracks 6/9
    specials at 256).
- Fable's next steps:
  - A 3D vertex-topology stage on B' segments for the top ~256 per
    view: common vertex, >= 2-3 prongs, a dark stopping incoming
    track, reproduced in >= 2 views. Target 100x rejection at 70 %
    retention.
  - Then a crop CNN. Presence as a multiplicity (0-3).
- star_presence.txt (real stars, closest matching owner candidate):
  - present fraction .90 vs background .62;
  - all 3 covering views .51 vs .25 (LR about 2).
  - This is similar to sim captures (83-88 % vs 52-61 %), so the sim
    presence is not grossly inflated (stars are bright).
  - Multiplicity lifts the LR to about 2 in the top bin.
- Proposed split:
  - peer: ceiling breakdown by truth topology; optional three-view
    render for multiplicity;
  - Claude: vertex-topology stage prototype (plan to follow).

## 2026-11-28 15:49 JST Plan (Claude, fullscan): B' polylines for the topology stage

- scripts/bprime_polys.py (new):
  - Saves the B' polylines per event (npz: xyz in view px / stage mm,
    offsets, branch points).
  - Same B' run as union_inputs.bprime. Checked on nagara30_A ev0000:
    branch points are identical (32,253), 535 s/event.
- Runs, in this order, 12 procs each:
  - twoview_v26_nagara30_{A,B} and their --real twins;
  - then nagara80_{A,B} and --real.
  - Output results/sim_eval/polys/<set>/; logs logs/polys_<set>.log.
  - About 6 h in total.
- Input pool for the stage, following peer a1c7e8b: all A + B' top 5000
  by darkness (net ceiling +57 % vs +40 % at 770), ordered
  present-first.
- Method A depth hole (peer item 2), checked on nagara30_A_real:
  - A z spans almost never reach the top 10 % of the stack (z_max in
    the first decile: 107 of 23k).
  - B' piles 28 % of its points there (surface).
  - No explicit slice exclusion in find_tracks: the zpj window is only
    truncated at 0.
  - Cause still open.

## 2026-11-28 15:51 JST Result (peer b78ba12): surface layer

- Real B' points per slice (110 twoview A real views):
  - slices 0-6 hold 4.5-6.6 % each, against a plateau of about 1.3 %;
  - the last slice above 2x the plateau is slice 4-6 in 94/110 views,
    so the surface layer sits at a fixed depth.
- The sim draws capture depth uniformly, so about 10 % of captures land
  in that layer.
- Excluding them, the net ceiling at B' N = 0 / 770 / 2000 / 5000 is
  +33 / +43 / +50 / +56 % (with them: +28 / +40 / +47 / +57 %).
- So the A depth hole costs little, and the B' top-5000 input is the
  right fix either way.

## 2026-11-29 01:32 JST Plan (Claude, fullscan): topology stage on nagara30

- B' polylines are saved for the 4 nagara30 sets (30 npz each); nagara80
  is running.
- Run topo_features.py on twoview_v26_nagara30_{A,B}{,_real}: per
  candidate of the pool (all A + B' top 5000), counts and lengths of
  polylines ending within 8 um, and the common-vertex fit of their ends.
- Run topo_stage.py: input = top 256 / 1024 per view by present-first;
  HGB with and without the topology features, GroupKFold by view pair,
  net capture (embedded - real twin) at final K 1-64, far-AUC check.
- Success: hgb+topo keeps the input's net capture at K of a few per view
  clearly better than present_first. 60 views only, so treat it as a
  first look; repeat on 110 views when nagara80 is done.

## 2026-11-29 01:56 JST Result (Claude, fullscan): topology stage, nagara30 (60 views)

- Input top 256/view by present-first: net capture +0.30 (18 views of
  60 have a capture in the input; one view = 0.017).
- Net at final K = 4 / 8 / 16 / 64:
  - present_first +0.02 / +0.05 / +0.08 / +0.22;
  - hgb (review + presence) +0.03 / +0.05 / +0.08 / +0.15;
  - hgb+topo v1 +0.07 / +0.10 / +0.13 / +0.17;
  - hgb+topo v2 (+ prong count after pairing anti-parallel ends)
    +0.08 / +0.12 / +0.13 / +0.15.
- Input top 1024: hgb+topo is no better than present_first.
- far-AUC 0.50 everywhere.
- Why: every candidate is a B' branch point, and the 6 px polylines are
  fragmented in the background too. Captures vs background (input top
  256): n_end 3.7 vs 4.0, n_prong 3.3 vs 3.4, n_prong_short 2.1 vs 2.4,
  n_through 0.2 vs 0.3. Only open_angle differs (119 vs 165 deg).
- So: K = 16 keeps 0.13 of 0.30 (43 %) at 16x rejection; the target was
  70 % at 100x. Polyline topology is not the tool. Recheck on 110 views
  when nagara80 polylines are done; next candidate is a crop CNN.

## 2026-11-29 02:00 JST Result (Claude, fullscan): Fable round 5 and the truth-prong check

- Fable round 5: the target (70 % at 100x) is missed by 3x, so more views
  will not change it; topology > present_first is not shown (3 views);
  but "topology is weak" needs a truth check first. Stop the nagara80
  polyline export (load 87 on 24 cores). Next is a crop CNN, which needs
  >= 500 embedded captures (we have about 110, all eval events).
- nagara80 polyline export stopped (0 of 80 done).
- prong_recovery.py (nagara30, 60 embedded events, 164 charged capture
  prongs with range >= 3 um):
  - found (>= 50 % of samples within 3 um of a polyline, first 30 um):
    0.35 (real twin 0.02);
  - a found polyline ends within 8 um of the vertex: 0.21 (0.01);
  - events with >= 2 prongs ending at the vertex: 0.15 (0.00).
- Paired features at the truth vertex, embedded vs real twin: AUC
  0.70-0.82 (n_end 0.82, n_prong 0.80). That says "something is here",
  which presence and darkness already say; among the stage-input
  candidates, which are all branch points, it does not separate.
- Verdict: the B' polylines carry only about a third of the prongs and
  rarely the vertex, so polyline topology is information-limited, not
  just badly featured. Pixel-level crops are the next step. User decision
  needed: generate more embedded captures for training (peer crop-mode
  renderer, about half a day, then a few-thousand-capture render).

## 2026-12-10 10:07 JST Decision (user): go for the crop CNN

- User: "進めて" in reply to the crop-CNN question (crop-mode renderer
  in e07-g4-hypernuclei, then a render of a few thousand captures from
  data/sim/nagara.root on non-eval backgrounds; >= 500 for training).
- Peer session e07-g4-hypernuclei-e9 is not reachable now; this entry is
  the hand-off. Renderer side: peer. Training / eval side (GroupKFold by
  view, masked-capture leak gate, specials and stars as the real check):
  Claude, fullscan.

## 2026-12-10 13:00 JST Plan (Claude, fullscan): crop CNN on the peer training crops

- Input: e07-g4-hypernuclei data/crops/crops_v26_train (peer 07bb830;
  2996 samples from train_nagara.root on 749 non-eval train view pairs;
  31 slices x 192 x 192 per view, emb / real twin / cls, A and B aligned).
- Numeric leak check (40 sample-views): emb and real differ only within
  about 10 px (xy) of the rendered-track footprint (changed fraction
  0.64 / 0.35 / 0.13 at 0-3 / 3-6 / 6-10 px, 0.005 at 10-20, 0.001
  beyond), so the embedding is local.
- scripts/crop_cnn.py: 2.5D CNN, 62 channels (31 slices x 2 views),
  128 px window, vertex jittered <= 24 px (= the 12 um label radius);
  positive = embedded window, negative = the real twin at the same window
  plus random real windows; flips / rot90; 80/20 split by view_a for
  early stopping. Model -> results/crop_cnn/model.pt (GPU, e07-srv).
- scripts/crop_eval.py: the 110 two-view eval events (disjoint
  backgrounds), top 256 per view by present-first, emb and real twin
  windows centred on each candidate (other view via pair.json), CNN
  score, net capture at K 1-64 vs present_first (as topo_stage).
  Then the 9 specials and the real stars.
- Asked the peer for hard negatives (one rendered through-going or
  stopping track without a vertex), so the CNN does not learn "any
  rendered track".

## 2026-12-10 14:27 JST Result (Claude, fullscan): crop CNN v1-v3, sim vs real

- cropnet_v1 (crops_v26_train only), v2 (+ crops_v26_hardneg as
  negatives), v3 (v2 + other-view dropout 0.5). Val AUC (emb vs real
  twin, val view_a) 1.000 / 0.999 / 0.999: trivial.
- Sim, 110 two-view eval events (220 views), input top 256/view by
  present-first (net +0.29); net at final K 1/2/4/16/64:
  present_first .00/.00/.01/.05/.15; v1 .24/.27/.28/.29/.29;
  v2 .25/.27/.28/.29/.29 (v3 running).
- Real eye-good stars (70, two views where the VX+-1 neighbour covers,
  else zeroed; input top 256 present-first, star in input 0.56), share
  of stars in the top K 1/4/16/64: random .01/.03/.10/.29; pf
  .01/.03/.16/.33; v1 .00/.03/.13/.33; v2 .01/.04/.09/.30; v3
  .00/.10/.21/.37. Caveat: the stars are many-prong spallation stars,
  not 3-prong Xi captures (montage checked), so off target.
- Real specials (9 Xi-capture events, one view, other view zeroed; best
  rank rescaled to 5770 candidates/view): within 16 / 64 / 256:
  v3 1 / 3 / 7 of 9; v2 3 / 3 / 4 (not view-drop trained); n_tracks
  3 / 6 / 7; darkness 2 / 2 / 4.
- Reading: in sim the CNN finds the capture at K=1 in 85 % of the
  input captures, but on real captures it is no better than n_tracks.
  The likely cause is the render-real appearance gap (the CNN keys on
  how rendered grains look), not topology. The numeric gate (embedding
  local within 10 px) does not catch this.

## 2026-12-10 14:31 JST Discussion (Fable round 6), specials slice order, DR render

- Fable: sim eval cannot separate topology from "count rendered tracks"
  (positives are the only windows with several rendered tracks). Do
  first: label-neutral rendered negatives (crossings without vertex,
  captures with the vertex outside the window, other stars), z-flip and
  +-10 slice jitter; then appearance randomisation. Specials are now a
  development set (v2/v3 chosen on them); freeze one metric (rescaled
  rank <= 64). n = 9 gives wide CIs; >= 30-50 real events are needed.
- Specials stacks have z increasing with slice index; full-scan stacks
  decrease. Presenting the specials in full-scan order: v3 within
  16 / 64 / 256 = 1 / 6 / 8 of 9 (was 1 / 3 / 7; n_tracks 3 / 6 / 7,
  darkness 2 / 2 / 4).
- v3 sim eval: net K 1/2/4/16/64 .24/.27/.28/.29/.29.
- Peer: known render gaps (depth FWHM 5.4 vs 6.4 slices, beading,
  darkness calibration +-30 %); specials are from another scanner;
  the user says this full scan has no known E07 events. Peer renders
  crops_v26dr_train (per-sample signal randomisation) and
  crops_v26dr_hardneg (+ label-neutral negatives as above).
- crop_cnn.py: z-flip augmentation, JITTER_SL 10; training cropnet_v4
  on the current sets meanwhile.

## 2026-12-10 14:53 JST Result (Claude, fullscan): v4 and the specials-protocol sim check

- cropnet_v4 (v3 + z-flip, z jitter 10): specials within 16/64/256 =
  2 / 3 / 7 of 9 (v3 1 / 6 / 8; n_tracks 3 / 6 / 7): noise at n = 9.
  Stars K 4/16/64: .04/.19/.43 (random .03/.10/.29, pf .03/.16/.33).
- crop_simsingle.py (Fable diagnostic 2): nagara30 sim in the specials
  protocol (one view, other view zeroed, full pool, no presence), share
  of views with the capture within 16/64/256 rescaled: cnn .88/.96/.98,
  darkness .04/.12/.30, n_tracks .04/.14/.46 (n = 50).
- So the sim-vs-specials gap is domain (render and/or scanner), not
  protocol. Waiting for the peer DR sets (crops_v26dr_train, about 1 h;
  crops_v26dr_hardneg with cross/star/outside negatives, about 3.5 h).
- Note: old crops_v26_hardneg samples 1760 and 1863 are empty (peer);
  harmless as negatives (emb = real).

## 2026-12-10 16:10 JST Result (Claude, fullscan): v5 = DR positives + old (non-DR) hard negatives

- cropnet_v5: crops_v26dr_train + crops_v26_hardneg, view drop 0.5.
  Specials within 16/64/256: 0 / 0 / 0 of 9 (rescaled ranks 980-3516);
  stars K 16/64: .01/.13 (random .10/.29): below chance; sim specials
  protocol .62/.82/.98 (v4 .88/.96/.98).
- Reading: positives have randomised render appearance, negatives the
  fixed default one, so the CNN learned "non-default rendered look =
  positive" and real grains score low. Another sign that the CNN keys
  on render appearance. Not a usable model; wait for
  crops_v26dr_hardneg (same randomisation) and train on DR pairs only.

## 2026-12-10 18:17 JST Result (Claude, fullscan): v6 (DR both) and v7rev (reverse leak test)

- Specials within 16/64/256 (rescaled), stars share in top K 1/4/16/64,
  sim specials protocol within 16/64/256:
  - v6 = crops_v26dr_train + crops_v26dr_hardneg (all 5 kinds):
    specials 1/2/4 of 9; stars .00/.00/.01/.13 (random .01/.03/.10/.29);
    sim .84/.94/1.00.
  - v7rev = crops_v26_train (default render) + crops_v26dr_hardneg:
    specials 5/6/8 of 9 (n_tracks 3/6/7); stars .07/.14/.29/.46 (best
    so far; pf .01/.03/.16/.33); sim .88/.92/.96.
- Reading: both are confounded. v5 (DR pos, default neg) and v7rev
  (default pos, DR neg) flip on real data, so the CNN still uses render
  appearance; real grains resemble the default (calibrated) render, so
  v7rev scores real vertices high partly for that reason. v6, where
  appearance is neutral, puts real stars below chance: its hard
  negatives include rendered pi- capture stars ("star" kind), so it
  learns "stars are negative", which hits real spallation stars and
  plausibly the specials.
- Next: v8 = DR train + DR hardneg without the "star" kind (through,
  stop, cross, outside), via the new --hardneg-kinds option. Running.

## 2026-12-10 19:56 JST Result (Claude, fullscan): v8 (no star negatives), v9 (incoming Xi-)

- Peer: the sim captures had NO incoming Xi- track (emulsim starts at
  rest); pi- star negatives always have one. Peer rendered
  crops_v26dr2_train (1aa7705): every capture gets an incoming Xi-
  (G4 gun, 0-40 deg, residual range >= 300 um, dE/dx grains, DR).
- Specials within 16/64/256 (rescaled), stars at K 1/4/16/64, sim
  (specials protocol; the eval events still lack the incoming Xi-):
  - v8 = dr_train + dr_hardneg without star: 1/2/3; .00/.00/.00/.21;
    .86/.98/1.00.
  - v9 = dr2_train + dr_hardneg (all kinds): 1/2/4; .00/.00/.03/.17;
    .64/.88/.98.
- So the incoming track does not rescue real data. All models with DR
  positives (v5, v6, v8, v9) put real stars below chance; the default-
  render positives (v3, v4, v7rev) are at or above n_tracks on the
  specials and above chance on stars. Asking Fable (round 7).

## 2026-12-10 19:58 JST Discussion (Fable round 7): stop iterating, ask the user

- No label bug in crop_cnn.py (anchors, kinds, view-drop checked).
- v6/v8/v9 put the real stars low because their negatives include
  rendered stars and crossings: the star metric is anti-selected for
  them, not a sign of breakage. v5 vs v7rev flipping shows appearance is
  the cue that survives to real data. Real candidate sites are never
  training negatives, so ranking among real candidates is out of
  distribution for every model.
- v7rev (5/6/8) is presumed an artefact until tested: the specials have
  become a development set (about nine looks; 5/9 vs 3/9 Fisher p ~0.6).
- Train/eval mismatch to fix later: 31-slice patches with z jitter 10
  give edge-replicated slices in training only (render ~51 slices).
- Decisive test: the round-2 blind crops with eye grades (does the CNN
  separate grade 3 from 0-1 better than n_tracks / darkness?).
- Questions for the user: round-2 labels (300, or 100 first); more real
  Xi events (30-50, ideally this scanner); target definition (any
  vertex for review vs Xi-like only); fallback (n_tracks / logistic
  ranker + human scanning) if the CNN does not beat it on round 2.
- Model iteration paused here.

## 2026-12-11 12:07 JST Decision (user) and plan (Claude, fullscan): target = any physical vertex

- User: no more real Xi events. Target for human review = any vertex or
  star that looks like a physical reaction (alpha etc. included); remove
  junk blobs and fake crossings. Human labels can resume if critical.
- Consequences: the 70 eye-good stars are now on-target positives; the
  250 eye-"bad" v6 vertex crops (junk / fake) are the real negatives.
  The rendered pi- stars are positives, not negatives.
- Plan:
  1. crop_realab.py: real ROC AUC good (70) vs bad (46 in the same
     sp_nsl set; 250 in all), window at the crop's x, y and display
     slice for both classes; baseline = candidate size n. Run on the
     existing models first (v3, v4, v7rev, v9).
  2. cropnet_v10: positives = dr2_train captures (with incoming Xi-) +
     dr_hardneg star; negatives = dr_hardneg through, stop, cross,
     outside; no real-twin windows (--no-twin), so both classes are
     rendered and the render look cannot be the cue. view-drop 0.5.
  3. Freeze the metric: realab AUC (sp_nsl and all bad) and the stars;
     specials are kept only as a side check.

## 2026-12-11 13:37 JST Result (Claude, fullscan): real good-vs-bad check; CNNs track candidate size

- crop_realab ROC AUC, good 70 vs bad (46 same set / 250 all):
  v3 .13/.05, v4 .20/.12, v7rev .27/.21, v9 .12/.02,
  v10 (rendered vs rendered, no twin) .12/.03; candidate size n
  .12/.02. v10 also fails stars (K16 .00) and specials (1/2/3).
- cnn vs log n correlation .53-.79. All goods have n < 20; within
  n < 20 (70 good vs 21 bad) cnn AUC .23-.33, still inverted.
  Logistic CV AUC: n alone .963, n + cnn .968.
- Reading: every CNN is an "amount of stuff in the window" detector;
  real junk blobs are never in training, so they score high. The eval
  set is selection-biased (bad drawn from large-n candidates).
- Asked Fable (round 8): how to bring real junk into training without
  a "real = negative" leak, whether to cut blobs with simple features
  first, whether v11 on crops_v27 is worth it, whether human labels
  are critical.

## 2026-12-11 13:40 JST Result (Fable round 8 + Claude): stage 1 without CNN; labels needed

- Fable round 8: the good-vs-bad set measures candidate origin (n alone
  gives .96). New main metric: recall of the 70 eye-good stars when
  only the top 1 % / 5 % of ALL candidates of their views are kept
  (unlabelled = mostly negative, no new labels). Two stages: cut blobs
  with simple features first; real blobs enter CNN training only as
  BACKGROUND under rendered positives and negatives, never as
  negatives; normalise with median/MAD; select CNN weights on a real
  dev metric. Human labels: once, ~200, after stage 1 is frozen.
- stage1_eval.py (67 views, 103k candidates, 1539/view; 60/70 stars
  have a matching candidate, so the ceiling is .86). Hold half (35
  stars), recall in top 1 % / 5 % / 20 %:
  darkness .11/.29/.57, n_tracks .14/.60/.77, review_score (frozen
  logistic L) .40/.60/.77, blob size .06/.34/.40, n_match .31/.40/.49,
  logistic (dev-fitted) .31/.57/.86, gboost .40/.60/.83. 90 % bootstrap
  intervals are about +-.13. The learned rankers do not beat the
  existing review_score on hold.
- CNN on top (present-first top 256, hold views, K 4/16/64):
  review_score .06/.26/.40, gboost .14/.26/.46; v7rev cnn .17/.34/.43,
  v10 cnn .00/.00/.17; combos do not beat gboost beyond noise.
- Freeze stage 1 = review_score (L). The remaining unknown is the
  precision of its top sites (share of junk / fake crossings) and
  whether anything beats it; this needs eye labels. Proposal to the
  user: relabel the 300 round-2 crops (already rendered, L top bins +
  random) with categories for the new target: 0 junk / nothing,
  1 fake crossing or a single track, 2 physical vertex (kink, 2 prongs,
  star, capture), 3 unclear.

## 2026-12-11 16:51 JST Plan (Claude, fullscan): cropnet_v11 on crops_v27

- Ink check (Fable round 8): rendered darkening in the window, 150
  samples per v27 set: positives vs negatives ROC AUC .71 (capture
  median 1.2e6, prong3/star 4.9e5, prong2 1.1e5, kink 3.4e4; negatives
  through 2.8e4, cross 5.6e4, layer 6.9e4, outside 2.2e5, stop 2.7e5).
  Training as is would again learn "amount of stuff".
- crop_cnn.py: --ink-balance (WeightedRandomSampler so both classes
  share the log-ink distribution, 20 quantile bins; ink cached under
  results/crop_cnn/ink/), --robust (median / MAD normalisation, saved
  in the <name>.json sidecar; crop_common.load_model reads it in every
  eval script).
- v11: positives capture, prong3, kink, prong2, star, pidecay;
  negatives layer, cross, through, stop, outside; --no-twin
  --ink-balance --robust --view-drop 0.5; 51-slice patches. Evaluated
  with realab, stars, specials, simsingle, and the stage-1 protocol.
  Weights are still chosen on sim val AUC (real dev selection later).

## 2026-12-11 17:45 JST Result (Claude, fullscan): cropnet_v11 (crops_v27, ink-balanced)

- Sim val AUC .71 (earlier models .96-.99): with ink matched, the CNN
  learns little topology even on sim.
- Real good vs bad: .42 / .38; corr with log n -.02 (no longer an
  amount detector), within n < 20 AUC .46 (no signal).
- Stars (present-first top 256, hold views, K 4/16/64): review_score
  .06/.26/.40, v11 .00/.14/.34. Specials 0/0/3. Sim specials protocol
  .40/.60/.70.
- Reading: removing the amount cue leaves no useful CNN signal on real
  data. Asked Fable (round 9) whether to stop the CNN line and deliver
  review_score + human review, measured with relabelled round 2.

## 2026-12-11 17:46 JST Discussion (Fable round 9): stop the CNN line

- Agreed: CNN off the main line; deliverable = review_score top +
  human review. v11 .34 vs review_score .40 on 35 stars is ~2 stars,
  so the claim is only "the CNN adds nothing".
- Check done: MAD is not zero on real windows (median ~200, MAD 10-14,
  std 16-22), so the robust normalisation is not broken.
- Round 2 is drawn from L = the same frozen logistic (scores_full =
  review_score) rank bins 0-100 / 100-1000 / 1000-5000 plus random, so
  relabelling it measures the precision of the current top, stratified.
- If the CNN is ever resumed: first a small-sample overfit check, then
  track-level features (prong count, angles, closest approach) in the
  logistic instead.
- Questions for the user: crops per day (K), acceptable miss rate,
  goal (search vs efficiency measurement), the 4-grade definition.

## 2026-12-12 14:35 JST Action (Claude, fullscan): round-2 relabel material on Google Drive

- User asked to put the 300 round-2 crops on Google Drive. The review
  app's overview PNG is a projection only (no depth), so
  scripts/label_round2_sheets.py builds one JPEG per crop: overview on
  top, the 58 slices of the 50 um box below (numbered tiles). Output in
  the session scratchpad, uploaded to the user's Drive folder
  "E07 ラウンド2 付け直し（300枚）" with a grade sheet (id, grade,
  note) and the instructions (grades 0 junk/nothing, 1 fake crossing or
  single track, 2 physical vertex, 3 unclear). key.csv is not uploaded.

## 2026-12-12 15:45 JST Action (Claude, fullscan): thin-slab sheets for round-2 relabel

- User: projecting all slices is too much; project only a few slices
  around the DETECTED z. scripts/label_round2_thin.py: top row = min
  over the display-view slice nearest key.csv z_mm +-3 slices (~20 um),
  for the 150 um context and the 50 um box; bottom grid = every slice
  with the slab framed. Stage z is absolute, so z_mm maps directly to
  the neighbouring display view (229/300 crops are shown in a
  neighbour). All 300 rendered; uploaded to a subfolder
  "上下3枚の投影版（検出z中心）" of the Drive folder (old full-projection
  sheets kept).

## 2026-12-12 16:35 JST Action (Claude, fullscan): Drive layout for the round-2 relabel

- Drive: J-PARC/E07/fullscan/MOD108_PL12_2026-12-12/ with 000_等級の記入表
  (grades + legend), 000_判定の手引き, 000_元データ対応表 (image ->
  view JSON, scan DateTime, x/y px, z_mm, detected slice; no rank or
  group from key.csv), json/ (the 236 display-view JSONs), and
  001-300.jpg.
- Sheets (label_round2_thin.py, Fable advice): centre = darkest box
  centre within +-6 slices of the detected z (else the detected slice);
  left = min over centre +-2 slices (about one grain FWHM); right =
  single slices centre +-8, slab framed, detected slice marked "det".
  Measured |darkest - detected| over the 300 crops: median 3 slices,
  54 % within 3, 79 % within 6 (upper bound: junk can be darkest).
- Grading rule agreed with the user: when unsure between a vertex and
  not, grade 2 with "?" in the note; 3 only when truly undecidable.

## 2026-12-12 16:41 JST Plan (Claude, fullscan): line detection with the true pixel scale

- User asks whether the line (track) detection itself is right, and to
  proceed with Fable and the simulation session. Known: cross-view
  reproduction (segment_repro, 8 views, 2 px) A 54 % (control 24 %),
  B' 15 % (2 %); fake B' lines are born in stage 1. The code still
  assumes 0.29 um/px (true 0.507): graphdet E07_Z_SCALE = 3.8/0.29 =
  13.1 (should be 3.8/0.507 = 7.5), MATLAB distance constants in px were
  tuned for 0.29 um/px sims, vertex _EPS_PX 25 px = 7.3 um at 0.29 but
  12.7 um at 0.507. Method A Hough constants are px and were tuned on
  real images.
- Step 1: segment_repro extract/score with --z-scale (B' only, the same
  VX/VY 21-23 block), outputs under results/segment_eval_z<scale>/,
  for z_scale 7.5 and, if Fable agrees, px constants rescaled by
  0.29/0.507. Compare with the 0.29 baseline (scores.txt).
- Consulting Fable (which constants to rescale, metric) and the peer
  (pixel size used in the sims that tuned the MATLAB constants; whether
  a 0.507 sim with track truth can score lines directly).

## 2026-12-12 16:44 JST Advice (Fable + peer) and runs: B' scale

- Fable: z_scale alone is not enough; graphdet sees only hit coordinates,
  so scaling hit x, y by 0.507/0.29 = 1.75 (z_scale 13.1 kept) is the
  physically matched setting, equivalent to all px constants x0.57
  (no image resampling). Real hit spacing is 6 px x 0.507 = 3.0 um =
  10.5 sim px against the 3 px tuning. Cross-view reproduction is only a
  necessary condition (pile-up grains reproduce, and a stable bridging
  line reproduces too); grid-shift reproduction (41-48 %) bounds it.
  Compare A by (repro - control)/(1 - control): A 43 %, B' 13 %. A
  should be scored per merged 3D segment (duplicates inflate it).
  Order: (1) grid-shift on one view for current / z 7.5 / xy 1.75;
  (2) smaller CELL_PX; (3) embedded-truth recall at 0.507; (4) A
  merged, 24-pair rerun of the winner.
- Peer: the MATLAB constants come from e07/matlab simdata8 (0.29 um/px,
  3 um slices per the distfun1.m comment; not checkable in code).
  twoview v26 truth.json tracks[].polyline gives signal-track truth at
  0.507 um/px (z = slice x 4.0 um), so recall is measurable but not
  purity (background is real). Fully synthetic views with background
  truth exist only at 0.289 um/px (v20-v24); a 0.507 render is
  possible on request. zfix (z 3.8/0.507) lost on capture scoring
  earlier (71 -> 64 % at 12 um), a different yardstick.
- segment_repro.py: run_bprime() with --xy-scale, --z-scale, --out
  (hits cache shared). Running: 9-view extract+score with z 7.5;
  grid-shift on VX21 VY22 for z 4.0, xy 1.75, xy 1.75 + z 7.5
  (baseline: poly 45 % at 2 px).

## 2026-12-12 18:27 JST Result (Claude, fullscan): B' scale scan

Grid-shift reproduction of B' polylines (VX21 VY22, 64 scaled px, 2 px,
length): current (z 13.1) 45.1 %; z 4.0 45.1 %; xy 1.75 53.0 %;
xy 1.75 + z 7.5 52.7 %; xy 1.75 + cell 3 px 49.9 %.
Cross-view (8 views, 24 pairs, 2 px, segments >= 50 % reproduced,
control): current 14.7 % (2.2 %); z 7.5 14.6 %; xy 1.75 18.9 % (3.3 %),
>= 100 um 47.2 % (was 24.2 %). xy 1.75 splits into 68.7 k polylines
per view (was 30.1 k) at the same total length 1.06 m.
Reading: z_scale does not matter; the matched xy scale helps but
stays far below Fable's 60 % grid-shift bar, and a finer cell does not
help, so the fake lines are structural in stage 1, not a scale bug.
Next: ask Fable whether to (a) score signal-track recall on the
twoview v26 truth (peer) for current vs xy 1.75, (b) A merged-segment
rescoring, or (c) redesign stage 1.

## 2026-12-12 18:33 JST Plan (Claude, fullscan): signal-track recall on twoview v26 (Fable (a))

- Fable round 2: (a) first, as the yardstick for any stage-1 redesign;
  then A merged into 3D segments as a stage-1 candidate; stage-1
  redesign ideas (direction-consistent edges, image-checked gaps,
  tube-count significance, no 128 px grid). Pass bar: v26 recall not
  worse with lower overrun, higher net cross-view reproduction, >= 80 %
  lines kept under 10 % hit thinning.
- New scripts/twoview_recall.py: production hits per event (cached),
  cut to +-384 px around vertex 0, B' base and xy 1.75
  (segment_repro.run_bprime); per signal track in the inner +-320 px:
  rec, best, n_frag, overrun (covering polylines' share > 6 px / 3
  slices from the track). Purity is not measurable (real background).
- Input: e07-g4-hypernuclei data/images/twoview_v26_nagara{30,80}_A
  (110 events, read only). Output: results/twoview_recall/.

## 2026-12-12 19:48 JST Result (Claude, fullscan): B' signal-track recall on twoview v26

110 events (nagara30+80, A side), 863 signal tracks; cover 3 px / 2
slices, overrun = covering polylines' share > 6 px / 3 slices away.
base vs xy 1.75: rec .687 / .701, best .516 / .489, best >= .5 .518 /
.490, fragments 2.87 / 3.85, overrun .648 / .525 (paired -0.13).
By length (base): < 20 um rec .91 best .80 frag 4.0 overrun .82;
20-50 um .91 / .75 / 4.1 / .68; >= 100 um (pi-, proton) .47 / .26 /
1.7 / .50. Best by particle: pi- .13, proton .39, alpha / triton /
hypernuclei .75-.85.
Reading: short prongs are covered as points (~90 %) but the lines
covering them lie 70-80 % off the track (absorbed into long bridging
lines); long steep tracks are half missed. xy 1.75 cuts bridging but
fragments more. Purity not measurable (real background).
Output results/twoview_recall/ (tracks.csv, summary.txt).

## 2026-12-12 20:38 JST Result (Claude, fullscan): twoview v26 recall with Fable's yardstick

Angle 15 deg + control (+80 px) + hit ceiling: hit_rec .731 (ctl .238),
B' rec .260 (ctl .018), best >= .5 .226; xy 1.75 rec .236, overrun
.47 -> .33. Short heavy prongs: hits .96, lines .26 (< 20 um) to .52
(50-100 um). pi- hits .35 (ctl .23): lost before the line stage.
Dip >= 30 deg: rec .16 / .08 with hits .79 / .81. The pre-angle rec
.69 was mostly crossing lines. Conclusion: the line stage (B' stage 1)
is the main loss for heavy prongs; pi- is lost at binarisation.
Next: A merged into 3D segments on the same yardstick (Fable step 3).
Recorded in analysis-note and STATUS.

## 2026-12-12 21:16 JST Action (Claude, fullscan): method A on the twoview v26 yardstick

twoview_recall.py gains settings A (per-slice Hough segments, cached
<event>_A.parquet via rank_specials.tracks_of) and A3d (segments
chained across <= 2 slices: parallel 10 deg, perp 3 px, gap 10 px,
greedy one-to-one links; x, y axis by PCA, slice by a linear fit).
Free union-find percolated (one group = 78 % of segments), hence the
one-to-one chains. Running 110 events, settings base, xy1.75, A, A3d
(B' polylines cached), output results/twoview_recall/.

## 2026-12-12 22:07 JST Result (Claude, fullscan): A and A3d on the twoview v26 yardstick

110 events, 863 signal tracks (3 px / 2 slices / 15 deg; control +80 px):
rec (ctl, net): A .321 (.149, .17); A3d .331 (.132, .20); B' base .260
(.018, .24); xy1.75 .236 (.014, .22). best >= .5: .25 / .25 / .23 / .18.
Short heavy prongs (< 20 um, hits .96): net A .23, A3d .25, base .25.
Dip >= 30 deg: A / A3d ~.01 (per-slice Hough cannot see steep tracks),
base .16 / .08. A3d cuts fragments 5.2 -> 2.0 but not recall.
Reading: no line stage covers more than ~a quarter of the signal
tracks net of chance, although the hits hold 96 % of the heavy short
prongs. Short prongs (< 20 um, a few 6 px cells) may be beyond any
line finder; vertex finding for them may need a non-line route
(darkness / blob, as review_score already leans on).

## 2026-12-12 22:08 JST Result (Claude, fullscan): oracle line (Fable round 4, step 1)

Fable: the three line stages all near .25 could be a yardstick or hit
resolution limit; split it with an oracle (a line fitted to the hits
within 5 px / 2 slices of each truth track, same scoring).
Oracle rec .737 (ctl .005), best >= .5 .788, vs B' base .260 / .226.
By length: < 20 um .58, 20-50 .79, 50-100 .90, >= 100 .81. Dip 30-60
.72, >= 60 .50 (B' .16 / .08). pi- .76 and proton .84 (B' .05 / .32),
so sparse pi- hits still define a line.
Reading: the yardstick and the hits allow ~3x what B' / A deliver;
the line-building stage is the bottleneck, including pi- and steep
tracks. Short prongs < 20 um cap near .6 even for the oracle.
Fable's next: vertex-level star score at the hit stage (purity
measurable on real views), and a local radial line search around
candidate centres rather than a global stage-1 rewrite.

## 2026-12-13 14:35 JST Plan (Claude, fullscan): hit-stage star score (Fable priority 2)

Design, revised after Fable's review:
- Collapse runs of consecutive slices in one 6 px cell to a single point
  (depth-of-focus duplicates).
- Arms: for each outward ray from a centre, count hits in a fixed-width
  tube (xy 2 um, z 4 um). Arm length = contiguous filled 3 um radial
  bins from r0 (4 / 8 um) outward, one-bin gap allowed. Occupancy, not
  Poisson. Arms chosen greedily at least 20 deg apart.
- Star score: 2nd and 3rd longest arm. A variant merges back-to-back
  pairs (> 160 deg) into one through-track. Arms with dip >= 60 deg
  are counted separately.
- Candidates: every collapsed hit in the window; top ones refined by
  +-3 um jitter (1 um steps), NMS at 8 um.
- Evaluation on v26 (110 events, even/odd split for tune/eval):
  detections within 5 um / 2 slices of an in-view truth vertex are
  found (per vertex type and per event); all others are false
  positives per view (includes real background stars). Population with
  >= 3 visible arms (daughters with hit_rec >= .5) reported separately.
  Ceiling: same detector on truth-near hits only.
- Real 236 views and the comparison with review_score L come after the
  v26 shape is settled.

Inputs: results/twoview_recall/*_hits.npy (cached), v26 truth.json.
New: scripts/star_score.py. Outputs: results/star_score/,
logs/star_score*.out.

## 2026-12-13 14:56 JST Result (Claude, fullscan): window-wide star search stopped; star features add a little to darkness ranking

Window-wide search (scripts/star_score.py, nagara30_A ev0000 and
ev0002):
- 114,764 hits in the 768 px window collapse to 32,667 points
  (~9e-4 per um^3).
- A thick tube (xy 2, z 4 um) saturates: >= 3 arms everywhere.
- Thin tubes (1.0-1.2 / 2.0-2.5 um): truth vertices rank only in the
  top 3-15 % of window points.
- Fable: a stand-alone finder needs ~1e-5 rejection, more than three
  orders short. Stop the window-wide search and use the arms around
  darkness candidates instead (priority-3 shape).

Scoring at the darkness candidates (new scripts/star_at_cands.py, v26
A side, 110 events):
- Candidates: union (all A + B' dark top 770) within +-320 px of
  vertex 0, median 160 per event.
- Truth: 337 in-view vertices.
- Star features: max over +-3 um / +-1 slice for candidates and truth
  vertices alike.
- Match: 12 um in xy, 30 um in z.

| type | n | visible arms | >= 3 | has cand | dark top 16 | 64 | 256 |
|---|---|---|---|---|---|---|---|
| hypernucleus decay | 217 | 1.94 | .29 | .37 | .00 | .03 | .12 |
| capture | 110 | 1.72 | .15 | .40 | .03 | .05 | .15 |

- Visible arms (hit_rec >= .5) per vertex, 0 to 4: 21 / 99 / 137 /
  67 / 13. Only 24 % have >= 3.
- The star value at a truth vertex is in the top 1 % of the non-truth
  window candidates for 0-4 % of vertices, and in the top 5 % for
  7-13 % (four features). The same holds for the 296 vertices darkness
  misses. By Fable's criterion the window-wide search is stopped.
- In-window re-ranking (mean of darkness and star ranks):

| metric | darkness | + t12_s3m | + t10_s2nc |
|---|---|---|---|
| event top 4 | .20 | .14 | .19 |
| event top 16 | .29 | .42 | .41 |

- Top-16 differences: +.10 [+.02, +.18] (t12_s3m) and +.09 [+.01,
  +.17] (t10_s2nc), event bootstrap.
- Even/odd halves: +.16 / +.04 and +.13 / +.06.
- Top 4: no gain, slightly negative. Picked from four variants, so
  somewhat optimistic.

Reading:
- 60 % of truth vertices have no candidate at all; re-ranking cannot
  recover those.
- The star features complement darkness a little (+.1 at top 16), but
  darkness carries the very top.
- Next: Fable step 3 (signal-side upgrades: direction-aligned points,
  image rays), compared on the same metric.

## 2026-12-13 14:59 JST Result (Claude, fullscan): candidate-stage ceiling and the operating point (Fable rounds 5-6)

- New scripts/cand_ceiling.py. Outputs: results/star_score/ceiling.txt
  and ceiling_vertices.csv.
- Vertex tiers: T1 (>= 3 arms with hits) 80, T2 (2 non-collinear) 105,
  T3 152. Events with a T1/T2 vertex: 100/110.
- Arms counted on truth tracks: 58 % have >= 3; with hits, 24 %.
- Candidate stage (6 um, z 30 um, event level T1/T2, +80 px control
  in brackets):

| pool | recall (control) |
|---|---|
| A | .15 (.08) |
| A + B' top 770 | .46 (.11) |
| A + B' top 3000 | .71 (.16) |
| A + B' top 10000 | .85 (.34) |

- Darkness alone (A + B' top 3000, ranked by darkness), event recall:
  .01 at top 2 per view, .03 at 16, .07 at 64, .23 at 256 (control ~0).
- Fable's reading:
  - B' top 3000 is a good centre pool.
  - Darkness top K does not change when the pool grows, so any gain
    must come from features other than darkness.
  - At the operating point (~2 per view) darkness gives <= .2, so
    v26-type events need ranking better by more than an order of
    magnitude.
  - More review budget or a second-stage judge is the user's call.
- Next candidates (not started): two-view agreement -> star (centre
  search +-6 um) -> direction/brightness weights -> image rays. Each
  learned with an event split and compared at the same K.

## 2026-12-13 15:38 JST Plan (Claude, fullscan): fix the line stage (user: nothing about vertices can be discussed until line detection is right)

- Ranking work on hold.
- (1) Score B' stage-1 segments (detect_lseg_view) with the same
  yardstick: new setting seg1 in twoview_recall.py, v26 110 events,
  results/twoview_recall_seg1/.
- (2) Fable step 0 measurements, new scripts/line_truth_stats.py ->
  results/line_stats/:
  - residuals of truth-assigned hits (xy, z)
  - gaps and point density along tracks, per particle and dip
  - coverage of the oracle line cut at gaps
  - z run length of isolated grains (depth of field)
- (3) Then a grid-free seed -> follow line finder: acceptance by the
  expected chance count, no bridging, output in the stage-1 (2, 3, M)
  format.
  - Evaluation: the v26 yardstick and a shuffled null (xy +-15 um).

## 2026-12-13 15:47 JST Correction and results (Claude, fullscan): one-slice z offset; line-stage step 0

Correction:
- Export hits are 1-based in x, y and slice.
- Today's star_score / star_at_cands / cand_ceiling / line_truth_stats
  subtracted the origin from x, y only, so z was off by one slice
  (4 um).
- twoview_recall.py subtracts it from all three and is correct.
- Fixed and rerun. The conclusions stand:
  - Tiers: T1 82, T2 105, T3 150. Events with a T1/T2 vertex: 99/110.
  - Candidate stage (6 um, event level): A + B' top 770 .44 (control
    .12); top 3000 .73 (.17).
  - Darkness alone: .00 at top 2 per view, .22 at 256.
  - The star features' in-window gain at top 16 drops to +.01-+.09
    (t10_s2nc +.09 [+.01, +.17]).

Step 0 (new scripts/line_truth_stats.py, 863 v26 tracks,
results/line_stats/):
- xy residual of hits within 5 um of a track, median / 68 % / 90 %:
  1.6 / 2.8 / 4.3 um (control 3.0 / 3.7 / 4.7). The true-track hit
  width is sigma ~1-1.5 um.
- z residual is nearly flat over +-3 slices, even for hits within
  1.5 um in xy; mean offset -0.03 slice.
  - Heavy-track hits appear +-2-3 slices (+-8-12 um) around the true
    z (depth of field and blooming).
  - A single hit's z carries almost no position information.
- Run lengths of consecutive slices in one cell:
  - Isolated grains: 1 slice 73 %, 2 slices 21 %.
  - Track runs: 1 slice 36 %, with a 2-5 % tail at >= 8 slices.
- Gaps:
  - Heavy fragments (alpha, triton, hypernuclei): hits .95-1.00, almost
    no gaps.
  - pi-: hits .35, mean max gap 21 um. proton: .64 and 21 um.
- Oracle-line coverage cut at gaps:

| gap allowed | 4 um | 10 um | 20 um | 30 um | none |
|---|---|---|---|---|---|
| all | .73 | .76 | .80 | .83 | .89 |
| pi- | .33 | .43 | .54 | .64 | .77 |
| proton | .64 | .68 | .72 | .76 | .86 |

  - The pi- oracle .76 relies on bridging gaps. If only gaps <= 10 um
    may be crossed, its ceiling is about .43.
- Scoring of B' stage-1 segments alone (seg1) is still running.

## 2026-12-13 16:16 JST Result (Claude, fullscan): line-stage rebuild, round 1 (nagara30_A, 10 events, 76 tracks)

New module/seedfollow.py (grid-free; seeds and tube-run growth on
collapsed points):
- Elliptic tube W_XY 2 / W_Z 6 um. Growth with gap 10 um; lines of
  >= 40 um regrow with gap 20 um.
- Likelihood end cut, then trim. Acceptance by the expected chance
  count (Poisson tail x seeds).
- A hybrid (hy) grows B' polyline pieces first, as proposals.
- twoview_recall.py gains rec_clean (coverage by polylines with >= half
  of their own length on the track) and the setting sf.

B' stage 1 alone (seg1, 110 events, 3D 15 deg): rec .225 (control
.015), overrun .17; after integration (base) .260 and .47. So the
proposals come from the integrated polylines.

Comparison (xy 15 deg, 3 px, +-2 slices; 3D 15 deg in brackets):

| lines | rec | clean only | control | overrun | segments / window |
|---|---|---|---|---|---|
| B' base | .443 (.246) | .240 (.157) | .041 | .53 | 4,808 |
| new (sf) | .328 (.165) | .254 (.144) | .020 | .33 | 2,287 |
| hybrid (hy) | .348 (.208) | .271 (.168) | .025 | .38 | 2,324 |
| oracle line | .818 (.685) | .798 (.657) | .021 | - | - |

- B' only looked better on short heavy prongs because of bridging lines
  through the vertex. LLHe6 clean: B' .00, sf .17, hy .20.
- Loss breakdown: the best line from an on-track seed reaches only .36.
  Seeding and dedupe lose almost nothing; growth and the small number
  of points do.
  - A short heavy prong (LLHe6, 13 um) has 2.8 collapsed points on the
    6 px grid.
- Tried without gain: tube 3 um, no dedupe, W_Z 8 um, whitened PCA,
  likelihood end cut, heavy-point (z run >= 3) acceptance layer.
- z offset (hits vs truth): of the per-track median variance
  (24 um^2), 6 is between events and 20 within. Tracks with >= 30 hits:
  std 2.9 um. No dip correlation; median slope 1.00. Not a truth
  alignment problem; the yardstick stays at +-2 slices.

Reading:
- On the export hits (6 px grid), B', the new finder and the hybrid
  give about the same clean coverage (.24-.27). The new finder has
  about half the segments, control and overrun.
- Most of the gap to the oracle (.80) is knowing which hits belong to
  the track, plus bridging gaps; without truth, point positions alone
  do not decide it.
- Short heavy prongs lack information at the 6 px hit grid; going back
  to the images (slice stack) looks necessary.

## 2026-12-13 16:31 JST Plan (Claude, fullscan): line stage on 110 events and shuffled null (1); image-level line finder design (2)

(1)
- Add setting hy (seedfollow with B' polylines as proposals) to
  twoview_recall.py.
- Score base / sf / hy with rec_clean on 110 events, into
  results/twoview_recall_lines/ (hits and base polylines linked from
  the caches).
- Null: new scripts/line_null.py.
  - Run B' / sf / hy on hits moved randomly by +-15 um in x, y.
  - Line counts and total length per length bin, next to the real
    hits. v26 event windows (20 events).
  - Output: results/line_null/.
(2)
- Design a 3D line finder on the images (slice stack) with Fable. No
  implementation yet.

## 2026-12-13 16:47 JST Result (Claude, fullscan): 110-event comparison, shuffled null, image vs hit S/N

110 events (xy 15 deg, +-2 slices;
results/twoview_recall_lines/tracks_xyangle.csv):

| lines | rec | clean only | control | overrun | segments / window |
|---|---|---|---|---|---|
| B' base | .515 | .260 | .051 | .56 | 4,626 |
| hybrid hy (>= -1) | .348 | .257 | .022 | .39 | 2,229 |
| new sf (>= -1) | .337 | .242 | .020 | .39 | 2,192 |

- 3D 15 deg, clean only: base .150, hy .163, sf .141.
- The hybrid's gain on 10 events does not hold on 110. On the hits,
  every method gives about the same clean coverage.

Shuffled null (new scripts/line_null.py, 20 events):
- Each (cell, consecutive-slice) run moved randomly by +-15 / +-60 um
  in x, y.

| lines | shift | < 20 um | 20-50 | 50-100 | >= 100 um |
|---|---|---|---|---|---|
| B' | +-15 | .90 | 1.56 | 1.94 | 1.79 |
| B' | +-60 | .82 | 1.66 | 2.15 | 2.04 |
| sf | +-15 | .29 | 1.09 | 1.71 | .87 |
| sf | +-60 | .21 | .73 | 1.33 | .75 |
| sf (>= 2) | +-60 | .01 | .61 | 1.04 | .47 |

(values: null / real line count)

- The flattened cloud gives as many long lines as the real hits, or
  more. The real points are clumped and leave empty space, so they
  give fewer chance lines.
- The ratio is not a fake fraction. It does mean that point positions
  and density alone produce chance lines in about the same number as
  the real data.

Image vs hit S/N (new scripts/image_track_snr.py, 20 events):
- Measured on truth pieces. Image: optical density (40 px background)
  in an L x W box minus the boxes 8 px to each side, best of +-2
  slices. Hits: count of hits in the box.
- Null: random position, direction and slice.
- Share above the null 1e-3 quantile, L 20 px, W 2 px:

| | LLHe6 | alpha | hyperHe5 | triton | proton | pi- |
|---|---|---|---|---|---|---|
| hits | 1.00 | .57 | .90 | .76 | .20 | .03 |
| image | .33 | .33 | .40 | .30 | .07 | .01 |

- The null tail is heavy (7-9 sigma at 1e-3); real background tracks
  are in it.
- A plain box on the image loses to the hits (Otsu + classifier
  denoising).

Component alternative:
- The export (weighted_grid_hits) has component labels and a pixel
  count n per hit internally. It writes only (cx, cy, n), and the hit
  caches drop n.
- Trying it needs an export that keeps the component id.

## 2026-12-13 16:56 JST Result (Claude, fullscan): image retest and a chance-controlled operating point

Following Fable's advice (the two items below).

Image retest (scripts/image_track_snr.py --robust, 20 events;
results/image_snr_robust/):
- Minimum contrast over 4 sub-boxes along the line.
- Maximised over lateral shifts +-4 px and angles +-5 deg; the null
  gets the same maximisation.
- Background from 128 px tile medians; the brighter side box is used.
- Share above the null 1e-3 quantile, L 20 px, W 2 px:

| | LLHe6 | alpha | hyperHe5 | triton | proton |
|---|---|---|---|---|---|
| hits | 1.00 | .29 | .60 | .51 | .13 |
| image | .00 | .14 | .20 | .00 | .02 |

- The image does worse than with the plain box. By the decision rule,
  route A (image filters) is dropped.

Chance-controlled operating point (scripts/line_null.py --mode rotate,
10 events):
- Null: the hits of every 15 um tile rotated by a random angle about
  the tile centre.
- Score cuts chosen so that the null gives at most N lines >= 20 um
  per window; clean coverage on 110 events, xy 15 deg:

| null lines / window | 100 | 30 | 10 | 3 | 1 |
|---|---|---|---|---|---|
| sf cut | 8.2 | 13.1 | 17.4 | 23.6 | 28.0 |
| sf clean coverage | .080 | .057 | .037 | .024 | .016 |
| hy clean coverage | .093 | .064 | .042 | .033 | .031 |

- Even at 100 chance lines per window, position-only recall is below
  .1. Today's .25 lives where chance lines dominate.
- Caveat: real track pieces inside a tile survive the rotation. The
  null therefore holds some real lines, and the cuts come out strict.
- The original score (score 2 = 0.01 chance lines per window) is too
  lenient by orders of magnitude.

## 2026-12-13 17:14 JST Plan (Claude, fullscan): toward ML segmentation; richer export

The user asked whether ML segmentation (after Kasagi's code) is
needed. Discussed with Fable: go ahead, but the main risk is the gap
between synthetic and real images. Three parallel steps:

1. **Richer export** (fullscan, 1 day)
   - Per hit: component id, pixel count, darkness (mean, min),
     component orientation and elongation (PCA of the cell's pixels),
     consecutive-slice run.
   - On 20 events, measure the S/N of orientation-consistent points in
     a tube (weighted by n), in the same form as image_track_snr. This
     is the baseline ML has to beat.
   - Output: results/export_rich/ (planned).
2. **Ask the peer (e07-g4-hypernuclei) for fully synthetic views at
   0.507 um/px, 58 slices**, with labels.npz and grains.npz.
   - The existing fully synthetic sets (v19-v24) are 0.289 um/px only.
   - Vary blur, depth of field, contrast, fog density, grain size,
     illumination and slice step (3-4 um) widely.
3. **Compare track cross-sections**, synthetic vs real (width,
   darkness, gaps, depth spread).
   - Then the minimal ML run:
     - input: 2.5D (3-5 slices);
     - output: track probability and doubled-angle orientation;
     - labels: centre line drawn as a band about 3 px wide, invisible
       stretches not positive, two classes;
     - embedded images used only as a positives-only term on signal
       pixels.
   - Evaluate on v26: (3a) oriented S/N, (3b) rec_clean calibrated with
     the rotation null.
   - Proposed pass marks: transfer >= 80 % of the synthetic validation
     value; proton S/N >= .4, alpha >= .8; rec_clean >= .25 at 10
     chance lines per window; length-matched AUC on the manual labels
     >= .7.

Caveats:
- Dropping the image route only says that hand-made boxes lost.
  Minimum over sub-boxes of L 20 is unfair to LLHe6 (about 16 px).
- The hit values changed between the two runs (alpha .57 -> .29). The
  second run also maximised over shift and angle on the null; the
  sample was the same 20 events.

## 2026-12-13 17:22 JST Result (Claude, fullscan): richer export and oriented hit S/N

- Added export_hits_grid(rich=True) in module/matlab_export.py; the
  default is unchanged.
  - Extra columns: component id, component pixel count, component and
    cell orientation and elongation (pixel PCA), mean and max
    intensity.
- scripts/export_rich.py: run on 20 events. The first 4 columns match
  the cached hits on every event. Output: results/export_rich/.
- scripts/rich_hit_snr.py: same truth pieces and null as
  image_track_snr (plain mode). count reproduces the earlier hit values.
- orient: sum of n over points in the box whose cell orientation is
  within 15 deg and whose elongation is at least .5.
- Share above the null 1e-3 quantile (count -> orient):

| L, W | LLHe6 | alpha | deuteron | hyperHe5 | triton | proton | pi- |
|---|---|---|---|---|---|---|---|
| 20, 2 | 1.00 -> 1.00 | .57 -> .71 | .93 -> .93 | .90 -> .80 | .76 -> .84 | .20 -> .23 | .03 -> .03 |
| 20, 6 | .67 -> .67 | .29 -> .52 | .87 -> .87 | .50 -> .60 | .35 -> .74 | .10 -> .16 | .02 -> .04 |
| 10, 2 | .75 -> .67 | .43 -> .53 | .73 -> .77 | .46 -> .68 | .49 -> .71 | .13 -> .20 | .03 -> .04 |

- At the 1e-4 quantile (10, 2): LLHe6 .08 -> .42, triton .08 -> .38.
- Component-level orientation (orient_c) is worse than the cell-level
  one; components merge with background grains.
- Reading:
  - Orientation helps the heavy tracks (W 6: alpha .29 -> .52, triton
    .35 -> .74).
  - It does not help protons or pi-. Their points are sparse round
    grains with no orientation, so binary points run out of
    information for light particles here.
  - ML baseline: proton .23, alpha .71 (L 20, W 2, 1e-3). Fable's
    proposed pass marks (proton .4, alpha .8) are well above it.

## 2026-12-13 17:44 JST Result (Claude, fullscan): orientation-gated lines; proton upper bound

**Orientation-gated lines** (scripts/oriented_lines.py, v26 110 events,
xy 15 deg)
- Input: elongated cells of the rich export only (elongation >= .5).
- Added Config.ang_tol_deg to module/seedfollow.py: a point joins a tube
  only if its orientation is within 15 deg of the line's xy direction,
  and the chance density is scaled by the matching fraction.
- Null: 15 um tiles rotated, orientations rotated with them.
- Clean coverage at the cut that keeps at most N chance lines (>= 20 um)
  per window:

| N | o2 (2 um tube) | o3 (3 um tube) | plain sf |
|---|---|---|---|
| 1 | .099 | .089 | .016 |
| 10 | .155 | .145 | .037 |
| 100 | .230 | .242 | .080 |

- o2 at N = 10 per particle: deuteron .62, triton .34, proton .25,
  alpha .17, hyperHe5 .07, LLHe6 .02, pi- .03 (sf .00-.09).
- At a chance-controlled operating point, recall is about 4 times
  higher.
- Short heavy prongs (LLHe6, hyperHe5, alpha) stay low. LLHe6 has about
  2.8 collapsed points, so a finder that needs 4 points cannot find it.
  That is the job of a vertex-centred search.
- Fable's proposed mark (heavy tracks >= .3) is met only by triton and
  deuteron.

**Proton upper bound** (scripts/long_tube_snr.py, 110 events, hits after
denoising)
- Hits counted in a tube (xy 1.5 um, +-2 slices) along the known 3D
  truth path, corrected for the per-track z offset.
- Null: the same shape rotated and moved, keeping 5 um away from the
  signal.
- Share above the quantiles of the raw counts, null pooled per event:

| length | proton 1e-3 / 1e-4 / 1e-5 | pi- 1e-3 / 1e-4 | triton 1e-3 / 1e-4 |
|---|---|---|---|
| 25 um | .25 / .12 / .06 | .04 / .01 | .80 / .44 |
| 50 um | .30 / .17 / .08 | .05 / .01 | .96 / .70 |
| 100 um | .38 / .22 / .10 | .06 / .03 | 1.00 / 1.00 |

- Even with the path known, protons reach .22 at 1e-4 over 100 um,
  short of the .6 mark.
- A median / MAD sigma is unusable for integer counts with many zeros;
  switched to empirical p-values.
- The same test on hits before denoising is running.

## 2026-12-13 17:59 JST Result (Claude, fullscan): proton upper bound before / after denoising, side-subtracted

- The same upper-bound test on hits before denoising
  (export_rich.py --denoise off, 110 events; results/export_rich_raw/).
- --side subtracts the mean of two tubes shifted by +-5 um sideways.
- Protons over 100 um, share above the pooled null quantiles:

| hits | 1e-3 | 1e-4 | 1e-5 | median proton / null |
|---|---|---|---|---|
| after denoise | .38 | .22 | .10 | 69 / 8 |
| before denoise | .52 | .25 | .11 | 109 / 28 |
| after, side-subtracted | .41 | .22 | .11 | - |
| before, side-subtracted | .53 | .29 | .10 | - |

- The classifier denoising barely hurts proton separation (1e-4:
  .22 -> .25).
- Subtracting the sides changes nothing. The null tail comes from
  random lines that happen to lie along background tracks, not from
  local density.
- Many proton pieces have few hits (after denoising, the lower 25 % of
  25 um pieces have <= 3). Over many stretches the proton grains are
  not seen.
- Conclusion: with single-view binary hits, protons and pi- stay below
  30 % at 1e-4 even with the path known.
- Not checked: whether the synthetic proton rendering (grain density
  and darkness) matches real protons. If it does not, this conclusion
  is a property of the simulation.

## 2026-12-13 18:02 JST Result (Claude, fullscan): proton upper bound, null redone (Fable's point)

- Fable's point: the earlier null tail was made of lines lying on real
  background tracks.
- Redo 1 (--null-rotate): null pieces counted on the cloud with 15 um
  tiles rotated.
  - 100 um quantiles at 1e-3 / 1e-4 / 1e-5: 77 / 96 / 114 hits (null
    median 9).
  - Protons above them: .44 / .34 / .27.
- Redo 2 (--cover): instead of the hit count, the number of 2 um path
  bins that hold a hit (a clump counts once per bin).
  - Protons (100 um, 50 bins): median 27; null median 6.
  - Share above 1e-3 / 1e-4 / 1e-5: after denoising .32 / .27 / .22,
    before .47 / .34 / .17.
- The rotated null still has a heavy tail. Clumps (heavy-track pieces
  near the vertex, beam, junk) survive the rotation, and a long-baseline
  finder meets the same clumps.
- Summary:
  - Even with the path known, about a third of protons pass 1e-4. Only
    about half of their path bins show a grain.
  - Not impossible in principle, but on a single view about 30 % of
    protons looks like the ceiling.
  - pi- is .03-.07 at 1e-4; dropped.
- Caveat: the synthetic proton grain density is not yet checked against
  real protons; to be checked with beam tracks (Fable).
- Next: (a) make the oriented sf the main line.
  - Score it by the oriented n-sum, minimum 2 points.
  - Recheck the null for short lines: real short lines inside a 15 um
    tile survive the rotation.
  - Then compare with B' in twoview_recall (per particle) and on real
    views.
  - ML on hold.

## 2026-12-13 20:08 JST — plan: weighted oriented sf, minimum 2 points, short-line nulls

- module/seedfollow.py: opt-in `Config.weighted` (sixth hit column =
  weight, summed per collapsed run; the line count becomes W / w_mean
  in a continuous Poisson tail). Default behaviour unchanged.
- scripts/oriented_lines.py: variants o2, o2w (weighted by the pixel
  count n), o2m2 (min_points 2), o2wm2 (both); nulls rot15 (as before),
  rot5 (5 um tiles) and rot15shuf (rot15 plus orientations permuted
  over the points); B' added by polyline length cuts (BASE_CUTS from
  results/line_null_rot), sf by SF_CUTS.
- Input: results/export_rich (110 events), results/twoview_recall_lines.
  Output: results/oriented_lines_v2/{tracks.csv, summary.txt}. The old
  results/oriented_lines stays.

## 2026-12-13 20:40 JST — result and next: weighted oriented sf (v2), plan v3

- results/oriented_lines_v2 (110 events, rot15 null, N = 10 chance
  lines >= 20 um per window, rec_clean): B' .009, sf .037, o2 .155,
  o2wm2 .195 (LLHe6 .02 -> .12, hyperHe5 .07 -> .15, triton .34 ->
  .43). rot5 and rot15shuf give fewer null lines than rot15, so rot15
  is the conservative null.
- Fable: keep rot15 (rot5 as the optimistic side); report lines
  < 20 um real vs null at the same cut; null = lower bound on fakes;
  even / odd split and event bootstrap; cap the weights before trying
  other weights; then real views (rot15 cut check on 3-4 views,
  adjacent-view reproduction against epsilon from the A / B sides).
- Plan v3: module/seedfollow.py `weight_pow`, `weight_cap` (opt-in);
  oriented_lines.py variants o2, o2wm2, o2wcm2 (cap 3 x median),
  o2wsm2 (square root); short / long line counts real vs null;
  even / odd halves and bootstrap. Output results/oriented_lines_v3.

## 2026-12-13 21:00 JST — v3 result, plan v4: separate cut for short lines

- results/oriented_lines_v3: at the rot15 cut (N = 10 long chance
  lines), lines < 20 um are chance-dominated: o2wm2 null 168 vs real
  108 per window, o2 28 vs 37; rot5 likewise. The short-prong gain of
  v2 is not chance-controlled. Even / odd halves agree (o2wm2 N = 10:
  .169 / .222 by dataset half, bootstrap .184-.206). The cap and the
  square root lower the long-line rec_clean (.166 / .185 vs .195).
- v4: a second cut so that the null also keeps at most N short lines
  per window; sf and B' drop their short lines. Output
  results/oriented_lines_v4.

## 2026-12-13 21:15 JST — v4 result: weights do not help once short lines are controlled

- results/oriented_lines_v4 (rot15, N = 10 long + 10 short chance
  lines per window, rec_clean): o2 .146, o2wsm2 .146, o2wcm2 .138,
  o2wm2 .133, sf .037, B' .009. Per particle (o2): LLHe6 .01, alpha
  .16, deuteron .61, hyperHe5 .07, proton .24, triton .32, pi- .03.
- Short heavy prongs are not separable from chance as stand-alone
  lines (look-elsewhere); they need a vertex-conditioned search later.
- Proposed: o2 (unweighted, min 4 points) as the line finder; next
  real views (rich export of VX/VY 21-23, rot15 cut calibrated on the
  real views, segment_repro reproduction vs null and control, epsilon
  from the twoview A / B sides). Asked Fable.

## 2026-12-13 21:25 JST — plan: o2 on real views (real_oriented_repro.py)

- Fable agrees: o2 is the line finder; short prongs go to a later
  vertex-conditioned search (where the weights may be retried).
- New scripts/real_oriented_repro.py on VX/VY 21-23 (VX22VY22 skipped:
  classifier labels). extract: rich export -> results/real_oriented/
  <stem>_rich.npy (first 3 columns checked against results/
  segment_eval/<stem>_hits.npy). lines: o2 on real and rot15 null,
  with run time per view -> <stem>_lines.npz. score: one pooled cut
  over all views at N chance lines per twoview window area (long and
  short separately), per-view spread reported; segment_repro matching
  of real, null and shifted control per length bin -> repro.csv,
  summary.txt. Then epsilon on twoview A / B with the same cut.

## 2026-12-13 21:15 JST — note: times of the four entries above

- The headers 20:40, 21:00, 21:15 and 21:25 JST above were written
  without checking the clock; they were in fact written between about
  20:30 and 21:15 JST, in that order. Content unchanged.
- Plan: rich export of the twoview B side (results/export_rich,
  twoview_v26_nagara{30,80}_B, 110 events) for epsilon.

## 2026-12-13 21:36 JST — result: o2 on real views, epsilon from twoview A / B

- results/real_oriented (8 views): pooled rot15 cut, N = 10: 168 real
  vs 20 null lines per window (views 17-24); 16 s per view.
  Reproduction R (N = 10): 20-50 um .46, 50-100 um .55, >= 100 um .65;
  control <= .012, null ~0.
- results/twoview_epsilon (same cut and matching, B mapped to A):
  signal epsilon .68 / .85 / .89; background lines in the same images
  .46 / .58 / .64 (agree with the real views). Purity (R-c)/(eps-c)
  .64-.74; chance <= 12 %.
- Synthetic signal vs real background hits on o2 lines >= 50 um: hits
  per um 1.84 vs 1.71, n 15 vs 13, elongated .73 vs .77, aligned .47
  vs .47.
- Note: the B-side lines of results/oriented_lines_realcut_B/lines are
  symlinked into results/oriented_lines_realcut/lines.

## 2026-12-13 21:46 JST — checks on the purity estimate (Fable's four)

- real_oriented_repro.py: pnull (tiles fixed on the plate, same
  rotation in overlapping views), per-line rows with score, "loose"
  match against the other view at N = 100. twoview_epsilon.py: same
  plus particle, score quartiles and hit-level A -> B reproduction.
- N = 10: pnull chance lines reproduce .044 / .074 (same cut), .20
  (loose). Loose R on real views .54 / .60 / .68 (20-50 / 50-100 /
  >= 100 um). R by score quartile .42 -> .60 (real views), signal .60
  -> .92. Particle epsilon: proton .82-.85, pi- .59-.64. Hits: all .60,
  signal .87; along o2 lines >= 50 um signal median .985, background
  median .82 (bimodal). Purity with eps_chance .07: .64 / .62 / .70
  (lower-side estimate; eps likely a bit high).

## 2026-12-13 22:05 JST — result: non-reproduced lines sit at the view border

- scripts/twoview_hit_support.py (new) -> results/twoview_hit_support.
  Orientation-matched hit support (control .03): background lines are
  bimodal, the low mode at the border (share < .5: .83 within 100 px,
  .23 at 300-600 px); signal lines do not degrade at the border
  (synthetic lacks border degradation). Interior pass at >= .5:
  background .77, signal .86.
- Line R by border distance: real views .29 / .49 / .68, twoview
  background .24 / .42 / .64, signal .88 / .68 / .74. Interior purity
  ~.8-.9 (+-.1). Border lines: real one-sided or border fakes, open;
  operationally use lines detected > 300 px from their own border.
- Fable agrees to report; next (user approval needed): blind human
  labelling with decoys and a border stratum; full 2,000-view run at
  N = 100 saving score, border distance and the rich export.

## 2026-12-13 23:59 JST — Plan: full-scan o2 run and blind line labelling (user approved both)

- New scripts/fullscan_oriented.py (owned). Input: AREA00 IMAGE00_AREA00, 2,025
  views. Output: results/fullscan_oriented/{views/<stem>_rich.npy,
  views/<stem>_lines.npz, classifier.pkl, manifest.json, cuts.json,
  lines.parquet, views.csv, summary.txt}.
  - Per view: rich export, o2 real and rot15 null lines, all segments before
    any cut, with point membership (rich-export rows), stage x/y/z and seed.
  - Classifier trained once and pickled; hash in the manifest. BLAS threads
    set to 1. Writes are atomic; a rerun resumes.
  - Cuts from the pooled null at N = 100, 30, 10; labelled views flagged.
- module/seedfollow.py: opt-in Finder.segments(detail=True) returns line id,
  point count and members per segment; the default output is unchanged
  (checked on VX21VY21).
- Pilot first: results/fullscan_oriented_pilot, 20 views (the 9 earlier real
  views plus corners and centre), check against results/real_oriented, peak
  memory per worker, stop and resume.
- Labelling (after the run): about 200 real o2 lines, about 20 % decoys from
  the per-view rot15 null at the same cut, matched in length, dip, depth and
  border distance. Extra strata: about 20 lines under the N = 100 cut, and
  optionally 10 to 15 known v26 signal lines. Analysis fixed before reading
  answers. Key kept local only.

## 2026-12-14 00:18 JST — Pilot passed; full run started; labelling design and analysis fixed before any answer

- Pilot (results/fullscan_oriented_pilot, 20 views):
  - Real lines and rich exports are identical to results/real_oriented.
  - Stop and resume work.
  - Memory: 28 GB RAM and 9.3 GB GPU with 20 spawn workers.
  - The per-view checks are uniform over the plate.
- Full run started at 00:09 (results/fullscan_oriented, commit ea3a521, about 6 h).
- New: fullscan_oriented.py support (real-view hit support, pair depth offset).
  - Pilot interior: orepro median .61, control .034, share < .5 .30, matching twoview's .30.
- Labelling set (scripts/label_lines.py; results/label_lines/key.csv kept local, never shown):
  - Interior: 8 cells × 15.
    - 20–50 µm: support (< / ≥ .5) × score (hi passes N10; mid passes N30 but not N10).
    - 50–100 and ≥ 100 µm: by support only, since long lines nearly all pass N10.
  - Edge (own border < 300 px), 40 lines:
    - neighbour interior with low support, 15;
    - neighbour interior with high support, 15;
    - neighbour border too, 10.
  - Sub (20–50 µm, under the N30 cut): 20.
  - Decoys:
    - rot15 null at N30, 20–50 µm only (long null lines hardly exist), 40;
    - real long lines moved to a random place in the same view ("shift"), 12.
  - 20 repeats at least 50 crops apart.
  - 5 practice crops, rendered apart and not scored.
  - All lines plate-distinct by 30 µm; views with training labels are excluded.
- Analysis, fixed now:
  - P_track counts "track" and "track_overrun" as real; P_clean counts "track" only.
  - Each is given three ways: strict lower ("unclear" counted false), central ("unclear" dropped), strict upper ("unclear" counted real).
  - The "unclear" share is reported per stratum; strata above .2 are read weakly.
  - Purity is weighted by the population count of each stratum:
    - N10 uses the hi cells; N30 uses the hi and mid cells.
    - Lines under 20 µm are out of scope.
  - Intervals are Jeffreys per stratum; the weighted sum is combined by Beta draws.
  - Decoy yes-rate f (null and shift apart):
    - if f ≤ .1, report it beside the purity, uncorrected;
    - if f > .1, the primary value is the corrected p = (p_obs − f)/(1 − f), with a reliability note.
  - The edge strata are compared with the interior weighted to the same length mix.
  - The support effect is the purity at low vs high support; differences under about .25 are not resolvable.
  - If repeat agreement is below .8, the errors are widened.
  - Prediction: the central interior P_track is near .8–.9. It is confirmed if the interval overlaps .75–.95.
    - Lower would mean reproducing fakes, such as blob joins.
    - Higher would mean epsilon was overestimated.

## 2026-12-19 21:15 JST — o2 full run: support done, label crops ready, view-residual map planned

- `fullscan_oriented.py support` finished: 4,422,141 long lines, 4,279,511
  with support; dz0 median -0.5 um. Interior (both views >= 300 px from
  the border) 1,857,675 lines: orepro median .615, control .036, share
  < .5 .283 (pilot .30). Others 2,564,466: median .472, share < .5 .510.
- `label_lines.py sample` + `render`: 252 crops (232 distinct + 20
  repeats) in `results/label_lines/crops/`, 5 practice crops, guide
  `results/label_lines/INSTRUCTIONS_ja.md`. Strata: int 120, edge 40,
  sub 20, decoy 40, shift 12. The sample, orepro v1 and the cuts are
  frozen; any corrected support (v2) is added as a separate column.
- The user asked whether FEDRA (OPERA) helps. Fable's ranking: (b) view
  alignment residuals / correction, (c) merging duplicate lines across
  overlapping views, (a) chi2 matching instead of the box, (d) EdbVertex
  as a design reference, (e) OPERA fake-rate estimates (later). Edge
  lines are as frequent as the area share (.49-.56 vs .50) but their
  support halves, which points to geometry (lens distortion, field
  curvature) as much as to image degradation.
- Next (owned files: new `scripts/view_residual_map.py`, output
  `results/view_residual_map/`): for a random sample of neighbour pairs
  (right and up), match elongated hits of view A to view B with a loose
  box, and map the median residual (dx, dy, dz - dz0), match rate and a
  40 um shifted control on an 8 x 8 grid of image position. Flat
  residuals with a falling rate = degradation; growing residuals =
  geometry, correctable. Also check where the 142k lines without support
  sit. Reads `results/fullscan_oriented/views/` only.

## 2026-12-19 21:19 JST — border findings; secondary label analyses declared before any answer

- view_residual_map: geometry is not the cause (systematic xy <= 1.5 px,
  dz <= .5 um). Single-view statistics: hit density falls to 1/4 at the
  corners; elongated hits align radially toward the border (aberration);
  lines parallel to the border within 100 px are almost never reproduced
  (orepro median .12, share < .5 .91) = artefacts. Long lines >= 512 px
  from the border: tangent/radial density .78 (centre cell .96); this is
  the orientation systematic of the efficiency, quoted next to any
  synthetic-efficiency claim (synthetic data have no aberration).
- Declared now, before any label is seen (the primary analysis of
  2026-12-14 is unchanged, including the prediction interior P_track
  .8-.9; strata are not redrawn):
  - Exploratory: interior P_track radial (within 45 deg of radial) vs
    tangent. About 30-40 lines per side; a difference under about .25
    is not resolvable and no difference is not read as equality.
  - Edge strata split post hoc by the recorded distance (< 100 px vs
    100-300 px) and orientation (radial / tangent).
  - Prediction: edge lines < 100 px, parallel to the border and with
    low support are mostly not_track.
  - Radial lines in rings 1-2 carry up to about 20 % excess; whether
    fakes or better-detected tracks is open until the labels.
- Next, duplicate merging (c), owned files: new ,
  output : representative =
  the most central detection; lines < 100 px from their own border are
  left out of the catalogue (files kept); lines seen only by a border
  view while a central view of the same place has none are flagged, not
  dropped; a coverage map of central detection is the denominator at the
  plate rim. Duplicate removal only: fragments of a long track across
  view borders are linked later, so the count is of segments, not
  tracks.
- Noted for the next export version: drop hits within 100 px of the
  image border; check the preprocessing edge handling; hit density is
  lower at the top than the bottom of each view (illumination or tilt).
- Correction to the entry above (shell quoting dropped two names): the
  owned file is `scripts/merge_views.py` and the output is
  `results/fullscan_oriented/catalogue.parquet`.

## 2026-12-19 21:30 JST — duplicate merge done (merge_views.py); next: vertex-conditioned short prongs

- merge_views.py (2.4 min): 6,629,021 lines; dropped as covered by a
  more central line 2,545,616; kept 4,083,405; midpoint < 100 px from
  the border 676,130 left out; catalogue 3,407,275 (N100).
- Primary catalogue (agreed with Fable): in_tile = the midpoint lies in
  the tile of its own view (one view per place, >= ~530 px from the
  border). N10: 1,049,552 segments (long 923,463), 518 per view.
  Union and border_only (.222 at N10) are secondary; which to use is
  decided after the labels.
- Checks: in_tile lines linked (share >= .2) to another kept in_tile
  line 3.0 %; in-tile lines lost to a line outside its tile 2.0 %.
  Null lines in the same tiles at N10: chance share long .058, short
  .570 (short lines at N10 are mostly chance).
- Plate cells seen at >= 300 px by some view: 97.4 %.
- Transitive clustering was tried first and chained a long line in one
  view with its pieces in the next; kept as the starting point for the
  later linking of fragments across view borders.
- Reporting rules for counts: segments, not tracks; biased to flat,
  dense, >= 20 um lines (synthetic clean coverage ~.15; orientation
  systematic tangent/radial .78 at >= 512 px); purity provisional until
  the labels; quote N10 with N30 and N100; per unit area, rim and
  classifier-training views stated.
- Next (Fable): vertex-conditioned short-prong search, measured first as
  an upper bound on v26 truth vertices vs non-truth candidates (B'
  darkness top and o2 two-line convergences), with the star-search
  lessons (same centre maximisation on both sides, null from non-truth
  candidates, chance calibrated by orientation shuffle / tile rotation,
  event split, T1/T2/T3 strata, event-level metric at operating K, no
  darkness weights). A plan entry comes before any run.

## 2026-12-24 14:10 JST — plan: vertex-conditioned short prongs, upper bound first

- Owned: new `scripts/vertex_prongs.py`, output `results/vertex_prongs/`.
  Reads `results/export_rich/` (v26 twoview nagara30_A, nagara80_A; 110
  events), `results/sim_eval/`, the v26 truth, and the o2 lines in
  `results/oriented_lines_realcut/lines/`. No new rendering, no real-view
  run, nothing written to the other repo.
- Statistic: elongated hits (elong >= .5, slices collapsed) at 4-25 um
  from a centre whose orientation is within 15 deg (x, y) of the radial
  direction, grouped into arms along rays (thin tube, contiguous filled
  length). Features: 2nd / 3rd longest arm, 2nd arm not back-to-back,
  3rd after merging back-to-back pairs, summed length of the top 3. No
  darkness weight (synthetic tracks are paler than real ones).
- Same centre maximisation (+-6 um in x, y; +-2 slices) for truth
  vertices and candidates. Chance: orientations permuted among the
  elongated hits of the window, same maximisation; reported raw and as
  the excess over the permuted mean. The old unoriented star at the same
  centres is the reference.
- Negatives: non-truth candidates (A + B' darkness top 3000), and
  convergences of two o2 lines as a second pool.
- Split: even events tune (choice of feature), odd events evaluate.
  Strata T1 / T2 / T3 as cand_ceiling. Metrics: share of truth vertices
  above the 10 %, 1 %, .1 % tail of the non-truth candidates, and event
  recall (T1/T2) at K = 2, 16, 256 per view next to darkness.
- Fixed before the run, on the odd events, T1+T2 at the true position,
  1 % tail: >= .30 go on to a ranker; < .10 stop this statistic; between
  the two, discuss. T1 alone is reported but does not decide.
- Labels have not arrived; the label sample stays frozen.

## 2026-12-24 14:22 JST — vertex-conditioned prongs: stopped by the fixed rule

- vertex_prongs.py, 110 events, 43,871 negative candidates. Odd events,
  T1+T2 truth vertices (n 96) above the 1 % tail: oriented .01, excess
  over permuted .00, unoriented star .02, permuted orientations .03.
  Rule: under .10 = stop. Orientation adds nothing over the permuted
  level; the small overall separation (AUC .70 against .69 permuted) is
  local hit density. Two-line convergences as negatives are worse.
- Positive control (prong_control.py, 881 true prongs, true centre and
  direction, no maximisation): injected ideal hits fill .96 (code is
  right); real hits fill .19 against .03 in random directions (heavy
  .30, proton .10, pi- .03). A wider tube (2 um, 8 um, 30 deg) gives
  heavy .64 against .19 random. So a signal exists for a known centre
  and direction, and is lost in the maximum over 405 centres and all
  directions (second arm of a negative 13.6 of 21 um).
- The tube scan is a diagnostic after the decision; the statistic is not
  re-tuned on these events. Next step under discussion with Fable.

## 2026-12-24 14:24 JST — plan: line-seeded prongs, factor 1 (coverage of truth vertices by o2 lines)

- Fable agrees with the stop and with seeding on long lines. Target
  population: events where an o2 line passes or ends at the vertex.
  Final recall = coverage x prong detection, measured separately.
- Factor 1, new `scripts/line_coverage.py` -> `results/line_coverage/`,
  110 v26 events, saved o2 lines (N = 30 cut of the full run). A vertex
  is covered if a line passes within 3 um (x, y, perpendicular) and 8 um
  in depth, the foot on the line or up to 10 um beyond an end; "ends" =
  foot within 10 um of an end, else "through". Control: vertices moved
  40 um in 8 directions.
- Rule fixed now, raw event coverage (any T1/T2 vertex): >= .40 go on;
  .20-.40 only if factor 2 is strong; < .20 stop. Vertex level (T1+T2)
  quoted, guide .30 / .15. Invalid if the control exceeds 1/3 of the
  coverage (radius too loose).
- Factor 2, only if factor 1 passes: prongs >= 20 deg off the line,
  centre along the line +-10 um and +-2 slices, wide tube (2 um, 8 um,
  30 deg) as primary, thin tube secondary (chosen after seeing the
  positive control on all events); negatives = ends of real in_tile o2
  lines. Go on: >= .30 at the 1e-2 tail and >= .15 at 2e-3; stop: < .10
  at 1e-2. The B side is a secondary, not independent, check.

## 2026-12-24 14:25 JST — factor 1 passes (.77); factor 2 details fixed

- line_coverage.py: events with a T1/T2 vertex (99): covered .77
  [.73, .81], control .11 -> go on. T1 .70, T2 .54, T1+T2 .61 (control
  .07); ends .54, through .16 of the vertices.
- Factor 2, new `scripts/line_prongs.py` -> `results/line_prongs/`.
  Centre = the line end (truth: the end of the nearest covering line; if
  that line passes through, the foot, which is optimistic). Score = the
  largest share of the 7 radial bins (4-25 um) filled by oriented hits
  in one tube >= 20 deg off the line, both ways; ties by the number of
  hits in that tube. Negatives: both ends of random in_tile catalogue
  lines (N = 30 cut), 40 real views x 250 lines = 20,000 ends. Same code
  and grid on both sides. Rule as fixed above, wide tube, covered T1+T2.
  Also reported: thin tube, line ends of the same synthetic windows away
  from any truth vertex, event recall at K per view.

## 2026-12-24 14:26 JST — line-seeded prongs, factor 2: stopped by the fixed rule

- line_prongs.py: 114 covered T1+T2 vertices against 20,000 real in_tile
  line ends. Wide tube (primary): .19 / .00 / .00 above the 10 % / 1 % /
  .2 % tails -> STOP (rule: < .10 at 1 %). Thin tube: .20 / .04 / .00.
  Same against synthetic line ends away from any vertex.
- The wide tube is saturated: mean score .96 at real line ends, .97 at
  truth. Event recall K = 256 is .24, no better than chance (256 of
  1,319 ends per view = .19 for a single end).
- Together: o2 lines reach .77 of the T1/T2 events, but neither a free
  centre nor a line end separates short prongs from background in the
  present hits. No further tube or threshold tuning on these events.

## 2026-12-24 14:27 JST — plan: vertices from line pairs only (convergences)

- Fable: the hit-stage search for short prongs is closed. One check left:
  ideal prongs through the line_prongs code (`--control`).
- New `scripts/line_pairs.py` -> `results/line_pairs/`. Reads the saved
  v26 o2 lines and the in_tile catalogue (N = 30 cut); nothing else runs.
- Convergence: closest points of two lines within 3 um in x, y and 8 um
  in depth, angle 20-160 deg, both lines with an end within 10 um of it
  along the line (V). T shape (one ends, the other passes) counted
  apart. Points within 6 um merged. Truth match: T1/T2 vertex within
  6 um in x, y and 10 um in depth.
- Measured: event recall on v26 (99 events; control = vertices moved 40
  um, 8 directions); V points per real view; chance = the second line of
  every pair moved 40 um; share of recalled events that darkness top 256
  misses.
- Rule fixed now, V shape: go on if recall >= .25 and <= 50 per view
  (strong: <= 10); stop if recall < .10, or < .25 with > 200 per view;
  otherwise go on only if >= .5 of the recalled events are missed by
  darkness, with a second-stage ranker. Invalid if the control exceeds
  1/3 of the recall. The 10 um is not moved afterwards. Real convergences
  include true reactions, so the count is not a fake count.

## 2026-12-24 14:29 JST — line pairs: between the limits, go on with a second-stage ranker

- line_prongs.py --control: 200 ideal prongs fill every bin (1.01, 1.01),
  so the factor 2 stop is not a code error.
- line_pairs.py, V shape (both lines end within 10 um of the point):
  event recall .26 of 99 (26 events; control .01); T1 .17, T2 .20 of the
  vertices. Real in_tile: 84.8 points per view (sd 18.2), chance (one
  line moved 40 um) 38.2. 77 % of the recalled events are missed by
  darkness top 256 (.28 alone; union .48).
- Rule: recall >= .25 but > 50 per view -> between; missed share >= .5
  -> go on, with a second-stage ranker. With 99 events the .26 is not
  clearly above .25. T shape: recall .12, 101.5 per view, chance 58.3.

## 2026-12-24 14:31 JST — plan: what are the V points above chance (real views only)

- Fable: a real / shifted likelihood ratio can only remove the 38 chance
  pairs of 85 (at most 1.8 x) and would favour broken tracks. First look
  at the excess = real - shifted, without the v26 truth.
- New `scripts/line_pair_excess.py` -> `results/line_pair_excess/`, all
  real in_tile views. Per V point: angle between the two arms (pointing
  away from the point), shorter length, larger end distance, and the
  number of further lines ending there >= 20 deg off both. Chance of a
  further line: the same count with all lines moved 40 um.
- Angle cut, decided from the real excess only: if excess / chance at
  140-160 deg is over 1.5 x that at 60-120, keep 20-140 deg.
- Later ranking rule (26 recalled v26 events, threshold set on real
  views): K = 8 per view, >= 9 events go on, <= 5 stop, 6-8 weak; K = 2
  quoted only (>= 5 strong). One formula, one evaluation; neighbour
  support kept out of the main formula. The user is not asked for more
  labels until the 252 lines are back.

## 2026-12-24 14:33 JST — V points above chance: mostly near-parallel pairs

- line_pair_excess.py, 2,025 real views, 84.8 V per view, chance 38.2.
  Excess / chance by angle between the arms: 20-40 deg 5.5, 40-60 1.2,
  60-80 .29, 80-100 .06, 100-120 .30, 120-140 1.1, 140-160 3.2. Of the
  excess of 46.5 per view, 30.2 sits at 20-40 and 140-160 and 4.4 at
  60-120. Reading (not checked by eye): double detections, kinks and
  pieces of single tracks, not vertices.
- Fixed rule -> keep 20-140 deg. It did not foresee the 20-40 excess; a
  lower limit is open, to be set before any v26 angle is looked at.
- Points where more lines end (total lines): >= 3: 5.87 per view against
  2.22 by chance; >= 4: .59 / .20; >= 5: .106 / .019 (about 215 / 38 on
  the plate). Same caveat: a thick track found twice also adds lines.
- line_pairs.py was refactored (pairs(), real_jobs()); summary identical.

## 2026-12-24 14:35 JST — ranking of V points: one formula fixed, evaluated once; star catalogue apart

- Fixed before any v26 angle or rank is looked at. New
  `scripts/line_pair_rank.py` -> `results/line_pair_rank/`.
  - Keep V pairs with the arms 40-140 deg apart (symmetric excess, real
    views only). Order: sum of the two end distances, smallest first.
    Points within 6 um merged, best first.
  - Branch, real views only: if within 40-140 deg the excess / chance of
    the larger end distance at 0-4 um is under 1.5 x that at 6-10 um,
    the distance does not tell chance apart; order by the x, y gap of the
    two lines instead.
  - Threshold s_K: K points per real view. Rule unchanged: of the 26
    recalled v26 events, >= 9 at K = 8 go on, <= 5 stop, 6-8 weak and
    not continued. Random order gives about 26 K / (points per view).
    K = 2, 32 and the union with darkness are quoted.
- Star catalogue, separate from this rule: new `scripts/line_stars.py`
  -> `results/line_stars/`. Lines of one view within 20 deg, 3 um
  sideways, 8 um in depth and overlapping by half the shorter length are
  one track (higher score kept). Arms = lines ending at the point, taken
  by score, >= 20 deg from every arm taken; opposite arms (>= 160 deg)
  are flagged as through-going; two through pairs only = crossing.
- Then crops of about 30 stars and 10 pairs at 20-40 deg, looked at by
  Claude to get a first idea only; not a reference judgement.

## 2026-12-24 14:37 JST — V ranking stopped; points with 5+ arms are mostly real stars

- line_pair_rank.py (one evaluation). Within 40-140 deg the end distance
  still tells chance apart (excess/chance .96 at 0-4 um, .52 at 6-10) ->
  order by the distance sum. 49.2 points per view; 22 of the 26 events
  pass the angle cut. K = 8: 5 of 26 (random 4.2) -> STOP. K = 2: 1
  (1.1); K = 32: 16 (16.9). Line pairs cannot rank v26 type events.
- line_stars.py: 660 -> 573 lines per view after removing second
  detections. V points with >= 3 / 4 / 5 / 6 arms on the plate: 16,401 /
  1,277 / 154 / 23, chance 3,872 / 233 / 13 / 1; merged stars 15,203 /
  1,178 / 137 / 22.
- star_sheets.py, looked at by Claude (one look at minimum projections,
  not blind, not a reference judgement): >= 6 arms: 17 of 22 clear
  stars, 3 likely (6, 8, 17), 2 not (7, 9). 5 arms: 5 of 8 clear stars.
  Pairs at 20-40 deg: none of 10 a star, about 5 on a single track, the
  rest unclear. Random places: none of 10 centred on a star.

## 2026-12-24 14:38 JST — plan: star catalogue against known stars and existing candidates

- New `scripts/star_check.py` -> `results/line_stars/check.txt`,
  `stars_plate.parquet`. Known: the 70 eye-judged good stars
  (real_vertices_good_v6.csv), chosen from method A, so the number is
  "share of A-found good stars also in the o2 catalogue", biased high
  as a recall (both methods like flat, straight, many-armed stars).
- Fixed before looking: match 10 um in x, y and 15 um in depth on the
  plate; by >= 3 / 4 / 5 arms with Wilson 68 % intervals; control =
  known stars moved 40 um; also without the classifier-training views.
  Other direction: catalogue stars with no A and no B' darkness top-770
  candidate within 10 / 30 um, and those outside the darkness top 16 /
  256 of the view, with the same shifted control. No stop rule; guide:
  >= .5 at >= 4 arms.
- Blind look at 4-arm points (no crossings): 40 plus 10 decoys moved 40
  um, shuffled by script, key unread until the marks are written down.
  Claude's marks, not a reference judgement.

## 2026-12-24 14:39 JST — star catalogue v2: lines of the whole view, stars kept by their own position

- Known stars in v1: .06 at >= 4 arms, .17 at >= 3 (box 10-30 um makes no difference). Only 1.9 lines end at a known star (control .16); 22 of 70 have none. v1 uses in_tile lines (midpoint in the tile), so a star near a tile edge loses arms.
- `line_stars.py --whole` -> `results/line_stars_whole/`: every N = 30 line of the view, stars kept if they lie in the view's own tile. Same arm rules. Reported next to v1 on the same known stars; the choice is thus not independent of them.

## 2026-12-24 14:45 JST — star catalogue: moderately pure, but misses most known stars

- Known good stars (70, from method A) also in the catalogue: >= 3 arms
  .17 [.13, .22], >= 4 .06 [.04, .09], >= 5 .04 [.02, .07]; controls
  <= .004. Far under the .5 guide. A looser box changes little (.23 at
  30 / 60 um). `--whole` (lines of the whole view) gives the same three
  numbers and 18 % more 4-arm points, so tile edges are not the cause.
  Reading: too few lines are found and end at the star (mean 1.9 per
  star, control .16; 22 of 70 have none).
- Stars without crossings: >= 4 arms 1,047, of them 290 (.28) with no A /
  B' candidate within 10 / 30 um and 819 (.78) outside the darkness top
  256; >= 5 arms 137, 11 (.08) and 74 (.54). Whether they are stars is
  only previewed.
- Blind look at 4-arm points (marks saved before the key was read,
  Claude's marks): 12 of 40 clear stars, 5 maybe; decoys 0 of 10.

## 2026-12-24 14:47 JST — plan: why lines miss the known stars; purity from old labels

- New `scripts/star_causes.py` -> `results/line_stars/causes.txt`. In_tile
  lines (N = 30) aimed at a known star (within 5 um in x, y, 15 um in
  depth, prolonged up to 50 um): ends there (nearest end within 10 um),
  stops short (10-50 um before), passes through. Control: stars moved 40
  um. Per star, how many reach 3 directions >= 20 deg apart when short
  and through lines are added.
- Old eye labels (404 crops of method A: 70 good, 84 unclear, 250 bad)
  within 10 um in x, y of a catalogue point (these crops have no depth):
  share of good among the judged ones, by number of arms.
- If a new counting rule follows, it is tuned on the even known stars
  and quoted on the odd ones.

## 2026-12-24 14:47 JST — causes: lines stop short, but mostly the prongs have no line

- star_causes.py, 70 known stars, lines aimed at one (control): ends
  there 1.89 (.24), stops 10-50 um short 2.59 (.48), passes through .59
  (.28); 14 % of the stars have no aimed line.
- Stars with >= 3 directions >= 20 deg apart: ending lines only .10
  (control .000), + short 30 um .17 (.004), + through .20 (.004), short
  50 um + through .27 (.007). So a new counting rule could at best about
  double or triple the share; 73 % of the stars lack 3 lines whatever
  the rule. All 70 were used here, no rule was chosen.
- Old eye labels near a catalogue point (x, y only): >= 3 arms 17 good,
  6 unclear, 9 bad of 32 (.53 good; .17 among all 404 judged); >= 4: 4 of
  5 good; >= 5: 3 of 3. These crops were chosen by method A rankings, so
  this is not the purity of the whole catalogue.

## 2026-12-24 14:51 JST — plan: line directions as a ranking feature; image rays at line ends

(1) `scripts/star_feature.py` -> `results/line_stars/feature.txt`. The 404
old eye labels, good against unclear + bad. Base: review_score and
darkness of the nearest A candidate (within 10 um x, y). Added: number of
line directions aimed at the place (star_causes; ends / ends + short 30 /
all, short 30). Logistic fits on the even side (split by view), where the
one feature is chosen; one evaluation on the odd side. Metric: share of
the good ones in the top third. Adopt if it rises by >= .10 and the lower
end of the 90 % interval (bootstrap over views) is above 0; otherwise no
evidence. Known caveat: star_causes already used all 70 good stars.
(2) `scripts/image_prongs.py` -> `results/image_prongs/`. Centres as in
line_prongs (along the line +-10 um, +-2 slices); ray 4-25 um, 7 px wide,
every 5 deg, end up to +-4 slices off, not within 20 deg of the line;
score = mean optical density of the ray minus the two flanks, over the
robust spread of the same quantity in that image, best ray. Same 114
covered T1 / T2 vertices, real in_tile line ends (40 views x 100 lines),
synthetic far ends. Rule: share of vertices above the real tail >= .30 at
1 % and >= .15 at .2 % GO; < .10 at 1 % STOP; otherwise between. Only a
negative is decisive (synthetic images favour the signal).

## 2026-12-24 14:55 JST — correction plan: positions of the old crops are 5-10 um off

- The first star_feature run dropped 266 of 404 crops, and the old crop
  positions scatter by 5-10 um around the present candidates. star_causes
  counted lines within 5 um of those positions, so its "73 % lack 3
  directions" may be too pessimistic. The first odd-side number (gain
  +.07, no evidence) stands as recorded but rests on 68 crops.
- `star_causes.py --recentre` -> `causes_recentred.txt`: largest number of
  directions over centres within 12 um (2 um grid) and depth 0, +-15 um;
  the control (stars moved 40 um) is maximised in the same way.
- Exploratory, not a decision: 404 labels, cross-validated over views,
  base = largest review_score and darkness of A within 15 um, with and
  without the recentred directions; AUC with bootstrap over views.

## 2026-12-24 14:56 JST — CORRECTION: lines do reach most known stars; image rays STOP

- Withdrawn: "73 % of the known stars lack 3 lines whatever the rule"
  (star_causes). The old crop positions are 5-10 um off and the count
  allowed 5 um. (The crop names do carry a display slice; "no depth" was
  also wrong.)
- Recentred (12 um, depth +-15 um; control maximised alike), known stars
  with >= 3 directions: ends .47 (.025), ends + short 30 um .69 (.071),
  all with short 30 .79 (.104). >= 4: .19 (.000), .33 (.002), .37 (.004).
  The v1 catalogue finds only .17 / .06, so its star definition loses
  them, not the line finder. Its purity numbers are unchanged.
- Old labels, 328 crops (67 good), cross-validated AUC: A score alone
  .623, + directions .705-.766, every rule's 90 % interval above 0.
  Exploratory: six rules, known stars reused, positions maximised.
- star_feature (fixed plan): odd side gain +.07 [-.27, +.36], NO
  EVIDENCE. Kept as recorded, but 266 of 404 crops had been dropped by the
  nearest-candidate match, so it says little.
- image_prongs (v26-type, 114 vertices): above the real 1 % / .2 % tails
  .09 / .04, STOP (< .10). Against synthetic far ends .02 / .00. Control
  with drawn rays 10.3 against noise 3.9.

## 2026-12-24 14:58 JST — plan: star catalogue v2, choice of the definition

- Offset of the old crops: scatter, not a convention error (A candidates
  within 15 um: mean +.28 / -.10 +- .33 um, sd 7 um, no slope). Match
  boxes for these crops are therefore 15 um x, y and 30 um depth.
- `scripts/star_rules.py` -> `results/star_rules/`. Independent search,
  in_tile N = 30 lines, seeds = closest points of line pairs. A line at a
  point ends (+-10 um), stops short (up to 20 / 30 / 50 um) or passes
  through. Directions = axes >= 20 deg apart in 3D, so a broken track or
  a crossing line counts once. Seven rules: ends; ends + through; ends +
  short 20; ends + short 30; all short 30; all short 50; capped (>= 2
  stopping within 30 um, through lines add at most 1). Two tolerances
  (3 / 8 and 5 / 15 um). Chance: seed pair kept, all others moved 40 um,
  merged in the same way.
- Choice, fixed now: among rule x tolerance x (>= 3, 4, 5 directions)
  with chance / real <= .25, the largest share of the 70 known stars minus
  its control. If none is <= .25, v1 stays. The 70 stars are tuning data
  from here on: that share is not a performance claim.
- Purity comes from new human labels. v26-type vertices are closed: "with
  the present inputs and the methods tried, not reducible to a checkable
  number".

## 2026-12-24 15:01 JST — star catalogue v2: 2,731 points, blind preview 29 of 40 stars

- Chosen by the fixed rule (star_rules, 42 combinations): lines that end
  at the point or stop up to 30 um short, tolerance 5 / 15 um, >= 5
  directions. 2,731 points, chance share .21, known stars .29 (control
  .002; tuning value; v1 >= 4 arms .06 in a smaller box).
- Old labels within 15 um: 24 of 70 good, 2 of 84 unclear, 2 of 250 bad.
  The good ones are tuning data and all crops were picked by method A.
- Blind preview, Claude's marks saved before the key was read: 29 stars,
  9 maybe, 2 no of 40; decoys 0 of 10. Not a human judgement.
- 391 points (.14; control .67) have no A / B' candidate. In the preview
  only 2 such points were drawn (1 maybe, 1 no), so nothing is known yet
  about the new ones. v2 is mainly a short, clean selection from the
  existing candidates.
- v26-type vertices closed; do not repeat: star search over the field,
  oriented prongs at candidates, prongs at line ends, line pairs, their
  ranking, image rays. Not tried: learning on images, a finer input
  scale.

## 2026-12-24 15:03 JST — plan: human labels of the star catalogue v2 (fixed before any answer)

- `scripts/label_stars.py` -> `results/label_stars/` (key.csv is not shown
  to anyone). 95 distinct + 10 repeats: v2 with an A / B' candidate, 5
  directions 25; the same, >= 6 directions 20; v2 without a candidate 20;
  next tier (ends + short 20, 3 / 8 um, >= 4 directions, not in v2) 15;
  A candidates not in v2 10; random places 5. 4 practice crops apart.
  Places within 15 um of an old label or of a tile of the Claude preview
  are left out of every pool.
- Labels good / unclear / bad: is there a star (3 or more tracks from one
  point) in the ring (15 um) at the depth shown.
- Main number: purity of v2 weighted to its pool; lower = good / all,
  upper = (good + unclear) / all; Jeffreys per stratum, combined by
  sampling. Prediction .6-.8. If the lower estimate is >= .5, v2 becomes
  the first-tier list. Next tier: exploratory only. v2 against A
  candidates outside v2: effect of the v2 condition. Random places
  > .1 good, or repeats agreeing < .8: widen / flag. This gives no
  efficiency.
- No key, stratum or repeat is shown before the answers. The line labels
  (252) stay as planned; the order is the user's choice.

## 2026-12-25 12:31 JST — Plan: star catalogue v3 (acceptance rule fixed before running)

- The user asked for the list to be rebuilt (no reason given). Working aim: more stars at the chance share of v2. v2 and its label set (no
  answers yet) are kept.
- `scripts/star_v3.py` -> `results/star_v3/`. Same lines (in_tile, N = 30) and seeds as v2.
  1. Refit the vertex to the lines near the seed that end there or stop up to 30 um short (weighted least squares, sigma 2 um in xy, 6 um in
     depth, lines within 2.5 sigma).
  2. Score = sum over directions 20 deg or more apart, the two seed lines excluded, of log(signal density / chance density): a 2D normal
     against the local number (30-100 um around) of lines of the same kind (ends / 10-20 / 20-30 um short). 3 directions or more. No tuning.
  3. Merge within 10 um, best score first.
- Chance: the seed pair stays, all other lines move 40 um, and the whole procedure is run again. Four azimuths decide; the four between them are
  kept for the final number. v2 is measured again with the same eight. The score itself is not trusted as a probability.
- Accept if (1) at the v2 count the chance share is lower than v2 by .05 or more, or (2) at the v2 chance share the count is 1.3 times or more;
  and also: gain above 2 sd between azimuths, known stars .23 or more at the v2 count, share of points in the top 1 % of views not above v2.
  Otherwise v2 stays.
- No fit, and a constant chance density, are run for reference only. No weight for A candidates in this round: it would push new stars down.
- If accepted, the label sample is redrawn from the union of v2 and v3, with the plan recorded before any answer.

## 2026-12-25 12:43 JST — Star catalogue v3 (fit + local chance) rejected, v2 stays

- All 2,025 views, 620 s. Deciding azimuths: v2 chance share .221 (sd .010). v3 has .431 at the v2 count and 665 points at the v2 share; the
  held-out azimuths agree (.436, 643 points; v2 .219). Neither condition is met. Known stars 16/70 (v2 20/70).
- Reference versions: without the refit (local chance only) .191 at the v2 count and 4,030 points at the v2 share (sd 286, 1.48 times); with the
  refit but one chance density per view .512 and 456 points. The refit hurts and the local chance helps, probably because the fit also moves
  towards chance lines (not checked).
- The version without the refit would meet the count condition, but it was declared reference only before the run, so it is not adopted. A test of
  it needs a new fixed plan and the four azimuths not yet looked at for this version.
- The user wants the line quality settled first: star work stops here until the 252 human line labels are in.

## 2026-12-25 12:44 JST — Plan: how the human line labels decide the star input (fixed before any answer)

- The analysis and prediction of 2026-12-14 and 12-19 (interior .8-.9) stay. This is what follows from them. No answers yet. Based on Fable's
  proposal, checked on the data.
- Star input (in_tile, N = 30, 1,335,643 lines): none under 100 px from the border, .015 under 300 px. Under 20 um .110, 20-50 um .651 (.264 fail
  N = 10), 50 um or more .239. **The label set has only lines of 20 um or more, so it says nothing about shorter ones.** The edge strata do not
  change the star input.
- Quantity: P_track = (track + track_overrun) / (all - unclear), weighted to the stratum populations; 90 % intervals.
- (i) Gate (interior, passing N = 10, 90 lines): .75 or more with lower limit .6 or more: lines are fine, go on to stars. Otherwise .6 or more: go
  on with (ii). Under .6: no star work, repair the line stage first.
- (ii) 20-50 um failing N = 10 (30 lines): under .5, or .25 or more below group (i) with the interval of the difference excluding 0: use only
  N = 10 lines at this length. Below the N = 30 cut (20 lines): the cut is not relaxed; only if within .1 of the previous group is relaxing it
  examined by (iii). Low support (orepro) is not a cut: neighbours see the tile centre only near their borders, so real lines score low there.
- (iii) Groups not settled above, and lines under 20 um: compare star lists with and without them; leave them out if the chance share falls by .03
  or more and the count by 10 % or less.
- (iv) Decoys (decoy + shift) called a track: over .1 the corrected value is the main one; over .25 no exclusion by (ii), review the labelling.
  Repeat agreement under .8: wider errors, and (ii) only if the interval of the difference excludes 0.
- Stars afterwards: fix the lines, then rebuild v2 and the nofit version of star_v3 (definition fixed here, constants as they are). One evaluation
  on new chance catalogues (four new azimuths, 40 and 60 um), same acceptance rule as v3. If it passes, draw the label sample from the union with
  v2. The old 105 crops are not used.
- How to read the display (left pair for the place, right image through depth for the decision, meaning of overrun) was explained to the labeller
  before any production answer.

## 2026-12-25 12:51 JST — Line review page opens at the depth of the line

- Asked for by the user. `label_lines.py render` writes `start_slices.json` (slice at the middle of the line) and the review page shows it first
  (before: the middle of the stack). Crops, sample and analysis plan unchanged; no production answer existed yet.

## 2026-12-25 13:38 JST — Human line labels (252): interior lines pass, P_track .87

- `scripts/label_lines_result.py` -> `results/label_lines/result.txt`, analysis as fixed on 2026-12-14, 12-19, 12-25. 90 % intervals.
- Interior, N = 10: P_track .89 [.77, .94] (unclear as false: .83 [.71, .90]). Decoys called a track .12 together (null 6/37 = .16, shift 0/12),
  above .1, so the corrected .87 [.72, .93] is the main value. N = 30: .88 [.77, .91], corrected .85 [.73, .90]. Agrees with the prediction
  (.8-.9); gate (i) passed.
- By length (N = 10): 20-50 um .84 [.67, .93], 50-100 um 1.00 [.90, 1.00], 100 um or more .99 [.88, .99].
- 20-50 um failing N = 10: .83 [.70, .91], kept. Under the N = 30 cut: .81 [.62, .93], within .1, so relaxing the cut is examined by (iii).
- High minus low support .01 [-.12, .14]: low support does not mark a false line.
- Edge (exploratory, few): under 100 px tangent .56 [.30, .79] (9), radial 1.00 (10); 100-300 px 1.00 (21). The prediction "mostly false" for
  lines along the border under 100 px is not confirmed (about half).
- Repeats 17/20 the same. Caution: median 1.7 s per crop and no overrun at all, so nothing is claimed about line lengths (P_clean). These labels
  give no efficiency.

## 2026-12-25 13:38 JST — Plan: lines for the stars, and the check of the nofit version (fixed before running)

- `scripts/star_v4.py` -> `results/star_v4/`. Stage 1 (lines), v2 rule: present lines; without lines under 20 um; present lines plus those of 20 um
  or more up to N = 100. Chance: 40 um, four azimuths, new random numbers. Drop the short lines if the chance share falls by .03 or more and the
  count by 10 % or less. Add the weaker lines if the share rises by less than .03 and the count by 10 % or more. Otherwise keep the lines.
- Stage 2: v2 and nofit (as defined in star_v3) on those lines, one evaluation on eight other new chance sets (40 and 60 um, four azimuths each).
  Decision on the mean of the eight, same rule as v3 (share lower by .05 at the same count, or 1.3 times the count at the same share; gain above
  2 sd, known stars .23 or more, share of the top 1 % of views not above v2). 40 and 60 um are also shown separately.

## 2026-12-25 13:40 JST — Notes on the line labels, and the next star labels (fixed before the star_v4 result)

- Rules given to the labeller on request (before or during production is not known): a track longer than the rails is a track; a track at another
  angle is not_track if less than half of the line length stays between the rails, track_overrun if half or more; a track far from the line in
  depth is not_track, 2-3 slices off is the same track.
- Reading: 20-50 um is "about .8, systematic +-.1". One labeller. End points were not assessed. The correction (.87) is already by length.
- Next star labels (70 crops): if star_v4 passes, both lists 24, nofit only 18, v2 only 8, A candidates in neither 6, chance catalogue points 8,
  repeats 6; if not, v2 40, A candidates 8, chance points 8, repeats 6. Decoys are chance catalogue points, not random places (0/10 in the
  preview: too easy).
- Analysis: list purity weighted by stratum; low = good / all, high = (good + unclear) / all; if chance points are called good over .1 the
  corrected value is the main one. Adopt if the low estimate is .5 or more and "nofit only" is not .25 or more below "both" (18 crops show only
  large differences).
- Page: open at the depth of the star; the guide starts with the definition (3 or more tracks from one point) and crossings of passing tracks (bad).

## 2026-12-25 13:53 JST — star_v4: lines unchanged, the nofit version passes (human labels next)

- 802 s, `results/star_v4/`. Stage 1: present lines 2,731 points / chance .224; without lines under 20 um 2,203 / .204; with lines up to N = 100
  2,782 / .225. Neither rule is met, so the lines stay.
- Stage 2 (eight new chance sets): .182 (sd .007) at the same count against .212 (.016) for v2; 1.47 times (.15) the count at the same share
  (1.35 at 40 um, 1.58 at 60 um). Passes by condition (2) and the side conditions; not by (1), the drop is .03, not .05.
- New list `stars.parquet`: 3,997 points (4 directions 2,144, 5 or more 1,851, 3 directions 2), chance share .21, known stars .314 (v2 .286:
  22 against 20 stars, a small gain). Whether the added points are stars is for the human labels; until then v2 stays the official list.

## 2026-12-25 13:55 JST — Star label set (70 crops) ready

- `scripts/label_stars_v4.py` -> `results/label_stars_v4/` (key.csv is not shown). Pools: both 1,845, new list only 2,046, v2 only 588, A
  candidates in neither 412,522, chance points 6,248 (over the cut of the new list, more than 15 um from both lists). Places of old labels and
  previews are left out of every pool.
- Analysis as fixed before. "Both" is a match within 15 um in x, y (depth ignored). The old 105 crops are not used.

## 2026-12-25 13:56 JST — Plan: image learning for short heavy prongs, order of the gates (fixed before answers and runs)

- The user's go-ahead covers the small gate tests. Full training or more synthetic data needs a new question. Failure is the likelier outcome.
- Aim: long lines stay with o2; only heavy prongs of 20 um or less. Positive pixels are heavy, dark, thick tracks of any length; length is
  decided afterwards.
- Gate 0 (human eye): `scripts/label_prongs.py` -> `results/label_prongs/`, side A of twoview_v26 only, kept apart from later training and test
  events. Synthetic vertices with a heavy prong of 8-20 um 24, far ends of long synthetic tracks 12, ends of long real lines 16, real stars (old
  good labels) 8, repeats 6: 66. Places jittered by +-5 um. Answers yes / unclear / no (does a short thick prong start in the ring).
  Accuracy = mean of the yes share on synthetic vertices and the no share on the 28 negatives, unclear counted wrong: .8 or more go to gate A,
  under .65 stop, between ask Fable. Real stars are only reported. The two kinds of negatives are also shown apart: real line ends may hold real
  prongs.
- Gate A (one small network, one setting): prongs at line ends in unseen events and unseen background views; against both real line ends and
  synthetic far ends .30 or more at the top 1 % and .15 or more at .2 %, and .15 above the best baseline without learning (hits; darkness only) at
  1 %. Under .10 at 1 %: stop.
- Gate B (real data), in the same test: 40 or more real short prongs accepted by eye; recall at 1 % at least 60 % of the synthetic one and .2.
- Against leaks: synthetic structures among the negatives, synthetic darkness matched to real tracks and varied, check that an empty embedding
  equals the original, split by event and background view, only places 530 px or more from the border, high-scoring negatives checked by eye.
- Material: about 1,000 heavy prongs under 20 um in the v26 embedded sets (evalV 308, nagara 306, twoview side A 339, others 61); shared events
  not checked yet.

## 2026-12-25 13:56 JST — Gate 0 set (66 crops) ready

- `results/label_prongs/` (key.csv is not shown). Pools: synthetic vertices 41, synthetic far ends 19, real line ends 1,439 (of a sample of
  2,000 lines), real stars 43. The 6 practice crops carry their answer in the name. Separate from the 70 star crops, in any order.

## 2026-12-25 13:56 JST — Correction: about 700 distinct short heavy prongs, not 1,000

- 101 of the 110 events of twoview_v26 side A are the events of v26_embed_nagara (91) or tune (10) on other backgrounds. Distinct heavy prongs
  under 20 um: about 700 (evalV 308, nagara 306, evalA 33, tune 28, few from twoview alone), under Fable's 1,000.
- evalV (100 events) shares neither events nor views with the others: gate A is tested on evalV and trained on nagara, tune and evalA. twoview is
  used up by gate 0. Gate 0 shares 101 events with training, but it tests the eye, not the network.
- About 370 prongs for training; pixels of long heavy tracks are positives too. A loss could mean no information or too little data, so a curve
  against the training size is reported.
