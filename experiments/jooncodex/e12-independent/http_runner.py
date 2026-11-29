"""Run one pinned policy checkout on the supplied public physics starts."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import modal

ENGINE_SRC = os.environ["POSEFIT_ENGINE"] if modal.is_local() else "/engine"
REPO_PF_SRC = os.environ["POSEFIT_POLICY"] if modal.is_local() else "/repo_pf"
WEIGHTS_SRC = os.environ["POSEFIT_WEIGHTS"] if modal.is_local() else "/weights"
PRACTICE_SRC = os.environ["POSEFIT_PRACTICE"] if modal.is_local() else "/practice_pr20"
RING_SRC = os.environ.get("POSEFIT_R2_PACK", PRACTICE_SRC)

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libgles2")
    .pip_install("torch==2.14.1", "torchvision==0.29.1")
    .pip_install(
        "mujoco==4.0.1",
        "numpy==2.2.6",
        "pillow==13.0.0",
        "ultralytics==8.4.216",
        "opencv-python-headless==4.13.0.92",
        "scipy==1.18.1",
    )
    .env({
        "YOLO_OFFLINE": "1",
        "YOLO_CONFIG_DIR": "/tmp/ultralytics",
        "OMP_NUM_THREADS": "2",
        "RC_WEIGHTS_DIR": "/weights",
        "NVIDIA_DRIVER_CAPABILITIES": "all",
        "MUJOCO_GL": "egl",
    })
    .add_local_dir(f"{ENGINE_SRC}/rc_engine", "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(f"{REPO_PF_SRC}/policy", "/repo_pf/policy", ignore=["__pycache__"])
    .add_local_dir(
        f"{REPO_PF_SRC}/rc_sdk/rc_sdk" if Path(f"{REPO_PF_SRC}/rc_sdk/rc_sdk").is_dir() else f"{REPO_PF_SRC}/rc_sdk",
        "/repo_pf/rc_sdk",
        ignore=["__pycache__"],
    )
    .add_local_dir(WEIGHTS_SRC, "/weights")
)

image = image.add_local_dir(PRACTICE_SRC, "/practice_pr20").add_local_dir(RING_SRC, "/r2pack")
app = modal.App("joon-independent-replay", image=image)


def _start_engine(task: str, pack: str, backend: str):
    import subprocess
    import time
    import urllib.request

    cmd = [sys.executable, "-m", "rc_engine", "--port", "8090", "--tasks", task, "--task-packs", pack]
    env = {**os.environ, "MUJOCO_GL": backend, "PYOPENGL_PLATFORM": backend}
    proc = subprocess.Popen(cmd, cwd="/engine", env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(180):
        if proc.poll() is not None:
            raise RuntimeError(f"engine exited ({backend}): {(proc.stdout.read() or '')[-400:]}")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8090/readyz", timeout=2) as resp:
                if json.load(resp).get("ready"):
                    return proc
        except Exception:
            pass
        time.sleep(0.5)
    proc.terminate()
    raise RuntimeError(f"engine timeout ({backend})")


def _post(path: str, body: dict) -> dict:
    import urllib.request

    req = urllib.request.Request(
        f"http://127.0.0.1:8090{path}",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.load(resp)


def _play_one(policy, task: str, seed: int, reset_profile: str | None) -> dict:
    import time

    started = time.time()
    opts = {"profile": reset_profile} if reset_profile else {}
    reset = _post("/reset", {"task_id": task, "seed": seed, "options": opts})
    episode, obs = reset["episode_id"], reset["observation"]
    act_seconds, max_act_s, last, steps, held = 0.0, 0.0, {}, 0, 0
    while steps < 1200:
        envelope = {
            **obs,
            "episode_id": episode,
            "step": obs.get("step", steps),
            "task_id": ("4" if task.startswith(("compound_", "r2_")) else
                        "1" if task.startswith("stack_") else
                        "3" if task.startswith("ring_") else obs.get("task_id", task)),
        }
        t0 = time.time()
        action = policy.act(envelope)
        dt = time.time() - t0
        act_seconds += dt
        if dt > max_act_s:
            max_act_s = dt
        last = _post("/step", {"episode_id": episode, "step": envelope["step"], "action": action})
        new_obs = last.get("observation") or {}
        if "step" in new_obs:
            steps = int(new_obs["step"])
        else:
            n_sub = len(action["actions"]) if isinstance(action, dict) and action.get("type") == "action_chunk" else 1
            steps += n_sub
        if last.get("done"):
            break
        obs = new_obs
        state = getattr(policy, "episodes", {}).get(str(episode))
        held = held + 1 if getattr(state, "phase", None) == "hold" else 0
        if held >= 60:
            break

    info = last.get("info") or {}
    state = getattr(policy, "episodes", {}).get(str(episode))
    stop = info.get("protective_stop")
    peaks = {k: round(float(v), 1) for k, v in (info.get("safety_peaks") or {}).items()}
    real_arm = {"tcp_force_n": 150.0, "momentum_kg_m_s": 25.0, "power_w": 300.0}
    over = sorted(k for k, v in peaks.items() if v > real_arm.get(k, float("inf")))
    why = (
        "success"
        if last.get("success")
        else (f"protective stop: {stop}" if stop else f"not completed, phase={getattr(state, 'phase', None)}")
    )
    return {
        "task": task,
        "seed": seed,
        "success": bool(last.get("success")),
        "quality": float(last.get("quality") or 0),
        "score": round(float(last.get("score") or 0.0), 2),
        "steps": int(steps),
        "done": bool(last.get("done")),
        "act_s": round(act_seconds, 2),
        "max_act_s": round(max_act_s, 3),
        "wall_s": round(time.time() - started, 1),
        "protective_stop": stop,
        "safety_peaks": peaks,
        "over_real_arm_limit": over,
        "instruction": obs.get("instruction", ""),
        "message": why,
        "notes": str(getattr(state, "notes", ""))[:300],
    }


@app.function(gpu="A10G", cpu=4, memory=12288, timeout=1800, max_containers=10)
def run_group(arm: str, task: str, pack_sub: str, reset_profile: str | None, items: list[dict]) -> list[dict]:
    import importlib
    os.environ["RC_RECOVERY_TASKS"]="4"
    os.environ["RC_SAFETY_STOP"]="enforce"

    repo_dir = "/repo_pf"
    entry = "policy.posefit_policy:PoseFitPolicy"
    if pack_sub == "practice_pr20":
        pack_dir = "/practice_pr20"
    else:
        if pack_sub != "r2":
            raise ValueError(f"Unsupported reset profile {pack_sub}")
        pack_dir = "/r2pack"

    backend_used = None
    engine = None
    err = ""
    for backend in ("egl", "osmesa"):
        try:
            engine = _start_engine(task, pack_dir, backend)
            backend_used = backend
            break
        except Exception as exc:
            err = str(exc)[:300]
    if engine is None:
        return [
            {
                "arm": arm,
                "task": it["task"],
                "seed": it["seed"],
                "family": it.get("family"),
                "slice_profile": it.get("profile"),
                "error": err,
            }
            for it in items
        ]

    out = []
    try:
        # Modal can reuse a container across arms. Isolate each import tree.
        for key in list(sys.modules):
            if key == "policy" or key.startswith("policy."):
                del sys.modules[key]
        sys.path.insert(0, repo_dir)
        mod_name, cls_name = entry.split(":")
        policy = getattr(importlib.import_module(mod_name), cls_name)()
        policy.load()
        for it in items:
            try:
                row = _play_one(policy, it["task"], int(it["seed"]), reset_profile)
                out.append({
                    **row,
                    "arm": arm,
                    "family": it.get("family"),
                    "room": it.get("room"),
                    "slice_profile": it.get("profile"),
                    "layout": it.get("layout"),
                    "wording": it.get("wording"),
                    "b": it.get("b"),
                    "pose": it.get("pose"),
                    "backend": backend_used,
                    "in_cal_weighted": bool(it.get("in_cal_weighted", False)),
                })
            except Exception as exc:
                out.append({
                    "arm": arm,
                    "task": it["task"],
                    "seed": it["seed"],
                    "family": it.get("family"),
                    "slice_profile": it.get("profile"),
                    "error": repr(exc)[:300],
                    "backend": backend_used,
                })
    finally:
        engine.terminate()
        engine.wait(timeout=10)
    return out


@app.local_entrypoint()
def main(jobs_file: str, output: str):
    from collections import defaultdict
    jobs = json.loads(Path(jobs_file).read_text())
    groups = defaultdict(list)
    for j in jobs:
        profile = j["profile"]
        reset = None if profile == "practice_pr20" else "eval"
        groups[("policy", j["task"], profile, reset)].append(j)
    keys = {(j["task"], j["seed"], j["profile"]) for j in jobs}
    if len(keys) != len(jobs):
        raise ValueError("Duplicate input start")
    dispatch = [(*k, items[i:i+3]) for k, items in groups.items() for i in range(0, len(items), 3)]
    seen = set()
    # Exclusive creation keeps completed runs and partial crash reports available for review.
    with Path(output).open("x", buffering=1) as f:
        for block in run_group.starmap(dispatch, order_outputs=False):
            for row in block:
                f.write(json.dumps(row) + "\n")
                if "score" in row:
                    seen.add((row["task"], row["seed"], row["slice_profile"]))
    if seen != keys:
        raise RuntimeError(f"Only {len(seen)}/{len(keys)} starts returned scores. Inspect {output}.")
