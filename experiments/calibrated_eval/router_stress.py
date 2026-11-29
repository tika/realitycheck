"""Run Tika's 66-case blind router stress test (origin/tikadevin/posefit-integrated da78b6f,
experiments/posefit/eval_suite/test_router_stress.py) against any tree's parser, offline, under a second.

    python3 router_stress.py <suite_dir> <tree> [--posefit <dir with task_router.py>]

<suite_dir> holds suite_tasks.py and test_router_stress.py (read from Tika's branch, unchanged).
Router trees (policy.rc_v1): words are parsed with policy.rc_v1.instructions.parse_goals, kept if
policy.rc_v1.policy.supported, then bound to the scene's parts the way rc_v1 binds them from words alone
(shape, then the size in the words: M-size or smaller/larger; a choice left open counts as a failure),
seats by policy.rc_v1.policy.goal_seat. PoseFit trees: Tika's own route_task_detailed.
The words-only binding is our approximation of what the tree does; the real policy also looks at the pictures.
"""
from __future__ import annotations

import importlib
import sys
import types
from collections import Counter
from pathlib import Path


def part_size(ptype: str) -> int:
    return int(ptype.split("_m")[1].split("x")[0])


def bind_rc_v1(tree: str):
    sys.path.insert(0, tree)
    parse_goals = importlib.import_module("policy.rc_v1.instructions").parse_goals
    from unittest import mock
    for _ in range(20):  # vision libraries the word code does not use: stub them if this python lacks them
        try:
            pol = importlib.import_module("policy.rc_v1.policy")
            break
        except ModuleNotFoundError as e:
            sys.modules[e.name] = mock.MagicMock()

    def route(instruction, _image, parts, _seats):
        goals = [g for g in parse_goals(instruction) if pol.supported(g)]
        out, used = [], {}
        for g in goals:
            cands = [p for p in parts if p["shape"] == g["shape"]]
            if g.get("size_mm"):
                cands = [p for p in cands if part_size(p["part_type"]) == g["size_mm"]]
            elif g.get("size") in ("small", "large") and len(cands) > 1:
                key = sorted(cands, key=lambda p: part_size(p["part_type"]))
                cands = [key[0] if g["size"] == "small" else key[-1]]
            if len(cands) != 1:
                out.append(types.SimpleNamespace(part_id="?", target_seat="?", on="", pose=""))
                continue
            pid = cands[0]["id"]
            used[g["shape"]] = cands[0]
            seat = ""
            if g.get("seat"):
                if g["seat"] == "tray":
                    seat = "tray"
                elif g["seat"] == "hole" and g["shape"] == "washer" and not g.get("seat_mm"):
                    bolt = next((x for x in goals if x["shape"] == "bolt" and x.get("size_mm")), None)
                    seat = f"bore_m{bolt['size_mm']}" if bolt else "bore_m30"
                elif g.get("seat_mm"):
                    seat = f"{'bore' if g['seat'] == 'hole' else 'hex'}_m{g['seat_mm']}"
                else:
                    seat = f"{'bore' if g['seat'] == 'hole' else 'hex'}_m{part_size(cands[0]['part_type'])}"
            on = ""
            if g.get("on"):
                base = [p for p in parts if p["shape"] == g["on"]]
                on = base[0]["id"] if len(base) == 1 else "?"
            out.append(types.SimpleNamespace(part_id=pid, target_seat=seat, on=on, pose=g.get("pose") or ""))
        return out
    return route


def main(argv: list[str]) -> None:
    suite, tree = argv[0], argv[1]
    if "--posefit" in argv:
        sys.path.insert(0, argv[argv.index("--posefit") + 1])
        route = importlib.import_module("task_router").route_task_detailed
    else:
        route = bind_rc_v1(tree)
    fake = types.ModuleType("policy.posefit.task_router")
    fake.route_task_detailed = route
    sys.modules.setdefault("policy", types.ModuleType("policy"))
    sys.modules["policy.posefit"] = types.ModuleType("policy.posefit")
    sys.modules["policy.posefit.task_router"] = fake
    sys.path.insert(0, suite)
    stress = importlib.import_module("test_router_stress")
    cases = stress.build_cases()
    ok, by_ok, by_tot, fails = 0, Counter(), Counter(), []
    for c in cases:
        by_tot[c.group] += 1
        try:
            got = [stress._norm_goal(g) for g in route(c.instruction, None, stress._make_parts(c.parts),
                                                        stress._NOMINAL_SEATS)]
        except Exception as e:  # a crash is a failure
            got = [("error", repr(e)[:60], "", "")]
        good = got == c.expected if c.ordered else sorted(got) == sorted(c.expected)
        ok += good
        by_ok[c.group] += good
        if not good:
            fails.append((c.group, c.instruction, got))
    print(f"{Path(tree).name}: {ok}/{len(cases)}  " + "  ".join(f"{g} {by_ok[g]}/{by_tot[g]}" for g in sorted(by_tot)))
    if "-v" in argv:
        for g, t, got in fails:
            print(f"  [{g}] {t}\n     got {got}")


if __name__ == "__main__":
    main(sys.argv[1:])
