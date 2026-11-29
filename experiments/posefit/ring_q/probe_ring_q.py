"""Fast 1-GPU forensic probe on H2 (h2_washer_on_bolt M30) & RT17 (M24) ring quality Q limiters."""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

import modal

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-ring-q-diag")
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
def run_diag() -> None:
    import cv2
    import numpy as np

    volume.reload()
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")
    sys.path.insert(0, "/opt/repo/experiments/posefit/eval_suite")

    os.environ["RC_SAFETY_STOP"] = "enforce"
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"

    from rc_engine.schema import JointDelta
    from rc_engine.score import measurement_quality
    from rc_engine.tasks.tabletop import TableTask, TabletopEnv, load_task_file
    from suite_tasks import all_suite_tasks
    from policy.posefit_policy import PoseFitPolicy

    pol = PoseFitPolicy()
    pol.load()

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    tasks = {lbl: spec for lbl, _, spec in all_suite_tasks() if lbl in ("H2", "RT17_ring_toss_m24")}

    for lbl, seeds in [("H2", [100, 101, 102, 103, 104, 105, 106, 107]), ("RT17_ring_toss_m24", [100, 101, 102, 103])]:
        spec = tasks[lbl]
        if isinstance(spec, dict):
            task_obj = TableTask.from_json(spec, default_visibility="hidden")
        else:
            rel = spec.split("experiments/posefit/", 1)[-1]
            task_obj = load_task_file(Path("/opt/repo/experiments/posefit") / rel, default_visibility="hidden")

        env = TabletopEnv(task_obj)
        print(f"\n================ {lbl} ================")
        for seed in seeds:
            env.render = True
            raw_obs = env.reset(seed)
            goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
            instr = env.episode.instruction
            w_name = next(p.name for p in task_obj.parts if p.part.shape == "washer")
            b_name = next(p.name for p in task_obj.parts if p.part.shape == "bolt" and p.name == task_obj.goals[0].on)
            gt_w0, _ = env.part_pose(w_name)
            gt_b0 = env.bolt_points(b_name)["centre"]

            step = 0
            latched_err = None
            survey_err = None
            res = None
            while step < 1200:
                obs_dict = {
                    "schema_version": 3,
                    "episode_id": f"{lbl}_{seed}",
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
                if survey_err is None and pol._ctrl is not None and pol._env is not None:
                    ew = pol._env.part_pose("washer_m33_0")[0]
                    eb_id = next(k for k, v in pol._env._parts.items() if v.part.shape == "bolt")
                    eb = pol._env.bolt_points(eb_id)["centre"]
                    survey_err = (np.linalg.norm(ew[:2] - gt_w0[:2]) * 1e3, np.linalg.norm(eb[:2] - gt_b0[:2]) * 1e3)
                if latched_err is None and pol._env and pol._env._held_part == "washer_m33_0":
                    gt_w, _ = env.part_pose(w_name)
                    ew = pol._env.part_pose("washer_m33_0")[0]
                    latched_err = (ew[:2] - gt_w[:2]) * 1e3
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
            ms = env.goal_measures(task_obj.goals[0]) or []
            m_str = ", ".join(f"{getattr(m, 'label', getattr(m, 'what', '?'))}={m.err*1e3:.2f}/{m.tol*1e3:.2f}(mq={measurement_quality(m.err,m.tol):.2f})" if "tilt" not in str(m) else f"{getattr(m, 'label', getattr(m, 'what', '?'))}={np.degrees(m.err):.2f}deg(mq={measurement_quality(m.err,m.tol):.2f})" for m in ms)
            w_end, _ = env.part_pose(w_name)
            b_end = env.bolt_points(b_name)["under_head"]
            l_str = f"({latched_err[0]:+.1f},{latched_err[1]:+.1f})mm" if latched_err is not None else "None"
            s_str = f"w={survey_err[0]:.2f}mm,b={survey_err[1]:.2f}mm" if survey_err else "None"
            print(f"  s={seed}: ok={res.success} sc={res.score:6.2f} st={step:3d} Q={ev.goals[0].quality:.2f} | surv({s_str}) latch={l_str} | {m_str}")


@app.local_entrypoint()
def main() -> None:
    run_diag.remote()
