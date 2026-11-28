"""Measure the classical fallback detector on the labelled right-camera scenes, next to the YOLO results.

    uv run --quiet --no-project --python 3.12 --with numpy --with opencv-python-headless python evaluate.py
    ... evaluate.py --camera nominal      # no per-episode calibration (find_parts(camera=None))
    ... evaluate.py --overlays <folder>   # also write debug overlays of every miss and wrong size

A bolt is "found" when a bolt detection's head/tip midpoint is within 40 px of the true midpoint, the same
rule as tune/measure.py. "right" means a detection with the true part id within 40 px. Truth only labels
bolts (tune/collect.py records nothing else), so nuts and washers are counted, not scored.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

import fallback_detect as fd

HERE = Path(__file__).resolve().parent
TUNE = HERE.parent / "strategies" / "tune"
MATCH_PX = 40.0
POSES = ("lying", "leaning", "standing")


def truth_pose(elev: float) -> str:
    return "lying" if elev < 12 else ("standing" if elev > 78 else "leaning")


def true_camera(cam: dict) -> fd.SimpleCamera:
    return fd.SimpleCamera(cam["pos"], cam["rot"], cam["fovy"])


def load_scenes(data: Path) -> list[dict]:
    return [s for f in sorted(data.glob("truth-*.json")) for s in json.loads(f.read_text())]


def match(parts: list, mid: np.ndarray, used: set, part_id: str | None):
    """Index and distance of the nearest unused bolt detection (of `part_id` when given) to `mid`."""
    best, best_d = None, 1e9
    for i, p in enumerate(parts):
        if i in used or p.kind != "bolt" or (part_id and p.part_id != part_id):
            continue
        d = float(np.linalg.norm(0.5 * (p.head_px + p.tip_px) - mid))
        if d < best_d:
            best, best_d = i, d
    return (best, best_d) if best_d <= MATCH_PX else (None, best_d)


def run_fallback(scenes: list[dict], data: Path, camera_mode: str, overlays: Path | None,
                 use_fixture: bool = False) -> tuple[list, dict]:
    rows, info = [], Counter()
    seconds = []
    for sc in scenes:
        img = cv2.imread(str(data / f"{sc['task']}-{sc['seed']}-right.jpg"))
        cam = true_camera(sc["right_cam"])
        t = time.perf_counter()
        parts = fd.find_parts(img, cam if camera_mode == "true" else None, tuple(sc["fixture"]) if use_fixture else None)
        seconds.append(time.perf_counter() - t)
        used_any, used_right, bad = set(), set(), False
        for b in sc["bolts"]:
            head, tip = cam.project(np.asarray(b["head"])), cam.project(np.asarray(b["tip"]))
            mid = 0.5 * (head + tip)
            i_any, _ = match(parts, mid, used_any, None)
            i_right, _ = match(parts, mid, used_right, b["part_id"])
            row = {"key": (sc["task"], sc["seed"], b["name"]), "part_id": b["part_id"],
                   "truth": truth_pose(b["elev_deg"]), "found": i_any is not None, "right": i_right is not None}
            if i_any is not None:
                used_any.add(i_any)
                row["seen_as"] = parts[i_any].part_id
                row["pose_seen"] = parts[i_any].pose
            if i_right is not None:
                used_right.add(i_right)
                p = parts[i_right]
                row["head_err"] = float(np.linalg.norm(p.head_px - head))
                row["tip_err"] = float(np.linalg.norm(p.tip_px - tip))
                row["pose_seen"] = p.pose
                if getattr(p, "head_xyz", None) is not None:   # world head and tip of the fitted pose
                    row["head_mm"] = 1000.0 * float(np.linalg.norm(p.head_xyz - np.asarray(b["head"])))
                    row["tip_mm"] = 1000.0 * float(np.linalg.norm(p.tip_xyz - np.asarray(b["tip"])))
            bad = bad or not row["right"]
            rows.append(row)
        info["false_bolts"] += sum(1 for i, p in enumerate(parts) if p.kind == "bolt" and i not in used_any)
        info["nuts"] += sum(1 for p in parts if p.kind == "nut" and p.in_kit)
        info["washers"] += sum(1 for p in parts if p.kind == "washer" and p.in_kit)
        info["decoys"] += sum(1 for p in parts if not p.in_kit)
        if overlays is not None and bad:
            vis = fd.draw(img, parts)
            for b in sc["bolts"]:
                h, t2 = cam.project(np.asarray(b["head"])) * 2, cam.project(np.asarray(b["tip"])) * 2
                cv2.line(vis, tuple(h.astype(int)), tuple(t2.astype(int)), (255, 0, 255), 1)
                cv2.putText(vis, b["part_id"][5:8], tuple(h.astype(int)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 255), 1)
            cv2.imwrite(str(overlays / f"{sc['task']}-{sc['seed']}.jpg"), vis)
    info["images"] = len(scenes)
    info["ms_median"] = 1000 * float(np.median(seconds))
    info["ms_max"] = 1000 * float(np.max(seconds))
    return rows, info


def load_yolo(scenes: list[dict]) -> list[dict] | None:
    """Rows in the same shape from tune/results.json: 'calibrated' = right class, 'relabel' = any bolt class."""
    path = TUNE / "results.json"
    if not path.exists():
        return None
    raw = json.loads(path.read_text())
    truth = {(s["task"], s["seed"], b["name"]): (s, b) for s in scenes for b in s["bolts"]}
    any_class = {(r["task"], r["seed"], r["name"]): r["detected"] for r in raw if r["variant"] == "relabel"}
    rows = []
    for r in raw:
        key = (r["task"], r["seed"], r["name"])
        if r["variant"] != "calibrated" or key not in truth:
            continue
        sc, b = truth[key]
        cam = true_camera(sc["right_cam"])
        row = {"key": key, "part_id": r["part_id"], "truth": r["truth"], "right": bool(r["detected"]),
               "found": bool(r["detected"]) or bool(any_class.get(key))}
        if r["detected"]:
            row["head_err"] = float(np.linalg.norm(np.asarray(r["head_px"]) - cam.project(np.asarray(b["head"]))))
            row["tip_err"] = float(np.linalg.norm(np.asarray(r["tip_px"]) - cam.project(np.asarray(b["tip"]))))
        rows.append(row)
    return rows


def _pct(values, q) -> str:
    return f"{np.percentile(values, q):5.1f}" if len(values) else "    -"


def table(title: str, rows: list[dict]) -> None:
    print(f"\n=== {title}: {len(rows)} bolts ===")
    print("pose      part   n  found  right   head px med/p90   tip px med/p90   head mm med/p90   tip mm med/p90")
    groups = defaultdict(list)
    for r in rows:
        groups[(r["truth"], r["part_id"][5:8])].append(r)
        groups[(r["truth"], "all")].append(r)
        groups[("ALL", r["part_id"][5:8])].append(r)
        groups[("ALL", "all")].append(r)
    order = [(p, s) for p in POSES + ("ALL",) for s in ("m16", "m24", "m30", "all")]
    for key in order:
        g = groups.get(key)
        if not g:
            continue
        he = [r["head_err"] for r in g if "head_err" in r]
        te = [r["tip_err"] for r in g if "tip_err" in r]
        xe = [r["head_mm"] for r in g if "head_mm" in r]
        ye = [r["tip_mm"] for r in g if "tip_mm" in r]
        print(f"{key[0]:9s} {key[1]:4s} {len(g):3d}  {sum(r['found'] for r in g):5d}  {sum(r['right'] for r in g):5d}"
              f"   {_pct(he, 50)} / {_pct(he, 90)}     {_pct(te, 50)} / {_pct(te, 90)}     {_pct(xe, 50)} / {_pct(xe, 90)}    {_pct(ye, 50)} / {_pct(ye, 90)}")


def union_table(ours: list[dict], yolo: list[dict]) -> None:
    y = {r["key"]: r for r in yolo}
    print("\n=== UNION (right size by either), and what each adds ===")
    print("pose      n   ours  yolo  union  only-ours  only-yolo  neither")
    for pose in POSES + ("ALL",):
        g = [r for r in ours if (pose == "ALL" or r["truth"] == pose) and r["key"] in y]
        a = sum(r["right"] for r in g)
        b = sum(y[r["key"]]["right"] for r in g)
        both = sum(r["right"] and y[r["key"]]["right"] for r in g)
        print(f"{pose:9s} {len(g):3d}  {a:4d}  {b:4d}  {a + b - both:5d}  {a - both:9d}  {b - both:9d}  {len(g) - (a + b - both):7d}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(TUNE / "data"))
    ap.add_argument("--camera", choices=("true", "nominal"), default="true",
                    help="true: the simulator's right camera (stands in for the policy's calibrated one)")
    ap.add_argument("--overlays", default=None)
    ap.add_argument("--fixture", action="store_true", help="pass the true fixture pose, as the policy passes its own")
    args = ap.parse_args()
    data = Path(args.data)
    overlays = Path(args.overlays) if args.overlays else None
    if overlays:
        overlays.mkdir(parents=True, exist_ok=True)
    scenes = load_scenes(data)
    rows, info = run_fallback(scenes, data, args.camera, overlays, args.fixture)
    table(f"classical fallback, {args.camera} camera, {info['images']} scenes", rows)
    wrong = Counter((r["part_id"][5:8], r.get("seen_as", "none")[5:8], r["truth"]) for r in rows if not r["right"])
    print("not right (true, seen as, pose):", dict(wrong))
    pose_ok = Counter((r["truth"], r.get("pose_seen")) for r in rows if r["right"])
    print("pose seen for right-size bolts (truth, seen):", dict(pose_ok))
    print(f"false bolt detections: {info['false_bolts']} in {info['images']} images "
          f"({info['false_bolts'] / info['images']:.3f} per image); unscored kit nuts {info['nuts']}, "
          f"kit washers {info['washers']}, decoys {info['decoys']}")
    print(f"runtime per image: median {info['ms_median']:.1f} ms, max {info['ms_max']:.1f} ms")
    yolo = load_yolo(scenes)
    if yolo is None:
        print("\n(no tune/results.json: YOLO comparison skipped)")
        return
    table("YOLO part_seg (tune/results.json, right camera)", yolo)
    union_table(rows, yolo)


if __name__ == "__main__":
    main()
