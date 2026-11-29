"""Why does rc_v1 lose the fixture on some starts? One Modal container: reset each (task, seed, profile), take the
first observation (the arm at the home look pose), and report the fixture keypoints every view sees, the pose
rc_v1's look computes (and at which keypoint confidence), check_retry's guarded fallback, and the engine's true
fixture pose (variation.py's draw, read from the engine's episode). Saves the three views as JPEGs.

  RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-2148 RC_EVAL_GPU=L40S ~/Desktop/hackathons/rc-venv/bin/modal run \
      tools/fixture_diag.py --starts bore_16:0:eval,stand_24:0:eval --out ~/Desktop/hackathons/rc-data/fixture_diag
"""
from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

import modal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modal_eval_cr import image  # noqa: E402  (same image: engine, policy, weights, profiles, practice packs)

app = modal.App("rc-fixture-diag", image=image)


@app.function(cpu=4, memory=8192, timeout=1800, gpu=os.environ.get("RC_EVAL_GPU", "") or None, max_containers=1)
def diag(starts: list) -> list[dict]:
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
def main(starts: str = "bore_16:0:eval", out: str = "~/Desktop/hackathons/rc-data/fixture_diag"):
    jobs = [tuple(s.split(":")) for s in starts.split(",")]
    rows = diag.remote([(t, int(s), p) for t, s, p in jobs])
    d = Path(os.path.expanduser(out))
    d.mkdir(parents=True, exist_ok=True)
    for r in rows:
        for cam, b64 in (r.pop("images", None) or {}).items():
            (d / f"{r['task']}_s{r['seed']}_{r['profile']}_{cam}.jpg").write_bytes(base64.b64decode(b64))
    (d / "diag.json").write_text(json.dumps(rows, indent=1, default=str))
    for r in rows:
        print(json.dumps({k: r[k] for k in ("task", "seed", "profile", "n_conf", "fixture_pose_by_conf", "fallback",
                                            "fallback_notes")}, default=str))
    print("->", d)
