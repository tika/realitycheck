"""tools/modal_eval.py with one change: --profile eval also applies to practice (hidden-type) tasks.

modal_eval.py builds a practice pack per container and mounts only it, so the eval profile is refused for
practice tasks there; this copy puts ~/Desktop/hackathons/rc-data/wide_profile's eval.json into that pack.
Same arguments and results folder as modal_eval.py.

Evaluate a policy class on Modal: many CPU containers, each running the organisers' engine plus the policy.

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
PRACTICE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"))  # matrix.py output (PR #20)

EVAL_GPU = os.environ.get("RC_EVAL_GPU", "")  # e.g. L40S: EGL rendering, about 10x faster than OSMesa on CPU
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
          "RC_CLASSICAL_VETO": os.environ.get("RC_CLASSICAL_VETO", "0"),
          # RC_EXTRA_ENV="RC_LEAN_STACK_PLAN=0,RC_PARSE_CANONICAL=0": more policy switches for the containers
          **dict(kv.split("=", 1) for kv in os.environ.get("RC_EXTRA_ENV", "").split(",") if "=" in kv)})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "tools"), "/repo/tools", ignore=["__pycache__"])
    .add_local_dir(str(WEIGHTS / "rc_v1"), "/weights/rc_v1")
    .add_local_dir(str(PROFILE), "/profile")
    .add_local_dir(str(PRACTICE), "/practice")
)
for _sub in ("ring_act", "pocket_act", "stack_act", "stack_goal", "lean_stack"):  # the router's specialists:
    if (WEIGHTS / _sub).is_dir():                       # without them the router silently routes to rc_v1
        image = image.add_local_dir(str(WEIGHTS / _sub), f"/weights/{_sub}")
app = modal.App("rc-policy-eval-judged", image=image)


@app.function(cpu=4, memory=8192, timeout=3600, gpu=EVAL_GPU or None)
def run(jobs: list, profile: str, entry: str, practice: bool = False, record: int = 0,
        wordings: dict | None = None) -> list[dict]:
    import subprocess
    import time
    import urllib.request
    packs = "/profile" if profile else ""
    if practice:
        # Engines load every pack task eagerly (about 1.5 GB each; all 56 at once OOMs): give this
        # container a pack holding only the tasks it runs.
        import shutil
        os.makedirs("/tmp/pack", exist_ok=True)
        for t in {j[0] for j in jobs}:
            if os.path.exists(f"/practice/{t}.json"):
                shutil.copy(f"/practice/{t}.json", f"/tmp/pack/{t}.json")
            elif "__p" in t and wordings and t in wordings:   # a practice task with its instruction replaced
                base = t.split("__p")[0]
                spec = json.load(open(f"/practice/{base}.json"))
                spec["task_id"], spec["instruction"] = t, wordings[t]
                spec.pop("instructions", None)
                json.dump(spec, open(f"/tmp/pack/{t}.json", "w"))
        if profile == "eval":  # the engine loads <pack>/profiles/eval.json with the pack (variation.load_eval_profile)
            os.makedirs("/tmp/pack/profiles", exist_ok=True)
            shutil.copy("/profile/profiles/eval.json", "/tmp/pack/profiles/eval.json")
        packs = "/tmp/pack"
    cmd = [sys.executable, "-m", "rc_engine", "--port", "8090"] + (["--task-packs", packs] if packs else [])
    eng = subprocess.Popen(cmd, cwd="/engine", stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    for _ in range(180):  # wait until a real reset works (a fresh engine can answer 503 while it warms up)
        try:
            urllib.request.urlopen("http://127.0.0.1:8090/healthz", timeout=2)
            t0 = jobs[0][0]
            req = urllib.request.Request("http://127.0.0.1:8090/reset", json.dumps({"task_id": t0, "seed": 0}).encode(),
                                         {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=60)
            break
        except Exception:
            time.sleep(2)
    sys.path.insert(0, "/repo")
    from tools.run_policy_local import worker
    try:
        return worker((8090, [tuple(j) for j in jobs], entry, profile, 1200, record))
    finally:
        eng.terminate()


@app.local_entrypoint()
def main(task: str = "bolt_to_tray", seeds: str = "900:1000", profile: str = "", per_container: int = 4,
         name: str = "", entry: str = "policy.rc_v1.policy:NataliePolicyV1", practice: bool = False,
         record: int = 0, seed_list: str = "", paraphrases: str = ""):
    lo, hi = (int(v) for v in seeds.split(":")[:2])
    tasks = sorted(p.stem for p in PRACTICE.glob("*.json")) if task == "practice" else task.split(",")
    wordings = {}
    if paraphrases:   # {task: [instruction, ...]}: each wording becomes its own task <task>__p<k> (same scene)
        para = json.loads(Path(os.path.expanduser(paraphrases)).read_text())
        tasks = [t for t in tasks if t not in para] + [f"{t}__p{k}" for t in tasks if t in para
                                                        for k in range(len(para[t]))]
        wordings = {f"{t}__p{k}": w for t, ws in para.items() for k, w in enumerate(ws)}
    practice = practice or task == "practice" or any(not t.startswith(("bolt_to_tray", "bolt_and_nut")) for t in tasks)
    seeds_ = [int(v) for v in seed_list.split(",")] if seed_list else list(range(lo, hi))
    chunks = [[(t, s) for s in seeds_[i:i + per_container]] for t in tasks for i in range(0, len(seeds_), per_container)]
    rows = []
    for res in run.map(chunks, kwargs={"profile": profile, "entry": entry, "practice": practice, "record": record,
                                       "wordings": wordings},
                       return_exceptions=True):
        if isinstance(res, Exception):
            print("container failed:", repr(res)[:300])
            continue
        rows += res
    rows.sort(key=lambda r: (r["task"], r["seed"]))
    for r in rows:
        if r["task"] in wordings:
            r["instruction"] = wordings[r["task"]]
    out_dir = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval")) / (name or "run")
    out_dir.mkdir(parents=True, exist_ok=True)
    import base64 as _b64
    for r in rows:
        if r.get("gif_b64"):
            gif = out_dir / f"{r['task']}_seed{r['seed']}_{'OK' if r['success'] else 'fail'}.gif"
            gif.write_bytes(_b64.b64decode(r.pop("gif_b64")))
            print("gif ->", gif)
    ok = sum(r["success"] for r in rows)
    summary = {"task": task, "profile": profile or "public", "starts": len(rows), "success": ok,
               "mean_score_failures_as_0": round(sum(r["score"] for r in rows if r["success"]) / max(1, len(rows)), 1),
               "protective_stops": sum(1 for r in rows if r.get("protective_stop")),
               "max_act_s": max((r["act_s"] for r in rows), default=0)}
    out = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval")) / (name or f"{task}_{profile or 'public'}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, default=str))
    print(json.dumps(summary))
    by_task = {}
    for r in rows:
        b = by_task.setdefault(r["task"], [0, 0, 0.0])
        b[0] += r["success"]; b[1] += 1; b[2] += r["score"]
    if len(by_task) > 1:
        for t, (ok_, n_, sc) in sorted(by_task.items()):
            print(f"  {t:24s} {ok_}/{n_}  mean score {sc / n_:.1f}")
    print("->", out / "results.json")
