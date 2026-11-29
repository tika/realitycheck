"""Fast (<1s, zero-MuJoCo) blind paraphrase & red-team router stress test for PoseFit.

Tests `policy.posefit.task_router.route_task_detailed` across:
  1. All 18 original red-team task phrasings (36 cases)
  2. 70+ original adversarial paraphrases (negations, exclusions, seat-first, comparative/median
     sizing, explicit order, synonyms like spacer/ring/screw/bin, multi-goal allocations)

Usage:
  python3 experiments/posefit/eval_suite/test_router_stress.py
"""
from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from policy.posefit.task_router import route_task_detailed
from suite_tasks import RED_TEAM_SPECS

# Pure-Python minimal part & seat tables (no cv2/mujoco needed for <1s router tests)
_PART_DIMS = {
    "bolt_m16x50": ("bolt", 0.050, 0.024, 0.0277),
    "bolt_m24x70": ("bolt", 0.070, 0.036, 0.0416),
    "bolt_m30x100": ("bolt", 0.100, 0.046, 0.0531),
    "nut_m24": ("nut", 0.019, 0.036, 0.0416),
    "nut_m30": ("nut", 0.024, 0.046, 0.0531),
    "nut_m36": ("nut", 0.029, 0.055, 0.0635),
    "washer_m33": ("washer", 0.005, 0.060, 0.060),
}

_NOMINAL_SEATS = {
    "tray": type("Seat", (), {"kind": "tray", "xy": (0.594, 0.0825), "diameter": 0.120, "across_flats": 0.120})(),
    "bore_m16": type("Seat", (), {"kind": "hole", "xy": (0.540, -0.050), "diameter": 0.020, "across_flats": 0.020})(),
    "bore_m24": type("Seat", (), {"kind": "hole", "xy": (0.590, -0.050), "diameter": 0.028, "across_flats": 0.028})(),
    "bore_m30": type("Seat", (), {"kind": "hole", "xy": (0.640, -0.050), "diameter": 0.035, "across_flats": 0.035})(),
    "hex_m24": type("Seat", (), {"kind": "hex_pocket", "xy": (0.540, -0.110), "diameter": 0.042, "across_flats": 0.041})(),
    "hex_m30": type("Seat", (), {"kind": "hex_pocket", "xy": (0.590, -0.110), "diameter": 0.052, "across_flats": 0.051})(),
    "hex_m36": type("Seat", (), {"kind": "hex_pocket", "xy": (0.640, -0.110), "diameter": 0.062, "across_flats": 0.060})(),
}


@dataclass
class StressCase:
    group: str
    scene_id: str
    instruction: str
    parts: list[tuple[str, str, tuple[float, float]]]  # (id, part_type, xy)
    expected: list[tuple[str, str, str, str]]          # (part_id, seat, on, pose)
    ordered: bool = False


def _make_parts(part_list: list[tuple[str, str, tuple[float, float]]]) -> list[dict]:
    out = []
    for pid, ptype, xy in part_list:
        shape, length, af, od = _PART_DIMS[ptype]
        out.append({
            "id": pid,
            "part_type": ptype,
            "shape": shape,
            "xy": xy,
            "length_m": length,
            "across_flats_m": af,
            "outer_diameter_m": od,
        })
    return out


def _norm_goal(g) -> tuple[str, str, str, str]:
    return (
        str(g.part_id or ""),
        str(g.target_seat or ""),
        str(g.on or ""),
        str(g.pose or ""),
    )


def build_cases() -> list[StressCase]:
    cases: list[StressCase] = []

    # 1. All 18 red-team tasks (2 phrasings each = 36 cases)
    for name, spec in RED_TEAM_SPECS.items():
        plist = [(p["id"], p["part"], tuple(p["spawn"]["xy"])) for p in spec["parts"]]
        exp = [
            (g["part"], g.get("seat", ""), g.get("on", ""), g.get("pose", ""))
            for g in spec["goals"]
        ]
        for instr in spec["instructions"]:
            cases.append(StressCase(
                group="redteam_tasks",
                scene_id=name,
                instruction=instr,
                parts=plist,
                expected=exp,
                ordered=bool(spec.get("ordered", False)),
            ))

    # 2. Original adversarial paraphrases across core & hidden scenes
    p_fixture = [("b16", "bolt_m16x50", (0.64, -0.28)), ("b24", "bolt_m24x70", (0.64, -0.46)), ("n30", "nut_m30", (0.82, -0.22))]
    p_3bolts = [("b16", "bolt_m16x50", (0.64, -0.16)), ("b24", "bolt_m24x70", (0.64, -0.34)), ("b30", "bolt_m30x100", (0.85, -0.24))]
    p_3nuts = [("n24", "nut_m24", (0.76, -0.14)), ("n30", "nut_m30", (0.78, -0.30)), ("n36", "nut_m36", (0.88, -0.20))]
    p_stack30 = [("w33", "washer_m33", (0.80, -0.16)), ("b30", "bolt_m30x100", (0.66, -0.28))]
    p_ring30 = [("b30", "bolt_m30x100", (0.66, -0.26)), ("w33", "washer_m33", (0.84, -0.16))]
    p_stand30 = [("b30", "bolt_m30x100", (0.68, -0.26))]
    p_m24_m36 = [("b24", "bolt_m24x70", (0.66, -0.16)), ("b16", "bolt_m16x50", (0.66, -0.34)), ("n36", "nut_m36", (0.84, -0.22))]

    extra = [
        # Negations & exclusions
        ("negation", "pub_fix", "Insert the smaller bolt into its hole, leave the longer bolt on the table, and seat the nut in its pocket.", p_fixture, [("b16", "bore_m16", "", ""), ("n30", "hex_m30", "", "")], False),
        ("negation", "pub_fix", "Do not touch the M24 bolt. Put the M16 bolt in its bore and the nut in its hex pocket.", p_fixture, [("b16", "bore_m16", "", ""), ("n30", "hex_m30", "", "")], False),
        ("negation", "pub_fix", "The longer bolt stays on the table; fit the shorter bolt in its bore and the nut in its hex pocket.", p_fixture, [("b16", "bore_m16", "", ""), ("n30", "hex_m30", "", "")], False),
        ("negation", "nut_tray", "Put the nut in the tray, not in a pocket.", [("n30", "nut_m30", (0.80, -0.22))], [("n30", "tray", "", "")], False),
        ("negation", "m24_m36", "Leave the M16 bolt where it is, insert the M24 bolt into bore_m24, and seat the M36 nut in hex_m36.", p_m24_m36, [("b24", "bore_m24", "", ""), ("n36", "hex_m36", "", "")], False),
        # Seat-first & terse phrasings
        ("seat_first", "pub_fix", "Matching bore for the smaller bolt, matching hex pocket for the nut.", p_fixture, [("b16", "bore_m16", "", ""), ("n30", "hex_m30", "", "")], False),
        ("seat_first", "pub_fix", "Fill the hex pocket with the nut and the matching hole with the shorter bolt.", p_fixture, [("n30", "hex_m30", "", ""), ("b16", "bore_m16", "", "")], False),
        ("seat_first", "tray_b", "The bolt goes in the tray.", p_stand30, [("b30", "tray", "", "")], False),
        ("seat_first", "tray_w", "Tray for the M33 washer.", [("w33", "washer_m33", (0.76, -0.22))], [("w33", "tray", "", "")], False),
        # Comparative / median / hyphenated size words
        ("sizing", "3bolts", "Insert the mid-length bolt into the hole sized for it.", p_3bolts, [("b24", "bore_m24", "", "")], False),
        ("sizing", "3bolts", "Put the 24-millimetre bolt in its matching bore.", p_3bolts, [("b24", "bore_m24", "", "")], False),
        ("sizing", "3bolts", "Insert the littlest bolt into its matching hole.", p_3bolts, [("b16", "bore_m16", "", "")], False),
        ("sizing", "3bolts", "Seat the longest bolt into the largest bore.", p_3bolts, [("b30", "bore_m30", "", "")], False),
        ("sizing", "3nuts", "Place the middle-sized nut in the middle hex pocket.", p_3nuts, [("n30", "hex_m30", "", "")], False),
        ("sizing", "3nuts", "Put the biggest nut into its matching hex pocket.", p_3nuts, [("n36", "hex_m36", "", "")], False),
        ("sizing", "3nuts", "Seat the 36-millimetre nut in its pocket.", p_3nuts, [("n36", "hex_m36", "", "")], False),
        # Washer-bolt stack synonyms
        ("stack", "stack30", "Position the spacer over the M30 opening, then thread the M30 screw through the spacer.", p_stack30, [("w33", "bore_m30", "", ""), ("b30", "bore_m30", "w33", "")], True),
        ("stack", "stack30", "Cover the M30 hole with the flat ring, then insert the M30 bolt through it.", p_stack30, [("w33", "bore_m30", "", ""), ("b30", "bore_m30", "w33", "")], True),
        ("stack", "stack30", "Insert the M30 bolt into bore_m30 with the washer underneath its head.", p_stack30, [("w33", "bore_m30", "", ""), ("b30", "bore_m30", "w33", "")], True),
        ("stack", "stack30", "Center the M33 washer on the largest hole, then drop the M30 bolt through the washer.", p_stack30, [("w33", "bore_m30", "", ""), ("b30", "bore_m30", "w33", "")], True),
        # Ring toss synonyms
        ("ring", "ring30", "Encircle the standing M30 bolt with the M33 washer.", p_ring30, [("w33", "", "b30", "")], False),
        ("ring", "ring30", "Slide the flat ring over the shank of the upright bolt without tipping it.", p_ring30, [("w33", "", "b30", "")], False),
        ("ring", "ring30", "Drop the spacer onto the standing bolt's shank without nudging it.", p_ring30, [("w33", "", "b30", "")], False),
        ("ring", "ring30", "Loop the M33 washer around the vertical bolt.", p_ring30, [("w33", "", "b30", "")], False),
        # Stand-in-tray synonyms
        ("stand", "stand30", "Set the M30 bolt upside down in the bin.", p_stand30, [("b30", "tray", "", "standing")], False),
        ("stand", "stand30", "Balance the bolt vertically on its hex head inside the tray.", p_stand30, [("b30", "tray", "", "standing")], False),
        ("stand", "stand30", "Stand the bolt head-down with shank pointing up in the tray.", p_stand30, [("b30", "tray", "", "standing")], False),
        # Ordering
        ("order", "pub_fix", "First seat the nut in its hex pocket; after that, insert the smaller bolt into its matching hole.", p_fixture, [("n30", "hex_m30", "", ""), ("b16", "bore_m16", "", "")], True),
        ("order", "m24_m36", "Insert the larger bolt into its bore first, then seat the nut in its matching hex pocket.", p_m24_m36, [("b24", "bore_m24", "", ""), ("n36", "hex_m36", "", "")], True),
        ("order", "pub_fix", "Seat the nut in its pocket after inserting the smaller bolt into its bore.", p_fixture, [("b16", "bore_m16", "", ""), ("n30", "hex_m30", "", "")], True),
    ]
    for grp, sid, instr, plist, exp, ordered in extra:
        cases.append(StressCase(grp, sid, instr, plist, exp, ordered))
    return cases


def main() -> int:
    seats = _NOMINAL_SEATS
    cases = build_cases()
    passed = 0
    by_group_ok: Counter = Counter()
    by_group_tot: Counter = Counter()
    fails: list[tuple[StressCase, list[tuple[str, str, str, str]]]] = []

    for c in cases:
        by_group_tot[c.group] += 1
        got_raw = route_task_detailed(c.instruction, None, _make_parts(c.parts), seats)
        got = [_norm_goal(g) for g in got_raw]
        if c.ordered:
            ok = (got == c.expected)
        else:
            ok = (sorted(got) == sorted(c.expected))
        if ok:
            passed += 1
            by_group_ok[c.group] += 1
        else:
            fails.append((c, got))

    print(f"=== BLIND ROUTER STRESS SUITE: {passed}/{len(cases)} ({100.0 * passed / len(cases):.1f}%) ===")
    for grp in sorted(by_group_tot):
        print(f"  {grp:16s}: {by_group_ok[grp]:2d}/{by_group_tot[grp]:2d}")
    if fails:
        print(f"\n--- Failures ({len(fails)}) ---")
        for c, got in fails:
            print(f"  [{c.group}:{c.scene_id}] {c.instruction}")
            print(f"    expected (ordered={c.ordered}): {c.expected}")
            print(f"    got                        : {got}")
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
