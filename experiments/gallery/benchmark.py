"""Build the team benchmark page: leaderboard, how scoring works, our judged runs, and what each run can do.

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
import re
import time
from collections import defaultdict
from pathlib import Path

TEAM = "robot go brrrr"
FAMILIES = (  # (label, pattern on the task id), in the order shown
    ("Tray: lying bolt, washer (public)", r"^bolt_to_tray$"),
    ("Fixture: bolt + nut (public)", r"^bolt_and_nut_to_fixture$"),
    ("Bolt to tray, by size and pose", r"^tray_(16|24|30)_"),
    ("Nut or washer to tray", r"^tray_(n|w)"),
    ("Bolt into its hole", r"^bore_"),
    ("Nut into its pocket", r"^pocket_"),
    ("Bolt + nut pairs", r"^pair_"),
    ("Washer over hole, then bolt", r"^stack_"),
    ("Washer onto standing bolt", r"^ring_"),
    ("Bolt upright in tray", r"^stand_"),
)


def load_snapshots(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def family_of(task: str) -> str | None:
    for label, pattern in FAMILIES:
        if re.search(pattern, task):
            return label
    return None


HIDDEN_PROXIES = (("washer, then bolt through it", r"^stack_"), ("washer onto standing bolt", r"^ring_"),
                  ("bolt upright in tray", r"^stand_"), ("other sizes: bolt + nut", r"^pair_"))


def project(points: dict[str, list[float]]) -> dict | None:
    """The contest total this run would get if the four hidden tasks were our four practice stand-ins.

    Uses the organisers' own formula: a task is the mean of its repetitions, and
    total = (public 1 + public 2 + 1.5 x (hidden 1..4)) / 8. The hidden tasks are unknown, so the
    stand-ins are the four goal shapes the engine supports beyond the public tasks; a family that was
    not run counts as missing, and the projection is only given when both public tasks were run."""
    def mean(pattern: str) -> float | None:
        tasks = [sum(v) / len(v) for task, v in points.items() if re.search(pattern, task) and v]
        return sum(tasks) / len(tasks) if tasks else None

    tray, fixture = mean(r"^bolt_to_tray$"), mean(r"^bolt_and_nut_to_fixture$")
    if tray is None or fixture is None:
        return None
    hidden = [(label, mean(pattern)) for label, pattern in HIDDEN_PROXIES]
    known = [value or 0.0 for _, value in hidden]
    return {"tray": round(tray, 1), "fixture": round(fixture, 1), "hidden": [[label, None if value is None else round(value, 1)] for label, value in hidden],
            "complete": all(value is not None for _, value in hidden), "floor": round((tray + fixture) / 8, 2),
            "total": round((tray + fixture + 1.5 * sum(known)) / 8, 2)}


def load_runs(runs: Path) -> list[dict]:
    """Per run: success and mean score per task family, steps and timing."""
    out = []
    for folder in sorted((p for p in runs.iterdir() if p.is_dir() and not p.is_symlink() and (p / "results.jsonl").is_file()),
                         key=lambda p: -(p / "results.jsonl").stat().st_mtime):
        rows = {}
        for line in (folder / "results.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and isinstance(row.get("task"), str):
                rows[(row["task"], row.get("seed"))] = row
        if not rows:
            continue
        cells: dict[str, dict] = defaultdict(lambda: {"n": 0, "ok": 0, "score": 0.0, "stops": 0, "steps": []})
        points: dict[str, list[float]] = defaultdict(list)      # the engine's points per episode, partial credit included
        for (task, _), row in rows.items():
            label = family_of(task)
            if label is None:
                continue
            points[task].append(float(row.get("score") or 0))
            cell = cells[label]
            cell["n"] += 1
            cell["ok"] += bool(row.get("success"))
            cell["score"] += float(row.get("score") or 0) if row.get("success") else 0.0
            cell["stops"] += bool(row.get("protective_stop"))
            if row.get("success") and isinstance(row.get("steps"), int):
                cell["steps"].append(row["steps"])
        if not cells:
            continue
        total = sum(c["n"] for c in cells.values())
        out.append({
            "projection": project(points),
            "name": folder.name, "when": time.strftime("%d %b %H:%M", time.localtime((folder / "results.jsonl").stat().st_mtime)),
            "episodes": total, "ok": sum(c["ok"] for c in cells.values()), "stops": sum(c["stops"] for c in cells.values()),
            "cells": {label: {"n": c["n"], "ok": c["ok"], "mean": round(c["score"] / c["n"], 1),
                              "steps": sorted(c["steps"])[len(c["steps"]) // 2] if c["steps"] else None} for label, c in cells.items()},
        })
    return out


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>robot go brrrr: benchmark</title>
<style>
:root { color-scheme: dark; --bg:#101418; --card:#1a2028; --line:#2c3642; --text:#efefef; --dim:#9c9c9c;
  --s1:#338ced; --s2:#e76624; --s3:#00a888; --good:#0aac23; --bad:#dc3c3d; --warn:#fbb315; --grid:#27303a; }
* { box-sizing:border-box; } body { margin:0; font:14px/1.5 -apple-system, "Segoe UI", Roboto, sans-serif; background:var(--bg); color:var(--text); }
header { padding:14px 18px; border-bottom:1px solid var(--line); } h1 { font-size:17px; margin:0 0 4px; }
nav a { color:var(--text); margin-right:14px; text-decoration:none; border-bottom:2px solid transparent; padding-bottom:2px; } nav a.on { border-color:var(--s1); }
.sub { color:var(--dim); font-size:12px; } main { padding:16px 18px 70px; max-width:1180px; }
h2 { font-size:15px; margin:26px 0 4px; } p { margin:4px 0 10px; max-width:820px; }
.tiles { display:grid; grid-template-columns:repeat(auto-fit, minmax(170px, 1fr)); gap:10px; margin-top:6px; }
.tile { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:10px 12px; }
.tile b { display:block; font-size:24px; font-variant-numeric:tabular-nums; } .tile span { color:var(--dim); font-size:12px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:12px; overflow-x:auto; }
svg { display:block; max-width:100%; height:auto; } svg text { fill:var(--text); font:12px -apple-system, "Segoe UI", Roboto, sans-serif; } svg .dim { fill:var(--dim); }
.legend { display:flex; gap:16px; flex-wrap:wrap; font-size:12px; color:var(--dim); margin:6px 0 2px; } .legend i { display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:5px; vertical-align:-1px; }
table { border-collapse:collapse; width:100%; font-size:13px; } th, td { text-align:left; padding:6px 9px; border-bottom:1px solid var(--line); vertical-align:top; }
th { color:var(--dim); font-weight:500; } td.n { font-variant-numeric:tabular-nums; white-space:nowrap; }
.cell { display:inline-block; min-width:54px; padding:1px 6px; border-radius:4px; font-variant-numeric:tabular-nums; }
.tag { display:inline-block; padding:0 6px; border-radius:4px; font-size:12px; border:1px solid var(--line); color:var(--dim); }
#tip { position:fixed; pointer-events:none; background:#000; border:1px solid var(--line); border-radius:6px; padding:5px 8px; font-size:12px; display:none; z-index:9; max-width:280px; }
</style></head><body>
<header><h1>robot go brrrr: benchmark</h1>
<nav><a href="index.html">Run gallery</a><a class="on" href="benchmark.html">Benchmark</a><a href="runs.html">Live runs</a></nav>
<div class="sub">Built __BUILT__. Leaderboard and our runs are read from the event dashboard; practice results come from our own runs on the organisers' engine. Team only.</div></header>
<main>
<div class="tiles" id="tiles"></div>

<h2>Leaderboard</h2>
<p class="sub" id="boardnote"></p>
<div class="card"><div id="board"></div></div>

<h2>Our score against the top 3 over time</h2>
<p class="sub">Top 3 at the cutoff go to the real arm. One point per snapshot (every 5 minutes).</p>
<div class="card"><div class="legend"><span><i style="background:var(--s2)"></i>robot go brrrr</span><span><i style="background:var(--s1)"></i>3rd place (the bar to clear)</span><span><i style="background:var(--s3)"></i>1st place</span></div><div id="trend"></div></div>

<h2>How a repetition is scored</h2>
<p>Finished: 70 + precision x (5 + 10 x log2(1200 / steps)). Not finished: under 15, about 15 per placement made divided by the number of placements. A task is the mean of its 4 repetitions. Total = (public 1 + public 2 + 1.5 x four hidden tasks) / 8, so one perfect public task is worth about 13 points of the total and one hidden task about 20.</p>
<div class="card"><div class="legend"><span><i style="background:var(--s1)"></i>100% precision</span><span><i style="background:var(--s2)"></i>50% precision</span><span><i style="background:var(--s3)"></i>0% precision</span><span><i style="background:var(--text);border-radius:50%"></i>our judged repetitions</span></div><div id="curve"></div></div>

<h2>Our judged runs</h2>
<div class="card"><table id="judged"></table></div>

<h2>Projected contest score for each practice run</h2>
<p>The points are the engine's own (the same scorer the judges use, checked: 267 steps at full precision gives 96.7 by the formula and by the engine). The total uses the organisers' weighting, with four practice task families standing in for the four hidden tasks, which nobody outside the organisers knows. Treat it as a way to compare our own versions, not as a forecast of the leaderboard. Judged starts also vary more than practice starts.</p>
<div class="card"><div id="proj"></div><table id="projtable" style="margin-top:8px"></table></div>

<h2>Practice benchmark: what each run can do</h2>
<p class="sub">Each cell: successes / episodes, and mean points counting failures as 0. Task families cover every goal shape the engine's task format can express; the hidden tasks are four of these shapes. Rows are our own runs, newest first.</p>
<div class="card"><table id="matrix"></table></div>

<h2>Reported by teammates' agents</h2>
<p class="sub">Not measured by this page: numbers posted on the team bus, with who reported them.</p>
<div class="card"><table id="reported"></table></div>
</main><div id="tip"></div>
<script>
const D = __DATA__;
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const tip = document.getElementById("tip");
function hover(el, text) { el.addEventListener("mousemove", e => { tip.style.display = "block"; tip.innerHTML = text; tip.style.left = Math.min(e.clientX + 12, innerWidth - 290) + "px"; tip.style.top = (e.clientY + 12) + "px"; }); el.addEventListener("mouseleave", () => tip.style.display = "none"); }
const NS = "http://www.w3.org/2000/svg";
function svg(w, h) { const s = document.createElementNS(NS, "svg"); s.setAttribute("viewBox", `0 0 ${w} ${h}`); s.setAttribute("width", w); return s; }
function add(parent, tag, attrs, text) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text !== undefined) e.textContent = text; parent.append(e); return e; }
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();

// tiles
const last = D.snapshots[D.snapshots.length - 1];
const rows = last ? last.rows : [];
const us = rows.find(r => r.team === D.team);
const third = rows.filter(r => r.rank <= 3).sort((a, b) => a.score - b.score)[0];
const tiles = [[us ? "#" + us.rank : "n/a", "our rank of " + rows.length], [us ? us.score.toFixed(2) : "n/a", "our best score"],
  [third && us ? (third.score - us.score).toFixed(1) : "n/a", "points to 3rd place"], [D.ours.length, "judged runs submitted"]];
document.getElementById("tiles").innerHTML = tiles.map(t => `<div class="tile"><b>${esc(t[0])}</b><span>${esc(t[1])}</span></div>`).join("");
document.getElementById("boardnote").textContent = last ? "Snapshot " + new Date(last.at * 1000).toLocaleTimeString() + ". Scores from before the simulator update may change when re-scored." : "No snapshot yet.";

// leaderboard bars: one series, our team in the second colour and labelled
(function () {
  const w = 900, rowH = 24, left = 190, right = 70, h = rows.length * rowH + 28, max = Math.max(100, ...rows.map(r => r.score));
  const s = svg(w, h), x = v => left + (w - left - right) * v / max;
  for (const t of [0, 25, 50, 75, 100]) { add(s, "line", {x1: x(t), x2: x(t), y1: 4, y2: h - 22, stroke: css("--grid")}); add(s, "text", {x: x(t), y: h - 6, "text-anchor": "middle", class: "dim"}, t); }
  rows.forEach((r, i) => {
    const y = 6 + i * rowH, mine = r.team === D.team;
    add(s, "text", {x: left - 8, y: y + 13, "text-anchor": "end", "font-weight": mine ? 700 : 400}, "#" + r.rank + "  " + r.team.slice(0, 24));
    const bar = add(s, "rect", {x: left, y: y + 2, width: Math.max(1, x(r.score) - left), height: rowH - 8, rx: 4, fill: css(mine ? "--s2" : "--s1")});
    add(s, "text", {x: x(r.score) + 6, y: y + 13}, r.score.toFixed(2) + (mine ? "  (us)" : ""));
    hover(bar, `<b>${esc(r.team)}</b><br>rank ${Number(r.rank)}, score ${Number(r.score).toFixed(2)}`);
  });
  document.getElementById("board").append(s);
})();

// trend
(function () {
  const pts = D.snapshots.map(s => { const u = s.rows.find(r => r.team === D.team), t = s.rows.filter(r => r.rank <= 3).sort((a, b) => a.score - b.score)[0], f = s.rows[0]; return {at: s.at, us: u ? u.score : null, third: t ? t.score : null, first: f ? f.score : null}; });
  const box = document.getElementById("trend");
  if (pts.length < 2) { box.innerHTML = '<div class="sub">Needs at least two snapshots; check back in a few minutes.</div>'; return; }
  const w = 900, h = 250, L = 44, R = 110, T = 10, B = 28, t0 = pts[0].at, t1 = pts[pts.length - 1].at, s = svg(w, h);
  const x = t => L + (w - L - R) * (t - t0) / Math.max(1, t1 - t0), y = v => T + (h - T - B) * (1 - v / 100);
  for (const v of [0, 25, 50, 75, 100]) { add(s, "line", {x1: L, x2: w - R, y1: y(v), y2: y(v), stroke: css("--grid")}); add(s, "text", {x: L - 6, y: y(v) + 4, "text-anchor": "end", class: "dim"}, v); }
  for (const p of [pts[0], pts[pts.length - 1]]) add(s, "text", {x: x(p.at), y: h - 8, "text-anchor": "middle", class: "dim"}, new Date(p.at * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"}));
  for (const [key, colour, label] of [["first", "--s3", "1st"], ["third", "--s1", "3rd"], ["us", "--s2", "us"]]) {
    const line = pts.filter(p => p[key] != null);
    add(s, "polyline", {points: line.map(p => x(p.at) + "," + y(p[key])).join(" "), fill: "none", stroke: css(colour), "stroke-width": 2, "stroke-linejoin": "round"});
    const end = line[line.length - 1];
    if (end) { add(s, "circle", {cx: x(end.at), cy: y(end[key]), r: 4, fill: css(colour), stroke: css("--card"), "stroke-width": 2}); add(s, "text", {x: x(end.at) + 8, y: y(end[key]) + 4}, label + " " + end[key].toFixed(1)); }
    for (const p of line) { const dot = add(s, "circle", {cx: x(p.at), cy: y(p[key]), r: 9, fill: "transparent"}); hover(dot, `${esc(label)}: ${Number(p[key]).toFixed(2)}<br>${esc(new Date(p.at * 1000).toLocaleTimeString())}`); }
  }
  box.append(s);
})();

// scoring curve
(function () {
  const w = 900, h = 280, L = 44, R = 150, T = 10, B = 34, s = svg(w, h), lo = Math.log(60), hi = Math.log(1200);
  const x = steps => L + (w - L - R) * (Math.log(steps) - lo) / (hi - lo), y = v => T + (h - T - B) * (1 - (v - 60) / 60);
  const score = (steps, q) => 70 + q * (5 + 10 * Math.log2(1200 / steps));
  for (const v of [70, 80, 90, 100, 110]) { add(s, "line", {x1: L, x2: w - R, y1: y(v), y2: y(v), stroke: css("--grid")}); add(s, "text", {x: L - 6, y: y(v) + 4, "text-anchor": "end", class: "dim"}, v); }
  for (const t of [75, 150, 300, 600, 1200]) { add(s, "text", {x: x(t), y: h - 16, "text-anchor": "middle", class: "dim"}, t); }
  add(s, "text", {x: (L + w - R) / 2, y: h - 2, "text-anchor": "middle", class: "dim"}, "control steps used (20 per second), log scale");
  for (const [q, colour, label] of [[1, "--s1", "100%"], [0.5, "--s2", "50%"], [0, "--s3", "0%"]]) {
    const pts = []; for (let t = 60; t <= 1200; t += 10) pts.push(x(t) + "," + y(Math.min(120, score(t, q))));
    add(s, "polyline", {points: pts.join(" "), fill: "none", stroke: css(colour), "stroke-width": 2});
    add(s, "text", {x: x(1200) + 8, y: y(score(1200, 0.5)) + 4 + (0.5 - q) * 32}, label + " precision: " + score(1200, q).toFixed(0) + " at 60 s");
  }
  for (const run of D.ours) for (const rep of (run.public || [])) if (rep.success && rep.steps) {
    const dot = add(s, "circle", {cx: x(rep.steps), cy: y(rep.score), r: 5, fill: css("--text"), stroke: css("--card"), "stroke-width": 2});
    hover(dot, `run #${esc(run.id)}: ${esc(rep.task)} rep ${esc(rep.repetition)}<br>${Number(rep.steps)} steps, ${Number(rep.score)} points`);
  }
  document.getElementById("curve").append(s);
})();

// judged runs table
(function () {
  const head = "<tr><th>Run</th><th>Submitted</th><th>Policy</th><th>Total</th><th>Tray</th><th>Fixture</th><th>Hidden 1-4</th><th>Load, memory, per step</th></tr>";
  const body = D.ours.map(r => { const p = r.public_task_scores || {}, hd = r.hidden_task_scores || {}, res = r.resources || {};
    return `<tr><td class="n">#${esc(r.id)}</td><td class="n">${esc((r.created_at || "").slice(11, 16))}</td><td>${esc((r.repo_url || "").split("github.com/").pop())}@${esc((r.resolved_commit_sha || "").slice(0, 7))}</td>` +
      `<td class="n"><b>${r.score_total == null ? esc(r.state) : Number(r.score_total).toFixed(2)}</b></td><td class="n">${esc(p.bolt_to_tray ?? "")}</td><td class="n">${esc(p.bolt_and_nut_to_fixture ?? "")}</td>` +
      `<td class="n">${["1", "2", "3", "4"].map(k => esc(hd[k] ?? "")).join(" / ")}</td><td class="n">${res.load_seconds ? Math.max(...res.load_seconds.map(Number)).toFixed(0) + " s, " + esc(res.memory_peak_gib) + " GiB, " + esc((res.act_ms || {}).p50) + " ms" : ""}</td></tr>`; }).join("");
  document.getElementById("judged").innerHTML = head + (body || '<tr><td colspan="8" class="sub">None yet.</td></tr>');
})();

// projected totals: one series (magnitude), our best judged score as a reference line
(function () {
  const rs = D.runs.filter(r => r.projection), box = document.getElementById("proj");
  if (!rs.length) { box.innerHTML = '<div class="sub">No practice run has played both public tasks yet.</div>'; return; }
  const w = 900, rowH = 26, left = 250, right = 80, h = rs.length * rowH + 30, s = svg(w, h), x = v => left + (w - left - right) * v / 100;
  for (const t of [0, 25, 50, 75, 100]) { add(s, "line", {x1: x(t), x2: x(t), y1: 4, y2: h - 24, stroke: css("--grid")}); add(s, "text", {x: x(t), y: h - 8, "text-anchor": "middle", class: "dim"}, t); }
  const best = Math.max(0, ...D.ours.map(o => Number(o.score_total) || 0));
  add(s, "line", {x1: x(best), x2: x(best), y1: 2, y2: h - 24, stroke: css("--s2"), "stroke-width": 2, "stroke-dasharray": "4 3"});
  add(s, "text", {x: x(best) + 5, y: h - 26, class: "dim"}, "our best judged: " + best.toFixed(2));
  rs.forEach((r, i) => { const y = 6 + i * rowH, pr = r.projection;
    add(s, "text", {x: left - 8, y: y + 13, "text-anchor": "end"}, r.name.slice(0, 34));
    const bar = add(s, "rect", {x: left, y: y + 2, width: Math.max(1, x(pr.total) - left), height: rowH - 9, rx: 4, fill: css("--s1")});
    add(s, "text", {x: x(pr.total) + 6, y: y + 13}, pr.total.toFixed(1) + (pr.complete ? "" : " (some families not run)"));
    hover(bar, `<b>${esc(r.name)}</b><br>tray ${pr.tray}, fixture ${pr.fixture}<br>` + pr.hidden.map(hd => esc(hd[0]) + ": " + (hd[1] == null ? "not run" : hd[1])).join("<br>") + `<br>public tasks alone: ${pr.floor}`); });
  box.append(s);
  document.getElementById("projtable").innerHTML = "<tr><th>Run</th><th>Tray</th><th>Fixture</th>" + rs[0].projection.hidden.map(hd => `<th>${esc(hd[0])}</th>`).join("") + "<th>Public only</th><th>Projected total</th></tr>" +
    rs.map(r => { const pr = r.projection; return `<tr><td>${esc(r.name)}</td><td class="n">${pr.tray}</td><td class="n">${pr.fixture}</td>` + pr.hidden.map(hd => `<td class="n">${hd[1] == null ? "not run" : hd[1]}</td>`).join("") + `<td class="n">${pr.floor}</td><td class="n"><b>${pr.total}</b></td></tr>`; }).join("");
})();

// capability matrix: sequential single hue, value printed in every cell
(function () {
  const fams = D.families.filter(f => D.runs.some(r => r.cells[f]));
  const shade = frac => `rgba(51,140,237,${(0.12 + 0.78 * frac).toFixed(2)})`;
  const head = "<tr><th>Run</th><th>When</th>" + fams.map(f => `<th>${esc(f)}</th>`).join("") + "</tr>";
  const body = D.runs.map(r => `<tr><td>${esc(r.name)}<div class="sub">${Number(r.ok)}/${Number(r.episodes)} overall, ${Number(r.stops)} protective stops${D.notes[r.name] ? "<br>" + esc(D.notes[r.name]) : ""}</div></td><td class="n">${esc(r.when)}</td>` +
    fams.map(f => { const c = r.cells[f]; return c ? `<td class="n"><span class="cell" style="background:${shade(Number(c.ok) / Number(c.n))}" title="median steps on successes: ${esc(c.steps ?? "n/a")}">${Number(c.ok)}/${Number(c.n)}</span><div class="sub">${Number(c.mean)} pts</div></td>` : '<td class="sub">not run</td>'; }).join("") + "</tr>").join("");
  document.getElementById("matrix").innerHTML = head + (body || '<tr><td class="sub">No runs yet.</td></tr>');
})();

// reported by others
document.getElementById("reported").innerHTML = "<tr><th>Policy</th><th>Result</th><th>Conditions</th><th>Reported by</th></tr>" +
  D.reported.map(r => `<tr><td>${esc(r.policy)}</td><td>${esc(r.result)}</td><td class="sub">${esc(r.conditions)}</td><td class="sub">${esc(r.by)}</td></tr>`).join("");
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
    data = {"team": TEAM, "snapshots": [{"at": s["at"], "rows": s["rows"]} for s in snapshots if s.get("rows")][-200:],
            "ours": sorted(ours, key=lambda r: r.get("id") or 0), "runs": load_runs(runs), "families": [label for label, _ in FAMILIES],
            "notes": notes.get("runs", {}), "reported": notes.get("reported", [])}
    for run in data["ours"]:
        run.pop("rescore", None)
    if any(not math.isfinite(r["score"]) for s in data["snapshots"] for r in s["rows"] if isinstance(r.get("score"), (int, float))):
        raise SystemExit("a leaderboard score is not a finite number")
    page = PAGE.replace("__DATA__", json.dumps(data).replace("</", "<\\/")).replace("__BUILT__", html.escape(time.strftime("%d %b %H:%M")))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"{len(data['snapshots'])} snapshots, {len(data['ours'])} judged runs, {len(data['runs'])} practice runs -> {out}")


if __name__ == "__main__":
    main()
