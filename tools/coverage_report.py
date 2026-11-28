#!/usr/bin/env python3
"""Coverage matrix report: one row per episode with a failure category, then aggregates.

  python3 tools/coverage_report.py <run>/out [--cells tools/coverage/cells.json] [--source "ref ... @ sha"]

Reads <out>/rows.jsonl (tools/coverage_modal.py) and the cell metadata; writes <out>/table.md, <out>/table.csv and
<out>/summary.md, and prints the summary. Plain python3, no dependencies.

Failure category (first rule that matches, for a row that did not complete; 2-placement rows describe the first
goal not met, in the task's goal order):
  error                 the harness or the policy raised (row 'error')
  protective stop       the engine ended the repetition (safety box / joint / speed)
  route wrong           the router's family ('route: <family> -> <owner>') is not the family of the true goals
  parse wrong           the parsed goals ('goals: [...]') differ from the truth in count / shape / seat kind, or the
                        goal-image reader ('goals from goal images: ...') named another part or seat
  wrong part            the engine saw a decoy or a goal part in a wrong seat (final evaluation), or the policy's
                        plan names a different kit part than the goal's
  plan declined         a ', skipping' / 'declined' note (reason string kept in 'detail'), the policy then held
  part not found        'found nothing' / 'not found' / 'saw no' / look failed with target=False
  pose misread          the policy's start pose for the goal part (plan note or silhouette fit) != the engine's
  grasp missed          'grasp missed' / 'not in the hand after the second pick' (checked before declines: the
                        policy gives up after the missed grasp)
  nut tipping failed    'nut on edge, tipping it flat' and the nut goal unmet
  stack/ring specialist failed   a delegate (lean_stack, ring_act, ...) owned the episode and it did not finish
  insertion missed / not seated  the goal part ended within 40 mm of its seated pose but not met (pose / release /
                        rest / quality in 'detail')
  time out              1,200 steps used with the goal part still away from its seat
  unknown               none of the above (the policy finished, the part is elsewhere)
Points lost per failed row = (85 - score) x cell weight (1.5 likely-hidden families, 1.0 public look-alikes, 0.5
other) / the cell's rows, so a category's total is in weighted per-cell points (85 ~ a typical completion).
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

REF_POINTS = 85.0
SEAT_KIND = lambda s: "tray" if s == "tray" else ("hole" if s.startswith("bore") else ("pocket" if s.startswith("hex") else None))  # noqa: E731


def load(out: Path, cells_path: Path):
    cells = {c["cell"]: c for c in json.loads(cells_path.read_text())}
    tasks = {}
    tdir = cells_path.parent / "tasks"
    for cid in cells:
        p = tdir / f"{cid}.json"
        if p.exists():
            tasks[cid] = json.loads(p.read_text())
    rows = []
    seen = set()
    for line in (out / "rows.jsonl").read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("key") in seen:
            continue
        seen.add(r.get("key"))
        rows.append(r)
    return cells, tasks, rows


def notes_of(r) -> list[str]:
    return [str(n) for n in (r.get("notes") or [])]


def route_of(notes):
    for n in notes:
        m = re.match(r"route: (\w+) -> (\w+)", n)
        if m:
            return m.group(1), m.group(2)
    return None, None


def parsed_goals(notes):
    for n in notes:
        if n.startswith("goals: ["):
            try:
                return ast.literal_eval(n[len("goals: "):])
            except Exception:  # noqa: BLE001
                return None
    return None


def goal_image_read(notes):
    for n in notes:
        m = re.match(r"goals from goal images: (.*?)( \(|$)", n)
        if m:
            pairs = []
            for item in m.group(1).split(";"):
                if "->" in item:
                    a, b = item.split("->", 1)
                    pairs.append((a.strip(), b.strip().split(" ")[0]))
            return pairs
    return None


def classify(r, cell, task):
    """(category, detail) for a row that did not complete."""
    notes = notes_of(r)
    kit = {p["id"]: p["part"] for p in task["parts"]}
    goals = task["goals"]
    fe = r.get("final_eval") or {}
    fgoals = fe.get("goals") or []
    real_parts = ((r.get("real") or {}).get("parts") or {})
    # the first goal not met (goal order)
    gi = next((i for i, g in enumerate(fgoals) if not g.get("met")), 0)
    met_n = sum(1 for g in fgoals if g.get("met"))
    pre = f"g{gi}: " if len(goals) > 1 else ""
    tag = f" [{met_n}/{len(goals)} met]" if len(goals) > 1 else ""
    if r.get("error"):
        return "error", r["error"][:160]
    if r.get("protective_stop"):
        return "protective stop", json.dumps(r["protective_stop"])[:160]
    fam, owner = route_of(notes)
    if fam is not None and fam != cell["family"]:
        return "route wrong", f"routed {fam} -> {owner}, true family {cell['family']}"
    pg = parsed_goals(notes)
    if pg is not None:
        true_shapes = [kit[g["part"]].split("_")[0] for g in goals]
        got_shapes = [g[0] for g in pg]
        true_seats = [SEAT_KIND(g["seat"]) if g.get("seat") else None for g in goals]
        got_seats = [g[3] if len(g) > 3 else None for g in pg]
        if len(pg) != len(goals) or sorted(true_shapes) != sorted(got_shapes):
            return "parse wrong", f"parsed {pg}, true {list(zip(true_shapes, true_seats))}"
        pairs = sorted(zip(got_shapes, got_seats), key=str)
        want = sorted(zip(true_shapes, true_seats), key=str)
        if any(a[1] and b[1] and a[1] != b[1] for a, b in zip(pairs, want)):
            return "parse wrong", f"seat kinds parsed {pg}, true {list(zip(true_shapes, true_seats))}"
    gr = goal_image_read(notes)
    if gr is not None:
        truth = {(kit[g["part"]], g.get("seat") or "") for g in goals}
        got = {(a, b) for a, b in gr}
        bad = [p for p in got if p not in truth and not any(p[0] == t[0] and (not p[1] or not t[1]) for t in truth)]
        if bad:
            return "parse wrong", f"goal images read {gr}, true {sorted(truth)}"
    viol = fe.get("violations") or []
    wrong = [(g["part"], g["wrong"]) for g in fgoals if g.get("wrong")]
    if viol or wrong:
        return "wrong part", pre + "; ".join(viol + [f"{p} in wrong seat {w}" for p, w in wrong]) + tag
    goal_kits = [kit[g["part"]] for g in goals]
    for n in notes:
        m = re.match(r"goal (\d+): (lying|standing|leaning|on_edge|on edge) (\w+) .*plan", n)
        if m and m.group(3) in kit.values() and m.group(3) not in goal_kits:
            return "wrong part", f"plan targets {m.group(3)} (goals: {goal_kits}): {n[:120]}"
    for n in notes:
        if "grasp missed" in n or "not in the hand after" in n:
            return "grasp missed", n[:160] + tag
    for n in notes:
        if "declined" in n or ", skipping" in n:
            return "plan declined", n[:200] + tag
    for n in notes:
        if re.search(r"found nothing|not found|saw no |target=False|no \w+ detected|nothing seen", n):
            return "part not found", n[:200] + tag
    # pose read by the policy vs the engine's start pose of the first unmet goal's part
    gpart = goals[gi]["part"] if gi < len(goals) else goals[0]["part"]
    true_pose = (real_parts.get(gpart) or {}).get("pose")
    gkit = kit.get(gpart, "")
    seen_pose = None
    for n in notes:
        m = re.match(rf"goal {gi}: (lying|standing|leaning) {re.escape(gkit)} ", n)
        if m:
            seen_pose = m.group(1)
        m = re.match(rf"goal {gi}: bolt pose from silhouette fit: (lying|standing|leaning)", n)
        if m and seen_pose is None:
            seen_pose = m.group(1)
    if true_pose and seen_pose and gkit.startswith("bolt") and seen_pose != true_pose:
        return "pose misread", f"{pre}policy saw {seen_pose}, engine start pose {true_pose}" + tag
    for n in notes:
        if "grasp missed" in n:
            return "grasp missed", n[:160] + tag
    if gkit.startswith("nut") and any("tipping it flat" in n and n.startswith(f"goal {gi}:") for n in notes):
        return "nut tipping failed", f"{pre}nut started {true_pose}" + tag
    g = fgoals[gi] if gi < len(fgoals) else {}
    near = g and g.get("dist_mm") is not None and g["dist_mm"] < 40
    why = ""
    if g:
        why = (f"{pre}d {g.get('dist_mm')} mm, pose_ok {g.get('pose_ok')}, released {g.get('released')}, "
               f"at_rest {g.get('at_rest')}")
    if owner and owner != "rc_v1":
        return "stack/ring specialist failed", f"{owner}: {why}" + tag
    if near:
        return "insertion missed / not seated", why + tag
    if r.get("steps", 0) >= 1200:
        return "time out", why + tag
    return "unknown", (why + f"; phase {r.get('phase')}; last note: {notes[-1][:100] if notes else '-'}") + tag


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--cells", default=str(Path(__file__).resolve().parent / "coverage" / "cells.json"))
    ap.add_argument("--source", default="")
    a = ap.parse_args()
    out = Path(a.out).expanduser()
    cells, tasks, rows = load(out, Path(a.cells))
    table = []
    for r in rows:
        cid = r.get("task") or (r.get("key") or "").split(":")[0]
        cell = cells.get(cid)
        if cell is None or cid not in tasks:
            continue
        prof = (r.get("key") or "::?").split(":")[2]
        notes = notes_of(r)
        fam, owner = route_of(notes)
        ok = bool(r.get("success"))
        cat, detail = ("ok", "") if ok else classify(r, cell, tasks[cid])
        fe = r.get("final_eval") or {}
        peaks = r.get("safety_peaks") or {}
        real = r.get("real") or {}
        poses = "+".join(f"{k}:{v.get('pose')}" for k, v in (real.get("parts") or {}).items()
                         if k in {g["part"] for g in tasks[cid]["goals"]} | {g.get("on", "") for g in tasks[cid]["goals"]})
        table.append({
            "cell": cid, "goal_type": cell["goal_type"], "family": cell["family"], "n_place": cell["n_place"],
            "start_pose": cell["start_pose"], "true_pose": poses, "sizes": cell["sizes"], "wording": cell["wording"],
            "variant": cell["variant"], "weight": cell["weight"], "profile": prof, "seed": r.get("seed"),
            "instruction": real.get("instruction", ""), "ok": ok, "score": float(r.get("score") or 0.0),
            "steps": r.get("steps"), "goals_met": f"{fe.get('counted', '?')}/{cell['n_place']}",
            "stop": (r.get("protective_stop") or {}).get("limit", "") if isinstance(r.get("protective_stop"), dict) else (r.get("protective_stop") or ""),
            "fmax": peaks.get("tcp_force_n"), "route": f"{fam} -> {owner}" if fam else "-",
            "category": cat, "detail": detail, "phase": r.get("phase"), "clutter_n": real.get("clutter_n"),
            "fixture": real.get("fixture"), "notes": " | ".join(notes)})
    # per-cell rows count for the points weighting
    n_cell = defaultdict(int)
    for t in table:
        n_cell[t["cell"]] += 1
    for t in table:
        t["pts_lost"] = 0.0 if t["ok"] else round(max(0.0, REF_POINTS - t["score"]) * t["weight"] / n_cell[t["cell"]], 2)
    table.sort(key=lambda t: (t["goal_type"], t["cell"], t["profile"], t["seed"] or 0))

    cols = ["cell", "goal_type", "start_pose", "true_pose", "sizes", "wording", "profile", "seed", "ok", "score", "steps",
            "goals_met", "stop", "fmax", "route", "category", "detail", "instruction"]
    with (out / "table.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols + ["variant", "family", "weight", "pts_lost", "phase", "clutter_n", "fixture", "notes"])
        w.writeheader()
        for t in table:
            w.writerow({k: t.get(k) for k in w.fieldnames})

    def md_row(vals):
        return "| " + " | ".join(str(v).replace("|", "/").replace("\n", " ") for v in vals) + " |"

    lines = [f"# Coverage matrix: per-episode table ({len(table)} rows)", "", f"candidate: {a.source}", "",
             md_row(["cell", "goal", "start", "size", "wording", "prof", "seed", "ok", "score", "steps", "met", "stop",
                     "Fmax N", "route", "category", "detail", "instruction played"]),
             md_row(["---"] * 17)]
    for t in table:
        f = t["fmax"]
        lines.append(md_row([t["cell"], t["goal_type"], t["true_pose"] or t["start_pose"], t["sizes"], t["wording"],
                             t["profile"], t["seed"], "OK" if t["ok"] else "-", f"{t['score']:.1f}", t["steps"],
                             t["goals_met"], t["stop"] or "", f"{f:.0f}{'!' if f and f > 150 else ''}" if f is not None else "",
                             t["route"], t["category"], t["detail"][:140], t["instruction"]]))
    (out / "table.md").write_text("\n".join(lines) + "\n")

    # ---------------- aggregates
    S = []

    def rate(ts):
        n = len(ts)
        ok = sum(t["ok"] for t in ts)
        return n, ok, (sum(t["score"] for t in ts) / n if n else 0.0)

    def agg(title, key, ts):
        S.append(f"\n## {title}\n")
        S.append(md_row(["", "eval ok/n", "eval mean", "public ok/n", "public mean", "all ok/n", "rate", "Fmax", "stops"]))
        S.append(md_row(["---"] * 9))
        groups = defaultdict(list)
        for t in ts:
            groups[key(t)].append(t)
        for k in sorted(groups, key=str):
            g = groups[k]
            ev = [t for t in g if t["profile"] == "eval"]
            pb = [t for t in g if t["profile"] == "public"]
            ne, oe, me = rate(ev)
            npb, opb, mpb = rate(pb)
            na, oa, _ = rate(g)
            fm = max((t["fmax"] or 0) for t in g)
            st = sum(1 for t in g if t["stop"])
            S.append(md_row([k, f"{oe}/{ne}", f"{me:.1f}", f"{opb}/{npb}" if npb else "-", f"{mpb:.1f}" if npb else "-",
                             f"{oa}/{na}", f"{100 * oa / na:.0f}%" if na else "-", f"{fm:.0f}{'!' if fm > 150 else ''}", st]))

    n, ok, mean = rate(table)
    S.append(f"# Coverage matrix summary\n\ncandidate: {a.source}\n\n{len({t['cell'] for t in table})} cells, {n} episodes, "
             f"{ok} completed ({100 * ok / max(1, n):.0f}%), mean score {mean:.1f}; protective stops "
             f"{sum(1 for t in table if t['stop'])}; episodes over 150 N {sum(1 for t in table if (t['fmax'] or 0) > 150)} "
             f"(max {max((t['fmax'] or 0) for t in table):.0f} N).")
    agg("By goal type", lambda t: t["goal_type"], table)
    agg("By goal type x start pose", lambda t: f"{t['goal_type']} / {t['start_pose']}", table)
    agg("By start pose of the goal parts (as drawn by the engine)", lambda t: t["true_pose"] or t["start_pose"], table)
    agg("By wording kind", lambda t: t["wording"], table)
    agg("By routed owner", lambda t: t["route"], table)

    S.append("\n## Failure categories by weighted points lost\n")
    S.append("Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; "
             "1.0 public look-alikes; 0.5 other), summed over failed rows.\n")
    S.append(md_row(["category", "rows", "eval rows", "weighted pts lost", "cells (rows)"]))
    S.append(md_row(["---"] * 5))
    cats = defaultdict(list)
    for t in table:
        if not t["ok"]:
            cats[t["category"]].append(t)
    for c, ts in sorted(cats.items(), key=lambda kv: -sum(t["pts_lost"] for t in kv[1])):
        by_cell = defaultdict(int)
        for t in ts:
            by_cell[t["cell"]] += 1
        S.append(md_row([c, len(ts), sum(1 for t in ts if t["profile"] == "eval"), f"{sum(t['pts_lost'] for t in ts):.1f}",
                         ", ".join(f"{k}({v})" for k, v in sorted(by_cell.items(), key=lambda kv: -kv[1]))[:600]]))

    S.append("\n## Decline reasons (plan declined rows, grouped)\n")
    reasons = defaultdict(list)
    for t in table:
        if t["category"] == "plan declined":
            m = re.search(r"\(([^()]*(?:\([^()]*\))?[^()]*)\)", t["detail"])
            reasons[(m.group(1) if m else t["detail"])[:140]].append(t["cell"])
    for k, v in sorted(reasons.items(), key=lambda kv: -len(kv[1])):
        S.append(f"- {len(v)}x `{k}`: {', '.join(sorted(set(v)))}")

    S.append("\n## Cells scoring exactly 0 on every row (declines / decoy zeroes)\n")
    by_cell = defaultdict(list)
    for t in table:
        by_cell[t["cell"]].append(t)
    zero = [c for c, ts in by_cell.items() if all(t["score"] == 0.0 for t in ts)]
    for c in sorted(zero):
        ts = by_cell[c]
        S.append(f"- {c} ({ts[0]['goal_type']}, {ts[0]['start_pose']}, {ts[0]['wording']}): "
                 + "; ".join(f"{t['profile']}:{t['seed']} {t['category']} - {t['detail'][:90]}" for t in ts))
    S.append("\n## Cells failing on every row\n")
    allfail = [c for c, ts in by_cell.items() if not any(t["ok"] for t in ts) and c not in zero]
    for c in sorted(allfail):
        ts = by_cell[c]
        S.append(f"- {c}: " + "; ".join(f"{t['profile']}:{t['seed']} {t['score']:.1f} {t['category']}" for t in ts))
    S.append("\n## Rows over 150 N or with a protective stop\n")
    for t in table:
        if (t["fmax"] or 0) > 150 or t["stop"]:
            S.append(f"- {t['cell']}:{t['seed']}:{t['profile']} Fmax {t['fmax']} stop {t['stop'] or '-'} ok {t['ok']}")
    txt = "\n".join(S) + "\n"
    (out / "summary.md").write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
