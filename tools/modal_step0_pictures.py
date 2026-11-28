"""W2: how often would #174's picture veto (build A's RouterPolicy._pictures_agree) have taken an episode away
from the words? Renders only the step-0 observation of practice task starts on Modal (CPU containers, OSMesa;
no episode is played) and runs rc_v1's goal reader on the goal pictures, as the veto did, twice: through the
nominal-calibrated right camera (as #174 did) and with the right camera refined first (RC_READER_RIGHT_REFINE's
calibrate_right). Per start: the parsed goals, the reading, agree / disagree / no read, the family the pictures
show, and the time it took.

Usage (repo root):
  ~/Desktop/hackathons/rc-venv/bin/modal run tools/modal_step0_pictures.py --task stack_24,ring_24 --seeds 0:10 \
      --profiles public,eval --name w2_pictures
Results: ~/Desktop/hackathons/rc-data/modal_eval/<name>/step0.json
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

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libglvnd0")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .env({"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa", "YOLO_OFFLINE": "1",
          "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "4", "RC_WEIGHTS_DIR": "/weights"})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(str(WEIGHTS / "rc_v1"), "/weights/rc_v1")
    .add_local_dir(str(PROFILE), "/profile")
    .add_local_dir(str(PRACTICE), "/practice")
)
app = modal.App("rc-step0-pictures", image=image)


def _post(port, path, body):
    import urllib.request
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def _check(rc, obs, q, parsed, refine):
    """build A's RouterPolicy._pictures_agree, plus the family the pictures show."""
    import time

    import numpy as np
    from policy.rc_v1 import goal_reader as gr
    from policy.rc_v1 import policy as rc_policy
    from policy.rc_v1.perception import decode_jpeg
    from policy.rc_v1.policy import EpisodeState
    from policy.router import family_of
    rc_policy.READER_RIGHT_REFINE = refine
    t0 = time.time()
    scratch = EpisodeState()
    rc._deadline = time.monotonic() + rc.ACT_SOFT_BUDGET_S
    views, cams = rc._look_cameras(scratch, obs, q)
    now = {k: np.ascontiguousarray(v[..., ::-1]) for k, v in views.items()}
    goal = {k: np.ascontiguousarray(decode_jpeg(v)[..., ::-1]) for k, v in obs["goal"].items()}
    reading = gr.read_goals(now, goal, cams, scratch.fixture, order_hint=parsed)
    out = {"refine": refine, "s": round(time.time() - t0, 2), "notes": list(scratch.notes)}
    if not reading:
        return {**out, "agree": None, "what": "no goal read", "pic_family": None}
    ordered = any(g.get("ordered") for g in parsed) or any(g.seat_class == "bolt_through_washer" for g in reading)
    left = [g.as_parser_goal(ordered) for g in reading]
    pic_family = family_of([dict(g) for g in left])
    agree = True
    for word in parsed:
        match = next((p for p in left if rc_policy._fits(word, p)), None)
        if match is None:
            agree = False
            break
        left.remove(match)
    if agree and left:
        agree = False
    return {**out, "agree": agree, "what": gr.describe(reading), "pic_family": pic_family}


@app.function(cpu=8, memory=12288, timeout=3600)
def run(jobs: list) -> list[dict]:
    import shutil
    import subprocess
    import time
    import traceback

    import numpy as np
    os.makedirs("/tmp/pack/profiles", exist_ok=True)
    for t in {j[0] for j in jobs}:
        shutil.copy(f"/practice/{t}.json", f"/tmp/pack/{t}.json")
    shutil.copy("/profile/profiles/eval.json", "/tmp/pack/profiles/eval.json")
    eng = subprocess.Popen([sys.executable, "-m", "rc_engine", "--port", "8090", "--task-packs", "/tmp/pack"],
                           cwd="/engine", stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    for _ in range(240):
        try:
            _post(8090, "/reset", {"task_id": jobs[0][0], "seed": 0})
            break
        except Exception:
            time.sleep(2)
    sys.path.insert(0, "/repo")
    from policy.rc_v1.instructions import parse_goals
    from policy.rc_v1.policy import NataliePolicyV1, supported
    from policy.router import family
    rc = NataliePolicyV1()
    rc.load()
    rows = []
    try:
        for task, seed, profile in jobs:
            body = {"task_id": task, "seed": seed}
            if profile:
                body["options"] = {"profile": profile}
            row = {"task": task, "seed": seed, "profile": profile or "public"}
            try:
                r = _post(8090, "/reset", body)
                obs = {**r["observation"], "episode_id": r["episode_id"], "step": 0, "task_id": task}
                text = str(obs.get("instruction", ""))
                parsed = [g for g in parse_goals(text) if supported(g)]
                q = np.asarray(obs["proprio"]["joint_pos"], float)
                row.update(instruction=text, word_family=family(text),
                           checks=[_check(rc, obs, q, parsed, refine) for refine in (False, True)])
            except Exception as exc:
                row["error"] = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-400:]}"
            print(json.dumps({k: row.get(k) for k in ("task", "seed", "profile", "word_family")}
                             | {"checks": [(c["agree"], c["pic_family"], c["s"]) for c in row.get("checks", [])]}),
                  flush=True)
            rows.append(row)
    finally:
        eng.terminate()
    return rows


@app.local_entrypoint()
def main(task: str = "stack_24", seeds: str = "0:10", profiles: str = "public,eval", per_container: int = 10,
         name: str = "w2_pictures"):
    lo, hi = (int(v) for v in seeds.split(":")[:2])
    jobs = [(t, s, "" if p == "public" else p) for t in task.split(",") for p in profiles.split(",")
            for s in range(lo, hi)]
    chunks = [jobs[i:i + per_container] for i in range(0, len(jobs), per_container)]
    rows = []
    for res in run.map(chunks, return_exceptions=True):
        if isinstance(res, Exception):
            print("container failed:", repr(res)[:300])
            continue
        rows += res
    out = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval")) / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "step0.json").write_text(json.dumps(rows, indent=1, default=str))
    print("->", out / "step0.json", len(rows), "rows")
