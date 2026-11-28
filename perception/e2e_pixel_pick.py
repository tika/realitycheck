"""End-to-end camera-only test: natalie's detector feeds Keanu's PR #7 executor, the engine scores it.

For each held-out bolt_to_tray start with a lying bolt (the executor's only strategy so far), two
conditions, each on a fresh reset of the same seed:
  oracle    pinch, axis and the two outer bores are simulator truth projected through the episode's
            true (jittered) right camera: what perfect image perception would report. The ceiling.
  detector  pinch and axis come from the YOLO mask of the target part in the right-camera frame
            (centroid and principal axis); bores are still the oracle's until a hole detector exists.
The executor itself back-projects with the nominal calibration, so camera jitter costs both equally.

Also reports the shared pixel metrics on the right camera: pinch error (px) and axis angle error (deg).

Usage (engines on --ports must be running; executor = experiments/pixel_pick/pixel_pick.py from PR #7):
  ~/Desktop/hackathons/rc-venv/bin/python perception/e2e_pixel_pick.py --executor /path/pixel_pick.py \
      --model ~/Desktop/hackathons/rc-models/yolo/yolo11s-seg_v1.pt --ports 8091,8092,8093 --out runs/e2e
"""
from __future__ import annotations

import argparse
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import DEFAULT_ROOT, load_labels  # noqa: E402

W, H = 640, 360
# From the pack (engine/rc_engine/tasks/fixture.py): seat positions are drawn for the nominal fixture pose.
NOMINAL = (0.594, 0.009, -math.pi / 2)
SEATS = {"bore_m30": (0.5115, 0.0018), "bore_m24": (0.6800, 0.0018)}
BLOCK_TOP_Z = 0.115
AXIS_HALF = 0.03  # metres either side of the centre of mass along the bolt axis


def project(p, cam) -> np.ndarray:
    rot = np.asarray(cam["xmat"], float).reshape(3, 3)
    rel = rot.T @ (np.asarray(p, float) - np.asarray(cam["pos"], float))
    f = (H / 2) / math.tan(math.radians(cam["fovy"]) / 2)
    return np.array([(W - 1) / 2 + f * rel[0] / -rel[2], (H - 1) / 2 - f * rel[1] / -rel[2]])


def seat_world(name: str, fixture: dict) -> np.ndarray:
    xn, yn, yawn = NOMINAL
    sx, sy = SEATS[name]
    c, s = math.cos(-yawn), math.sin(-yawn)
    lx, ly = c * (sx - xn) - s * (sy - yn), s * (sx - xn) + c * (sy - yn)
    c, s = math.cos(fixture["yaw"]), math.sin(fixture["yaw"])
    return np.array([fixture["x"] + c * lx - s * ly, fixture["y"] + s * lx + c * ly, BLOCK_TOP_Z])


def target_part(label: dict) -> dict:
    return next(p for p in label["parts"] if p["role"] == "task" and p["shape"] == "bolt")


def oracle_decision(label: dict, com_x: float) -> dict:
    cam = label["cameras"]["right"]
    p = target_part(label)
    pos, rot = np.asarray(p["pos"]), np.asarray(p["rot"]).reshape(3, 3)
    pt = lambda x: project(pos + rot @ np.array([x, 0.0, 0.0]), cam).round(1).tolist()  # noqa: E731
    return {"model": "oracle", "pinch": pt(com_x), "axis": [pt(com_x - AXIS_HALF), pt(com_x + AXIS_HALF)],
            "bore_far": project(seat_world("bore_m30", label["fixture"]), cam).round(1).tolist(),
            "bore_near": project(seat_world("bore_m24", label["fixture"]), cam).round(1).tolist()}


def detector_decision(model, lock, image_path: Path, class_name: str, oracle: dict) -> dict | None:
    from PIL import Image
    img = np.asarray(Image.open(image_path).convert("RGB"))
    with lock:
        r = model.predict(img, imgsz=640, conf=0.25, retina_masks=True, verbose=False)[0]
    if r.masks is None:
        return None
    names = r.names
    best, best_conf = None, -1.0
    for i, (c, conf) in enumerate(zip(r.boxes.cls.tolist(), r.boxes.conf.tolist())):
        if names[int(c)] == class_name and conf > best_conf:
            best, best_conf = i, conf
    if best is None:
        return None
    m = r.masks.data[best].cpu().numpy() > 0.5
    ys, xs = np.nonzero(m)
    if len(xs) < 10:
        return None
    pts = np.stack([xs, ys], 1).astype(float)
    c = pts.mean(0)
    _, _, vt = np.linalg.svd(pts - c, full_matrices=False)
    d = vt[0]
    half = max(8.0, 0.35 * float(np.ptp(pts @ d)))
    a, b = (c - half * d).clip([0, 0], [W - 1, H - 1]), (c + half * d).clip([0, 0], [W - 1, H - 1])
    return {"model": "yolo", "confidence": round(best_conf, 3), "pinch": c.round(1).tolist(),
            "axis": [a.round(1).tolist(), b.round(1).tolist()],
            "bore_far": oracle["bore_far"], "bore_near": oracle["bore_near"]}


def axis_angle_err(d1, d2) -> float:
    v1 = np.subtract(d1[1], d1[0]); v2 = np.subtract(d2[1], d2[0])
    cos = abs(float(v1 @ v2) / (np.linalg.norm(v1) * np.linalg.norm(v2)))
    return math.degrees(math.acos(min(1.0, cos)))


def run(cmd, env) -> tuple[int, str]:
    p = subprocess.run(cmd, env=env, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr)[-600:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--executor", required=True)
    ap.add_argument("--engine-python", default=os.path.expanduser(
        "~/Desktop/hackathons/rc-pack/reality-check-practice/engine/.venv/bin/python"))
    ap.add_argument("--engine-dir", default=os.path.expanduser("~/Desktop/hackathons/rc-pack/reality-check-practice/engine"))
    ap.add_argument("--model", default=os.path.expanduser("~/Desktop/hackathons/rc-models/yolo/yolo11s-seg_v1.pt"))
    ap.add_argument("--data", default=str(DEFAULT_ROOT))
    ap.add_argument("--ports", default="8091,8092,8093")
    ap.add_argument("--conditions", default="oracle,detector")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    from ultralytics import YOLO
    model, lock = YOLO(a.model), threading.Lock()
    com_x = 0.012174539  # bolt_m30x100 centre of mass along its axis (engine Part.com)

    rows = [r for r in load_labels(Path(os.path.expanduser(a.data)), "test", ("bolt_to_tray",)) if r["seed"] % 2 == 0]
    lying = []
    for r in rows:
        rot = np.asarray(target_part(r)["rot"]).reshape(3, 3)
        if abs(rot[2, 0]) < 0.35:  # bolt axis (local x) roughly horizontal
            lying.append(r)
    if a.limit:
        lying = lying[: a.limit]
    print(f"{len(rows)} bolt starts in test, {len(lying)} lying (executor handles lying only)", flush=True)

    out = Path(os.path.expanduser(a.out))
    env = dict(os.environ, RC_ENGINE_DIR=a.engine_dir, MUJOCO_GL="cgl")
    jobs: queue.Queue = queue.Queue()
    for r in lying:
        for cond in a.conditions.split(","):
            jobs.put((r, cond))
    results, rlock = [], threading.Lock()

    def worker(port: int) -> None:
        while True:
            try:
                r, cond = jobs.get_nowait()
            except queue.Empty:
                return
            d = out / f"seed{r['seed']:04d}" / cond
            d.mkdir(parents=True, exist_ok=True)
            rec = {"seed": r["seed"], "condition": cond}
            code, log = run([a.engine_python, a.executor, "observe", "--port", str(port), "--seed", str(r["seed"]),
                             "--out", str(d)], env)
            if code:
                rec.update(stage="observe", error=log)
            else:
                oracle = oracle_decision(r, com_x)
                dec = oracle if cond == "oracle" else detector_decision(model, lock, d / "start-right.jpg",
                                                                        target_part(r)["part_id"], oracle)
                if dec is None:
                    rec.update(stage="detect", error="target part not detected in the right camera")
                else:
                    (d / "decision.json").write_text(json.dumps(dec, indent=1))
                    rec["pinch_err_px"] = round(float(np.linalg.norm(np.subtract(dec["pinch"], oracle["pinch"]))), 1)
                    rec["axis_err_deg"] = round(axis_angle_err(dec["axis"], oracle["axis"]), 1)
                    for stage in ("pick", "place"):
                        code, log = run([a.engine_python, a.executor, stage, "--port", str(port), "--out", str(d)], env)
                        if code:
                            rec.update(stage=stage, error=log.strip().splitlines()[-1] if log.strip() else "")
                            break
                    else:
                        res = json.loads((d / "result.json").read_text())
                        rec.update(stage="done", success=bool(res.get("success")), score=res.get("score"),
                                   steps=res.get("steps"), finished=res.get("episode_finished"))
            with rlock:
                results.append(rec)
                print(json.dumps(rec)[:300], flush=True)

    t0 = time.time()
    threads = [threading.Thread(target=worker, args=(int(p),)) for p in a.ports.split(",")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    summary = {}
    for cond in a.conditions.split(","):
        rs = [x for x in results if x["condition"] == cond]
        ok = [x for x in rs if x.get("success")]
        scores = [x.get("score") or 0.0 for x in rs]
        summary[cond] = {"starts": len(rs), "success": len(ok),
                         "mean_score": round(float(np.mean(scores)), 1) if scores else None,
                         "failed_stage": {s: sum(1 for x in rs if x.get("stage") == s and not x.get("success"))
                                          for s in ("observe", "detect", "pick", "place", "done")}}
        errs = [x["pinch_err_px"] for x in rs if "pinch_err_px" in x]
        if cond != "oracle" and errs:
            summary[cond]["pinch_err_px_median"] = float(np.median(errs))
            summary[cond]["axis_err_deg_median"] = float(np.median([x["axis_err_deg"] for x in rs if "axis_err_deg" in x]))
    report = {"minutes": round((time.time() - t0) / 60, 1), "summary": summary, "results": sorted(results, key=lambda x: (x["seed"], x["condition"]))}
    (out / "e2e_results.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
