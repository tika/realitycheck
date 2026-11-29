"""Full 24-task (Core-6 + RedTeam-18) x N-seed Paired Modal A/B (RC_WRIST_RESCAN=0 vs 1).

Runs base (RC_WRIST_RESCAN=0) and candidate (RC_WRIST_RESCAN=1) on the EXACT SAME GPU,
same seeds, and RC_SAFETY_STOP=enforce, reporting per-family score, pass, Q, steps,
stops, >150 N, and slowest single /act call per coord/RESEARCH.md gates.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import modal

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-rescan-suite24")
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


@app.function(image=image, gpu="T4", timeout=900, volumes={WORKSPACE_DIR: volume})
def eval_task_paired(
    task_label: str,
    group: str,
    task_spec: Any,
    seeds: list[int],
    weights_subpath: str,
) -> list[dict[str, Any]]:
    import cv2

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
        os.environ["RC_WRIST_RESCAN"] = flag
        env.render = True
        raw_obs = env.reset(seed)
        goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
        task_id = task_obj.task_id if hasattr(task_obj, "task_id") else str(task_spec)
        instr = env.episode.instruction
        ep_id = f"{task_label}_s{seed}_r{flag}"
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
        }

    rows = []
    for s in seeds:
        rows.append({
            "task": task_label,
            "group": group,
            "seed": s,
            "base": run_one(s, "0"),
            "cand": run_one(s, "1"),
        })
    return rows


@app.local_entrypoint()
def main(
    n_seeds: int = 4,
    weights_subpath: str = "track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60",
    out: str = "/tmp/rescan_suite24_ab.json",
) -> None:
    import numpy as np

    sys.path.insert(0, str(REPO_ROOT / "experiments" / "posefit" / "eval_suite"))
    from suite_tasks import all_suite_tasks

    tasks = all_suite_tasks()
    seeds = [100 + i for i in range(n_seeds)]
    jobs = [(lbl, grp, spec, seeds, weights_subpath) for lbl, grp, spec in tasks]
    print(f"=== Running {len(tasks)} tasks x {n_seeds} seeds = {len(tasks)*n_seeds} paired A/B episodes across {len(jobs)} T4 GPUs ===")
    t0 = time.monotonic()

    all_rows: list[dict[str, Any]] = []
    for batch in eval_task_paired.starmap(jobs):
        all_rows.extend(batch)
    wall = time.monotonic() - t0

    print(f"\n{'Task':<26} {'Pass B->C':>10} {'Score B->C':>16} {'Q B->C':>13} {'Steps B->C':>13} {'Stop':>6} {'F>150':>6} {'RV':>3}")
    print("-" * 102)
    b_means, c_means = {}, {}
    for lbl, grp, _ in tasks:
        sub = [r for r in all_rows if r["task"] == lbl]
        bp = sum(r["base"]["success"] for r in sub)
        cp = sum(r["cand"]["success"] for r in sub)
        bs = float(np.mean([r["base"]["score"] for r in sub]))
        cs = float(np.mean([r["cand"]["score"] for r in sub]))
        bq = float(np.mean([r["base"]["quality"] for r in sub]))
        cq = float(np.mean([r["cand"]["quality"] for r in sub]))
        bst = float(np.mean([r["base"]["steps"] for r in sub]))
        cst = float(np.mean([r["cand"]["steps"] for r in sub]))
        bstp = sum(1 for r in sub if r["base"]["stop"] is not None)
        cstp = sum(1 for r in sub if r["cand"]["stop"] is not None)
        bf = sum(1 for r in sub if r["base"]["max_f"] > 150.0)
        cf = sum(1 for r in sub if r["cand"]["max_f"] > 150.0)
        rv = sum(1 for r in sub if r["cand"]["rescan_views"] > 0)
        b_means[lbl] = bs; c_means[lbl] = cs
        print(f"{lbl:<26} {bp:2d}->{cp:2d}/{len(sub):<2d}  {bs:6.2f}->{cs:6.2f}  {bq:4.2f}->{cq:4.2f}  {bst:5.0f}->{cst:5.0f}  {bstp:2d}->{cstp:2d}  {bf:2d}->{cf:2d}  {rv:3d}")

    b_core = (b_means["P1"] + b_means["P2"] + 1.5 * (b_means["H1"] + b_means["H2"] + b_means["H3"] + b_means["H4"])) / 8.0
    c_core = (c_means["P1"] + c_means["P2"] + 1.5 * (c_means["H1"] + c_means["H2"] + c_means["H3"] + c_means["H4"])) / 8.0
    rt = [r for r in all_rows if r["group"] == "redteam"]
    b_rt = float(np.mean([r["base"]["score"] for r in rt]))
    c_rt = float(np.mean([r["cand"]["score"] for r in rt]))
    b_tot = sum(r["base"]["success"] for r in all_rows)
    c_tot = sum(r["cand"]["success"] for r in all_rows)
    b_stp = sum(1 for r in all_rows if r["base"]["stop"] is not None)
    c_stp = sum(1 for r in all_rows if r["cand"]["stop"] is not None)
    b_f150 = [f"{r['task']}:{r['seed']}" for r in all_rows if r["base"]["max_f"] > 150.0]
    c_f150 = [f"{r['task']}:{r['seed']}" for r in all_rows if r["cand"]["max_f"] > 150.0]
    new_f150 = sorted(set(c_f150) - set(b_f150))
    b_act = max(r["base"]["act_max"] for r in all_rows)
    c_act = max(r["cand"]["act_max"] for r in all_rows)
    gained = [(r["task"], r["seed"], r["base"]["score"], r["cand"]["score"]) for r in all_rows if r["cand"]["score"] - r["base"]["score"] > 3.0]
    lost = [(r["task"], r["seed"], r["base"]["score"], r["cand"]["score"]) for r in all_rows if r["base"]["score"] - r["cand"]["score"] > 3.0]

    print("-" * 102)
    print(f"CORE-6 WEIGHTED : {b_core:.2f} -> {c_core:.2f} ({c_core - b_core:+.2f})")
    print(f"REDTEAM-18 MEAN : {b_rt:.2f} -> {c_rt:.2f} ({c_rt - b_rt:+.2f})")
    print(f"ALL-24 PASS     : {b_tot}/{len(all_rows)} -> {c_tot}/{len(all_rows)} | stops {b_stp}->{c_stp} | >150N {len(b_f150)}->{len(c_f150)} new={new_f150}")
    print(f"MAX ACT (s)     : base={b_act:.3f}s -> cand={c_act:.3f}s | wall={wall:.1f}s")
    print(f"GAINED (>3pt)   : {gained}")
    print(f"LOST   (>3pt)   : {lost}")

    Path(out).write_text(json.dumps({
        "core6": [round(b_core, 2), round(c_core, 2)],
        "rt18": [round(b_rt, 2), round(c_rt, 2)],
        "pass": [b_tot, c_tot, len(all_rows)],
        "stops": [b_stp, c_stp],
        "over150": [len(b_f150), len(c_f150), new_f150],
        "max_act": [b_act, c_act],
        "gained": gained,
        "lost": lost,
        "rows": all_rows,
    }, indent=2))
    print(f"Saved to {out}")
