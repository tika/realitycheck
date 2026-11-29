#!/usr/bin/env python3
"""Failing (or partial) judge-proxy episodes of one run, with what the policy and the engine said.

  python3 tools/judge_proxy_failures.py <run>/out[+<run2>/out] [--tasks ring,pair] [--below 70]

Per episode under --below points: score / steps / end, the phrasing and the realised scene (part poses, fixture
offset), the engine's final evaluation per goal (met, distance to its seat, wrong seat), and the policy's own
account: rc_v1's notes (route, goals, declines, look failures) or PoseFit's controller stage trace, failures and
routed goals (the runner's 'introspect' and 'stages' fields).
"""
from __future__ import annotations

import argparse

import judge_proxy_report as R


def diagnose(r: dict) -> str:
    """One-line reason for a PoseFit episode: routing (goals vs the task file) first, then where it stopped."""
    import json
    from pathlib import Path
    try:
        task = json.loads((Path(__file__).resolve().parent / "judge_proxy" / "tasks" / f"{r['task_id']}.json").read_text())
    except Exception:  # noqa: BLE001
        return "?"
    kit = {p["id"]: p["part"] for p in task["parts"]}
    want = [(kit[g["part"]], g.get("seat") or f"on {kit.get(g.get('on'), g.get('on'))}") for g in task["goals"]]
    intro = r.get("introspect") or {}
    got = [(str(g.get("part_id", "")).rsplit("_", 1)[0],
            g.get("target_seat") if g.get("target_seat") not in (None, "None", "") else
            f"on {str(g.get('on', '')).rsplit('_', 1)[0]}") for g in (intro.get("detailed_goals") or [])]
    if not got:
        return f"no goals routed (wanted {want})"
    if sorted(got) != sorted(want):
        return f"wrong goals routed: wanted {want}, routed {got}"
    fe = r.get("final_eval") or {}
    if fe.get("violations"):
        return f"right goals, but {fe['violations']}"
    stages = r.get("stages") or []
    last = stages[-1][1] if stages else intro.get("stage")
    fails = intro.get("failures") or []
    if last != "done":
        return f"right goals; stopped in {last} (retries: {len(fails)} {sorted(set(fails))[:3]})"
    missed = [g["part"] for g in fe.get("goals", []) if not g["met"]]
    return f"right goals, script finished, not placed: {missed} (retries: {sorted(set(fails))[:3]})"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--tasks", default="")
    ap.add_argument("--below", type=float, default=70.0)
    ap.add_argument("--brief", action="store_true", help="one line per episode: key, score, layout, diagnosis")
    a = ap.parse_args()
    want = set(a.tasks.split(",")) if a.tasks else None
    rows = sorted(R.load(a.out), key=lambda r: (R.TASKS.index(r["task"]) if r.get("task") in R.TASKS else 9, r["key"]))
    n = 0
    for r in rows:
        if want and r.get("task") not in want:
            continue
        if float(r.get("score") or 0) >= a.below:
            continue
        n += 1
        if a.brief:
            print(f"{r['key']:20s} {float(r.get('score') or 0):5.1f} {str(r.get('layout'))[:20]:20s} {diagnose(r)[:170]}")
            continue
        real = r.get("real") or {}
        poses = {k: f"{v.get('pose')}@{tuple(round(x, 2) for x in v.get('xy', []))}" for k, v in (real.get("parts") or {}).items()}
        fe = r.get("final_eval") or {}
        goals = [f"{g['part']}->{g.get('seat') or 'on ' + str(g.get('on'))}: {'MET' if g['met'] else 'no'} "
                 f"{g['dist_mm']}mm{' wrong=' + str(g['wrong']) if g.get('wrong') else ''}" for g in fe.get("goals", [])]
        print(f"\n{r['key']}  {r.get('layout')}  score {float(r.get('score') or 0):.1f}  steps {r.get('steps')}  "
              f"end {r.get('end_reason') or ('error' if r.get('error') else '-')}  F {(r.get('safety_peaks') or {}).get('tcp_force_n', 0):.0f} N")
        print(f"  say:   {r.get('instruction')}")
        print(f"  scene: {poses}  fixture {real.get('fixture')}  clutter {real.get('clutter_n')}  room {real.get('room')}")
        print(f"  final: {goals}  violations {fe.get('violations')}")
        if r.get("error"):
            print(f"  ERROR: {r['error']}")
        intro = r.get("introspect") or {}
        if intro.get("detailed_goals") or intro.get("goals"):
            dg = [f"{g.get('part_id')}->{g.get('target_seat') or 'on ' + str(g.get('on'))}{' (' + g['pose'] + ')' if g.get('pose') not in (None, 'None', '') else ''}" for g in (intro.get('detailed_goals') or [])]
            print(f"  posefit goals: {dg or intro.get('goals')}  survey found {sorted((intro.get('parts') or {}).keys())}")
        if intro.get("failures") or intro.get("stage"):
            print(f"  posefit stage at end: {intro.get('stage')}  failures {intro.get('failures')}")
        if r.get("stages"):
            print("  stages: " + " > ".join(f"{s}@{st}" for st, s in r["stages"][:24]))
        if intro:
            print(f"  diagnosis: {diagnose(r)}")
        for note in (r.get("notes") or [])[:10]:
            print(f"  note: {str(note)[:180]}")
    print(f"\n{n} episodes under {a.below}")


if __name__ == "__main__":
    main()
