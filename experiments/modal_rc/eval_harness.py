from __future__ import annotations

import base64
import importlib
import io
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from modal_rc.common import WORKSPACE_DIR, app, image, volume

EVALS_DIR = Path(WORKSPACE_DIR) / "evals"


def _encode_jpeg_b64(rgb, quality: int = 90) -> str:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _make_grid_frame(obs_images: dict[str, Any], goal_wrist: Any, caption: str):
    import cv2
    import numpy as np

    w, h = 640, 360
    tl = obs_images["wrist"]
    tr = obs_images["left"]
    bl = obs_images["right"]
    br = goal_wrist
    grid = np.zeros((h * 2, w * 2, 3), dtype=np.uint8)
    grid[:h, :w] = tl
    grid[:h, w:] = tr
    grid[h:, :w] = bl
    grid[h:, w:] = br
    cv2.rectangle(grid, (0, 0), (w * 2, 30), (20, 20, 20), -1)
    cv2.putText(
        grid,
        caption,
        (10, 21),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (240, 240, 240),
        1,
        cv2.LINE_AA,
    )
    return grid


def _write_mp4(frames: list[Any], out_path: Path, fps: int = 20) -> None:
    import av

    out_path.parent.mkdir(parents=True, exist_ok=True)
    container = av.open(str(out_path), mode="w")
    stream = container.add_stream("libx264", rate=fps)
    h, w = frames[0].shape[:2]
    stream.width = w
    stream.height = h
    stream.pix_fmt = "yuv420p"
    stream.options = {"crf": "23", "preset": "veryfast"}
    for rgb in frames:
        vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
        for packet in stream.encode(vf):
            container.mux(packet)
    for packet in stream.encode():
        container.mux(packet)
    container.close()


@app.function(image=image, gpu=["L4", "A10G", "L40S"], volumes={WORKSPACE_DIR: volume}, timeout=1800)
def eval_policy_run(
    run_name: str,
    entry_point: str,
    weights_dir: str,
    tasks: list[str],
    seeds: list[int],
    max_steps: int = 1200,
    room: str | None = None,
    record_video: bool = True,
    policy_root: str = "/opt/rc",
) -> dict[str, Any]:
    """Run a Policy class directly against rc_engine on Modal GPU with EGL rendering,
    scoring every repetition and saving side-by-side MP4 videos + JSON diagnostics."""
    import numpy as np
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TabletopEnv

    os.environ["RC_WEIGHTS_DIR"] = weights_dir
    if policy_root not in sys.path:
        sys.path.append(policy_root)

    mod_name, attr = entry_point.split(":")
    policy_obj = getattr(importlib.import_module(mod_name), attr)
    policy = policy_obj() if isinstance(policy_obj, type) or callable(policy_obj) else policy_obj

    t_load0 = time.perf_counter()
    policy.load()
    load_s = time.perf_counter() - t_load0

    run_dir = EVALS_DIR / run_name
    run_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    for task_id in tasks:
        env = TabletopEnv(task_id)
        try:
            for seed in seeds:
                opts = {"room": room} if room else None
                raw = env.reset(seed, options=opts)
                goal_views = env.episode_goal.frames()
                goal_b64 = {k: _encode_jpeg_b64(v) for k, v in goal_views.items()}
                goal_wrist_rgb = goal_views["wrist"]

                frames: list[Any] = []
                act_s = 0.0
                steps = 0
                done = False
                end_reason = "step_limit"
                ep_id = f"{task_id}-s{seed}"
                last_res = None

                while steps < max_steps and not done:
                    obs = {
                        "schema_version": 3,
                        "episode_id": ep_id,
                        "step": steps,
                        "task_id": task_id,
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
                    action = policy.act(obs)
                    act_s += time.perf_counter() - t0
                    if act_s > 90.0:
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
                        if record_video and (steps % 2 == 0 or done):
                            ev = env.last_eval
                            met = ev.goals_met if ev else 0
                            tot = len(ev.goals) if ev else 0
                            cap = (
                                f"{task_id} s={seed} step={steps} goals={met}/{tot} "
                                f"grip={raw.gripper:.2f} act={act_s:.1f}s"
                            )
                            frames.append(_make_grid_frame(raw.images, goal_wrist_rgb, cap))
                    if done:
                        end_reason = "done"

                video_path = None
                if record_video and frames:
                    vp = run_dir / f"{task_id}_s{seed}.mp4"
                    _write_mp4(frames, vp, fps=10)
                    video_path = str(vp)

                ev = env.last_eval
                row = {
                    "task_id": task_id,
                    "seed": seed,
                    "success": bool(last_res.success) if last_res else False,
                    "score": round(float(last_res.score), 2) if last_res else 0.0,
                    "steps": steps,
                    "end_reason": end_reason,
                    "act_s": round(act_s, 2),
                    "goals_met": ev.goals_met if ev else 0,
                    "goals_total": len(ev.goals) if ev else 0,
                    "quality": last_res.quality if last_res else None,
                    "quality_limit": last_res.quality_limit if last_res else None,
                    "violations": ev.violations if ev else [],
                    "video": video_path,
                }
                print(
                    f"[eval] {task_id} s={seed}: ok={row['success']} score={row['score']} "
                    f"steps={steps} act={row['act_s']}s goals={row['goals_met']}/{row['goals_total']}",
                    flush=True,
                )
                rows.append(row)
        finally:
            env.close()

    summary = {
        "run_name": run_name,
        "entry_point": entry_point,
        "load_s": round(load_s, 2),
        "mean_score": round(sum(r["score"] for r in rows) / max(1, len(rows)), 2),
        "success_rate": f"{sum(r['success'] for r in rows)}/{len(rows)}",
        "rows": rows,
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    volume.commit()
    return summary


@app.local_entrypoint()
def eval_main(
    run_name: str = "vision_ik_v1",
    entry_point: str = "modal_rc.vision_ik_policy:VisionIKPolicy",
    weights_dir: str = "/workspace/models/rc_yolo_seg/rc_yolo11s_seg/weights",
    tasks: str = "bolt_to_tray,bolt_and_nut_to_fixture",
    seeds: str = "10,11,12,13",
    max_steps: int = 1200,
    room: str = "",
    record_video: bool = True,
) -> None:
    task_list = [t.strip() for t in tasks.split(",") if t.strip()]
    seed_list = [int(s.strip()) for s in seeds.split(",") if s.strip()]
    res = eval_policy_run.remote(
        run_name=run_name,
        entry_point=entry_point,
        weights_dir=weights_dir,
        tasks=task_list,
        seeds=seed_list,
        max_steps=max_steps,
        room=room or None,
        record_video=record_video,
    )
    print(f"\n=== {res['run_name']} ({res['entry_point']}) ===")
    print(f"load={res['load_s']}s | success={res['success_rate']} | mean_score={res['mean_score']}")
    for r in res["rows"]:
        print(
            f"  {r['task_id']:24s} s={r['seed']:2d} | ok={str(r['success']):5s} | "
            f"score={r['score']:6.2f} | steps={r['steps']:4d} | act={r['act_s']:5.2f}s | "
            f"goals={r['goals_met']}/{r['goals_total']} | lim={r['quality_limit']} | {r['end_reason']}"
        )

