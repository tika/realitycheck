"""Parallel Modal Paired A/B test (RC_WRIST_RESCAN=0 vs 1) + Selftest for tikagemini/posefit-wrist-rescan."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import modal

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-rescan-ab")
volume = modal.Volume.from_name("rc-workspace", create_if_missing=True)
WORKSPACE_DIR = "/workspace"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libegl1", "libgl1", "libglx-mesa0", "libgl1-mesa-dri", "libglib2.0-0", "libgomp1")
    .uv_pip_install("mujoco==4.0.1", "ultralytics>=8.3.0", "opencv-python-headless", "pillow==13.0.0", "scipy")
    .env({
        "MUJOCO_GL": "egl",
        "NVIDIA_DRIVER_CAPABILITIES": "all",
        "YOLO_CONFIG_DIR": "/tmp/ultralytics",
        "MPLCONFIGDIR": "/tmp/matplotlib",
        "PYTHONUNBUFFERED": "1",
    })
    .add_local_dir(str(RC_ENV_ROOT / "engine" / "rc_engine"), remote_path="/opt/rc_engine_pkg/rc_engine")
    .add_local_dir(str(RC_ENV_ROOT / "starter" / "rc_sdk" / "rc_sdk"), remote_path="/opt/rc_sdk_pkg/rc_sdk")
    .add_local_dir(
        str(REPO_ROOT),
        remote_path="/opt/repo",
        ignore=[".git", ".venv", "__pycache__", "*.pyc", "experiments/sam3", "experiments/posefit/runs"],
    )
)


@app.function(image=image, gpu="T4", timeout=300, volumes={WORKSPACE_DIR: volume})
def run_selftest(weights_subpath: str = "track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60") -> dict[str, Any]:
    """Run scripts/selftest.py --weights with ZERO rc_engine on sys.path."""
    volume.reload()
    env = dict(os.environ)
    env["PYTHONPATH"] = "/opt/repo:/opt/rc_sdk_pkg"
    env["RC_WRIST_RESCAN"] = "1"
    wdir = f"{WORKSPACE_DIR}/{weights_subpath}"
    p = subprocess.run(
        [sys.executable, "/opt/repo/scripts/selftest.py", "--weights", wdir],
        capture_output=True,
        text=True,
        env=env,
        cwd="/opt/repo",
    )
    return {"returncode": p.returncode, "stdout": p.stdout, "stderr": p.stderr}


@app.function(image=image, gpu="T4", timeout=600, volumes={WORKSPACE_DIR: volume})
def eval_pair_task(
    label: str,
    task_spec: Any,
    seeds: list[int],
    weights_subpath: str = "track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60",
) -> list[dict[str, Any]]:
    """Run paired A (RC_WRIST_RESCAN=0) and B (RC_WRIST_RESCAN=1) on identical seeds with RC_SAFETY_STOP=enforce."""
    import cv2
    import numpy as np

    volume.reload()
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")

    os.environ["RC_SAFETY_STOP"] = "enforce"
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/{weights_subpath}"

    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TableTask, TabletopEnv, load_task_file
    from policy.posefit_policy import PoseFitPolicy

    if isinstance(task_spec, dict):
        task_obj = TableTask.from_json(task_spec, default_visibility="public")
    elif isinstance(task_spec, str) and task_spec.endswith(".json"):
        task_obj = load_task_file(Path(task_spec), default_visibility="public")
    else:
        task_obj = task_spec

    env = TabletopEnv(task_obj)
    env.render = True
    pol = PoseFitPolicy()
    pol.load()

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    def run_one(seed: int, rescan_flag: str) -> dict[str, Any]:
        os.environ["RC_WRIST_RESCAN"] = rescan_flag
        env.render = True
        raw_obs = env.reset(seed)
        goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
        ep_id = f"{label}_s{seed}_r{rescan_flag}"
        task_id = task_obj.task_id if hasattr(task_obj, "task_id") else str(task_spec)
        instr = env.episode.instruction
        act_max = 0.0
        act_sum = 0.0
        step = 0
        res = None
        while step < 1200:
            obs_dict = {
                "schema_version": 3,
                "episode_id": ep_id,
                "task_id": task_id,
                "step": step,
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
            t0 = time.perf_counter()
            act = pol.act(obs_dict)
            dt = time.perf_counter() - t0
            act_max = max(act_max, dt)
            act_sum += dt
            items = act["actions"] if act.get("type") == "action_chunk" else [act]
            for idx, item in enumerate(items):
                env.render = (idx == len(items) - 1) or (step + 1 >= 1200)
                res = env.step(JointDelta(values=tuple(float(v) for v in item["values"]), gripper=float(item["gripper"])))
                raw_obs = res.obs
                step += 1
                if res.done or step >= 1200:
                    break
            if res is not None and res.done:
                break

        ev = env.evaluate()
        q_vals = [float(getattr(g, "quality", 0.0)) for g in ev.goals]
        worst_q = min(q_vals) if q_vals else 0.0
        return {
            "success": bool(res.success) if res is not None else False,
            "score": round(float(res.score) if res is not None else 0.0, 2),
            "quality": round(worst_q, 3),
            "steps": int(step),
            "stop": env.protective_stop,
            "max_f": round(float(env.safety_peaks.get("tcp_force_n", 0.0)), 1),
            "act_max": round(act_max, 3),
            "act_sum": round(act_sum, 2),
            "rescan_views": int(getattr(pol, "_rescan_wp_idx", 0)),
            "parts": sorted(pol._env._parts.keys()) if pol._env else [],
        }

    out = []
    for s in seeds:
        base = run_one(s, "0")
        cand = run_one(s, "1")
        out.append({"label": label, "seed": s, "base": base, "cand": cand})
    return out


@app.local_entrypoint()
def main() -> None:
    synth_cal_ring_028 = {
        "task_id": "synth_cal_ring_028",
        "kind": "tabletop",
        "visibility": "public",
        "instruction": "Fit the washer onto the standing M24x70 bolt.",
        "parts": [
            {"id": "bolt_stand", "part": "bolt_m24x70", "spawn": {"xy": [0.85, 0.05], "jitter": [0.0, 0.0], "pose": "standing"}},
            {"id": "bolt_decoy", "part": "bolt_m30x100", "spawn": {"xy": [0.68, -0.30], "jitter": [0.0, 0.0], "pose": "lying"}},
            {"id": "washer", "part": "washer_m33", "spawn": {"xy": [0.55, -0.32], "jitter": [0.0, 0.0], "pose": "lying"}},
        ],
        "goals": [{"part": "washer", "on": "bolt_stand"}],
        "ordered": False,
        "clutter": [{"part": "nut_m12"}],
    }
    synth_blind_right = {
        "task_id": "synth_blind_right",
        "kind": "tabletop",
        "visibility": "public",
        "instruction": "Insert the M16 bolt into its hole and seat the M30 nut in its hex pocket.",
        "parts": [
            {"id": "bolt", "part": "bolt_m16x50", "spawn": {"xy": [0.55, -0.22], "jitter": [0.01, 0.01], "pose": "lying"}},
            {"id": "nut", "part": "nut_m30", "spawn": {"xy": [0.70, -0.40], "jitter": [0.01, 0.01], "pose": "lying"}},
        ],
        "goals": [{"part": "bolt", "seat": "bore_m16"}, {"part": "nut", "seat": "hex_m30"}],
        "ordered": False,
        "clutter": [{"part": "washer_m12"}],
    }
    jobs = [
        ("jp_pair_11", "/opt/repo/experiments/posefit/rescan_eval/jp_pair_11.json", [46011, 46012, 46013, 46014]),
        ("jp_stack_10", "/opt/repo/experiments/posefit/rescan_eval/jp_stack_10.json", [43010, 43011, 43012]),
        ("jp_ring_02", "/opt/repo/experiments/posefit/rescan_eval/jp_ring_02.json", [45002]),
        ("jp_pair_09", "/opt/repo/experiments/posefit/rescan_eval/jp_pair_09.json", [46009]),
        ("synth_cal_ring_028", synth_cal_ring_028, [100, 101, 102, 103]),
        ("synth_blind_right", synth_blind_right, [100, 101, 102, 103]),
        ("bolt_to_tray", "bolt_to_tray", [100, 101]),
        ("bolt_and_nut_to_fixture", "bolt_and_nut_to_fixture", [100, 101]),
    ]

    st_handle = run_selftest.spawn()
    handles = [eval_pair_task.spawn(lbl, spec, seeds) for lbl, spec, seeds in jobs]

    st_res = st_handle.get()
    print(f"=== SELFTEST rc={st_res['returncode']} ===")
    print(st_res["stdout"][-600:])
    if st_res["stderr"]:
        print("STDERR:", st_res["stderr"][-400:])

    all_rows = []
    for h in handles:
        all_rows.extend(h.get())

    print("\n=== PAIRED A/B RESULTS (base RC_WRIST_RESCAN=0 vs cand RC_WRIST_RESCAN=1) ===")
    base_scores, cand_scores = [], []
    base_pass, cand_pass = 0, 0
    base_stops, cand_stops = 0, 0
    max_act_cand = 0.0
    for r in all_rows:
        b, c = r["base"], r["cand"]
        base_scores.append(b["score"]); cand_scores.append(c["score"])
        base_pass += int(b["success"]); cand_pass += int(c["success"])
        base_stops += int(b["stop"] is not None); cand_stops += int(c["stop"] is not None)
        max_act_cand = max(max_act_cand, c["act_max"])
        delta = c["score"] - b["score"]
        flag = "++WIN" if delta > 5 else ("--LOSS" if delta < -5 else "=")
        print(
            f"{r['label']:24s} s={r['seed']:5d} | "
            f"BASE {b['score']:6.2f} ({'OK' if b['success'] else 'NO'} Q={b['quality']:.2f} st={b['steps']:4d} F={b['max_f']:5.1f} stop={b['stop']}) -> "
            f"CAND {c['score']:6.2f} ({'OK' if c['success'] else 'NO'} Q={c['quality']:.2f} st={c['steps']:4d} F={c['max_f']:5.1f} stop={c['stop']} rv={c['rescan_views']} act={c['act_max']:.2f}s) "
            f"| d={delta:+6.2f} {flag}"
        )
        if abs(delta) > 1.0 or c["rescan_views"] > 0:
            print(f"    base_parts={b['parts']} -> cand_parts={c['parts']}")

    n = len(all_rows)
    print(f"\nSUMMARY ({n} paired eps): pass {base_pass}/{n} -> {cand_pass}/{n} | mean {sum(base_scores)/n:.2f} -> {sum(cand_scores)/n:.2f} ({(sum(cand_scores)-sum(base_scores))/n:+.2f}) | stops {base_stops} -> {cand_stops} | max_act={max_act_cand:.3f}s")
