"""Vertex crop review/labelling server.

Usage:
  python scripts/review_crops.py [--crops DIR] [--labels FILE] [--port N]

Default crops dir : results/vertex_crops_v6/
Default labels CSV: results/vertex_crops_v6_labels.csv

--categories a,b,c replaces the default good/bad/unclear; keys are
1, 2, 3, ... in the order given. If a directory named after a crop
(e.g. 001/ beside 001.png) holds per-slice PNGs, the page shows them
beside the crop: W/S or Up/Down step through the slices, P plays; O
toggles the same slices from <crop>/ov/ (e.g. with a drawn overlay).
A click on the slice image records its pixel position and the slice
shown (click_x, click_y, click_slice); --click-required a,b refuses
those labels until a click is made. An optional START_FILE in the crops
dir, {crop name without .png: slice file name}, sets the slice shown
first (default: the middle one).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import time
from pathlib import Path

from flask import (
  Flask, jsonify, redirect, render_template_string,
  request, send_file,
)

# --- category definitions (label, keyboard key, CSS colour) ---
CATEGORIES = [
  ("good",    "1", "#4a4"),  # clear vertex candidate
  ("bad",     "2", "#c44"),  # background / fake
  ("unclear", "3", "#888"),  # uncertain, revisit later
]
# Extra CSV columns per label, and the longest note kept
_EXTRA_FIELDS = ("ts", "note", "seconds", "click_x", "click_y",
                 "click_slice")
_NOTE_MAX = 200
START_FILE = "start_slices.json"
# Colours handed out in order to categories given on the command line
_PALETTE = ["#4a4", "#c44", "#c84", "#888", "#48c", "#a4a"]


def parse_categories(spec: str) -> list[tuple[str, str, str]]:
  names = [c.strip() for c in spec.split(",") if c.strip()]
  if not names or len(names) > len(_PALETTE):
    raise SystemExit(f"--categories needs 1-{len(_PALETTE)} names")
  return [(n, str(i + 1), _PALETTE[i]) for i, n in enumerate(names)]

_TMPL = """
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Vertex Crop Review</title>
<style>
* { box-sizing: border-box; }
body { background:#1a1a1a; color:#ddd; font-family:sans-serif;
     margin:0; display:flex; height:100vh; overflow:hidden; }
#sidebar { width:230px; background:#252525;
       border-right:1px solid #444;
       display:flex; flex-direction:column;
       flex-shrink:0; padding:10px; gap:8px; overflow-y:auto; }
h3 { font-size:0.75em; color:#666; text-transform:uppercase;
   margin:6px 0 3px 0; }
.info { font-size:0.78em; color:#aaa; word-break:break-all; }
.mono { font-family:monospace; }
.cat-btn {
  width:100%; padding:10px 8px; cursor:pointer;
  border:1px solid #555; border-radius:4px;
  font-size:0.9em; text-align:left; display:flex;
  align-items:center; gap:8px; transition:opacity .1s;
}
.cat-btn:hover { filter:brightness(1.3); }
.cat-btn .key { font-family:monospace; font-size:0.8em;
        background:#333; border:1px solid #555;
        border-radius:3px; padding:1px 5px;
        color:#aaa; flex-shrink:0; }
.nav-row { display:flex; gap:6px; }
.nav-btn { flex:1; padding:7px; background:#333; color:#eee;
       border:1px solid #555; border-radius:3px;
       cursor:pointer; font-size:0.85em; }
.nav-btn:hover { background:#444; }
.prog-bar { width:100%; height:8px; background:#333;
       border-radius:4px; overflow:hidden; }
.prog-fill { height:100%; background:#0077ff;
       border-radius:4px; transition:width .3s; }
.stat-row { display:flex; justify-content:space-between;
       font-size:0.78em; color:#888; }
.labeled  { color:#4f4; }
.unlabeled { color:#888; }
#jump-input { width:60px; background:#333; color:#ddd;
        border:1px solid #555; padding:4px;
        font-size:0.85em; border-radius:3px; }
.jump-row { display:flex; gap:6px; align-items:center; }
.jump-go { padding:4px 10px; background:#444; color:#eee;
      border:1px solid #555; border-radius:3px;
      cursor:pointer; font-size:0.85em; }
#main { flex-grow:1; display:flex; flex-direction:column;
    background:#000; overflow:hidden; }
#crop-area { flex-grow:1; display:flex;
       align-items:center; justify-content:center;
       overflow:hidden; position:relative; }
#crop-img  { max-width:100%; max-height:100%;
       object-fit:contain; transition:opacity .1s; }
#slice-box { display:none; flex-direction:column; align-items:center;
       height:100%; margin-left:8px; }
#slice-img { max-height:calc(100% - 30px); object-fit:contain;
       cursor:crosshair; }
#slice-wrap { position:relative; max-height:calc(100% - 30px); }
#click-mark { position:absolute; width:14px; height:14px;
       margin:-7px 0 0 -7px; border:2px solid #f0f;
       border-radius:50%; pointer-events:none; display:none; }
#click-info { color:#f0f; }
#slice-ctl { font-size:0.8em; color:#888; font-family:monospace; }
#crop-area.with-slices #crop-img { max-width:50%; }
#label-badge {
  position:absolute; top:10px; right:14px;
  font-size:1em; font-weight:bold; padding:4px 12px;
  border-radius:20px; border:2px solid #555;
  background:#1a1a1a; color:#fff; display:none;
}
#crop-title { background:#222; padding:6px 12px;
        font-size:0.8em; color:#888; border-top:1px solid #333;
        text-align:center; flex-shrink:0; font-family:monospace; }
</style>
</head>
<body>
<div id="sidebar">
  <div>
    <h3>Progress</h3>
    <div class="prog-bar">
      <div class="prog-fill" id="prog-fill"
         style="width:{{ pct }}%;"></div>
    </div>
    <div class="stat-row" style="margin-top:4px;">
      <span class="labeled" id="n-labeled">{{ n_labeled }}</span>
      <span style="color:#555;"> / {{ n_total }}</span>
      <span style="color:#555;">{{ "%.0f"|format(pct) }}%</span>
    </div>
    <div class="stat-row" style="margin-top:3px;" id="cat-summary">
      {% for cat,key,col in categories %}
      <span style="color:{{ col }};" id="cnt-{{ cat }}">
        {{ counts.get(cat, 0) }}{{ cat[:3] }}
      </span>
      {% endfor %}
    </div>
  </div>

  <div>
    <h3>Categorize  <span style="color:#555;">(auto-advance)</span></h3>
    {% for cat,key,col in categories %}
    <button class="cat-btn"
        style="background:{{ col }}22; border-color:{{ col }}88; color:{{ col }};"
        id="btn-{{ cat }}"
        onclick="setLabel('{{ cat }}')">
      <span class="key">{{ key }}</span> {{ cat }}
    </button>
    {% endfor %}
  </div>

  <div>
    <h3>Note <span style="color:#555;">(saved with the label)</span></h3>
    <input id="note" type="text" maxlength="200" placeholder="e.g. why unclear"
         style="width:100%; background:#333; color:#ddd;
            border:1px solid #555; padding:4px; font-size:0.85em;">
  </div>

  <div>
    <h3>Navigate</h3>
    <div class="nav-row">
      <button class="nav-btn" onclick="go(cur-1)">&#9664; Prev</button>
      <button class="nav-btn" onclick="go(cur+1)">Next &#9654;</button>
    </div>
    <div class="jump-row" style="margin-top:6px;">
      <input id="jump-input" type="number" min="0"
           max="{{ n_total - 1 }}" placeholder="#">
      <button class="jump-go" onclick="jump()">Go</button>
    </div>
    <div class="stat-row" style="margin-top:6px;">
      <span id="cur-idx">{{ start_idx }}</span>
      <span style="color:#555;"> / {{ n_total }}</span>
    </div>
  </div>

  <div>
    <h3>Unlabeled</h3>
    <button class="nav-btn" onclick="goNextUnlabeled()"
        style="width:100%;">Next Unlabeled &#9654;</button>
  </div>
</div>

<div id="main">
  <div id="crop-area">
    <img id="crop-img" src="" alt="crop">
    <div id="slice-box">
      <div id="slice-wrap">
        <img id="slice-img" src="" alt="slice" onclick="clickAt(event)">
        <div id="click-mark"></div>
      </div>
      <div id="slice-ctl">
        <input id="slice-range" type="range" min="0" value="0"
             oninput="showSlice(+this.value)" onchange="this.blur()">
        <span id="slice-pos"></span><span id="slice-ov"></span>
        &nbsp;W/S step, P play, O overlay, click =
        vertex <span id="click-info"></span>
      </div>
    </div>
    <div id="label-badge"></div>
  </div>
  <div id="crop-title" id="crop-title">—</div>
</div>

<script>
const CATEGORIES = {{ cat_json|safe }};
const NAMES      = {{ names_json|safe }};
const LABELS     = {{ labels_json|safe }};  // {filename: label}
const N          = NAMES.length;
let cur          = {{ start_idx }};

function updateBadge(label) {
  const badge = document.getElementById('label-badge');
  if (!label) { badge.style.display='none'; return; }
  const cat = CATEGORIES.find(c => c[0] === label);
  badge.textContent   = label;
  badge.style.display = 'block';
  badge.style.color   = cat ? cat[2] : '#fff';
  badge.style.borderColor = cat ? cat[2] : '#555';
}

let slices = [], sliceIdx = 0, playTimer = null, shownAt = Date.now();
const NOTES = {{ notes_json|safe }};
const CLICKS = {{ clicks_json|safe }};   // {filename: [x, y, slice]}
const NEED_CLICK = {{ need_click_json|safe }};
let click = null;

function drawClick() {
  const m = document.getElementById('click-mark');
  const img = document.getElementById('slice-img');
  document.getElementById('click-info').textContent = click ?
    `(${click[0]}, ${click[1]}) ${click[2]}` : '';
  if (!click || !img.naturalWidth) { m.style.display = 'none'; return; }
  const k = img.clientWidth / img.naturalWidth;
  m.style.left = (click[0] * k) + 'px';
  m.style.top = (click[1] * k) + 'px';
  m.style.display = 'block';
}

function clickAt(e) {
  const img = e.target;
  const k = img.naturalWidth / img.clientWidth;
  click = [Math.round(e.offsetX * k), Math.round(e.offsetY * k),
           slices[sliceIdx].split('/').pop()];
  drawClick();
}
const PLAY_MS = 150;
const START = {{ start_json|safe }};   // {crop stem: slice file}

let overlay = false;   // O: slices from <crop>/ov/ (drawn marks)

function showSlice(i) {
  if (!slices.length) return;
  sliceIdx = (i + slices.length) % slices.length;
  let p = slices[sliceIdx];
  if (overlay) p = p.replace(/\\/([^\\/]+)$/, '/ov/$1');
  document.getElementById('slice-img').src =
    '/crop/' + encodeURIComponent(p).replace(/%2F/g, '/');
  document.getElementById('slice-ov').textContent = overlay ? ' [O]' : '';
  document.getElementById('slice-range').value = sliceIdx;
  document.getElementById('slice-pos').textContent =
    (sliceIdx + 1) + '/' + slices.length;
  document.getElementById('slice-img').onload = drawClick;
}

function togglePlay() {
  if (playTimer) { clearInterval(playTimer); playTimer = null; return; }
  playTimer = setInterval(() => showSlice(sliceIdx + 1), PLAY_MS);
}

function loadSlices(name) {
  fetch('/slices/' + encodeURIComponent(name)).then(r => r.json())
    .then(list => {
      slices = list;
      const area = document.getElementById('crop-area');
      const box = document.getElementById('slice-box');
      area.classList.toggle('with-slices', list.length > 0);
      box.style.display = list.length ? 'flex' : 'none';
      document.getElementById('slice-range').max =
        Math.max(list.length - 1, 0);
      const stem = name.replace(/[.]png$/, '');
      const at = list.indexOf(stem + '/' + START[stem]);
      showSlice(at >= 0 ? at : Math.floor(list.length / 2));
    });
}

function load(idx) {
  if (idx < 0 || idx >= N) return;
  cur = idx;
  document.getElementById('cur-idx').textContent = idx;
  const name = NAMES[idx];
  const img  = document.getElementById('crop-img');
  img.style.opacity = '0.4';
  img.onload = () => { img.style.opacity = '1'; };
  img.src    = '/crop/' + encodeURIComponent(name);
  shownAt = Date.now();
  document.getElementById('note').value = NOTES[name] || '';
  click = CLICKS[name] || null;
  drawClick();
  document.getElementById('crop-title').textContent = name;
  updateBadge(LABELS[name] || null);
  loadSlices(name);
}

function go(idx) {
  idx = Math.max(0, Math.min(idx, N-1));
  load(idx);
}

function jump() {
  const v = parseInt(document.getElementById('jump-input').value);
  if (!isNaN(v)) go(v);
}

function goNextUnlabeled() {
  for (let i = cur+1; i < N; i++) {
    if (!LABELS[NAMES[i]]) { go(i); return; }
  }
  for (let i = 0; i < cur; i++) {
    if (!LABELS[NAMES[i]]) { go(i); return; }
  }
}

function setLabel(cat) {
  const name = NAMES[cur];
  if (NEED_CLICK.includes(cat) && !click) {
    alert('Click the vertex on the slice image first.');
    return;
  }
  fetch('/label', {
    method: 'POST',
    headers: {'Content-Type':'application/json'},
    body: JSON.stringify({name, label: cat,
      note: document.getElementById('note').value,
      seconds: (Date.now() - shownAt) / 1000, click})
  }).then(r => r.json()).then(d => {
    LABELS[name] = cat;
    NOTES[name] = document.getElementById('note').value;
    if (click) CLICKS[name] = click;
    updateBadge(cat);
    // update progress
    document.getElementById('prog-fill').style.width = d.pct + '%';
    document.getElementById('n-labeled').textContent = d.n_labeled;
    // update per-cat counts
    for (const [c,,] of CATEGORIES) {
      const el = document.getElementById('cnt-' + c);
      if (el) el.textContent = (d.counts[c] || 0) + c.slice(0,3);
    }
    // auto-advance to next unlabeled
    let next = cur + 1;
    while (next < N && LABELS[NAMES[next]]) next++;
    if (next < N) go(next); else go(cur+1);
  });
}

window.addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT') return;
  for (const [cat, key,] of CATEGORIES) {
    if (e.key === key) { setLabel(cat); return; }
  }
  if (e.key === 'w' || e.key === 'ArrowUp') {
    e.preventDefault(); showSlice(sliceIdx - 1); return; }
  if (e.key === 's' || e.key === 'ArrowDown') {
    e.preventDefault(); showSlice(sliceIdx + 1); return; }
  if (e.key === 'p') { togglePlay(); return; }
  if (e.key === 'o') { overlay = !overlay; showSlice(sliceIdx); return; }
  if (e.key === 'ArrowRight') go(cur+1);
  if (e.key === 'ArrowLeft')  go(cur-1);
});

load(cur);
</script>
</body>
</html>
"""


def _parse_filename(name: str) -> dict:
  """Extract metadata encoded in the crop filename."""
  m = re.search(
    r'n(\d+)_sl(\d+)_z(\d+)_x(\d+)_y(\d+)', name
  )
  if not m:
    return {}
  return {
    "n_tracks": int(m.group(1)),
    "n_slices": int(m.group(2)),
    "z": int(m.group(3)),
    "x": int(m.group(4)),
    "y": int(m.group(5)),
  }


def create_app(crops_dir: Path, labels_path: Path,
               categories=CATEGORIES, need_click=()) -> Flask:
  app = Flask(__name__)
  allowed = {c[0] for c in categories}

  names: list[str] = sorted(
    p.name for p in crops_dir.glob("*.png")
  )
  start_file = crops_dir / START_FILE
  starts = (json.loads(start_file.read_text())
            if start_file.exists() else {})
  labels: dict[str, str] = {}
  # Per label: when it was given, the reviewer's note (e.g. why a crop
  # is unclear) and the seconds spent on the crop
  extra: dict[str, dict] = {}

  if labels_path.exists():
    with labels_path.open(newline="") as f:
      for row in csv.DictReader(f):
        labels[row["filename"]] = row["label"]
        extra[row["filename"]] = {k: row.get(k, "") or ""
                                  for k in _EXTRA_FIELDS}

  def _save() -> None:
    with labels_path.open("w", newline="") as f:
      w = csv.DictWriter(f, fieldnames=["filename", "label",
                                        *_EXTRA_FIELDS])
      w.writeheader()
      for name, label in labels.items():
        w.writerow({"filename": name, "label": label,
                    **extra.get(name, {})})

  def _stats() -> dict:
    counts: dict[str, int] = {}
    for label in labels.values():
      counts[label] = counts.get(label, 0) + 1
    n_labeled = len(labels)
    n_total   = len(names)
    pct = 100.0 * n_labeled / n_total if n_total else 0.0
    return {
      "n_labeled": n_labeled,
      "n_total":   n_total,
      "pct":       round(pct, 1),
      "counts":    counts,
    }

  def _start_idx() -> int:
    for i, name in enumerate(names):
      if name not in labels:
        return i
    return 0

  @app.route("/")
  def index():
    return redirect("/review/")

  @app.route("/review/")
  def review():
    st = _stats()
    return render_template_string(
      _TMPL,
      categories=categories,
      cat_json=json.dumps(categories),
      names_json=json.dumps(names),
      labels_json=json.dumps(labels),
      notes_json=json.dumps({k: v.get("note", "") for k, v in extra.items()}),
      clicks_json=json.dumps({
        k: [int(v["click_x"]), int(v["click_y"]), v["click_slice"]]
        for k, v in extra.items() if v.get("click_x")}),
      need_click_json=json.dumps(list(need_click)),
      start_json=json.dumps(starts),
      n_total=len(names),
      n_labeled=st["n_labeled"],
      pct=st["pct"],
      counts=st["counts"],
      start_idx=_start_idx(),
    )

  @app.route("/crop/<path:name>")
  def serve_crop(name: str):
    p = (crops_dir / name).resolve()
    if crops_dir not in p.parents or not p.is_file():
      return "not found", 404
    return send_file(io.BytesIO(p.read_bytes()),
             mimetype="image/png")

  @app.route("/slices/<name>")
  def list_slices(name: str):
    d = crops_dir / Path(name).stem
    if name not in set(names) or not d.is_dir():
      return jsonify([])
    return jsonify([f"{d.name}/{p.name}" for p in sorted(d.glob("*.png"))])

  @app.route("/label", methods=["POST"])
  def set_label():
    data  = request.get_json(force=True)
    name  = data.get("name", "")
    label = data.get("label", "")
    click = data.get("click") or ["", "", ""]
    if label in need_click and not click[0] and click[0] != 0:
      return jsonify({"error": "click required"}), 400
    if name and label in allowed and name in set(names):
      labels[name] = label
      extra[name] = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "note": str(data.get("note", ""))[:_NOTE_MAX],
        "seconds": round(float(data.get("seconds", 0) or 0), 1),
        "click_x": click[0], "click_y": click[1],
        "click_slice": str(click[2])[:_NOTE_MAX],
      }
      _save()
    st = _stats()
    return jsonify(st)

  return app


def main() -> None:
  parser = argparse.ArgumentParser(
    description="Vertex crop review server"
  )
  parser.add_argument(
    "--crops",
    default="results/vertex_crops_v6",
    help="Directory of PNG crops",
  )
  parser.add_argument(
    "--labels",
    default="results/vertex_crops_v6_labels.csv",
    help="Output CSV for labels",
  )
  parser.add_argument("--categories", default=None,
                      help="comma-separated labels, e.g. "
                           "vertex,crossing,junk,unclear")
  parser.add_argument("--click-required", default="",
                      help="comma-separated labels that need a vertex "
                           "click on the slice image")
  parser.add_argument("--port", type=int, default=8010)
  parser.add_argument("--host", default="0.0.0.0")
  args = parser.parse_args()

  crops_dir   = Path(args.crops).resolve()
  labels_path = Path(args.labels).resolve()

  if not crops_dir.exists():
    raise SystemExit(f"crops dir not found: {crops_dir}")

  n = len(list(crops_dir.glob("*.png")))
  print(f"Loaded {n} crops from {crops_dir}")
  if labels_path.exists():
    with labels_path.open() as f:
      n_lab = sum(1 for _ in f) - 1
    print(f"Resuming {n_lab} existing labels from {labels_path}")
  print(f"Open: http://localhost:{args.port}/review/")

  cats = (parse_categories(args.categories) if args.categories
          else CATEGORIES)
  need = [c.strip() for c in args.click_required.split(",") if c.strip()]
  create_app(crops_dir, labels_path, cats, need).run(
    host=args.host, port=args.port,
    debug=False, threaded=True,
  )


if __name__ == "__main__":
  main()
