"""Build the Policy runs home page, run detail views, and episode media gallery.

    python3 experiments/gallery/build.py --runs runs --out runs/gallery

Reads runs/leaderboard.jsonl (our judged submissions and latest leaderboard standing) and every
folder under --runs that has a results.jsonl (plus optional run.json), copies right-camera and
wrist-camera frames and replay.mp4 videos safely without following symlinks, and writes a
self-contained index.html that also polls status.json for live practice run updates.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import stat
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared import (  # noqa: E402
    BASE_CSS, TEAM, TRAY_TASK, best_judged, commit_of, commit_predictions, header_html, parse_iso_epoch,
    part_named, predict_judged, task_scores,
)

VIEWS = ("right", "wrist")
MAX_FRAME_BYTES = 5_000_000      # a 640x360 JPEG is about 40 kB: anything huge is not a camera frame
MAX_LOG_BYTES = 50_000_000
MAX_VIDEO_BYTES = 40_000_000     # a 15 s side-by-side replay is 1 to 3 MB
VIDEO_NAME = "replay.mp4"
SAFE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,80}")  # a task id or run folder name: no path separators
STAGE_ORDER = (
    "start", "after-approach", "after-descend", "after-close", "after-lift", "after-carry",
    "after-lower", "after-release", "after-retreat", "after-wait", "goal", "end",
)

PAGE_CSS = r"""
/* Policy runs list */
.run-list { display: flex; flex-direction: column; gap: 10px; }
.run-card {
  background: var(--card); border: 1px solid var(--line); border-radius: 10px;
  padding: 14px 16px; cursor: pointer;
  display: grid; grid-template-columns: 112px minmax(0, 1fr) 156px; gap: 16px; align-items: center;
  transition: border-color 0.15s ease, background 0.15s ease;
}
.run-card:hover { border-color: var(--s1); background: var(--card-hi); }
.run-card.is-live { border-left: 3px solid var(--s1); }
.run-card.is-stalled { border-left: 3px solid var(--warn); }
.run-card.is-judged { border-left: 3px solid var(--s2); }

.score-col {
  text-align: center; padding: 8px 6px; border-radius: 8px;
  background: var(--bg); border: 1px solid var(--line);
}
.score-col .big { font-size: 26px; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; }
.score-col .lbl { font-size: 11px; color: var(--dim); margin-top: 4px; }
.score-col.good .big { color: #6ae27c; }
.score-col.mid .big { color: var(--text); }
.score-col.dim .big { color: var(--dim); }

.run-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.run-title { font-size: 15px; font-weight: 600; color: var(--text); word-break: break-word; }
.run-meta { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-top: 4px; color: var(--dim); font-size: 12px; }
.commit-tag {
  font-family: var(--mono); font-size: 11px; color: var(--text);
  background: var(--bg); border: 1px solid var(--line); border-radius: 4px; padding: 1px 6px;
}
.thumb-col { display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }
.thumb-col img {
  width: 152px; aspect-ratio: 16/9; object-fit: cover; border-radius: 6px;
  background: #000; border: 1px solid var(--line); display: block;
}
.thumb-empty {
  width: 152px; aspect-ratio: 16/9; border-radius: 6px;
  background: var(--bg); border: 1px dashed var(--line);
  display: flex; align-items: center; justify-content: center; color: var(--dim); font-size: 11px;
}
.open-link { font-size: 12px; color: var(--s1); font-weight: 500; }

/* Link styled as the primary button */
a.btn-link {
  display: inline-block; border: 1px solid var(--s1); border-radius: 6px; padding: 6px 10px;
  background: rgba(51, 140, 237, 0.18); color: var(--text); font-size: 13px; font-weight: 500; text-decoration: none;
}
a.btn-link:hover { background: rgba(51, 140, 237, 0.28); text-decoration: none; }
.pred-range { font-size: 12px; color: var(--text); margin-top: 2px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.chips .chips-lbl { color: var(--dim); font-size: 11px; min-width: 96px; align-self: center; }

/* System footer summary */
.sys-footer {
  margin-top: 28px; background: var(--card); border: 1px solid var(--line);
  border-radius: 8px; padding: 12px 16px;
  display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
}

/* Run detail view */
.crumb { display: inline-flex; align-items: center; gap: 6px; margin-bottom: 14px; }
.detail-hero {
  background: var(--card); border: 1px solid var(--line); border-radius: 10px;
  padding: 18px 20px; display: flex; justify-content: space-between; align-items: center;
  gap: 20px; flex-wrap: wrap; margin-bottom: 14px;
}
.detail-score { text-align: right; min-width: 150px; }
.detail-score .big { font-size: 42px; font-weight: 700; line-height: 1.05; font-variant-numeric: tabular-nums; }
.detail-score .lbl { font-size: 12px; color: var(--dim); margin-top: 4px; }

/* Status stepper */
.stepper {
  display: flex; gap: 6px; flex-wrap: wrap;
  background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  padding: 10px 14px; margin-bottom: 14px;
}
.step {
  flex: 1 1 95px; display: flex; align-items: center; gap: 7px;
  padding: 6px 9px; border-radius: 6px; font-size: 12px;
  background: var(--bg); border: 1px solid var(--line); color: var(--dim);
}
.step .num-dot {
  width: 18px; height: 18px; border-radius: 50%; font-size: 11px; font-weight: 700;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--grid); color: var(--dim); flex-shrink: 0;
}
.step.done { color: var(--text); border-color: rgba(10, 172, 35, 0.45); }
.step.done .num-dot { background: var(--good); color: #041d08; }
.step.active { color: var(--text); border-color: var(--s1); background: rgba(51, 140, 237, 0.14); }
.step.active .num-dot { background: var(--s1); color: #04121f; }
.step.stalled { color: #ffd166; border-color: var(--warn); background: rgba(251, 179, 21, 0.12); }
.step.stalled .num-dot { background: var(--warn); color: #2b1c00; }
.step.failed { color: #f48788; border-color: var(--bad); background: rgba(220, 60, 61, 0.12); }
.step.failed .num-dot { background: var(--bad); color: #2b0705; }

/* Live progress card inside detail */
.live-box {
  background: var(--card); border: 1px solid var(--line); border-left: 3px solid var(--s1);
  border-radius: 8px; padding: 14px; margin-bottom: 14px;
  display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 16px; align-items: center;
}
.live-box.stalled { border-left-color: var(--warn); }
.live-box img { width: 100%; aspect-ratio: 16/9; object-fit: cover; border-radius: 6px; background: #000; display: block; }

/* Public + Hidden task cards */
.task-sections { display: grid; grid-template-columns: 1fr 2fr; gap: 14px; margin-bottom: 10px; }
.task-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.task-grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.task-card {
  background: var(--bg); border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px;
}
.task-card .tk { font-size: 12px; color: var(--dim); }
.task-card .tv { font-size: 22px; font-weight: 700; margin-top: 3px; font-variant-numeric: tabular-nums; }
.task-card .ts { font-size: 11px; color: var(--dim); margin-top: 2px; }
.formula-note {
  font-size: 13px; color: var(--dim); margin: 4px 0 18px;
  padding: 8px 12px; background: var(--card); border: 1px solid var(--line); border-radius: 6px;
}

/* Grouped repetitions table */
.group-row td {
  background: rgba(255, 255, 255, 0.03); font-weight: 600; color: var(--text);
  border-top: 1px solid var(--line);
}

/* Episode media gallery */
.ep-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 10px; margin-top: 10px; }
.ep {
  background: var(--card); border: 1px solid var(--line); border-radius: 8px;
  overflow: hidden; cursor: pointer; transition: border-color 0.15s ease;
}
.ep:hover { border-color: var(--s1); }
.ep img { width: 100%; display: block; aspect-ratio: 16/9; object-fit: cover; background: #000; }
.ep .meta { padding: 7px 9px; font-size: 12px; }
.ep .why { color: var(--dim); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 2px; }
.ep .when { color: var(--dim); font-size: 11px; margin-top: 3px; font-variant-numeric: tabular-nums; }

/* What was run + resources */
.info-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 18px; }
.kv { display: grid; grid-template-columns: 145px minmax(0, 1fr); gap: 6px 12px; font-size: 13px; }
.kv dt { color: var(--dim); }
.kv dd { margin: 0; word-break: break-word; font-variant-numeric: tabular-nums; }

/* Episode inspection dialog */
dialog {
  width: min(1180px, 96vw); max-height: 94vh; background: var(--bg); color: var(--text);
  border: 1px solid var(--line); border-radius: 10px; padding: 0;
}
dialog::backdrop { background: rgba(0, 0, 0, 0.75); }
.dh {
  padding: 12px 16px; border-bottom: 1px solid var(--line);
  display: flex; justify-content: space-between; gap: 12px; align-items: flex-start;
  position: sticky; top: 0; background: var(--bg); z-index: 2;
}
.video { padding: 12px 16px 0; }
.video video { width: 100%; border-radius: 6px; background: #000; display: block; }
.frames { padding: 12px 16px; display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 10px; }
.frames figure { margin: 0; }
.frames img { width: 100%; border-radius: 6px; display: block; border: 1px solid var(--line); }
.frames figcaption { font-size: 12px; color: var(--dim); padding-top: 3px; }
pre.json-dump {
  margin: 0 16px 16px; padding: 10px 12px; background: var(--card);
  border: 1px solid var(--line); border-radius: 6px; font-size: 12px;
  white-space: pre-wrap; word-break: break-word; font-family: var(--mono);
}

@media (max-width: 900px) {
  .run-card { grid-template-columns: 96px minmax(0, 1fr); }
  .thumb-col { display: none; }
  .task-sections { grid-template-columns: 1fr; }
  .task-grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 640px) {
  .run-card { grid-template-columns: 1fr; gap: 10px; }
  .score-col { display: flex; align-items: baseline; justify-content: space-between; text-align: left; padding: 8px 12px; }
  .detail-hero { flex-direction: column; align-items: flex-start; }
  .detail-score { text-align: left; }
  .live-box { grid-template-columns: 1fr; }
  .task-grid-2, .task-grid-4, .info-grid, .ep-grid, .frames { grid-template-columns: 1fr; }
  .kv { grid-template-columns: 1fr; gap: 2px; }
  .kv dt { margin-top: 6px; font-size: 11px; }
}
"""

PAGE_HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>robot go brrrr: policy runs</title>
<style>__BASE_CSS____PAGE_CSS__</style></head><body>
__HEADER__
<main>
  <div id="status-banner"></div>

  <section id="view-list">
    <div class="tiles" id="kpi-tiles"></div>

    <div class="toolbar">
      <div class="btn-group" id="run-filters">
        <button data-rf="all" class="on">All</button>
        <button data-rf="active" id="btn-active">Running</button>
        <button data-rf="judged">Judged</button>
        <button data-rf="practice">Practice</button>
      </div>
      <div class="btn-group">
        <input id="run-search" type="search" placeholder="Filter by run or commit..." aria-label="Filter runs">
        <a id="toggle-start" class="btn-link" href="submit.html">+ Start a practice run</a>
      </div>
    </div>

    <div id="run-list" class="run-list"></div>

    <div id="sys-footer" class="sys-footer">
      <div class="sub" id="sys-summary">Waiting for live system status from status.json...</div>
      <a href="runs.html" class="open-link">Open System tab -></a>
    </div>
  </section>

  <section id="view-detail" class="hidden"></section>
</main>

<dialog id="dlg">
  <div class="dh"><div id="dt"></div><button id="close-dlg">Close</button></div>
  <div class="video" id="dv"></div>
  <div class="frames" id="df"></div>
  <pre class="json-dump" id="dj"></pre>
</dialog>

<script>
const DATA = __DATA__;
let LIVE = null;
let LIVE_ERR = false;
let runFilter = "all";
let searchQuery = "";
let activeKey = null;
let detailRepFilter = "all";
let detailTaskFilter = "all";
let detailEpFilter = "all";
let detailEpOrder = "new";
let mergedCache = [];

const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const safeUrl = u => (typeof u === "string" && /^https?:\/\//i.test(u)) ? u : "";
const STATE_CLS = {
  scored: "st-scored", finished: "st-scored", running: "st-running",
  received: "st-neutral", validating: "st-running", queued: "st-stalled",
  starting: "st-running", stalled: "st-stalled", failed: "st-failed", error: "st-failed"
};

function fmtNum(v, digits = 1) {
  return (typeof v === "number" && Number.isFinite(v)) ? v.toFixed(digits) : "--";
}

function fmtSpan(s) {
  if (s == null || !Number.isFinite(s)) return "n/a";
  s = Math.max(0, Math.round(s));
  const m = Math.floor(s / 60), h = Math.floor(m / 60);
  if (h) return `${h} h ${m % 60} min`;
  if (m) return `${m} min ${s % 60} s`;
  return `${s} s`;
}

function approxLeft(s) {
  if (s == null || !Number.isFinite(s)) return "";
  s = Math.max(0, Math.round(s));
  if (s < 45) return "under 1 min left";
  const m = Math.round(s / 60);
  if (m < 60) return `about ${m} min left`;
  const h = Math.floor(m / 60), rm = m % 60;
  return rm ? `about ${h} h ${rm} min left` : `about ${h} h left`;
}

function fmtWhen(epoch) {
  if (!epoch || !Number.isFinite(epoch)) return "n/a";
  const d = new Date(epoch * 1000);
  return d.toLocaleDateString([], {day: "2-digit", month: "short"}) + " " +
    d.toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
}

function fmtClock(epoch) {
  if (!epoch || !Number.isFinite(epoch)) return "n/a";
  return new Date(epoch * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", second: "2-digit"});
}

function practiceBadge(where, gpu) {
  const w = String(where || "").trim();
  const g = String(gpu || "").trim();
  const wl = w.toLowerCase();
  const gl = g.toLowerCase();
  if (wl === "modal") {
    if (!g || gl.startsWith("none")) return ["Practice (Modal)", "badge-modal"];
    if (gl.startsWith("cpu")) return ["Practice (Modal CPU)", "badge-modal"];
    return [`Practice (Modal ${g})`, "badge-modal"];
  }
  if (w.includes(":")) {
    const suffix = g && !gl.startsWith("none") ? " " + g : "";
    return [`Practice (${w}${suffix})`, "badge-modal"];
  }
  return ["Practice (local)", "badge-local"];
}

function impliedPrecision(rep) {
  if (typeof rep.precision === "number" && Number.isFinite(rep.precision)) return Math.round(rep.precision * 100) + "%";
  if (typeof rep.quality === "number" && Number.isFinite(rep.quality)) return Math.round(rep.quality * 100) + "%";
  if (rep.success && typeof rep.steps === "number" && rep.steps > 0 && typeof rep.score === "number") {
    const denom = 5 + 10 * Math.log2(1200 / rep.steps);
    if (denom > 0) {
      const q = Math.max(0, Math.min(1, (rep.score - 70) / denom));
      return "~" + Math.round(q * 100) + "%";
    }
  }
  return "--";
}

function chipClass(v) {
  if (v == null || !Number.isFinite(v)) return "miss";
  if (v >= 70) return "good";
  if (v >= 15) return "mid";
  return "";
}

function chipHtml(label, val, digits = 1) {
  const txt = (typeof val === "number" && Number.isFinite(val)) ? val.toFixed(digits) : "--";
  return `<span class="chip ${chipClass(val)}"><span class="cl">${esc(label)}</span><span class="cv">${esc(txt)}</span></span>`;
}

function fmtPct(v) {
  if (typeof v !== "number" || !Number.isFinite(v)) return "n/a";
  return (v * 100).toFixed(v > 0 && v < 0.1 ? 1 : 0) + "%";
}

function fmtRange(b, digits = 1) {
  return `${fmtNum(b.median, digits)} (${fmtNum(b.p10, digits)} to ${fmtNum(b.p90, digits)})`;
}

function predTitle(pred) {
  const beat = pred.p_beat == null ? "" : ` Chance of beating our best judged ${fmtNum(pred.best, 2)}: ${fmtPct(pred.p_beat)}.`;
  const part = pred.partial ? ` Partial: ${pred.missing.join(", ")} not run, counted as 0.` : "";
  return `Predicted judged total: median (10th to 90th percentile) of ${pred.draws} simulated judged runs, ${pred.reps} repetitions per task drawn from this run's episodes. Mean of all episodes: ${fmtNum(pred.total.mean, 2)}.${beat}${part}`;
}

function predChipHtml(t) {
  if (!t.run) {
    return `<span class="chip miss" title="${esc(t.label + ": no practice episodes, counts 0 in the predicted total")}"><span class="cl">${esc(t.label)}</span><span class="cv">not run</span></span>`;
  }
  const title = `${t.label}: predicted judged score, median (10th to 90th percentile) of 4 repetitions drawn from ${t.n} practice episodes. Practice mean ${fmtNum(t.mean)}.`;
  return `<span class="chip ${chipClass(t.median)}" title="${esc(title)}"><span class="cl">${esc(t.label)}</span><span class="cv">${esc(fmtRange(t))}</span></span>`;
}

function progressSummary(run) {
  const done = Number(run.done || 0);
  const exp = run.expected != null ? Number(run.expected) : null;
  if (run.state === "stalled") {
    const age = run.updated ? `last update ${fmtSpan(Date.now() / 1000 - run.updated)} ago` : "no recent episodes";
    return exp ? `${done} of ${exp} episodes, stalled (${age})` : `${done} episodes, stalled (${age})`;
  }
  if (exp) {
    if (done === 0) return `0 of ${exp} episodes, waiting for first episode`;
    const left = approxLeft(run.remaining_s);
    return left ? `${done} of ${exp} episodes, ${left}` : `${done} of ${exp} episodes`;
  }
  return `${done} episodes done`;
}

function buildMergedRuns() {
  const out = [];
  const liveRunsByName = new Map();
  if (LIVE && Array.isArray(LIVE.runs)) {
    for (const lr of LIVE.runs) if (lr && lr.name) liveRunsByName.set(lr.name, lr);
  }
  const liveFresh = LIVE && Number(LIVE.at || 0) >= Number(DATA.built_at || 0);

  // 1. Judged runs from static leaderboard snapshot
  const judgedIds = new Set();
  for (const j of DATA.judged) {
    const copy = Object.assign({}, j);
    judgedIds.add(copy.id);
    if (LIVE && LIVE.submission && LIVE.submission.latest && LIVE.submission.latest.id === copy.id) {
      const subAt = Number(LIVE.submission.snapshot_at || 0);
      if (subAt > Number(DATA.board.at || 0)) {
        copy.state = LIVE.submission.latest.state || copy.state;
        if (LIVE.submission.latest.score_total != null) copy.score_total = LIVE.submission.latest.score_total;
      }
    }
    const pub = copy.public_task_scores || {};
    const hid = copy.hidden_task_scores || {};
    const state = String(copy.state || "scored").toLowerCase();
    out.push({
      key: `judged-${copy.id}`, kind: "judged", id: copy.id, title: `Judged #${copy.id}`,
      badge: ["Judged", "badge-judged"], state, isActive: !["scored", "failed", "error"].includes(state),
      score: typeof copy.score_total === "number" ? copy.score_total : null,
      scoreDigits: 2, scoreLabel: state === "scored" ? "Judged total" : state,
      commit: (copy.resolved_commit_sha || "").slice(0, 7), fullCommit: copy.resolved_commit_sha || "",
      repoUrl: copy.repo_url || "", at: Number(copy.at || 0),
      chips: [
        ["Tray", pub.bolt_to_tray], ["Fixture", pub.bolt_and_nut_to_fixture],
        ["H1", hid["1"]], ["H2", hid["2"]], ["H3", hid["3"]], ["H4", hid["4"]]
      ],
      raw: copy
    });
  }
  // If status.json has a brand-new judged submission not yet in DATA.judged
  if (LIVE && LIVE.submission && LIVE.submission.latest && LIVE.submission.latest.id && !judgedIds.has(LIVE.submission.latest.id)) {
    const l = LIVE.submission.latest;
    const state = String(l.state || "running").toLowerCase();
    const ep = l.created_at ? Date.parse(l.created_at) / 1000 : Number(LIVE.at || 0);
    out.push({
      key: `judged-${l.id}`, kind: "judged", id: l.id, title: `Judged #${l.id}`,
      badge: ["Judged", "badge-judged"], state, isActive: !["scored", "failed", "error"].includes(state),
      score: typeof l.score_total === "number" ? l.score_total : null,
      scoreDigits: 2, scoreLabel: state === "scored" ? "Judged total" : state,
      commit: "", fullCommit: "", repoUrl: "", at: Number.isFinite(ep) ? ep : 0,
      chips: [["Tray", null], ["Fixture", null], ["H1", null], ["H2", null], ["H3", null], ["H4", null]],
      raw: {id: l.id, state, score_total: l.score_total, created_at: l.created_at, public: [], public_task_scores: {}, hidden_task_scores: {}, resources: {}}
    });
  }

  // 2. Practice runs from static build, merged with live status.json
  const seenPractice = new Set();
  for (const p of DATA.practice) {
    seenPractice.add(p.name);
    const live = liveRunsByName.get(p.name);
    const liveNewer = live && (Number(live.updated || 0) > Number(p.last || 0) || Number(live.done || 0) > p.episodes.length || (liveFresh && !p.finished));
    const useLive = Boolean(live && (liveNewer || (!p.finished && (live.state === "running" || live.state === "stalled"))));
    const state = useLive ? (live.state === "finished" ? "scored" : live.state) : "scored";
    const scores = (useLive && live.scores && (Number(live.done || 0) >= p.episodes.length)) ? live.scores : p.scores;
    const proj = scores && scores.projection ? scores.projection : null;
    const pred = p.prediction || null;
    const where = (useLive && live.where) || p.where || "local";
    const gpu = (useLive && live.gpu) || p.gpu || "";
    const policy = (useLive && live.policy) || p.policy || "";
    const done = useLive ? Math.max(Number(live.done || 0), p.episodes.length) : p.episodes.length;
    const expected = (useLive && live.expected != null) ? live.expected : p.expected;
    const wins = useLive && Number(live.done || 0) > p.episodes.length ? Number(live.success || 0) : p.wins;
    const stops = useLive && Number(live.done || 0) > p.episodes.length ? Number(live.stops || 0) : p.stops;
    const updated = useLive && live.updated ? Math.max(Number(live.updated), p.last) : p.last;
    const chips = [
      ["Tray", scores && scores.tray ? scores.tray.score : null],
      ["Fixture", scores && scores.fixture ? scores.fixture.score : null],
      ...((scores && scores.hidden) || []).map(h => [h.short, h.score])
    ];
    out.push({
      key: `practice-${p.name}`, kind: "practice", name: p.name, title: p.name,
      badge: practiceBadge(where, gpu), state, isActive: state === "running" || state === "stalled",
      score: pred ? pred.total.median : (proj ? proj.total : null), scoreDigits: 1,
      scoreLabel: pred ? (pred.partial ? "Partial prediction" : "Predicted judged") : (proj ? (proj.complete ? "Projected" : "Partial proj.") : "No projection"),
      prediction: pred,
      commit: policy.slice(0, 7), fullCommit: policy, where, gpu, entry: p.entry || "",
      done, expected, wins, stops, note: p.note || "",
      started: (useLive && live.started) || p.started, finished: state === "scored" ? (p.finished || updated) : null,
      updated, elapsed_s: useLive ? live.elapsed_s : p.elapsed_s,
      remaining_s: useLive ? live.remaining_s : null,
      seconds_per_episode: (useLive && live.seconds_per_episode != null) ? live.seconds_per_episode : p.seconds_per_episode,
      thumb: (useLive && live.preview) ? live.preview : p.thumb,
      livePreview: useLive ? live.preview : null, liveLast: useLive ? live.last : null,
      liveAhead: useLive && Number(live.done || 0) > p.episodes.length,
      at: updated || p.started || 0, chips, scores, raw: p
    });
  }

  // 3. Live-only practice runs (started since last build.py)
  for (const [name, live] of liveRunsByName.entries()) {
    if (seenPractice.has(name)) continue;
    const state = live.state === "finished" ? "scored" : (live.state || "running");
    const scores = live.scores || null;
    const proj = scores && scores.projection ? scores.projection : null;
    const chips = scores ? [
      ["Tray", scores.tray ? scores.tray.score : null],
      ["Fixture", scores.fixture ? scores.fixture.score : null],
      ...(scores.hidden || []).map(h => [h.short, h.score])
    ] : [["Tray", null], ["Fixture", null], ["Stack", null], ["Ring", null], ["Stand", null], ["Pair", null]];
    out.push({
      key: `practice-${name}`, kind: "practice", name, title: name,
      badge: practiceBadge(live.where, live.gpu), state, isActive: state === "running" || state === "stalled",
      score: proj ? proj.total : null, scoreDigits: 1,
      scoreLabel: proj ? (proj.complete ? "Projected" : "Partial proj.") : (state === "running" ? "In progress" : "Awaiting build"),
      commit: String(live.policy || "").slice(0, 7), fullCommit: String(live.policy || ""),
      where: live.where || "local", gpu: live.gpu || "", entry: "",
      done: Number(live.done || 0), expected: live.expected, wins: Number(live.success || 0), stops: Number(live.stops || 0),
      note: "", started: live.started, finished: state === "scored" ? live.updated : null,
      updated: live.updated, elapsed_s: live.elapsed_s, remaining_s: live.remaining_s,
      seconds_per_episode: live.seconds_per_episode, thumb: live.preview || null,
      livePreview: live.preview || null, liveLast: live.last || null, liveOnly: true,
      at: Number(live.updated || live.started || 0), chips, scores, raw: {name, episodes: []}
    });
  }

  out.sort((a, b) => {
    if (a.state === "running" && b.state !== "running") return -1;
    if (b.state === "running" && a.state !== "running") return 1;
    return (b.at || 0) - (a.at || 0);
  });
  mergedCache = out;
  return out;
}

function renderStatusHeader() {
  const freshEl = document.getElementById("live-pill");
  const bannerEl = document.getElementById("status-banner");
  const footEl = document.getElementById("sys-summary");
  if (LIVE_ERR || !LIVE) {
    freshEl.innerHTML = '<span class="dot warn"></span>Collector not publishing (static build)';
    bannerEl.innerHTML = '<div class="banner"><b>Live updates unavailable:</b> <code>status.json</code> could not be reached. Showing the last built snapshot from ' + esc(DATA.built) + '.</div>';
    footEl.textContent = "Live system metrics unavailable: collector is not publishing status.json.";
    return;
  }
  const age = Math.max(0, Date.now() / 1000 - Number(LIVE.at || 0));
  const stale = age > 120;
  freshEl.innerHTML = stale
    ? `<span class="dot warn"></span>Stale: ${esc(fmtSpan(age))} ago (collector stopped?)`
    : `<span class="dot good"></span>Live: updated ${esc(fmtSpan(age))} ago`;
  bannerEl.innerHTML = stale
    ? `<div class="banner"><b>Live status is stale:</b> last update at ${esc(fmtClock(LIVE.at))} (${esc(fmtSpan(age))} ago). Check whether <code>status.py</code> is still running.</div>`
    : "";
  const modalCount = (LIVE.modal || []).length;
  const mach = (LIVE.machines || [])[0];
  const procCount = mach && mach.processes ? mach.processes.length : 0;
  const machText = mach
    ? `${mach.name}: load ${mach.load_1m}, ${mach.memory_available_gb}/${mach.memory_gb} GB free, ${procCount} processes`
    : "No machine telemetry";
  footEl.textContent = `${modalCount} Modal app${modalCount === 1 ? "" : "s"} running · ${machText}`;
}

function renderKpis(runs) {
  const bestJudged = runs.filter(r => r.kind === "judged" && r.score != null).sort((a, b) => b.score - a.score)[0];
  const bestPractice = runs.filter(r => r.kind === "practice" && r.score != null).sort((a, b) => b.score - a.score)[0];
  const running = runs.filter(r => r.state === "running");
  const stalled = runs.filter(r => r.state === "stalled");
  const judgedCount = runs.filter(r => r.kind === "judged").length;
  const practiceCount = runs.filter(r => r.kind === "practice").length;
  const slot = LIVE && LIVE.submission && LIVE.submission.next_slot ? LIVE.submission.next_slot - Date.now() / 1000 : null;
  const slotText = slot == null ? "submission slot unknown" : slot <= 0 ? "next submission slot: open now" : `next slot in ${fmtSpan(slot)}`;
  const rankSub = DATA.board.rank ? `rank #${DATA.board.rank} of ${DATA.board.teams}` : (bestJudged ? bestJudged.title : "no judged scores yet");

  const tiles = [
    ["Best judged score", bestJudged ? bestJudged.score.toFixed(2) : (DATA.board.score != null ? Number(DATA.board.score).toFixed(2) : "--"), rankSub],
    ["Best practice prediction (median)", bestPractice ? bestPractice.score.toFixed(1) : "--", bestPractice ? bestPractice.title : "no practice prediction yet"],
    ["Active runs", `${running.length} running`, stalled.length ? `${stalled.length} stalled · ${slotText}` : slotText],
    ["Policy runs tracked", String(runs.length), `${judgedCount} judged · ${practiceCount} practice`]
  ];
  document.getElementById("kpi-tiles").innerHTML = tiles.map(t =>
    `<div class="tile"><span class="k">${esc(t[0])}</span><span class="v">${esc(t[1])}</span><span class="s">${esc(t[2])}</span></div>`
  ).join("");
  const activeBtn = document.getElementById("btn-active");
  const activeTotal = running.length + stalled.length;
  activeBtn.textContent = activeTotal ? `Running (${activeTotal})` : "Running";
}

function renderRunCard(r) {
  const stCls = STATE_CLS[r.state] || "st-neutral";
  const cardCls = r.state === "running" ? "is-live" : (r.state === "stalled" ? "is-stalled" : (r.kind === "judged" ? "is-judged" : ""));
  const scCls = r.score == null ? "dim" : (r.score >= 50 ? "good" : "mid");
  const scoreTxt = r.score == null ? "--" : r.score.toFixed(r.scoreDigits);
  const pred = r.prediction || null;
  const rangeHtml = pred ? `<div class="pred-range">(${esc(fmtNum(pred.total.p10))} to ${esc(fmtNum(pred.total.p90))})</div>` : "";
  const scoreTitle = pred ? predTitle(pred) : "";
  const meanLbl = pred ? '<span class="chips-lbl">Practice mean</span>' : "";
  const predChips = pred
    ? `<div class="chips" style="margin-top:5px"><span class="chips-lbl">Judged prediction</span>${pred.tasks.map(predChipHtml).join("")}</div>`
    : "";
  const group = pred ? (DATA.commit_predictions || []).find(g => g.runs.includes(r.name)) : null;
  const pooledLine = (group && group.runs.length > 1)
    ? `<div class="sub" style="margin-top:5px" title="${esc("Pooled runs: " + group.runs.join(", ") + ". One episode per task and seed, the newest run wins.")}">All ${Number(group.runs.length)} practice runs of ${esc(group.commit)} pooled: <b class="num">${esc(fmtRange(group.prediction.total, 2))}</b>${group.prediction.partial ? esc(" partial: " + group.prediction.missing.join(", ") + " not run") : ""}${group.prediction.p_beat == null ? "" : esc(" · beats our best " + fmtPct(group.prediction.p_beat))}</div>`
    : "";

  const metaBits = [];
  if (r.commit) metaBits.push(`<span class="commit-tag">${esc(r.commit)}</span>`);
  metaBits.push(`<span class="num">${esc(fmtWhen(r.at))}</span>`);
  if (r.kind === "practice") {
    const pct = r.done ? Math.round(100 * r.wins / r.done) : 0;
    metaBits.push(`<span class="num">${Number(r.wins)}/${Number(r.done)} ok (${pct}%)</span>`);
    if (r.stops) metaBits.push(`<span class="num" style="color:var(--warn)">${Number(r.stops)} stops</span>`);
  } else if (r.raw && Array.isArray(r.raw.public) && r.raw.public.length) {
    const ok = r.raw.public.filter(x => x.success).length;
    metaBits.push(`<span class="num">${ok}/${r.raw.public.length} public reps ok</span>`);
  }
  if (r.note) metaBits.push(`<span>${esc(r.note)}</span>`);

  let progHtml = "";
  if (r.kind === "practice" && (r.state === "running" || r.state === "stalled")) {
    const frac = r.expected ? Math.min(1, Number(r.done || 0) / Number(r.expected)) : 0;
    progHtml = `<div class="prog-wrap"><div class="prog-bar ${r.state === "stalled" ? "stalled" : ""}"><i style="width:${(frac * 100).toFixed(1)}%"></i></div><div class="prog-text">${esc(progressSummary(r))}</div></div>`;
  } else if (r.kind === "judged" && r.isActive) {
    progHtml = `<div class="prog-wrap"><div class="prog-bar"><i style="width:55%"></i></div><div class="prog-text">Judged evaluation in state: ${esc(r.state)}</div></div>`;
  }

  const chips = r.chips.map(c => chipHtml(c[0], c[1], r.kind === "judged" ? 1 : 1)).join("");
  const thumbHtml = r.thumb
    ? `<img loading="lazy" src="${esc(r.thumb)}" alt="">`
    : `<div class="thumb-empty">${r.kind === "judged" ? "judged run" : "no frame yet"}</div>`;

  return `<article class="run-card ${cardCls}" data-key="${esc(r.key)}" tabindex="0" role="button">
    <div class="score-col ${scCls}" title="${esc(scoreTitle)}"><div class="big">${esc(scoreTxt)}</div>${rangeHtml}<div class="lbl">${esc(r.scoreLabel)}</div></div>
    <div>
      <div class="run-head">
        <span class="run-title">${esc(r.title)}</span>
        <span class="badge ${esc(r.badge[1])}">${esc(r.badge[0])}</span>
        <span class="state-pill ${stCls}">${esc(r.state)}</span>
      </div>
      <div class="run-meta">${metaBits.join("<span>·</span>")}</div>
      ${progHtml}
      <div class="chips">${meanLbl}${chips}</div>
      ${predChips}
      ${pooledLine}
    </div>
    <div class="thumb-col">${thumbHtml}<span class="open-link">View run -></span></div>
  </article>`;
}

function renderList() {
  const runs = buildMergedRuns();
  renderKpis(runs);
  const q = searchQuery.trim().toLowerCase();
  const filtered = runs.filter(r => {
    if (runFilter === "active" && !r.isActive) return false;
    if (runFilter === "judged" && r.kind !== "judged") return false;
    if (runFilter === "practice" && r.kind !== "practice") return false;
    if (q) {
      const hay = `${r.title} ${r.commit} ${r.fullCommit} ${r.badge[0]} ${r.note || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  const listEl = document.getElementById("run-list");
  if (!filtered.length) {
    const msg = runs.length
      ? "No policy runs match the current filter."
      : "No policy runs yet. Start a practice run on Modal or submit a policy to see results here.";
    listEl.innerHTML = `<div class="empty"><p style="margin:0 auto 10px">${esc(msg)}</p><a class="btn-link" href="submit.html">+ Start a practice run</a></div>`;
    return;
  }
  listEl.innerHTML = filtered.map(renderRunCard).join("");
  for (const card of listEl.querySelectorAll(".run-card")) {
    const go = () => openRun(card.dataset.key);
    card.onclick = go;
    card.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
  }
}

function renderStepper(run) {
  if (run.kind === "judged") {
    const stages = ["received", "validating", "queued", "starting", "running", "scored"];
    const labels = ["Received", "Validating", "Queued", "Starting", "Running", "Scored"];
    const cur = stages.indexOf(run.state);
    const failed = run.state === "failed" || run.state === "error";
    return `<div class="stepper">${stages.map((st, i) => {
      let cls = "";
      let icon = String(i + 1);
      if (failed && i === Math.max(0, cur)) { cls = "failed"; icon = "!"; }
      else if (run.state === "scored" || (cur >= 0 && i < cur)) { cls = "done"; icon = "&#10003;"; }
      else if (i === cur) { cls = "active"; }
      return `<div class="step ${cls}"><span class="num-dot">${icon}</span><span>${esc(labels[i])}</span></div>`;
    }).join("")}</div>`;
  }
  const st = run.state;
  const steps = [
    {label: "Started", cls: "done", icon: "&#10003;"},
    {label: st === "stalled" ? "Stalled" : "Running", cls: st === "scored" ? "done" : (st === "stalled" ? "stalled" : "active"), icon: st === "scored" ? "&#10003;" : (st === "stalled" ? "!" : "2")},
    {label: "Scored", cls: st === "scored" ? "done" : "", icon: st === "scored" ? "&#10003;" : "3"}
  ];
  return `<div class="stepper">${steps.map(s => `<div class="step ${s.cls}"><span class="num-dot">${s.icon}</span><span>${esc(s.label)}</span></div>`).join("")}</div>`;
}

function renderLiveDetailBox(run) {
  if (run.kind !== "practice" || !(run.state === "running" || run.state === "stalled")) return "";
  const frac = run.expected ? Math.min(1, Number(run.done || 0) / Number(run.expected)) : 0;
  const last = run.liveLast || {};
  const lastTxt = last.task
    ? `${last.task} seed ${last.seed} (${last.success ? "success, " + last.score + " pts" : "missed"})`
    : "waiting for first finished episode";
  const img = run.livePreview
    ? `<img src="${esc(run.livePreview)}" alt="Latest finished episode">`
    : `<div class="thumb-empty" style="width:100%">no live frame yet</div>`;
  return `<div class="live-box ${run.state === "stalled" ? "stalled" : ""}">
    <div>${img}<div class="sub" style="margin-top:4px">Latest finished episode (live)</div></div>
    <div>
      <div style="font-weight:600;font-size:14px">${esc(progressSummary(run))}</div>
      <div class="prog-bar ${run.state === "stalled" ? "stalled" : ""}" style="margin-top:8px"><i style="width:${(frac * 100).toFixed(1)}%"></i></div>
      <div class="run-meta" style="margin-top:10px">
        <span>Elapsed: <b class="num">${esc(fmtSpan(run.elapsed_s))}</b></span>
        <span>Per episode: <b class="num">${run.seconds_per_episode != null ? esc(run.seconds_per_episode) + " s" : "n/a"}</b></span>
        <span>Successes: <b class="num">${Number(run.wins)}/${Number(run.done)}</b></span>
        <span>Stops: <b class="num">${Number(run.stops)}</b></span>
      </div>
      <div class="sub" style="margin-top:6px">Last episode: ${esc(lastTxt)} · updated ${esc(fmtClock(run.updated))}</div>
    </div>
  </div>`;
}

function renderTaskScoresSection(run) {
  if (run.kind === "judged") {
    const p = run.raw.public_task_scores || {};
    const h = run.raw.hidden_task_scores || {};
    const reps = run.raw.public || [];
    const pubCard = (id, label) => {
      const taskReps = reps.filter(r => r.task === id);
      const ok = taskReps.filter(r => r.success).length;
      const sub = taskReps.length ? `${ok}/${taskReps.length} reps ok` : (run.state === "scored" ? "scored" : "pending");
      return `<div class="task-card"><div class="tk">${esc(label)}</div><div class="tv">${esc(fmtNum(p[id], 2))}</div><div class="ts">${esc(sub)}</div></div>`;
    };
    const hidCards = ["1", "2", "3", "4"].map(k =>
      `<div class="task-card"><div class="tk">Hidden ${k}</div><div class="tv">${esc(fmtNum(h[k], 2))}</div><div class="ts">1.5x weight</div></div>`
    ).join("");
    return `<div class="task-sections">
      <div class="card"><h3>Public tasks</h3><div class="task-grid-2">${pubCard("bolt_to_tray", "Bolt to tray")}${pubCard("bolt_and_nut_to_fixture", "Bolt + nut to fixture")}</div></div>
      <div class="card"><h3>Hidden tasks (1 to 4)</h3><div class="task-grid-4">${hidCards}</div></div>
    </div>
    <div class="formula-note">The total is the weighted mean of the task scores: each hidden task counts 1.5 times a public one.</div>`;
  }
  const sc = run.scores || {tray: {score: null, ok: 0, n: 0}, fixture: {score: null, ok: 0, n: 0}, hidden: []};
  const pCard = (label, info) => {
    const ran = info && info.n > 0;
    return `<div class="task-card"><div class="tk">${esc(label)}</div><div class="tv">${ran ? esc(fmtNum(info.score, 1)) : "--"}</div><div class="ts">${ran ? `${Number(info.ok)}/${Number(info.n)} ok` : "not run"}</div></div>`;
  };
  const hiddenList = sc.hidden && sc.hidden.length ? sc.hidden : [
    {short: "Stack", label: "washer, then bolt through it", score: null, ok: 0, n: 0},
    {short: "Ring", label: "washer onto standing bolt", score: null, ok: 0, n: 0},
    {short: "Stand", label: "bolt upright in tray", score: null, ok: 0, n: 0},
    {short: "Pair", label: "other sizes: bolt + nut", score: null, ok: 0, n: 0}
  ];
  const hCards = hiddenList.map(h => {
    const ran = h.n > 0;
    return `<div class="task-card"><div class="tk">${esc(h.short)}: ${esc(h.label)}</div><div class="tv">${ran ? esc(fmtNum(h.score, 1)) : "--"}</div><div class="ts">${ran ? `${Number(h.ok)}/${Number(h.n)} ok · 1.5x weight` : "not run"}</div></div>`;
  }).join("");
  return `<div class="task-sections">
    <div class="card"><h3>Public tasks</h3><div class="task-grid-2">${pCard("Bolt to tray", sc.tray)}${pCard("Bolt + nut to fixture", sc.fixture)}</div></div>
    <div class="card"><h3>Hidden stand-ins (practice families)</h3><div class="task-grid-4">${hCards}</div></div>
  </div>
  <div class="formula-note">The total is the weighted mean of the task scores: each hidden task counts 1.5 times a public one. <span class="sub">Hidden tasks are unknown outside the organisers, so practice runs substitute stack_, ring_, stand_, and pair_ families to compare versions.</span></div>
  ${renderPredictionTable(run, sc)}`;
}

function renderPredictionTable(run, sc) {
  const pred = run.prediction;
  if (!pred) return "";
  const info = {Tray: sc.tray, Fixture: sc.fixture};
  for (const h of (sc.hidden || [])) info[h.short] = h;
  const parts = (run.raw && run.raw.tray_parts) || [];
  const rows = pred.tasks.map(t => {
    const i = info[t.label] || {ok: 0, n: 0};
    if (!t.run) {
      return `<tr><td>${esc(t.label)}</td><td class="n">0</td><td class="sub" colspan="4">not run: counts 0 in the predicted total</td></tr>`;
    }
    const partLine = (t.key === "tray" && parts.length)
      ? `<div class="sub">Completions by part asked for: ${parts.map(p => `${esc(p.part)} ${Number(p.ok)}/${Number(p.n)} (mean ${esc(fmtNum(p.mean))})${p.inferred ? ` <span title="part taken from the same seed in another run">[${Number(p.inferred)} by seed]</span>` : ""}`).join(" · ")}</div>`
      : "";
    return `<tr><td>${esc(t.label)}${t.tasks > 1 ? ` <span class="sub">(${Number(t.tasks)} tasks, 1.5x weight)</span>` : ""}${partLine}</td>
      <td class="n">${Number(i.n)}</td><td class="n">${Number(i.ok)}/${Number(i.n)}</td><td class="n">${esc(fmtNum(t.mean))}</td>
      <td class="n"><b>${esc(fmtNum(t.median))}</b></td><td class="n">${esc(fmtNum(t.p10))} to ${esc(fmtNum(t.p90))}</td></tr>`;
  }).join("");
  const totalLabel = pred.partial ? `Total (partial: ${pred.missing.join(", ")} not run)` : "Total";
  const totalRow = `<tr class="group-row"><td>${esc(totalLabel)}</td><td class="n"></td><td class="n"></td>
    <td class="n">${esc(fmtNum(pred.total.mean, 2))}</td><td class="n"><b>${esc(fmtNum(pred.total.median, 2))}</b></td>
    <td class="n">${esc(fmtNum(pred.total.p10, 2))} to ${esc(fmtNum(pred.total.p90, 2))}</td></tr>`;
  const beat = pred.p_beat == null
    ? "No scored judged run yet to compare against."
    : `Chance a judged run of this policy beats our best judged ${fmtNum(pred.best, 2)}: ${fmtPct(pred.p_beat)}.`;
  const group = (DATA.commit_predictions || []).find(g => g.runs.includes(run.name));
  let pooled = "";
  if (group && group.runs.length > 1) {
    const gp = group.prediction;
    const gBeat = gp.p_beat == null ? "" : `, chance of beating our best ${fmtPct(gp.p_beat)}`;
    const gPart = gp.partial ? ` (partial: ${gp.missing.join(", ")} not run)` : "";
    pooled = `<div class="formula-note"><b>All ${Number(group.runs.length)} practice runs of ${esc(group.commit)} pooled:</b> predicted judged total ${esc(fmtRange(gp.total, 2))}${esc(gPart)}${esc(gBeat)}. <span class="sub">Pooled runs: ${esc(group.runs.join(", "))}. One episode per task and seed, the newest run wins.</span></div>`;
  }
  const stale = run.liveAhead ? ' <span style="color:var(--warn)">Prediction is from the last gallery build; newer episodes are not in it yet.</span>' : "";
  return `<h2>Predicted judged score</h2>
  <div class="card table-wrap"><table>
    <tr><th>Task</th><th class="n">Episodes</th><th class="n">Completions</th><th class="n">Mean points</th><th class="n">Predicted judged, median</th><th class="n">p10 to p90</th></tr>
    ${rows}${totalRow}
  </table></div>
  <div class="formula-note">${esc(beat)} <span class="sub">Each prediction replays a judged run ${Number(pred.draws)} times: ${Number(pred.reps)} episodes drawn with replacement per task from this run (a hidden stand-in family first picks one of its tasks), then the contest formula. It models only the luck of ${Number(pred.reps)} repetitions; judged starts can differ from practice starts, see <a href="benchmark.html">Calibration on the Leaderboard tab</a>.</span>${stale}</div>
  ${pooled}`;
}

function renderJudgedReps(run) {
  const reps = run.raw.public || [];
  if (!reps.length) {
    return `<h2>Public repetitions</h2><div class="card"><div class="sub">No public repetition rows recorded yet.</div></div>`;
  }
  const byTask = new Map();
  for (const r of reps) {
    if (!byTask.has(r.task)) byTask.set(r.task, []);
    byTask.get(r.task).push(r);
  }
  const order = ["bolt_to_tray", "bolt_and_nut_to_fixture", ...[...byTask.keys()].filter(k => k !== "bolt_to_tray" && k !== "bolt_and_nut_to_fixture")];
  let rowsHtml = "";
  for (const task of order) {
    const list = byTask.get(task);
    if (!list) continue;
    const ok = list.filter(x => x.success).length;
    const mean = list.reduce((a, b) => a + Number(b.score || 0), 0) / list.length;
    rowsHtml += `<tr class="group-row"><td colspan="6">${esc(task)} <span class="sub" style="font-weight:400;margin-left:8px">${ok}/${list.length} success · mean ${mean.toFixed(2)} pts</span></td></tr>`;
    for (const rep of list) {
      const res = rep.success ? '<span class="res-ok">Success</span>' : '<span class="res-miss">Missed</span>';
      rowsHtml += `<tr>
        <td class="n">#${esc(rep.repetition)}</td>
        <td>${res}</td>
        <td class="n">${rep.steps != null ? Number(rep.steps) : "--"}</td>
        <td class="n">${esc(impliedPrecision(rep))}</td>
        <td class="n"><b>${esc(fmtNum(rep.score, 2))}</b></td>
        <td class="sub">${esc(rep.end_reason || "")}</td>
      </tr>`;
    }
  }
  return `<h2>Public repetitions</h2><div class="card table-wrap"><table>
    <tr><th class="n">Rep</th><th>Result</th><th class="n">Steps</th><th class="n">Precision</th><th class="n">Points</th><th>End reason</th></tr>
    ${rowsHtml}
  </table></div>`;
}

function taskPriority(task) {
  if (task === "bolt_to_tray") return 0;
  if (task === "bolt_and_nut_to_fixture") return 1;
  if (/^(stack_|ring_|stand_|pair_)/.test(task)) return 2;
  return 3;
}

function renderPracticeReps(run) {
  const all = run.raw.episodes || [];
  if (!all.length) {
    const msg = run.liveOnly
      ? "This run started after the last static gallery build. Full repetitions and episode videos will appear here after the next build."
      : "No episode rows recorded for this run.";
    return `<h2>Repetitions</h2><div class="card"><div class="sub">${esc(msg)}</div></div>`;
  }
  const filtered = all.filter(e => {
    if (detailRepFilter === "core" && taskPriority(e.task) > 2) return false;
    if (detailRepFilter === "ok" && !e.success) return false;
    if (detailRepFilter === "miss" && (e.success || e.stop)) return false;
    if (detailRepFilter === "stop" && !e.stop) return false;
    return true;
  });
  const byTask = new Map();
  for (const e of filtered) {
    if (!byTask.has(e.task)) byTask.set(e.task, []);
    byTask.get(e.task).push(e);
  }
  const tasks = [...byTask.keys()].sort((a, b) => (taskPriority(a) - taskPriority(b)) || a.localeCompare(b));
  let body = "";
  for (const task of tasks) {
    const list = byTask.get(task).slice().sort((a, b) => (a.seed ?? 0) - (b.seed ?? 0));
    const ok = list.filter(x => x.success).length;
    const stops = list.filter(x => x.stop).length;
    const mean = list.reduce((a, b) => a + Number(b.score || 0), 0) / list.length;
    body += `<tr class="group-row"><td colspan="7">${esc(task)} <span class="sub" style="font-weight:400;margin-left:8px">${ok}/${list.length} success · mean ${mean.toFixed(1)} pts${stops ? ` · ${stops} stops` : ""}</span></td></tr>`;
    for (const ep of list) {
      const res = ep.success ? '<span class="res-ok">Success</span>' : (ep.stop ? '<span class="res-stop">Protective stop</span>' : '<span class="res-miss">Missed</span>');
      const idx = all.indexOf(ep);
      const inspectBtn = (ep.frames && ep.frames.length)
        ? `<button class="inspect-ep" data-idx="${idx}" style="padding:2px 8px;font-size:12px">${ep.video ? "&#9654; Video" : "Frames"}</button>`
        : `<button class="inspect-ep" data-idx="${idx}" style="padding:2px 8px;font-size:12px">JSON</button>`;
      body += `<tr>
        <td class="n">${esc(ep.seed)}</td>
        <td>${res}</td>
        <td class="n">${ep.steps != null ? Number(ep.steps) : "--"}</td>
        <td class="n">${esc(impliedPrecision(ep))}</td>
        <td class="n"><b>${esc(fmtNum(ep.score, 1))}</b></td>
        <td class="sub">${esc(ep.why || "")}</td>
        <td class="n">${inspectBtn}</td>
      </tr>`;
    }
  }
  const btns = [
    ["all", `All (${all.length})`],
    ["core", "Public & stand-ins"],
    ["ok", "Success"],
    ["miss", "Missed"],
    ["stop", "Protective stop"]
  ].map(b => `<button data-repf="${b[0]}" class="${detailRepFilter === b[0] ? "on" : ""}">${esc(b[1])}</button>`).join("");
  const aheadNote = run.liveAhead ? `<div class="sub" style="margin-bottom:8px;color:var(--warn)">${Number(run.done - all.length)} newer episodes finished since the last gallery build.</div>` : "";
  return `<div class="toolbar" style="margin-top:22px">
    <h2 style="margin:0">Repetitions</h2>
    <div class="btn-group">${btns}</div>
  </div>
  ${aheadNote}
  <div class="card table-wrap"><table>
    <tr><th class="n">Seed</th><th>Result</th><th class="n">Steps</th><th class="n">Precision</th><th class="n">Points</th><th>Detail / Protective stop</th><th class="n">Inspect</th></tr>
    ${body || '<tr><td colspan="7" class="sub">No repetitions match this filter.</td></tr>'}
  </table></div>`;
}

function renderMediaGallery(run) {
  if (run.kind !== "practice") return "";
  const mediaEps = (run.raw.episodes || []).filter(e => e.thumb);
  if (!mediaEps.length) return "";
  const tasks = [...new Set(mediaEps.map(e => e.task))].sort((a, b) => (taskPriority(a) - taskPriority(b)) || a.localeCompare(b));
  const filtered = mediaEps.filter(e => {
    if (detailTaskFilter !== "all" && e.task !== detailTaskFilter) return false;
    const k = e.success ? "ok" : (e.stop ? "stop" : "bad");
    if (detailEpFilter === "ok" && k !== "ok") return false;
    if (detailEpFilter === "bad" && k === "ok") return false;
    if (detailEpFilter === "stop" && k !== "stop") return false;
    return true;
  });
  filtered.sort(
    detailEpOrder === "seed" ? (a, b) => (a.seed ?? 0) - (b.seed ?? 0) :
    detailEpOrder === "task" ? (a, b) => a.task.localeCompare(b.task) || (a.seed ?? 0) - (b.seed ?? 0) :
    detailEpOrder === "old" ? (a, b) => (a.at || 0) - (b.at || 0) :
    (a, b) => (b.at || 0) - (a.at || 0)
  );
  const all = run.raw.episodes || [];
  const cards = filtered.map(e => {
    const idx = all.indexOf(e);
    const pill = e.success
      ? `<span class="res-ok">${fmtNum(e.score, 1)}</span>`
      : (e.stop ? '<span class="res-stop">stop</span>' : '<span class="res-miss">fail</span>');
    return `<div class="ep" data-idx="${idx}">
      <img loading="lazy" src="${esc(e.thumb)}" alt="">
      <div class="meta">
        ${pill} <b>${esc(e.task)}</b> · seed ${esc(e.seed)}${e.steps ? " · " + Number(e.steps) + " steps" : ""}
        <div class="why">${esc(e.why || "")}</div>
        <div class="when">${e.video ? "&#9654; 4x video · " : ""}${esc(e.when || "")}</div>
      </div>
    </div>`;
  }).join("");

  const opts = '<option value="all">All tasks (' + tasks.length + ')</option>' +
    tasks.map(t => `<option value="${esc(t)}"${detailTaskFilter === t ? " selected" : ""}>${esc(t)}</option>`).join("");
  const fBtns = [["all", "All"], ["ok", "Success"], ["bad", "Failed"], ["stop", "Protective stop"]]
    .map(b => `<button data-epf="${b[0]}" class="${detailEpFilter === b[0] ? "on" : ""}">${esc(b[1])}</button>`).join("");

  return `<h2 style="margin-top:26px">Episode videos and frames <span class="sub" style="font-weight:400">(${filtered.length} of ${mediaEps.length} shown)</span></h2>
  <div class="toolbar">
    <div class="btn-group">
      <select id="ep-task-sel">${opts}</select>
      ${fBtns}
    </div>
    <select id="ep-order-sel">
      <option value="new"${detailEpOrder === "new" ? " selected" : ""}>Newest first</option>
      <option value="old"${detailEpOrder === "old" ? " selected" : ""}>Oldest first</option>
      <option value="seed"${detailEpOrder === "seed" ? " selected" : ""}>By seed</option>
      <option value="task"${detailEpOrder === "task" ? " selected" : ""}>By task</option>
    </select>
  </div>
  <div class="ep-grid">${cards || '<div class="sub">No episodes match these filters.</div>'}</div>`;
}

function renderWhatWasRun(run) {
  if (run.kind === "judged") {
    const res = run.raw.resources || {};
    const act = res.act_ms || {};
    const loadS = Array.isArray(res.load_seconds) && res.load_seconds.length
      ? `${Math.max(...res.load_seconds.map(Number)).toFixed(1)} s (max of ${res.load_seconds.length})`
      : "n/a";
    const started = run.raw.created_at ? Date.parse(run.raw.created_at) / 1000 : null;
    const ended = run.raw.completed_at ? Date.parse(run.raw.completed_at) / 1000 : null;
    const dur = (started && ended) ? fmtSpan(ended - started) : "n/a";
    const repoLink = safeUrl(run.repoUrl);
    const repoVal = repoLink
      ? `<a href="${esc(repoLink)}" target="_blank" rel="noopener noreferrer">${esc(run.repoUrl.split("github.com/").pop())}</a>`
      : esc(run.repoUrl || "n/a");
    return `<div class="info-grid">
      <div class="card"><h3>Resources &amp; latency</h3><dl class="kv">
        <dt>Peak memory</dt><dd>${res.memory_peak_gib != null ? esc(res.memory_peak_gib) + " GiB" : "n/a"}</dd>
        <dt>Action latency</dt><dd>${act.p50 != null ? `p50 ${esc(act.p50)} ms · p95 ${esc(act.p95 ?? "n/a")} ms (${Number(act.calls || 0).toLocaleString()} calls)` : "n/a"}</dd>
        <dt>Policy load time</dt><dd>${esc(loadS)}</dd>
      </dl></div>
      <div class="card"><h3>What was run</h3><dl class="kv">
        <dt>Run ID</dt><dd>#${esc(run.id)}</dd>
        <dt>Repository</dt><dd>${repoVal}</dd>
        <dt>Commit</dt><dd class="mono">${esc(run.fullCommit || "n/a")}</dd>
        <dt>Submitted</dt><dd>${esc(fmtWhen(started))}</dd>
        <dt>Finished</dt><dd>${esc(fmtWhen(ended))}</dd>
        <dt>Duration</dt><dd>${esc(dur)}</dd>
      </dl></div>
    </div>`;
  }
  const dur = (run.started && run.finished && run.finished >= run.started) ? fmtSpan(run.finished - run.started) : fmtSpan(run.elapsed_s);
  const pct = run.done ? Math.round(100 * run.wins / run.done) : 0;
  return `<div class="info-grid">
    <div class="card"><h3>Performance summary</h3><dl class="kv">
      <dt>Episodes</dt><dd>${Number(run.done)}${run.expected ? " of " + Number(run.expected) : ""}</dd>
      <dt>Successes</dt><dd>${Number(run.wins)} (${pct}%)</dd>
      <dt>Protective stops</dt><dd>${Number(run.stops)}</dd>
      <dt>Seconds per episode</dt><dd>${run.seconds_per_episode != null ? esc(run.seconds_per_episode) + " s" : "n/a"}</dd>
    </dl></div>
    <div class="card"><h3>What was run</h3><dl class="kv">
      <dt>Policy commit</dt><dd class="mono">${esc(run.fullCommit || "n/a")}</dd>
      <dt>Entry point</dt><dd class="mono">${esc(run.entry || "n/a")}</dd>
      <dt>Where</dt><dd>${esc(run.where || "local")}</dd>
      <dt>GPU / Renderer</dt><dd>${esc(run.gpu || "CPU (local)")}</dd>
      <dt>Started</dt><dd>${esc(fmtWhen(run.started))}</dd>
      <dt>Finished</dt><dd>${run.finished ? esc(fmtWhen(run.finished)) : (run.state === "running" ? "in progress" : "n/a")}</dd>
      <dt>Duration</dt><dd>${esc(dur)}</dd>
      ${run.note ? `<dt>Note</dt><dd>${esc(run.note)}</dd>` : ""}
    </dl></div>
  </div>`;
}

function renderDetail(preserveMedia = false) {
  const runs = buildMergedRuns();
  const run = runs.find(r => r.key === activeKey);
  const box = document.getElementById("view-detail");
  if (!run) {
    box.innerHTML = `<button class="crumb" id="back-btn">&lt;- Back to Policy runs</button><div class="empty">Run not found: <code>${esc(activeKey)}</code>.</div>`;
    document.getElementById("back-btn").onclick = closeRun;
    return;
  }
  if (preserveMedia && document.getElementById("detail-live-slot")) {
    document.getElementById("detail-live-slot").innerHTML = renderStepper(run) + renderLiveDetailBox(run);
    const scoreEl = document.getElementById("detail-score-num");
    if (scoreEl) scoreEl.textContent = run.score == null ? "--" : run.score.toFixed(run.scoreDigits);
    const pillEl = document.getElementById("detail-state-pill");
    if (pillEl) {
      pillEl.className = "state-pill " + (STATE_CLS[run.state] || "st-neutral");
      pillEl.textContent = run.state;
    }
    const taskSlot = document.getElementById("detail-tasks-slot");
    if (taskSlot && (run.isActive || run.liveOnly)) taskSlot.innerHTML = renderTaskScoresSection(run);
    return;
  }

  const stCls = STATE_CLS[run.state] || "st-neutral";
  const proj = run.kind === "practice" && run.scores ? run.scores.projection : null;
  const scoreSub = run.kind === "judged"
    ? (run.state === "scored" ? "Judged weighted total" : `State: ${run.state}`)
    : (run.prediction
      ? `${run.prediction.partial ? "Partial predicted" : "Predicted"} judged total (median) · p10 to p90: ${fmtNum(run.prediction.total.p10)} to ${fmtNum(run.prediction.total.p90)} · mean ${fmtNum(run.prediction.total.mean, 2)}`
      : (proj ? `Projected total · public floor ${proj.floor.toFixed(2)}` : "Run both public tasks for projected total"));

  box.innerHTML = `
    <button class="crumb" id="back-btn">&lt;- Back to Policy runs</button>
    <div class="detail-hero">
      <div>
        <div class="run-head">
          <h2 style="margin:0;font-size:20px">${esc(run.title)}</h2>
          <span class="badge ${esc(run.badge[1])}">${esc(run.badge[0])}</span>
          <span class="state-pill ${stCls}" id="detail-state-pill">${esc(run.state)}</span>
        </div>
        <div class="run-meta" style="margin-top:8px">
          ${run.commit ? `<span class="commit-tag">${esc(run.commit)}</span>` : ""}
          <span>${esc(fmtWhen(run.at))}</span>
          ${run.note ? `<span>${esc(run.note)}</span>` : ""}
        </div>
      </div>
      <div class="detail-score">
        <div class="big" id="detail-score-num">${esc(run.score == null ? "--" : run.score.toFixed(run.scoreDigits))}</div>
        <div class="lbl">${esc(scoreSub)}</div>
      </div>
    </div>
    <div id="detail-live-slot">${renderStepper(run)}${renderLiveDetailBox(run)}</div>
    <div id="detail-tasks-slot">${renderTaskScoresSection(run)}</div>
    <div id="detail-reps-slot">${run.kind === "judged" ? renderJudgedReps(run) : renderPracticeReps(run)}</div>
    <div id="detail-media-slot">${renderMediaGallery(run)}</div>
    ${renderWhatWasRun(run)}
  `;
  wireDetailEvents(run);
}

function wireDetailEvents(run) {
  const box = document.getElementById("view-detail");
  document.getElementById("back-btn").onclick = closeRun;

  for (const b of box.querySelectorAll("button[data-repf]")) {
    b.onclick = () => {
      detailRepFilter = b.dataset.repf;
      document.getElementById("detail-reps-slot").innerHTML = renderPracticeReps(run);
      wireDetailEvents(run);
    };
  }
  const tSel = document.getElementById("ep-task-sel");
  if (tSel) tSel.onchange = () => { detailTaskFilter = tSel.value; document.getElementById("detail-media-slot").innerHTML = renderMediaGallery(run); wireDetailEvents(run); };
  const oSel = document.getElementById("ep-order-sel");
  if (oSel) oSel.onchange = () => { detailEpOrder = oSel.value; document.getElementById("detail-media-slot").innerHTML = renderMediaGallery(run); wireDetailEvents(run); };
  for (const b of box.querySelectorAll("button[data-epf]")) {
    b.onclick = () => {
      detailEpFilter = b.dataset.epf;
      document.getElementById("detail-media-slot").innerHTML = renderMediaGallery(run);
      wireDetailEvents(run);
    };
  }
  for (const el of box.querySelectorAll(".inspect-ep, .ep")) {
    el.onclick = () => {
      const idx = Number(el.dataset.idx);
      const ep = (run.raw.episodes || [])[idx];
      if (ep) openEpisodeDialog(run.title, ep);
    };
  }
}

function openEpisodeDialog(runName, e) {
  const pill = e.success
    ? `<span class="res-ok">${fmtNum(e.score, 1)}</span>`
    : (e.stop ? '<span class="res-stop">protective stop</span>' : '<span class="res-miss">missed</span>');
  document.getElementById("dt").innerHTML =
    `<b>${esc(runName)} · ${esc(e.task)} · seed ${esc(e.seed)}</b> ${pill}` +
    `<div class="sub">${esc(e.when || "")}${e.instruction ? " · " + esc(e.instruction) : ""}</div>` +
    `<div class="sub">${esc(e.why || "")}</div>`;
  const dv = document.getElementById("dv");
  dv.innerHTML = e.video
    ? `<video src="${esc(e.video)}" controls autoplay muted loop playsinline></video><div class="sub" style="margin-top:4px">Right camera and wrist camera, 4x real speed. Use player menu for other speeds.</div>`
    : "";
  const df = document.getElementById("df");
  df.innerHTML = (e.frames && e.frames.length)
    ? e.frames.map(f => `<figure><img loading="lazy" src="${esc(f[1])}" alt=""><figcaption>${esc(f[0])}</figcaption></figure>`).join("")
    : '<div class="sub">No camera frames saved for this episode.</div>';
  document.getElementById("dj").textContent = JSON.stringify(e.row || {}, null, 2);
  document.getElementById("dlg").showModal();
}

function openRun(key) {
  activeKey = key;
  detailRepFilter = "all";
  detailTaskFilter = "all";
  detailEpFilter = "all";
  detailEpOrder = "new";
  if (location.hash !== "#run=" + encodeURIComponent(key)) {
    history.pushState(null, "", "#run=" + encodeURIComponent(key));
  }
  syncView();
  window.scrollTo(0, 0);
}

function closeRun() {
  activeKey = null;
  if (location.hash) history.pushState(null, "", location.pathname + location.search);
  syncView();
}

function syncView() {
  const hash = location.hash || "";
  if (hash === "#start") {
    location.replace("submit.html");
    return;
  } else if (hash.startsWith("#run=")) {
    try { activeKey = decodeURIComponent(hash.slice(5)); }
    catch (e) { activeKey = hash.slice(5); }
  } else {
    activeKey = null;
  }
  const listSec = document.getElementById("view-list");
  const detailSec = document.getElementById("view-detail");
  if (activeKey) {
    listSec.classList.add("hidden");
    detailSec.classList.remove("hidden");
    renderDetail(false);
  } else {
    detailSec.classList.add("hidden");
    listSec.classList.remove("hidden");
    renderList();
  }
}

async function pollStatus() {
  try {
    const resp = await fetch("status.json?t=" + Date.now(), {cache: "no-store"});
    if (!resp.ok) throw new Error("http " + resp.status);
    LIVE = await resp.json();
    LIVE_ERR = false;
  } catch (e) {
    LIVE_ERR = true;
  }
  renderStatusHeader();
  if (activeKey) renderDetail(true);
  else renderList();
}

// Wire controls
const closeDialog = () => { document.getElementById("dv").innerHTML = ""; document.getElementById("dlg").close(); };
document.getElementById("close-dlg").onclick = closeDialog;
document.getElementById("dlg").addEventListener("cancel", () => { document.getElementById("dv").innerHTML = ""; });

for (const b of document.querySelectorAll("#run-filters button")) {
  b.onclick = () => {
    runFilter = b.dataset.rf;
    document.querySelectorAll("#run-filters button").forEach(x => x.classList.toggle("on", x === b));
    renderList();
  };
}
document.getElementById("run-search").oninput = e => { searchQuery = e.target.value; renderList(); };
window.addEventListener("hashchange", syncView);
window.addEventListener("popstate", syncView);

syncView();
pollStatus();
setInterval(pollStatus, 10000);
</script></body></html>
"""


def number(value: object, kind: type) -> int | float | None:
    """A value from a results file as a real finite number, or None: run files may come from other people."""
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = kind(value)
    except (TypeError, ValueError):
        return None
    if isinstance(parsed, float) and not math.isfinite(parsed):
        return None
    return parsed


def stage_key(path: Path) -> tuple[int, str]:
    stem = path.stem.rsplit("-", 1)[0]
    return (STAGE_ORDER.index(stem) if stem in STAGE_ORDER else len(STAGE_ORDER), stem)


def read_log(path: Path) -> str | None:
    """The text of a results file, read through one descriptor that refuses links; None if it is not a plain, modest file."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_LOG_BYTES:
            return None
        return handle.read(MAX_LOG_BYTES).decode("utf-8", errors="replace")


def copy_frame(source: Path, target: Path, limit: int = 0) -> float | None:
    """Copy one frame without following a link at the last step; returns its modification time, or None if refused."""
    try:
        descriptor = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > (limit or MAX_FRAME_BYTES):
            return None
        with open(target, "wb") as out:
            shutil.copyfileobj(handle, out)
    return info.st_mtime


def _base_episode(row: dict, timestamp: float) -> dict:
    """Common sanitized fields for one episode row, with or without copied media."""
    msg = str(row.get("message", ""))
    stop = row.get("protective_stop") or ("protective" in msg.lower() and "stop" in msg.lower())
    why = row.get("message") or row.get("failed_stage") or ""
    return {
        "seed": number(row.get("seed"), int),
        "task": str(row.get("task")),
        "kind": row.get("start_kind") or row.get("kind") or row.get("grasp"),
        "success": bool(row.get("success")),
        "score": number(row.get("score"), float),
        "steps": number(row.get("steps"), int),
        "quality": number(row.get("quality"), float),
        "wall_s": number(row.get("wall_s"), float),
        "stop": bool(stop),
        "instruction": str(row.get("instruction", ""))[:240],
        "why": str(why)[:240],
        "at": timestamp,
        "when": time.strftime("%d %b %H:%M:%S", time.localtime(timestamp)),
        "row": {k: v for k, v in row.items() if k != "choice"},
    }


def episode(row: dict, source: Path, target: Path, prefix: str, runs: Path) -> dict | None:
    """Copy one episode's frames and return what the page needs."""
    # the episode folder must be a real folder inside the runs tree: a link could point anywhere on this machine
    if source.is_symlink() or not source.is_dir() or not source.resolve().is_relative_to(runs):
        return None
    frames, newest = [], 0.0
    for view in VIEWS:
        for path in sorted(source.glob(f"*-{view}.jpg"), key=stage_key):
            if path.is_symlink() or not SAFE_NAME.fullmatch(path.name) or not path.resolve().is_relative_to(runs):
                continue      # run folders may come from other people: never follow a link out of the run
            target.mkdir(parents=True, exist_ok=True)
            modified = copy_frame(path, target / path.name)
            if modified is None:
                continue
            newest = max(newest, modified)
            frames.append([f"{path.stem.rsplit('-', 1)[0]} · {view}", f"{prefix}/{path.name}"])
    if not frames:
        return None
    video = None
    clip = source / VIDEO_NAME
    if not clip.is_symlink() and clip.exists() and clip.resolve().is_relative_to(runs):
        modified = copy_frame(clip, target / VIDEO_NAME, MAX_VIDEO_BYTES)
        if modified is not None:
            video, newest = f"{prefix}/{VIDEO_NAME}", max(newest, modified)
    right = [src for label, src in frames if label.endswith("right")]
    entry = _base_episode(row, newest)
    entry.update({"thumb": right[-1] if right else frames[-1][1], "frames": frames, "video": video})
    return entry


def load_leaderboard_latest(runs: Path) -> tuple[dict, list[dict]]:
    """Read the newest snapshot from runs/leaderboard.jsonl safely through read_log."""
    path = runs / "leaderboard.jsonl"
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(runs):
        return ({"at": 0, "rank": None, "score": None, "teams": 0}, [])
    text = read_log(path)
    if text is None:
        return ({"at": 0, "rank": None, "score": None, "teams": 0}, [])
    latest: dict | None = None
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            latest = row
    if not latest:
        return ({"at": 0, "rank": None, "score": None, "teams": 0}, [])
    rows = latest.get("rows") if isinstance(latest.get("rows"), list) else []
    ours_raw = latest.get("ours") if isinstance(latest.get("ours"), list) else []
    us = next((r for r in rows if isinstance(r, dict) and r.get("team") == TEAM), None)
    board = {
        "at": number(latest.get("at"), float) or 0.0,
        "rank": number(us.get("rank"), int) if us else None,
        "score": number(us.get("score"), float) if us else None,
        "teams": len(rows),
    }
    judged: list[dict] = []
    for item in ours_raw:
        if not isinstance(item, dict):
            continue
        clean = {k: v for k, v in item.items() if k != "rescore"}
        clean["at"] = parse_iso_epoch(clean.get("created_at")) or parse_iso_epoch(clean.get("completed_at")) or board["at"]
        judged.append(clean)
    judged.sort(key=lambda r: -(r.get("at") or 0))
    return (board, judged)


def read_run_meta(folder: Path, runs: Path) -> dict:
    """Read optional run.json safely through read_log and return sanitized fields."""
    meta_path = folder / "run.json"
    if meta_path.is_symlink() or not meta_path.is_file() or not meta_path.resolve().is_relative_to(runs):
        return {}
    text = read_log(meta_path)
    if text is None:
        return {}
    try:
        raw = json.loads(text)
    except ValueError:
        return {}
    if not isinstance(raw, dict):
        return {}
    return {
        "where": str(raw.get("where", ""))[:40],
        "gpu": str(raw.get("gpu", ""))[:40],
        "policy": str(raw.get("policy", ""))[:40],
        "entry": str(raw.get("entry", ""))[:120],
        "expected": number(raw.get("expected"), int),
        "started": number(raw.get("started"), float),
        "finished": number(raw.get("finished"), float),
    }


def _read_result_rows(log: str) -> dict[tuple[str, int], dict]:
    """Parse deduplicated, SAFE_NAME-validated (task, seed) rows from a results.jsonl string."""
    rows: dict[tuple[str, int], dict] = {}
    for line in log.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict):
            continue
        task, seed = row.get("task"), row.get("seed")
        if isinstance(task, str) and SAFE_NAME.fullmatch(task) and ".." not in task and isinstance(seed, int) and not isinstance(seed, bool):
            rows[(task, seed)] = row
    return rows


def collect_practice_run(folder: Path, out: Path, runs: Path, notes: dict[str, str]) -> dict | None:
    """Read one practice run folder, copy episode media, and return its dashboard payload."""
    log_path = folder / "results.jsonl"
    log = read_log(log_path)
    if log is None or not SAFE_NAME.fullmatch(folder.name) or ".." in folder.name:
        return None
    log_mtime = log_path.stat().st_mtime
    rows = _read_result_rows(log)
    if not rows:
        return None
    episodes: list[dict] = []
    for (task, seed), row in sorted(rows.items(), key=lambda item: (item[0][0], item[0][1])):
        entry = episode(row, folder / f"{task}-{seed}", out / "img" / folder.name / f"{task}-{seed}", f"img/{folder.name}/{task}-{seed}", runs)
        if entry is None:
            entry = _base_episode(row, log_mtime)
            entry.update({"thumb": None, "frames": [], "video": None})
        episodes.append(entry)
    meta = read_run_meta(folder, runs)
    wins = sum(1 for e in episodes if e["success"])
    stops = sum(1 for e in episodes if e["stop"])
    first = meta.get("started") or min(e["at"] for e in episodes)
    last = meta.get("finished") or max(max(e["at"] for e in episodes), log_mtime)
    wall_vals = [e["wall_s"] for e in episodes if e.get("wall_s") is not None]
    sec_per_ep = round(sum(wall_vals) / len(wall_vals), 1) if wall_vals else (
        round(max(0.0, last - first) / len(episodes), 1) if last > first else None
    )
    thumbs = [e for e in episodes if e.get("thumb")]
    newest_thumb = max(thumbs, key=lambda e: e["at"])["thumb"] if thumbs else None
    return {
        "name": folder.name, "where": meta.get("where") or "local", "gpu": meta.get("gpu") or "",
        "policy": meta.get("policy") or "", "entry": meta.get("entry") or "", "expected": meta.get("expected"),
        "started": first, "finished": meta.get("finished") if meta else last,
        "elapsed_s": round(max(0.0, last - first)), "seconds_per_episode": sec_per_ep, "last": last,
        "wins": wins, "stops": stops, "note": str(notes.get(folder.name, ""))[:200], "thumb": newest_thumb,
        "scores": task_scores(list(rows.values())), "episodes": episodes,
    }


def seed_points_of(episodes: list[dict]) -> dict[str, dict[object, float]]:
    """task -> seed -> score for one run's episodes; a missing score counts 0, as in task_scores."""
    out: dict[str, dict[object, float]] = {}
    for ep in episodes:
        out.setdefault(ep["task"], {})[ep["seed"]] = ep["score"] or 0.0
    return out


def episode_part(ep: dict) -> str | None:
    """The part a tray episode asked for, from its instruction or the goals the policy logged."""
    row = ep.get("row") if isinstance(ep.get("row"), dict) else {}
    return part_named(ep.get("instruction"), ep.get("why"), row.get("notes"))


def known_tray_parts(practice: list[dict]) -> dict[object, str]:
    """seed -> part for tray starts, from every run that names the part; a seed with two answers is dropped."""
    seen: dict[object, set[str]] = {}
    for entry in practice:
        for ep in entry["episodes"]:
            part = episode_part(ep) if ep["task"] == TRAY_TASK else None
            if part:
                seen.setdefault(ep["seed"], set()).add(part)
    return {seed: next(iter(parts)) for seed, parts in seen.items() if len(parts) == 1}


def tray_parts(episodes: list[dict], seed_part: dict[object, str]) -> list[dict]:
    """Tray completions split by the part asked for (bolt, washer, nut); unnamed parts fall back to the seed."""
    cells: dict[str, dict] = {}
    for ep in episodes:
        if ep["task"] != TRAY_TASK:
            continue
        direct = episode_part(ep)
        part = direct or seed_part.get(ep["seed"]) or "part unknown"
        cell = cells.setdefault(part, {"part": part, "ok": 0, "n": 0, "sum": 0.0, "inferred": 0})
        cell["n"] += 1
        cell["ok"] += 1 if ep["success"] else 0
        cell["sum"] += ep["score"] or 0.0
        cell["inferred"] += 1 if (direct is None and part != "part unknown") else 0
    order = {"bolt": 0, "washer": 1, "nut": 2}
    return [
        {"part": c["part"], "ok": c["ok"], "n": c["n"], "mean": round(c["sum"] / c["n"], 1), "inferred": c["inferred"]}
        for c in sorted(cells.values(), key=lambda c: (order.get(c["part"], 3), c["part"]))
    ]


def with_predictions(practice: list[dict], best: float | None) -> tuple[list[dict], list[dict]]:
    """Each practice run with its judged-run prediction and tray split, plus one pooled prediction per policy."""
    seed_part = known_tray_parts(practice)
    runs: list[dict] = []
    pool_inputs: list[dict] = []
    for entry in practice:
        seed_points = seed_points_of(entry["episodes"])
        commit = commit_of(entry["policy"], entry["name"])
        points = {task: list(by_seed.values()) for task, by_seed in seed_points.items()}
        runs.append({
            **entry, "commit": commit, "prediction": predict_judged(points, best),
            "tray_parts": tray_parts(entry["episodes"], seed_part),
        })
        pool_inputs.append({"name": entry["name"], "commit": commit, "at": entry["last"], "seed_points": seed_points})
    return runs, commit_predictions(pool_inputs, best)


def load_notes(notes_path: str) -> dict[str, str]:
    """Load run notes JSON; supports either {run: note} or {'runs': {run: note}}."""
    if not notes_path:
        return {}
    raw = json.loads(Path(notes_path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {}
    nested = raw.get("runs")
    source = nested if isinstance(nested, dict) else raw
    return {str(k): str(v) for k, v in source.items() if isinstance(v, str)}


def sanitize_json(value: object) -> object:
    """Replace non-finite floats recursively so json.dumps(allow_nan=False) cannot fail."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(k): sanitize_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_json(v) for v in value]
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--runs", default="runs")
    parser.add_argument("--out", default="runs/gallery")
    parser.add_argument("--notes", default="", help="JSON file mapping run folder name to a one-line note")
    args = parser.parse_args()
    runs, out = Path(args.runs).resolve(), Path(args.out).resolve()
    notes = load_notes(args.notes)
    if out == runs or out in runs.parents or (out / "results.jsonl").exists():
        raise SystemExit(f"refusing to write the gallery to {out}: it is, or contains, the runs it reads")
    if out.exists():
        if not (out / "index.html").is_file():
            raise SystemExit(f"refusing to replace {out}: it exists and is not a gallery built by this script")
        shutil.rmtree(out)

    def is_run(p: Path) -> bool:
        return not p.is_symlink() and p.is_dir() and p.resolve().is_relative_to(runs) and (p / "results.jsonl").exists()

    practice: list[dict] = []
    total = 0
    for folder in sorted((p for p in runs.iterdir() if is_run(p)), key=lambda p: -p.stat().st_mtime):
        entry = collect_practice_run(folder, out, runs, notes)
        if entry:
            practice.append(entry)
            total += len(entry["episodes"])
    practice.sort(key=lambda r: -r["last"])
    board, judged = load_leaderboard_latest(runs)
    best = best_judged(judged)
    practice, pooled = with_predictions(practice, best)
    built_at = time.time()
    built_label = time.strftime("%d %b %H:%M")
    payload = {
        "built": built_label,
        "built_at": built_at,
        "board": board,
        "judged": judged,
        "practice": practice,
        "commit_predictions": pooled,
        "best_judged": best,
    }
    subtitle = (
        f'<span>Built {html.escape(built_label)} · {len(judged)} judged, {len(practice)} practice runs ({total} episodes). Team only.</span>'
        '<span id="live-pill"><span class="dot"></span>Checking live status...</span>'
    )
    page = (
        PAGE_HTML
        .replace("__BASE_CSS__", BASE_CSS)
        .replace("__PAGE_CSS__", PAGE_CSS)
        .replace("__HEADER__", header_html("runs", subtitle))
        .replace("__DATA__", json.dumps(sanitize_json(payload), allow_nan=False).replace("</", "<\\/"))
    )
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{total} episodes in {len(practice)} practice runs + {len(judged)} judged -> {out / 'index.html'} ({size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
