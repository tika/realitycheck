"""Diagnosis worker for the stack family (tools/stack_diag.py runs it on Modal next to the engine).

Runs the router (or any entry) like tools/run_policy_local.worker, and also asks the engine for its public
showcase pose sample (`render_pose`, world poses of every body; public-visibility tasks only) at every step.
That ground truth is NEVER given to the policy: it is only written into the row, next to what the policy
believed at the same moment:

- `survey`: lean_stack's wrist-survey estimate (washer pick xy, bore seat xyz, fitted fixture pose, the
  leaning-bolt face estimate) with the true washer xy, bores and fixture pose, and the survey JPEG;
- `events`: every change of the delegate's (phase, goal index, Mover stage) with the true washer / target bolt;
- `final`: the washer's centre off the true bore axis, its tilt, the bolt's head and tip.
"""
from __future__ import annotations

import base64
import importlib
import json
import math
import os
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]


def post(port: int, path: str, body: dict) -> dict:
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def _yaw(quat) -> float:
    w, x, y, z = quat
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def _tilt_deg(quat) -> float:
    """Angle of the body's z axis off world z (a washer lying flat: ~0)."""
    w, x, y, z = quat
    zz = 1 - 2 * (x * x + y * y)
    return math.degrees(math.acos(max(-1.0, min(1.0, zz))))


def truth(pose: dict | None, size: int | None) -> dict | None:
    """Fixture pose, true bores, washer and target bolt from a render_pose sample."""
    if not pose:
        return None
    from policy.rc_v1.geometry import fixture_to_world, keypoint_local3
    bodies, parts = pose.get("bodies", {}), pose.get("parts", {})
    out: dict = {}
    fx = bodies.get("fixture")
    if fx:
        fxp = (fx[0], fx[1], _yaw(fx[3:7]))
        out["fixture"] = [round(v, 5) for v in fxp]
        out["bores"] = {n: fixture_to_world(keypoint_local3(f"bore_m{n}"), *fxp)[:2].round(5).tolist() for n in (24, 30)}
    bolt_id = {24: "bolt_m24x70", 30: "bolt_m30x100"}.get(size)
    for body, (pid, _mat) in parts.items():
        b = bodies.get(body)
        if not b:
            continue
        if pid == "washer_m33":
            out["washer"] = [round(v, 5) for v in b[:3]]
            out["washer_tilt_deg"] = round(_tilt_deg(b[3:7]), 2)
        elif pid == bolt_id:
            out["bolt"] = [round(v, 5) for v in b[:3]]
            out["bolt_quat"] = [round(v, 4) for v in b[3:7]]
    if "washer" in out and "bores" in out and size in (24, 30):
        out["washer_off_bore_mm"] = round(1000 * float(np.linalg.norm(np.subtract(out["washer"][:2], out["bores"][size]))), 1)
    return out


def _inner(policy, ep: str):
    """(owner, the delegate's own episode state) for a routed episode, else (owner, rc_v1 state)."""
    fe = getattr(policy, "episodes", {}).get(ep)
    if fe is None:
        return None, None
    owner = getattr(fe, "owner", None)
    if owner is None:   # rc_v1 itself (the router stores its EpisodeState there)
        return "rc_v1", fe if not isinstance(fe, str) else policy.rc.episodes.get(ep)
    d = policy.delegates.get(owner)
    return owner, (d.delegate.episodes.get(ep) if d is not None else None)


def worker(args):
    port, jobs, entry, profile, max_steps, record, env = args
    for k, v in (env or {}).items():
        os.environ[k] = str(v)
    sys.path.insert(0, str(REPO))
    mod, cls = entry.split(":")
    policy = getattr(importlib.import_module(mod), cls)()
    policy.load()
    if os.environ.get("DIAG_LEAN_PLAN0") == "1":
        # Measurement only, as natalie/router-robust-routing's RC_LEAN_STACK_PLAN=0: lean_stack never starts its
        # wrist-survey washer plan, the episode runs its own rc_v1 path (goal pictures + the bundle's stack_hk).
        for d in getattr(policy, "delegates", {}).values():
            if hasattr(type(d.delegate), "_stack_size"):
                type(d.delegate)._stack_size = lambda self, goals, obs: None
    # Record what the stack delegate saw at its survey (estimates only; the policy itself is unchanged).
    for d in getattr(policy, "delegates", {}).values():
        klass = type(d.delegate)
        if not hasattr(klass, "_observe_stack") or getattr(klass, "_diag_wrapped", False):
            continue
        orig = klass._observe_stack

        def observed(self, st, image, q, orig=orig):
            import cv2
            out = orig(self, st, image, q)
            fe = st.goals[1].get("face_estimate") if len(st.goals) > 1 else None
            st.diag_survey = {
                "washer_est": np.asarray(out[0], float).round(5).tolist(),
                "seat_est": np.asarray(out[1], float).round(5).tolist(),
                "fixture_est": [round(float(v), 5) for v in st.fixture] if getattr(st, "fixture", None) is not None else None,
                "bores_est": getattr(st, "diag_bores", None),
                "face_est": None if fe is None else {"head": np.round(fe[0], 4).tolist(), "tip": np.round(fe[1], 4).tolist(),
                                                     "score": round(fe[2], 3)},
                "q": np.asarray(q, float).round(5).tolist(),
                "jpeg": base64.b64encode(cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]).decode(),
            }
            return out
        klass._observe_stack = observed
        klass._diag_wrapped = True
    rows = []
    for task, seed in jobs:
        size = 24 if "24" in task else 30 if "30" in task else None
        body = {"task_id": task, "seed": seed}
        if profile:
            body["options"] = {"profile": profile}
        t0 = time.time()
        r = post(port, "/reset", body)
        ep, obs = r["episode_id"], r["observation"]
        n, held, last, frames, events, key0 = 0, 0, {}, [], [], None
        survey_truth = None
        peaks: dict = {}
        first_truth = None
        first_views: dict = {}
        for _ in range(max_steps):
            env_obs = {**obs, "episode_id": ep, "step": obs.get("step", n), "task_id": obs.get("task_id", task)}
            action = policy.act(env_obs)
            s = post(port, "/step", {"episode_id": ep, "step": env_obs["step"], "action": action, "render_pose": True})
            n += 1
            pose = s.get("render_pose")
            gt = truth(pose, size)
            if first_truth is None:
                first_truth = gt
                first_views = {"q": env_obs["proprio"]["joint_pos"], "gripper": env_obs["proprio"].get("gripper"),
                               **{f"jpeg_{k}": v for k, v in env_obs["images"].items()}}
            owner, inner = _inner(policy, str(ep))
            if inner is not None:
                mv = getattr(inner, "mover", None)
                stage = None
                if mv is not None and getattr(mv, "stages", None) and not mv.done and mv.i < len(mv.stages):
                    stage = mv.stages[mv.i].name
                sm = getattr(inner, "stack_motion", None)
                smi = getattr(sm, "i", None) if sm is not None and inner.phase == "stack-seat" else None
                key = (str(inner.phase), int(getattr(inner, "gi", 0)), stage, smi)
                if key != key0:
                    events.append({"step": n, "phase": key[0], "gi": key[1], "stage": key[2], "ring_i": key[3],
                                   "washer": (gt or {}).get("washer"), "washer_off_mm": (gt or {}).get("washer_off_bore_mm"),
                                   "bolt": (gt or {}).get("bolt")})
                    key0 = key
                if survey_truth is None and getattr(inner, "diag_survey", None) is not None:
                    survey_truth = gt
                    inner.diag_survey["jpeg_raw"] = env_obs["images"]["wrist"]   # the engine's own JPEG
            if record and n % record == 1 and "observation" in s:
                frames.append({k: s["observation"]["images"][k] for k in ("right", "wrist")})
            for k, v in ((s.get("info") or {}).get("safety_peaks") or {}).items():
                if isinstance(v, (int, float)) and v > peaks.get(k, -1.0):
                    peaks[k] = float(v)
            last = s
            if s.get("done"):
                break
            obs = s["observation"]
            st_now = getattr(policy, "episodes", {}).get(str(ep))
            held = held + 1 if getattr(st_now, "phase", None) == "hold" else 0
            if held >= 60:
                break
        info = last.get("info") or {}
        st = getattr(policy, "episodes", {}).get(str(ep))
        owner, inner = _inner(policy, str(ep))
        final = truth(last.get("render_pose"), size)
        survey = dict(getattr(inner, "diag_survey", None) or {}) if inner is not None else {}
        if survey:
            survey["truth"] = survey_truth
            if survey_truth and "bores" in survey_truth and survey.get("seat_est"):
                survey["seat_err_mm"] = round(1000 * float(np.linalg.norm(np.subtract(survey["seat_est"][:2], survey_truth["bores"][size]))), 1)
            if survey_truth and "washer" in survey_truth and survey.get("washer_est"):
                survey["washer_err_mm"] = round(1000 * float(np.linalg.norm(np.subtract(survey["washer_est"][:2], survey_truth["washer"][:2]))), 1)
            if survey_truth and "fixture" in survey_truth and survey.get("fixture_est"):
                fe_, ft_ = survey["fixture_est"], survey_truth["fixture"]
                survey["fixture_err"] = {"xy_mm": round(1000 * math.hypot(fe_[0] - ft_[0], fe_[1] - ft_[1]), 1),
                                         "yaw_deg": round(math.degrees((fe_[2] - ft_[2] + math.pi) % (2 * math.pi) - math.pi), 2)}
        row = {"task": task, "seed": seed, "success": bool(last.get("success")), "score": round(float(last.get("score") or 0), 1),
               "steps": n, "done": bool(last.get("done")), "wall_s": round(time.time() - t0, 1),
               "end_reason": info.get("end_reason"), "protective_stop": info.get("protective_stop"),
               "phase": getattr(st, "phase", None), "notes": getattr(st, "notes", None),
               "owner": owner, "inner_notes": list(getattr(inner, "notes", []) or []) if inner is not None else None,
               "inner_log": list(getattr(getattr(inner, "mover", None), "log", []) or []) if inner is not None else None,
               "survey": survey, "events": events, "start": first_truth, "first_views": first_views, "final": final,
               "safety_peaks": {k: round(v, 1) for k, v in peaks.items()}}
        if record and frames:
            import io

            from PIL import Image, ImageDraw
            tiles = []
            for i, fr in enumerate(frames):
                a = Image.open(io.BytesIO(base64.b64decode(fr["right"]))).convert("RGB")
                b = Image.open(io.BytesIO(base64.b64decode(fr["wrist"]))).convert("RGB")
                t = Image.new("RGB", (1280, 360)); t.paste(a, (0, 0)); t.paste(b, (640, 0))
                ImageDraw.Draw(t).text((8, 8), f"{task} seed {seed}  step {1 + i * record}", fill=(255, 255, 0))
                tiles.append(t.resize((960, 270)))
            buf = io.BytesIO()
            tiles[0].save(buf, format="GIF", save_all=True, append_images=tiles[1:], duration=120, loop=0)
            row["gif_b64"] = base64.b64encode(buf.getvalue()).decode()
        rows.append(row)
        print(json.dumps({k: row[k] for k in ("task", "seed", "success", "score", "steps", "phase")}
                         | {"seat_err_mm": survey.get("seat_err_mm"), "washer_err_mm": survey.get("washer_err_mm"),
                            "final_washer_off_mm": (final or {}).get("washer_off_bore_mm")}), flush=True)
    return rows
