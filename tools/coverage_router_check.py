#!/usr/bin/env python3
"""Offline router check: every phrasing of the chosen cells through PoseFit's task_router.route_task_detailed.

  ~/Desktop/hackathons/rc-venv/bin/python tools/coverage_router_check.py <policy tree> [--suite ring2] [--cells a,b]

The detected parts are the cell's own parts with the kit's dimensions, the spawn pose and the spawn-region centre
(what a perfect survey would report), the seats the engine's nominal fixture seats, goal images none (as the
controller calls it). A phrasing passes when the routed goals are exactly the cell's goals: same parts, seats and
'on' targets, in the cell's goal order (order is reported separately for unordered cells). No engine runs: only
the engine's kit / fixture tables are imported.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENGINE = Path("~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine").expanduser()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("tree")
    ap.add_argument("--suite", default="")
    ap.add_argument("--cells", default="")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    sys.path[:0] = [str(Path(a.tree).expanduser()), str(ENGINE)]
    from rc_engine.tasks import tabletop
    from rc_engine.tasks.fixture import SEATS
    from policy.posefit.task_router import route_task_detailed

    cells = json.loads((ROOT / "coverage" / "cells.json").read_text())
    want = set(a.cells.split(",")) if a.cells else None
    out, bad = [], 0
    for c in cells:
        if (a.suite and c.get("suite") != a.suite) or (want and c["cell"] not in want):
            continue
        task = json.loads((ROOT / "coverage" / "tasks" / f"{c['cell']}.json").read_text())
        det = []
        for p in task["parts"]:
            k = tabletop.KIT[p["part"]]
            xy = tabletop._shifted(tuple(p["spawn"]["xy"]))
            pose = p["spawn"]["pose"] if isinstance(p["spawn"]["pose"], str) else next(iter(p["spawn"]["pose"]))
            det.append({"id": p["id"], "part_type": k.part_id, "shape": k.shape, "pos": [xy[0], xy[1], 0.02],
                        "xy": [xy[0], xy[1]], "diameter_m": k.diameter, "length_m": k.length,
                        "across_flats_m": k.across_flats, "outer_diameter_m": k.outer_diameter, "pose": pose})
        truth = [(g["part"], g.get("seat", ""), g.get("on", "")) for g in task["goals"]]
        for text in task["instructions"]:
            text = text if isinstance(text, str) else text["text"]
            try:
                rg = route_task_detailed(text, None, det, SEATS, base_xy=(0.0, 0.0))
                got = [(g.part_id, g.target_seat or "", g.on or "") for g in rg]
                err = ""
            except Exception as exc:  # noqa: BLE001
                got, err = [], f"{type(exc).__name__}: {exc}"
            exact = got == truth
            same_set = sorted(got) == sorted(truth)
            verdict = "OK" if exact else ("ORDER" if same_set else "WRONG")
            if verdict == "ORDER" and not task.get("ordered"):
                verdict = "OK (unordered, other order)"
            bad += verdict == "WRONG" or (verdict == "ORDER")
            out.append({"cell": c["cell"], "instruction": text, "verdict": verdict, "routed": got, "truth": truth,
                        "error": err})
    for r in out:
        if not r["verdict"].startswith("OK"):
            print(f"{r['verdict']:6s} {r['cell']}: {r['instruction']}\n       routed {r['routed']}  truth {r['truth']} {r['error']}")
    print(f"{len(out)} phrasings, {bad} not routed exactly as intended")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
