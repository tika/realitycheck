"""Original 24-task Red-Team Eval Suite for Reality Check PoseFit.

Covers:
  - 6 Core Tasks (P1, P2 public + H1..H4 core hidden patterns)
  - 18 Original Red-Team Hidden-Style Tasks spanning:
      * 1-to-4 goals, ordered & unordered
      * Shortest / middle / longest bolt & nut selection with decoys
      * 3-bolt descending bore insertion & 2-nut pocket seating
      * Mixed tray + bore + pocket allocations
      * Washer-over-bore + nut / bolt-through-washer + nut combos
      * Standing M16/M24/M30 in tray & far-side spawns
      * Two identical parts to tray & 4-part full-kit allocations
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

PROXIES_DIR = Path(__file__).resolve().parent.parent / "hidden_proxies"

CORE_6_SPECS: list[tuple[str, str, Any]] = [
    ("P1", "core", "bolt_to_tray"),
    ("P2", "core", "bolt_and_nut_to_fixture"),
    ("H1", "core", str(PROXIES_DIR / "h1_washer_bolt_stack.json")),
    ("H2", "core", str(PROXIES_DIR / "h2_washer_on_bolt.json")),
    ("H3", "core", str(PROXIES_DIR / "h3_stand_bolt_tray.json")),
    ("H4", "core", str(PROXIES_DIR / "h1_m24_and_m36.json")),
]

# 18 original red-team task JSON dicts (valid TabletopEnv specs, <= 4 task parts, safe spawns)
RED_TEAM_SPECS: dict[str, dict[str, Any]] = {
    "RT01_shortest_bolt": {
        "task_id": "rt01_shortest_bolt",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "1",
        "instructions": [
            "Insert only the shortest of the three bolts into its matching bore; leave the other two on the table.",
            "Leave the medium and long bolts untouched and fit the shortest bolt into the hole sized for it.",
        ],
        "parts": [
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.76, -0.14], "jitter": [0.02, 0.02], "yaw_deg": 15, "yaw_jitter_deg": 45}},
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.64, -0.34], "jitter": [0.02, 0.02], "yaw_deg": 80, "yaw_jitter_deg": 45, "pose": {"lying": 3, "leaning": 1}}},
            {"id": "b30", "part": "bolt_m30x100", "spawn": {"xy": [0.86, -0.28], "jitter": [0.02, 0.02], "yaw_deg": -20, "yaw_jitter_deg": 45}},
        ],
        "goals": [{"part": "b16", "seat": "bore_m16"}],
        "decoys": [
            {"part": "b24", "not_in": ["bore_m16", "bore_m24", "bore_m30"]},
            {"part": "b30", "not_in": ["bore_m16", "bore_m24", "bore_m30"]},
        ],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT02_middle_bolt": {
        "task_id": "rt02_middle_bolt",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "2",
        "instructions": [
            "Pick the middle-sized bolt and insert it into its matching bore; do not move the other bolts.",
            "Seat the bolt that is neither the shortest nor the longest into the bore that fits it.",
        ],
        "parts": [
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.64, -0.16], "jitter": [0.02, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 45}},
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.66, -0.36], "jitter": [0.02, 0.02], "yaw_deg": 30, "yaw_jitter_deg": 45}},
            {"id": "b30", "part": "bolt_m30x100", "spawn": {"xy": [0.85, -0.22], "jitter": [0.02, 0.02], "yaw_deg": -15, "yaw_jitter_deg": 45}},
        ],
        "goals": [{"part": "b24", "seat": "bore_m24"}],
        "decoys": [
            {"part": "b16", "not_in": ["bore_m16", "bore_m24", "bore_m30"]},
            {"part": "b30", "not_in": ["bore_m16", "bore_m24", "bore_m30"]},
        ],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT03_three_bolts_ordered": {
        "task_id": "rt03_three_bolts_ordered",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "3",
        "instructions": [
            "Insert all three bolts into their matching bores from longest to shortest.",
            "Seat the M30 bolt in bore_m30 first, then the M24 bolt in bore_m24, then the M16 bolt in bore_m16.",
        ],
        "parts": [
            {"id": "b30", "part": "bolt_m30x100", "spawn": {"xy": [0.86, -0.25], "jitter": [0.02, 0.02], "yaw_deg": 10, "yaw_jitter_deg": 35}},
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.65, -0.34], "jitter": [0.02, 0.02], "yaw_deg": -20, "yaw_jitter_deg": 35}},
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.65, -0.14], "jitter": [0.02, 0.02], "yaw_deg": 40, "yaw_jitter_deg": 35}},
        ],
        "goals": [
            {"part": "b30", "seat": "bore_m30"},
            {"part": "b24", "seat": "bore_m24"},
            {"part": "b16", "seat": "bore_m16"},
        ],
        "ordered": True,
        "spawn_swap": True,
    },
    "RT04_smallest_nut": {
        "task_id": "rt04_smallest_nut",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "4",
        "instructions": [
            "Seat the smallest nut in its matching hex pocket and leave the other two nuts on the table.",
            "Of the three nuts, place only the M24 nut into its matching hex pocket.",
        ],
        "parts": [
            {"id": "n24", "part": "nut_m24", "spawn": {"xy": [0.76, -0.14], "jitter": [0.02, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 60, "pose": {"lying": 3, "on_edge": 1}}},
            {"id": "n30", "part": "nut_m30", "spawn": {"xy": [0.78, -0.30], "jitter": [0.02, 0.02], "yaw_deg": 20, "yaw_jitter_deg": 60}},
            {"id": "n36", "part": "nut_m36", "spawn": {"xy": [0.89, -0.20], "jitter": [0.02, 0.02], "yaw_deg": 40, "yaw_jitter_deg": 60}},
        ],
        "goals": [{"part": "n24", "seat": "hex_m24"}],
        "decoys": [
            {"part": "n30", "not_in": ["hex_m24", "hex_m30", "hex_m36"]},
            {"part": "n36", "not_in": ["hex_m24", "hex_m30", "hex_m36"]},
        ],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT05_two_nuts_pockets": {
        "task_id": "rt05_two_nuts_pockets",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "1",
        "instructions": [
            "Seat both the M30 nut and the M36 nut in their matching hex pockets.",
            "Put each nut into the hex pocket that matches its size.",
        ],
        "clutter": [{"part": "washer_m12"}, {"part": "washer_m16"}],
        "parts": [
            {"id": "n30", "part": "nut_m30", "spawn": {"xy": [0.74, -0.16], "jitter": [0.025, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 60, "pose": {"lying": 3, "on_edge": 1}}},
            {"id": "n36", "part": "nut_m36", "spawn": {"xy": [0.84, -0.28], "jitter": [0.025, 0.02], "yaw_deg": 15, "yaw_jitter_deg": 60, "pose": {"lying": 3, "on_edge": 1}}},
        ],
        "goals": [
            {"part": "n30", "seat": "hex_m30"},
            {"part": "n36", "seat": "hex_m36"},
        ],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT06_m30_bolt_m24_nut": {
        "task_id": "rt06_m30_bolt_m24_nut",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "2",
        "instructions": [
            "Insert the M30 bolt into its matching hole and seat the M24 nut in its matching hex pocket.",
            "Put the bolt in the largest bore and the nut in the smallest hex pocket.",
        ],
        "clutter": [{"part": "washer_m16"}, {"part": "washer_m20"}],
        "parts": [
            {"id": "b30", "part": "bolt_m30x100", "spawn": {"xy": [0.68, -0.28], "jitter": [0.025, 0.025], "yaw_deg": 0, "yaw_jitter_deg": 45, "pose": {"lying": 3, "leaning": 1}}},
            {"id": "n24", "part": "nut_m24", "spawn": {"xy": [0.86, -0.16], "jitter": [0.025, 0.025], "yaw_deg": 0, "yaw_jitter_deg": 60, "pose": {"lying": 3, "on_edge": 1}}},
        ],
        "goals": [
            {"part": "b30", "seat": "bore_m30"},
            {"part": "n24", "seat": "hex_m24"},
        ],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT07_large_bolt_tray_small_bore": {
        "task_id": "rt07_large_bolt_tray_small_bore",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "3",
        "instructions": [
            "Put the longer bolt in the tray and insert the shorter bolt into its matching bore.",
            "Tray for the M30 bolt, matching bore for the M16 bolt.",
        ],
        "parts": [
            {"id": "b30", "part": "bolt_m30x100", "spawn": {"xy": [0.68, -0.32], "jitter": [0.025, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 45}},
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.68, -0.14], "jitter": [0.025, 0.02], "yaw_deg": 20, "yaw_jitter_deg": 45}},
        ],
        "goals": [
            {"part": "b30", "seat": "tray"},
            {"part": "b16", "seat": "bore_m16"},
        ],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT08_small_bolt_tray_large_bore": {
        "task_id": "rt08_small_bolt_tray_large_bore",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "4",
        "instructions": [
            "Insert the longer bolt into the widest bore and drop the shorter bolt in the tray.",
            "The M30 bolt stands in its bore; the M16 bolt goes into the tray.",
        ],
        "parts": [
            {"id": "b30", "part": "bolt_m30x100", "spawn": {"xy": [0.68, -0.16], "jitter": [0.025, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 45}},
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.68, -0.34], "jitter": [0.025, 0.02], "yaw_deg": 25, "yaw_jitter_deg": 45}},
        ],
        "goals": [
            {"part": "b30", "seat": "bore_m30"},
            {"part": "b16", "seat": "tray"},
        ],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT09_nut_tray_bolt_bore": {
        "task_id": "rt09_nut_tray_bolt_bore",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "1",
        "instructions": [
            "Drop the nut in the tray, then insert the M24 bolt into its matching hole.",
            "Put the nut in the tray (not in a pocket) and fit the bolt into its bore.",
        ],
        "parts": [
            {"id": "n30", "part": "nut_m30", "spawn": {"xy": [0.84, -0.16], "jitter": [0.025, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 60}},
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.66, -0.28], "jitter": [0.025, 0.02], "yaw_deg": 10, "yaw_jitter_deg": 45}},
        ],
        "goals": [
            {"part": "n30", "seat": "tray"},
            {"part": "b24", "seat": "bore_m24"},
        ],
        "ordered": True,
        "spawn_swap": True,
    },
    "RT10_washer_bore_only": {
        "task_id": "rt10_washer_bore_only",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "2",
        "instructions": [
            "Center the M33 washer flat over the M24 bore.",
            "Place the washer flat over the middle-sized hole on the fixture.",
        ],
        "clutter": [{"part": "nut_m12"}, {"part": "nut_m16"}],
        "parts": [
            {"id": "w33", "part": "washer_m33", "spawn": {"xy": [0.76, -0.24], "jitter": [0.03, 0.03], "yaw_deg": 0, "yaw_jitter_deg": 30}},
        ],
        "goals": [{"part": "w33", "seat": "bore_m24"}],
        "ordered": False,
    },
    "RT11_washer_bore_and_nut": {
        "task_id": "rt11_washer_bore_and_nut",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "3",
        "instructions": [
            "Place the washer flat over the M30 bore and seat the M36 nut in its matching hex pocket.",
            "Cover the largest bore with the M33 washer, then seat the nut in its hex pocket.",
        ],
        "parts": [
            {"id": "w33", "part": "washer_m33", "spawn": {"xy": [0.70, -0.26], "jitter": [0.025, 0.025], "yaw_deg": 0, "yaw_jitter_deg": 30}},
            {"id": "n36", "part": "nut_m36", "spawn": {"xy": [0.85, -0.18], "jitter": [0.025, 0.025], "yaw_deg": 0, "yaw_jitter_deg": 60}},
        ],
        "goals": [
            {"part": "w33", "seat": "bore_m30"},
            {"part": "n36", "seat": "hex_m36"},
        ],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT12_stack_m24_ordered": {
        "task_id": "rt12_stack_m24_ordered",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "4",
        "instructions": [
            "Lay the M33 washer flat over the M24 bore, then insert the M24 bolt through the washer into that bore.",
            "First center the spacer on the middle hole, then thread the M24 bolt through it.",
        ],
        "parts": [
            {"id": "w33", "part": "washer_m33", "spawn": {"xy": [0.82, -0.16], "jitter": [0.025, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 30}},
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.66, -0.28], "jitter": [0.025, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 45}},
        ],
        "goals": [
            {"part": "w33", "seat": "bore_m24"},
            {"part": "b24", "seat": "bore_m24", "on": "w33"},
        ],
        "ordered": True,
        "spawn_swap": True,
    },
    "RT13_stack_then_nut": {
        "task_id": "rt13_stack_then_nut",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "1",
        "instructions": [
            "Place the washer flat over the M30 bore, insert the M30 bolt through the washer, and then seat the M30 nut in its hex pocket.",
            "Stack the M30 bolt through the M33 washer at bore_m30 first; after that seat the nut in hex_m30.",
        ],
        "parts": [
            {"id": "w33", "part": "washer_m33", "spawn": {"xy": [0.80, -0.14], "jitter": [0.02, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 30}},
            {"id": "b30", "part": "bolt_m30x100", "spawn": {"xy": [0.66, -0.30], "jitter": [0.02, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 40}},
            {"id": "n30", "part": "nut_m30", "spawn": {"xy": [0.86, -0.28], "jitter": [0.02, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 60}},
        ],
        "goals": [
            {"part": "w33", "seat": "bore_m30"},
            {"part": "b30", "seat": "bore_m30", "on": "w33"},
            {"part": "n30", "seat": "hex_m30"},
        ],
        "ordered": True,
        "spawn_swap": False,
    },
    "RT14_stand_m16_tray": {
        "task_id": "rt14_stand_m16_tray",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "2",
        "instructions": [
            "Stand the M16 bolt upright on its head inside the tray.",
            "Set the short bolt vertically on its hex head in the tray.",
        ],
        "parts": [
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.68, -0.26], "jitter": [0.03, 0.03], "yaw_deg": 0, "yaw_jitter_deg": 45}},
        ],
        "goals": [{"part": "b16", "seat": "tray", "pose": "standing"}],
        "ordered": False,
    },
    "RT15_stand_m24_with_decoy": {
        "task_id": "rt15_stand_m24_with_decoy",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "3",
        "instructions": [
            "Stand the longer bolt upright on its head in the tray; leave the shorter bolt on the table.",
            "Set only the M24 bolt vertically on its head inside the tray and do not touch the M16 bolt.",
        ],
        "parts": [
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.68, -0.18], "jitter": [0.025, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 45}},
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.68, -0.36], "jitter": [0.025, 0.02], "yaw_deg": 20, "yaw_jitter_deg": 45}},
        ],
        "goals": [{"part": "b24", "seat": "tray", "pose": "standing"}],
        "decoys": [{"part": "b16", "not_in": ["tray", "bore_m16", "bore_m24", "bore_m30"]}],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT16_two_bolts_tray": {
        "task_id": "rt16_two_bolts_tray",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "4",
        "instructions": [
            "Place both bolts in the tray; leave the nut on the table.",
            "Move the M16 bolt and the M24 bolt into the tray and do not touch the nut.",
        ],
        "parts": [
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.65, -0.16], "jitter": [0.02, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 45}},
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.65, -0.34], "jitter": [0.02, 0.02], "yaw_deg": 20, "yaw_jitter_deg": 45}},
            {"id": "n30", "part": "nut_m30", "spawn": {"xy": [0.85, -0.24], "jitter": [0.02, 0.02], "yaw_deg": 0, "yaw_jitter_deg": 60}},
        ],
        "goals": [
            {"part": "b16", "seat": "tray"},
            {"part": "b24", "seat": "tray"},
        ],
        "decoys": [{"part": "n30", "not_in": ["tray", "hex_m24", "hex_m30", "hex_m36"]}],
        "ordered": False,
        "spawn_swap": True,
    },
    "RT17_ring_toss_m24": {
        "task_id": "rt17_ring_toss_m24",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "1",
        "instructions": [
            "Drop the M33 washer around the shank of the standing M24 bolt without tipping it over.",
            "Encircle the upright bolt with the washer without knocking it over.",
        ],
        "parts": [
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.66, -0.26], "jitter": [0.025, 0.025], "yaw_deg": 0, "yaw_jitter_deg": 30, "pose": "standing"}},
            {"id": "w33", "part": "washer_m33", "spawn": {"xy": [0.84, -0.16], "jitter": [0.025, 0.025], "yaw_deg": 0, "yaw_jitter_deg": 30}},
        ],
        "goals": [{"part": "w33", "on": "b24"}],
        "ordered": False,
    },
    "RT18_four_part_mixed": {
        "task_id": "rt18_four_part_mixed",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "2",
        "instructions": [
            "Insert the M16 bolt into bore_m16, insert the M24 bolt into bore_m24, seat the M30 nut in hex_m30, and put the washer in the tray.",
            "Put each bolt in its matching bore, seat the nut in its matching hex pocket, and drop the M33 washer in the tray.",
        ],
        "parts": [
            {"id": "b16", "part": "bolt_m16x50", "spawn": {"xy": [0.63, -0.14], "jitter": [0.015, 0.015], "yaw_deg": 0, "yaw_jitter_deg": 35}},
            {"id": "b24", "part": "bolt_m24x70", "spawn": {"xy": [0.63, -0.34], "jitter": [0.015, 0.015], "yaw_deg": 15, "yaw_jitter_deg": 35}},
            {"id": "n30", "part": "nut_m30", "spawn": {"xy": [0.83, -0.14], "jitter": [0.015, 0.015], "yaw_deg": 0, "yaw_jitter_deg": 60}},
            {"id": "w33", "part": "washer_m33", "spawn": {"xy": [0.83, -0.30], "jitter": [0.015, 0.015], "yaw_deg": 0, "yaw_jitter_deg": 30}},
        ],
        "goals": [
            {"part": "b16", "seat": "bore_m16"},
            {"part": "b24", "seat": "bore_m24"},
            {"part": "n30", "seat": "hex_m30"},
            {"part": "w33", "seat": "tray"},
        ],
        "ordered": False,
        "spawn_swap": False,
    },
}


def all_suite_tasks() -> list[tuple[str, str, Any]]:
    out = list(CORE_6_SPECS)
    for k, spec in RED_TEAM_SPECS.items():
        out.append((k, "redteam", spec))
    return out
