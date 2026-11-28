"""Evaluate a policy class on Modal: many CPU containers, each running the organisers' engine plus the policy.

Each container starts the engine (new pack, judged safety stop always on; CPU rendering via OSMesa) on
localhost and runs tools/run_policy_local.worker over its share of the seeds. Nothing runs on the Mac.

Usage (repo root, Modal CLI logged in):
  ~/Desktop/hackathons/rc-venv/bin/modal run tools/modal_eval.py --task bolt_to_tray --seeds 900:1000 \
      [--profile eval] [--per-container 4] [--name v1_tray_public]
Results: ~/Desktop/hackathons/rc-data/modal_eval/<name>/results.json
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

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .env({"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa", "YOLO_OFFLINE": "1",
          "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2", "RC_WEIGHTS_DIR": "/weights"})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "tools"), "/repo/tools", ignore=["__pycache__"])
    .add_local_dir(str(WEIGHTS / "rc_v1"), "/weights/rc_v1")
    .add_local_dir(str(PROFILE), "/profile")
)
app = modal.App("rc-policy-eval", image=image)


@app.function(cpu=4, memory=8192, timeout=3600)
def run(seeds: list[int], task: str, profile: str, entry: str) -> list[dict]:
    import subprocess
    import time
    import urllib.request
    cmd = [sys.executable, "-m", "rc_engine", "--port", "8090"] + (["--task-packs", "/profile"] if profile else [])
    eng = subprocess.Popen(cmd, cwd="/engine", stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    for _ in range(120):
        try:
            urllib.request.urlopen("http://127.0.0.1:8090/healthz", timeout=2)
            break
        except Exception:
            time.sleep(1)
    sys.path.insert(0, "/repo")
    from tools.run_policy_local import worker
    try:
        return worker((8090, [(task, s) for s in seeds], entry, profile, 1200))
    finally:
        eng.terminate()


@app.local_entrypoint()
def main(task: str = "bolt_to_tray", seeds: str = "900:1000", profile: str = "", per_container: int = 4,
         name: str = "", entry: str = "policy.rc_v1.policy:NataliePolicyV1"):
    lo, hi = (int(v) for v in seeds.split(":")[:2])
    all_seeds = list(range(lo, hi))
    chunks = [all_seeds[i:i + per_container] for i in range(0, len(all_seeds), per_container)]
    rows = []
    for res in run.map(chunks, kwargs={"task": task, "profile": profile, "entry": entry}, return_exceptions=True):
        if isinstance(res, Exception):
            print("container failed:", repr(res)[:300])
            continue
        rows += res
    rows.sort(key=lambda r: r["seed"])
    ok = sum(r["success"] for r in rows)
    summary = {"task": task, "profile": profile or "public", "starts": len(rows), "success": ok,
               "mean_score_failures_as_0": round(sum(r["score"] for r in rows if r["success"]) / max(1, len(rows)), 1),
               "protective_stops": sum(1 for r in rows if r.get("protective_stop")),
               "max_act_s": max((r["act_s"] for r in rows), default=0)}
    out = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval")) / (name or f"{task}_{profile or 'public'}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, default=str))
    print(json.dumps(summary))
    print("->", out / "results.json")
