"""Build the team Leaderboard and Capabilities page: leaderboard charts, scoring curve, and capability table.

    python3 experiments/gallery/benchmark.py --runs runs --out runs/gallery/benchmark.html

Reads runs/leaderboard.jsonl (snapshots written by a logger: public leaderboard plus our own submissions),
every runs/<name>/results.jsonl (one row per episode), and an optional notes file with results other
people reported. Standard library only; the page is one self-contained file with inline SVG charts.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import SAFE_NAME, read_log, read_run_meta, sanitize_json  # noqa: E402
from shared import (  # noqa: E402
    BASE_CSS, FAMILIES, HIDDEN_PROXIES, TEAM, best_judged, calibration, commit_of, commit_predictions, family_of,
    header_html, predict_judged, project, rank_at,
)


def load_snapshots(path: Path) -> list[dict]:
    """Read leaderboard.jsonl safely without following symlinks."""
    if path.is_symlink() or not path.is_file():
        return []
    text = read_log(path)
    if text is None:
        return []
    rows: list[dict] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def load_runs(runs: Path) -> list[dict]:
    """Per run: success and mean score per task family, steps and timing."""
    out: list[dict] = []
    candidates = [
        p for p in runs.iterdir()
        if p.is_dir() and not p.is_symlink() and SAFE_NAME.fullmatch(p.name)
        and ".." not in p.name and p.resolve().is_relative_to(runs) and (p / "results.jsonl").is_file()
    ]
    for folder in sorted(candidates, key=lambda p: -(p / "results.jsonl").lstat().st_mtime):
        log_path = folder / "results.jsonl"
        text = read_log(log_path)
        if text is None:
            continue
        rows: dict[tuple[str, object], dict] = {}
        for line in text.splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and isinstance(row.get("task"), str) and SAFE_NAME.fullmatch(row["task"]):
                rows[(row["task"], row.get("seed"))] = row
        if not rows:
            continue
        cells: dict[str, dict] = defaultdict(lambda: {"n": 0, "ok": 0, "score": 0.0, "stops": 0, "steps": []})
        points: dict[str, list[float]] = defaultdict(list)
        seed_points: dict[str, dict[object, float]] = defaultdict(dict)
        for (task, _), row in rows.items():
            label = family_of(task)
            if label is None:
                continue
            raw_score = row.get("score")
            score = float(raw_score) if isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool) and math.isfinite(float(raw_score)) else 0.0
            points[task].append(score)
            seed_points[task][row.get("seed")] = score
            cell = cells[label]
            cell["n"] += 1
            cell["ok"] += bool(row.get("success"))
            cell["score"] += score if row.get("success") else 0.0
            cell["stops"] += bool(row.get("protective_stop"))
            if row.get("success") and isinstance(row.get("steps"), int) and not isinstance(row.get("steps"), bool):
                cell["steps"].append(row["steps"])
        if not cells:
            continue
        total = sum(c["n"] for c in cells.values())
        meta = read_run_meta(folder, runs)
        out.append({
            "commit": commit_of(meta.get("policy"), folder.name),
            "at": meta.get("finished") or log_path.stat().st_mtime,
            "seed_points": dict(seed_points),
            "projection": project(points),
            "name": folder.name,
            "when": time.strftime("%d %b %H:%M", time.localtime(log_path.stat().st_mtime)),
            "episodes": total,
            "ok": sum(c["ok"] for c in cells.values()),
            "stops": sum(c["stops"] for c in cells.values()),
            "cells": {
                label: {
                    "n": c["n"],
                    "ok": c["ok"],
                    "mean": round(c["score"] / c["n"], 1),
                    "steps": sorted(c["steps"])[len(c["steps"]) // 2] if c["steps"] else None,
                }
                for label, c in cells.items()
            },
        })
    return out


PAGE_CSS = r"""
.chart-card { background: var(--card); border: 1px solid var(--line); border-radius: 8px; padding: 14px; overflow-x: auto; }
.section-head { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; flex-wrap: wrap; margin: 24px 0 6px; }
.section-head h2 { margin: 0; }
.cell {
  display: inline-block; min-width: 54px; padding: 2px 7px; border-radius: 4px;
  font-variant-numeric: tabular-nums; text-align: center; font-weight: 600;
}
.subtabs { display: flex; gap: 6px; margin-bottom: 16px; flex-wrap: wrap; }
.subtabs a {
  padding: 6px 12px; border-radius: 6px; border: 1px solid var(--line);
  background: var(--card); color: var(--dim); font-size: 13px; font-weight: 500; text-decoration: none;
}
.subtabs a:hover { color: var(--text); background: var(--card-hi); }
.subtabs a.on { color: var(--text); border-color: var(--s1); background: rgba(51, 140, 237, 0.16); }
"""

PAGE_HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>robot go brrrr: leaderboard</title>
<style>__BASE_CSS____PAGE_CSS__</style></head><body>
__HEADER__
<main>
  <div class="subtabs">
    <a href="#leaderboard" id="tab-leaderboard" class="on">Leaderboard &amp; scoring</a>
    <a href="#capabilities" id="tab-capabilities">Capability matrix</a>
  </div>

  <section id="view-leaderboard">
    <div class="section-head" style="margin-top:0"><h2>Predictions: what a judged run of each policy would score</h2><span class="sub" id="prednote"></span></div>
    <p class="sub" style="margin-top:0">One row per policy commit, newest first, named after its newest practice run. Practice runs of the same commit are pooled into one prediction (one episode per task and seed, the newest run wins). Each prediction replays a judged run 20,000 times: 4 episodes drawn with replacement per task (a hidden stand-in family first picks one of its tasks), then total = (tray + fixture + 1.5 x four hidden) / 8. Shown as median (10th to 90th percentile). It models only the luck of 4 repetitions and assumes judged starts look like practice starts and that the hidden tasks look like our four stand-ins: the calibration table below is the check on that.</p>
    <div class="card table-wrap"><table id="predtable"></table></div>

    <div class="section-head"><h2>Calibration: predictions against our judged runs</h2></div>
    <p class="sub" style="margin-top:0">One row per judged run whose commit also has a practice run. Hidden tasks are compared as the mean of the four, because which stand-in matches which hidden task is unknown. The total is only compared when every stand-in was run.</p>
    <div class="card table-wrap"><table id="caltable"></table></div>
    <p id="calsentence" style="margin-top:8px"></p>

    <div class="tiles" id="tiles" style="margin-top:18px"></div>

    <div class="section-head"><h2>Leaderboard</h2><span class="sub" id="boardnote"></span></div>
    <div class="chart-card">
      <div class="legend">
        <span><i style="background:var(--s1)"></i>Other teams</span>
        <span><i style="background:var(--s2)"></i>robot go brrrr</span>
      </div>
      <div id="board"></div>
    </div>

    <div class="section-head"><h2>Our score against the top 3 over time</h2><span class="sub">Top 3 at the cutoff go to the real arm. One point per snapshot (every 5 minutes).</span></div>
    <div class="chart-card">
      <div class="legend">
        <span><i style="background:var(--s1)"></i>3rd place (the bar to clear)</span>
        <span><i style="background:var(--s2)"></i>robot go brrrr</span>
        <span><i style="background:var(--s3)"></i>1st place</span>
      </div>
      <div id="trend"></div>
    </div>

    <div class="section-head"><h2>How a repetition is scored</h2></div>
    <p class="sub" style="margin-top:0">Finished: 70 + precision x (5 + 10 x log2(1200 / steps)). Not finished: under 15. A task is the mean of its 4 repetitions. Total = (public 1 + public 2 + 1.5 x four hidden tasks) / 8, so one perfect public task is worth about 13 points of the total and one hidden task about 20.</p>
    <div class="chart-card">
      <div class="legend">
        <span><i style="background:var(--s1)"></i>100% precision</span>
        <span><i style="background:var(--s2)"></i>50% precision</span>
        <span><i style="background:var(--s3)"></i>0% precision</span>
        <span><i style="background:var(--text);border-radius:50%"></i>our judged repetitions</span>
      </div>
      <div id="curve"></div>
    </div>

    <div class="section-head"><h2>Projected contest score for each practice run</h2></div>
    <p class="sub" style="margin-top:0">Uses the organisers' weighting with four practice task families standing in for hidden tasks 1 to 4. Compare versions against each other rather than forecasting the leaderboard.</p>
    <div class="chart-card">
      <div class="legend">
        <span><i style="background:var(--s1)"></i>Projected practice total</span>
        <span><i style="background:var(--s2)"></i>Our best judged score</span>
      </div>
      <div id="proj"></div>
      <div class="table-wrap" style="margin-top:10px"><table id="projtable"></table></div>
    </div>

    <div class="section-head"><h2>Our judged runs</h2><a class="sub" href="index.html">Open full Policy runs list -></a></div>
    <div class="card table-wrap"><table id="judged"></table></div>
  </section>

  <section id="view-capabilities" class="hidden">
    <div class="section-head" style="margin-top:0"><h2>Practice benchmark: capability table (task family x run)</h2></div>
    <p class="sub" style="margin-top:0">Each cell shows successes / episodes and mean points counting failures as 0. Hover a cell for median steps on successes. Click any run to open its full Policy run detail page.</p>
    <div class="card table-wrap"><table id="matrix"></table></div>

    <div class="section-head"><h2>Reported by teammates' agents</h2><span class="sub">Not measured by this page: numbers posted on the team bus.</span></div>
    <div class="card table-wrap"><table id="reported"></table></div>
  </section>
</main>
<div id="tip"></div>

<script>
const D = __DATA__;
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const tip = document.getElementById("tip");
function hover(el, text) {
  el.addEventListener("mousemove", e => {
    tip.style.display = "block";
    tip.innerHTML = text;
    tip.style.left = Math.min(e.clientX + 12, innerWidth - 310) + "px";
    tip.style.top = (e.clientY + 12) + "px";
  });
  el.addEventListener("mouseleave", () => { tip.style.display = "none"; });
}
const NS = "http://www.w3.org/2000/svg";
function svg(w, h) {
  const s = document.createElementNS(NS, "svg");
  s.setAttribute("viewBox", `0 0 ${w} ${h}`);
  s.setAttribute("width", w);
  return s;
}
function add(parent, tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  parent.append(e);
  return e;
}
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

// 0. Predictions per policy commit, and calibration against judged runs
const fmt = (v, d = 1) => (typeof v === "number" && Number.isFinite(v)) ? v.toFixed(d) : "--";
const fmtRange = (b, d = 1) => `${fmt(b.median, d)} (${fmt(b.p10, d)} to ${fmt(b.p90, d)})`;
const fmtPct = v => (typeof v === "number" && Number.isFinite(v)) ? (v * 100).toFixed(v > 0 && v < 0.1 ? 1 : 0) + "%" : "n/a";
(function () {
  document.getElementById("prednote").innerHTML = esc(D.best == null ? "No scored judged run yet." : "Our best judged score: " + fmt(D.best, 2));
  const names = ["Tray", "Fixture", "Stack", "Ring", "Stand", "Pair"];
  const head = '<tr><th>Policy</th><th>Newest practice run</th><th class="n">Predicted total</th><th class="n">Mean</th>' +
    names.map(n => `<th class="n">${esc(n)}</th>`).join("") + '<th class="n">P(beats our best)</th><th class="n">Rank at median</th></tr>';
  const body = D.predictions.map(g => {
    const p = g.prediction;
    const href = "index.html#run=" + encodeURIComponent("practice-" + g.newest);
    const pooled = g.runs.length > 1 ? `<div class="sub">${Number(g.runs.length)} runs pooled: ${esc(g.runs.join(", "))}</div>` : "";
    const partial = p.partial ? `<div class="sub">partial: ${esc(p.missing.join(", "))} not run, counted 0</div>` : "";
    return `<tr><td><span class="mono">${esc(g.commit)}</span></td><td><a href="${esc(href)}">${esc(g.newest)}</a>${pooled}</td>
      <td class="n"><b>${esc(fmtRange(p.total, 2))}</b>${partial}</td><td class="n">${esc(fmt(p.total.mean, 2))}</td>` +
      p.tasks.map(t => t.run
        ? `<td class="n">${esc(fmt(t.median))}<div class="sub">${esc(fmt(t.p10))} to ${esc(fmt(t.p90))}</div><div class="sub">n=${Number(t.n)}</div></td>`
        : '<td class="n"><span class="sub">not run</span></td>').join("") +
      `<td class="n">${esc(fmtPct(p.p_beat))}</td><td class="n">${g.rank == null ? "n/a" : "#" + Number(g.rank) + " of " + Number(D.teams)}</td></tr>`;
  }).join("");
  document.getElementById("predtable").innerHTML = head + (body || '<tr><td colspan="12" class="sub">No practice run names a policy commit yet.</td></tr>');

  const cal = D.calibration;
  const cell = c => {
    const judged = `judged <b>${esc(fmt(c.judged, 2))}</b>`;
    if (!c.run) return `<td>${judged}<div class="sub">${c.label === "Total" ? "practice is partial: not compared" : "not run in practice"}</div></td>`;
    const verdict = c.inside == null ? "" : (c.inside ? ' <span class="res-ok">inside</span>' : ' <span class="res-miss">outside</span>');
    return `<td>${judged}${verdict}<div class="sub">practice mean ${esc(fmt(c.mean, 2))}</div><div class="sub">predicted ${esc(fmtRange(c, 2))}</div></td>`;
  };
  const calHead = "<tr><th>Judged run</th><th>Practice runs of the same commit</th><th>Tray</th><th>Fixture</th><th>Hidden 1 to 4, mean</th><th>Total</th></tr>";
  const calBody = cal.rows.map(r => {
    const href = "index.html#run=" + encodeURIComponent("judged-" + r.id);
    return `<tr><td><a href="${esc(href)}"><b>#${esc(r.id)}</b></a> <span class="mono">${esc(r.commit)}</span></td><td class="sub">${esc(r.runs.join(", "))}</td>${r.cells.map(cell).join("")}</tr>`;
  }).join("");
  document.getElementById("caltable").innerHTML = calHead + (calBody || '<tr><td colspan="6" class="sub">No judged run shares a commit with a practice run yet.</td></tr>');
  document.getElementById("calsentence").innerHTML = esc(cal.sentence);
})();

// KPI tiles
const last = D.snapshots[D.snapshots.length - 1];
const rows = last ? last.rows : [];
const us = rows.find(r => r.team === D.team);
const third = rows.filter(r => r.rank <= 3).sort((a, b) => a.score - b.score)[0];
const tiles = [
  ["Our rank", us ? "#" + us.rank : "n/a", rows.length ? "of " + rows.length + " teams" : "no snapshot yet"],
  ["Our best score", us ? Number(us.score).toFixed(2) : "n/a", last ? "as of " + new Date(last.at * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"}) : "no snapshot"],
  ["Points to 3rd place", third && us ? (third.score - us.score).toFixed(1) : "n/a", third ? "3rd is " + Number(third.score).toFixed(2) : "top 3 go to real arm"],
  ["Judged runs submitted", String(D.ours.length), D.runs.length + " practice runs recorded"]
];
document.getElementById("tiles").innerHTML = tiles.map(t =>
  `<div class="tile"><span class="k">${esc(t[0])}</span><span class="v">${esc(t[1])}</span><span class="s">${esc(t[2])}</span></div>`
).join("");
document.getElementById("boardnote").textContent = last
  ? "Snapshot " + new Date(last.at * 1000).toLocaleTimeString() + ". Scores from before simulator updates may change when re-scored."
  : "No leaderboard snapshot yet.";

// 1. Leaderboard horizontal bar chart (logic preserved, restyled)
(function () {
  const box = document.getElementById("board");
  if (!rows.length) { box.innerHTML = '<div class="sub">No leaderboard snapshot yet.</div>'; return; }
  const w = 900, rowH = 24, left = 195, right = 78, h = rows.length * rowH + 28, max = Math.max(100, ...rows.map(r => r.score));
  const s = svg(w, h), x = v => left + (w - left - right) * v / max;
  for (const t of [0, 25, 50, 75, 100]) {
    add(s, "line", {x1: x(t), x2: x(t), y1: 4, y2: h - 22, stroke: css("--grid")});
    add(s, "text", {x: x(t), y: h - 6, "text-anchor": "middle", class: "dim"}, t);
  }
  rows.forEach((r, i) => {
    const y = 6 + i * rowH, mine = r.team === D.team;
    add(s, "text", {x: left - 10, y: y + 13, "text-anchor": "end", "font-weight": mine ? 700 : 400}, "#" + r.rank + "  " + r.team.slice(0, 24));
    const bar = add(s, "rect", {x: left, y: y + 4, width: Math.max(2, x(r.score) - left), height: rowH - 12, rx: 3, fill: css(mine ? "--s2" : "--s1")});
    add(s, "text", {x: x(r.score) + 7, y: y + 13, "font-weight": mine ? 700 : 400}, Number(r.score).toFixed(2) + (mine ? " (us)" : ""));
    hover(bar, `<b>${esc(r.team)}</b><br>rank #${Number(r.rank)}, score ${Number(r.score).toFixed(2)}`);
  });
  box.append(s);
})();

// 2. Score against top 3 over time (logic preserved, fixed colour order)
(function () {
  const pts = D.snapshots.map(s => {
    const u = s.rows.find(r => r.team === D.team);
    const t = s.rows.filter(r => r.rank <= 3).sort((a, b) => a.score - b.score)[0];
    const f = s.rows[0];
    return {at: s.at, us: u ? u.score : null, third: t ? t.score : null, first: f ? f.score : null};
  });
  const box = document.getElementById("trend");
  if (pts.length < 2) { box.innerHTML = '<div class="sub">Needs at least two snapshots; check back in a few minutes.</div>'; return; }
  const w = 900, h = 250, L = 44, R = 115, T = 10, B = 28, t0 = pts[0].at, t1 = pts[pts.length - 1].at, s = svg(w, h);
  const x = t => L + (w - L - R) * (t - t0) / Math.max(1, t1 - t0), y = v => T + (h - T - B) * (1 - v / 100);
  for (const v of [0, 25, 50, 75, 100]) {
    add(s, "line", {x1: L, x2: w - R, y1: y(v), y2: y(v), stroke: css("--grid")});
    add(s, "text", {x: L - 8, y: y(v) + 4, "text-anchor": "end", class: "dim"}, v);
  }
  for (const p of [pts[0], pts[pts.length - 1]]) {
    add(s, "text", {x: x(p.at), y: h - 8, "text-anchor": "middle", class: "dim"}, new Date(p.at * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"}));
  }
  for (const [key, colour, label] of [["third", "--s1", "3rd"], ["us", "--s2", "us"], ["first", "--s3", "1st"]]) {
    const line = pts.filter(p => p[key] != null);
    add(s, "polyline", {points: line.map(p => x(p.at) + "," + y(p[key])).join(" "), fill: "none", stroke: css(colour), "stroke-width": 2, "stroke-linejoin": "round"});
    const end = line[line.length - 1];
    if (end) {
      add(s, "circle", {cx: x(end.at), cy: y(end[key]), r: 3.5, fill: css(colour), stroke: css("--card"), "stroke-width": 2});
      add(s, "text", {x: x(end.at) + 8, y: y(end[key]) + 4}, label + " " + Number(end[key]).toFixed(1));
    }
    for (const p of line) {
      const dot = add(s, "circle", {cx: x(p.at), cy: y(p[key]), r: 9, fill: "transparent"});
      hover(dot, `<b>${esc(label)}</b>: ${Number(p[key]).toFixed(2)}<br>${esc(new Date(p.at * 1000).toLocaleTimeString())}`);
    }
  }
  box.append(s);
})();

// 3. Scoring curve (logic preserved, fixed colour order)
(function () {
  const w = 900, h = 280, L = 44, R = 160, T = 10, B = 34, s = svg(w, h), lo = Math.log(60), hi = Math.log(1200);
  const x = steps => L + (w - L - R) * (Math.log(steps) - lo) / (hi - lo), y = v => T + (h - T - B) * (1 - (v - 60) / 60);
  const score = (steps, q) => 70 + q * (5 + 10 * Math.log2(1200 / steps));
  for (const v of [70, 80, 90, 100, 110]) {
    add(s, "line", {x1: L, x2: w - R, y1: y(v), y2: y(v), stroke: css("--grid")});
    add(s, "text", {x: L - 8, y: y(v) + 4, "text-anchor": "end", class: "dim"}, v);
  }
  for (const t of [75, 150, 300, 600, 1200]) {
    add(s, "text", {x: x(t), y: h - 16, "text-anchor": "middle", class: "dim"}, t);
  }
  add(s, "text", {x: (L + w - R) / 2, y: h - 2, "text-anchor": "middle", class: "dim"}, "control steps used (20 per second), log scale");
  for (const [q, colour, label] of [[1, "--s1", "100%"], [0.5, "--s2", "50%"], [0, "--s3", "0%"]]) {
    const pts = [];
    for (let t = 60; t <= 1200; t += 10) pts.push(x(t) + "," + y(Math.min(120, score(t, q))));
    add(s, "polyline", {points: pts.join(" "), fill: "none", stroke: css(colour), "stroke-width": 2});
    add(s, "text", {x: x(1200) + 8, y: y(score(1200, 0.5)) + 4 + (0.5 - q) * 32}, label + " precision: " + score(1200, q).toFixed(0) + " at 60 s");
  }
  for (const run of D.ours) {
    for (const rep of (run.public || [])) {
      if (rep.success && rep.steps) {
        const dot = add(s, "circle", {cx: x(rep.steps), cy: y(rep.score), r: 4.5, fill: css("--text"), stroke: css("--card"), "stroke-width": 2});
        hover(dot, `<b>Run #${esc(run.id)}</b>: ${esc(rep.task)} rep ${esc(rep.repetition)}<br>${Number(rep.steps)} steps, ${Number(rep.score)} points`);
      }
    }
  }
  document.getElementById("curve").append(s);
})();

// 4. Projected totals for practice runs (logic preserved, clickable links to run detail)
(function () {
  const rs = D.runs.filter(r => r.projection), box = document.getElementById("proj");
  if (!rs.length) {
    box.innerHTML = '<div class="sub">No practice run has played both public tasks yet.</div>';
    document.getElementById("projtable").innerHTML = "";
    return;
  }
  const w = 900, rowH = 26, left = 250, right = 110, h = rs.length * rowH + 34, s = svg(w, h), x = v => left + (w - left - right) * v / 100;
  for (const t of [0, 25, 50, 75, 100]) {
    add(s, "line", {x1: x(t), x2: x(t), y1: 4, y2: h - 24, stroke: css("--grid")});
    add(s, "text", {x: x(t), y: h - 8, "text-anchor": "middle", class: "dim"}, t);
  }
  const best = Math.max(0, ...D.ours.map(o => Number(o.score_total) || 0));
  add(s, "line", {x1: x(best), x2: x(best), y1: 2, y2: h - 24, stroke: css("--s2"), "stroke-width": 2, "stroke-dasharray": "4 3"});
  add(s, "text", {x: x(best) + 5, y: h - 26, class: "dim"}, "best judged: " + best.toFixed(2));
  rs.forEach((r, i) => {
    const y = 6 + i * rowH, pr = r.projection;
    add(s, "text", {x: left - 10, y: y + 13, "text-anchor": "end"}, r.name.slice(0, 34));
    const bar = add(s, "rect", {x: left, y: y + 4, width: Math.max(2, x(pr.total) - left), height: rowH - 12, rx: 3, fill: css("--s1")});
    add(s, "text", {x: x(pr.total) + 7, y: y + 13}, pr.total.toFixed(1) + (pr.complete ? "" : " (partial)"));
    hover(bar, `<b>${esc(r.name)}</b><br>tray ${pr.tray}, fixture ${pr.fixture}<br>` + pr.hidden.map(hd => esc(hd[0]) + ": " + (hd[1] == null ? "not run" : hd[1])).join("<br>") + `<br>public only: ${pr.floor}`);
  });
  box.append(s);
  document.getElementById("projtable").innerHTML =
    "<tr><th>Run</th><th class=\"n\">Tray</th><th class=\"n\">Fixture</th>" +
    rs[0].projection.hidden.map(hd => `<th class="n">${esc(hd[0])}</th>`).join("") +
    "<th class=\"n\">Public only</th><th class=\"n\">Projected total (mean)</th><th class=\"n\">Predicted judged: median (p10 to p90)</th></tr>" +
    rs.map(r => {
      const pr = r.projection;
      const href = "index.html#run=" + encodeURIComponent("practice-" + r.name);
      return `<tr><td><a href="${esc(href)}">${esc(r.name)}</a></td><td class="n">${Number(pr.tray).toFixed(1)}</td><td class="n">${Number(pr.fixture).toFixed(1)}</td>` +
        pr.hidden.map(hd => `<td class="n">${hd[1] == null ? '<span class="sub">not run</span>' : Number(hd[1]).toFixed(1)}</td>`).join("") +
        `<td class="n">${Number(pr.floor).toFixed(2)}</td><td class="n"><b>${Number(pr.total).toFixed(2)}</b></td><td class="n">${r.prediction ? esc(fmtRange(r.prediction.total, 2)) : "--"}</td></tr>`;
    }).join("");
})();

// 5. Judged runs table (newest first, linking to run detail)
(function () {
  const head = "<tr><th>Run</th><th>Submitted</th><th>Policy</th><th class=\"n\">Total</th><th class=\"n\">Tray</th><th class=\"n\">Fixture</th><th class=\"n\">Hidden 1-4</th><th class=\"n\">Load, memory, act p50</th></tr>";
  const body = D.ours.slice().reverse().map(r => {
    const p = r.public_task_scores || {}, hd = r.hidden_task_scores || {}, res = r.resources || {};
    const href = "index.html#run=" + encodeURIComponent("judged-" + r.id);
    return `<tr>
      <td><a href="${esc(href)}"><b>#${esc(r.id)}</b></a></td>
      <td class="num">${esc((r.created_at || "").slice(11, 16))}</td>
      <td><span class="mono">${esc((r.repo_url || "").split("github.com/").pop())}@${esc((r.resolved_commit_sha || "").slice(0, 7))}</span></td>
      <td class="n"><b>${r.score_total == null ? esc(r.state) : Number(r.score_total).toFixed(2)}</b></td>
      <td class="n">${esc(p.bolt_to_tray ?? "--")}</td>
      <td class="n">${esc(p.bolt_and_nut_to_fixture ?? "--")}</td>
      <td class="n">${["1", "2", "3", "4"].map(k => esc(hd[k] ?? "--")).join(" / ")}</td>
      <td class="n">${res.load_seconds ? Math.max(...res.load_seconds.map(Number)).toFixed(0) + " s, " + esc(res.memory_peak_gib) + " GiB, " + esc((res.act_ms || {}).p50) + " ms" : "--"}</td>
    </tr>`;
  }).join("");
  document.getElementById("judged").innerHTML = head + (body || '<tr><td colspan="8" class="sub">No judged runs yet.</td></tr>');
})();

// 6. Capability matrix (task family x run)
(function () {
  const fams = D.families.filter(f => D.runs.some(r => r.cells[f]));
  const shade = frac => `rgba(51,140,237,${(0.12 + 0.78 * frac).toFixed(2)})`;
  const head = "<tr><th>Run</th><th>When</th>" + fams.map(f => `<th>${esc(f)}</th>`).join("") + "</tr>";
  const body = D.runs.map(r => {
    const href = "index.html#run=" + encodeURIComponent("practice-" + r.name);
    return `<tr>
      <td><a href="${esc(href)}"><b>${esc(r.name)}</b></a><div class="sub">${Number(r.ok)}/${Number(r.episodes)} ok, ${Number(r.stops)} stops${D.notes[r.name] ? "<br>" + esc(D.notes[r.name]) : ""}</div></td>
      <td class="num">${esc(r.when)}</td>` +
      fams.map(f => {
        const c = r.cells[f];
        return c
          ? `<td class="n"><span class="cell" style="background:${shade(Number(c.ok) / Number(c.n))}" title="median steps on successes: ${esc(c.steps ?? "n/a")}">${Number(c.ok)}/${Number(c.n)}</span><div class="sub">${Number(c.mean)} pts</div></td>`
          : '<td class="sub">not run</td>';
      }).join("") + "</tr>";
  }).join("");
  document.getElementById("matrix").innerHTML = head + (body || '<tr><td colspan="3" class="sub">No practice runs recorded yet.</td></tr>');
})();

// 7. Reported by teammates
(function () {
  const head = "<tr><th>Policy</th><th>Result</th><th>Conditions</th><th>Reported by</th></tr>";
  const body = D.reported.map(r =>
    `<tr><td>${esc(r.policy)}</td><td>${esc(r.result)}</td><td class="sub">${esc(r.conditions)}</td><td class="sub">${esc(r.by)}</td></tr>`
  ).join("");
  document.getElementById("reported").innerHTML = head + (body || '<tr><td colspan="4" class="sub">No external reports logged.</td></tr>');
})();

// Tab switching between Leaderboard and Capabilities via hash
function syncTab() {
  const isCap = location.hash === "#capabilities";
  document.getElementById("view-leaderboard").classList.toggle("hidden", isCap);
  document.getElementById("view-capabilities").classList.toggle("hidden", !isCap);
  document.getElementById("tab-leaderboard").classList.toggle("on", !isCap);
  document.getElementById("tab-capabilities").classList.toggle("on", isCap);
  const navLb = document.querySelector('.topnav a[data-nav="leaderboard"]');
  const navCap = document.querySelector('.topnav a[data-nav="capabilities"]');
  if (navLb) navLb.classList.toggle("on", !isCap);
  if (navCap) navCap.classList.toggle("on", isCap);
  document.title = isCap ? "robot go brrrr: capabilities" : "robot go brrrr: leaderboard";
}
window.addEventListener("hashchange", syncTab);
syncTab();
</script></body></html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--runs", default="runs")
    parser.add_argument("--out", default="runs/gallery/benchmark.html")
    parser.add_argument("--notes", default="", help="JSON: {'runs': {run name: note}, 'reported': [{policy, result, conditions, by}]}")
    args = parser.parse_args()
    runs = Path(args.runs).resolve()
    notes = json.loads(Path(args.notes).read_text(encoding="utf-8")) if args.notes else {}
    snapshots = load_snapshots(runs / "leaderboard.jsonl")
    ours = (snapshots[-1].get("ours") if snapshots else None) or []
    best = best_judged(ours)
    loaded = load_runs(runs)
    groups = commit_predictions(loaded, best)
    practice = [
        {
            **{key: value for key, value in run.items() if key != "seed_points"},
            "prediction": predict_judged({task: list(by_seed.values()) for task, by_seed in run["seed_points"].items()}, best),
        }
        for run in loaded
    ]
    with_rows = [s for s in snapshots if s.get("rows")]
    board_rows = with_rows[-1]["rows"] if with_rows else []
    data = {
        "team": TEAM,
        "snapshots": [{"at": s["at"], "rows": s["rows"]} for s in snapshots if s.get("rows")][-200:],
        "ours": sorted(ours, key=lambda r: r.get("id") or 0),
        "runs": practice,
        "best": best,
        "teams": len(board_rows),
        "predictions": [{**group, "rank": rank_at(group["prediction"]["total"]["median"], board_rows)} for group in groups],
        "calibration": calibration(ours, groups),
        "families": [label for label, _ in FAMILIES],
        "notes": notes.get("runs", {}),
        "reported": notes.get("reported", []),
    }
    for run in data["ours"]:
        run.pop("rescore", None)
    if any(not math.isfinite(r["score"]) for s in data["snapshots"] for r in s["rows"] if isinstance(r.get("score"), (int, float))):
        raise SystemExit("a leaderboard score is not a finite number")
    built_label = time.strftime("%d %b %H:%M")
    subtitle = (
        f'<span>Built {html.escape(built_label)} · Leaderboard from event dashboard; practice results from the organisers\' engine. Team only.</span>'
        f'<span>{len(data["ours"])} judged · {len(data["runs"])} practice</span>'
    )
    page = (
        PAGE_HTML
        .replace("__BASE_CSS__", BASE_CSS)
        .replace("__PAGE_CSS__", PAGE_CSS)
        .replace("__HEADER__", header_html("leaderboard", subtitle))
        .replace("__DATA__", json.dumps(sanitize_json(data), allow_nan=False).replace("</", "<\\/"))
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"{len(data['snapshots'])} snapshots, {len(data['ours'])} judged runs, {len(data['runs'])} practice runs -> {out}")


if __name__ == "__main__":
    main()
