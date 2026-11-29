"""Judge-proxy runner on Modal: the episodes of tools/judge_proxy/episodes.json through one tree, judged settings.

Called by tools/judge_proxy_run.sh from a harness tree (policy/ of the tree under test + rc_sdk/ + this branch's
tools/):

  RC_EVAL_GPU=L40S RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-2148 ~/Desktop/hackathons/rc-venv/bin/modal run \
      tools/judge_proxy_modal.py --out <dir> [--entry policy.router:RouterPolicy] [--per-container 4] \
      [--only stack,ring] [--keys jp_ring_03:45003,...]

As the judge plays a task: each container runs the organisers' engine (tools/coverage_engine.py: scene log +
final evaluation log, nothing else changes) with the episodes' task JSONs plus profiles/eval.json (the wide
eval profile), loads the policy ONCE and plays <= per-container episodes OF ONE PROXY TASK one after another
(the judge restarts the policy before each task and plays its 4 repetitions in it), every episode with reset
options {"profile": "eval"}. Measure-only force/momentum/power, always-on safety box and joint stops. The
harness's shortcut is kept: a policy that holds still for 60 steps (phase "hold") is stopped there (the score
would not change). At most RC_JP_MAX_CONTAINERS (8) containers at once.

Per episode it records, beyond the score: the router's 'route:' note, every /act call's duration (act_s total,
act_max_s, calls_over_1s), the number of /act calls and how many returned a single joint_delta (each is one HTTP
call to the judged runtime; the judged #187 lost a repetition to policy_timeout, a refused connect, which a
flood of single-step calls in 'hold' provokes: est_calls_1200 extrapolates the calls to a full 1,200-step
repetition), and the safety peaks (tcp_force_n: the real arm stops above 150 N).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parents[1]
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
WEIGHTS = Path(os.path.expanduser(os.environ.get("RC_WEIGHTS_DIR", "~/Desktop/hackathons/rc-weights-2148"))).resolve()
PROFILE = Path(os.path.expanduser(os.environ.get("RC_JP_PROFILE", "~/Desktop/hackathons/rc-data/wide_profile/profiles/eval.json")))
JP = HERE / "tools" / "judge_proxy"
MAX_STEPS = 1200

EVAL_GPU = os.environ.get("RC_EVAL_GPU", "L40S")
MAX_CONTAINERS = int(os.environ.get("RC_JP_MAX_CONTAINERS", "8"))
GL = {"MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "NVIDIA_DRIVER_CAPABILITIES": "all"} if EVAL_GPU else \
     {"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa"}
EXTRA_ENV = dict(kv.split("=", 1) for kv in os.environ.get("RC_BENCH_ENV", "").split(",") if "=" in kv)
# Same image as tools/coverage_modal.py / tools/leaning_modal.py, so the layers are cached.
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
    .add_local_dir(str(HERE / "tools"), "/repo/tools", ignore=["__pycache__", "coverage", "judge_proxy"])
)
if (HERE / "experiments").is_dir():   # trees whose policy imports experiments/ (PoseFit v1: experiments/posefit)
    image = image.add_local_dir(str(HERE / "experiments"), "/repo/experiments", ignore=["__pycache__"])
if WEIGHTS.is_dir():   # the whole folder, as /weights is mounted when judged (root files too, e.g. rgb_seg_best.pt)
    image = image.add_local_dir(str(WEIGHTS), "/weights", ignore=[".DS_Store", "* 2.*"])
app = modal.App("rc-judge-proxy", image=image)


def _post(port: int, path: str, body: dict) -> dict:
    import urllib.request
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def _load_policy(entry: str):
    import importlib
    mod, cls = entry.split(":")
    pol = getattr(importlib.import_module(mod), cls)()
    pol.load()
    return pol


def _introspect(policy) -> dict:
    """What a policy without rc_v1's per-episode notes exposes (PoseFit: its controller's stage, failures,
    routed goals and the parts its survey found). Best effort: never raises."""
    out: dict = {}
    try:
        ctrl = getattr(policy, "_ctrl", None)
        if ctrl is not None:
            out["stage"] = str(getattr(ctrl, "stage", ""))
            out["failures"] = [str(x) for x in (getattr(ctrl, "failures", None) or [])][:20]
            out["goals"] = [list(map(str, g)) for g in (getattr(ctrl, "goals", None) or [])][:6]
            dg = getattr(ctrl, "detailed_goals", None) or []
            out["detailed_goals"] = [{k: str(getattr(g, k, "")) for k in ("part_id", "target_seat", "on", "pose")}
                                     for g in dg][:6]
        env = getattr(policy, "_env", None)
        parts = getattr(env, "_parts", None) if env is not None else None
        if parts:
            out["parts"] = {str(k): str(getattr(getattr(v, "part", None), "name", "") or getattr(v, "part", ""))
                            for k, v in list(parts.items())[:10]}
        if getattr(policy, "_phase", None) is not None:
            out["phase"] = str(policy._phase)
    except Exception as exc:  # noqa: BLE001
        out["introspect_error"] = f"{type(exc).__name__}: {exc}"[:200]
    return out


def _n_actions(action) -> int:
    if isinstance(action, dict) and action.get("type") == "action_chunk":
        return len(action.get("actions") or []) or 1
    return 1


def _play(policy, port: int, task: str, seed: int) -> dict:
    body = {"task_id": task, "seed": seed, "options": {"profile": "eval"}}
    t0 = time.time()
    r = _post(port, "/reset", body)
    ep, obs = r["episode_id"], r["observation"]
    act_s, act_max, over1, calls, single, single_hold, fast_single = 0.0, 0.0, 0, 0, 0, 0, 0
    last, held, sim_steps, last_n = {}, 0, 0, 1
    peaks: dict = {}
    peak_step: dict = {}
    stages: list = []
    for _ in range(MAX_STEPS):
        env = {**obs, "episode_id": ep, "step": obs.get("step", sim_steps), "task_id": obs.get("task_id", task)}
        t = time.time()
        action = policy.act(env)
        dt = time.time() - t
        act_s += dt
        act_max = max(act_max, dt)
        over1 += dt > 1.0
        calls += 1
        last_n = _n_actions(action)
        ctrl = getattr(policy, "_ctrl", None)
        stg = getattr(ctrl, "stage", None) if ctrl is not None else getattr(policy, "_phase", None)
        if stg is not None and (not stages or stages[-1][1] != str(stg)):
            stages.append((sim_steps, str(stg)))
        st_now = getattr(policy, "episodes", {}).get(str(ep))
        in_hold = getattr(st_now, "phase", None) == "hold"
        single += last_n == 1
        single_hold += last_n == 1 and in_hold
        fast_single += last_n == 1 and dt < 0.005   # instant one-step answers: the connect-flood pattern
        s = _post(port, "/step", {"episode_id": ep, "step": env["step"], "action": action})
        sim_steps += last_n
        last = s
        for k, v in ((s.get("info") or {}).get("safety_peaks") or {}).items():
            if isinstance(v, (int, float)) and v > peaks.get(k, -1.0):
                peaks[k], peak_step[k] = float(v), sim_steps
        if s.get("done"):
            break
        obs = s["observation"]
        st_now = getattr(policy, "episodes", {}).get(str(ep))
        ctrl_done = getattr(getattr(policy, "_ctrl", None), "stage", None) == "done"   # PoseFit finished its script
        held = held + 1 if (getattr(st_now, "phase", None) == "hold" or ctrl_done) else 0
        if held >= 60:
            break
    info = last.get("info") or {}
    st = getattr(policy, "episodes", {}).get(str(ep))
    notes = getattr(st, "notes", None)
    steps = int((last.get("observation") or {}).get("step") or sim_steps)
    rest = max(0, MAX_STEPS - steps) if not last.get("done") else 0
    return {"task": task, "seed": seed, "success": bool(last.get("success")), "score": round(float(last.get("score") or 0), 2),
            "doneness": last.get("doneness"), "quality": last.get("quality"), "steps": steps, "done": bool(last.get("done")),
            "act_s": round(act_s, 2), "act_max_s": round(act_max, 3), "calls_over_1s": over1, "calls": calls,
            "single_calls": single, "single_calls_hold": single_hold,
            "fast_single_calls": fast_single,
            "est_fast_single_1200": fast_single + (rest if last_n == 1 and getattr(st, "phase", None) == "hold" else 0),
            "est_calls_1200": calls + (rest if last_n == 1 else -(-rest // max(1, last_n))),
            "wall_s": round(time.time() - t0, 1), "end_reason": info.get("end_reason"),
            "protective_stop": info.get("protective_stop"), "phase": getattr(st, "phase", None),
            "notes": list(notes) if notes is not None else None,
            "safety_peaks": {k: round(v, 1) for k, v in peaks.items()}, "safety_peak_step": peak_step,
            "speed_scaled": info.get("speed_scaled"),
            "stages": stages[:60], "introspect": _introspect(policy)}


@app.function(cpu=4 if EVAL_GPU else 8, memory=32768, timeout=3600 if EVAL_GPU else 7200, gpu=EVAL_GPU or None,
              max_containers=MAX_CONTAINERS)
def run(episodes: list, tasks: dict, profile_doc, entry: str) -> list[dict]:
    import subprocess
    import urllib.request
    t_start = time.time()
    os.makedirs("/tmp/pack/profiles", exist_ok=True)
    for tid, doc in tasks.items():
        Path(f"/tmp/pack/{tid}.json").write_text(json.dumps(doc))
    Path("/tmp/pack/profiles/eval.json").write_text(json.dumps(profile_doc))
    scene_log, eval_dir = "/tmp/scene_log.jsonl", "/tmp/evals"
    cmd = [sys.executable, "/repo/tools/coverage_engine.py", scene_log, eval_dir, "--",
           "--port", "8090", "--task-packs", "/tmp/pack", "--tasks", ",".join(tasks)]
    eng = subprocess.Popen(cmd, cwd="/engine", stdout=open("/tmp/engine.log", "w"), stderr=subprocess.STDOUT)
    ready = False
    for _ in range(300):
        try:
            urllib.request.urlopen("http://127.0.0.1:8090/healthz", timeout=2)
            _post(8090, "/reset", {"task_id": episodes[0]["task_id"], "seed": 999})
            ready = True
            break
        except Exception:
            if eng.poll() is not None:
                break
            time.sleep(2)
    t_ready = time.time()
    if not ready:
        tail = Path("/tmp/engine.log").read_text()[-3000:]
        eng.terminate()
        return [{**ep, "error": "engine not ready", "engine_log": tail} for ep in episodes]
    sys.path.insert(0, "/repo")
    rows = []
    policy, load_s = None, 0.0
    try:
        for ep in episodes:
            try:
                if policy is None:
                    t = time.time()
                    policy = _load_policy(entry)
                    load_s = round(time.time() - t, 1)
                row = _play(policy, 8090, ep["task_id"], ep["seed"])
            except Exception as exc:  # one crash loses one episode; the next starts from a fresh policy
                import traceback
                row = {"task": ep["task_id"], "seed": ep["seed"], "score": 0.0, "success": False,
                       "error": f"{type(exc).__name__}: {exc}"[:500], "traceback": traceback.format_exc()[-1500:]}
                policy = None
            row.update({k: ep[k] for k in ("key", "task", "task_id", "instruction", "layout", "wording_kind", "source")})
            row["task_id"] = ep["task_id"]
            row["policy_load_s"] = load_s
            ef = Path(eval_dir) / f"{ep['task_id']}__{ep['seed']}.json"
            row["final_eval"] = json.loads(ef.read_text()) if ef.exists() else None
            rows.append(row)
            print(json.dumps({k: row.get(k) for k in ("key", "success", "score", "steps", "end_reason", "phase")}), flush=True)
    finally:
        eng.terminate()
    real = {}
    if os.path.exists(scene_log):
        for line in open(scene_log):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            real[(r["task"], r["seed"])] = r   # the last draw of (task, seed) is the episode
    for r in rows:
        r["real"] = real.get((r.get("task_id"), r.get("seed")))
        r["container_startup_s"] = round(t_ready - t_start, 1)
    return rows


def chunk(eps: list[dict], per: int) -> list[list[dict]]:
    """Consecutive groups of <= per episodes, each of ONE proxy task (the judge's policy restart per task)."""
    out = []
    by: dict[str, list[dict]] = {}
    for e in eps:
        by.setdefault(e["task"], []).append(e)
    for _task, group in by.items():
        for i in range(0, len(group), per):
            out.append(group[i:i + per])
    return out


@app.local_entrypoint()
def main(out: str, entry: str = "policy.router:RouterPolicy", per_container: int = 4, only: str = "", keys: str = "",
         reverse: bool = False, skip: str = ""):
    """--reverse plays the containers in the opposite order (a second client on the same tree, e.g. GPU from
    the back while CPU works from the front); --skip <rows.jsonl[,...]> leaves out keys already in those files."""
    eps = json.loads((JP / "episodes.json").read_text())
    if only:
        eps = [e for e in eps if e["task"] in set(only.split(","))]
    if keys:
        eps = [e for e in eps if e["key"] in set(keys.split(","))]
    order = {"stand": 0, "stack": 1, "ring": 2, "pair": 3, "fixture": 4, "tray": 5}   # long hidden tasks first
    eps.sort(key=lambda e: (order.get(e["task"], 9), e["key"]))
    done = set()
    for f in [x for x in skip.split(",") if x]:
        if Path(f).expanduser().exists():
            done |= {json.loads(line)["key"] for line in Path(f).expanduser().read_text().splitlines() if line.strip()}
    eps = [e for e in eps if e["key"] not in done]
    jobs = chunk(eps, per_container)
    if reverse:
        jobs = jobs[::-1]
    profile_doc = json.loads(PROFILE.read_text())
    outp = Path(os.path.expanduser(out))
    outp.mkdir(parents=True, exist_ok=True)
    (outp / "meta.json").write_text(json.dumps({"entry": entry, "harness": str(HERE), "weights": str(WEIGHTS),
                                                "gpu": EVAL_GPU, "extra_env": EXTRA_ENV, "n": len(eps),
                                                "containers": len(jobs), "max_containers": MAX_CONTAINERS,
                                                "eval_profile": profile_doc,
                                                "started": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1))
    print(f"{len(eps)} episodes in {len(jobs)} containers (<= {MAX_CONTAINERS} at once) -> {outp / 'rows.jsonl'}", flush=True)
    args = []
    for c in jobs:
        tasks = {e["task_id"]: json.loads((JP / "tasks" / f"{e['task_id']}.json").read_text()) for e in c}
        args.append((c, tasks, profile_doc, entry))
    n = n_ok = 0
    t0 = time.time()
    with (outp / "rows.jsonl").open("a") as fh:
        for res in run.starmap(args, return_exceptions=True, order_outputs=False):
            if isinstance(res, Exception):
                print("container failed:", repr(res)[:300], flush=True)
                continue
            for r in res:
                fh.write(json.dumps(r, default=str) + "\n")
                fh.flush()
                n += 1
                n_ok += bool(r.get("success"))
            print(f"[{time.strftime('%H:%M:%S')}] +{len(res)} rows ({n} done, {n_ok} ok, {(time.time() - t0) / 60:.1f} min)", flush=True)
    print("->", outp / "rows.jsonl")
