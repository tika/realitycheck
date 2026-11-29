"""Exact MuJoCo contact-geom + Q-limiter physics diagnostic for remaining >150N stops and Q bottlenecks."""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

import modal

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-physics-probe")
volume = modal.Volume.from_name("rc-workspace", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libegl1", "libgl1", "libglx-mesa0", "libgl1-mesa-dri", "libglib2.0-0", "libgomp1")
    .uv_pip_install("mujoco==4.0.1", "ultralytics>=8.3.0", "opencv-python-headless", "pillow==13.0.0", "scipy")
    .env({"MUJOCO_GL": "egl", "NVIDIA_DRIVER_CAPABILITIES": "all", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "PYTHONUNBUFFERED": "1"})
    .add_local_dir(str(RC_ENV_ROOT / "engine" / "rc_engine"), remote_path="/opt/rc_engine_pkg/rc_engine")
    .add_local_dir(str(RC_ENV_ROOT / "starter" / "rc_sdk" / "rc_sdk"), remote_path="/opt/rc_sdk_pkg/rc_sdk")
    .add_local_dir(str(REPO_ROOT), remote_path="/opt/repo", ignore=[".git", ".venv", "__pycache__", "*.pyc", "experiments/sam3", "experiments/posefit/runs"])
)


@app.function(image=image, gpu="T4", timeout=300, volumes={"/workspace": volume})
def probe():
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")
    sys.path.insert(0, "/opt/repo/experiments/posefit/eval_suite")
    os.environ["RC_WEIGHTS_DIR"] = "/workspace/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"
    os.environ["RC_SAFETY_STOP"] = "enforce"

    import cv2
    import mujoco
    import numpy as np
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TableTask, TabletopEnv, load_task_file
    from policy.posefit_policy import PoseFitPolicy
    from suite_tasks import RED_TEAM_SPECS

    pol = PoseFitPolicy()
    pol.load()

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    cases = [
        ("H4", "experiments/posefit/hidden_proxies/h1_m24_and_m36.json", 100),
        ("H4", "experiments/posefit/hidden_proxies/h1_m24_and_m36.json", 102),
        ("H4", "experiments/posefit/hidden_proxies/h1_m24_and_m36.json", 105),
        ("H4", "experiments/posefit/hidden_proxies/h1_m24_and_m36.json", 107),
    ]

    for label, spec, seed in cases:
        if isinstance(spec, dict):
            task = TableTask.from_json(spec, default_visibility="hidden")
        elif isinstance(spec, str) and spec.endswith(".json"):
            task = load_task_file(Path("/opt/repo") / spec, default_visibility="hidden")
        else:
            task = spec
        env = TabletopEnv(task)
        env.render = True
        raw_obs = env.reset(seed)
        instr = env.episode.instruction if env.episode is not None else env.task.instruction
        goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
        step = 0
        peak_step = -1
        peak_f = 0.0
        peak_contacts = []
        peak_info = ""
        last_st = ""

        while step < 1200:
            obs_d = {
                "schema_version": 3, "episode_id": f"probe-{label}-s{seed}", "step": step,
                "task_id": env.task.task_id, "instruction": instr,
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
            act = pol.act(obs_d)
            cur_st = pol._ctrl.stage if pol._ctrl else pol._phase
            if cur_st != last_st and pol._env is not None and "bolt_m24x70_0" in pol._env._parts:
                gp, gr = env.part_pose("target_bolt")
                ep, er = pol._env.part_pose("bolt_m24x70_0")
                dot = float(gr[:, 0] @ er[:, 0])
                print(f"  [s{seed} step={step:3d} {cur_st:22s}] GT_ax={np.round(gr[:,0],2)} EST_ax={np.round(er[:,0],2)} dot={dot:+.2f} dpos={np.linalg.norm(ep[:2]-gp[:2])*1e3:.1f}mm")
                last_st = cur_st
            acts = act["actions"] if act.get("type") == "action_chunk" else [act]
            for i, a in enumerate(acts):
                env.render = (i == len(acts) - 1)
                res = env.step(JointDelta(values=tuple(float(v) for v in a["values"]), gripper=float(a["gripper"])))
                raw_obs = res.obs
                cur_f = float(env.safety_peaks.get("tcp_force_n", 0.0))
                if cur_f > peak_f:
                    peak_f = cur_f
                    peak_step = step
                    st = pol._ctrl.stage if pol._ctrl else pol._phase
                    peak_info = f"step={step} stage={st} grip_cmd={a['gripper']:.2f} grip_obs={raw_obs.gripper:.2f} ee_z={raw_obs.ee_pos[2]:.4f}"
                    c_list = []
                    m, d = env.model, env.data
                    for ci in range(d.ncon):
                        c = d.contact[ci]
                        g1 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, c.geom1) or f"g{c.geom1}"
                        g2 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_GEOM, c.geom2) or f"g{c.geom2}"
                        b1 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[c.geom1]) or ""
                        b2 = mujoco.mj_id2name(m, mujoco.mjtObj.mjOBJ_BODY, m.geom_bodyid[c.geom2]) or ""
                        f6 = np.zeros(6)
                        mujoco.mj_contactForce(m, d, ci, f6)
                        fn = float(np.linalg.norm(f6[:3]))
                        if fn > 15.0:
                            c_list.append((round(fn, 1), f"{b1}/{g1} <-> {b2}/{g2}", round(float(c.pos[2]), 4)))
                    c_list.sort(reverse=True)
                    peak_contacts = c_list[:5]
                step += 1
                if res.done or step >= 1200:
                    break
            if res.done:
                break

        ev = env.evaluate()
        print(f"\n=== {label} s{seed}: succ={res.success} score={res.score:.1f} steps={step} pstop={env.protective_stop} peakF={peak_f:.1f}N ===")
        print(f"  PEAK: {peak_info}")
        for fn, pair, cz in peak_contacts:
            print(f"    contact {fn:6.1f}N @ z={cz:.4f}: {pair}")
        for g in env.task.goals:
            gm = env.goal_measures(g)
            print(f"  GOAL {g.part}->{g.seat or g.on} met={gm.met if hasattr(gm,'met') else gm}:")
            if isinstance(gm, dict):
                print("   ", gm)
            elif isinstance(gm, (list, tuple)):
                for mm in gm:
                    print("   ", mm)
        for gs in ev.goals:
            print(f"  EVAL_GOAL: {gs}")


@app.local_entrypoint()
def main():
    probe.remote()
