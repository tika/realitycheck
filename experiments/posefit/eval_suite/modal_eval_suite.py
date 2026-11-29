"""24-GPU Parallel Modal Red-Team Eval Suite for PoseFit (100% obs-only, zero shortcuts).

Features:
  - Evaluates all 24 tasks (6 core + 18 original red-team hidden-style tasks) across N seeds
    in parallel on Modal GPUs (one GPU per task = 24 GPUs in parallel!).
  - Supports `RC_SAFETY_STOP=enforce` (default ON — catches real >150 N TCP force / speed / J3 stops!)
  - Reports per-task finishes, mean score, worst-goal Q, fixture error (mm/deg), steps,
    `/act` wall time, protective stops, and max TCP force (N).
  - Seed-for-seed Paired A/B regression gate (`--compare baseline.json`).
  - Automatically records 3-cam MP4 videos + diagnostics of the worst failures straight into
    `experiments/posefit/runs/` for the Visual Run Inspector!

Usage:
  modal run experiments/posefit/eval_suite/modal_eval_suite.py --n-seeds 4
  modal run experiments/posefit/eval_suite/modal_eval_suite.py --n-seeds 4 --weights-subpath track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60
  modal run experiments/posefit/eval_suite/modal_eval_suite.py --n-seeds 4 --compare /tmp/eval_suite_baseline.json
"""
from __future__ import annotations

import base64
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import modal

SUITE_DIR = Path(__file__).resolve().parent
REPO_ROOT = SUITE_DIR.parent.parent.parent
RC_ENV_ROOT = Path("/Users/tika/Developer/reality-check-env")

app = modal.App("rc-posefit-eval-suite")
volume = modal.Volume.from_name("rc-workspace", create_if_missing=True)
WORKSPACE_DIR = "/workspace"

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install(
        "libegl1",
        "libgl1",
        "libglx-mesa0",
        "libgl1-mesa-dri",
        "libglib2.0-0",
        "libgomp1",
        "ffmpeg",
    )
    .uv_pip_install(
        "mujoco==4.0.1",
        "ultralytics>=8.3.0",
        "opencv-python-headless",
        "pillow==13.0.0",
        "scipy",
    )
    .env(
        {
            "MUJOCO_GL": "egl",
            "NVIDIA_DRIVER_CAPABILITIES": "all",
            "YOLO_CONFIG_DIR": "/tmp/ultralytics",
            "MPLCONFIGDIR": "/tmp/matplotlib",
            "PYTHONUNBUFFERED": "1",
        }
    )
    .add_local_dir(str(RC_ENV_ROOT / "engine" / "rc_engine"), remote_path="/opt/rc_engine_pkg/rc_engine")
    .add_local_dir(str(RC_ENV_ROOT / "starter" / "rc_sdk" / "rc_sdk"), remote_path="/opt/rc_sdk_pkg/rc_sdk")
    .add_local_dir(
        str(REPO_ROOT),
        remote_path="/opt/repo",
        ignore=[".git", ".venv", "__pycache__", "*.pyc", "experiments/sam3", "experiments/posefit/runs"],
    )
)


@app.function(image=image, timeout=300, volumes={WORKSPACE_DIR: volume})
def cache_hf_weights(hf_repo: str, hf_rev: str) -> str:
    """Download public HF weights snapshot once onto rc-workspace so all 24 GPUs share it."""
    import urllib.request

    rev = hf_rev or "main"
    snap_rel = f"hf-snapshots/{hf_repo.replace('/', '__')}_{rev[:10]}"
    snap_dir = Path(WORKSPACE_DIR) / snap_rel
    snap_dir.mkdir(parents=True, exist_ok=True)
    api_url = f"https://huggingface.co/api/models/{hf_repo}/tree/{rev}?recursive=1"
    with urllib.request.urlopen(api_url, timeout=30) as resp:
        tree = json.loads(resp.read().decode("utf-8"))
    for item in tree:
        if item.get("type") != "file":
            continue
        rel = item["path"]
        dst = snap_dir / rel
        if not dst.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            url = f"https://huggingface.co/{hf_repo}/resolve/{rev}/{rel}"
            urllib.request.urlretrieve(url, str(dst))
    volume.commit()
    return snap_rel


@app.function(image=image, gpu="T4", timeout=900, volumes={WORKSPACE_DIR: volume})
def eval_one_task(
    task_label: str,
    group: str,
    task_spec: Any,
    seeds: list[int],
    weights_subpath: str,
    enforce_safety: bool = True,
    record_failures: int = 1,
    max_steps: int = 1200,
    git_repo: str = "",
    git_rev: str = "",
    entry_point: str = "policy.posefit_policy:PoseFitPolicy",
    run_tag: str = "suite_obs",
) -> dict[str, Any]:
    """Run 100% obs-only policy on one task across `seeds`; auto-record up to `record_failures` MP4s."""
    import importlib
    import shutil
    import urllib.request
    import zipfile

    volume.reload()
    sys.path.insert(0, "/opt/rc_sdk_pkg")
    sys.path.insert(0, "/opt/rc_engine_pkg")

    if git_repo:
        repo_dir = Path("/tmp/ext_policy_repo")
        if repo_dir.exists():
            shutil.rmtree(repo_dir)
        repo_dir.mkdir(parents=True, exist_ok=True)
        base_url = git_repo.removesuffix(".git").rstrip("/")
        ref = git_rev or "main"
        zip_path = Path("/tmp/ext_policy_repo.zip")
        urllib.request.urlretrieve(f"{base_url}/archive/{ref}.zip", str(zip_path))
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(repo_dir)
        roots = [p for p in repo_dir.iterdir() if p.is_dir()]
        code_root = roots[0] if len(roots) == 1 else repo_dir
        sys.path.insert(0, str(code_root))
    else:
        sys.path.insert(0, "/opt/repo")

    if enforce_safety:
        os.environ["RC_SAFETY_STOP"] = "enforce"
    else:
        os.environ["RC_SAFETY_STOP"] = "measure"
    os.environ["RC_WEIGHTS_DIR"] = f"{WORKSPACE_DIR}/{weights_subpath}"

    import cv2
    import numpy as np
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TableTask, TabletopEnv, load_task_file

    mod_name, attr_name = entry_point.split(":", 1)
    pol_cls = getattr(importlib.import_module(mod_name), attr_name)

    if isinstance(task_spec, dict):
        task_obj = TableTask.from_json(task_spec, default_visibility="hidden")
    elif isinstance(task_spec, str) and task_spec.endswith(".json"):
        rel = task_spec.split("experiments/posefit/", 1)[-1]
        task_obj = load_task_file(Path("/opt/repo/experiments/posefit") / rel, default_visibility="hidden")
    else:
        task_obj = task_spec

    env = TabletopEnv(task_obj)
    env.render = True
    pol = pol_cls()
    t_load0 = time.monotonic()
    pol.load()
    load_sec = time.monotonic() - t_load0

    def enc_jpg(rgb):
        ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return base64.b64encode(buf.tobytes()).decode("ascii")

    rows: list[dict[str, Any]] = []
    videos: list[dict[str, Any]] = []

    def run_single(seed: int, save_video: bool = False) -> tuple[dict[str, Any], dict[str, Any] | None]:
        env.render = True
        raw_obs = env.reset(seed)
        instr = env.episode.instruction if env.episode is not None else env.task.instruction
        task_id = env.task.task_id
        run_id = f"{task_label}__s{seed}__{run_tag}"
        goal_jpegs = {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")}

        ff = None
        mp4_path = None
        thumb_bytes = b""
        frame_idx = 0
        stage_events = []
        last_stage = None
        TILE_W, TILE_H, HUD_H = 480, 270, 56
        stride = 4

        if save_video:
            out_dir = Path("/tmp/rec") / run_id
            out_dir.mkdir(parents=True, exist_ok=True)
            mp4_path = out_dir / "video.mp4"
            ff = subprocess.Popen(
                [
                    "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
                    "-s", f"{TILE_W * 3}x{TILE_H + HUD_H}", "-pix_fmt", "bgr24",
                    "-r", "20", "-i", "-",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "24",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(mp4_path),
                ],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

        def write_frame(obs_raw, step_i: int, st: str, score: float):
            nonlocal frame_idx, thumb_bytes
            tiles = []
            for cn in ("left", "right", "wrist"):
                img = cv2.resize(obs_raw.images[cn][..., ::-1], (TILE_W, TILE_H), interpolation=cv2.INTER_AREA)
                cv2.rectangle(img, (0, 0), (110, 22), (18, 18, 22), -1)
                cv2.putText(img, cn.upper(), (8, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (235, 235, 240), 1, cv2.LINE_AA)
                tiles.append(img)
            row = np.hstack(tiles)
            hud = np.full((HUD_H, TILE_W * 3, 3), (22, 24, 30), dtype=np.uint8)
            line1 = f"[{task_label}] seed={seed} enforce={enforce_safety} step={step_i:4d}/{max_steps} stage={st} score={score:.1f}"
            line2 = f"instr: {instr[:115]}"
            cv2.putText(hud, line1, (14, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (240, 242, 248), 1, cv2.LINE_AA)
            cv2.putText(hud, line2, (14, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (165, 175, 190), 1, cv2.LINE_AA)
            ff.stdin.write(np.vstack([row, hud]).tobytes())
            if frame_idx == 0:
                ok, tb = cv2.imencode(".jpg", cv2.resize(row, (720, 135)), [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                thumb_bytes = tb.tobytes()
            frame_idx += 1

        step = 0
        act_wall = 0.0
        res = None
        t0 = time.monotonic()
        while step < max_steps:
            obs_dict = {
                "schema_version": 3,
                "episode_id": run_id,
                "step": step,
                "task_id": task_id,
                "instruction": instr,
                "images": {k: enc_jpg(raw_obs.images[k]) for k in ("wrist", "left", "right")},
                "goal": goal_jpegs,
                "proprio": {
                    "joint_pos": [float(x) for x in raw_obs.joint_pos],
                    "joint_vel": [float(x) for x in raw_obs.joint_vel],
                    "gripper": float(raw_obs.gripper),
                    "ee_pos": [float(x) for x in raw_obs.ee_pos],
                    "ee_quat": [float(x) for x in raw_obs.ee_quat],
                },
            }
            ta = time.monotonic()
            act = pol.act(obs_dict)
            act_wall += time.monotonic() - ta
            acts = act["actions"] if act.get("type") == "action_chunk" else [act]
            for idx, item in enumerate(acts):
                need_render = (idx == len(acts) - 1) or (save_video and step % stride == 0) or (step + 1 >= max_steps)
                env.render = need_render
                res = env.step(JointDelta(values=tuple(float(v) for v in item["values"]), gripper=float(item["gripper"])))
                raw_obs = res.obs
                _ctrl = getattr(pol, "_ctrl", None)
                st = _ctrl.stage if _ctrl is not None else str(getattr(pol, "_phase", "run"))
                if save_video:
                    if st != last_stage:
                        stage_events.append({"stage": st, "step": step, "video_sec": round(frame_idx / 20.0, 2)})
                        last_stage = st
                    if need_render and (step % stride == 0 or res.done):
                        write_frame(raw_obs, step, st, float(res.score))
                step += 1
                if res.done or step >= max_steps:
                    break
            if res is not None and res.done:
                break

        if ff is not None:
            ff.stdin.close()
            ff.wait()

        ev = env.evaluate()
        gt_fix = env.fixture_pose
        _penv = getattr(pol, "_env", None)
        _ctrl = getattr(pol, "_ctrl", None)
        est_fix = getattr(_penv, "fixture_pose", None) if _penv is not None else None
        fix_mm = math.hypot(est_fix.x - gt_fix.x, est_fix.y - gt_fix.y) * 1e3 if est_fix is not None else -1.0
        fix_deg = abs((math.degrees(est_fix.yaw - gt_fix.yaw) + 180) % 360 - 180) if est_fix is not None else -1.0
        q_vals = [float(getattr(g, "quality", 0.0)) for g in ev.goals]
        worst_q = min(q_vals) if q_vals else 0.0
        disc = [(k, tp.part.part_id) for k, tp in _penv._parts.items()] if _penv is not None and hasattr(_penv, "_parts") else []
        routed = [(g.part_id, g.target_seat, g.on or "", g.pose or "") for g in _ctrl.detailed_goals] if _ctrl is not None and hasattr(_ctrl, "detailed_goals") else []

        row_out = {
            "task": task_label,
            "group": group,
            "seed": seed,
            "success": bool(res.success) if res is not None else False,
            "score": round(float(res.score) if res is not None else 0.0, 2),
            "worst_q": round(worst_q, 3),
            "steps": step,
            "act_sec": round(act_wall, 2),
            "fix_mm": round(fix_mm, 2),
            "fix_deg": round(fix_deg, 2),
            "pstop": env.protective_stop,
            "max_tcp_force_n": round(float(env.safety_peaks.get("tcp_force_n", 0.0)), 1),
            "goals_met": [bool(g.met) for g in ev.goals],
            "decoys_clear": bool(ev.decoys_clear),
            "stage": _ctrl.stage if _ctrl is not None else str(getattr(pol, "_phase", "run")),
            "discovered": disc,
            "routed": routed,
            "instruction": instr,
        }

        vid_out = None
        if save_video and mp4_path is not None:
            _INSPECTOR_TASK_NAMES = {
                "P1": "bolt_to_tray",
                "P2": "bolt_and_nut_to_fixture",
                "H1": "h1_washer_bolt_stack",
                "H2": "h2_washer_on_bolt",
                "H3": "h3_stand_bolt_tray",
                "H4": "h1_m24_and_m36",
            }
            meta = {
                "run_id": run_id,
                "task": _INSPECTOR_TASK_NAMES.get(task_label, task_label),
                "task_code": task_label[:4],
                "task_title": f"{task_label} ({group})",
                "mode": run_tag,
                "shortcuts": [],
                "seed": seed,
                "variant": f"disc={len(disc)} routed={len(routed)} pstop={env.protective_stop}",
                "success": row_out["success"],
                "score": row_out["score"],
                "steps": step,
                "max_steps": max_steps,
                "wall_sec": round(time.monotonic() - t0, 1),
                "act_wall_sec": row_out["act_sec"],
                "goals": {f"g{i}": bool(g.met) for i, g in enumerate(ev.goals)},
                "decoys_clear": row_out["decoys_clear"],
                "protective_stop": row_out["pstop"],
                "peak_tcp_force_n": row_out["max_tcp_force_n"],
                "timeouts": list(_ctrl.failures) if _ctrl is not None and hasattr(_ctrl, "failures") else [],
                "stage_events": stage_events,
                "diagnostics": [
                    {
                        "part": "fixture", "part_id": "cyan_fixture", "camera": "wrist_survey",
                        "state": "fixed", "pos_err_mm": row_out["fix_mm"], "yaw_err_deg": row_out["fix_deg"],
                        "note": f"routed={routed}",
                    }
                ],
                "video": "video.mp4",
                "thumb": "thumb.jpg",
            }
            vid_out = {
                "run_id": run_id,
                "meta": meta,
                "mp4": mp4_path.read_bytes(),
                "thumb": thumb_bytes,
            }
        return row_out, vid_out

    for s in seeds:
        r, _ = run_single(s, save_video=False)
        rows.append(r)

    # Auto-record up to `record_failures` worst failing seeds into Visual Run Inspector format
    if record_failures > 0:
        failing = sorted([r for r in rows if not r["success"]], key=lambda x: x["score"])[:record_failures]
        for fr in failing:
            _, vid = run_single(fr["seed"], save_video=True)
            if vid is not None:
                videos.append(vid)

    return {"task": task_label, "group": group, "rows": rows, "videos": videos, "load_sec": round(load_sec, 2)}


@app.local_entrypoint()
def main(
    n_seeds: int = 4,
    weights_subpath: str = "track_b_rgb_perception/models_v2/yolo11s-seg_img960_mr4_ep60",
    enforce_safety: bool = True,
    record_failures: int = 1,
    out: str = "/tmp/eval_suite_results.json",
    compare: str = "",
    git_repo: str = "",
    git_rev: str = "",
    hf_weights_repo: str = "",
    hf_weights_rev: str = "",
    entry_point: str = "policy.posefit_policy:PoseFitPolicy",
    run_tag: str = "suite_obs",
) -> None:
    import numpy as np

    sys.path.insert(0, str(SUITE_DIR))
    from suite_tasks import all_suite_tasks

    if hf_weights_repo:
        print(f"Caching HF snapshot {hf_weights_repo}@{hf_weights_rev or 'main'} onto rc-workspace...")
        weights_subpath = cache_hf_weights.remote(hf_weights_repo, hf_weights_rev)
        print(f"Cached at /workspace/{weights_subpath}")

    tasks = all_suite_tasks()
    seeds = [100 + i for i in range(n_seeds)]
    jobs = [
        (lbl, grp, spec, seeds, weights_subpath, enforce_safety, record_failures, 1200, git_repo, git_rev, entry_point, run_tag)
        for lbl, grp, spec in tasks
    ]
    print(f"=== Running {len(tasks)} tasks x {n_seeds} seeds = {len(tasks) * n_seeds} 100% obs-only episodes across {len(jobs)} Modal GPUs ===")
    print(f"    entry={entry_point} | repo={git_repo or 'local'}@{git_rev or 'HEAD'} | weights={weights_subpath} | RC_SAFETY_STOP={'enforce' if enforce_safety else 'measure'}")

    t0 = time.monotonic()
    all_rows: list[dict[str, Any]] = []
    runs_dir = REPO_ROOT / "experiments" / "posefit" / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    saved_vids = 0

    for batch in eval_one_task.starmap(jobs):
        all_rows.extend(batch["rows"])
        for v in batch["videos"]:
            d = runs_dir / v["run_id"]
            d.mkdir(parents=True, exist_ok=True)
            (d / "video.mp4").write_bytes(v["mp4"])
            if v["thumb"]:
                (d / "thumb.jpg").write_bytes(v["thumb"])
            (d / "run.json").write_text(json.dumps(v["meta"], indent=2))
            saved_vids += 1

    wall = time.monotonic() - t0
    print(f"\n{'Task':<32} {'Grp':<7} {'Pass':>6} {'Score':>7} {'Q':>5} {'FixMM':>6} {'Steps':>6} {'ActS':>5} {'PStop':>5} {'MaxF':>6}")
    print("-" * 102)

    task_means: dict[str, float] = {}
    for lbl, grp, _ in tasks:
        sub = [r for r in all_rows if r["task"] == lbl]
        ok = sum(r["success"] for r in sub)
        sc = float(np.mean([r["score"] for r in sub]))
        q = float(np.mean([r["worst_q"] for r in sub]))
        fmm = float(np.median([r["fix_mm"] for r in sub if r["fix_mm"] >= 0])) if any(r["fix_mm"] >= 0 for r in sub) else -1.0
        st = float(np.mean([r["steps"] for r in sub]))
        ac = float(np.max([r["act_sec"] for r in sub]))
        ps = sum(1 for r in sub if r["pstop"] is not None)
        mf = max(r["max_tcp_force_n"] for r in sub)
        task_means[lbl] = sc
        print(f"{lbl:<32} {grp:<7} {ok:>2d}/{len(sub):<3d} {sc:>7.2f} {q:>5.2f} {fmm:>6.1f} {st:>6.0f} {ac:>5.1f} {ps:>5d} {mf:>6.0f}")

    core_w = (task_means["P1"] + task_means["P2"] + 1.5 * (task_means["H1"] + task_means["H2"] + task_means["H3"] + task_means["H4"])) / 8.0
    rt_rows = [r for r in all_rows if r["group"] == "redteam"]
    rt_mean = float(np.mean([r["score"] for r in rt_rows]))
    rt_ok = sum(r["success"] for r in rt_rows)
    tot_ok = sum(r["success"] for r in all_rows)
    tot_ps = sum(1 for r in all_rows if r["pstop"] is not None)
    over_150 = sum(1 for r in all_rows if r["max_tcp_force_n"] > 150.0)

    print("-" * 102)
    print(f"CORE-6 WEIGHTED : {core_w:.2f}")
    print(f"REDTEAM-18 MEAN : {rt_mean:.2f} ({rt_ok}/{len(rt_rows)} pass)")
    print(f"ALL-24 TOTAL    : {tot_ok}/{len(all_rows)} pass ({100.0 * tot_ok / len(all_rows):.1f}%) | PStops={tot_ps} | >150N={over_150} | Wall={wall:.1f}s | Failure MP4s saved={saved_vids}")

    payload = {
        "weights_subpath": weights_subpath,
        "enforce_safety": enforce_safety,
        "core6_weighted": round(core_w, 2),
        "redteam18_mean": round(rt_mean, 2),
        "total_pass": tot_ok,
        "total_eps": len(all_rows),
        "total_pstops": tot_ps,
        "over_150n": over_150,
        "rows": all_rows,
    }
    Path(out).write_text(json.dumps(payload, indent=2))
    print(f"Saved full JSON to {out}")

    if compare and Path(compare).is_file():
        base = json.loads(Path(compare).read_text())
        bmap = {(r["task"], r["seed"]): r for r in base["rows"]}
        gained, lost = [], []
        for r in all_rows:
            br = bmap.get((r["task"], r["seed"]))
            if br is None:
                continue
            if r["success"] and not br["success"]:
                gained.append((r["task"], r["seed"], br["score"], r["score"]))
            elif br["success"] and not r["success"]:
                lost.append((r["task"], r["seed"], br["score"], r["score"]))
        print(f"\n=== PAIRED A/B GATE vs {compare} ===")
        print(f"  Core-6 weighted : {base['core6_weighted']:.2f} -> {core_w:.2f} ({core_w - base['core6_weighted']:+.2f})")
        print(f"  RedTeam-18 mean : {base['redteam18_mean']:.2f} -> {rt_mean:.2f} ({rt_mean - base['redteam18_mean']:+.2f})")
        print(f"  Gained finishes : {len(gained)} | Lost finishes: {len(lost)}")
        for t, s, bs, ns in lost[:10]:
            print(f"    REGRESSION: {t} s{s}: {bs:.1f} -> {ns:.1f}")
