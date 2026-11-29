"""Paired Modal A/B (RC_STAND_LAYDOWN_SPEED=0 vs 1) + Selftest across 44 stand & leaning-bolt episodes."""
from __future__ import annotations

import base64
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

app = modal.App("rc-posefit-stand-laydown-speed-ab")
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
    volume.reload()
    env = dict(os.environ)
    env["PYTHONPATH"] = "/opt/repo:/opt/rc_sdk_pkg"
    env["RC_STAND_LAYDOWN_SPEED"] = "1"
    wdir = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"
    p = subprocess.run([sys.executable, "/opt/repo/scripts/selftest.py", "--weights", wdir], capture_output=True, text=True, env=env, cwd="/opt/repo")
    return {"rc": p.returncode, "out": p.stdout[-450:]}


@app.function(image=image, gpu="T4", timeout=900, volumes={WORKSPACE_DIR: volume})
def eval_task(label: str, task_spec: Any, seeds: list[int]) -> list[dict[str, Any]]:
    import cv2

    volume.reload()
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")

    os.environ["RC_SAFETY_STOP"] = "enforce"
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"

    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TableTask, TabletopEnv, load_task_file
    from policy.posefit_policy import PoseFitPolicy

    if isinstance(task_spec, dict):
        task_obj = TableTask.from_json(task_spec, default_visibility="hidden")
    elif isinstance(task_spec, str) and task_spec.endswith(".json"):
        rel = task_spec.split("experiments/posefit/", 1)[-1]
        task_obj = load_task_file(Path("/opt/repo/experiments/posefit") / rel, default_visibility="hidden")
    else:
        task_obj = task_spec

    env = TabletopEnv(task_obj)
    env.render = True
    pol = PoseFitPolicy()
    pol.load()

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    def run_one(seed: int, flag: str) -> dict[str, Any]:
        os.environ["RC_STAND_LAYDOWN_SPEED"] = flag
        env.render = True
        raw_obs = env.reset(seed)
        goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
        task_id = task_obj.task_id if hasattr(task_obj, "task_id") else str(task_spec)
        instr = env.episode.instruction
        step = 0
        res = None
        while step < 1200:
            obs_dict = {
                "schema_version": 3,
                "episode_id": f"{label}_{seed}_s{flag}",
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
        q_vals = [float(getattr(g, "quality", 0.0)) for g in ev.goals]
        return {
            "ok": bool(res.success) if res else False,
            "score": round(float(res.score) if res else 0.0, 2),
            "q": round(min(q_vals) if q_vals else 0.0, 3),
            "st": int(step),
            "stop": env.protective_stop,
            "max_f": round(float(env.safety_peaks.get("tcp_force_n", 0.0)), 1),
        }

    return [{"label": label, "seed": s, "base": run_one(s, "0"), "cand": run_one(s, "1")} for s in seeds]


@app.local_entrypoint()
def main() -> None:
    import numpy as np

    sys.path.insert(0, str(REPO_ROOT / "experiments" / "posefit" / "eval_suite"))
    from suite_tasks import all_suite_tasks

    tmap = {lbl: spec for lbl, _, spec in all_suite_tasks()}
    jobs = [
        ("H3_stand", tmap["H3"], list(range(100, 108))),
        ("RT14_stand_m16", tmap["RT14_stand_m16_tray"], list(range(100, 108))),
        ("RT15_stand_m24", tmap["RT15_stand_m24_with_decoy"], list(range(100, 108))),
        ("H1_stack", tmap["H1"], list(range(100, 108))),
        ("P2_fixture", tmap["P2"], list(range(100, 108))),
        ("RT03_3bolts", tmap["RT03_three_bolts_ordered"], list(range(100, 104))),
    ]
    st_h = run_selftest.spawn()
    hs = [eval_task.spawn(l, sp, sds) for l, sp, sds in jobs]
    st = st_h.get()
    print(f"=== SELFTEST rc={st['rc']} ===\n{st['out']}")

    rows = []
    for h in hs:
        rows.extend(h.get())

    print(f"\n{'Task':<18} {'Pass B->C':>10} {'Score B->C':>16} {'Delta':>7} {'Q B->C':>13} {'Steps B->C':>13} {'Stop':>6} {'MaxF B->C':>12}")
    print("-" * 102)
    for l, _, _ in jobs:
        sub = [r for r in rows if r["label"] == l]
        bp = sum(r["base"]["ok"] for r in sub); cp = sum(r["cand"]["ok"] for r in sub)
        bs = float(np.mean([r["base"]["score"] for r in sub])); cs = float(np.mean([r["cand"]["score"] for r in sub]))
        bq = float(np.mean([r["base"]["q"] for r in sub])); cq = float(np.mean([r["cand"]["q"] for r in sub]))
        bst = float(np.mean([r["base"]["st"] for r in sub])); cst = float(np.mean([r["cand"]["st"] for r in sub]))
        bstp = sum(1 for r in sub if r["base"]["stop"] is not None); cstp = sum(1 for r in sub if r["cand"]["stop"] is not None)
        bmf = max(r["base"]["max_f"] for r in sub); cmf = max(r["cand"]["max_f"] for r in sub)
        print(f"{l:<18} {bp:2d}->{cp:2d}/{len(sub):<2d}  {bs:6.2f}->{cs:6.2f}  {cs-bs:+6.2f}  {bq:4.2f}->{cq:4.2f}  {bst:5.0f}->{cst:5.0f}  {bstp:2d}->{cstp:2d}  {bmf:5.1f}->{cmf:5.1f}")

    # Show any per-seed loss > 2pt
    losses = [(r["label"], r["seed"], r["base"]["score"], r["cand"]["score"], r["cand"]["stop"]) for r in rows if r["cand"]["score"] < r["base"]["score"] - 2.0]
    wins = [(r["label"], r["seed"], r["base"]["score"], r["cand"]["score"]) for r in rows if r["cand"]["score"] > r["base"]["score"] + 2.0]
    print(f"\nALL ({len(rows)} paired eps): pass {sum(r['base']['ok'] for r in rows)}->{sum(r['cand']['ok'] for r in rows)} | "
          f"mean {np.mean([r['base']['score'] for r in rows]):.2f}->{np.mean([r['cand']['score'] for r in rows]):.2f} | "
          f"stops {sum(r['base']['stop'] is not None for r in rows)}->{sum(r['cand']['stop'] is not None for r in rows)} | "
          f">150N {sum(r['base']['max_f']>150 for r in rows)}->{sum(r['cand']['max_f']>150 for r in rows)}")
    print(f"WINS (>2pt, {len(wins)}): {wins[:12]}")
    print(f"LOSSES (>2pt, {len(losses)}): {losses}")
