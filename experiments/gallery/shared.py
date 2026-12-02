"""Shared visual tokens, top navigation, and contest scoring helpers for the team gallery pages.

Standard library only. Imported at build/collect time by build.py, benchmark.py, and status.py so all
generated pages share one coherent dark theme, navigation bar, and projection formula.
"""

from __future__ import annotations

import datetime
import html
import math
import random
import re
from collections import Counter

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
    """Render the shared sticky top header and 5-tab navigation bar."""
    tabs = (
        ("runs", "Policy runs", "index.html"),
        ("submit", "Submit", "submit.html"),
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


# Judged-run prediction: what a 4-repetition judged run would score, from a practice run's episodes

PREDICT_DRAWS = 20_000
PREDICT_SEED = 20261128
PREDICT_REPS = 4                 # the contest scores each task as the mean of 4 repetitions
PAIR_TABLE_LIMIT = 400           # up to this many episodes per task, draw from the table of pair sums
TRAY_TASK = "bolt_to_tray"
FIXTURE_TASK = "bolt_and_nut_to_fixture"
PREDICT_TASKS: tuple[tuple[str, str, str, float], ...] = (
    ("tray", "Tray", r"^bolt_to_tray$", 1.0),
    ("fixture", "Fixture", r"^bolt_and_nut_to_fixture$", 1.0),
) + tuple((short.lower(), short, pattern, 1.5) for short, _, pattern in HIDDEN_PROXY_META)
_HEX_COMMIT = re.compile(r"[0-9a-f]{7,40}")
_HEX_TOKEN = re.compile(r"[0-9a-f]{7}")
_PART_WORD = re.compile(r"\b(bolt|washer|nut)\b")
_PART_GOAL = re.compile(r"\('(bolt|washer|nut)'")


def commit_of(policy: object, name: str = "") -> str | None:
    """The key that says which policy a practice run played.

    A run.json "policy" that is pure hex gives its 7-character commit prefix. A policy with anything
    else in it (for example "52b774f+loosefit") is a variant of that commit, so it is returned whole
    and never pools with, or is checked against, the plain commit. Without a policy field, a
    7-character hex token containing a digit in the folder name is used.
    """
    text = str(policy or "").strip().lower()
    if text:
        return text[:7] if _HEX_COMMIT.fullmatch(text) else text[:40]
    for token in re.split(r"[^0-9a-z]+", str(name).lower()):
        if _HEX_TOKEN.fullmatch(token) and any(c.isdigit() for c in token):
            return token
    return None


def part_named(instruction: object, *other_texts: object) -> str | None:
    """The single part (bolt, washer or nut) an episode asked for, from its instruction or logged goals."""
    found = set(_PART_WORD.findall(str(instruction or "").lower()))
    if len(found) == 1:
        return next(iter(found))
    for text in other_texts:
        goals = set(_PART_GOAL.findall(str(text or "").lower()))
        if len(goals) == 1:
            return next(iter(goals))
    return None


def _sample_means(scores: list[float], count: int, rng: random.Random) -> list[float]:
    """`count` means of 4 episodes drawn with replacement from one task's scores.

    Two draws from the table of all ordered pair sums have exactly the distribution of four single
    draws, and halve the work; very large tasks fall back to four single draws.
    """
    if count <= 0:
        return []
    if len(scores) <= PAIR_TABLE_LIMIT:
        pairs = [a + b for a in scores for b in scores]
        picks = rng.choices(pairs, k=2 * count)
        return [(a + b) / PREDICT_REPS for a, b in zip(picks[:count], picks[count:])]
    picks = rng.choices(scores, k=PREDICT_REPS * count)
    return [(a + b + c + d) / PREDICT_REPS for a, b, c, d in zip(picks[0::4], picks[1::4], picks[2::4], picks[3::4])]


def _family_draws(points: dict[str, list[float]], tasks: list[str], draws: int, rng: random.Random) -> list[float] | None:
    """One simulated judged task score per draw: pick a task of the family uniformly, then 4 of its episodes."""
    if not tasks:
        return None
    if len(tasks) == 1:
        return _sample_means(sorted(points[tasks[0]]), draws, rng)
    picks = rng.choices(range(len(tasks)), k=draws)
    counts = Counter(picks)
    streams = [iter(_sample_means(sorted(points[task]), counts[index], rng)) for index, task in enumerate(tasks)]
    return [next(streams[index]) for index in picks]


def _quantile(ordered: list[float], q: float) -> float:
    position = q * (len(ordered) - 1)
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _spread(values: list[float]) -> dict:
    ordered = sorted(values)
    return {
        "median": round(_quantile(ordered, 0.5), 2),
        "p10": round(_quantile(ordered, 0.1), 2),
        "p90": round(_quantile(ordered, 0.9), 2),
    }


def predict_judged(
    points: dict[str, list[float]],
    best: float | None = None,
    draws: int = PREDICT_DRAWS,
    seed: int = PREDICT_SEED,
) -> dict | None:
    """Bootstrap prediction of a judged run (4 repetitions per task) from practice episode scores.

    `points` maps a task id to that task's episode scores. Each draw takes 4 episodes with replacement
    for both public tasks and for each hidden stand-in family (one task of the family picked uniformly
    first), and applies the contest formula total = (tray + fixture + 1.5 x four hidden) / 8. A family
    with no episodes counts 0, is reported with run=False, and makes the total partial. This models
    only the noise of 4 repetitions: it assumes judged starts look like the practice starts.
    Returns None when the run played none of the six.
    """
    rng = random.Random(seed)
    tasks: list[dict] = []
    columns: list[list[float]] = []
    for key, label, pattern, weight in PREDICT_TASKS:
        matched = sorted(task for task, values in points.items() if values and re.search(pattern, task))
        column = _family_draws(points, matched, draws, rng)
        mean = mean_for_pattern(points, pattern)
        entry = {
            "key": key, "label": label, "weight": weight, "run": column is not None,
            "tasks": len(matched), "n": sum(len(points[task]) for task in matched),
            "mean": None if mean is None else round(mean, 2), "median": None, "p10": None, "p90": None,
        }
        if column is not None:
            entry.update(_spread(column))
        tasks.append(entry)
        columns.append([0.0] * draws if column is None else column)
    if not any(task["run"] for task in tasks):
        return None
    totals = [(a + b + 1.5 * (c + d + e + f)) / 8 for a, b, c, d, e, f in zip(*columns)]
    hidden = [(c + d + e + f) / 4 for _, _, c, d, e, f in zip(*columns)]
    missing = [task["label"] for task in tasks if not task["run"]]
    mean_total = sum(task["weight"] * (task["mean"] or 0.0) for task in tasks) / 8
    hidden_run = all(task["run"] for task in tasks[2:])
    best_value = finite_float(best)
    return {
        "draws": draws, "seed": seed, "reps": PREDICT_REPS,
        "tasks": tasks,
        "total": {**_spread(totals), "mean": round(mean_total, 2)},
        "hidden_mean": {**_spread(hidden), "mean": round(sum(task["mean"] or 0.0 for task in tasks[2:]) / 4, 2), "run": hidden_run},
        "partial": bool(missing), "missing": missing,
        "best": best_value,
        "p_beat": None if best_value is None else round(sum(1 for total in totals if total > best_value) / draws, 4),
    }


def pool_points(runs: list[dict[str, dict[object, float]]]) -> dict[str, list[float]]:
    """Pool several runs (oldest first) into task -> scores, one score per (task, seed): the newest run wins."""
    merged: dict[str, dict[object, float]] = {}
    for seed_points in runs:
        for task, by_seed in seed_points.items():
            merged[task] = {**merged.get(task, {}), **by_seed}
    return {task: list(by_seed.values()) for task, by_seed in merged.items()}


def commit_predictions(runs: list[dict], best: float | None, draws: int = PREDICT_DRAWS, seed: int = PREDICT_SEED) -> list[dict]:
    """One pooled prediction per distinct policy, newest first.

    `runs` are dicts with name, commit (from commit_of), at (epoch) and seed_points (task -> seed -> score).
    """
    groups: dict[str, list[dict]] = {}
    for run in sorted(runs, key=lambda r: r.get("at") or 0):
        if run.get("commit"):
            groups.setdefault(run["commit"], []).append(run)
    out: list[dict] = []
    for commit, members in groups.items():
        prediction = predict_judged(pool_points([m["seed_points"] for m in members]), best, draws, seed)
        if prediction is None:
            continue
        out.append({
            "commit": commit, "newest": members[-1]["name"], "at": members[-1].get("at") or 0,
            "runs": [m["name"] for m in reversed(members)], "prediction": prediction,
        })
    return sorted(out, key=lambda group: -group["at"])


def best_judged(judged: list[dict]) -> float | None:
    """The team's best scored judged total, or None."""
    totals = [
        finite_float(run.get("score_total")) for run in judged
        if isinstance(run, dict) and str(run.get("state", "")).lower() == "scored"
    ]
    known = [total for total in totals if total is not None]
    return max(known) if known else None


def rank_at(score: float, rows: list[dict], team: str = TEAM) -> int | None:
    """The rank `score` would hold on a leaderboard snapshot if it were this team's score."""
    if not rows:
        return None
    others = [finite_float(row.get("score")) for row in rows if isinstance(row, dict) and row.get("team") != team]
    return 1 + sum(1 for other in others if other is not None and other > score)


def _calibration_cell(label: str, judged: float | None, source: dict, run: bool, counted: bool) -> dict:
    usable = run and judged is not None and source.get("p10") is not None
    return {
        "label": label, "judged": judged, "run": run,
        "mean": source.get("mean") if run else None,
        "median": source.get("median") if run else None,
        "p10": source.get("p10") if run else None,
        "p90": source.get("p90") if run else None,
        "inside": (source["p10"] <= judged <= source["p90"]) if usable else None,
        "counted": bool(counted and usable),
    }


def calibration(judged: list[dict], groups: list[dict]) -> dict:
    """Judged scores against the prediction pooled from practice runs of the same commit.

    Per matched judged run: tray, fixture, the mean of hidden 1 to 4 against the mean of the four
    stand-ins (which stand-in matches which hidden task is unknown, so they are not compared one to
    one), and the total. The tally counts task scores only, and only where practice episodes exist.
    """
    by_commit = {group["commit"]: group for group in groups}
    rows: list[dict] = []
    scored = inside = counted = 0
    worst: tuple[float, str] | None = None
    for run in sorted((r for r in judged if isinstance(r, dict)), key=lambda r: -(finite_float(r.get("id")) or 0)):
        total = finite_float(run.get("score_total"))
        if str(run.get("state", "")).lower() != "scored" or total is None:
            continue
        scored += 1
        commit = str(run.get("resolved_commit_sha") or "")[:7].lower()
        group = by_commit.get(commit) if len(commit) == 7 else None
        if group is None:
            continue
        prediction = group["prediction"]
        public = run.get("public_task_scores") if isinstance(run.get("public_task_scores"), dict) else {}
        hidden = run.get("hidden_task_scores") if isinstance(run.get("hidden_task_scores"), dict) else {}
        hidden_values = [finite_float(hidden.get(str(index))) for index in (1, 2, 3, 4)]
        hidden_judged = sum(hidden_values) / 4 if all(value is not None for value in hidden_values) else None
        tray, fixture = prediction["tasks"][0], prediction["tasks"][1]
        cells = [
            _calibration_cell("Tray", finite_float(public.get(TRAY_TASK)), tray, tray["run"], True),
            _calibration_cell("Fixture", finite_float(public.get(FIXTURE_TASK)), fixture, fixture["run"], True),
            _calibration_cell("Hidden 1 to 4, mean", hidden_judged, prediction["hidden_mean"], prediction["hidden_mean"]["run"], True),
            _calibration_cell("Total", total, prediction["total"], not prediction["partial"], False),
        ]
        for cell in cells:
            if not cell["counted"]:
                continue
            counted += 1
            inside += bool(cell["inside"])
            if not cell["inside"]:
                gap = max(cell["p10"] - cell["judged"], cell["judged"] - cell["p90"])
                text = f'run #{run.get("id")} {cell["label"]}, judged {cell["judged"]:.2f} against a predicted {cell["p10"]:.2f} to {cell["p90"]:.2f}'
                if worst is None or gap > worst[0]:
                    worst = (gap, text)
        rows.append({"id": run.get("id"), "commit": commit, "runs": group["runs"], "partial": prediction["partial"], "cells": cells})
    if not rows:
        sentence = (
            f"None of our {scored} scored judged runs shares a commit with a practice run yet, "
            "so these predictions have not been checked against a judged score."
        )
    elif not counted:
        sentence = (
            f"{len(rows)} of our {scored} scored judged runs share a commit with a practice run, "
            "but none of their tasks has practice episodes, so nothing can be checked yet."
        )
    else:
        sentence = (
            f"So far {inside} of {counted} judged task scores fell inside their predicted p10 to p90 interval "
            f"(scored judged runs with a practice run of the same commit: {len(rows)} of {scored}); "
            "an interval that matched reality would hold about 8 in 10."
        )
        if worst is not None:
            sentence += f" Largest miss: {worst[1]}."
    return {"rows": rows, "inside": inside, "counted": counted, "matched": len(rows), "scored": scored, "sentence": sentence}
