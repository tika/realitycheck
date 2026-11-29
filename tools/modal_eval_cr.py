"""tools/modal_eval_judged.py (6845936) plus: mink/daqp as in modal_eval.py, and every RC_* flag set locally is
forwarded to the containers (A/B by flag: RC_CHECK_RETRY=0 ...). Results under rc-data/modal_eval/<name>.

tools/modal_eval.py with one change: --profile eval also applies to practice (hidden-type) tasks.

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
PRACTICE = Path(os.path.expanduser(os.environ.get("RC_PRACTICE_DIR", "~/Desktop/hackathons/rc-data/practice_tasks")))  # matrix.py output (PR #20)

_LOCAL_ONLY = {"RC_WEIGHTS_DIR", "RC_ENGINE_SRC", "RC_EVAL_GPU", "RC_MAX_CONTAINERS", "RC_PRACTICE_DIR"}
MAX_CONTAINERS = int(os.environ.get("RC_MAX_CONTAINERS", "3"))   # concurrent containers of this client (team cap: 8 in total)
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
    .pip_install("mink==1.4.0", "qpsolvers==4.13.0", "daqp==0.11.2")
    .env({**GL, "YOLO_OFFLINE": "1",
          "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2",
          **{k: v for k, v in os.environ.items() if k.startswith("RC_") and k not in _LOCAL_ONLY},
          "RC_WEIGHTS_DIR": "/weights",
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
for _sub in ("ring_act", "pocket_act", "stack_act", "stack_goal", "lean_stack"):  # the router's specialists:
    if (WEIGHTS / _sub).is_dir():                       # without them the router silently routes to rc_v1
        image = image.add_local_dir(str(WEIGHTS / _sub), f"/weights/{_sub}")
app = modal.App("rc-policy-eval-cr", image=image)


@app.function(cpu=4, memory=8192, timeout=3600, gpu=EVAL_GPU or None, max_containers=MAX_CONTAINERS)
def run(jobs: list, profile: str, entry: str, practice: bool = False, record: int = 0) -> list[dict]:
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
         record: int = 0, seed_list: str = "", jobs: str = ""):
    lo, hi = (int(v) for v in seeds.split(":")[:2])
    tasks = sorted(p.stem for p in PRACTICE.glob("*.json")) if task == "practice" else task.split(",")
    seeds_ = [int(v) for v in seed_list.split(",")] if seed_list else list(range(lo, hi))
    chunks = [[(t, s) for s in seeds_[i:i + per_container]] for t in tasks for i in range(0, len(seeds_), per_container)]
    if jobs:   # explicit "task:seed,task:seed" (coverage cells): consecutive groups of per_container
        pairs = [(j.split(":")[0], int(j.split(":")[1])) for j in jobs.split(",")]
        tasks = sorted({t for t, _ in pairs})
        chunks = [pairs[i:i + per_container] for i in range(0, len(pairs), per_container)]
    practice = practice or task == "practice" or any(not t.startswith(("bolt_to_tray", "bolt_and_nut")) for t in tasks)
    rows = []
    for res in run.map(chunks, kwargs={"profile": profile, "entry": entry, "practice": practice, "record": record},
                       return_exceptions=True):
        if isinstance(res, Exception):
            print("container failed:", repr(res)[:300])
            continue
        rows += res
    rows.sort(key=lambda r: (r["task"], r["seed"]))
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


# ---------------------------------------------------------------- fixture diagnostic (see tools/fixture_diag.py)
@app.function(cpu=4, memory=8192, timeout=1800, gpu=EVAL_GPU or None, max_containers=1)
def fixture_diag(starts: list) -> list[dict]:
    import shutil
    import subprocess
    import time
    import urllib.request

    import numpy as np

    os.makedirs("/tmp/pack/profiles", exist_ok=True)
    for t, _, _ in starts:
        if os.path.exists(f"/practice/{t}.json"):
            shutil.copy(f"/practice/{t}.json", f"/tmp/pack/{t}.json")
    shutil.copy("/profile/profiles/eval.json", "/tmp/pack/profiles/eval.json")
    eng = subprocess.Popen([sys.executable, "-m", "rc_engine", "--port", "8090", "--task-packs", "/tmp/pack"],
                           cwd="/engine", stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)

    def post(path, body):
        req = urllib.request.Request(f"http://127.0.0.1:8090{path}", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)

    for _ in range(180):
        try:
            post("/reset", {"task_id": starts[0][0], "seed": 0})
            break
        except Exception:
            time.sleep(2)
    sys.path.insert(0, "/repo")
    from policy.rc_v1 import check_retry as cr
    from policy.rc_v1.geometry import KEYPOINTS
    from policy.rc_v1.perception import decode_jpeg, nominal_cameras
    from policy.rc_v1.policy import EpisodeState, NataliePolicyV1
    pol = NataliePolicyV1()
    pol.load()
    out = []
    for task, seed, profile in starts:
        body = {"task_id": task, "seed": int(seed), "options": {"profile": profile}}
        r = post("/reset", body)
        obs = r["observation"]
        row = {"task": task, "seed": int(seed), "profile": profile}
        q = np.asarray(obs["proprio"]["joint_pos"], float)
        views = {k: decode_jpeg(v) for k, v in obs["images"].items()}
        nominal = nominal_cameras(pol.kin.wrist_camera(q))
        kps = {c: pol.perc.detect_seats(img) for c, img in views.items()}
        low = {c: pol.perc.detect_seats(img, conf=0.01) for c, img in views.items()}
        row["box_conf"] = {}
        for c, img in views.items():
            res = pol.perc.seats.predict(img, imgsz=640, conf=0.01, verbose=False, device=pol.perc.device)[0]
            row["box_conf"][c] = [round(float(v), 3) for v in res.boxes.conf.cpu().numpy()[:3]] if res.boxes is not None else []
        row["keypoints_box001"] = {c: (None if k is None else [round(float(v), 2) for v in k[:, 2]]) for c, k in low.items()}
        row["keypoints"] = {c: (None if k is None else {n: [round(float(u), 1), round(float(v), 1), round(float(c_), 2)]
                                                         for n, (u, v, c_) in zip(KEYPOINTS, k)})
                            for c, k in kps.items()}
        row["n_conf"] = {c: (0 if k is None else {th: int((k[:, 2] >= th).sum()) for th in (0.5, 0.3, 0.15)})
                         for c, k in kps.items()}
        poses = {}
        for th in (0.5, 0.3, 0.15):
            p = pol.perc.fixture_pose(views, nominal, min_conf=th, keypoints=kps)
            poses[str(th)] = None if p is None else [round(float(v), 4) for v in p]
        row["fixture_pose_by_conf"] = poses
        st = EpisodeState()
        fb = cr.fixture_fallback(pol, st, views, nominal, kps)
        row["fallback"] = None if fb is None else [round(float(v), 4) for v in fb]
        row["fallback_notes"] = st.notes
        row["images"] = {k: v for k, v in obs["images"].items()}
        meta = r.get("goal_metadata") or {}
        row["goal_metadata_keys"] = sorted(meta) if isinstance(meta, dict) else str(type(meta))
        row["fixture_meta"] = {k: v for k, v in meta.items() if "fixture" in k.lower()} if isinstance(meta, dict) else None
        out.append(row)
    eng.terminate()
    return out


@app.local_entrypoint()
def fixture_diag_main(starts: str = "bore_16:0:eval", out: str = "~/Desktop/hackathons/rc-data/fixture_diag"):
    """tools/fixture_diag.py's report: modal run tools/modal_eval_cr.py::fixture_diag_main --starts bore_16:0:eval"""
    import base64
    jobs = [tuple(s.split(":")) for s in starts.split(",")]
    rows = fixture_diag.remote([(t, int(s), p) for t, s, p in jobs])
    d = Path(os.path.expanduser(out))
    d.mkdir(parents=True, exist_ok=True)
    for r in rows:
        for cam, b64 in (r.pop("images", None) or {}).items():
            (d / f"{r['task']}_s{r['seed']}_{r['profile']}_{cam}.jpg").write_bytes(base64.b64decode(b64))
    (d / "diag.json").write_text(json.dumps(rows, indent=1, default=str))
    for r in rows:
        print(json.dumps({k: r.get(k) for k in ("task", "seed", "profile", "box_conf", "n_conf", "keypoints_box001",
                                                "fixture_pose_by_conf", "fallback", "fallback_notes", "fixture_meta",
                                                "goal_metadata_keys")}, default=str))
    print("->", d)
