"""Paired 40-start Modal GPU A/B of bolt_press_v4 on exact e17c (49ca324d7f): fixture 900:920 + jl_fixture 20 eval."""
from __future__ import annotations
import json, os, subprocess, sys, time, urllib.request
from pathlib import Path
import modal

CACHE = Path("/Users/keanu/.cache/keanudevin-audit")
JL_DIR = Path("/Users/keanu/hackathons/aienginerobot/experiments/judgelike")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libgles2", "openssl")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", "mujoco==4.0.1", "numpy==2.2.6",
                 "pillow==13.0.0", "ultralytics==8.4.216", "opencv-python-headless==4.13.0.92",
                 "scipy==1.18.1", "httpx==0.28.1")
    .env({"YOLO_OFFLINE": "1", "YOLO_CONFIG_DIR": "/tmp/ultralytics",
          "NVIDIA_DRIVER_CAPABILITIES": "all", "MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl"})
)
if CACHE.is_dir():
    image = (
        image.add_local_dir(str(CACHE / "pack/reality-check-practice/engine/rc_engine"), "/pack/engine/rc_engine", ignore=["__pycache__"])
        .add_local_dir(str(CACHE / "rc-policy-top/opt/venv/lib/python3.12/site-packages"), "/runtime_site", ignore=["__pycache__"])
        .add_local_dir(str(CACHE / "chk-e17c/policy"), "/pub-base/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "chk-e17c/manifest.json"), "/pub-base/manifest.json")
        .add_local_dir(str(CACHE / "chk-e17c-hp4/policy"), "/pub-hp4/policy", ignore=["__pycache__"])
        .add_local_file(str(CACHE / "chk-e17c-hp4/manifest.json"), "/pub-hp4/manifest.json")
        .add_local_dir(str(CACHE / "chk-v2w"), "/weights")
        .add_local_dir(str(JL_DIR / "tasks"), "/jl_practice")
    )

app = modal.App("keanugemini-bolt-press-v4-e17c", image=image)

def _post(port, path, body):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r: return json.load(r)

@app.function(gpu=["L40S", "A10G", "L4", "A100", "T4"], timeout=900, cpu=4)
def eval_batch(mode: str, suite: str, items: list[tuple[str, int]]) -> list[dict]:
    os.environ["RC_WEIGHTS_DIR"] = "/weights"
    sys.path[:0] = ["/pack/engine", "/runtime_site", "/pub-base" if mode == "base" else "/pub-hp4"]
    from policy.posefit_policy import PoseFitPolicy
    pol = PoseFitPolicy(); pol.load()
    rows = []
    if suite == "fixture":
        from rc_engine.episode import EpisodeManager
        from rc_engine.tasks import tabletop
        env = tabletop.TabletopEnv("bolt_and_nut_to_fixture")
        mgr = EpisodeManager({"bolt_and_nut_to_fixture": env}, jpeg_quality=90)
        try:
            for _t, seed in items:
                rst = mgr.reset({"task_id": "bolt_and_nut_to_fixture", "seed": seed, "camera_configuration": "three_view", "max_steps": 1200})
                ep_id, obs, step, done = rst["episode_id"], rst["observation"], 0, False
                dh = 0; mc = 0.0; last = {}
                while not done and step < 1200:
                    t0 = time.monotonic()
                    out = pol.act({**obs, "task_id": "bolt_and_nut_to_fixture", "episode_id": ep_id, "step": step})
                    mc = max(mc, time.monotonic() - t0)
                    acts = out["actions"] if out.get("type") == "action_chunk" else [out]
                    for a in acts:
                        if done or step >= 1200: break
                        last = mgr.step({"episode_id": ep_id, "step": step, "action": a})
                        step = int(last["step"]); done = bool(last["done"]); obs = last["observation"]
                    if pol._ctrl and pol._ctrl.stage == "done":
                        dh += len(acts)
                        if dh >= 32: break
                    else: dh = 0
                info = last.get("info") or {}; peaks = info.get("safety_peaks") or {}
                rows.append({"mode": mode, "suite": suite, "seed": seed, "success": bool(last.get("success")),
                             "score": round(float(last.get("score") or 0.0), 3), "steps": step,
                             "protective_stop": info.get("protective_stop"),
                             "tcp_force_n": round(float(peaks.get("tcp_force_n", 0.0)), 1),
                             "over_150n": bool(float(peaks.get("tcp_force_n", 0.0)) > 150.0), "max_call_s": round(mc, 3)})
        finally:
            env.close()
        return rows
    port = 8091
    eng = subprocess.Popen([sys.executable, "-m", "rc_engine", "--port", str(port), "--tasks", "bolt_and_nut_to_fixture", "--task-packs", "/jl_practice"],
                           cwd="/pack/engine", env={**os.environ, "PYTHONPATH": "/pack/engine", "MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl"},
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(90):
            try:
                if json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2)).get("ready"): break
            except Exception: pass
            time.sleep(0.5)
        for task, seed in items:
            rst = _post(port, "/reset", {"task_id": task, "seed": seed, "options": {"profile": "eval"}})
            ep_id, obs, step, done = rst["episode_id"], rst["observation"], 0, False
            dh = 0; mc = 0.0; last = {}
            while not done and step < 1200:
                t0 = time.monotonic()
                out = pol.act({**obs, "task_id": "bolt_and_nut_to_fixture", "episode_id": ep_id, "step": step})
                mc = max(mc, time.monotonic() - t0)
                acts = out["actions"] if out.get("type") == "action_chunk" else [out]
                for a in acts:
                    if done or step >= 1200: break
                    last = _post(port, "/step", {"episode_id": ep_id, "step": step, "action": a})
                    step = int(last["step"]); done = bool(last["done"]); obs = last["observation"]
                if pol._ctrl and pol._ctrl.stage == "done":
                    dh += len(acts)
                    if dh >= 32: break
                else: dh = 0
            info = last.get("info") or {}; peaks = info.get("safety_peaks") or {}
            rows.append({"mode": mode, "suite": suite, "seed": seed, "success": bool(last.get("success")),
                         "score": round(float(last.get("score") or 0.0), 3), "steps": step,
                         "protective_stop": info.get("protective_stop"),
                         "tcp_force_n": round(float(peaks.get("tcp_force_n", 0.0)), 1),
                         "over_150n": bool(float(peaks.get("tcp_force_n", 0.0)) > 150.0), "max_call_s": round(mc, 3)})
    finally:
        eng.terminate(); eng.wait(timeout=10)
    return rows

@app.local_entrypoint()
def main(out: str = "/Users/keanu/.cache/keanudevin-audit/bolt-press-v4-e17c.json"):
    jl_fix = [(j["task"], int(j["seed"])) for j in json.loads((JL_DIR / "manifest.json").read_text())["jobs"] if j["family"] == "fixture"]
    shards = [
        ("fixture", [("bolt_and_nut_to_fixture", s) for s in range(900, 910)]),
        ("fixture", [("bolt_and_nut_to_fixture", s) for s in range(910, 920)]),
        ("jl_fixture", jl_fix[:10]),
        ("jl_fixture", jl_fix[10:]),
    ]
    jobs = [(mode, suite, items) for mode in ("base", "hp4") for (suite, items) in shards]
    all_rows = [r for batch in eval_batch.starmap(jobs) for r in batch]
    Path(out).write_text(json.dumps(all_rows, indent=2))
    print(f"Saved {len(all_rows)} rows to {out}")
