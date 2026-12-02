"""Play a policy on many tasks on Modal and bring back a sped-up video of every episode for the gallery.

One container per task: the organisers' engine plus the policy, both inside the container. Every 4th
control step the right and wrist camera frames are kept; at the end of an episode they are joined side
by side into an mp4 that plays at 4 times real speed. The local side writes, per run,

    runs/<name>/results.jsonl                 one row per episode (the gallery's format)
    runs/<name>/<task>-<seed>/replay.mp4      the video
    runs/<name>/<task>-<seed>/start-right.jpg, end-right.jpg, start-wrist.jpg, end-wrist.jpg

and `experiments/gallery/build.py` picks those up. The policy loop is the one in tools/run_policy_local.py
on natalie/policy-v1 (same envelope, same 60-step hold shortcut), with frame capture added.

    export RC_ENGINE_SRC=.../reality-check-practice/engine   RC_WEIGHTS_SRC=.../weights   RC_POLICY_SRC=.../repo
    export RC_TASKS_SRC=.../practice-tasks     # optional: a folder of extra task JSONs
    modal run experiments/gallery/modal_runs.py --name modal-policy-v1 --tasks bolt_to_tray,bolt_and_nut_to_fixture --seeds 0:4

Each container loads only its own task: an engine given a whole task pack needs about 1 GB per task.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import modal

# Read with .get: this module is imported again inside the container, where these are not set.
ENGINE = Path(os.environ.get("RC_ENGINE_SRC", "/engine"))
WEIGHTS = Path(os.environ.get("RC_WEIGHTS_SRC", "/weights"))
POLICY = Path(os.environ.get("RC_POLICY_SRC", "/repo"))
TASKS = os.environ.get("RC_TASKS_SRC", "")
GPU = os.environ.get("RC_MODAL_GPU", "") or None        # e.g. L40S: renders with EGL; unset: CPU rendering
# Several types, comma separated (for example "L40S,A10G,L4"), let Modal take whichever is free first: L40S alone can queue for minutes.
GPU_CHOICE = [g for g in (GPU or "L40S").split(",") if g]
# Any free GPU type will do (EGL rendering and the small vision models run on all of them): widen the list so
# runs do not queue behind one scarce type. RC_MODAL_GPU_STRICT=1 keeps exactly the list given.
if os.environ.get("RC_MODAL_GPU_STRICT") != "1":
    GPU_CHOICE += [g for g in ("L40S", "A10G", "L4", "A100", "H100", "T4") if g not in GPU_CHOICE]
EVERY = 4                                                # keep one frame per this many control steps
FPS = 20                                                 # played back at the control rate, so EVERY times real speed

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libgles2", "ffmpeg")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .env({"YOLO_OFFLINE": "1", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2", "RC_WEIGHTS_DIR": "/weights",
          "NVIDIA_DRIVER_CAPABILITIES": "all"})
)
if ENGINE != Path("/engine"):      # local side only: attach the files
    image = (image.add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
             .add_local_dir(str(POLICY / "policy"), "/repo/policy", ignore=["__pycache__"])
             .add_local_dir(str(POLICY / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
             .add_local_dir(str(WEIGHTS), "/weights"))
    if TASKS:
        image = image.add_local_dir(TASKS, "/practice")
app = modal.App("rc-gallery-runs", image=image)


def start_engine(task: str, backend: str):
    import subprocess
    import time
    import urllib.request
    command = [sys.executable, "-m", "rc_engine", "--port", "8090", "--tasks", task]
    if Path("/practice").is_dir():
        command += ["--task-packs", "/practice"]
    engine = subprocess.Popen(command, cwd="/engine", env={**os.environ, "MUJOCO_GL": backend, "PYOPENGL_PLATFORM": backend},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(180):
        if engine.poll() is not None:
            raise RuntimeError(f"engine exited with {backend}: {(engine.stdout.read() or '')[-400:]}")
        try:      # healthz answers before the tasks are loaded: wait until the engine says it is ready, or /reset returns 503
            with urllib.request.urlopen("http://127.0.0.1:8090/readyz", timeout=2) as response:
                if json.load(response).get("ready"):
                    return engine
        except Exception:
            pass
        time.sleep(1)
    engine.terminate()
    raise RuntimeError(f"engine did not come up with {backend}")


def post(path: str, body: dict) -> dict:
    import urllib.request
    request = urllib.request.Request(f"http://127.0.0.1:8090{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def encode(folder: Path, count: int) -> bytes | None:
    """Right and wrist frames side by side as an H.264 mp4 that browsers play."""
    import subprocess
    if count < 2:
        return None
    done = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(folder / "right-%05d.jpg"),
         "-framerate", str(FPS), "-i", str(folder / "wrist-%05d.jpg"), "-filter_complex", "hstack=inputs=2",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         str(folder / "replay.mp4")], capture_output=True, text=True)
    path = folder / "replay.mp4"
    return path.read_bytes() if done.returncode == 0 and path.is_file() else None


def play(policy, task: str, seed: int, max_steps: int = 1200) -> dict:
    import base64
    import shutil
    import time
    folder = Path(f"/tmp/episode-{task}-{seed}")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    started = time.time()
    reset = post("/reset", {"task_id": task, "seed": seed})
    episode, obs = reset["episode_id"], reset["observation"]
    stills = {f"start-{view}": obs["images"][view] for view in ("right", "wrist")}
    act_seconds, last, steps, held, kept = 0.0, {}, 0, 0, 0
    slowest, slow_calls = 0.0, 0   # the judges time out a single /act call (docs/api.md: at most 5 s, may be shorter)
    for _ in range(max_steps):
        if steps % EVERY == 0:
            for view in ("right", "wrist"):
                (folder / f"{view}-{kept:05d}.jpg").write_bytes(base64.b64decode(obs["images"][view]))
            kept += 1
        envelope = {**obs, "episode_id": episode, "step": obs.get("step", steps), "task_id": obs.get("task_id", task)}
        tick = time.time()
        action = policy.act(envelope)
        act_seconds += time.time() - tick
        slowest = max(slowest, time.time() - tick)
        slow_calls += (time.time() - tick) > 1.0
        last = post("/step", {"episode_id": episode, "step": envelope["step"], "action": action})
        steps += 1
        if last.get("done"):
            break
        obs = last["observation"]
        state = getattr(policy, "episodes", {}).get(str(episode))
        held = held + 1 if getattr(state, "phase", None) == "hold" else 0
        if held >= 60:       # evaluation shortcut, as in tools/run_policy_local.py: a settled policy will not change the outcome
            break
    final = (last.get("observation") or obs)["images"]
    for view in ("right", "wrist"):
        (folder / f"{view}-{kept:05d}.jpg").write_bytes(base64.b64decode(final[view]))
        stills[f"end-{view}"] = final[view]
    info = last.get("info") or {}
    state = getattr(policy, "episodes", {}).get(str(episode))
    stop = info.get("protective_stop")
    # The real arm stops at 150 N TCP force, 25 kg m/s momentum, 300 W (each a 50 ms mean). Judged runs only
    # measure them, and so do we: the repetition's peaks, and which of them went over the real arm's limit.
    peaks = {k: round(float(v), 1) for k, v in (info.get("safety_peaks") or {}).items()}
    real_arm = {"tcp_force_n": 150.0, "momentum_kg_m_s": 25.0, "power_w": 300.0}
    over = sorted(k for k, v in peaks.items() if v > real_arm.get(k, float("inf")))
    why = "success" if last.get("success") else (f"protective stop: {stop}" if stop else f"not completed, policy phase {getattr(state, 'phase', None)}")
    return {
        "row": {"task": task, "seed": seed, "success": bool(last.get("success")), "score": round(float(last.get("score") or 0), 1),
                "steps": steps, "done": bool(last.get("done")), "act_s": round(act_seconds, 1), "max_call_s": round(slowest, 2), "calls_over_1s": slow_calls, "wall_s": round(time.time() - started, 1),
                "protective_stop": stop, "safety_peaks": peaks, "over_real_arm_limit": over,
                "instruction": obs.get("instruction", ""), "message": why,
                "notes": str(getattr(state, "notes", ""))[:400]},
        "video": encode(folder, kept + 1), "stills": stills,
    }


def run_task(task: str, seeds: list[int], entry: str, backends: tuple[str, ...]) -> dict:
    import importlib
    error = ""
    for backend in backends:
        try:
            engine = start_engine(task, backend)
        except RuntimeError as failure:
            error = str(failure)[:300]
            continue
        try:
            sys.path.insert(0, "/repo")
            module, name = entry.split(":")
            policy = getattr(importlib.import_module(module), name)()
            policy.load()
            return {"task": task, "backend": backend, "episodes": [play(policy, task, seed) for seed in seeds]}
        except Exception as failure:      # one task failing must not lose the others
            error = f"{backend}: {failure!r}"[:400]
        finally:
            engine.terminate()
    return {"task": task, "backend": None, "episodes": [], "error": error}


@app.function(cpu=8, memory=12288, timeout=3000)
def on_cpu(task: str, seeds: list[int], entry: str) -> dict:
    return run_task(task, seeds, entry, ("osmesa",))


@app.function(gpu=GPU_CHOICE if len(GPU_CHOICE) > 1 else GPU_CHOICE[0], cpu=4, memory=12288, timeout=3000)
def on_gpu(task: str, seeds: list[int], entry: str) -> dict:
    return run_task(task, seeds, entry, ("egl", "osmesa"))     # fall back to CPU rendering if the GPU cannot draw


@app.local_entrypoint()
def main(name: str, tasks: str = "", seeds: str = "0:3", entry: str = "policy.rc_v1.policy:NataliePolicyV1", out: str = "runs"):
    import base64
    low, high = (int(value) for value in seeds.split(":"))
    wanted = [t for t in tasks.split(",") if t] or sorted(p.stem for p in Path(TASKS).glob("*.json")) + ["bolt_to_tray", "bolt_and_nut_to_fixture"]
    folder = Path(out) / name
    folder.mkdir(parents=True, exist_ok=True)
    function = on_gpu if GPU else on_cpu
    import time
    meta = {"name": name, "where": "modal", "gpu": GPU or "cpu (OSMesa)", "entry": entry, "tasks": len(wanted), "seeds": high - low,
            "expected": len(wanted) * (high - low), "started": time.time(), "finished": None,
            "policy": (POLICY / "COMMIT").read_text().strip() if (POLICY / "COMMIT").is_file() else ""}
    if (folder / "run.json").is_file():      # a rerun of missing tasks keeps the original start and the full count
        previous = json.loads((folder / "run.json").read_text())
        meta = {**meta, "started": previous.get("started", meta["started"]), "expected": max(previous.get("expected") or 0, meta["expected"]),
                "tasks": max(previous.get("tasks") or 0, meta["tasks"])}
    (folder / "run.json").write_text(json.dumps(meta))
    print(f"{len(wanted)} tasks x seeds {low}..{high - 1} on {'GPU ' + GPU if GPU else 'CPU'} -> {folder}", flush=True)
    with (folder / "results.jsonl").open("a", encoding="utf-8") as log:
        for result in function.starmap([(t, list(range(low, high)), entry) for t in wanted], order_outputs=False, return_exceptions=True):
            if isinstance(result, Exception):
                print("container failed:", repr(result)[:300], flush=True)
                continue
            wins = 0
            for episode in result["episodes"]:
                row = episode["row"]
                wins += row["success"]
                target = folder / f"{row['task']}-{row['seed']}"
                target.mkdir(parents=True, exist_ok=True)
                for label, data in episode["stills"].items():
                    (target / f"{label}.jpg").write_bytes(base64.b64decode(data))
                if episode["video"]:
                    (target / "replay.mp4").write_bytes(episode["video"])
                log.write(json.dumps({**row, "backend": result["backend"], "has_video": bool(episode["video"])}) + "\n")
                log.flush()
            total = len(result["episodes"])
            mean = sum(e["row"]["score"] for e in result["episodes"]) / max(1, total)
            print(f"{result['task']:22s} {wins}/{total}  mean {mean:6.1f}  {result['backend']}  {result.get('error', '')}", flush=True)
    (folder / "run.json").write_text(json.dumps({**meta, "finished": time.time()}))
    print("done ->", folder, flush=True)
