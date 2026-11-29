"""Paired Modal GPU evaluation of RC_STACK_M24_TASKS on keanucz/realitycheck-policy@90b33b9:
- stack_24 seeds 0:16 (public profile, task_id='1')
- jl_stack all 24 judge-like starts (eval profile, task_id='1')
- stack_30 seeds 0:8 (public profile, task_id='1', verifying 100% byte-identical M30 path)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import modal

CACHE = Path("/Users/keanu/.cache/keanudevin-audit")
JL_DIR = Path("/Users/keanu/hackathons/aienginerobot/experiments/judgelike")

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
        .add_local_dir(str(CACHE / "chk-90b33b9/policy"), "/pub-base/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "chk-90b33b9/manifest.json"), "/pub-base/manifest.json")
        .add_local_dir(str(CACHE / "chk-90b33b9-34/policy"), "/pub-m24_34/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "chk-90b33b9-34/manifest.json"), "/pub-m24_34/manifest.json")
        .add_local_dir(str(CACHE / "chk-90b33b9-41/policy"), "/pub-m24_41/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "chk-90b33b9-41/manifest.json"), "/pub-m24_41/manifest.json")
        .add_local_dir(str(CACHE / "chk-v2w"), "/weights")
        .add_local_file(str(CACHE / "matrix_pr20.py"), "/work/matrix_pr20.py")
        .add_local_dir(str(JL_DIR / "tasks"), "/jl_practice")
    )

app = modal.App("keanugemini-stack-m24-align", image=image)


def _post(port: int, path: str, body: dict) -> dict:
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.load(resp)


@app.function(gpu=["L40S", "A10G", "L4", "A100", "T4"], timeout=900, cpu=4)
def eval_batch(mode: str, suite: str, items: list[tuple[str, int]]) -> list[dict]:
    import importlib.util

    os.environ["RC_WEIGHTS_DIR"] = "/weights"
    pol_dir = {"base": "/pub-base", "m24_34": "/pub-m24_34", "m24_41": "/pub-m24_41"}[mode]
    sys.path[:0] = ["/pack/engine", "/runtime_site", pol_dir]

    from policy.posefit_policy import PoseFitPolicy

    pol = PoseFitPolicy()
    pol.load()
    rows = []

    if suite in ("stack_24", "stack_30"):
        from rc_engine.episode import EpisodeManager
        from rc_engine.tasks import tabletop

        spec = importlib.util.spec_from_file_location("m", "/work/matrix_pr20.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        mt = m.matrix()
        env = tabletop.TabletopEnv(tabletop.TableTask.from_json(mt[suite], default_visibility="public"))
        mgr = EpisodeManager({"1": env}, jpeg_quality=90)
        try:
            for _task, seed in items:
                rst = mgr.reset({"task_id": "1", "seed": seed, "camera_configuration": "three_view", "max_steps": 1200})
                ep_id, obs, step, done = rst["episode_id"], rst["observation"], 0, False
                done_hold = 0
                max_call_s = 0.0
                last = {}
                while not done and step < 1200:
                    t0 = time.monotonic()
                    out = pol.act({**obs, "task_id": "1", "episode_id": ep_id, "step": step})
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
                rows.append({
                    "mode": mode,
                    "suite": suite,
                    "task": suite,
                    "seed": seed,
                    "success": bool(last.get("success")),
                    "score": round(float(last.get("score") or 0.0), 3),
                    "steps": step,
                    "protective_stop": info.get("protective_stop"),
                    "tcp_force_n": round(float(peaks.get("tcp_force_n", 0.0)), 1),
                    "over_150n": bool(float(peaks.get("tcp_force_n", 0.0)) > 150.0),
                    "max_call_s": round(max_call_s, 3),
                })
        finally:
            env.close()
        return rows

    # jl_stack: start rc_engine HTTP server per task with --task-packs /jl_practice and options={"profile":"eval"}
    for task, seed in items:
        port = 8091
        cmd = [sys.executable, "-m", "rc_engine", "--port", str(port), "--tasks", task, "--task-packs", "/jl_practice"]
        eng = subprocess.Popen(
            cmd,
            cwd="/pack/engine",
            env={**os.environ, "PYTHONPATH": "/pack/engine", "MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl"},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            ready = False
            for _ in range(90):
                if eng.poll() is not None:
                    raise RuntimeError(f"engine exited: {(eng.stdout.read() or '')[-300:]}")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2) as r:
                        if json.load(r).get("ready"):
                            ready = True
                            break
                except Exception:
                    pass
                time.sleep(0.5)
            if not ready:
                raise RuntimeError("engine not ready")
            rst = _post(port, "/reset", {"task_id": task, "seed": seed, "options": {"profile": "eval"}})
            ep_id, obs, step, done = rst["episode_id"], rst["observation"], 0, False
            done_hold = 0
            max_call_s = 0.0
            last = {}
            while not done and step < 1200:
                t0 = time.monotonic()
                out = pol.act({**obs, "task_id": "1", "episode_id": ep_id, "step": step})
                dt = time.monotonic() - t0
                if dt > max_call_s:
                    max_call_s = dt
                acts = out["actions"] if out.get("type") == "action_chunk" else [out]
                for a in acts:
                    if done or step >= 1200:
                        break
                    last = _post(port, "/step", {"episode_id": ep_id, "step": step, "action": a})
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
            rows.append({
                "mode": mode,
                "suite": "jl_stack",
                "task": task,
                "seed": seed,
                "success": bool(last.get("success")),
                "score": round(float(last.get("score") or 0.0), 3),
                "steps": step,
                "protective_stop": info.get("protective_stop"),
                "tcp_force_n": round(float(peaks.get("tcp_force_n", 0.0)), 1),
                "over_150n": bool(float(peaks.get("tcp_force_n", 0.0)) > 150.0),
                "max_call_s": round(max_call_s, 3),
            })
        finally:
            eng.terminate()
            eng.wait(timeout=10)
    return rows


@app.local_entrypoint()
def main(out: str = "/Users/keanu/.cache/keanudevin-audit/stack-m24-modal.json"):
    jl_jobs = [
        (j["task"], int(j["seed"]))
        for j in json.loads((JL_DIR / "manifest.json").read_text())["jobs"]
        if j["family"] == "stack"
    ]
    shards = [
        ("stack_24", [("stack_24", s) for s in range(0, 8)]),
        ("stack_24", [("stack_24", s) for s in range(8, 16)]),
        ("jl_stack", jl_jobs[0:8]),
        ("jl_stack", jl_jobs[8:16]),
        ("jl_stack", jl_jobs[16:24]),
        ("stack_30", [("stack_30", s) for s in range(0, 8)]),
    ]
    jobs = [(mode, suite, items) for mode in ("base", "m24_34", "m24_41") for (suite, items) in shards]
    all_rows = [r for batch in eval_batch.starmap(jobs) for r in batch]
    Path(out).write_text(json.dumps(all_rows, indent=2))
    print(f"Saved {len(all_rows)} rows to {out}")
