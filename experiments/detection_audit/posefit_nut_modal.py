"""Paired 136-start Modal GPU evaluation of posefit_nut_precision.diff on PoseFit v2 (1ca0e3b + c1c7501)."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import modal

CACHE = Path("/Users/keanu/.cache/keanudevin-audit")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libgles2", "openssl")
    .pip_install(
        "torch==2.14.1",
        "torchvision==0.29.1",
        "mujoco==4.0.1",
        "numpy==2.2.6",
        "pillow==13.0.0",
        "ultralytics==8.4.216",
        "opencv-python-headless==4.13.0.92",
        "scipy==1.18.1",
        "httpx==0.28.1",
    )
    .env({
        "YOLO_OFFLINE": "1",
        "YOLO_CONFIG_DIR": "/tmp/ultralytics",
        "NVIDIA_DRIVER_CAPABILITIES": "all",
        "MUJOCO_GL": "egl",
        "PYOPENGL_PLATFORM": "egl",
    })
)

if CACHE.is_dir():
    image = (
        image.add_local_dir(str(CACHE / "pack/reality-check-practice/engine/rc_engine"), "/pack/engine/rc_engine", ignore=["__pycache__"])
        .add_local_dir(str(CACHE / "rc-policy-top/opt/venv/lib/python3.12/site-packages"), "/runtime_site", ignore=["__pycache__"])
        .add_local_dir(str(CACHE / "chk-08e0-exp/policy"), "/pub-base/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "chk-08e0-exp/manifest.json"), "/pub-base/manifest.json")
        .add_local_dir(str(CACHE / "chk-08e0-nutq/policy"), "/pub-patched/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "chk-08e0-nutq/manifest.json"), "/pub-patched/manifest.json")
        .add_local_dir(str(CACHE / "chk-v2w"), "/weights")
        .add_local_file(str(CACHE / "matrix_pr20.py"), "/work/matrix_pr20.py")
    )

app = modal.App("keanudevin-posefit-nut-precision", image=image)


@app.function(gpu=["L40S", "A10G", "L4"], timeout=900, cpu=4)
def eval_batch(mode: str, specs: list[tuple[str, int, int]]) -> list[dict]:
    import importlib.util

    os.environ["RC_WEIGHTS_DIR"] = "/weights"
    pol_dir = "/pub-base" if mode == "base" else "/pub-patched"
    sys.path[:0] = ["/pack/engine", "/runtime_site", pol_dir]

    from rc_engine.episode import EpisodeManager
    from rc_engine.tasks import tabletop
    from policy.posefit_policy import PoseFitPolicy

    spec = importlib.util.spec_from_file_location("m", "/work/matrix_pr20.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    mt = m.matrix()

    pol = PoseFitPolicy()
    pol.load()
    rows = []
    for task, s0, s1 in specs:
        env = (
            tabletop.TabletopEnv(task)
            if task in ("bolt_to_tray", "bolt_and_nut_to_fixture")
            else tabletop.TabletopEnv(tabletop.TableTask.from_json(mt[task], default_visibility="public"))
        )
        mgr = EpisodeManager({task: env}, jpeg_quality=90)
        try:
            for seed in range(s0, s1):
                rst = mgr.reset({"task_id": task, "seed": seed, "camera_configuration": "three_view", "max_steps": 1200})
                ep_id, obs, step, done = rst["episode_id"], rst["observation"], 0, False
                done_hold = 0
                max_call_s = 0.0
                last = {}
                while not done and step < 1200:
                    t0 = time.monotonic()
                    out = pol.act({**obs, "episode_id": ep_id, "step": step})
                    dt = time.monotonic() - t0
                    if dt > max_call_s:
                        max_call_s = dt
                    acts = out["actions"] if out.get("type") == "action_chunk" else [out]
                    for a in acts:
                        if done or step >= 1200:
                            break
                        last = mgr.step({"episode_id": ep_id, "step": step, "action": a})
                        step = int(last["step"])
                        done = bool(last["done"])
                        obs = last["observation"]
                    if pol._ctrl is not None and pol._ctrl.stage == "done":
                        done_hold += len(acts)
                        if done_hold >= 32:
                            break
                    else:
                        done_hold = 0
                info = last.get("info") or {}
                peaks = info.get("safety_peaks") or {}
                over = (
                    float(peaks.get("tcp_force_n", 0.0)) > 150.0
                    or float(peaks.get("momentum_kg_m_s", 0.0)) > 25.0
                    or float(peaks.get("power_w", 0.0)) > 300.0
                )
                rows.append({
                    "mode": mode,
                    "task": task,
                    "seed": seed,
                    "success": bool(last.get("success")),
                    "score": round(float(last.get("score") or 0.0), 3),
                    "steps": step,
                    "protective_stop": info.get("protective_stop"),
                    "tcp_force_n": round(float(peaks.get("tcp_force_n", 0.0)), 1),
                    "over_150n": bool(over),
                    "max_call_s": round(max_call_s, 3),
                })
        finally:
            env.close()
    return rows


@app.local_entrypoint()
def main(out: str = "/Users/keanu/.cache/keanudevin-audit/posefit-nutq-136.json"):
    shards = [
        [("bolt_to_tray", 900, 920)],
        [("bolt_and_nut_to_fixture", 900, 910)],
        [("bolt_and_nut_to_fixture", 910, 920)],
        [("stack_24", 0, 8), ("stack_30", 0, 8)],
        [("ring_24", 0, 8), ("ring_30", 0, 8)],
        [("stand_16", 0, 8), ("stand_24", 0, 8)],
        [("stand_30", 0, 8), ("pair_16_30_any", 0, 8)],
        [("pair_24_24_bn", 0, 8), ("pair_30_36_nb", 0, 8)],
        [("pair_16_24_nb", 0, 8), ("pair_24_36_any", 0, 8)],
    ]
    jobs = [(mode, sh) for mode in ("base", "patched") for sh in shards]
    all_rows = [r for batch in eval_batch.starmap(jobs) for r in batch]
    Path(out).write_text(json.dumps(all_rows, indent=2))
    print(f"Saved {len(all_rows)} rows to {out}")
