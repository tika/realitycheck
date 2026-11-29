"""Build local practice tasks from the public tabletop task grammar."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

BOLTS = {16: "bolt_m16x50", 24: "bolt_m24x70", 30: "bolt_m30x100"}
NUTS = {size: f"nut_m{size}" for size in (24, 30, 36)}
POSES = {"bolt": ["lying", "leaning", "standing"], "nut": ["lying", "on_edge"], "washer": ["lying"]}
PADS = [[0.69, -0.17], [0.67, -0.36], [0.88, -0.16]]
FAMILIES = ("tray", "bore", "pocket", "pair", "stand", "ring", "stack")


def piece(name, drawing, pad, pose=None):
    allowed = POSES[drawing.split("_")[0]]
    return {"id": name, "part": drawing, "spawn": {"xy": PADS[pad], "jitter": [0.017, 0.017],
            "yaw_jitter_deg": 90, "pose": pose or dict.fromkeys(allowed, 1)}}


def task(key, instruction, parts, goals, ordered=False, decoy=None):
    doc = {"task_id": key, "kind": "tabletop", "visibility": "public", "instruction": instruction,
           "parts": parts, "goals": goals, "ordered": ordered,
           "clutter": [{"part": p} for p in ("washer_m12", "nut_m16", "washer_m20")]}
    if decoy:
        name, drawing, seats = decoy
        parts.insert(1, piece(name, drawing, 1, "lying"))
        doc.update(spawn_swap=True, decoys=[{"part": name, "not_in": seats}])
    return doc


def matrix():
    tasks = []
    for size, drawing in {**{str(k): v for k, v in BOLTS.items()},
                          **{f"n{k}": v for k, v in NUTS.items()}, "w33": "washer_m33"}.items():
        family = drawing.split("_")[0]
        for pose in POSES[family]:
            alternatives = list(BOLTS.values()) if family == "bolt" else list(NUTS.values())
            decoy = None if family == "washer" else ("other", next(p for p in alternatives if p != drawing), ["tray"])
            tasks.append(task(f"tray_{size}_{pose}", f"Place the {drawing.replace('_', ' ')} in the tray.",
                              [piece("target", drawing, 0, pose)], [{"part": "target", "seat": "tray"}], decoy=decoy))
    for size, drawing in BOLTS.items():
        bolt = piece("small_bolt", drawing, 0)
        bore = {"part": "small_bolt", "seat": f"bore_m{size}"}
        other = next(p for p in BOLTS.values() if p != drawing)
        decoy = ("other_bolt", other, [f"bore_m{k}" for k in BOLTS])
        tasks.append(task(f"bore_{size}", f"Insert the M{size} bolt into its matching bore.", [bolt], [bore], decoy=decoy))
        tasks.append(task(f"stand_{size}", f"Stand the M{size} bolt on its head inside the tray.", [bolt],
                          [{"part": "small_bolt", "seat": "tray", "pose": "standing"}], decoy=("other_bolt", other, ["tray"])))
        for n, nut in NUTS.items():
            pocket = {"part": "nut", "seat": f"hex_m{n}"}
            for order in ("any", "bn", "nb"):
                first = f"insert the M{size} bolt into its bore"
                second = f"seat the M{n} nut in its pocket"
                if order == "nb":
                    first, second = second, first
                instruction = (first[0].upper() + first[1:]) + (" and " if order == "any" else ", then ") + second + "."
                tasks.append(task(f"pair_{size}_{n}_{order}", instruction, [bolt, piece("nut", nut, 2)],
                                  [pocket, bore] if order == "nb" else [bore, pocket], order != "any", decoy))
        if size in (24, 30):
            washer = piece("washer", "washer_m33", 2)
            tasks.append(task(f"ring_{size}", f"Place the M33 washer around the standing M{size} bolt.",
                              [piece("small_bolt", drawing, 0, "standing"), washer],
                              [{"part": "washer", "on": "small_bolt"}], decoy=("other_bolt", other, ["tray"])))
            tasks.append(task(f"stack_{size}", f"Centre the washer over the M{size} bore, then insert the M{size} bolt through it.",
                              [bolt, washer], [{"part": "washer", "seat": bore["seat"]}, dict(bore, on="washer")], True, decoy))
    for size, drawing in NUTS.items():
        tasks.append(task(f"pocket_{size}", f"Seat the M{size} nut in its matching pocket.",
                          [piece("nut", drawing, 0)], [{"part": "nut", "seat": f"hex_m{size}"}],
                          decoy=("other_nut", next(p for p in NUTS.values() if p != drawing), [f"hex_m{k}" for k in NUTS])))
    return {doc["task_id"]: doc for doc in tasks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    out = parser.parse_args().out
    out.mkdir(exist_ok=True, parents=True)
    for key, doc in matrix().items():
        (out / f"{key}.json").write_text(json.dumps(doc, indent=2) + "\n")
