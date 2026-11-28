"""Shared visual tokens, top navigation, and contest scoring helpers for the team gallery pages.

Standard library only. Imported at build/collect time by build.py, benchmark.py, and status.py so all
generated pages share one coherent dark theme, navigation bar, and projection formula.
"""

from __future__ import annotations

import datetime
import html
import math
import re

TEAM = "robot go brrrr"

FAMILIES: tuple[tuple[str, str], ...] = (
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

HIDDEN_PROXIES: tuple[tuple[str, str], ...] = (
    ("washer, then bolt through it", r"^stack_"),
    ("washer onto standing bolt", r"^ring_"),
    ("bolt upright in tray", r"^stand_"),
    ("other sizes: bolt + nut", r"^pair_"),
)

HIDDEN_PROXY_META: tuple[tuple[str, str, str], ...] = (
    ("Stack", "washer, then bolt through it", r"^stack_"),
    ("Ring", "washer onto standing bolt", r"^ring_"),
    ("Stand", "bolt upright in tray", r"^stand_"),
    ("Pair", "other sizes: bolt + nut", r"^pair_"),
)


def finite_float(value: object) -> float | None:
    """Return a finite float for a numeric value, or None."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def parse_iso_epoch(text: object) -> float | None:
    """Parse an ISO-8601 UTC timestamp string into Unix epoch seconds, or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    cleaned = text.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        parsed = datetime.datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed.timestamp()


def family_of(task: str) -> str | None:
    """Return the capability family label matching a task id, or None."""
    for label, pattern in FAMILIES:
        if re.search(pattern, task):
            return label
    return None


def mean_for_pattern(points: dict[str, list[float]], pattern: str) -> float | None:
    """Mean of per-task mean scores for all task ids matching a regex pattern."""
    tasks = [sum(vals) / len(vals) for task, vals in points.items() if re.search(pattern, task) and vals]
    return sum(tasks) / len(tasks) if tasks else None


def project(points: dict[str, list[float]]) -> dict | None:
    """The contest total this run would get if the four hidden tasks were our four practice stand-ins.

    Uses the organisers' own formula: a task is the mean of its repetitions, and
    total = (public 1 + public 2 + 1.5 x (hidden 1..4)) / 8. The hidden tasks are unknown, so the
    stand-ins are the four goal shapes the engine supports beyond the public tasks; a family that was
    not run counts as missing, and the projection is only given when both public tasks were run.
    """
    tray = mean_for_pattern(points, r"^bolt_to_tray$")
    fixture = mean_for_pattern(points, r"^bolt_and_nut_to_fixture$")
    if tray is None or fixture is None:
        return None
    hidden = [(label, mean_for_pattern(points, pattern)) for label, pattern in HIDDEN_PROXIES]
    known = [value or 0.0 for _, value in hidden]
    return {
        "tray": round(tray, 1),
        "fixture": round(fixture, 1),
        "hidden": [[label, None if value is None else round(value, 1)] for label, value in hidden],
        "complete": all(value is not None for _, value in hidden),
        "floor": round((tray + fixture) / 8, 2),
        "total": round((tray + fixture + 1.5 * sum(known)) / 8, 2),
    }


def task_scores(rows: list[dict]) -> dict:
    """Aggregate public task scores, four hidden stand-in scores, and projection from result rows."""
    dedup: dict[tuple[str, object], dict] = {}
    for row in rows:
        task = row.get("task")
        if isinstance(task, str):
            dedup[(task, row.get("seed"))] = row
    points: dict[str, list[float]] = {}
    stats: dict[str, list[int]] = {}
    for (task, _), row in dedup.items():
        score = finite_float(row.get("score")) or 0.0
        points.setdefault(task, []).append(score)
        bucket = stats.setdefault(task, [0, 0])
        bucket[0] += 1 if row.get("success") else 0
        bucket[1] += 1

    def group_info(pattern: str) -> dict:
        mean = mean_for_pattern(points, pattern)
        matched = [stats[t] for t in stats if re.search(pattern, t)]
        wins = sum(m[0] for m in matched)
        total = sum(m[1] for m in matched)
        return {"score": None if mean is None else round(mean, 1), "ok": wins, "n": total}

    tray = group_info(r"^bolt_to_tray$")
    fixture = group_info(r"^bolt_and_nut_to_fixture$")
    hidden = [
        {"short": short, "label": label, **group_info(pattern)}
        for short, label, pattern in HIDDEN_PROXY_META
    ]
    return {
        "tray": tray,
        "fixture": fixture,
        "hidden": hidden,
        "projection": project(points),
    }


def header_html(active: str, subtitle_html: str) -> str:
    """Render the shared sticky top header and 4-tab navigation bar."""
    tabs = (
        ("runs", "Policy runs", "index.html"),
        ("leaderboard", "Leaderboard", "benchmark.html"),
        ("capabilities", "Capabilities", "benchmark.html#capabilities"),
        ("system", "System", "runs.html"),
    )
    links = "".join(
        f'<a data-nav="{key}" class="{"on" if key == active else ""}" href="{href}">{html.escape(label)}</a>'
        for key, label, href in tabs
    )
    return (
        '<header class="topbar"><div class="topbar-inner">'
        '<div class="brand-row">'
        '<div class="brand"><a href="index.html">robot go brrrr</a>'
        '<span class="brand-tag">team dashboard</span></div>'
        f'<nav class="topnav" aria-label="Primary">{links}</nav>'
        "</div>"
        f'<div class="subbar">{subtitle_html}</div>'
        "</div></header>"
    )


BASE_CSS = r"""
:root {
  color-scheme: dark;
  --bg: #101418;
  --card: #1a2028;
  --card-hi: #212934;
  --line: #2c3642;
  --grid: #27303a;
  --text: #efefef;
  --dim: #9c9c9c;
  --s1: #338ced;
  --s2: #e76624;
  --s3: #00a888;
  --good: #0aac23;
  --bad: #dc3c3d;
  --warn: #fbb315;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); }
body { font: 14px/1.5 -apple-system, "Segoe UI", Roboto, sans-serif; min-height: 100vh; }
a { color: var(--s1); text-decoration: none; }
a:hover { text-decoration: underline; }
code, .mono { font-family: var(--mono); font-size: 12px; }
.num { font-variant-numeric: tabular-nums; }
.sub { color: var(--dim); font-size: 12px; }
.hidden { display: none !important; }

/* Shared header & nav */
.topbar {
  position: sticky; top: 0; z-index: 20;
  background: rgba(16, 20, 24, 0.96);
  border-bottom: 1px solid var(--line);
}
.topbar-inner { max-width: 1200px; margin: 0 auto; padding: 12px 18px 10px; }
.brand-row {
  display: flex; align-items: center; justify-content: space-between;
  gap: 16px; flex-wrap: wrap;
}
.brand { display: flex; align-items: center; gap: 10px; }
.brand a { color: var(--text); font-size: 16px; font-weight: 700; letter-spacing: -0.01em; text-decoration: none; }
.brand-tag {
  font-size: 11px; color: var(--dim); border: 1px solid var(--line);
  border-radius: 999px; padding: 1px 8px;
}
.topnav { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.topnav a {
  color: var(--dim); padding: 5px 11px; border-radius: 6px;
  font-size: 13px; font-weight: 500; text-decoration: none;
  border: 1px solid transparent;
}
.topnav a:hover { color: var(--text); background: var(--card); text-decoration: none; }
.topnav a.on {
  color: var(--text); background: var(--card);
  border-color: var(--line); box-shadow: inset 0 -2px 0 var(--s1);
}
.subbar {
  margin-top: 6px; display: flex; align-items: center;
  justify-content: space-between; gap: 12px; flex-wrap: wrap;
  color: var(--dim); font-size: 12px;
}
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; vertical-align: -1px; background: var(--dim); }
.dot.good { background: var(--good); }
.dot.warn { background: var(--warn); }
.dot.bad { background: var(--bad); }
.dot.live { background: var(--s1); }

/* Layout */
main { max-width: 1200px; margin: 0 auto; padding: 18px 18px 72px; }
h2 { font-size: 15px; font-weight: 600; margin: 24px 0 8px; }
h3 { font-size: 14px; font-weight: 600; margin: 0 0 6px; }
p { margin: 4px 0 10px; max-width: 820px; }

/* Banner */
.banner {
  background: var(--card); border: 1px solid var(--line); border-left: 3px solid var(--warn);
  border-radius: 8px; padding: 10px 14px; margin-bottom: 14px; font-size: 13px;
}
.banner.bad { border-left-color: var(--bad); }
.banner.info { border-left-color: var(--s1); }

/* KPI Tiles */
.tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 16px; }
.tile {
  background: var(--card); border: 1px solid var(--line);
  border-radius: 8px; padding: 12px 14px;
}
.tile .k { color: var(--dim); font-size: 12px; display: block; }
.tile .v { font-size: 24px; font-weight: 700; display: block; margin-top: 2px; font-variant-numeric: tabular-nums; line-height: 1.2; }
.tile .s { color: var(--dim); font-size: 12px; display: block; margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

/* Cards & controls */
.card {
  background: var(--card); border: 1px solid var(--line);
  border-radius: 8px; padding: 14px;
}
.table-wrap { overflow-x: auto; }
button, select, input[type="search"] {
  background: var(--card); color: var(--text); border: 1px solid var(--line);
  border-radius: 6px; padding: 6px 10px; font: inherit; font-size: 13px;
}
button { cursor: pointer; }
button:hover { background: var(--card-hi); }
button.on { border-color: var(--s1); color: var(--text); background: rgba(51, 140, 237, 0.14); }
button.primary { border-color: var(--s1); background: rgba(51, 140, 237, 0.18); color: var(--text); font-weight: 500; }
button.primary:hover { background: rgba(51, 140, 237, 0.28); }
.toolbar {
  display: flex; align-items: center; justify-content: space-between;
  gap: 10px; flex-wrap: wrap; margin-bottom: 12px;
}
.btn-group { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }

/* Badges & pills */
.badge {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600;
  border: 1px solid var(--line); white-space: nowrap;
}
.badge-judged { background: rgba(231, 102, 36, 0.16); color: #f6a072; border-color: rgba(231, 102, 36, 0.45); }
.badge-modal { background: rgba(51, 140, 237, 0.15); color: #8ec1f7; border-color: rgba(51, 140, 237, 0.42); }
.badge-local { background: rgba(0, 168, 136, 0.15); color: #67d9c2; border-color: rgba(0, 168, 136, 0.42); }

.state-pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 600;
  text-transform: capitalize; white-space: nowrap;
}
.st-scored { background: rgba(10, 172, 35, 0.18); color: #6ae27c; }
.st-running { background: rgba(51, 140, 237, 0.22); color: #8ec1f7; }
.st-stalled { background: rgba(251, 179, 21, 0.2); color: #ffd166; }
.st-failed { background: rgba(220, 60, 61, 0.2); color: #f48788; }
.st-neutral { background: #27303a; color: var(--dim); }

/* Progress bar */
.prog-wrap { margin-top: 8px; }
.prog-bar { height: 7px; background: var(--grid); border-radius: 999px; overflow: hidden; }
.prog-bar i { display: block; height: 100%; background: var(--s1); border-radius: 999px; transition: width 0.3s ease; }
.prog-bar.stalled i { background: var(--warn); }
.prog-text { margin-top: 4px; font-size: 12px; color: var(--text); font-variant-numeric: tabular-nums; }

/* Task score chips */
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.chip {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 7px; border-radius: 5px; font-size: 11px;
  background: var(--bg); border: 1px solid var(--line);
  font-variant-numeric: tabular-nums;
}
.chip .cl { color: var(--dim); }
.chip .cv { font-weight: 600; color: var(--text); }
.chip.good { border-color: rgba(10, 172, 35, 0.5); }
.chip.good .cv { color: #6ae27c; }
.chip.mid { border-color: rgba(251, 179, 21, 0.45); }
.chip.mid .cv { color: #ffd166; }
.chip.miss .cv { color: var(--dim); }

/* Tables */
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { color: var(--dim); font-weight: 500; font-size: 12px; white-space: nowrap; }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
tr:last-child td { border-bottom: none; }

/* Result pill */
.res-ok { display: inline-block; padding: 1px 7px; border-radius: 4px; font-size: 11px; font-weight: 600; background: rgba(10, 172, 35, 0.18); color: #6ae27c; }
.res-miss { display: inline-block; padding: 1px 7px; border-radius: 4px; font-size: 11px; font-weight: 600; background: rgba(220, 60, 61, 0.18); color: #f48788; }
.res-stop { display: inline-block; padding: 1px 7px; border-radius: 4px; font-size: 11px; font-weight: 600; background: rgba(251, 179, 21, 0.2); color: #ffd166; }

/* SVG charts & tooltip */
svg { display: block; max-width: 100%; height: auto; }
svg text { fill: var(--text); font: 12px -apple-system, "Segoe UI", Roboto, sans-serif; }
svg .dim { fill: var(--dim); }
.legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: 12px; color: var(--dim); margin: 2px 0 8px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
#tip {
  position: fixed; pointer-events: none; background: #0b0e12;
  border: 1px solid var(--line); border-radius: 6px; padding: 6px 9px;
  font-size: 12px; display: none; z-index: 50; max-width: 300px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.5);
}

/* Empty state */
.empty {
  background: var(--card); border: 1px dashed var(--line);
  border-radius: 8px; padding: 28px 18px; text-align: center; color: var(--dim);
}

@media (max-width: 640px) {
  .topbar-inner { padding: 10px 12px 8px; }
  main { padding: 12px 12px 56px; }
  .tiles { grid-template-columns: 1fr; }
  .brand-row { flex-direction: column; align-items: flex-start; gap: 8px; }
  .toolbar { flex-direction: column; align-items: stretch; }
}
"""
