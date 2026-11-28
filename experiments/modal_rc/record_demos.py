"""Modal sharded demo recorder for Point-VLA + pi0.7 training.

Runs ``PrivilegedExpert`` (from ``modal_rc.expert``) across both public tasks and
``HIDDEN_PATTERN_SPECS`` on Modal L4 workers (``.starmap()`` over shards).

Key design points:
- Runs our trained YOLO11-seg weights to produce *noisy predicted* red/green
  bounding boxes (never ground-truth sim boxes) on ``wrist`` / ``left`` / ``right``.
- Keeps failed and slow episodes with honest pi0.7 labels
  (``Quality`` 1-5 from scorer ``Q``, ``Speed`` fast/medium/slow, ``Mistake`` true/false).
- Saves LeRobot-compatible parquet + 20 Hz H.264 MP4 + goal JPEG shards to
  ``/workspace/demos/pi07_v1/``.
"""
from __future__ import annotations

import base64
import inspect
import io
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np

from modal_rc.common import PART_CLASSES, WORKSPACE_DIR, app, image, volume
from modal_rc.point_vla import (
    LIVE_VIEWS,
    NO_BOX,
    compute_pi07_metadata,
    project_3d_box_to_2d,
)

DEFAULT_YOLO_WEIGHTS = f"{WORKSPACE_DIR}/models/rc_yolo_seg/rc_yolo11s_seg/weights/best.pt"
DEFAULT_OUT_DIR = f"{WORKSPACE_DIR}/demos/pi07_v1"

# Add pyarrow for fast LeRobot-compatible parquet writing
recorder_image = image


def _encode_jpeg_b64(rgb: np.ndarray, quality: int = 90) -> str:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _write_mp4(frames: list[np.ndarray], out_path: Path, fps: int = 20) -> None:
    import av

    out_path.parent.mkdir(parents=True, exist_ok=True)
    container = av.open(str(out_path), mode="w")
    stream = container.add_stream("libx264", rate=fps)
    h, w = frames[0].shape[:2]
    stream.width = w
    stream.height = h
    stream.pix_fmt = "yuv420p"
    stream.options = {"crf": "18", "preset": "veryfast"}
    for rgb in frames:
        vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
        for packet in stream.encode(vf):
            container.mux(packet)
    for packet in stream.encode():
        container.mux(packet)
    container.close()


def _seat_half_extents(seat_id: str) -> tuple[float, float, float]:
    from modal_rc.vision_ik_policy import FIXTURE_SEATS_LOCAL

    seat = FIXTURE_SEATS_LOCAL.get(seat_id)
    if seat is None:
        return (0.030, 0.030, 0.015)
    kind = seat.get("kind", "")
    if kind == "tray":
        hx, hy = seat["half"]
        return (float(hx), float(hy), 0.015)
    if kind == "hole_vertical":
        r = 0.5 * float(seat.get("diameter", 0.030)) + 0.008
        return (r, r, 0.018)
    if kind == "hex_pocket":
        r = 0.5 * float(seat.get("across_flats", 0.050)) + 0.008
        return (r, r, 0.015)
    return (0.030, 0.030, 0.015)


def _seat_world_center(seat_id: str, fixture_pose: Any) -> np.ndarray | None:
    from modal_rc.vision_ik_policy import FIXTURE_SEATS_LOCAL, TABLE_Z

    seat = FIXTURE_SEATS_LOCAL.get(seat_id)
    if seat is None:
        return None
    xy = fixture_pose.to_world(seat["xy"])
    z = TABLE_Z + float(seat.get("top_z", 0.022))
    return np.array([float(xy[0]), float(xy[1]), z], dtype=np.float64)


class _YoloNoisyBoxExtractor:
    """Runs YOLO11-seg on (wrist, left, right) to extract noisy predicted red/green boxes."""

    def __init__(self, weights_path: str, conf: float = 0.20) -> None:
        import torch
        from ultralytics import YOLO

        from modal_rc.vision_ik_policy import (
            SIDE_CAMERAS_NOMINAL,
            ArmKinematics,
            CameraModel,
            FixturePose2D,
            xyaxes_to_rot,
        )

        self.conf = conf
        self.device = 0 if torch.cuda.is_available() else "cpu"
        self.model = YOLO(weights_path)
        self.kin = ArmKinematics()
        self.side_cams = {
            name: CameraModel(
                pos=spec["pos"].copy(),
                rot=xyaxes_to_rot(spec["xyaxes"]),
                fovy_deg=float(spec["fovy"]),
            )
            for name, spec in SIDE_CAMERAS_NOMINAL.items()
        }
        self.fixture_pose = FixturePose2D()

    def _estimate_fixture_from_boxes(
        self,
        dets_by_view: dict[str, list[dict[str, Any]]],
    ) -> None:
        """Refine nominal fixture XY using noisy YOLO fixture boxes on side views."""
        from modal_rc.vision_ik_policy import FIXTURE_BLOCK_TOP_Z, TABLE_Z, triangulate_rays

        origins: list[np.ndarray] = []
        dirs: list[np.ndarray] = []
        weights: list[float] = []
        for view in ("left", "right"):
            f_dets = [d for d in dets_by_view.get(view, []) if d["cls"] == "fixture"]
            if not f_dets:
                continue
            best = max(f_dets, key=lambda d: d["conf"])
            x1, y1, x2, y2 = best["xyxy"]
            u, v = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
            o, d_vec = self.side_cams[view].pixel_to_ray(u, v)
            origins.append(o)
            dirs.append(d_vec)
            weights.append(float(best["conf"]))

        if len(origins) >= 2:
            pt = triangulate_rays(origins, dirs, weights)
            if pt is not None and np.isfinite(pt).all():
                # Clamp within realistic ±6 cm variation around nominal
                dx = float(np.clip(pt[0] - 0.594, -0.06, 0.06))
                dy = float(np.clip(pt[1] - 0.009, -0.06, 0.06))
                self.fixture_pose.x = 0.594 + dx
                self.fixture_pose.y = 0.009 + dy
        elif len(origins) == 1:
            view = "left" if any(d["cls"] == "fixture" for d in dets_by_view.get("left", [])) else "right"
            f_dets = [d for d in dets_by_view.get(view, []) if d["cls"] == "fixture"]
            best = max(f_dets, key=lambda d: d["conf"])
            x1, y1, x2, y2 = best["xyxy"]
            pt = self.side_cams[view].intersect_z_plane(
                0.5 * (x1 + x2), 0.5 * (y1 + y2), TABLE_Z + 0.5 * FIXTURE_BLOCK_TOP_Z
            )
            if pt is not None and np.isfinite(pt).all():
                dx = float(np.clip(pt[0] - 0.594, -0.06, 0.06))
                dy = float(np.clip(pt[1] - 0.009, -0.06, 0.06))
                self.fixture_pose.x = 0.594 + dx
                self.fixture_pose.y = 0.009 + dy

    def predict_boxes(
        self,
        images: dict[str, np.ndarray],
        joint_pos: np.ndarray,
        target_part_cls: str | None,
        target_seat_id: str | None,
        on_part_cls: str | None = None,
        update_fixture: bool = False,
    ) -> tuple[dict[str, list[float]], dict[str, list[float]]]:
        """Run batched YOLO on (wrist, left, right) -> (red_boxes, green_boxes)."""
        imgs_list = [images[v] for v in LIVE_VIEWS]
        results = self.model.predict(
            imgs_list,
            imgsz=640,
            conf=self.conf,
            verbose=False,
            device=self.device,
        )

        dets_by_view: dict[str, list[dict[str, Any]]] = {}
        for view, res in zip(LIVE_VIEWS, results):
            view_dets: list[dict[str, Any]] = []
            if res.boxes is not None and len(res.boxes) > 0:
                xyxy = res.boxes.xyxy.detach().cpu().numpy()
                cls_ids = res.boxes.cls.detach().cpu().numpy().astype(int)
                confs = res.boxes.conf.detach().cpu().numpy()
                for box, cid, cf in zip(xyxy, cls_ids, confs):
                    cls_name = PART_CLASSES[cid] if 0 <= cid < len(PART_CLASSES) else str(cid)
                    view_dets.append(
                        {
                            "cls": cls_name,
                            "conf": float(cf),
                            "xyxy": [float(x) for x in box],
                        }
                    )
            dets_by_view[view] = view_dets

        if update_fixture:
            self._estimate_fixture_from_boxes(dets_by_view)

        cams = {
            "wrist": self.kin.wrist_camera(joint_pos),
            "left": self.side_cams["left"],
            "right": self.side_cams["right"],
        }

        red_boxes: dict[str, list[float]] = {v: list(NO_BOX) for v in LIVE_VIEWS}
        green_boxes: dict[str, list[float]] = {v: list(NO_BOX) for v in LIVE_VIEWS}

        # Red box: YOLO detection of target_part_cls
        if target_part_cls:
            for view in LIVE_VIEWS:
                cands = [d for d in dets_by_view[view] if d["cls"] == target_part_cls]
                if cands:
                    best = max(cands, key=lambda d: d["conf"])
                    red_boxes[view] = best["xyxy"]

        # Green box: YOLO detection of base bolt (on_part_cls) OR projected fixture seat
        if on_part_cls:
            for view in LIVE_VIEWS:
                cands = [d for d in dets_by_view[view] if d["cls"] == on_part_cls]
                if cands:
                    best = max(cands, key=lambda d: d["conf"])
                    green_boxes[view] = best["xyxy"]
        elif target_seat_id:
            seat_xyz = _seat_world_center(target_seat_id, self.fixture_pose)
            if seat_xyz is not None:
                half_ext = _seat_half_extents(target_seat_id)
                for view in LIVE_VIEWS:
                    proj = project_3d_box_to_2d(seat_xyz, half_ext, cams[view])
                    if proj is not None:
                        green_boxes[view] = [float(x) for x in proj]

        return red_boxes, green_boxes


def _build_expert_and_specs(include_hidden: bool) -> tuple[Any, list[tuple[str, Any]]]:
    """Import PrivilegedExpert + task list (PUBLIC_IDS + optional HIDDEN_PATTERN_SPECS)."""
    from rc_engine.tasks.tabletop import PUBLIC_IDS, TableTask

    from modal_rc.expert import PrivilegedExpert

    tasks: list[tuple[str, Any]] = [(tid, tid) for tid in PUBLIC_IDS]

    if include_hidden:
        try:
            from modal_rc.expert import HIDDEN_PATTERN_SPECS

            if isinstance(HIDDEN_PATTERN_SPECS, dict):
                for tid, spec in HIDDEN_PATTERN_SPECS.items():
                    if isinstance(spec, dict):
                        tasks.append((str(tid), TableTask.from_json(spec)))
                    else:
                        tasks.append((str(tid), spec))
            else:
                for idx, spec in enumerate(HIDDEN_PATTERN_SPECS):
                    if isinstance(spec, dict):
                        tid = str(spec.get("task_id", f"hidden_pattern_{idx}"))
                        tasks.append((tid, TableTask.from_json(spec)))
                    else:
                        tid = getattr(spec, "task_id", f"hidden_pattern_{idx}")
                        tasks.append((str(tid), spec))
        except ImportError:
            print("[record_demos] WARNING: HIDDEN_PATTERN_SPECS not found in modal_rc.expert", flush=True)

    return PrivilegedExpert, tasks


def _reset_expert(expert: Any, env: Any) -> None:
    if hasattr(expert, "reset"):
        sig = inspect.signature(expert.reset)
        params = [
            p for p in sig.parameters.values()
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        if len(params) >= 1:
            expert.reset(env)
        else:
            expert.reset()


def _query_expert_actions(expert: Any, env: Any, raw_obs: Any) -> list[tuple[np.ndarray, float]]:
    """Query PrivilegedExpert.act(env, raw_obs) -> list of (dq_6, gripper)."""
    res = expert.act(env, raw_obs)
    # Native PrivilegedExpert returns rc_engine.schema.JointDelta
    if hasattr(res, "values") and hasattr(res, "gripper"):
        return [(np.asarray(res.values, dtype=np.float64), float(res.gripper))]
    if isinstance(res, dict):
        items = res["actions"] if res.get("type") == "action_chunk" else [res]
        return [(np.asarray(it["values"], dtype=np.float64), float(it["gripper"])) for it in items]
    raise RuntimeError(f"Unexpected action return type from PrivilegedExpert: {type(res)}")


def _extract_subtask_info(expert: Any, env: Any) -> tuple[str, str | None, str | None, str | None, bool]:
    """Return (subtask_text, target_part_cls, target_seat_id, on_part_cls, had_retry)."""
    subtask = str(getattr(expert, "current_subtask", "") or "").strip()

    target_part_cls: str | None = None
    part_name = getattr(expert, "target_part_name", "") or ""
    if part_name and hasattr(env, "_parts") and part_name in env._parts:
        target_part_cls = str(env._parts[part_name].part.part_id)

    raw_seat = str(getattr(expert, "target_seat_id", "") or "").strip()
    target_seat_id: str | None = raw_seat or None
    on_part_cls: str | None = None

    # Check active goal in env.task.goals for on_part (washer-on-bolt) or fallback class/seat
    goals = getattr(getattr(env, "task", None), "goals", None) or []
    goal_idx = int(getattr(expert, "_goal_idx", 0) or 0)
    if 0 <= goal_idx < len(goals):
        g = goals[goal_idx]
        if not target_part_cls:
            g_part = getattr(g, "part", "")
            if g_part and hasattr(env, "_parts") and g_part in env._parts:
                target_part_cls = str(env._parts[g_part].part.part_id)
        g_on = getattr(g, "on_part", "") or ""
        if g_on and hasattr(env, "_parts") and g_on in env._parts:
            on_part_cls = str(env._parts[g_on].part.part_id)
        if not target_seat_id and not on_part_cls:
            target_seat_id = getattr(g, "seat", None) or None

    had_retry = bool(
        getattr(expert, "_recovering", False)
        or (getattr(expert, "_retries", 0) or 0) > 0
        or getattr(expert, "had_retry", False)
        or getattr(expert, "mistake", False)
    )
    return subtask, target_part_cls, target_seat_id, on_part_cls, had_retry


@app.function(
    image=recorder_image,
    gpu="L4",
    volumes={WORKSPACE_DIR: volume},
    timeout=3600,
)
def record_demo_shard(
    shard_id: int,
    seed_start: int,
    seed_count: int,
    yolo_weights: str = DEFAULT_YOLO_WEIGHTS,
    out_dir: str = DEFAULT_OUT_DIR,
    include_hidden: bool = True,
    max_steps: int = 1200,
    yolo_stride: int = 1,
) -> dict[str, Any]:
    """Record a shard of PrivilegedExpert rollouts with noisy YOLO boxes + pi0.7 labels."""
    import cv2
    import pyarrow as pa
    import pyarrow.parquet as pq
    from rc_engine.embodiment import HOME_Q
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TabletopEnv

    from modal_rc.vision_ik_policy import ArmKinematics

    shard_dir = Path(out_dir) / "shards" / f"shard_{shard_id:03d}"
    data_dir = shard_dir / "data"
    video_dir = shard_dir / "videos"
    goal_dir = shard_dir / "goals"
    for d in (data_dir, video_dir, goal_dir):
        d.mkdir(parents=True, exist_ok=True)

    ExpertCls, tasks = _build_expert_and_specs(include_hidden=include_hidden)
    box_extractor = _YoloNoisyBoxExtractor(yolo_weights)
    kin = ArmKinematics()

    expert = ExpertCls()
    if hasattr(expert, "load"):
        expert.load()

    episodes_meta: list[dict[str, Any]] = []
    ep_counter = shard_id * 100000
    t_start = time.perf_counter()

    for task_id, task_spec in tasks:
        env = TabletopEnv(task_spec)
        try:
            for seed in range(seed_start, seed_start + seed_count):
                ep_idx = ep_counter
                ep_counter += 1
                ep_id = f"{task_id}_s{seed:04d}"

                raw = env.reset(seed)
                _reset_expert(expert, env)
                goal_views = env.episode_goal.frames()
                instruction = env.episode.instruction if env.episode else env.task.instruction

                # Save goal views (wrist, left, right) as JPEGs
                goal_paths: dict[str, str] = {}
                for view in LIVE_VIEWS:
                    gp = goal_dir / f"ep_{ep_idx:06d}_{view}.jpg"
                    cv2.imwrite(
                        str(gp),
                        cv2.cvtColor(goal_views[view], cv2.COLOR_RGB2BGR),
                        [int(cv2.IMWRITE_JPEG_QUALITY), 92],
                    )
                    goal_paths[view] = str(gp.relative_to(out_dir))

                q_target = np.array(HOME_Q, dtype=np.float64)
                frames_by_view: dict[str, list[np.ndarray]] = {v: [] for v in LIVE_VIEWS}
                step_records: list[dict[str, Any]] = []

                steps = 0
                done = False
                last_res = None
                ep_had_retry = False
                cached_red: dict[str, list[float]] = {v: list(NO_BOX) for v in LIVE_VIEWS}
                cached_green: dict[str, list[float]] = {v: list(NO_BOX) for v in LIVE_VIEWS}

                while steps < max_steps and not done:
                    actions = _query_expert_actions(expert, env, raw)

                    for dq_raw, grip_raw in actions:
                        if steps >= max_steps or done:
                            break

                        subtask, target_part_cls, target_seat_id, on_part_cls, had_retry = _extract_subtask_info(
                            expert, env
                        )
                        ep_had_retry = ep_had_retry or had_retry

                        # Run YOLO11-seg for noisy predicted boxes (never GT)
                        if steps == 0 or (steps % max(1, yolo_stride) == 0):
                            cached_red, cached_green = box_extractor.predict_boxes(
                                raw.images,
                                np.asarray(raw.joint_pos, dtype=np.float64),
                                target_part_cls=target_part_cls,
                                target_seat_id=target_seat_id,
                                on_part_cls=on_part_cls,
                                update_fixture=(steps == 0),
                            )

                        dq_applied = kin.clamp_and_scale_step(q_target, dq_raw)
                        next_q_target = q_target + dq_applied
                        grip_cmd = float(np.clip(grip_raw, 0.0, 1.0))

                        # Record current frame + state + action BEFORE stepping
                        for v in LIVE_VIEWS:
                            frames_by_view[v].append(raw.images[v].copy())

                        state_7 = [float(x) for x in raw.joint_pos] + [float(raw.gripper)]
                        action_abs_7 = [float(x) for x in next_q_target] + [grip_cmd]
                        action_delta_7 = [float(x) for x in dq_applied] + [grip_cmd]

                        step_records.append(
                            {
                                "episode_index": int(ep_idx),
                                "frame_index": int(steps),
                                "timestamp": float(steps) * 0.05,
                                "observation.state": state_7,
                                "action": action_abs_7,
                                "action_delta": action_delta_7,
                                "instruction": instruction,
                                "subtask": subtask,
                                "red_box_wrist": list(cached_red["wrist"]),
                                "red_box_left": list(cached_red["left"]),
                                "red_box_right": list(cached_red["right"]),
                                "green_box_wrist": list(cached_green["wrist"]),
                                "green_box_left": list(cached_green["left"]),
                                "green_box_right": list(cached_green["right"]),
                            }
                        )

                        # Step simulator
                        delta = JointDelta(
                            values=tuple(float(v) for v in dq_applied),
                            gripper=grip_cmd,
                        )
                        res = env.step(delta)
                        last_res = res
                        raw = res.obs
                        done = bool(res.done)
                        q_target = next_q_target
                        steps += 1

                if not step_records:
                    continue

                ev = env.last_eval
                success = bool(last_res.success) if last_res is not None else False
                score = float(last_res.score) if last_res is not None else 0.0
                quality_raw = float(last_res.quality) if (last_res is not None and last_res.quality is not None) else 0.0
                goals_met = int(ev.goals_met) if ev is not None else 0
                goals_total = len(ev.goals) if (ev is not None and getattr(ev, "goals", None)) else 0

                # Honest pi0.7 metadata (keep failed/slow episodes!)
                pi07 = compute_pi07_metadata(
                    success=success,
                    quality=quality_raw,
                    steps=steps,
                    had_retry=ep_had_retry,
                    goals_met=goals_met,
                )
                for rec in step_records:
                    rec["quality_bin"] = pi07["quality_bin"]
                    rec["mistake"] = pi07["mistake"]
                    rec["speed_bin"] = pi07["speed_bin"]

                # Write parquet
                pq_path = data_dir / f"ep_{ep_idx:06d}.parquet"
                table = pa.Table.from_pylist(step_records)
                pq.write_table(table, str(pq_path), compression="zstd")

                # Write 20 Hz MP4 videos
                video_paths: dict[str, str] = {}
                for v in LIVE_VIEWS:
                    vp = video_dir / f"ep_{ep_idx:06d}_{v}.mp4"
                    _write_mp4(frames_by_view[v], vp, fps=20)
                    video_paths[v] = str(vp.relative_to(out_dir))

                ep_meta = {
                    "episode_index": ep_idx,
                    "episode_id": ep_id,
                    "shard_id": shard_id,
                    "task_id": task_id,
                    "seed": seed,
                    "instruction": instruction,
                    "success": success,
                    "score": round(score, 2),
                    "quality_raw": round(quality_raw, 4),
                    "quality_bin": pi07["quality_bin"],
                    "mistake": pi07["mistake"],
                    "speed_bin": pi07["speed_bin"],
                    "goals_met": goals_met,
                    "goals_total": goals_total,
                    "num_steps": steps,
                    "parquet_path": str(pq_path.relative_to(out_dir)),
                    "video_paths": video_paths,
                    "goal_paths": goal_paths,
                }
                episodes_meta.append(ep_meta)
                print(
                    f"[shard {shard_id}] {ep_id}: ok={success} Q={quality_raw:.2f}(bin={pi07['quality_bin']}) "
                    f"speed={pi07['speed_bin']}({steps}) mistake={pi07['mistake']} score={score:.1f}",
                    flush=True,
                )
        finally:
            env.close()

    ep_jsonl = shard_dir / "episodes.jsonl"
    with ep_jsonl.open("w") as f:
        for row in episodes_meta:
            f.write(json.dumps(row) + "\n")

    volume.commit()
    elapsed = time.perf_counter() - t_start
    return {
        "shard_id": shard_id,
        "num_episodes": len(episodes_meta),
        "num_success": sum(1 for e in episodes_meta if e["success"]),
        "total_steps": sum(e["num_steps"] for e in episodes_meta),
        "elapsed_s": round(elapsed, 1),
    }


@app.function(image=recorder_image, volumes={WORKSPACE_DIR: volume}, timeout=300)
def consolidate_demo_manifest(out_dir: str = DEFAULT_OUT_DIR) -> dict[str, Any]:
    """Merge all shard episodes.jsonl files into a single manifest.json."""
    root = Path(out_dir)
    all_eps: list[dict[str, Any]] = []
    for ep_file in sorted((root / "shards").glob("shard_*/episodes.jsonl")):
        for line in ep_file.read_text().splitlines():
            line = line.strip()
            if line:
                all_eps.append(json.loads(line))

    by_task: dict[str, dict[str, int]] = {}
    q_hist: dict[str, int] = {str(i): 0 for i in range(1, 6)}
    spd_hist: dict[str, int] = {"fast": 0, "medium": 0, "slow": 0}
    mistakes = 0
    for ep in all_eps:
        tid = ep["task_id"]
        slot = by_task.setdefault(tid, {"total": 0, "success": 0})
        slot["total"] += 1
        slot["success"] += int(bool(ep["success"]))
        q_hist[str(ep["quality_bin"])] = q_hist.get(str(ep["quality_bin"]), 0) + 1
        spd_hist[ep["speed_bin"]] = spd_hist.get(ep["speed_bin"], 0) + 1
        mistakes += int(bool(ep["mistake"]))

    manifest = {
        "format": "pi07_point_vla_v1",
        "fps": 20,
        "num_episodes": len(all_eps),
        "num_success": sum(1 for e in all_eps if e["success"]),
        "total_frames": sum(int(e["num_steps"]) for e in all_eps),
        "quality_hist": q_hist,
        "speed_hist": spd_hist,
        "mistake_count": mistakes,
        "by_task": by_task,
        "episodes": all_eps,
    }
    manifest_path = root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    volume.commit()
    return {
        "manifest_path": str(manifest_path),
        "num_episodes": manifest["num_episodes"],
        "num_success": manifest["num_success"],
        "total_frames": manifest["total_frames"],
        "quality_hist": q_hist,
        "speed_hist": spd_hist,
        "by_task": by_task,
    }


@app.local_entrypoint()
def record_demos_main(
    seeds: int = 80,
    seed_offset: int = 100,
    shards: int = 8,
    yolo_weights: str = DEFAULT_YOLO_WEIGHTS,
    out_dir: str = DEFAULT_OUT_DIR,
    include_hidden: bool = True,
    max_steps: int = 1200,
    yolo_stride: int = 1,
) -> None:
    per_shard = math.ceil(seeds / shards)
    args = []
    for i in range(shards):
        s_start = seed_offset + i * per_shard
        s_count = min(per_shard, max(0, seeds - i * per_shard))
        if s_count > 0:
            args.append(
                (i, s_start, s_count, yolo_weights, out_dir, include_hidden, max_steps, yolo_stride)
            )

    print(
        f"Recording {seeds} seeds/task across {len(args)} Modal L4 shards -> {out_dir} "
        f"(include_hidden={include_hidden}, yolo_stride={yolo_stride})..."
    )
    shard_results = list(record_demo_shard.starmap(args))
    for r in shard_results:
        print(
            f"  shard {r['shard_id']:02d}: eps={r['num_episodes']} "
            f"ok={r['num_success']} steps={r['total_steps']} time={r['elapsed_s']}s"
        )
    summary = consolidate_demo_manifest.remote(out_dir=out_dir)
    print("\nConsolidated manifest:", json.dumps(summary, indent=2))
