from __future__ import annotations

import base64
import importlib
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import modal

from modal_rc.common import HF_SECRET, WORKSPACE_DIR, app, image, volume

BENCH_DIR = Path(WORKSPACE_DIR) / "benchmarks"


def _encode_jpeg_b64(rgb, quality: int = 90) -> str:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


@app.function(
    image=image,
    gpu=["L4", "A10G", "L40S"],
    volumes={WORKSPACE_DIR: volume},
    secrets=[HF_SECRET],
    timeout=1800,
)
def run_six_task_benchmark(
    run_name: str,
    entry_point: str,
    weights_dir: str = "",
    hf_weights_repo: str = "",
    hf_weights_rev: str = "",
    git_repo: str = "",
    git_rev: str = "",
    seeds: list[int] | None = None,
    max_steps: int = 1200,
    only_tasks: list[str] | None = None,
) -> dict[str, Any]:
    """Run an exact 6-task x 4-rep (24-episode) judged-shape benchmark:
    2 public tasks + 4 hidden-pattern tasks from modal_rc.expert, computing:
        total = (p1 + p2 + 1.5 * (h1 + h2 + h3 + h4)) / 8
    """
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import PUBLIC_IDS, TableTask, TabletopEnv
    from modal_rc.expert import HIDDEN_PATTERN_SPECS

    seeds = seeds or [200, 201, 202, 203]

    # Optional: download public GitHub policy repo archive (pure Python, no git binary needed)
    if git_repo:
        import shutil
        import urllib.request
        import zipfile

        repo_dir = Path("/tmp/bench_policy_repo")
        if repo_dir.exists():
            shutil.rmtree(repo_dir)
        repo_dir.mkdir(parents=True, exist_ok=True)
        base_url = git_repo.removesuffix(".git").rstrip("/")
        ref = git_rev or "main"
        zip_url = f"{base_url}/archive/{ref}.zip"
        zip_path = Path("/tmp/bench_policy_repo.zip")
        urllib.request.urlretrieve(zip_url, str(zip_path))
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(repo_dir)
        roots = [p for p in repo_dir.iterdir() if p.is_dir()]
        code_root = roots[0] if len(roots) == 1 else repo_dir
        if str(code_root) not in sys.path:
            sys.path.insert(0, str(code_root))

    # Optional: download public HF weights snapshot via HF tree API + urllib (no huggingface_hub needed)
    if hf_weights_repo:
        import urllib.request

        rev = hf_weights_rev or "main"
        snap_dir = Path(WORKSPACE_DIR) / "hf-snapshots" / f"{hf_weights_repo.replace('/', '__')}_{rev[:8]}"
        snap_dir.mkdir(parents=True, exist_ok=True)
        api_url = f"https://huggingface.co/api/models/{hf_weights_repo}/tree/{rev}?recursive=1"
        with urllib.request.urlopen(api_url, timeout=30) as resp:
            tree = json.loads(resp.read().decode("utf-8"))
        for item in tree:
            if item.get("type") != "file":
                continue
            rel = item["path"]
            dst = snap_dir / rel
            if not dst.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                url = f"https://huggingface.co/{hf_weights_repo}/resolve/{rev}/{rel}"
                urllib.request.urlretrieve(url, str(dst))
        weights_dir = str(snap_dir)

    os.environ["RC_WEIGHTS_DIR"] = weights_dir
    mod_name, attr = entry_point.split(":")
    policy_obj = getattr(importlib.import_module(mod_name), attr)
    policy = policy_obj() if isinstance(policy_obj, type) or callable(policy_obj) else policy_obj

    t_load0 = time.perf_counter()
    policy.load()
    load_s = time.perf_counter() - t_load0

    public_tasks: list[tuple[str, Any]] = [(tid, tid) for tid in PUBLIC_IDS]
    hidden_tasks: list[tuple[str, Any]] = [
        (tid, TableTask.from_json(spec)) for tid, spec in HIDDEN_PATTERN_SPECS.items()
    ]
    all_tasks = public_tasks + hidden_tasks
    if only_tasks:
        all_tasks = [t for t in all_tasks if t[0] in only_tasks]

    task_scores: dict[str, float] = {}
    rows: list[dict[str, Any]] = []

    for task_idx, (task_id, task_spec) in enumerate(all_tasks):
        is_hidden = task_id in HIDDEN_PATTERN_SPECS
        wire_task_id = str(task_idx - len(public_tasks) + 1) if is_hidden else task_id
        env = TabletopEnv(task_spec)
        rep_scores: list[float] = []
        try:
            for seed in seeds:
                raw = env.reset(seed)
                goal_views = env.episode_goal.frames()
                goal_b64 = {k: _encode_jpeg_b64(v) for k, v in goal_views.items()}
                ep_id = f"{task_id}-s{seed}"
                act_s = 0.0
                steps = 0
                done = False
                last_res = None
                end_reason = "step_limit"
                err_msg = None

                while steps < max_steps and not done:
                    obs = {
                        "schema_version": 3,
                        "episode_id": ep_id,
                        "step": steps,
                        "task_id": wire_task_id,
                        "instruction": env.episode.instruction if env.episode else env.task.instruction,
                        "images": {k: _encode_jpeg_b64(v) for k, v in raw.images.items()},
                        "goal": goal_b64,
                        "proprio": {
                            "joint_pos": [float(x) for x in raw.joint_pos],
                            "joint_vel": [float(x) for x in raw.joint_vel],
                            "gripper": float(raw.gripper),
                            "ee_pos": [float(x) for x in raw.ee_pos],
                            "ee_quat": [float(x) for x in raw.ee_quat],
                        },
                    }
                    t0 = time.perf_counter()
                    try:
                        action = policy.act(obs)
                    except Exception as exc:
                        err_msg = f"{type(exc).__name__}: {exc}"
                        end_reason = "policy_error"
                        break
                    act_s += time.perf_counter() - t0
                    if act_s > 60.0:
                        end_reason = "act_budget_exceeded"
                        break

                    actions = action["actions"] if action.get("type") == "action_chunk" else [action]
                    for item in actions:
                        if steps >= max_steps or done:
                            break
                        delta = JointDelta(
                            values=tuple(float(v) for v in item["values"]),
                            gripper=float(item["gripper"]),
                        )
                        res = env.step(delta)
                        last_res = res
                        raw = res.obs
                        done = bool(res.done)
                        steps += 1
                    if done:
                        end_reason = "done"
                        stop = (getattr(last_res, "limits", None) or {}).get("protective_stop")
                        if stop:
                            end_reason = f"protective_stop:{stop.get('limit')}@{stop.get('step')}"

                sc = round(float(last_res.score), 2) if last_res else 0.0
                ok = bool(last_res.success) if last_res else False
                rep_scores.append(sc)
                ev = env.last_eval
                row = {
                    "task_id": task_id,
                    "wire_id": wire_task_id,
                    "hidden": is_hidden,
                    "seed": seed,
                    "success": ok,
                    "score": sc,
                    "steps": steps,
                    "act_s": round(act_s, 2),
                    "goals_met": ev.goals_met if ev else 0,
                    "goals_total": len(ev.goals) if ev else 0,
                    "end_reason": end_reason,
                    "error": err_msg,
                }
                rows.append(row)
                print(
                    f"[bench6] {task_id:32s} s={seed} | ok={str(ok):5s} | "
                    f"score={sc:6.2f} | steps={steps:4d} | act={act_s:5.2f}s | {end_reason}",
                    flush=True,
                )
        finally:
            env.close()

        task_scores[task_id] = round(sum(rep_scores) / max(1, len(rep_scores)), 2)

    p_sum = sum(task_scores.get(tid, 0.0) for tid, _ in public_tasks)
    h_sum = sum(task_scores.get(tid, 0.0) for tid, _ in hidden_tasks)
    weighted_total = round((p_sum + 1.5 * h_sum) / 8.0, 2)

    summary = {
        "run_name": run_name,
        "entry_point": entry_point,
        "load_s": round(load_s, 2),
        "weighted_total": weighted_total,
        "public_scores": {tid: task_scores[tid] for tid, _ in public_tasks if tid in task_scores},
        "hidden_scores": {tid: task_scores[tid] for tid, _ in hidden_tasks if tid in task_scores},
        "successes": f"{sum(r['success'] for r in rows)}/{len(rows)}",
        "rows": rows,
    }
    if only_tasks:
        return summary
    out_dir = BENCH_DIR / run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "benchmark.json").write_text(json.dumps(summary, indent=2))
    volume.commit()
    return summary


JUDGED_IMAGE_REF = (
    "ghcr.io/lucasucal/rc-policy@sha256:"
    "2f1c2229eb45fd94bba7bdaf0bee623246d96f2664f24396ff41adc872842f99"
)
_ROOT = Path(__file__).resolve().parent.parent
vla_bench_image = (
    modal.Image.from_registry(JUDGED_IMAGE_REF)
    .dockerfile_commands("USER root")
    .entrypoint([])
    .env(
        {
            "MUJOCO_GL": "egl",
            "NVIDIA_DRIVER_CAPABILITIES": "all",
            "HF_HOME": f"{WORKSPACE_DIR}/hf-cache",
            "YOLO_CONFIG_DIR": "/tmp/ultralytics",
            "PYTHONPATH": "/opt/rc:/root",
            "PYTHONUNBUFFERED": "1",
            "TOKENIZERS_PARALLELISM": "false",
        }
    )
    .add_local_dir(str(_ROOT / "engine" / "rc_engine"), remote_path="/opt/rc/rc_engine")
    .add_local_dir(str(_ROOT / "starter" / "rc_sdk" / "rc_sdk"), remote_path="/opt/rc/rc_sdk")
    .add_local_dir(str(_ROOT / "modal_rc"), remote_path="/opt/rc/modal_rc")
)


@app.function(
    image=vla_bench_image,
    gpu=["L40S", "A100-40GB", "L4"],
    volumes={WORKSPACE_DIR: volume},
    secrets=[HF_SECRET],
    timeout=3600,
)
def run_six_task_benchmark_vla(**kwargs: Any) -> dict[str, Any]:
    """Same benchmark on the judged image (torch + lerobot) for VLA policies."""
    return run_six_task_benchmark.local(**kwargs)


@app.local_entrypoint()
def bench6_main(
    run_name: str = "natalie_v1_bench6",
    entry_point: str = "policy.rc_v1.policy:NataliePolicyV1",
    weights_dir: str = "",
    hf_weights_repo: str = "nfc22/realitycheck-policy",
    hf_weights_rev: str = "150217e50feeaa9d038f42fbc09573a4927b38ce",
    git_repo: str = "https://github.com/snowcodeer/realitycheck-policy.git",
    git_rev: str = "2fcc0893164f693313305f42f430bf84da1f877b",
    seeds: str = "200,201,202,203",
    vla: bool = False,
) -> None:
    seed_list = [int(s.strip()) for s in seeds.split(",") if s.strip()]
    fn = run_six_task_benchmark_vla if vla else run_six_task_benchmark
    res = fn.remote(
        run_name=run_name,
        entry_point=entry_point,
        weights_dir=weights_dir,
        hf_weights_repo=hf_weights_repo,
        hf_weights_rev=hf_weights_rev,
        git_repo=git_repo,
        git_rev=git_rev,
        seeds=seed_list,
    )
    print(f"\n=== 6-TASK WEIGHTED BENCHMARK: {res['run_name']} ===")
    print(f"WEIGHTED TOTAL = {res['weighted_total']:.2f} (target to beat: 77.30) | successes={res['successes']} | load={res['load_s']}s")
    print("Public:", res["public_scores"])
    print("Hidden:", res["hidden_scores"])


ALL_TASK_IDS = (
    "bolt_to_tray",
    "bolt_and_nut_to_fixture",
    "hidden_washer_bolt_stack",
    "hidden_washer_on_standing_bolt",
    "hidden_stand_bolt_tray",
    "hidden_m24_m36_match",
)


@app.local_entrypoint()
def bench6_par(
    run_name: str = "par_bench6",
    entry_point: str = "modal_rc.vision_ik_v3:VisionIKPolicyV3",
    weights_dir: str = "/workspace/models/rc_yolo_seg/rc_yolo11s_seg/weights",
    seeds: str = "200,201,202,203",
    tasks: str = ",".join(ALL_TASK_IDS),
    vla: bool = False,
) -> None:
    """Fan out one container per (task, seed); same weighted formula as bench6_main."""
    seed_list = [int(s.strip()) for s in seeds.split(",") if s.strip()]
    task_list = [t.strip() for t in tasks.split(",") if t.strip()]
    fn = run_six_task_benchmark_vla if vla else run_six_task_benchmark
    jobs = [(t, s) for t in task_list for s in seed_list]
    kw = dict(run_name=run_name, entry_point=entry_point, weights_dir=weights_dir)
    rows: list[dict[str, Any]] = []
    calls = [fn.spawn(**kw, seeds=[s], only_tasks=[t]) for t, s in jobs]
    for (t, s), c in zip(jobs, calls):
        try:
            rows.extend(c.get()["rows"])
        except Exception as exc:  # noqa: BLE001
            print(f"[bench6_par] {t} s={s} FAILED: {exc}")
    per_task: dict[str, list[float]] = {}
    for r in rows:
        per_task.setdefault(r["task_id"], []).append(r["score"])
        print(f"[bench6] {r['task_id']:32s} s={r['seed']} | ok={str(r['success']):5s} | score={r['score']:6.2f} | "
              f"steps={r['steps']:4d} | act={r['act_s']:5.2f}s | {r['end_reason']} {r.get('error') or ''}")
    means = {t: round(sum(v) / len(v), 2) for t, v in per_task.items()}
    pub = sum(means.get(t, 0.0) for t in ALL_TASK_IDS[:2])
    hid = sum(means.get(t, 0.0) for t in ALL_TASK_IDS[2:])
    total = round((pub + 1.5 * hid) / 8.0, 2)
    print(f"\n=== PAR BENCHMARK {run_name}: WEIGHTED TOTAL = {total:.2f} (target 77.30) | "
          f"successes={sum(r['success'] for r in rows)}/{len(rows)} ===")
    print({t: means.get(t) for t in task_list})
    out = Path.home() / "rcpack" / "dbg" / f"{run_name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"weighted_total": total, "means": means, "rows": rows}, indent=2))
