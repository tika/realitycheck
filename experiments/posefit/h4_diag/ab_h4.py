"""Parallel Modal Paired A/B (RC_BOLT_TURN_GATE=0 vs 1) on H4 (s100-107), leaning-bolt judge-proxy tasks, P2, H1 + Selftest."""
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

app = modal.App("rc-posefit-h4-turngate-ab")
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
    env["RC_BOLT_TURN_GATE"] = "1"
    wdir = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"
    p = subprocess.run([sys.executable, "/opt/repo/scripts/selftest.py", "--weights", wdir], capture_output=True, text=True, env=env, cwd="/opt/repo")
    return {"rc": p.returncode, "out": p.stdout[-500:], "err": p.stderr[-300:]}


@app.function(image=image, gpu="T4", timeout=900, volumes={WORKSPACE_DIR: volume})
def eval_pair_task(label: str, task_spec: str, seeds: list[int]) -> list[dict[str, Any]]:
    import cv2

    volume.reload()
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")
    sys.path.insert(0, "/opt/repo")

    os.environ["RC_SAFETY_STOP"] = "enforce"
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60"

    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TabletopEnv, load_task_file
    from policy.posefit_policy import PoseFitPolicy

    if task_spec.endswith(".json"):
        task_obj = load_task_file(Path(task_spec), default_visibility="hidden")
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
        os.environ["RC_BOLT_TURN_GATE"] = flag
        env.render = True
        raw_obs = env.reset(seed)
        goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}
        task_id = task_obj.task_id if hasattr(task_obj, "task_id") else str(task_spec)
        instr = env.episode.instruction
        ep_id = f"{label}_s{seed}_g{flag}"
        act_max = 0.0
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
            act_max = max(act_max, time.perf_counter() - t0)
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
            "act_max": round(act_max, 3),
        }

    return [{"label": label, "seed": s, "base": run_one(s, "0"), "cand": run_one(s, "1")} for s in seeds]


@app.local_entrypoint()
def main() -> None:
    jobs = [
        ("H4_a", "/opt/repo/experiments/posefit/hidden_proxies/h1_m24_and_m36.json", [100, 101, 102, 103]),
        ("H4_b", "/opt/repo/experiments/posefit/hidden_proxies/h1_m24_and_m36.json", [104, 105, 106, 107]),
        ("H4_c", "/opt/repo/experiments/posefit/hidden_proxies/h1_m24_and_m36.json", [8100, 8101, 8102, 8103]),
        ("jp_stack_10", "/opt/repo/experiments/posefit/h4_diag/jp_stack_10.json", [43010, 43011, 43012]),
        ("jp_pair_15", "/opt/repo/experiments/posefit/h4_diag/jp_pair_15.json", [46015, 46016]),
        ("P2_fixture", "bolt_and_nut_to_fixture", [100, 101, 102, 103]),
        ("H1_stack", "/opt/repo/experiments/posefit/hidden_proxies/h1_washer_bolt_stack.json", [100, 101, 102, 103]),
    ]
    st_h = run_selftest.spawn()
    hs = [eval_pair_task.spawn(l, sp, sds) for l, sp, sds in jobs]
    st = st_h.get()
    print(f"=== SELFTEST rc={st['rc']} ===\n{st['out']}")
    rows = []
    for h in hs:
        rows.extend(h.get())

    print("\n=== PAIRED A/B: RC_BOLT_TURN_GATE=0 (BASE) vs 1 (CAND) ===")
    bs, cs = [], []
    bp, cp, bstp, cstp, bf150, cf150 = 0, 0, 0, 0, 0, 0
    for r in rows:
        b, c = r["base"], r["cand"]
        bs.append(b["score"]); cs.append(c["score"])
        bp += int(b["ok"]); cp += int(c["ok"])
        bstp += int(b["stop"] is not None); cstp += int(c["stop"] is not None)
        bf150 += int(b["max_f"] > 150.0); cf150 += int(c["max_f"] > 150.0)
        d = c["score"] - b["score"]
        tag = "++WIN" if d > 3 else ("--LOSS" if d < -3 else "=")
        print(
            f"{r['label']:12s} s={r['seed']:5d} | "
            f"BASE {b['score']:6.2f} ({'OK' if b['ok'] else 'NO'} Q={b['q']:.2f} st={b['st']:4d} F={b['max_f']:5.1f} stop={b['stop'] is not None}) -> "
            f"CAND {c['score']:6.2f} ({'OK' if c['ok'] else 'NO'} Q={c['q']:.2f} st={c['st']:4d} F={c['max_f']:5.1f} stop={c['stop'] is not None}) | d={d:+6.2f} {tag}"
        )
    n = len(rows)
    h4 = [r for r in rows if r["label"].startswith("H4_")]
    print(f"\nH4 (12 paired eps): pass {sum(r['base']['ok'] for r in h4)}/12 -> {sum(r['cand']['ok'] for r in h4)}/12 | "
          f"mean {sum(r['base']['score'] for r in h4)/12:.2f} -> {sum(r['cand']['score'] for r in h4)/12:.2f} | "
          f"stops {sum(r['base']['stop'] is not None for r in h4)} -> {sum(r['cand']['stop'] is not None for r in h4)}")
    print(f"ALL ({n} paired eps): pass {bp}/{n} -> {cp}/{n} | mean {sum(bs)/n:.2f} -> {sum(cs)/n:.2f} ({(sum(cs)-sum(bs))/n:+.2f}) | "
          f"stops {bstp} -> {cstp} | >150N {bf150} -> {cf150}")
