"""Calibration pool runner (copy of experiments/judgelike/run_judgelike_exp.py). Every start runs with reset
option {"profile": "eval"}; the start's pack directory pool/<profile>/ decides what "eval" means (pub / eval / wide).
RC_POLICY_SRC tree, RC_WEIGHTS_SRC weights; experiments/ is mounted only if the tree has one.

Play a policy on the judge-like suite on Modal: one container per start, reset with the eval profile.

A scratch copy of experiments/gallery/modal_runs.py (same container, engine and policy loop) with three
changes: the job list comes from experiments/judgelike/manifest.json (task + fixed seed per start), every
reset sends options {"profile": "eval"} (tasks/profiles/eval.json is mounted with the tasks, so the engine
loads it), and no video is kept (stills only), so a start costs one short container.

    RC_ENGINE_SRC=.../engine RC_WEIGHTS_SRC=.../weights RC_POLICY_SRC=<policy tree> RC_MODAL_GPU="L40S,A10G,L4" \
    RC_MAX_CONTAINERS=30 modal run experiments/judgelike/run_judgelike.py --name jl-<tag> --out runs
    python experiments/judgelike/score.py runs/jl-<tag> [runs/jl-<other>]

--families stack,ring limits the run to some families; --only-missing reruns starts not yet in results.jsonl.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
ENGINE = Path(os.environ.get("RC_ENGINE_SRC", "/engine"))
WEIGHTS = Path(os.environ.get("RC_WEIGHTS_SRC", "/weights"))
POLICY = Path(os.environ.get("RC_POLICY_SRC", "/repo"))
TASKS = os.environ.get("RC_TASKS_SRC", str(HERE / "pool"))
GPU = os.environ.get("RC_MODAL_GPU", "") or None
GPU_CHOICE = [g for g in (GPU or "L40S").split(",") if g]
if os.environ.get("RC_MODAL_GPU_STRICT") != "1":   # any free GPU type will do: do not queue behind one
    GPU_CHOICE += [g for g in ("L40S", "A10G", "L4", "A100", "H100", "T4") if g not in GPU_CHOICE]
MAX_CONTAINERS = int(os.environ.get("RC_MAX_CONTAINERS", "30"))
PROFILE = os.environ.get("RC_PROFILE", "eval")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libgles2", "ffmpeg")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .env({"YOLO_OFFLINE": "1", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2", "RC_WEIGHTS_DIR": "/weights",
          "NVIDIA_DRIVER_CAPABILITIES": "all", "RC_PROFILE": PROFILE})
)
if ENGINE != Path("/engine"):      # local side only: attach the files
    image = (image.add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
             .add_local_dir(str(POLICY / "policy"), "/repo/policy", ignore=["__pycache__"])
             .add_local_dir(str(POLICY / "rc_sdk" / "rc_sdk") if (POLICY / "rc_sdk" / "rc_sdk").is_dir()
                            else str(POLICY / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
             .add_local_dir(str(WEIGHTS), "/weights")
             .add_local_dir(TASKS, "/pool"))
    if (POLICY / "experiments").is_dir():
        image = image.add_local_dir(str(POLICY / "experiments"), "/repo/experiments", ignore=["__pycache__"])
app = modal.App(os.environ.get("RC_APP_NAME", "rc-calpool"), image=image)


def start_engine(task: str, backend: str, pack: str):
    import subprocess
    import time
    import urllib.request
    command = [sys.executable, "-m", "rc_engine", "--port", "8090", "--tasks", task, "--task-packs", pack]
    engine = subprocess.Popen(command, cwd="/engine", env={**os.environ, "MUJOCO_GL": backend, "PYOPENGL_PLATFORM": backend},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(180):
        if engine.poll() is not None:
            raise RuntimeError(f"engine exited with {backend}: {(engine.stdout.read() or '')[-400:]}")
        try:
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


def play(policy, task: str, seed: int, max_steps: int = 1200) -> dict:
    import time
    started = time.time()
    profile = os.environ.get("RC_PROFILE", "eval")
    reset = post("/reset", {"task_id": task, "seed": seed, "options": {"profile": "eval"}})
    episode, obs = reset["episode_id"], reset["observation"]
    stills = {f"start-{view}": obs["images"][view] for view in ("right", "wrist")}
    act_seconds, last, steps, held = 0.0, {}, 0, 0
    for _ in range(max_steps):
        envelope = {**obs, "episode_id": episode, "step": obs.get("step", steps), "task_id": obs.get("task_id", task)}
        tick = time.time()
        action = policy.act(envelope)
        act_seconds += time.time() - tick
        last = post("/step", {"episode_id": episode, "step": envelope["step"], "action": action})
        steps += 1
        if last.get("done"):
            break
        obs = last["observation"]
        state = getattr(policy, "episodes", {}).get(str(episode))
        held = held + 1 if getattr(state, "phase", None) == "hold" else 0
        if held >= 60:       # same evaluation shortcut as modal_runs.py
            break
    final = (last.get("observation") or obs)["images"]
    for view in ("right", "wrist"):
        stills[f"end-{view}"] = final[view]
    info = last.get("info") or {}
    state = getattr(policy, "episodes", {}).get(str(episode))
    stop = info.get("protective_stop")
    peaks = {k: round(float(v), 1) for k, v in (info.get("safety_peaks") or {}).items()}
    real_arm = {"tcp_force_n": 150.0, "momentum_kg_m_s": 25.0, "power_w": 300.0}
    over = sorted(k for k, v in peaks.items() if v > real_arm.get(k, float("inf")))
    why = "success" if last.get("success") else (f"protective stop: {stop}" if stop else f"not completed, policy phase {getattr(state, 'phase', None)}")
    return {
        "row": {"task": task, "seed": seed, "success": bool(last.get("success")), "score": round(float(last.get("score") or 0), 1),
                "steps": steps, "done": bool(last.get("done")), "act_s": round(act_seconds, 1), "wall_s": round(time.time() - started, 1),
                "protective_stop": stop, "safety_peaks": peaks, "over_real_arm_limit": over, "profile": profile,
                "instruction": obs.get("instruction", ""), "message": why, "notes": str(getattr(state, "notes", ""))[:400]},
        "stills": stills,
    }


def run_job(task: str, seed: int, entry: str, prof: str, backends: tuple[str, ...]) -> dict:
    import importlib
    error = ""
    for backend in backends:
        try:
            engine = start_engine(task, backend, f"/pool/{prof}")
        except RuntimeError as failure:
            error = str(failure)[:300]
            continue
        try:
            sys.path.insert(0, "/repo")
            module, name = entry.split(":")
            policy = getattr(importlib.import_module(module), name)()
            policy.load()
            return {"task": task, "seed": seed, "prof": prof, "backend": backend, "episodes": [play(policy, task, seed)]}
        except Exception as failure:
            error = f"{backend}: {failure!r}"[:400]
        finally:
            engine.terminate()
    return {"task": task, "seed": seed, "prof": prof, "backend": None, "episodes": [], "error": error}


@app.function(gpu=GPU_CHOICE if len(GPU_CHOICE) > 1 else GPU_CHOICE[0], cpu=4, memory=12288, timeout=1800,
              max_containers=MAX_CONTAINERS)
def on_gpu(task: str, seed: int, entry: str, prof: str) -> dict:
    return run_job(task, seed, entry, prof, ("egl", "osmesa"))


@app.function(cpu=8, memory=12288, timeout=1800, max_containers=MAX_CONTAINERS)
def on_cpu(task: str, seed: int, entry: str, prof: str) -> dict:
    return run_job(task, seed, entry, prof, ("osmesa",))


@app.local_entrypoint()
def main(name: str, entry: str = "policy.router:RouterPolicy", out: str = "runs", families: str = "",
         only_missing: bool = False):
    import base64
    import time
    jobs = json.loads(Path(os.environ.get("RC_MANIFEST", HERE / "manifest.json")).read_text())["jobs"]
    if families:
        keep = set(families.split(","))
        jobs = [j for j in jobs if j["family"] in keep]
    folder = Path(out) / name
    folder.mkdir(parents=True, exist_ok=True)
    log_path = folder / "results.jsonl"
    if only_missing and log_path.is_file():
        done = {(r["task"], r["seed"], r.get("slice_profile")) for r in map(json.loads, log_path.read_text().splitlines()) if r.get("task")}
        jobs = [j for j in jobs if (j["task"], j["seed"], j["profile"]) not in done]
    if os.environ.get("RC_SHUFFLE"):        # a third helper: a seeded shuffle, so it overlaps neither end
        import random
        random.Random(int(os.environ["RC_SHUFFLE"])).shuffle(jobs)
    if os.environ.get("RC_REVERSE") == "1":   # a helper run on the same folder takes the jobs from the other end
        jobs = jobs[::-1]
    family_of = {(j["task"], j["seed"], j["profile"]): j for j in jobs}
    meta = {"name": name, "suite": "calpool", "gpu": GPU or "cpu", "entry": entry, "profile": PROFILE,
            "expected": len(jobs), "started": time.time(), "finished": None,
            "policy": (POLICY / "COMMIT").read_text().strip() if (POLICY / "COMMIT").is_file() else str(POLICY)}
    (folder / "run.json").write_text(json.dumps(meta))
    print(f"{len(jobs)} starts, profile {PROFILE}, max {MAX_CONTAINERS} containers -> {folder}", flush=True)
    function = on_gpu if GPU else on_cpu
    with log_path.open("a", encoding="utf-8") as log:
        for result in function.starmap([(j["task"], j["seed"], entry, j["profile"]) for j in jobs], order_outputs=False,
                                       return_exceptions=True):
            if isinstance(result, Exception):
                print("container failed:", repr(result)[:300], flush=True)
                continue
            job = family_of.get((result["task"], result["seed"], result.get("prof")), {})
            if not result["episodes"]:
                print(f"{result['task']:24s} seed {result['seed']} ERROR {result.get('error', '')}", flush=True)
                log.write(json.dumps({"task": result["task"], "seed": result["seed"], "family": job.get("family"), "slice_profile": job.get("profile"),
                                      "error": result.get("error", "")}) + "\n")
                log.flush()
                continue
            for episode in result["episodes"]:
                row = episode["row"]
                target = folder / f"{row['task']}-{row['seed']}-{job.get('profile')}"
                target.mkdir(parents=True, exist_ok=True)
                for label, data in episode["stills"].items():
                    (target / f"{label}.jpg").write_bytes(base64.b64decode(data))
                log.write(json.dumps({**row, "family": job.get("family"), "room": job.get("room"), "slice_profile": job.get("profile"),
                                      "layout": job.get("layout"), "wording": job.get("wording"), "b": job.get("b"), "pose": job.get("pose"),
                                      "backend": result["backend"]}) + "\n")
                log.flush()
                print(f"{row['task']:24s} seed {row['seed']:5d} {job.get('family', ''):8s} {row['score']:6.1f} "
                      f"{'OK ' if row['success'] else '-- '} {row['message'][:60]}", flush=True)
    (folder / "run.json").write_text(json.dumps({**meta, "finished": time.time()}))
    print("done ->", folder, flush=True)
