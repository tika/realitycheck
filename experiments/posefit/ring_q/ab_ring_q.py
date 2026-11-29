"""4-way Modal A/B sweep for H3 RING precision Q (RC_RING_Q_MODE=0,1,2,3) across 16 M30 + 8 M24 seeds."""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path
from typing import Any

import modal

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-ring-q-ab")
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
def run_selftest() -> dict[str, Any]:
    import subprocess
    volume.reload()
    env = dict(os.environ)
    env["PYTHONPATH"] = "/opt/repo:/opt/rc_sdk_pkg"
    env["RC_RING_Q_FIX"] = "1"
    wdir = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"
    p = subprocess.run([sys.executable, "/opt/repo/scripts/selftest.py", "--weights", wdir], capture_output=True, text=True, env=env, cwd="/opt/repo")
    return {"rc": p.returncode, "out": p.stdout[-450:]}


@app.function(image=image, gpu="T4", timeout=600, volumes={WORKSPACE_DIR: volume})
def eval_mode(mode: int) -> dict[str, Any]:
    import cv2
    import numpy as np

    volume.reload()
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")
    sys.path.insert(0, "/opt/repo/experiments/posefit/eval_suite")

    os.environ["RC_SAFETY_STOP"] = "enforce"
    os.environ["RC_RING_Q_FIX"] = str(mode)
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"

    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TableTask, TabletopEnv, load_task_file
    from suite_tasks import all_suite_tasks
    from policy.posefit_policy import PoseFitPolicy

    pol = PoseFitPolicy()
    pol.load()

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    tasks = {lbl: spec for lbl, _, spec in all_suite_tasks() if lbl in ("H2", "RT17_ring_toss_m24")}
    rows = []
    for lbl, seeds in [("H2", list(range(100, 108)) + list(range(8100, 8108))), ("RT17_ring_toss_m24", list(range(100, 108)))]:
        spec = tasks[lbl]
        if isinstance(spec, dict):
            task_obj = TableTask.from_json(spec, default_visibility="hidden")
        else:
            rel = spec.split("experiments/posefit/", 1)[-1]
            task_obj = load_task_file(Path("/opt/repo/experiments/posefit") / rel, default_visibility="hidden")
        env = TabletopEnv(task_obj)
        for s in seeds:
            env.render = True
            raw_obs = env.reset(s)
            goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
            instr = env.episode.instruction
            step = 0
            res = None
            while step < 1200:
                obs_dict = {
                    "schema_version": 3,
                    "episode_id": f"{lbl}_{s}_m{mode}",
                    "task_id": task_obj.task_id,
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
                act = pol.act(obs_dict)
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
            q = float(ev.goals[0].quality) if ev.goals else 0.0
            rows.append({
                "task": lbl,
                "seed": s,
                "ok": bool(res.success),
                "score": round(float(res.score), 2),
                "q": round(q, 3),
                "st": step,
                "stop": env.protective_stop,
                "max_f": round(float(env.safety_peaks.get("tcp_force_n", 0.0)), 1),
            })
    return {"mode": mode, "rows": rows}


@app.local_entrypoint()
def main() -> None:
    import numpy as np
    st_h = run_selftest.spawn()
    res = list(eval_mode.map([0, 1]))
    st = st_h.get()
    print(f"=== SELFTEST rc={st['rc']} ===\n{st['out']}")
    for item in res:
        m = item["mode"]
        rows = item["rows"]
        print(f"\n=== RC_RING_Q_FIX={m} ===")
        for t in ("H2", "RT17_ring_toss_m24"):
            sub = [r for r in rows if r["task"] == t]
            ok = sum(r["ok"] for r in sub)
            sc = float(np.mean([r["score"] for r in sub]))
            q = float(np.mean([r["q"] for r in sub]))
            st_m = float(np.mean([r["st"] for r in sub]))
            stp = sum(1 for r in sub if r["stop"] is not None)
            mf = max(r["max_f"] for r in sub)
            print(f"  {t:20s}: pass={ok:2d}/{len(sub):<2d} mean={sc:6.2f} Q={q:.3f} st={st_m:5.1f} stops={stp} maxF={mf:5.1f}N")
    m0 = {(r["task"], r["seed"]): r for r in res[0]["rows"]}
    m1 = res[1]["rows"]
    wins = sum(1 for r in m1 if r["score"] > m0[(r["task"], r["seed"])]["score"] + 1.0)
    losses = sum(1 for r in m1 if r["score"] < m0[(r["task"], r["seed"])]["score"] - 1.0)
    print(f"  FIX vs BASE (24 seeds): wins={wins}, losses={losses}")
