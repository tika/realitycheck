"""Run a domain-sweep design (tools/domain_sweep_gen.py) on Modal against a policy, judged safety.

Each container gets up to --per-container episodes: their task JSONs as a pack (plus the design's eval profile
at the engine caps), the per-seed overrides, and the organisers' engine started through
tools/domain_sweep_engine.py; tools/run_policy_local.worker plays the episodes (profile "eval"). Rows come back
as containers finish and are appended to <out>/rows.jsonl (so a partial sweep can be analysed); each row carries
the design factors and the engine's realised-scene log.

Usage (repo root of the policy tree under test, Modal CLI logged in):
  RC_EVAL_GPU=L40S RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-2148 ~/Desktop/hackathons/rc-venv/bin/modal run \
      tools/domain_sweep.py --design ~/Desktop/hackathons/rc-data/domain_sweep/design_v1/design.json \
      --name router2148 [--entry policy.router:RouterPolicy] [--ids 0:120] [--per-container 4] [--record 0]
RC_POLICY_REPO=<other tree> mounts that tree's policy/ instead (baseline runs); tools/ always come from here.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parents[1]
POLICY_REPO = Path(os.path.expanduser(os.environ.get("RC_POLICY_REPO", str(HERE))))
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
WEIGHTS = Path(os.path.expanduser(os.environ.get("RC_WEIGHTS_DIR", "~/Desktop/hackathons/rc-weights-2148")))
OUT_ROOT = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/domain_sweep/runs"))

EVAL_GPU = os.environ.get("RC_EVAL_GPU", "L40S")
GL = {"MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "NVIDIA_DRIVER_CAPABILITIES": "all"} if EVAL_GPU else \
     {"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa"}
# Same image and policy environment as tools/modal_eval.py on natalie/router-2148 (judged defaults).
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libglvnd0")
    .pip_install("torch==2.14.1", "torchvision==0.29.1",
                 **({} if EVAL_GPU else {"index_url": "https://download.pytorch.org/whl/cpu"}))
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .pip_install("mink==1.4.0", "qpsolvers==4.13.0", "daqp==0.11.2")
    .env({**GL, "YOLO_OFFLINE": "1",
          "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2", "RC_WEIGHTS_DIR": "/weights",
          "RC_SIZE_CHECK": os.environ.get("RC_SIZE_CHECK", "1"),
          "RC_CLASSICAL_VETO": os.environ.get("RC_CLASSICAL_VETO", "0"),
          "RC_WRIST_CLASSICAL": os.environ.get("RC_WRIST_CLASSICAL", "1"),
          "RC_FIXTURE_REFINE": os.environ.get("RC_FIXTURE_REFINE", "1"),
          "RC_NUT_EDGE_LOOK": os.environ.get("RC_NUT_EDGE_LOOK", "1"),
          "RC_BOLT_RELOOK": os.environ.get("RC_BOLT_RELOOK", "1"),
          # RC_ROUTER_TABLE="ring=rc_v1" (testing only) overrides a route row, e.g. ring_act vs rc_v1 on ring
          "RC_ROUTER_TABLE": os.environ.get("RC_ROUTER_TABLE", ""), "RC_ROUTER_RAW": os.environ.get("RC_ROUTER_RAW", "")})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(POLICY_REPO / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(POLICY_REPO / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(str(HERE / "tools"), "/repo/tools", ignore=["__pycache__"])
    .add_local_dir(str(WEIGHTS / "rc_v1"), "/weights/rc_v1")
)
for _sub in ("ring_act", "pocket_act", "stack_act", "stack_goal", "lean_stack"):
    if (WEIGHTS / _sub).is_dir():
        image = image.add_local_dir(str(WEIGHTS / _sub), f"/weights/{_sub}")
app = modal.App("rc-domain-sweep", image=image)


@app.function(cpu=4, memory=16384, timeout=2400, gpu=EVAL_GPU or None)
def run(episodes: list, profile_doc: dict, entry: str, record: int = 0) -> list[dict]:
    import subprocess
    import urllib.request
    t_start = time.time()
    os.makedirs("/tmp/pack/profiles", exist_ok=True)
    for ep in episodes:
        Path(f"/tmp/pack/{ep['task_id']}.json").write_text(json.dumps(ep["task"]))
    Path("/tmp/pack/profiles/eval.json").write_text(json.dumps(profile_doc))
    Path("/tmp/ovr.json").write_text(json.dumps({str(ep["seed"]): ep.get("override") or {} for ep in episodes}))
    log = "/tmp/ds_log.jsonl"
    ids = ",".join(dict.fromkeys(ep["task_id"] for ep in episodes))
    cmd = [sys.executable, "/repo/tools/domain_sweep_engine.py", "/tmp/ovr.json", log, "--",
           "--port", "8090", "--task-packs", "/tmp/pack", "--tasks", ids]
    eng = subprocess.Popen(cmd, cwd="/engine", stdout=open("/tmp/engine.log", "w"), stderr=subprocess.STDOUT)
    ready = False
    for _ in range(240):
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
        return [{"task": ep["task_id"], "seed": ep["seed"], "error": "engine not ready", "engine_log": tail}
                for ep in episodes]
    sys.path.insert(0, "/repo")
    import tools.run_policy_local as rpl
    from tools.run_policy_local import worker
    last: dict = {}
    _post = rpl.post

    def post(port, path, body):   # keep the last /step reply (minus images): quality, limit, doneness, info
        r = _post(port, path, body)
        if path == "/step":
            last["final"] = {k: v for k, v in r.items() if k != "observation"}
        elif path == "/reset":
            last.clear()
            last["instruction"] = (r.get("observation") or {}).get("instruction")
        return r

    rpl.post = post
    rows = []
    try:
        for ep in episodes:   # one worker call per episode, so one episode's crash does not lose the others
            try:
                got = worker((8090, [(ep["task_id"], ep["seed"])], entry, ep.get("profile", "eval"), 1200, record))
                for r in got:
                    r["final"], r["instruction"] = last.get("final"), last.get("instruction")
                rows += got
            except Exception as exc:
                rows.append({"task": ep["task_id"], "seed": ep["seed"], "error": f"{type(exc).__name__}: {exc}"[:500]})
    finally:
        eng.terminate()
    real = {}
    if os.path.exists(log):
        for line in open(log):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            real[(r["task"], r["seed"])] = r
    for r in rows:
        r["real"] = real.get((r["task"], r["seed"]))
        r["container_startup_s"] = round(t_ready - t_start, 1)
    return rows


@app.local_entrypoint()
def main(design: str, name: str, entry: str = "policy.router:RouterPolicy", ids: str = "", per_container: int = 4,
         record: int = 0, only: str = ""):
    doc = json.loads(Path(os.path.expanduser(design)).read_text())
    eps = doc["episodes"]
    if ids:
        lo, hi = (int(v) for v in ids.split(":"))
        eps = [e for e in eps if lo <= e["idx"] < hi]
    if only:
        want = {int(v) for v in only.split(",")}
        eps = [e for e in eps if e["idx"] in want]
    out = OUT_ROOT / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "meta.json").write_text(json.dumps({"design": str(design), "entry": entry, "policy_repo": str(POLICY_REPO),
                                               "weights": str(WEIGHTS), "gpu": EVAL_GPU, "n": len(eps),
                                               "router_table": os.environ.get("RC_ROUTER_TABLE", ""),
                                               "started": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1))
    done = set()
    rows_path = out / "rows.jsonl"
    if rows_path.exists():   # resume: skip episodes already in rows.jsonl
        for line in rows_path.open():
            try:
                r = json.loads(line)
                if "error" not in r:
                    done.add(r["seed"])
            except ValueError:
                pass
    eps = [e for e in eps if e["seed"] not in done]
    chunks = [eps[i:i + per_container] for i in range(0, len(eps), per_container)]
    by_seed = {e["seed"]: e for e in eps}
    print(f"{len(eps)} episodes in {len(chunks)} containers -> {rows_path}", flush=True)
    import base64
    n_ok = n = 0
    for res in run.map(chunks, kwargs={"profile_doc": doc["eval_profile"], "entry": entry, "record": record},
                       return_exceptions=True, order_outputs=False):
        if isinstance(res, Exception):
            print("container failed:", repr(res)[:300], flush=True)
            continue
        with rows_path.open("a") as fh:
            for r in res:
                ep = by_seed.get(r["seed"], {})
                if r.get("gif_b64"):
                    gif = out / f"{r['task']}_seed{r['seed']}_{ep.get('family')}_{'OK' if r.get('success') else 'fail'}.gif"
                    gif.write_bytes(base64.b64decode(r.pop("gif_b64")))
                    r["gif"] = gif.name
                r["design"] = {k: v for k, v in ep.items() if k not in ("task",)}
                fh.write(json.dumps(r, default=str) + "\n")
                n += 1
                n_ok += bool(r.get("success"))
        print(f"[{time.strftime('%H:%M:%S')}] +{len(res)} rows ({n} done, {n_ok} ok)", flush=True)
    print("->", rows_path)
