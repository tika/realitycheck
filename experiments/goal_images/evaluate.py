"""Score the goal reader (and the instruction parser) against the task files' true goals.

    uv run --quiet --no-project --python 3.12 --with numpy --with opencv-python-headless python evaluate.py \
        --data <scenes> --tasks <dir> [--tasks <dir>] [--export <policy export>] [--out <folder>]

A scene folder holds now-<view>.jpg, goal-<view>.jpg, meta.json (task, seed, instruction, variant) and
calib.json (fixture pose and cameras as the policy computes them at its first look).
The task id is used only to look the truth up, never by the reader.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

if "--detector" in sys.argv:      # score with another build of fallback_detect (the one inside a policy export)
    sys.path.insert(0, sys.argv[sys.argv.index("--detector") + 1])
sys.path.insert(1, str(Path(__file__).resolve().parent))
import goal_reader as gr  # noqa: E402

VIEWS = ("wrist", "left", "right")


def load_tasks(folders: list[Path]) -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text()) for folder in folders for p in sorted(folder.glob("*.json"))}


def scene_def(task: dict, variant: int) -> dict:
    """The parts, goals and instruction texts of the variant a seed drew."""
    scene = task["variants"][variant] if task.get("variants") else task
    texts = scene.get("instructions") or task.get("instructions") or [task.get("instruction", "")]
    texts = [t["text"] if isinstance(t, dict) else t for t in texts]
    return {"parts": {p["id"]: p["part"] for p in scene["parts"]}, "goals": scene["goals"],
            "ordered": bool(task.get("ordered")), "texts": [t for t in texts if t]}


def truth_keys(scene: dict) -> list[tuple]:
    """Each true goal as (part id, seat, pose, part id it rests on): the reader's Goal.key()."""
    ids = scene["parts"]
    return [(ids[g["part"]], g.get("seat", ""), g.get("pose", ""), ids[g["on"]] if g.get("on") else "") for g in scene["goals"]]


def _jpeg(img: np.ndarray, quality: int) -> np.ndarray:
    return cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])[1], cv2.IMREAD_COLOR)


def _gamma(img: np.ndarray, g: float) -> np.ndarray:
    return cv2.LUT(img, np.array([255.0 * (i / 255.0) ** g for i in range(256)]).clip(0, 255).astype(np.uint8))


# Synthetic stress on recorded pairs: name -> (change to both pictures, extra change to the goal picture only).
STRESS = {
    "dark": (lambda im: cv2.convertScaleAbs(im, alpha=0.6), None),
    "bright": (lambda im: cv2.convertScaleAbs(im, alpha=1.4), None),
    "gamma0.7": (lambda im: _gamma(im, 0.7), None),
    "gamma1.5": (lambda im: _gamma(im, 1.5), None),
    "cast": (lambda im: np.clip(im.astype(np.float32) * (0.85, 1.0, 1.15), 0, 255).astype(np.uint8), None),   # warm: less blue, more red
    "jpeg60": (lambda im: _jpeg(im, 60), None),
    "shift2": (lambda im: im, lambda im: cv2.warpAffine(im, np.float32([[1, 0, 2], [0, 1, 0]]), (im.shape[1], im.shape[0]),
                                                        borderMode=cv2.BORDER_REPLICATE)),
}


def stressed(scene: dict, name: str) -> dict:
    both, goal_only = STRESS[name]
    now = {v: both(im) for v, im in scene["now"].items()}
    goal = {v: (goal_only(both(im)) if goal_only else both(im)) for v, im in scene["goal"].items()}
    return {**scene, "now": now, "goal": goal}


def load_scene(folder: Path) -> dict:
    meta = json.loads((folder / "meta.json").read_text())
    calib = json.loads((folder / "calib.json").read_text()) if (folder / "calib.json").is_file() else {}
    cams = {}
    for name, c in (calib.get("cameras") or {}).items():
        fovy = math.degrees(2 * math.atan((c["h"] / 2) / c["f"]))
        cams[name] = gr.fd.SimpleCamera(c["pos"], np.asarray(c["rot"]).reshape(3, 3), fovy, c["w"], c["h"])
    now = {v: cv2.imread(str(folder / f"now-{v}.jpg")) for v in VIEWS if (folder / f"now-{v}.jpg").is_file()}
    goal = {v: cv2.imread(str(folder / f"goal-{v}.jpg")) for v in VIEWS if (folder / f"goal-{v}.jpg").is_file()}
    variant = int(((meta.get("reset") or {}).get("goal_metadata") or {}).get("variant") or 0)
    return {"name": folder.name, "task": meta["task"], "seed": meta["seed"], "instruction": meta["instruction"],
            "variant": variant, "now": now, "goal": goal, "cameras": cams, "fixture": calib.get("fixture")}


def family(task: str) -> str:
    head = task.split("_")[0]
    return head if head in ("bore", "pocket", "pair", "stack", "ring", "stand", "tray") else "public:" + task


def compare(found: list[tuple], truth: list[tuple], ordered: bool) -> dict:
    hit = [k for k in truth if k in found]
    parts = {k[0] for k in found}
    return {"exact": sorted(found) == sorted(truth), "in_order": found == truth or not ordered,
            "goals_right": len(hit), "goals": len(truth), "extra": len([k for k in found if k not in truth]),
            "part_right": sum(1 for k in truth if k[0] in parts),
            "seat_right": sum(1 for k in truth if any(f[0] == k[0] and f[1] == k[1] for f in found))}


# ------------------------------------------------------------------ the instruction parser, for comparison
def parser_keys(text: str, scene: dict, parse_goals, supported, seat_for) -> list[tuple] | None:
    """What the policy would do from the words alone, given perfect perception of the scene's parts:
    each parsed goal resolved to a part id and a seat as policy.py does. None: no goals parsed."""
    goals = [g for g in parse_goals(text) if supported(g)]
    if not goals:
        return None
    ids = list(scene["parts"].values())
    mm = lambda pid: int(pid.split("_m")[1].split("x")[0])  # noqa: E731
    out = []
    for g in goals:
        cands = [p for p in ids if p.startswith(g["shape"])]
        if g.get("size_mm"):
            cands = [p for p in cands if mm(p) == g["size_mm"]] or cands
        if g["size"] in ("small", "large") and len({mm(p) for p in cands}) >= 2:
            cands = [min(cands, key=mm) if g["size"] == "small" else max(cands, key=mm)]
        truth_parts = [k[0] for k in truth_keys(scene)]
        pick = next((p for p in cands if p in truth_parts), cands[0] if cands else None)   # ties: benefit of the doubt
        if pick is None or (len(cands) > 1 and g["size"] is None and not g.get("near") and not g.get("size_mm")
                            and len({mm(p) for p in cands}) > 1):
            out.append(("ambiguous " + g["shape"], "", "", ""))
            continue
        on = ""
        if g.get("on") == "washer":
            on = "washer_m33"
        elif g.get("on") == "bolt":
            bolts = [p for p in ids if p.startswith("bolt") and (not g.get("on_mm") or mm(p) == g["on_mm"])]
            on = next((k[3] for k in truth_keys(scene) if k[3] in bolts), bolts[0] if bolts else "?")
        if g["seat"] == "hole":
            seat = f"bore_m{g['seat_mm']}" if g.get("seat_mm") else ("bore_m30" if pick.startswith("washer") else seat_for(pick))
        elif g["seat"] == "pocket":
            seat = f"hex_m{g['seat_mm']}" if g.get("seat_mm") else seat_for(pick)
        else:
            seat = g["seat"] or ""
        out.append((pick, seat or "", g.get("pose") or "", on))
    return out


def parser_report(tasks: dict, export: Path) -> dict:
    sys.path.insert(0, str(export))
    from policy.rc_v1.instructions import parse_goals
    from policy.rc_v1.fixture import seat_for
    from policy.rc_v1.policy import supported
    rows = defaultdict(lambda: {"texts": 0, "exact": 0, "none": 0, "wrong": []})
    for name, task in tasks.items():
        for variant in range(len(task.get("variants") or [1])):
            scene = scene_def(task, variant)
            truth = truth_keys(scene)
            for text in scene["texts"]:
                keys = parser_keys(text, scene, parse_goals, supported, seat_for)
                row = rows[family(name)]
                row["texts"] += 1
                row["none"] += keys is None
                ok = keys is not None and sorted(keys) == sorted(truth)
                row["exact"] += ok
                if not ok and len(row["wrong"]) < 3:
                    row["wrong"].append({"task": name, "text": text, "parsed": keys, "truth": truth})
    return rows


# ------------------------------------------------------------------ overlays
def overlay(scene: dict, goals: list, debug: dict, truth: list[tuple], path: Path) -> None:
    """Now | goal | what changed (red: changed, green: metal appeared) for the wrist and right views."""
    tiles = []
    for view in ("wrist", "right"):
        if view not in scene["now"] or view not in debug.get("changed", {}):
            continue
        paint = scene["goal"][view].copy()
        paint[debug["changed"][view]] = (0, 0, 255)
        paint[debug["appeared"][view]] = (0, 255, 0)
        now = scene["now"][view].copy()
        for p in debug["parts"]:
            if view in p.px:
                u, v = (int(round(c)) for c in p.px[view])
                cv2.circle(now, (u, v), 9, (0, 255, 255) if p.moved >= gr.MOVED_SHARE else (255, 0, 255), 1)
                cv2.putText(now, f"{p.kind[0]}{p.size[1:]} {p.moved:.1f}", (u + 8, v), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
        cam = scene["cameras"][view]
        for name in debug["seats"]:
            xy = gr.seat_world({**gr.BORES, **gr.POCKETS}[name], debug["poses"][view])
            px = cam.project(np.array([xy[0], xy[1], gr.BLOCK_TOP_Z]))
            if np.isfinite(px).all():
                cv2.circle(paint, (int(px[0]), int(px[1])), 2, (255, 0, 0), -1)
        tiles.append(np.hstack([now, scene["goal"][view], paint]))
    if not tiles:
        return
    sheet = np.vstack(tiles)
    for i, line in enumerate([f"{scene['name']}: {scene['instruction']}", f"read:  {gr.describe(goals)}", f"truth: {truth}",
                              f"tray {debug.get('tray')}  unexplained {[(p.part_id) for p in debug.get('unexplained', [])]}"]):
        cv2.putText(sheet, line[:230], (6, sheet.shape[0] - 52 + 15 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), sheet)


def print_table(rows: dict, seconds: list[float]) -> None:
    """Per family: exact match rate, the same with the instruction's order, and the partial credit counts."""
    print(f"{'family':34s} scenes exact  +order   goals right  part right  seat right  extra")
    total = defaultdict(int)
    for fam in sorted(rows):
        r = rows[fam]
        for k, v in r.items():
            total[k] += v
        print(f"{fam:34s} {r['scenes']:5d}  {r['exact'] / r['scenes']:5.0%}  {r['exact_in_order'] / r['scenes']:6.0%}"
              f"  {r['goals_right']:4d}/{r['goals']:<4d}   {r['part_right']:4d}/{r['goals']:<4d}  {r['seat_right']:4d}/{r['goals']:<4d}  {r['extra']:4d}")
    if total["scenes"]:
        print(f"{'ALL':34s} {total['scenes']:5d}  {total['exact'] / total['scenes']:5.0%}  {total['exact_in_order'] / total['scenes']:6.0%}"
              f"  {total['goals_right']:4d}/{total['goals']:<4d}   {total['part_right']:4d}/{total['goals']:<4d}  {total['seat_right']:4d}/{total['goals']:<4d}  {total['extra']:4d}")
        print(f"reader time per scene: median {np.median(seconds) * 1000:.0f} ms, worst {max(seconds) * 1000:.0f} ms; no fixture pose: {total['no_fixture']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--tasks", type=Path, action="append", required=True)
    ap.add_argument("--export", type=Path, help="policy export: also score instructions.parse_goals")
    ap.add_argument("--out", type=Path, default=Path("eval-out"))
    ap.add_argument("--only", default="", help="scene name prefix")
    ap.add_argument("--seeds", default="", help="comma separated seeds to keep (default: all)")
    ap.add_argument("--stress", default="", choices=("", *STRESS), help="synthetic change applied to the recorded pictures")
    ap.add_argument("--detector", type=Path, help="folder with the fallback_detect.py to use (default: ../fallback_detect)")
    ap.add_argument("--overlays", default="failures", choices=("failures", "all", "none"))
    args = ap.parse_args()
    tasks = load_tasks(args.tasks)
    hint = None
    if args.export:      # the instruction's order, as the policy passes it (order_hint): the parser's goals
        sys.path.insert(0, str(args.export))
        from policy.rc_v1.instructions import parse_goals as hint
    print(f"detector: {gr.fd.__file__}")
    rows = defaultdict(lambda: defaultdict(int))
    order_rows: dict = defaultdict(int)
    failures, seconds = [], []
    keep = {int(v) for v in args.seeds.split(",") if v}
    for folder in sorted(p for p in args.data.iterdir() if (p / "meta.json").is_file() and p.name.startswith(args.only)):
        if keep and int(folder.name.rsplit("-", 1)[1]) not in keep:
            continue
        scene = load_scene(folder)
        if args.stress:
            scene = stressed(scene, args.stress)
        sd = scene_def(tasks[scene["task"]], scene["variant"])
        truth, debug = truth_keys(sd), {}
        t0 = time.perf_counter()
        goals = gr.read_goals(scene["now"], scene["goal"], scene["cameras"], scene["fixture"], debug=debug)
        seconds.append(time.perf_counter() - t0)
        found = [g.key() for g in goals]
        c = compare(found, truth, sd["ordered"])
        if hint is not None:     # same reading, ordered with the instruction's help (words, then physics)
            worded = [g.key() for g in gr.order_goals(goals, scene["instruction"], hint(scene["instruction"]))[0]]
            c["in_order"] = worded == truth or not sd["ordered"]
        if sd["ordered"]:
            order_rows["scenes"] += 1
            order_rows["no words"] += found == truth
            order_rows["with the instruction"] += c["in_order"] and sorted(found) == sorted(truth)
        row = rows[family(scene["task"])]
        for k in ("goals_right", "goals", "extra", "part_right", "seat_right"):
            row[k] += c[k]
        row["scenes"] += 1
        row["exact"] += c["exact"]
        row["exact_in_order"] += c["exact"] and c["in_order"]
        row["no_fixture"] += scene["fixture"] is None
        if not c["exact"]:
            failures.append({"scene": scene["name"], "read": found, "truth": truth, "tray": debug.get("tray"),
                             "overlap": debug.get("overlap"),
                             "seats": {k: {a: (round(b, 2) if isinstance(b, float) else str(b)) for a, b in v.items() if a != "xy"}
                                       for k, v in debug.get("seats", {}).items()},
                             "parts": [(p.part_id, round(p.moved, 2), sorted(p.px)) for p in debug.get("parts", [])]})
        if args.overlays == "all" or (args.overlays == "failures" and not c["exact"]):
            overlay(scene, goals, debug, truth, args.out / ("ok" if c["exact"] else "fail") / f"{scene['name']}.jpg")
    args.out.mkdir(parents=True, exist_ok=True)
    print_table(rows, seconds)
    if order_rows["scenes"]:
        print(f"ordered tasks: {order_rows['scenes']} scenes; goals right and in the scored order: "
              f"{order_rows['no words']} without words, {order_rows['with the instruction']} with the instruction")
    (args.out / "failures.json").write_text(json.dumps(failures, indent=1, default=str))
    print(f"{len(failures)} failures -> {args.out / 'failures.json'} (overlays in {args.out / 'fail'})")
    if args.export:
        print(f"\nINSTRUCTION PARSER on the task files' wordings (perfect perception assumed)\n{'family':34s} texts exact  no goals")
        prow = parser_report(tasks, args.export)
        for fam in sorted(prow):
            r = prow[fam]
            print(f"{fam:34s} {r['texts']:5d}  {r['exact'] / r['texts']:5.0%}  {r['none']:5d}")
        (args.out / "parser_wrong.json").write_text(json.dumps({k: v["wrong"] for k, v in prow.items()}, indent=1, default=str))


if __name__ == "__main__":
    main()
