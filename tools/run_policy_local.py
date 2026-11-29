"""Run a policy class against local engines the way the judged runner does, and score it.

Each worker owns one engine port and one policy instance; it resets a seed, builds the /act envelope
from the engine's observation, calls policy.act() every step and posts the action to /step until done.

Usage (policy venv; engines running, e.g. the new pack's engine with its always-on protective stop):
  RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights ~/Desktop/hackathons/rc-venv/bin/python tools/run_policy_local.py \
      --entry policy.rc_v1.policy:NataliePolicyV1 --task bolt_to_tray --seeds 900:1000:2 --ports 8091,8092 --out runs/v1
"""
from __future__ import annotations

import argparse
import importlib
import json
import multiprocessing as mp
import os
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def post(port: int, path: str, body: dict) -> dict:
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def worker(args):
    port, jobs, entry, profile, max_steps = args[:5]
    record = args[5] if len(args) > 5 else 0   # keep every Nth step's right + wrist frames as a GIF
    sys.path.insert(0, str(REPO))
    mod, cls = entry.split(":")
    policy = getattr(importlib.import_module(mod), cls)()
    policy.load()
    rows = []
    for task, seed in jobs:
        body = {"task_id": task, "seed": seed}
        if profile:
            body["options"] = {"profile": profile}
        t0 = time.time()
        r = post(port, "/reset", body)
        ep, obs = r["episode_id"], r["observation"]
        act_s, last, n, held = 0.0, {}, 0, 0
        frames = []
        # The engine (rc_engine/episode.py Episode.step) puts the repetition's running safety peaks in every
        # /step reply under info.safety_peaks {tcp_force_n, momentum_kg_m_s, power_w} (tabletop tasks always
        # set them; measured only). Keep the max of each field over the episode and the step it was reached.
        peaks: dict = {}
        peak_step: dict = {}
        for _ in range(max_steps):
            env = {**obs, "episode_id": ep, "step": obs.get("step", n), "task_id": obs.get("task_id", task)}
            t = time.time()
            action = policy.act(env)
            act_s += time.time() - t
            s = post(port, "/step", {"episode_id": ep, "step": env["step"], "action": action})
            n += 1
            if record and n % record == 1 and "observation" in s:
                frames.append({k: s["observation"]["images"][k] for k in ("right", "wrist")})
            last = s
            for k, v in ((s.get("info") or {}).get("safety_peaks") or {}).items():
                if isinstance(v, (int, float)) and v > peaks.get(k, -1.0):
                    peaks[k], peak_step[k] = float(v), n
            if s.get("done"):
                break
            obs = s["observation"]
            # Evaluation shortcut (not the judged runner): a policy that has settled into holding still
            # will not change the outcome, so stop rendering after 60 such steps.
            st_now = getattr(policy, "episodes", {}).get(str(ep))
            held = held + 1 if getattr(st_now, "phase", None) == "hold" else 0
            if held >= 60:
                break
        info = last.get("info") or {}
        st = getattr(policy, "episodes", {}).get(str(ep))
        row = {"task": task, "seed": seed, "success": bool(last.get("success")), "score": round(float(last.get("score") or 0), 1),
               "steps": n, "done": bool(last.get("done")), "act_s": round(act_s, 1), "wall_s": round(time.time() - t0, 1),
               "end_reason": info.get("end_reason"), "protective_stop": info.get("protective_stop"),
               "phase": getattr(st, "phase", None), "notes": getattr(st, "notes", None),
               "stages": getattr(getattr(st, "mover", None), "log", None),
               "safety_peaks": {k: round(v, 1) for k, v in peaks.items()},
               "safety_peak_step": peak_step, "speed_scaled": info.get("speed_scaled")}
        if record and frames:
            import base64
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
        print(json.dumps({k: row[k] for k in ("task", "seed", "success", "score", "steps", "act_s", "end_reason", "phase")}), flush=True)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", default="policy.rc_v1.policy:NataliePolicyV1")
    ap.add_argument("--task", default="bolt_to_tray")
    ap.add_argument("--seeds", default="900:1000:2", help="start:stop[:step]")
    ap.add_argument("--ports", default="8091")
    ap.add_argument("--profile", default="")
    ap.add_argument("--max-steps", type=int, default=1200)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    parts = [int(v) for v in a.seeds.split(":")]
    seeds = list(range(parts[0], parts[1], parts[2] if len(parts) > 2 else 1))
    ports = [int(p) for p in a.ports.split(",")]
    jobs = [[] for _ in ports]
    for i, s in enumerate(seeds):
        jobs[i % len(ports)].append((a.task, s))
    with mp.get_context("spawn").Pool(len(ports)) as pool:
        rows = [r for rs in pool.map(worker, [(p, j, a.entry, a.profile, a.max_steps) for p, j in zip(ports, jobs)]) for r in rs]
    ok = sum(r["success"] for r in rows)
    summary = {"task": a.task, "profile": a.profile or "public", "starts": len(rows), "success": ok,
               "mean_score": round(sum(r["score"] for r in rows) / max(1, len(rows)), 1),
               "protective_stops": sum(1 for r in rows if r["protective_stop"]),
               "max_act_s": max((r["act_s"] for r in rows), default=0)}
    out = Path(os.path.expanduser(a.out))
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, default=str))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
