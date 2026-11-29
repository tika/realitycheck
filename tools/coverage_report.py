#!/usr/bin/env python3
"""Coverage matrix report: one row per episode with a failure category, then aggregates.

  python3 tools/coverage_report.py <run>/out [<run2>/out ...] [--dest DIR] [--cells tools/coverage/cells.json] [--source "ref ... @ sha"]

Reads <out>/rows.jsonl (tools/coverage_modal.py) and the cell metadata; writes <out>/table.md (per episode), <out>/cells.md
(per cell x profile), <out>/table.csv and <out>/summary.md, and prints the summary. Plain python3, no dependencies.

Failure category (first rule that matches, for a row that did not complete; 2-placement rows describe the first
goal not met, in the task's goal order):
  error                 the harness or the policy raised (row 'error')
  protective stop       the engine ended the repetition (safety box / joint / speed)
  route wrong           the router's owner ('route: <family> -> <owner>') is not the owner of the true goals' family
                        (a family mismatch with the same owner is only noted in 'detail')
  parse wrong           the parsed goals ('goals: [...]') differ from the truth in count / shape / seat kind, or the
                        goal-image reader ('goals from goal images: ...') named another part or seat
  wrong part            the engine saw a decoy or a goal part in a wrong seat (final evaluation), or the policy's
                        plan names a different kit part than the goal's
  plan declined         a ', skipping' / 'declined' note (reason string kept in 'detail'), the policy then held
  part not found        'found nothing' / 'not found' / 'saw no' / look failed with target=False
  pose misread          the policy's start pose for the goal part (plan note or silhouette fit) != the engine's
  grasp missed          'grasp missed' / 'not in the hand after the second pick' (checked before declines: the
                        policy gives up after the missed grasp), or a plan was made but the TCP never touched
                        anything (Fmax < 1 N) before the policy held (approach mislocated)
  nut tipping failed    'nut on edge, tipping it flat' and the nut goal unmet
  stack/ring specialist failed   a delegate (lean_stack, ring_act, ...) owned the episode and it did not finish
  insertion missed / not seated  the goal part ended within 80 mm of its seated pose but not met (pose / release /
                        rest / quality in 'detail')
  dropped / not delivered        a plan ran and moved the part (doneness >= 0.15) but it ended > 80 mm from the seat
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
OWNER_OF: dict[str, str] = {}   # true family -> the owner the router gave it on correctly-routed rows (set in main)
NOT_FOUND = r"found nothing|not found|saw no |target=False|no \w+ detected|nothing seen|no candidate"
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
    route_note = ""
    if fam is not None and fam != cell["family"]:
        # The owner the true family gets on correctly-routed rows; with none seen (a router that splits "other"
        # into bore / pocket / fixture), every candidate so far routes stack to lean_stack and the rest to rc_v1.
        want_owner = OWNER_OF.get(cell["family"]) or ("lean_stack" if cell["family"] == "stack" else "rc_v1")
        if want_owner != owner:
            return "route wrong", f"routed {fam} -> {owner}, true family {cell['family']} -> {want_owner or '?'}"
        route_note = f" (+ router family {fam}, true {cell['family']}: same owner {owner})"
    viol = fe.get("violations") or []
    pmsg, extra_only = parse_check(notes, kit, goals)
    secondary = ""
    if pmsg:
        if not extra_only or viol:
            return "parse wrong", pmsg + (f"; engine: {'; '.join(viol)}" if viol else "")
        secondary = f" (+ parse: phantom extra goal, {pmsg[:120]})"
    for n in notes:
        if re.match(r"step \d+: \w+(Error|Exception)", n):
            return "error", "policy raised and held: " + n[:160] + secondary
    cat, detail = classify_exec(r, cell, task, notes, kit, goals, fe, fgoals, real_parts, gi, pre, tag, owner)
    return cat, detail + secondary + route_note


def parse_check(notes, kit, goals):
    """(message, extra_only): how the policy's goals differ from the truth; extra_only = every true goal is
    in the policy's list and the difference is only extra (phantom) goals."""
    true_shapes = [kit[g["part"]].split("_")[0] for g in goals]
    true_seats = [SEAT_KIND(g["seat"]) if g.get("seat") else None for g in goals]
    truth_kit = {(kit[g["part"]], g.get("seat") or "") for g in goals}
    why = next((n for n in notes if n.startswith("goal images disagree")), "")
    if why and "following the pictures" in why and any(g.get("pose") == "standing" for g in goals):
        return ("goal images overrode a stand goal, pose 'standing' dropped (plain tray goals): "
                + why.split(": ", 1)[-1][:150]), False
    why = (" (goal images overrode the words: " + why.split(": ", 1)[-1][:120] + ")") if why else ""
    pg = parsed_goals(notes)
    if pg is not None:
        got = [(g[0], g[3] if len(g) > 3 else None) for g in pg]
        want = list(zip(true_shapes, true_seats))
        if len(pg) != len(goals) or sorted(true_shapes) != sorted(g[0] for g in got):
            rest = list(got)
            subset = True
            for w in want:
                hit = next((x for x in rest if x[0] == w[0] and (not x[1] or not w[1] or x[1] == w[1])), None)
                if hit is None:
                    subset = False
                    break
                rest.remove(hit)
            return f"parsed {len(pg)} goals {got}, true {want}{why}", subset and len(pg) > len(goals)
        pairs = sorted(got, key=str)
        if any(a[1] and b[1] and a[1] != b[1] for a, b in zip(pairs, sorted(want, key=str))):
            return f"seat kinds parsed {got}, true {want}", False
    gr = goal_image_read(notes)
    if gr is not None:
        got = {(a, b) for a, b in gr}
        bad = [p for p in got if p not in truth_kit and not any(p[0] == t[0] and (not p[1] or not t[1]) for t in truth_kit)]
        if bad:
            return f"goal images read {gr}, true {sorted(truth_kit)}", truth_kit <= got
    for n in notes:
        if n.startswith("goal images disagree with the instruction"):
            m = re.search(r"pictures (.*?); following the pictures", n)
            pics = {tuple(x.strip().split(" -> ")) for x in (m.group(1).split(";") if m else [])}
            if pics and pics != truth_kit:
                return "goal images overrode the words wrongly: " + n[len("goal images disagree with the instruction: "):][:150], truth_kit <= pics
    return "", False


def classify_exec(r, cell, task, notes, kit, goals, fe, fgoals, real_parts, gi, pre, tag, owner):
    """The execution part of `classify` (after error / stop / route / parse). Notes are read for the policy's own
    goal index of the first unmet goal (its kit id in a 'goal <i>: ...' note; else the task's index), plus the
    episode-level notes that name no goal."""
    gkit0 = kit.get(goals[gi]["part"], "") if gi < len(goals) else ""
    pidx = gi
    for n in notes:
        m = re.match(r"goal (\d+): .*\b" + re.escape(gkit0) + r"\b", n) if gkit0 else None
        if m:
            pidx = int(m.group(1))
            break
    all_notes = notes
    notes = [n for n in notes if not re.match(r"goal \d+:", n) or n.startswith(f"goal {pidx}:")]
    viol = fe.get("violations") or []
    wrong = [(g["part"], g["wrong"]) for g in fgoals if g.get("wrong")]
    if viol or wrong:
        why = ""
        det = next((n for n in all_notes if n.startswith("posefit scene:")), None) or next((n for n in all_notes if n.startswith("posefit detected:")), None)
        if det is not None and gi < len(goals) and kit.get(goals[gi]["part"], "") not in det:
            why = f" (survey read the parts as: {det[len('posefit detected: '):][:120]})"
        return "wrong part", pre + "; ".join(viol + [f"{p} in wrong seat {w}" for p, w in wrong]) + tag + why
    goal_kits = [kit[g["part"]] for g in goals]
    # a washer-onto-bolt goal aimed at another bolt ('plan into on_<kit>_<i>': PoseFit's notes)
    g0 = goals[gi] if gi < len(goals) else {}
    if g0.get("on") and not g0.get("seat"):
        gkw = kit.get(g0["part"], "")
        for n in notes:
            m = re.match(rf"goal \d+: \w+ {re.escape(gkw)} .*plan into (\w+)$", n)
            if m and not m.group(1).startswith("on_"):
                return "parse wrong", (f"{pre}washer planned into {m.group(1)} (a stack), its goal is onto the standing "
                                       f"{kit.get(g0['on'])}") + tag
        fg = fgoals[gi] if gi < len(fgoals) else {}
        if fg and fg.get("dist_mm") is not None and fg["dist_mm"] < 40:
            return "insertion missed / not seated", f"{pre}washer ring toss missed the bolt: ends {fg['dist_mm']} mm off" + tag
    if g0.get("on"):
        for n in notes:
            m = re.search(r"plan into on_([a-z0-9_]+?)_\d+$", n)
            if m and m.group(1) in kit.values() and m.group(1) != kit.get(g0["on"]):
                return "wrong part", f"{pre}washer aimed at {m.group(1)}, the goal bolt is {kit.get(g0['on'])}" + tag
    # the plan aims the right part at another seat ('plan into <seat>' differs from the goal's seat)
    gk0_ = kit.get(g0.get("part", ""), "")
    if g0.get("seat") and gk0_:
        for n in notes:
            m = re.match(rf"goal \d+: \w+ {re.escape(gk0_)} .*plan into (\w+)$", n)
            if m and not m.group(1).startswith("on_") and m.group(1) != g0["seat"]:
                return "parse wrong", f"{pre}{gk0_} planned into {m.group(1)}, its goal seat is {g0['seat']}" + tag
    # the survey read the goal part as another size of the same shape (PoseFit's detected list)
    det = next((n for n in all_notes if n.startswith("posefit scene:")), None) or next((n for n in all_notes if n.startswith("posefit detected:")), None)
    gk0 = kit.get(g0.get("part", ""), "")
    if det is not None and gk0 and gk0 not in det:
        same = [k for k in re.findall(r"(bolt_m\d+x\d+|nut_m\d+|washer_m\d+)", det) if k.split("_")[0] == gk0.split("_")[0]]
        if same:
            return "size misread", f"{pre}{gk0} not among the survey's parts; same-shape parts read: {', '.join(same)}" + tag
    for n in notes:
        m = re.match(r"goal (\d+): (lying|standing|leaning|on_edge|on edge|flat) (\w+) .*plan", n)
        if m and m.group(3) in kit.values() and m.group(3) not in goal_kits:
            return "wrong part", f"plan targets {m.group(3)} (goals: {goal_kits}): {n[:120]}"
    for n in notes:
        if "grasp missed" in n or "not in the hand after" in n:
            return "grasp missed", n[:160] + tag
    for n in notes:
        if "declined" in n or ", skipping" in n:
            if re.search(NOT_FOUND, n):
                return "part not found", n[:200] + tag
            return "plan declined", n[:200] + tag
    for i, n in enumerate(notes):
        # a search that starts from 'not found', or a survey that keeps the estimate, is not the end: only a not-found
        # note with no plan after it is the cause
        if re.search(NOT_FOUND, n) and not re.search(r"from the look pose|keeping the estimate|keeping it", n) \
                and not any(re.search(r"plan( into \w+)?$", m) for m in notes[i + 1:]):
            return "part not found", n[:200] + tag
    # PoseFit (no per-goal search notes): its survey's detected part list must hold the goal part's kit
    det = next((n for n in all_notes if n.startswith("posefit scene:")), None) or next((n for n in all_notes if n.startswith("posefit detected:")), None)
    gk = kit.get(goals[gi]["part"], "") if gi < len(goals) else ""
    if det is not None and gk and gk not in det:
        return "part not found", f"{pre}survey did not detect {gk}: {det[len('posefit detected: '):][:150]}" + tag
    # pose read by the policy vs the engine's start pose of the first unmet goal's part
    gpart = goals[gi]["part"] if gi < len(goals) else goals[0]["part"]
    true_pose = (real_parts.get(gpart) or {}).get("pose")
    gkit = kit.get(gpart, "")
    seen_pose = None
    for n in notes:
        m = re.match(rf"goal {pidx}: (lying|standing|leaning|on_edge|flat) {re.escape(gkit)} ", n)
        if m:
            seen_pose = "lying" if m.group(1) == "flat" else m.group(1)
        m = (re.match(rf"goal {pidx}: bolt pose from silhouette fit: (lying|standing|leaning)", n)
             or re.match(rf"goal {pidx}: (lying|standing|leaning) bolt plan", n)
             or re.match(rf"goal {pidx}: bolt orientation: .*?(lying|standing|leaning)\)?$", n))
        if m:
            seen_pose = m.group(1)
    if true_pose and seen_pose and gkit.startswith(("bolt", "nut")) and seen_pose != true_pose:
        return "pose misread", f"{pre}policy saw {seen_pose}, engine start pose {true_pose}" + tag
    for n in notes:
        if "grasp missed" in n:
            return "grasp missed", n[:160] + tag
    if gkit.startswith("nut") and any("tipping it flat" in n and n.startswith(f"goal {pidx}:") for n in notes):
        return "nut tipping failed", f"{pre}nut started {true_pose}" + tag
    fmax = (r.get("safety_peaks") or {}).get("tcp_force_n")
    planned = any(re.search(rf"goal {pidx}: .*plan( into \w+)?$", n) for n in notes)
    g = fgoals[gi] if gi < len(fgoals) else {}
    touched = any(n.startswith(f"goal {pidx}:") for n in notes)
    if (planned or touched) and r.get("phase") == "hold" and (not owner or owner == "rc_v1"):
        if fmax is not None and fmax < 1.0:
            return "grasp missed", f"{pre}no contact at all (Fmax {fmax} N): planned, never touched the part, held" + tag
        if g and g.get("doneness") is not None and g["doneness"] < 0.15:
            return "grasp missed", (f"{pre}part barely moved (doneness {g['doneness']}, d {g.get('dist_mm')} mm, "
                                    f"Fmax {fmax} N): planned, picked nothing, held") + tag
    near = g and g.get("dist_mm") is not None and g["dist_mm"] < 80
    why = ""
    if g:
        why = (f"{pre}d {g.get('dist_mm')} mm, pose_ok {g.get('pose_ok')}, released {g.get('released')}, "
               f"at_rest {g.get('at_rest')}")
    if owner and owner != "rc_v1":
        return "stack/ring specialist failed", f"{owner}: {why}" + tag
    if r.get("phase") == "hold" and not any(n.startswith(f"goal {pidx}:") for n in notes):
        return "plan declined", (f"silent: {pre or 'the goal '}never attempted (no plan / skip note for policy goal {pidx}), "
                                 f"policy held from about step {max(0, (r.get('steps') or 0) - 60)}") + tag
    if near:
        return "insertion missed / not seated", why + tag
    if planned and r.get("phase") == "hold" and g and (g.get("doneness") or 0) >= 0.15:
        return "dropped / not delivered", f"{why}, doneness {g.get('doneness')}: picked and moved, left away from the seat" + tag
    if r.get("steps", 0) >= 1200:
        return "time out", why + tag
    return "unknown", (why + f"; phase {r.get('phase')}; last note: {notes[-1][:100] if notes else '-'}") + tag


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="+", help="one or more run out dirs (rows merged; outputs go to the first or --dest)")
    ap.add_argument("--dest", default="")
    ap.add_argument("--cells", default=str(Path(__file__).resolve().parent / "coverage" / "cells.json"))
    ap.add_argument("--source", default="")
    a = ap.parse_args()
    outs = [Path(o).expanduser() for o in a.out]
    rows = []
    for o in outs:
        cells, tasks, rs = load(o, Path(a.cells))
        rows += rs
    last = {r.get("key"): i for i, r in enumerate(rows)}   # a start run in several dirs: the later dir's row
    rows = [r for i, r in enumerate(rows) if last[r.get("key")] == i]
    out = Path(a.dest).expanduser() if a.dest else outs[0]
    out.mkdir(parents=True, exist_ok=True)
    votes: dict = defaultdict(lambda: defaultdict(int))
    for r in rows:
        cid = r.get("task") or ""
        fam, owner = route_of(notes_of(r))
        if cid in cells and fam == cells[cid]["family"] and owner:
            votes[fam][owner] += 1
    OWNER_OF.update({f: max(v, key=v.get) for f, v in votes.items()})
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
            "fpeak_step": (r.get("safety_peak_step") or {}).get("tcp_force_n"),
            "fpeak_stage": (r.get("safety_peak_stage") or {}).get("tcp_force_n", ""),
            "force_trace": r.get("force_trace") or [],
            "tg_holds": sum(int(m.group(1)) for n in notes
                            for m in [re.search(r"time guard: .*\((\d+) hold steps", n)] if m),
            "act_s": r.get("act_s"),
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

    # one line per cell x profile (seeds pooled)
    cl = [f"# Coverage matrix: per cell x profile ({a.source})", "",
          md_row(["cell", "goal", "start pose", "size", "wording", "variant", "prof", "ok/n", "mean score", "steps",
                  "stops", "Fmax N", "route", "failure categories"]), md_row(["---"] * 14)]
    grp = defaultdict(list)
    for t in table:
        grp[(t["goal_type"], t["cell"], t["profile"])].append(t)
    for (_g, cid, prof), ts in sorted(grp.items()):
        t0 = ts[0]
        fm = max((t["fmax"] or 0) for t in ts)
        cats_ = "; ".join(f"s{t['seed']}: {t['category']}" + (f" ({t['detail'][:80]})" if t["detail"] else "")
                          for t in ts if not t["ok"])
        cl.append(md_row([cid, t0["goal_type"], t0["start_pose"], t0["sizes"], t0["wording"], t0["variant"], prof,
                          f"{sum(t['ok'] for t in ts)}/{len(ts)}", f"{sum(t['score'] for t in ts) / len(ts):.1f}",
                          "/".join(str(t["steps"]) for t in ts), sum(1 for t in ts if t["stop"]),
                          f"{fm:.0f}{'!' if fm > 150 else ''}", ", ".join(sorted({t['route'] for t in ts})), cats_ or "-"]))
    (out / "cells.md").write_text("\n".join(cl) + "\n")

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
    S.append("\n## Policy time guard (hold steps answered while a slow /act step ran)\n")
    tg = [t for t in table if t["tg_holds"] > 1]
    S.append(f"{len(tg)} of {len(table)} rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call "
             f"cost); max act_s {max((t['act_s'] or 0) for t in table):.1f} s per episode. CPU-container rows can differ "
             f"from GPU rows here only through these holds.")
    for t in sorted(tg, key=lambda t: -t["tg_holds"])[:15]:
        S.append(f"- {t['cell']}:{t['seed']}:{t['profile']} {t['tg_holds']} hold steps, act_s {t['act_s']}, ok {t['ok']}")
    S.append("\n## Rows over 150 N or with a protective stop\n")
    S.append("Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's "
             "goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise "
             "of the running max above 100 N as step:N(stage).\n")
    over = [t for t in table if (t["fmax"] or 0) > 150 or t["stop"]]
    stage_count = defaultdict(int)
    for t in sorted(over, key=lambda t: -(t["fmax"] or 0)):
        tr = " ".join(f"{a}:{b:.0f}" + (f"({c})" if c else "") for a, b, c in t["force_trace"][-4:])
        S.append(f"- {t['cell']}:{t['seed']}:{t['profile']} ({t['goal_type']}, {t['start_pose']}) Fmax {t['fmax']} N at step "
                 f"{t['fpeak_step']}/{t['steps']} stage {t['fpeak_stage'] or '?'} ok {t['ok']} stop {t['stop'] or '-'}"
                 + (f"; trace {tr}" if tr else ""))
        stage_count[re.sub(r"^[a-z]+_m\d+(x\d+)?_\d+_", "", (t["fpeak_stage"] or "?").split("/")[-1]) if "/" in (t["fpeak_stage"] or "") else (t["fpeak_stage"] or "?")] += 1
    if over:
        S.append("\nover-150 N rows by stage at the peak: "
                 + ", ".join(f"{k} {v}" for k, v in sorted(stage_count.items(), key=lambda kv: -kv[1])))
        gt = defaultdict(lambda: [0, 0])
        for t in table:
            gt[t["goal_type"]][1] += 1
            gt[t["goal_type"]][0] += (t["fmax"] or 0) > 150
        S.append("over-150 N rows by goal type: " + ", ".join(f"{k} {a}/{b}" for k, (a, b) in sorted(gt.items()) if a))
    txt = "\n".join(S) + "\n"
    (out / "summary.md").write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
