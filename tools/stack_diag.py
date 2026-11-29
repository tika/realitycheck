"""Stack-family diagnosis on Modal: tools/modal_eval_judged.py's image and engine, tools/stack_diag_worker.py's
worker (ground truth from the engine's render_pose next to lean_stack's own survey estimates; never fed to the
policy). --env "K=V,K2=V2" sets policy switches inside the containers (e.g. RC_ROUTER_RAW=lean_stack).

  RC_EVAL_GPU=L40S RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-2148 ~/Desktop/hackathons/rc-venv/bin/modal run \
      tools/stack_diag.py --task stack_24,stack_30 --seeds 0:8 --profile eval --name diag_eval [--record 6]
Results: ~/Desktop/hackathons/rc-data/modal_eval/<name>/results.json (+ GIFs, survey JPEGs)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import modal

REPO = Path(__file__).resolve().parents[1]
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
WEIGHTS = Path(os.path.expanduser(os.environ.get("RC_WEIGHTS_DIR", "~/Desktop/hackathons/rc-weights")))
PROFILE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/wide_profile"))
PRACTICE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"))

EVAL_GPU = os.environ.get("RC_EVAL_GPU", "")
GL = {"MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "NVIDIA_DRIVER_CAPABILITIES": "all"} if EVAL_GPU else \
     {"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa"}
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libglvnd0")
    .pip_install("torch==2.14.1", "torchvision==0.29.1",
                 **({} if EVAL_GPU else {"index_url": "https://download.pytorch.org/whl/cpu"}))
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .env({**GL, "YOLO_OFFLINE": "1",
          "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2", "RC_WEIGHTS_DIR": "/weights",
          "RC_SIZE_CHECK": os.environ.get("RC_SIZE_CHECK", "1"),
          "RC_CLASSICAL_VETO": os.environ.get("RC_CLASSICAL_VETO", "0")})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "tools"), "/repo/tools", ignore=["__pycache__"])
    .add_local_dir(str(WEIGHTS / "rc_v1"), "/weights/rc_v1")
    .add_local_dir(str(PROFILE), "/profile")
    .add_local_dir(str(PRACTICE), "/practice")
)
for _sub in ("ring_act", "pocket_act", "stack_act", "stack_goal", "lean_stack"):
    if (WEIGHTS / _sub).is_dir():
        image = image.add_local_dir(str(WEIGHTS / _sub), f"/weights/{_sub}")
app = modal.App("rc-stack-diag", image=image)


@app.function(cpu=4, memory=8192, timeout=3600, gpu=EVAL_GPU or None)
def run(jobs: list, profile: str, entry: str, record: int = 0, env: dict | None = None,
        max_steps: int = 1200) -> list[dict]:
    import shutil
    import subprocess
    import time
    import urllib.request
    practice = any(not j[0].startswith(("bolt_to_tray", "bolt_and_nut")) for j in jobs)
    if practice:   # a pack holding only this container's practice tasks (and the eval profile)
        os.makedirs("/tmp/pack", exist_ok=True)
        for t in {j[0] for j in jobs}:
            if os.path.exists(f"/practice/{t}.json"):
                shutil.copy(f"/practice/{t}.json", f"/tmp/pack/{t}.json")
        if profile == "eval":
            os.makedirs("/tmp/pack/profiles", exist_ok=True)
            shutil.copy("/profile/profiles/eval.json", "/tmp/pack/profiles/eval.json")
        packs = "/tmp/pack"
    else:          # the two public tasks are built in; the eval profile comes with its pack folder
        packs = "/profile" if profile == "eval" else ""
    cmd = [sys.executable, "-m", "rc_engine", "--port", "8090"] + (["--task-packs", packs] if packs else [])
    eng = subprocess.Popen(cmd, cwd="/engine", stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    for _ in range(180):
        try:
            urllib.request.urlopen("http://127.0.0.1:8090/healthz", timeout=2)
            req = urllib.request.Request("http://127.0.0.1:8090/reset", json.dumps({"task_id": jobs[0][0], "seed": 0}).encode(),
                                         {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=60)
            break
        except Exception:
            time.sleep(2)
    sys.path.insert(0, "/repo")
    from tools.stack_diag_worker import worker
    try:
        return worker((8090, [tuple(j) for j in jobs], entry, profile, max_steps, record, env or {}))
    finally:
        eng.terminate()


@app.local_entrypoint()
def main(task: str = "stack_24,stack_30", seeds: str = "0:8", profile: str = "eval", per_container: int = 2,
         name: str = "stack_diag", entry: str = "policy.router:RouterPolicy", record: int = 0, env: str = "",
         seed_list: str = "", max_steps: int = 1200, containers: int = 0):
    lo, hi = (int(v) for v in seeds.split(":")[:2])
    seeds_ = [int(v) for v in seed_list.split(",")] if seed_list else list(range(lo, hi))
    env_d = dict(kv.split("=", 1) for kv in env.split(",") if "=" in kv)
    chunks = [[(t, s) for s in seeds_[i:i + per_container]] for t in task.split(",") for i in range(0, len(seeds_), per_container)]
    if containers > 0:   # every (task, seed) spread round-robin over this many containers (the practice tasks of
        jobs = [(t, s) for t in task.split(",") for s in seeds_]   # one container share its pack)
        pub = [j for j in jobs if j[0].startswith(("bolt_to_tray", "bolt_and_nut"))]
        prac = [j for j in jobs if j not in pub]
        chunks = []
        for group in (prac, pub):   # public and practice tasks need different engine packs
            if group:
                n = max(1, round(containers * len(group) / len(jobs)))
                chunks += [group[i::n] for i in range(n)]
    rows = []
    for res in run.map(chunks, kwargs={"profile": "" if profile == "public" else profile, "entry": entry, "record": record,
                                       "env": env_d, "max_steps": max_steps}, return_exceptions=True):
        if isinstance(res, Exception):
            print("container failed:", repr(res)[:300])
            continue
        rows += res
    rows.sort(key=lambda r: (r["task"], r["seed"]))
    out = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval")) / name
    out.mkdir(parents=True, exist_ok=True)
    import base64 as _b64
    for r in rows:
        tag = f"{r['task']}_seed{r['seed']}_{'OK' if r['success'] else 'fail'}"
        if r.get("gif_b64"):
            (out / f"{tag}.gif").write_bytes(_b64.b64decode(r.pop("gif_b64")))
        jpeg = (r.get("survey") or {}).pop("jpeg", None)
        if jpeg:
            (out / f"{tag}_survey.jpg").write_bytes(_b64.b64decode(jpeg))
        for cam_ in ("wrist", "left", "right"):
            fj = (r.get("first_views") or {}).pop(f"jpeg_{cam_}", None)
            if fj:
                (out / f"{tag}_step0_{cam_}.jpg").write_bytes(_b64.b64decode(fj))
        raw = (r.get("survey") or {}).pop("jpeg_raw", None)
        if raw:
            (out / f"{tag}_survey_raw.jpg").write_bytes(_b64.b64decode(raw))
    ok = sum(r["success"] for r in rows)
    summary = {"task": task, "profile": profile, "env": env_d, "starts": len(rows), "success": ok,
               "mean_score": round(sum(r["score"] for r in rows) / max(1, len(rows)), 1),
               "protective_stops": sum(1 for r in rows if r.get("protective_stop")),
               "max_force_n": max(((r.get("safety_peaks") or {}).get("tcp_force_n", 0) for r in rows), default=0),
               "force_over_150n": sum(1 for r in rows if (r.get("safety_peaks") or {}).get("tcp_force_n", 0) > 150),
               "routes": sorted({n for r in rows for n in (r.get("notes") or []) if str(n).startswith("route:")})}
    (out / "results.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, default=str))
    print(json.dumps(summary))
    for r in rows:
        sv = r.get("survey") or {}
        print(f"{r['task']} {r['seed']:3d} {'OK ' if r['success'] else '-- '} {r['score']:5.1f} steps {r['steps']:4d} "
              f"seat_err {sv.get('seat_err_mm')} washer_err {sv.get('washer_err_mm')} fixture_err {sv.get('fixture_err')} "
              f"final_washer_off {(r.get('final') or {}).get('washer_off_bore_mm')}")
    print("->", out / "results.json")
