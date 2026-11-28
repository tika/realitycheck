"""One arm of tools/leaning_bench.sh: play the starts in tools/leaning_starts.json on Modal, judged settings.

Run from a harness tree (policy/ of the tree under test + rc_sdk/ + this tools/); leaning_bench.sh builds it.
Each container gets a pack holding only its episodes' task JSONs, plus profiles/eval.json for eval-profile
groups, and starts the organisers' engine through tools/domain_sweep_engine.py (no overrides for practice
starts, the design's overrides for sweep starts), which logs every episode's realised start pose of each part.
tools/run_policy_local.worker plays each episode with the policy's own defaults (no RC_* policy flags are set
here unless listed in RC_BENCH_ENV, e.g. RC_BENCH_ENV="RC_POSE_SHIM=0"), measure-only force/momentum/power,
always-on safety box and joint stops, as judged.

Groups (one profile per container):
  practice/public  organisers' practice task JSONs (rc-data/practice_tasks), default profile
  practice/eval    the same with rc-data/wide_profile/profiles/eval.json (as tools/modal_eval_judged.py)
  sweep            domain-sweep design_v1 episodes (tools/leaning_sweep_design.json) with the design's eval profile

  RC_EVAL_GPU=L40S RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-2148 ~/Desktop/hackathons/rc-venv/bin/modal run \
      tools/leaning_modal.py --out <dir> [--entry policy.router:RouterPolicy] [--per-container 12] [--only stand_24:0:public,...]
Writes <out>/rows.jsonl (one row per episode: success, score, steps, protective_stop, safety_peaks, true_pose ...).
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parents[1]
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
WEIGHTS = Path(os.path.expanduser(os.environ.get("RC_WEIGHTS_DIR", "~/Desktop/hackathons/rc-weights-2148")))
PRACTICE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"))
WIDE_EVAL = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/wide_profile/profiles/eval.json"))
MAX_TASKS = 9          # distinct task JSONs per container: the engine loads each eagerly (~1.5 GB)

EVAL_GPU = os.environ.get("RC_EVAL_GPU", "L40S")
GL = {"MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "NVIDIA_DRIVER_CAPABILITIES": "all"} if EVAL_GPU else \
     {"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa"}
EXTRA_ENV = dict(kv.split("=", 1) for kv in os.environ.get("RC_BENCH_ENV", "").split(",") if "=" in kv)
# Same image as tools/domain_sweep.py / tools/modal_eval.py (natalie/router-2148), so the layers are cached.
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libglvnd0")
    .pip_install("torch==2.14.1", "torchvision==0.29.1",
                 **({} if EVAL_GPU else {"index_url": "https://download.pytorch.org/whl/cpu"}))
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .pip_install("mink==1.4.0", "qpsolvers==4.13.0", "daqp==0.11.2")
    .env({**GL, "YOLO_OFFLINE": "1", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2",
          "RC_WEIGHTS_DIR": "/weights", **EXTRA_ENV})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(HERE / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(HERE / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(str(HERE / "tools"), "/repo/tools", ignore=["__pycache__"])
)
for _sub in sorted(p.name for p in WEIGHTS.iterdir() if p.is_dir()) if WEIGHTS.is_dir() else []:
    image = image.add_local_dir(str(WEIGHTS / _sub), f"/weights/{_sub}")
app = modal.App("rc-leaning-bench", image=image)


@app.function(cpu=4, memory=32768, timeout=2400, gpu=EVAL_GPU or None)
def run(episodes: list, profile_doc, entry: str) -> list[dict]:
    import subprocess
    import urllib.request
    t_start = time.time()
    os.makedirs("/tmp/pack/profiles", exist_ok=True)
    for ep in episodes:
        Path(f"/tmp/pack/{ep['task_id']}.json").write_text(json.dumps(ep["task"]))
    if profile_doc:
        Path("/tmp/pack/profiles/eval.json").write_text(json.dumps(profile_doc))
    Path("/tmp/ovr.json").write_text(json.dumps({str(ep["seed"]): ep["override"] for ep in episodes if ep.get("override")}))
    log = "/tmp/ds_log.jsonl"
    ids = ",".join(dict.fromkeys(ep["task_id"] for ep in episodes))
    cmd = [sys.executable, "/repo/tools/domain_sweep_engine.py", "/tmp/ovr.json", log, "--",
           "--port", "8090", "--task-packs", "/tmp/pack", "--tasks", ids]
    eng = subprocess.Popen(cmd, cwd="/engine", stdout=open("/tmp/engine.log", "w"), stderr=subprocess.STDOUT)
    ready = False
    for _ in range(300):
        try:
            urllib.request.urlopen("http://127.0.0.1:8090/healthz", timeout=2)
            req = urllib.request.Request("http://127.0.0.1:8090/reset",
                                         json.dumps({"task_id": episodes[0]["task_id"], "seed": 0}).encode(),
                                         {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=60)
            ready = True
            break
        except Exception:
            if eng.poll() is not None:
                break
            time.sleep(2)
    t_ready = time.time()
    if not ready:
        tail = Path("/tmp/engine.log").read_text()[-2000:]
        eng.terminate()
        return [{"key": ep["key"], "error": "engine not ready", "engine_log": tail} for ep in episodes]
    sys.path.insert(0, "/repo")
    from tools.run_policy_local import worker
    rows = []
    try:
        for ep in episodes:   # one worker call per episode, so one crash does not lose the others
            try:
                got = worker((8090, [(ep["task_id"], ep["seed"])], entry, ep["profile"], 1200, 0))
                for r in got:
                    r["key"] = ep["key"]
                rows += got
            except Exception as exc:
                rows.append({"key": ep["key"], "task": ep["task_id"], "seed": ep["seed"],
                             "error": f"{type(exc).__name__}: {exc}"[:500]})
    finally:
        eng.terminate()
    real = {}
    if os.path.exists(log):
        for line in open(log):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            real[(r["task"], r["seed"])] = r   # the last draw of (task, seed) is the played episode
    for r in rows:
        r["real"] = real.get((r.get("task"), r.get("seed")))
        r["container_startup_s"] = round(t_ready - t_start, 1)
    return rows


def goal_bolts(task: dict) -> list[str]:
    kinds = {p["id"]: p["part"] for p in task.get("parts", [])}
    return [g["part"] for g in task.get("goals", []) if str(kinds.get(g["part"], "")).startswith("bolt")]


def build_episodes(starts_path: Path) -> dict[str, list[dict]]:
    doc = json.loads(starts_path.read_text())
    groups: dict[str, list[dict]] = {"practice/public": [], "practice/eval": [], "sweep": []}
    for s in doc["practice"]:
        task = json.loads((PRACTICE / f"{s['task']}.json").read_text())
        prof = "" if s["profile"] == "public" else s["profile"]
        groups["practice/" + s["profile"]].append({
            "key": f"{s['task']}:{s['seed']}:{s['profile']}", "task_id": s["task"], "task": task, "seed": s["seed"],
            "profile": prof, "override": None, "group": s["group"], "src": "practice", "bolts": goal_bolts(task)})
    design = json.loads((starts_path.parent / "leaning_sweep_design.json").read_text())
    by_idx = {e["idx"]: e for e in design["episodes"]}
    for s in doc["sweep"]:
        e = by_idx[s["idx"]]
        groups["sweep"].append({
            "key": f"ds{s['idx']}:{s['family']}:{s['pose']}", "task_id": e["task_id"], "task": e["task"], "seed": e["seed"],
            "profile": "eval", "override": e.get("override") or {}, "group": s["group"], "src": "sweep",
            "bolts": goal_bolts(e["task"]), "design_pose": s["pose"]})
    groups["_sweep_profile"] = design["eval_profile"]
    return groups


def chunk(eps: list[dict], per: int) -> list[list[dict]]:
    """Split into about-equal chunks of <= per episodes and <= MAX_TASKS distinct task JSONs."""
    n = max(1, math.ceil(len(eps) / per))
    while True:
        size = math.ceil(len(eps) / n)
        out = [eps[i:i + size] for i in range(0, len(eps), size)]
        if all(len({e["task_id"] for e in c}) <= MAX_TASKS for c in out):
            return out
        n += 1


@app.local_entrypoint()
def main(out: str, entry: str = "policy.router:RouterPolicy", per_container: int = 12, only: str = "",
         starts: str = ""):
    groups = build_episodes(Path(starts) if starts else HERE / "tools" / "leaning_starts.json")
    sweep_profile = groups.pop("_sweep_profile")
    want = set(only.split(",")) if only else None
    jobs, profiles = [], []
    for g, eps in groups.items():
        eps = [e for e in eps if want is None or e["key"] in want]
        if not eps:
            continue
        prof = {"practice/public": None, "practice/eval": json.loads(WIDE_EVAL.read_text()), "sweep": sweep_profile}[g]
        for c in chunk(eps, per_container):
            jobs.append(c)
            profiles.append(prof)
    meta = {e["key"]: {k: e[k] for k in ("group", "src", "bolts", "profile", "task_id", "seed")} | {"design_pose": e.get("design_pose")}
            for c in jobs for e in c}
    outp = Path(os.path.expanduser(out))
    outp.mkdir(parents=True, exist_ok=True)
    (outp / "meta.json").write_text(json.dumps({"entry": entry, "harness": str(HERE), "weights": str(WEIGHTS),
                                                "gpu": EVAL_GPU, "extra_env": EXTRA_ENV, "n": len(meta),
                                                "containers": len(jobs), "started": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1))
    print(f"{len(meta)} episodes in {len(jobs)} containers -> {outp / 'rows.jsonl'}", flush=True)
    n = n_ok = 0
    with (outp / "rows.jsonl").open("w") as fh:
        for res in run.starmap([(c, p, entry) for c, p in zip(jobs, profiles)], return_exceptions=True, order_outputs=False):
            if isinstance(res, Exception):
                print("container failed:", repr(res)[:300], flush=True)
                continue
            for r in res:
                m = meta.get(r.get("key"), {})
                r.update({k: v for k, v in m.items() if k not in r or k in ("group", "src")})
                parts = ((r.get("real") or {}).get("parts") or {})
                r["true_pose"] = "/".join(parts.get(b, {}).get("pose", "?") for b in m.get("bolts", [])) or None
                r.pop("stages", None)
                fh.write(json.dumps(r, default=str) + "\n")
                fh.flush()
                n += 1
                n_ok += bool(r.get("success"))
            print(f"[{time.strftime('%H:%M:%S')}] +{len(res)} rows ({n} done, {n_ok} ok)", flush=True)
    print("->", outp / "rows.jsonl")
