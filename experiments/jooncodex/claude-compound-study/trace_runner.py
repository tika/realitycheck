"""3-way Modal GPU (EGL + CUDA) Head-to-Head Benchmark:
  1. baseline_216   (exact #216 d3a5536 + 8f67222)
  2. fixes_safe_216 (#216 + merge_goals + wrist_3 unwind + standing_m16 + empty washer release, J3=-152 safe)
  3. posefit_v2     (Tika PoseFit v2 08e022b + rgb_seg_v2_best.pt)

Runs on Modal GPUs (L40S/A10G/L4/A100/H100/T4) with EGL rendering + CUDA PyTorch.
Outputs results.jsonl compatible with Keanu's `calibrated_eval/calib.py predict`.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import modal

ENGINE_SRC = "/Users/jooniverse/.local/share/realitycheck/pack-60b22aca/reality-check-practice/engine"
POOL_SRC = "/Users/jooniverse/.local/share/realitycheck/experiments/calibrated_eval/pool"
REPO_216_SRC = "/Users/jooniverse/realitycheck/.worktrees/top3-sprint"
REPO_PF_SRC = "/Users/jooniverse/.local/share/realitycheck/experiments/m30-fresh-joon/base"
WEIGHTS_SRC = "/Users/jooniverse/.local/share/realitycheck/experiments/top3_sprint/weights_combo"
PRACTICE_GEN_SRC = "/Users/jooniverse/realitycheck-synthetic/experiments/synthetic_data"

GPU_CHOICE = ["L40S", "A10G", "L4", "A100-40GB", "H100", "T4"]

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
    .add_local_dir(POOL_SRC, "/pool")
    .add_local_dir(f"{REPO_216_SRC}/policy", "/repo_216/policy", ignore=["__pycache__"])
    .add_local_dir(f"{REPO_216_SRC}/rc_sdk", "/repo_216/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(f"{REPO_PF_SRC}/policy", "/repo_pf/policy", ignore=["__pycache__"])
    .add_local_dir(
        f"{REPO_PF_SRC}/rc_sdk/rc_sdk" if Path(f"{REPO_PF_SRC}/rc_sdk/rc_sdk").is_dir() else f"{REPO_PF_SRC}/rc_sdk",
        "/repo_pf/rc_sdk",
        ignore=["__pycache__"],
    )
    .add_local_dir(WEIGHTS_SRC, "/weights")
    .add_local_file(f"{PRACTICE_GEN_SRC}/matrix.py", "/tools/matrix.py")
)

image = image.add_local_dir('/Users/jooniverse/.local/share/realitycheck/experiments/claude-routing-joon/pack', "/practice_pr20").add_local_dir("/Users/jooniverse/.local/share/realitycheck/experiments/claude-routing-joon/v2/policy", "/candidate/policy", ignore=["__pycache__"])
app = modal.App("jooncodex-compound-trace", image=image)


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
    transitions=[]
    while steps < 1200:
        envelope = {
            **obs,
            "episode_id": episode,
            "step": obs.get("step", steps),
            "task_id": obs.get("task_id", task),
        }
        t0 = time.time()
        action = policy.act(envelope)
        ctrl=getattr(policy,"_ctrl",None)
        stage=getattr(ctrl,"stage","survey")
        if not transitions or transitions[-1][1]!=stage: transitions.append([steps,stage])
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
        "transitions":transitions,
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


@app.function(gpu=["A10G","L40S","L4","A100-40GB"], cpu=4, memory=12288, timeout=1800, max_containers=10)
def run_group(arm: str, task: str, pack_sub: str, reset_profile: str | None, items: list[dict]) -> list[dict]:
    import importlib
    os.environ["RC_ROUTER_RING2_TASKS"]="*"
    os.environ["RC_SAFETY_STOP"]="enforce"

    if arm == "baseline_216":
        repo_dir = "/repo_216"
        entry = "policy.router:RouterPolicy"
        env_overrides = {
            "RC_MERGE_FIX": "0",
            "RC_WRIST3_FIX": "0",
            "RC_STANDING_M16": "0",
            "RC_EMPTY_SPEED": "0",
            "RC_SPEED_TIER": "0",
            "RC_LOOKAHEAD_SPEED": "0",
            "RC_J3_TIGHT": "0",
        }
    elif arm == "fixes_safe_216":
        repo_dir = "/repo_216"
        entry = "policy.router:RouterPolicy"
        env_overrides = {
            "RC_MERGE_FIX": "1",
            "RC_WRIST3_FIX": "1",
            "RC_STANDING_M16": "1",
            "RC_EMPTY_SPEED": "1",
            "RC_SPEED_TIER": "0",
            "RC_LOOKAHEAD_SPEED": "0",
            "RC_J3_TIGHT": "0",
        }
    elif arm == "candidate":
        repo_dir = "/candidate"
        sys.path.insert(0, "/repo_pf")
        entry = "policy.posefit_policy:PoseFitPolicy"
        env_overrides = {}
    elif arm == "posefit_v2":
        repo_dir = "/repo_pf"
        entry = "policy.posefit_policy:PoseFitPolicy"
        env_overrides = {}
    else:
        raise ValueError(f"unknown arm: {arm}")

    for k, v in env_overrides.items():
        os.environ[k] = v

    if pack_sub == "practice_pr20":
        pack_dir = "/practice_pr20"
    else:
        pack_dir = f"/pool/{pack_sub}"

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
def main(label: str="release", subset: str="focus"):
    root = Path(__file__).parent
    jobs=json.loads((root/"trace_jobs.json").read_text())
    if subset=="focus":
        ids={11275,11986,11700,11803,11825,11987}
        jobs=[j for j in jobs if j["seed"] in ids]
    elif subset=="rest":
        jobs=[j for j in jobs if j["seed"] not in {11275,11986,11700,11803,11825,11987}]
    output=root/("http-"+label)
    output.mkdir(exist_ok=True)
    path=output/"results.jsonl"
    key=lambda j:(j["arm"],j["task"],j["seed"],j["slice_profile"])
    done={key(r) for r in map(json.loads,path.read_text().splitlines()) if "score" in r} if path.exists() else set()
    dispatch=[]
    for j in jobs:
        for arm in ("candidate",):
            if (arm,j["task"],j["seed"],j["profile"]) not in done:
                dispatch.append((arm,j["task"],j["profile"],None if j["profile"]=="practice_pr20" else "eval",[j]))
    from collections import defaultdict
    groups=defaultdict(list)
    for arm,task,profile,reset,items in dispatch:
        groups[(arm,task,profile,reset)].extend(items)
    dispatch=[(*k,jobs[i:i+3]) for k,jobs in groups.items() for i in range(0,len(jobs),3)]
    print("HTTP groups",len(dispatch),flush=True)
    with path.open("a",buffering=1) as f:
        for block in run_group.starmap(dispatch, order_outputs=False,return_exceptions=True):
            if isinstance(block,BaseException):
                print("ERROR",repr(block),flush=True)
            else:
                for r in block:
                    print(r["arm"],r["task"],r["seed"],r.get("score"),r.get("error"),flush=True)
                    f.write(json.dumps(r)+"\n")
