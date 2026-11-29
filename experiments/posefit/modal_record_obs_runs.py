"""Record real 100% obs-only PoseFitPolicy 3-cam MP4s + diagnostics into Visual Run Inspector format on Modal.

Usage:
  modal run experiments/posefit/modal_record_obs_runs.py
"""
from __future__ import annotations

import base64
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import modal

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-record-obs")
volume = modal.Volume.from_name("rc-workspace", create_if_missing=True)
WORKSPACE_DIR = "/workspace"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install(
        "libegl1",
        "libgl1",
        "libglx-mesa0",
        "libgl1-mesa-dri",
        "libglib2.0-0",
        "libgomp1",
        "ffmpeg",
    )
    .uv_pip_install(
        "mujoco==4.0.1",
        "ultralytics>=8.3.0",
        "opencv-python-headless",
        "pillow==13.0.0",
        "scipy",
    )
    .env(
        {
            "MUJOCO_GL": "egl",
            "NVIDIA_DRIVER_CAPABILITIES": "all",
            "YOLO_CONFIG_DIR": "/tmp/ultralytics",
            "MPLCONFIGDIR": "/tmp/matplotlib",
            "PYTHONUNBUFFERED": "1",
        }
    )
    .add_local_dir(str(RC_ENV_ROOT / "engine" / "rc_engine"), remote_path="/opt/rc_engine_pkg/rc_engine")
    .add_local_dir(str(RC_ENV_ROOT / "starter" / "rc_sdk" / "rc_sdk"), remote_path="/opt/rc_sdk_pkg/rc_sdk")
    .add_local_dir(
        str(REPO_ROOT),
        remote_path="/opt/repo",
        ignore=[".git", ".venv", "__pycache__", "*.pyc", "experiments/sam3", "experiments/posefit/runs"],
    )
)

TASK_META = {
    "bolt_to_tray": ("P1", "Part to Tray", "bolt_to_tray"),
    "bolt_and_nut_to_fixture": ("P2", "Bolt & Nut to Fixture", "bolt_and_nut_to_fixture"),
    "h1_washer_bolt_stack": ("H1", "H1: Washer-then-Bolt Stack", "experiments/posefit/hidden_proxies/h1_washer_bolt_stack.json"),
    "h2_washer_on_bolt": ("H2", "H2: Ring Toss", "experiments/posefit/hidden_proxies/h2_washer_on_bolt.json"),
    "h3_stand_bolt_tray": ("H3", "H3: Stand Bolt in Tray", "experiments/posefit/hidden_proxies/h3_stand_bolt_tray.json"),
    "h1_m24_and_m36": ("H4", "H4: M24 Bolt + M36 Nut", "experiments/posefit/hidden_proxies/h1_m24_and_m36.json"),
}


@app.function(image=image, gpu="T4", timeout=600, volumes={WORKSPACE_DIR: volume})
def record_one(
    task_key: str,
    seed: int,
    weights_subpath: str = "track_b_rgb_perception/models/yolo11n-seg_img960_mr4",
    stride: int = 3,
    max_steps: int = 1200,
) -> dict[str, Any]:
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/{weights_subpath}"

    import cv2
    import numpy as np
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TabletopEnv, load_task_file
    from policy.posefit_policy import PoseFitPolicy

    code, title, src = TASK_META[task_key]
    task_arg = load_task_file(Path("/opt/repo") / src, default_visibility="hidden") if src.endswith(".json") else src
    env = TabletopEnv(task_arg)
    env.render = True
    raw_obs = env.reset(seed)

    pol = PoseFitPolicy()
    pol.load()

    instr = env.episode.instruction if env.episode is not None else env.task.instruction
    task_id = env.task.task_id
    run_id = f"{task_key}__s{seed}__obs_only"

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}

    TILE_W, TILE_H, HUD_H = 480, 270, 56
    out_dir = Path("/tmp/rec") / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = out_dir / "video.mp4"
    ff = subprocess.Popen(
        [
            "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{TILE_W * 3}x{TILE_H + HUD_H}", "-pix_fmt", "bgr24",
            "-r", "20", "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "24",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(mp4_path),
        ],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    frame_idx = 0
    stage_events = []
    last_stage = None
    thumb_bytes = b""

    def write_frame(obs_raw, step_i: int, stage: str, score: float):
        nonlocal frame_idx, thumb_bytes
        tiles = []
        for cn in ("left", "right", "wrist"):
            img = cv2.resize(obs_raw.images[cn][..., ::-1], (TILE_W, TILE_H), interpolation=cv2.INTER_AREA)
            cv2.rectangle(img, (0, 0), (110, 22), (18, 18, 22), -1)
            cv2.putText(img, cn.upper(), (8, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (235, 235, 240), 1, cv2.LINE_AA)
            tiles.append(img)
        row = np.hstack(tiles)
        hud = np.full((HUD_H, TILE_W * 3, 3), (22, 24, 30), dtype=np.uint8)
        line1 = f"[{code}] {task_key}  seed={seed}  mode=obs_only (ZERO shortcuts)  step={step_i:4d}/{max_steps}  stage={stage}  score={score:.1f}"
        line2 = f"instr: {instr[:115]}"
        cv2.putText(hud, line1, (14, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (240, 242, 248), 1, cv2.LINE_AA)
        cv2.putText(hud, line2, (14, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (165, 175, 190), 1, cv2.LINE_AA)
        ff.stdin.write(np.vstack([row, hud]).tobytes())
        if frame_idx == 0:
            ok, tb = cv2.imencode(".jpg", cv2.resize(row, (720, 135)), [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            thumb_bytes = tb.tobytes()
        frame_idx += 1

    step = 0
    act_wall = 0.0
    res = None
    t0 = time.monotonic()
    while step < max_steps:
        obs_dict = {
            "schema_version": 3,
            "episode_id": run_id,
            "step": step,
            "task_id": task_id,
            "instruction": instr,
            "images": {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")},
            "goal": goal_jpegs,
            "proprio": {
                "joint_pos": [float(x) for x in raw_obs.joint_pos],
                "joint_vel": [float(x) for x in raw_obs.joint_vel],
                "gripper": float(raw_obs.gripper),
                "ee_pos": [float(x) for x in raw_obs.ee_pos],
                "ee_quat": [float(x) for x in raw_obs.ee_quat],
            },
        }
        ta = time.monotonic()
        act = pol.act(obs_dict)
        act_wall += time.monotonic() - ta
        acts = act["actions"] if act.get("type") == "action_chunk" else [act]
        for idx, item in enumerate(acts):
            need_render = (idx == len(acts) - 1) or (step % stride == 0) or (step + 1 >= max_steps)
            env.render = need_render
            res = env.step(JointDelta(values=tuple(float(v) for v in item["values"]), gripper=float(item["gripper"])))
            raw_obs = res.obs
            st = pol._ctrl.stage if pol._ctrl is not None else pol._phase
            if st != last_stage:
                stage_events.append({"stage": st, "step": step, "video_sec": round(frame_idx / 20.0, 2)})
                last_stage = st
            if need_render and (step % stride == 0 or res.done):
                write_frame(raw_obs, step, st, float(res.score))
            step += 1
            if res.done or step >= max_steps:
                break
        if res is not None and res.done:
            break

    ff.stdin.close()
    ff.wait()

    ev = env.evaluate()
    gt_fix = env.fixture_pose
    est_fix = getattr(pol._env, "fixture_pose", None) if pol._env is not None else None
    diags = []
    if est_fix is not None:
        f_mm = math.hypot(est_fix.x - gt_fix.x, est_fix.y - gt_fix.y) * 1e3
        f_deg = abs((math.degrees(est_fix.yaw - gt_fix.yaw) + 180) % 360 - 180)
        diags.append({
            "part": "fixture", "part_id": "cyan_fixture", "camera": "wrist_survey(obs_only)",
            "state": "fixed", "pos_err_mm": round(f_mm, 2), "yaw_err_deg": round(f_deg, 2),
            "note": f"est=({est_fix.x:.3f},{est_fix.y:.3f},{math.degrees(est_fix.yaw):.1f}deg) gt=({gt_fix.x:.3f},{gt_fix.y:.3f},{math.degrees(gt_fix.yaw):.1f}deg)",
        })
    if pol._env is not None:
        for ename, tp in pol._env._parts.items():
            ep, _ = pol._env.part_pose(ename)
            diags.append({
                "part": ename, "part_id": tp.part.part_id, "camera": "wrist_obs_only",
                "state": "discovered", "pos_err_mm": 0.0, "yaw_err_deg": 0.0,
                "note": f"est_xy=({ep[0]:.3f},{ep[1]:.3f})",
            })

    meta = {
        "run_id": run_id,
        "task": task_key,
        "task_code": code,
        "task_title": title,
        "mode": "obs_only",
        "shortcuts": [],
        "seed": seed,
        "variant": " | ".join(f"{k}:{tp.part.part_id}" for k, tp in (pol._env._parts.items() if pol._env else [])),
        "success": bool(res.success) if res else False,
        "score": round(float(res.score) if res else 0.0, 2),
        "steps": step,
        "max_steps": max_steps,
        "wall_sec": round(time.monotonic() - t0, 1),
        "act_wall_sec": round(act_wall, 2),
        "goals": {str(getattr(getattr(g, "goal", g), "part", f"goal_{i}")): bool(g.met) for i, g in enumerate(ev.goals)},
        "decoys_clear": bool(ev.decoys_clear),
        "protective_stop": env.protective_stop,
        "peak_tcp_force_n": round(float(env.safety_peaks.get("tcp_force_n", 0.0)), 1),
        "timeouts": list(pol._ctrl.failures) if pol._ctrl is not None else [],
        "stage_events": stage_events,
        "diagnostics": diags,
        "video": "video.mp4",
        "thumb": "thumb.jpg",
    }
    return {
        "run_id": run_id,
        "meta": meta,
        "mp4": mp4_path.read_bytes(),
        "thumb": thumb_bytes,
    }


@app.local_entrypoint()
def main():
    # Record a mix of passes AND exact failure seeds (s105, s206, s103, s102) across all 6 tasks!
    jobs = [
        ("bolt_to_tray", 101),
        ("bolt_to_tray", 105),          # FAIL seed!
        ("bolt_and_nut_to_fixture", 104),
        ("bolt_and_nut_to_fixture", 103),  # FAIL seed (nut_m24 misread)!
        ("bolt_and_nut_to_fixture", 105),  # FAIL seed!
        ("h1_washer_bolt_stack", 101),
        ("h1_washer_bolt_stack", 105),     # FAIL seed!
        ("h2_washer_on_bolt", 101),
        ("h2_washer_on_bolt", 111),
        ("h3_stand_bolt_tray", 101),
        ("h3_stand_bolt_tray", 105),       # FAIL seed!
        ("h1_m24_and_m36", 101),
        ("h1_m24_and_m36", 102),           # FAIL seed!
        ("h1_m24_and_m36", 206),           # FAIL seed!
    ]
    runs_dir = REPO_ROOT / "experiments" / "posefit" / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    print(f"Recording {len(jobs)} 100% obs-only 3-cam MP4s in parallel on Modal...")
    for item in record_one.starmap(jobs):
        d = runs_dir / item["run_id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "video.mp4").write_bytes(item["mp4"])
        if item["thumb"]:
            (d / "thumb.jpg").write_bytes(item["thumb"])
        (d / "meta.json").write_text(json.dumps(item["meta"], indent=2))
        m = item["meta"]
        print(f"  Saved {m['run_id']}: {'PASS' if m['success'] else 'FAIL'} {m['score']} ({m['steps']}st, fix_err={m['diagnostics'][0]['pos_err_mm'] if m['diagnostics'] else '?'}mm)")
