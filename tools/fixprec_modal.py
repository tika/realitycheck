"""Fixture-precision bench on Modal: PoseFit (or any policy) on fixed (task, seed, profile) starts, judged settings,
with a per-step ground-truth log of the goal parts and the policy's own belief, to split each goal's final
position error into seat perception, in-hand offset and release motion.

  RC_EVAL_GPU=L40S RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-posefit-v2 ~/Desktop/hackathons/rc-venv/bin/modal run \
      tools/fixprec_modal.py --out <dir> --starts bolt_and_nut_to_fixture:900-920:public,bolt_and_nut_to_fixture:900-912:eval \
      [--entry policy.posefit_policy:PoseFitPolicy] [--per-container 4] [--env RC_X=1,RC_Y=2]

Each container starts the organisers' engine (tools/fixprec_engine.py; only logging added) with a pack holding
the practice task JSONs its starts need plus profiles/eval.json (rc-data wide_profile, as tools/leaning_modal.py),
loads the policy ONCE and plays its starts one after another through the HTTP API (action chunks applied by the
engine as judged). Measure-only force/momentum/power, always-on safety box and joint stops. At most
RC_FP_MAX_CONTAINERS (8) containers at once. Writes <out>/rows.jsonl.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import modal
import numpy as np

HERE = Path(__file__).resolve().parents[1]
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
WEIGHTS = Path(os.path.expanduser(os.environ.get("RC_WEIGHTS_DIR", "~/Desktop/hackathons/rc-weights-posefit-v2"))).resolve()
PRACTICE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"))
# Extra task-JSON folders (e.g. tools/coverage/tasks of natalie/coverage-matrix), searched after PRACTICE.
TASK_DIRS = [PRACTICE] + [Path(os.path.expanduser(d)) for d in os.environ.get("RC_FP_TASK_DIRS", "").split(":") if d]


def _task_file(name: str):
    for d in TASK_DIRS:
        if (d / f"{name}.json").exists():
            return d / f"{name}.json"
    return None
WIDE_EVAL = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/wide_profile/profiles/eval.json"))
MAX_STEPS = 1200
EVAL_GPU = os.environ.get("RC_EVAL_GPU", "L40S")
MAX_CONTAINERS = int(os.environ.get("RC_FP_MAX_CONTAINERS", "8"))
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
    .pip_install("imageio==2.34.2", "imageio-ffmpeg==0.5.1")
    .env({**GL, "YOLO_OFFLINE": "1", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2",
          "RC_WEIGHTS_DIR": "/weights"})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(HERE / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(HERE / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_file(str(HERE / "tools" / "fixprec_engine.py"), "/repo/tools/fixprec_engine.py")
)
if WEIGHTS.is_dir():   # the whole folder, as /weights is mounted when judged (root files too)
    image = image.add_local_dir(str(WEIGHTS), "/weights", ignore=[".DS_Store", "* 2.*"])
app = modal.App("rc-fixprec", image=image)


def _post(port: int, path: str, body: dict) -> dict:
    import urllib.request
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def _r(v, k=2):
    return [round(float(x), k) for x in v]


class _Video:
    """RC_FP_VIDEO=1: an mp4 per episode (H.264, ~10 fps of control steps) tiling the left and right tripod views and
    the wrist view as the policy receives them, with the step, the PoseFit stage and the gripper command overlaid."""

    def __init__(self, task: str, seed: int, profile: str, every: int = 2, h: int = 240):
        import imageio
        self.path = f"/tmp/video_{task}_{seed}.mp4"
        self.w = imageio.get_writer(self.path, fps=10, codec="libx264", quality=6, macro_block_size=16)
        self.every, self.h, self.next_t = every, h, 0
        self.title = f"{task} seed {seed} {profile or 'public'}"

    def add(self, obs: dict, step: int, stage: str, grip) -> None:
        if step < self.next_t:
            return
        self.next_t = step + self.every
        import base64
        import io

        import cv2
        from PIL import Image
        tiles = []
        for cam in ("left", "right", "wrist"):
            b64 = (obs.get("images") or {}).get(cam)
            if not b64:
                continue
            im = np.asarray(Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB"))
            w = int(round(im.shape[1] * self.h / im.shape[0]))
            tiles.append(cv2.resize(im, (w, self.h), interpolation=cv2.INTER_AREA))
        if not tiles:
            return
        frame = np.concatenate(tiles, axis=1)
        pad_w = (-frame.shape[1]) % 16
        frame = np.pad(frame, ((32, 8), (0, pad_w), (0, 0)))
        txt = f"{self.title} | step {step} | {stage} | grip {grip}"
        cv2.putText(frame, txt, (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 0), 1, cv2.LINE_AA)
        self.w.append_data(frame)

    def finish(self, last: dict):
        import base64
        try:
            self.w.close()
            return base64.b64encode(open(self.path, "rb").read()).decode()
        except Exception:  # noqa: BLE001
            return None


def _belief(policy) -> dict:
    """The policy's current belief (PoseFit): stage, held part and where it thinks it is, the hand."""
    out: dict = {}
    try:
        ctrl, env = getattr(policy, "_ctrl", None), getattr(policy, "_env", None)
        out["stage"] = str(getattr(ctrl, "stage", "") if ctrl is not None else getattr(policy, "_phase", ""))
        if env is not None:
            hp, hr = env._hand_pose()
            out["hand"] = _r(1000 * hp)
            out["hand_R"] = _r(hr.ravel(), 4)
            hp_name = getattr(env, "_held_part", None)
            if hp_name is not None:
                pos, prot = env.part_pose(hp_name)
                out["held_R"] = _r(prot.ravel(), 4)
                out["held"] = str(hp_name)
                out["held_cls"] = str(env._parts[hp_name].part.part_id)
                out["held_xyz"] = _r(1000 * pos)
                loc = getattr(env, "_held_local", None)
                if loc is not None:
                    out["held_local"] = _r(1000 * loc[0])
    except Exception as exc:  # noqa: BLE001
        out["belief_error"] = f"{type(exc).__name__}: {exc}"[:160]
    return out


def _scene_belief(policy) -> dict:
    out: dict = {}
    try:
        env, ctrl = policy._env, policy._ctrl
        out["seats"] = {k: _r([1000 * s.xy[0], 1000 * s.xy[1]]) for k, s in env.seats.items()}
        fp = env.fixture_pose
        out["fixture"] = [round(1000 * fp.x, 2), round(1000 * fp.y, 2), round(float(fp.yaw), 5)]
        out["parts"] = {k: {"cls": str(env._parts[k].part.part_id), "xyz": _r(1000 * v[0])}
                        for k, v in env._part_poses.items()}
        if ctrl is not None:
            out["goals"] = [[str(getattr(g, "part_id", "")), str(getattr(g, "target_seat", ""))]
                            for g in (getattr(ctrl, "detailed_goals", None) or [])]
    except Exception as exc:  # noqa: BLE001
        out["scene_error"] = f"{type(exc).__name__}: {exc}"[:160]
    return out


def _play(policy, port: int, task: str, seed: int, profile: str) -> dict:
    body = {"task_id": task, "seed": seed}
    if profile:
        body["options"] = {"profile": profile}
    t0 = time.time()
    import urllib.error
    for attempt in range(40):   # the engine answers 503 while it still loads a pack task
        try:
            r = _post(port, "/reset", body)
            break
        except urllib.error.HTTPError as exc:
            if exc.code != 503 or attempt == 39:
                raise
            time.sleep(3)
    ep, obs = r["episode_id"], r["observation"]
    act_s, act_max, calls = 0.0, 0.0, 0
    peaks: dict = {}
    beliefs: list = []
    scene = None
    last: dict = {}
    step = 0
    stages: list = []
    vid = _Video(task, seed, profile) if os.environ.get("RC_FP_VIDEO", "") not in ("", "0") else None
    while step < MAX_STEPS:
        env = {**obs, "episode_id": ep, "step": obs.get("step", step), "task_id": obs.get("task_id", task)}
        t = time.time()
        action = policy.act(env)
        dt = time.time() - t
        act_s += dt
        act_max = max(act_max, dt)
        calls += 1
        b = _belief(policy)
        b["t"] = int(env["step"])
        b["grip_cmd"] = round(float((action.get("actions") or [action])[0].get("gripper", 1.0)), 3) \
            if isinstance(action, dict) else None
        beliefs.append(b)
        if scene is None and getattr(policy, "_ctrl", None) is not None:
            scene = _scene_belief(policy)
            scene["t"] = int(env["step"])
        if not stages or stages[-1][1] != b.get("stage"):
            stages.append((int(env["step"]), b.get("stage")))
        s = _post(port, "/step", {"episode_id": ep, "step": env["step"], "action": action})
        last = s
        step = int(s.get("step", step + 1))
        if vid is not None and "observation" in s:
            vid.add(s["observation"], step, b.get("stage", ""), b.get("grip_cmd"))
        for k, v in ((s.get("info") or {}).get("safety_peaks") or {}).items():
            if isinstance(v, (int, float)) and v > peaks.get(k, -1.0):
                peaks[k] = float(v)
        if s.get("done") or (s.get("info") or {}).get("protective_stop"):
            break
        obs = s["observation"]
        ctrl = getattr(policy, "_ctrl", None)
        if ctrl is not None and str(getattr(ctrl, "stage", "")) == "done" and not s.get("done"):
            # PoseFit holds still once done; the engine still needs the success hold, so keep stepping.
            pass
    info = last.get("info") or {}
    ctrl = getattr(policy, "_ctrl", None)
    video_b64 = vid.finish(last) if vid is not None else None
    return {"video_b64": video_b64, "task": task, "seed": seed, "profile": profile or "public", "success": bool(last.get("success")),
            "score": round(float(last.get("score") or 0), 3), "steps": step, "quality": last.get("quality"),
            "quality_limit": last.get("quality_limit"), "act_s": round(act_s, 2), "act_max_s": round(act_max, 3),
            "calls": calls, "wall_s": round(time.time() - t0, 1),
            "protective_stop": info.get("protective_stop"), "safety_peaks": {k: round(v, 1) for k, v in peaks.items()},
            "speed_scaled": info.get("speed_scaled"), "stages": stages[:80],
            "failures": [str(x) for x in (getattr(ctrl, "failures", None) or [])][:20] if ctrl is not None else [],
            "scene": scene, "beliefs": beliefs, "episode_id": ep}


def _join(row: dict, truth_path: str) -> dict:
    """Attach the truth lines at the belief steps (and the last line), compactly."""
    if not os.path.exists(truth_path):
        row["truth_error"] = "no truth file"
        return row
    lines = [json.loads(x) for x in open(truth_path) if x.strip()]
    head = lines[0] if lines and "seats" in lines[0] else {}
    by_t = {ln["t"]: ln for ln in lines[1:]}
    row["true_seats"] = (lines[-1].get("seats") if len(lines) > 1 else None) or head.get("seats")
    row["true_seats_first"] = lines[1].get("seats") if len(lines) > 1 else None
    row["true_seats_draw"] = head.get("seats")
    want = {b["t"] for b in row["beliefs"]}
    # engine step_count after reset is 0; the belief at obs step t sees the state logged at t
    row["truth"] = {str(t): by_t[t]["g"] for t in sorted(want) if t in by_t}
    if len(lines) > 1:
        row["truth_final"] = lines[-1]
    return row


@app.function(cpu=4, memory=32768, timeout=3600, gpu=EVAL_GPU or None, max_containers=MAX_CONTAINERS)
def run(jobs: list, entry: str, env_kv: dict, need_tasks: list) -> list[dict]:
    import subprocess
    import urllib.request
    os.environ.update(env_kv or {})
    os.makedirs("/tmp/pack/profiles", exist_ok=True)
    for name, doc in need_tasks:
        Path(f"/tmp/pack/{name}.json").write_text(json.dumps(doc))
    Path("/tmp/pack/profiles/eval.json").write_text(json.dumps(jobs[0]["eval_profile"]))
    truth = "/tmp/truth"
    cmd = [sys.executable, "/repo/tools/fixprec_engine.py", truth, "--", "--port", "8090", "--task-packs", "/tmp/pack"]
    eng = subprocess.Popen(cmd, cwd="/engine", stdout=open("/tmp/engine.log", "w"), stderr=subprocess.STDOUT,
                           env={**os.environ, "PYTHONPATH": "/engine"})
    ready = False
    for _ in range(300):
        try:
            urllib.request.urlopen("http://127.0.0.1:8090/healthz", timeout=2)
            ready = True
            break
        except Exception:  # noqa: BLE001
            if eng.poll() is not None:
                break
            time.sleep(2)
    if not ready:
        tail = Path("/tmp/engine.log").read_text()[-2000:]
        eng.terminate()
        return [{"key": j["key"], "error": "engine not ready", "engine_log": tail} for j in jobs]
    sys.path.insert(0, "/repo")
    import importlib
    mod, cls = entry.split(":")
    t = time.time()
    policy = getattr(importlib.import_module(mod), cls)()
    policy.load()
    load_s = time.time() - t
    rows = []
    try:
        for j in jobs:
            try:
                row = _play(policy, 8090, j["task"], j["seed"], j["profile"])
                row = _join(row, f"{truth}/{j['task']}__{j['seed']}.jsonl")
                row["key"] = j["key"]
                row["load_s"] = round(load_s, 1)
                rows.append(row)
                print(json.dumps({k: row.get(k) for k in ("key", "success", "score", "steps", "quality", "quality_limit")}),
                      flush=True)
            except Exception as exc:  # noqa: BLE001
                import traceback
                rows.append({"key": j["key"], "task": j["task"], "seed": j["seed"], "profile": j["profile"] or "public",
                             "error": f"{type(exc).__name__}: {exc}"[:500], "tb": traceback.format_exc()[-1500:]})
    finally:
        eng.terminate()
    return rows


def parse_starts(spec: str) -> list[tuple[str, int, str]]:
    out = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        task, seeds, prof = part.split(":")
        if "-" in seeds:
            a, b = seeds.split("-")
            rng = range(int(a), int(b))
        else:
            rng = [int(seeds)]
        out += [(task, s, "" if prof == "public" else prof) for s in rng]
    return out


@app.local_entrypoint()
def main(out: str, starts: str, entry: str = "policy.posefit_policy:PoseFitPolicy", per_container: int = 4,
         env: str = ""):
    os.makedirs(out, exist_ok=True)
    env_kv = dict(kv.split("=", 1) for kv in env.split(",") if "=" in kv)
    eval_doc = json.loads(WIDE_EVAL.read_text())
    eps = parse_starts(starts)
    done = set()
    rows_path = Path(out) / "rows.jsonl"
    if rows_path.exists():
        for ln in rows_path.read_text().splitlines():
            try:
                r = json.loads(ln)
                if "error" not in r:
                    done.add(r["key"])
            except ValueError:
                pass
    jobs_all = []
    for task, seed, prof in eps:
        key = f"{task}:{seed}:{prof or 'public'}"
        if key in done:
            continue
        jobs_all.append({"key": key, "task": task, "seed": seed, "profile": prof, "eval_profile": eval_doc})
    # group by (task, profile) like the judge (one policy per task), chunk to per_container
    groups: dict = {}
    for j in jobs_all:
        groups.setdefault((j["task"], j["profile"]), []).append(j)
    chunks = []
    for _k, js in groups.items():
        for i in range(0, len(js), per_container):
            chunks.append(js[i:i + per_container])
    print(f"[fixprec] {len(jobs_all)} episodes in {len(chunks)} containers (max {MAX_CONTAINERS} at once), env={env_kv}",
          flush=True)
    args = []
    for c in chunks:
        need = sorted({j["task"] for j in c if _task_file(j["task"]) is not None})
        args.append((c, entry, env_kv, [(n, json.loads(_task_file(n).read_text())) for n in need]))
    (Path(out) / "meta.json").write_text(json.dumps({"starts": starts, "entry": entry, "env": env_kv,
                                                     "weights": str(WEIGHTS), "gpu": EVAL_GPU,
                                                     "time": time.strftime("%Y-%m-%d %H:%M:%S")}))
    with open(rows_path, "a") as fh:
        for res in run.starmap(args, return_exceptions=True, order_outputs=False):
            if isinstance(res, Exception):
                print("[fixprec] container failed:", repr(res)[:300], flush=True)
                continue
            for r in res:
                vb = r.pop("video_b64", None)
                if vb:
                    import base64
                    vd = Path(out) / "videos"
                    vd.mkdir(exist_ok=True)
                    (vd / (r["key"].replace(":", "_") + ".mp4")).write_bytes(base64.b64decode(vb))
                fh.write(json.dumps(r) + "\n")
                fh.flush()
                print(json.dumps({k: r.get(k) for k in ("key", "success", "score", "steps", "quality", "quality_limit",
                                                          "error")}), flush=True)
