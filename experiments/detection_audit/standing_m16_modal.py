"""Paired Modal GPU evaluation of standing_m16.diff on keanucz fb2712a + nfc22 b8a4275."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import modal

CACHE = Path("/Users/keanu/.cache/keanudevin-audit")

# Exact same base pip_install layer as timeout_modal_gpu.py so the base CUDA/EGL image is 100% cached.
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
        .add_local_dir(str(CACHE / "pub-fb2712a/policy"), "/pub-base/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "pub-fb2712a/manifest.json"), "/pub-base/manifest.json")
        .add_local_dir(str(CACHE / "pub-fb2712a-m16/policy"), "/pub-patched/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "pub-fb2712a-m16/manifest.json"), "/pub-patched/manifest.json")
        .add_local_dir(str(CACHE / "weights-b8a4275"), "/weights")
        .add_local_file(str(CACHE / "matrix_pr20.py"), "/work/matrix_pr20.py")
    )

app = modal.App("keanudevin-standing-m16", image=image)


@app.function(gpu=["L40S", "A10G", "L4"], timeout=600, cpu=4)
def eval_job(mode: str, task: str, s0: int, s1: int) -> list[dict]:
    import importlib.util

    os.environ["RC_WEIGHTS_DIR"] = "/weights"
    pol_dir = "/pub-base" if mode == "base" else "/pub-patched"
    sys.path[:0] = ["/pack/engine", "/runtime_site", pol_dir]

    from rc_engine.episode import EpisodeManager
    from rc_engine.tasks import tabletop
    from policy.router import RouterPolicy

    spec = importlib.util.spec_from_file_location("m", "/work/matrix_pr20.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    mt = m.matrix()

    pol = RouterPolicy()
    pol.load()
    env = (
        tabletop.TabletopEnv(task)
        if task == "bolt_and_nut_to_fixture"
        else tabletop.TabletopEnv(tabletop.TableTask.from_json(mt[task], default_visibility="public"))
    )
    mgr = EpisodeManager({task: env}, jpeg_quality=90)
    rows = []
    try:
        for seed in range(s0, s1):
            rst = mgr.reset({"task_id": task, "seed": seed, "camera_configuration": "three_view", "max_steps": 1200})
            ep_id, obs, step, done = rst["episode_id"], rst["observation"], 0, False
            hold_steps = 0
            last = {}
            while not done and step < 1200:
                act = pol.act({**obs, "episode_id": ep_id, "step": step})
                prev_step = step
                last = mgr.step({"episode_id": ep_id, "step": step, "action": act})
                step = int(last["step"])
                done = bool(last["done"])
                obs = last["observation"]
                st = pol.episodes.get(ep_id)
                if getattr(st, "phase", None) == "hold":
                    hold_steps += step - prev_step
                    if hold_steps >= 60:
                        break
                else:
                    hold_steps = 0
            info = last.get("info") or {}
            peaks = info.get("safety_peaks") or {}
            over = (
                float(peaks.get("tcp_force_n", 0.0)) > 150.0
                or float(peaks.get("momentum_kg_m_s", 0.0)) > 25.0
                or float(peaks.get("power_w", 0.0)) > 300.0
            )
            st = pol.episodes.get(ep_id)
            rows.append({
                "mode": mode,
                "task": task,
                "seed": seed,
                "success": bool(last.get("success")),
                "score": round(float(last.get("score") or 0.0), 2),
                "steps": step,
                "protective_stop": info.get("protective_stop"),
                "tcp_force_n": round(float(peaks.get("tcp_force_n", 0.0)), 1),
                "momentum": round(float(peaks.get("momentum_kg_m_s", 0.0)), 2),
                "power_w": round(float(peaks.get("power_w", 0.0)), 1),
                "over_real_arm_limit": bool(over),
                "notes": [n for n in getattr(st, "notes", []) if "goal " in n or "route:" in n][:8],
            })
    finally:
        env.close()
    return rows


@app.local_entrypoint()
def main(out: str = "/Users/keanu/.cache/keanudevin-audit/m16-modal-results.json"):
    jobs = []
    for mode in ("base", "patched"):
        jobs.append((mode, "pair_16_24_nb", 0, 8))
        jobs.append((mode, "pair_16_30_any", 0, 8))
        jobs.append((mode, "bore_16", 0, 8))
        jobs.append((mode, "bolt_and_nut_to_fixture", 900, 910))
        jobs.append((mode, "bolt_and_nut_to_fixture", 910, 920))
    all_rows = [r for batch in eval_job.starmap(jobs) for r in batch]
    Path(out).write_text(json.dumps(all_rows, indent=2))
    print(f"Saved {len(all_rows)} episode results to {out}")
