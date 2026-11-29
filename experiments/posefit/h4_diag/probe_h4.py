"""Fast 1-GPU forensic probe on H4 (h1_m24_and_m36.json) seeds 100, 102, 105, 107 (153-182 N crashes)."""
from __future__ import annotations

import base64
import os
import sys
from pathlib import Path

import modal

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-h4-diag")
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
def run_diag(seeds: list[int] = [100, 101, 102, 105, 107]) -> None:
    import cv2
    import numpy as np

    volume.reload()
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")

    os.environ["RC_SAFETY_STOP"] = "enforce"
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"

    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TabletopEnv, load_task_file
    from policy.posefit_policy import PoseFitPolicy

    task_obj = load_task_file(
        Path("/opt/repo/experiments/posefit/hidden_proxies/h1_m24_and_m36.json"),
        default_visibility="hidden",
    )
    env = TabletopEnv(task_obj)
    env.render = True
    pol = PoseFitPolicy()
    pol.load()

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    for seed in seeds:
        env.render = True
        raw_obs = env.reset(seed)
        goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
        instr = env.episode.instruction

        # Ground truth bolt body id and bore_m24 XY
        bolt_gt_name = next(p.name for p in task_obj.parts if p.part.part_id == "bolt_m24x70")
        bolt_bid = env.model.body(f"part_{bolt_gt_name}").id
        bolt_spec = next(p.part for p in task_obj.parts if p.part.part_id == "bolt_m24x70")
        gt_bore = np.array(env.seats["bore_m24"].xy, dtype=float)
        gt_top_z = float(env.seats["bore_m24"].top_z)

        bpos0 = env.data.xpos[bolt_bid].copy()
        brot0 = env.data.xmat[bolt_bid].reshape(3, 3).copy()
        print(f"\n================ H4 seed={seed} ================")
        print(f"  GT init bolt: xy=({bpos0[0]:.3f},{bpos0[1]:.3f}) z={bpos0[2]:.3f} ax_z={abs(brot0[2,0]):.2f} | GT bore=({gt_bore[0]:.4f},{gt_bore[1]:.4f})")

        step = 0
        last_stage = ""
        logged_grasp = False
        logged_insert_enter = False
        res = None
        while step < 1200:
            obs_dict = {
                "schema_version": 3,
                "episode_id": f"h4_diag_{seed}",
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
            st = pol._ctrl.stage if pol._ctrl is not None else pol._phase
            if st != last_stage:
                # Log stage transitions & bolt pose error!
                bpos = env.data.xpos[bolt_bid]
                brot = env.data.xmat[bolt_bid].reshape(3, 3)
                gt_tip = bpos + bolt_spec.tip_x * brot[:, 0]
                est_info = ""
                if pol._env and "bolt_m24x70_0" in pol._env._part_poses:
                    epos, erot = pol._env.part_pose("bolt_m24x70_0")
                    etip = pol._env.bolt_points("bolt_m24x70_0")["tip"]
                    est_bore = np.array(pol._env.seats["bore_m24"].xy, dtype=float)
                    fix_err = np.linalg.norm(est_bore - gt_bore) * 1e3
                    tip_err = (etip - gt_tip) * 1e3
                    pos_err = (epos - bpos) * 1e3
                    est_info = (
                        f" | fix_err={fix_err:.1f}mm pos_err=({pos_err[0]:+.1f},{pos_err[1]:+.1f},{pos_err[2]:+.1f})mm "
                        f"tip_err=({tip_err[0]:+.1f},{tip_err[1]:+.1f},{tip_err[2]:+.1f})mm "
                        f"gt_tip_vs_bore=({(gt_tip[0]-gt_bore[0])*1e3:+.1f},{(gt_tip[1]-gt_bore[1])*1e3:+.1f},{(gt_tip[2]-gt_top_z)*1e3:+.1f})mm "
                        f"gt_ax_z={brot[2,0]:+.2f} held={pol._env._held_part}"
                    )
                print(f"  [st={step:4d}] STAGE -> {st:22s}{est_info}")
                last_stage = st

            # Check when latch happens on bolt_m24x70_0
            if (not logged_grasp) and pol._env and pol._env._held_part == "bolt_m24x70_0" and pol._env._held_local is not None:
                logged_grasp = True
                p_loc = pol._env._held_local[0]
                bpos = env.data.xpos[bolt_bid]
                epos, _ = pol._env.part_pose("bolt_m24x70_0")
                print(f"  [st={step:4d}] LATCH bolt_m24x70_0: p_local={np.round(p_loc*1e3,1)}mm (latched_err={(epos-bpos)*1e3})")

            items = act["actions"] if act.get("type") == "action_chunk" else [act]
            for idx, item in enumerate(items):
                env.render = (idx == len(items) - 1) or (step + 1 >= 1200)
                res = env.step(JointDelta(values=tuple(float(v) for v in item["values"]), gripper=float(item["gripper"])))
                raw_obs = res.obs
                step += 1
                # Print force spikes > 60 N during bolt_insert!
                if "bolt_m24x70_0_insert" in st or env.protective_stop is not None:
                    f_cur = float(env.safety_peaks.get("tcp_force_n", 0.0))
                    # Read instantaneous force if available or track peak jumps
                    if step % 10 == 0 or env.protective_stop is not None:
                        bpos = env.data.xpos[bolt_bid]
                        brot = env.data.xmat[bolt_bid].reshape(3, 3)
                        gt_tip = bpos + bolt_spec.tip_x * brot[:, 0]
                        etip = pol._env.bolt_points("bolt_m24x70_0")["tip"]
                        gt_head = bpos + bolt_spec.head_local_x * brot[:, 0]
                        hand_p = pol._env._hand_pose()[0]
                        print(
                            f"    [st={step:4d}] peakF={f_cur:5.1f}N stop={env.protective_stop} "
                            f"gt_tip_bore=({(gt_tip[0]-gt_bore[0])*1e3:+.1f},{(gt_tip[1]-gt_bore[1])*1e3:+.1f},dz={(gt_tip[2]-gt_top_z)*1e3:+.1f})mm "
                            f"est_tip_bore=({(etip[0]-gt_bore[0])*1e3:+.1f},{(etip[1]-gt_bore[1])*1e3:+.1f},dz={(etip[2]-gt_top_z)*1e3:+.1f})mm "
                            f"gt_ax=({brot[0,0]:+.2f},{brot[1,0]:+.2f},{brot[2,0]:+.2f}) hand_z={hand_p[2]:.3f}"
                        )
                if res.done or step >= 1200:
                    break
            if res is not None and res.done:
                break
        print(f"  RESULT seed={seed}: ok={res.success} score={res.score:.2f} st={step} stop={env.protective_stop} maxF={env.safety_peaks.get('tcp_force_n',0):.1f}")


@app.local_entrypoint()
def main() -> None:
    run_diag.remote()
