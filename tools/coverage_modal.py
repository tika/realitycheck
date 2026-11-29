"""Coverage matrix runner on Modal: every cell of tools/coverage/cells.json x its seeds x profiles, judged settings.

Run from a harness tree (policy/ of the tree under test + rc_sdk/ + this branch's tools/); tools/coverage_run.sh
builds it and calls

  RC_EVAL_GPU=L40S RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-2148 ~/Desktop/hackathons/rc-venv/bin/modal run \
      tools/coverage_modal.py --out <dir> [--entry policy.router:RouterPolicy] [--per-container 24] \
      [--only cell,cell] [--profiles eval,public] [--seed-offset 200] [--min-weight 1.5] [--keys cell:seed:eval,...]   (RC_COV_MAX_CONTAINERS=8)
--seed-offset adds to every cell's seeds (an even offset keeps the spawn_swap parity) for more starts of the same
cells; --min-weight keeps only cells of at least that weight (1.5 = the likely-hidden families).

Each container gets a pack of its cells' task JSONs (at most MAX_TASKS) plus profiles/eval.json
(rc-data/wide_profile), starts the organisers' engine through tools/coverage_engine.py (scene log + final
evaluation log; nothing else changes), loads the policy ONCE (as the judged runner does for a submission) and
plays its episodes one after another: eval-profile episodes with reset options {"profile": "eval"}, public ones
with none. Measure-only force/momentum/power, always-on safety box and joint stops, as judged. The harness's
evaluation shortcut is kept: a policy that holds still for 60 steps (phase "hold") is stopped there (it would
not change the outcome). A policy exception ends that episode (row 'error') and the policy is loaded afresh.
At most RC_COV_MAX_CONTAINERS (8) containers run at once (team rule: 8 in total), so raise --per-container, not the fan-out.
Writes <out>/rows.jsonl: one row per episode (success, score, steps, end_reason, protective_stop, safety_peaks,
phase, notes incl. the router's 'route:' line, real = realised scene, final_eval = engine evaluation at the end).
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
WIDE_EVAL = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/wide_profile/profiles/eval.json"))
COV = HERE / "tools" / "coverage"
# Distinct task JSONs per container: the engine loads each eagerly (~1.5 GB); RC_COV_MAX_TASKS raises it.
MAX_TASKS = int(os.environ.get("RC_COV_MAX_TASKS", "9"))
MAX_STEPS = 1200

EVAL_GPU = os.environ.get("RC_EVAL_GPU", "L40S")
MAX_CONTAINERS = int(os.environ.get("RC_COV_MAX_CONTAINERS", "8"))
GL = {"MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "NVIDIA_DRIVER_CAPABILITIES": "all"} if EVAL_GPU else \
     {"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa"}
EXTRA_ENV = dict(kv.split("=", 1) for kv in os.environ.get("RC_BENCH_ENV", "").split(",") if "=" in kv)
# Same image as tools/leaning_modal.py / tools/modal_eval.py, so the layers are cached.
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
    .add_local_dir(str(HERE / "tools"), "/repo/tools", ignore=["__pycache__", "coverage"])
)
# The whole weights folder is /weights (subfolders as rc_v1/, ring_act/, ... and files at its root, as PoseFit's
# rgb_seg_v2_best.pt), as the judged runner mounts the model repository.
if WEIGHTS.is_dir():
    image = image.add_local_dir(str(WEIGHTS.resolve()), "/weights", ignore=[".git", ".gitattributes"])
app = modal.App("rc-coverage", image=image)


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


_POSEFIT: dict = {}   # PoseFit (policy.posefit_policy): the last survey's discovered parts, captured below


def _instrument(policy) -> None:
    """PoseFit keeps no notes: record what its survey discovered (part class, resting state, fit cost) by wrapping
    policy.posefit.offline_env.discover_and_fit_parts (imported at call time by _finish_survey). Others: nothing."""
    if not hasattr(policy, "_ctrl") or not hasattr(policy, "_phase"):
        return
    try:
        import policy.posefit.offline_env as oe
    except Exception:  # noqa: BLE001
        return
    if getattr(oe.discover_and_fit_parts, "_cov_wrapped", False):
        return
    orig = oe.discover_and_fit_parts

    def wrapped(*a, **kw):
        out = orig(*a, **kw)
        _POSEFIT["discovered"] = list(out or [])
        return out

    wrapped._cov_wrapped = True
    oe.discover_and_fit_parts = wrapped


def _posefit_notes(policy, trace: list) -> list[str] | None:
    """Notes in the shapes tools/coverage_report.py reads (rc_v1's), built from PoseFit's state: its routed goals
    ('goals: [...]' and one 'goal <i>: <state> <kit> ... plan' line each), what the survey found, the controller's
    failed stages ('grasp missed' for a *_grasp stage), and the stage trace."""
    if not hasattr(policy, "_ctrl") or not hasattr(policy, "_phase"):
        return None
    notes = [f"posefit phase {policy._phase}"]
    disc = _POSEFIT.get("discovered") or []
    state = {d.name: getattr(d, "state", "?") for d in disc}
    kit = {d.name: getattr(d, "part_class", "?") for d in disc}
    notes.append("posefit detected: " + ", ".join(
        f"{kit[d.name]} {state[d.name]} (cost {getattr(d, 'cost', 0):.3f}, conf {getattr(d, 'conf', 0):.2f})" for d in disc))
    try:   # the scene the controller acts on (a rescan may have refit or renamed parts after the survey)
        scene = getattr(policy._env, "_parts", {}) or {}
        notes.append("posefit scene: " + ", ".join(f"{n}={getattr(tp.part, 'part_id', '?')}" for n, tp in scene.items()))
        for n, tp in scene.items():
            kit.setdefault(n, getattr(tp.part, "part_id", "?"))
    except Exception:  # noqa: BLE001
        pass
    ctrl = policy._ctrl
    if ctrl is None:
        notes.append("posefit survey not finished: no controller")
        return notes
    seat_kind = {"bore": "hole", "hex": "pocket", "tray": "tray"}
    goals = list(getattr(ctrl, "detailed_goals", []) or [])
    tup = []
    for g in goals:
        shape = (kit.get(g.part_id, "") or getattr(g, "shape", "")).split("_")[0] or getattr(g, "shape", "")
        sk = next((v for k, v in seat_kind.items() if str(g.target_seat or "").startswith(k)), None)
        tup.append((shape, None, None, sk))
    notes.append(f"goals: {tup}")
    for i, g in enumerate(goals):
        st = state.get(g.part_id, "?")
        st = "on_edge" if st in ("edge", "on_edge") else st
        notes.append(f"goal {i}: {st} {kit.get(g.part_id, g.part_id)} {'standing-pose ' if getattr(g, 'pose', None) else ''}"
                     f"plan into {g.target_seat or ('on_' + str(g.on))}")
    by_part = {g.part_id: i for i, g in enumerate(goals)}
    for f in getattr(ctrl, "failures", []) or []:
        pid = next((k for k in by_part if str(f).startswith(k + "_")), None)
        i = by_part.get(pid, 0)
        if str(f).endswith("_grasp") or "grasp" in str(f):
            notes.append(f"goal {i}: grasp missed (posefit stage {f} failed)")
        else:
            notes.append(f"goal {i}: posefit stage {f} did not converge")
    notes.append(f"posefit final stage {getattr(ctrl, 'stage', '?')}; stages " + " ".join(f"{a}:{b}" for a, b in trace[-14:]))
    return notes


def _stage_now(policy, ep) -> str:
    """'<phase>/<mover stage>' of the episode's policy state (rc_v1: e.g. 'place/descend'; PoseFit: e.g.
    'execute/bolt_m24x70_0_insert'); the router's delegates give their phase only. '' when there is neither."""
    try:
        if hasattr(policy, "_ctrl") and hasattr(policy, "_phase"):
            ctrl = policy._ctrl
            return f"{policy._phase}/{getattr(ctrl, 'stage', '-')}" if ctrl is not None else str(policy._phase)
        st = getattr(policy, "episodes", {}).get(str(ep))
        ph = getattr(st, "phase", None)
        mv = getattr(st, "mover", None)
        name = mv.stages[mv.i].name if mv is not None and mv.i < len(mv.stages) else None
        gi = getattr(st, "gi", None)
        return "/".join(str(x) for x in (f"g{gi}" if gi is not None else None, ph, name) if x is not None)
    except Exception:  # noqa: BLE001
        return ""


def _play(policy, port: int, task: str, seed: int, profile: str) -> dict:
    """One episode, as tools/run_policy_local.worker plays it (same envelope, peaks, hold shortcut)."""
    body = {"task_id": task, "seed": seed}
    if profile:
        body["options"] = {"profile": profile}
    t0 = time.time()
    r = _post(port, "/reset", body)
    ep, obs = r["episode_id"], r["observation"]
    act_s, last, n, held = 0.0, {}, 0, 0
    _POSEFIT.clear()
    trace: list = []          # [engine step, stage] at each stage change
    done_calls = 0
    peaks: dict = {}
    peak_step: dict = {}
    peak_stage: dict = {}
    force_trace: list = []   # [step, running max TCP force, stage] each time the max rises above 100 N
    for _ in range(MAX_STEPS):
        env = {**obs, "episode_id": ep, "step": obs.get("step", n), "task_id": obs.get("task_id", task)}
        t = time.time()
        action = policy.act(env)
        act_s += time.time() - t
        stage = _stage_now(policy, ep)
        if not trace or trace[-1][1] != stage:
            trace.append([int(env["step"]), stage])
        s = _post(port, "/step", {"episode_id": ep, "step": env["step"], "action": action})
        n += 1
        last = s
        eng_step = int(s.get("step") or n)   # an action chunk advances several engine steps per call
        for k, v in ((s.get("info") or {}).get("safety_peaks") or {}).items():
            if isinstance(v, (int, float)) and v > peaks.get(k, -1.0):
                peaks[k], peak_step[k] = float(v), eng_step
                peak_stage[k] = stage
                if k == "tcp_force_n" and v > 100 and len(force_trace) < 40:
                    force_trace.append([eng_step, round(float(v), 1), stage])
        if s.get("done"):
            break
        obs = s["observation"]
        st_now = getattr(policy, "episodes", {}).get(str(ep))
        held = held + 1 if getattr(st_now, "phase", None) == "hold" else 0
        if held >= 60:
            break
        # PoseFit: a finished script answers zero chunks; 10 more calls (~160 steps) cover the success hold
        done_calls = done_calls + 1 if stage.endswith("/done") else 0
        if done_calls >= 10:
            break
    info = last.get("info") or {}
    st = getattr(policy, "episodes", {}).get(str(ep))
    notes = getattr(st, "notes", None)
    try:
        pf = _posefit_notes(policy, trace)
    except Exception as exc:  # noqa: BLE001  (notes are diagnostics: never lose the row for them)
        pf = [f"posefit notes failed: {type(exc).__name__}: {exc}"]
    if pf is not None:
        notes = pf
    return {"task": task, "seed": seed, "success": bool(last.get("success")), "score": round(float(last.get("score") or 0), 1),
            "doneness": last.get("doneness"), "quality": last.get("quality"), "steps": int(last.get("step") or n),
            "calls": n, "done": bool(last.get("done")),
            "act_s": round(act_s, 1), "wall_s": round(time.time() - t0, 1), "end_reason": info.get("end_reason"),
            "protective_stop": info.get("protective_stop"),
            "phase": getattr(st, "phase", None) if pf is None else ("hold" if trace and trace[-1][1].endswith("/done") else trace[-1][1] if trace else None),
            "stage_trace": trace[-40:],
            "notes": list(notes) if notes is not None else None,
            "safety_peaks": {k: round(v, 1) for k, v in peaks.items()}, "safety_peak_step": peak_step,
            "safety_peak_stage": peak_stage, "force_trace": force_trace,
            "speed_scaled": info.get("speed_scaled")}


# RC_EVAL_GPU="" runs on CPU containers (osmesa rendering, CPU torch: identical scores, slower): more cores and a
# longer timeout there (RC_COV_CPU, default 4 with a GPU / 8 without).
CPU = float(os.environ.get("RC_COV_CPU", "4" if EVAL_GPU else "8"))


@app.function(cpu=CPU, memory=32768, timeout=3600 if EVAL_GPU else 10800, gpu=EVAL_GPU or None,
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
        return [{"key": ep["key"], "error": "engine not ready", "engine_log": tail} for ep in episodes]
    sys.path.insert(0, "/repo")
    rows = []
    policy, load_s = None, 0.0
    try:
        for ep in episodes:
            try:
                if policy is None:
                    t = time.time()
                    policy = _load_policy(entry)
                    _instrument(policy)
                    load_s = round(time.time() - t, 1)
                row = _play(policy, 8090, ep["task_id"], ep["seed"], ep["profile"])
            except Exception as exc:  # one crash loses one episode; start the next from a fresh policy
                import traceback
                row = {"task": ep["task_id"], "seed": ep["seed"], "error": f"{type(exc).__name__}: {exc}"[:500],
                       "traceback": traceback.format_exc()[-1500:]}
                policy = None
            row["key"] = ep["key"]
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
            real[(r["task"], r["seed"], r.get("profile"))] = r   # the last draw of (task, seed, profile) is the episode
    for r in rows:
        prof = next((e["profile"] or "public") for e in episodes if e["key"] == r["key"])
        r["real"] = real.get((r.get("task"), r.get("seed"), prof))
        r["container_startup_s"] = round(t_ready - t_start, 1)
    return rows


def build_episodes(cells: list[dict], profiles: set[str], only: set[str] | None, seed_offset: int = 0,
                   min_weight: float = 0.0) -> list[dict]:
    eps = []
    for c in sorted(cells, key=lambda c: -c["weight"]):   # likely-hidden families first (interim rows)
        if (only and c["cell"] not in only) or c["weight"] < min_weight:
            continue
        for prof, seeds in (("eval", c["seeds_eval"]), ("public", c["seeds_public"])):
            if prof not in profiles:
                continue
            for s in (s + seed_offset for s in seeds):
                eps.append({"key": f"{c['cell']}:{s}:{prof}", "cell": c["cell"], "task_id": c["cell"], "seed": s,
                            "profile": "eval" if prof == "eval" else ""})
    return eps


def chunk(eps: list[dict], per: int) -> list[list[dict]]:
    """Consecutive groups of <= per episodes and <= MAX_TASKS distinct cells (a cell's episodes stay together)."""
    out, cur, cur_cells = [], [], []
    by_cell: dict[str, list[dict]] = {}
    for e in eps:
        by_cell.setdefault(e["cell"], []).append(e)
    for cell, group in by_cell.items():
        if cur and (len(cur) + len(group) > per or len(cur_cells) + 1 > MAX_TASKS):
            out.append(cur)
            cur, cur_cells = [], []
        cur += group
        cur_cells.append(cell)
    if cur:
        out.append(cur)
    return out


@app.local_entrypoint()
def main(out: str, entry: str = "policy.router:RouterPolicy", per_container: int = 24, only: str = "",
         profiles: str = "eval,public", seed_offset: int = 0, min_weight: float = 0.0, keys: str = ""):
    cells = json.loads((COV / "cells.json").read_text())
    want = set(only.split(",")) if only else None
    eps = build_episodes(cells, set(profiles.split(",")), want, seed_offset, min_weight)
    if keys:   # exact starts, '<cell>:<seed>:<eval|public>' (e.g. re-running rows of an earlier table)
        ks = set(keys.split(","))
        eps = [e for e in eps if e["key"] in ks]
    jobs = chunk(eps, per_container)
    profile_doc = json.loads(WIDE_EVAL.read_text())
    outp = Path(os.path.expanduser(out))
    outp.mkdir(parents=True, exist_ok=True)
    (outp / "meta.json").write_text(json.dumps({"entry": entry, "harness": str(HERE), "weights": str(WEIGHTS),
                                                "gpu": EVAL_GPU, "extra_env": EXTRA_ENV, "n": len(eps),
                                                "containers": len(jobs), "max_containers": MAX_CONTAINERS,
                                                "seed_offset": seed_offset, "min_weight": min_weight, "profiles": profiles,
                                                "eval_profile": profile_doc,
                                                "started": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1))
    print(f"{len(eps)} episodes of {len({e['cell'] for e in eps})} cells in {len(jobs)} containers "
          f"(<= {MAX_CONTAINERS} at once) -> {outp / 'rows.jsonl'}", flush=True)
    args = []
    for c in jobs:
        tasks = {e["task_id"]: json.loads((COV / "tasks" / f"{e['task_id']}.json").read_text()) for e in c}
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
