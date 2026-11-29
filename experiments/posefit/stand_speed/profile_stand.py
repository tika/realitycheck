"""20-second step-by-step stage profiler on H3_stand (lying + leaning) & RT14_stand_m16."""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

import modal

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-stand-profile")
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
def profile_stand() -> None:
    import cv2

    volume.reload()
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")
    sys.path.insert(0, "/opt/repo/experiments/posefit/eval_suite")

    os.environ["RC_SAFETY_STOP"] = "enforce"
    os.environ["RC_STAND_LAYDOWN_SPEED"] = "0"
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"

    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TableTask, TabletopEnv, load_task_file
    from suite_tasks import all_suite_tasks
    from policy.posefit_policy import PoseFitPolicy
    from policy.posefit.general_controller import SafeArm

    # Instrument SafeArm.move, SafeArm.turn, SafeArm.hold to log every single sub-call's step count!
    orig_move = SafeArm.move
    orig_turn = SafeArm.turn
    orig_hold = SafeArm.hold
    events = []
    cur_step = [0]

    def wrap_move(self, target_fn, Rd, grip, tol=0.006, timeout=180, speed=1.0, stall_tol=None):
        s0 = cur_step[0]
        res = yield from orig_move(self, target_fn, Rd, grip, tol=tol, timeout=timeout, speed=speed, stall_tol=stall_tol)
        events.append((s0, cur_step[0], f"move(tol={tol},spd={speed},ok={res})"))
        return res

    def wrap_turn(self, target, Rd, grip, n=24, max_sub=7):
        s0 = cur_step[0]
        yield from orig_turn(self, target, Rd, grip, n=n, max_sub=max_sub)
        events.append((s0, cur_step[0], f"turn(n={n})"))

    def wrap_hold(self, target, Rd, grip, steps):
        s0 = cur_step[0]
        yield from orig_hold(self, target, Rd, grip, steps)
        events.append((s0, cur_step[0], f"hold(g={grip},n={steps})"))

    SafeArm.move = wrap_move
    SafeArm.turn = wrap_turn
    SafeArm.hold = wrap_hold

    pol = PoseFitPolicy()
    pol.load()
    tmap = {lbl: spec for lbl, _, spec in all_suite_tasks()}

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    for lbl, seed in [("RT14_stand_m16_tray", 100), ("H3", 101), ("H3", 100)]:
        spec = tmap[lbl]
        if isinstance(spec, dict):
            task_obj = TableTask.from_json(spec, default_visibility="hidden")
        else:
            rel = spec.split("experiments/posefit/", 1)[-1]
            task_obj = load_task_file(Path("/opt/repo/experiments/posefit") / rel, default_visibility="hidden")
        env = TabletopEnv(task_obj)
        env.render = True
        raw_obs = env.reset(seed)
        goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
        instr = env.episode.instruction
        events.clear()
        cur_step[0] = 0
        last_stage = ""
        res = None
        print(f"\n================ {lbl} seed={seed} ================")
        while cur_step[0] < 1200:
            obs_dict = {
                "schema_version": 3,
                "episode_id": f"prof_{lbl}_{seed}",
                "task_id": task_obj.task_id,
                "step": cur_step[0],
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
            st = pol._ctrl.stage if pol._ctrl is not None else pol._phase
            if st != last_stage:
                events.append((cur_step[0], cur_step[0], f"STAGE->{st}"))
                last_stage = st
            items = act["actions"] if act.get("type") == "action_chunk" else [act]
            for idx, item in enumerate(items):
                env.render = (idx == len(items) - 1) or (cur_step[0] + 1 >= 1200)
                res = env.step(JointDelta(values=tuple(float(v) for v in item["values"]), gripper=float(item["gripper"])))
                raw_obs = res.obs
                cur_step[0] += 1
                if res.done or cur_step[0] >= 1200:
                    break
            if res is not None and res.done:
                break
        for s0, s1, desc in events:
            print(f"  [{s0:4d}..{s1:4d}] ({s1-s0:3d} st) {desc}")
        print(f"  TOTAL: st={cur_step[0]} score={res.score:.2f} ok={res.success}")


@app.local_entrypoint()
def main() -> None:
    profile_stand.remote()
