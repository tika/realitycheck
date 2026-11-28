"""Starlette web application for Reality Check 3-camera simulated teleoperation."""

from __future__ import annotations

import asyncio
import base64
import csv
import io
import json
import logging
import os
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any

import anyio
from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

from collector.db import CollectorDB, utc_now_iso
from collector.sim_backend import (
    BaseSimSession,
    EngineBusyError,
    create_sim_session,
    get_active_tasks,
    get_backend_info,
)
from collector.tasks import get_completion_details, get_public_study_config, load_tasks, require_task_complete

PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
VALID_REVIEW_STATUSES = {"pending", "approved", "rejected"}
VALID_VIEWS = {"left", "right", "wrist"}
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._:@-]{4,128}$")
CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
logger = logging.getLogger(__name__)


def _sanitize_text(value: Any, max_len: int = 256) -> str:
    if value is None:
        return ""
    return str(value).strip()[:max_len]


def _csv_safe(value: Any) -> Any:
    if isinstance(value, str) and value and value[0] in CSV_FORMULA_PREFIXES:
        return "'" + value
    return value


def _parse_int(value: Any, default: int = 0, min_val: int = 0, max_val: int = 10_000_000) -> int:
    try:
        parsed = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(min_val, min(max_val, parsed))


def _allow_unauthenticated_admin() -> bool:
    return os.environ.get("RC_ALLOW_UNAUTHENTICATED_ADMIN", "").strip().lower() in ("1", "true", "yes")


def _check_admin_auth(request: Request) -> JSONResponse | None:
    expected = os.environ.get("RC_ADMIN_TOKEN", "").strip()
    if not expected:
        if _allow_unauthenticated_admin():
            return None
        return JSONResponse(
            {"error": "Admin routes disabled: set RC_ADMIN_TOKEN on the server"},
            status_code=503,
        )
    supplied = (
        request.headers.get("x-admin-token")
        or request.cookies.get("rc_admin_token")
        or ""
    ).strip()
    if supplied != expected:
        return JSONResponse({"error": "Admin token required"}, status_code=401)
    return None


def _persist_episode_files(
    episodes_root: Path,
    *,
    episode_id: str,
    goal_images: dict[str, str],
    trajectory: list[dict[str, Any]],
) -> int:
    """Write 3 goal JPEGs, per-step 3-camera JPEGs, and steps.jsonl via an atomic staging dir."""
    ep_dir = episodes_root / episode_id
    staging_dir = episodes_root / f".staging_{episode_id}_{time.monotonic_ns()}"
    frames_dir = staging_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    total_bytes = 0

    try:
        for view, b64_data in goal_images.items():
            raw = base64.b64decode(b64_data)
            p = staging_dir / f"goal_{view}.jpg"
            p.write_bytes(raw)
            total_bytes += len(raw)

        steps_path = staging_dir / "steps.jsonl"
        with steps_path.open("w", encoding="utf-8") as fh:
            for idx, entry in enumerate(trajectory):
                obs = entry["observation"]
                step_idx = int(obs["step"])
                frame_rel: dict[str, str] = {}
                for view, b64_data in obs["images"].items():
                    raw = base64.b64decode(b64_data)
                    fname = f"step_{step_idx:04d}_{view}.jpg"
                    (frames_dir / fname).write_bytes(raw)
                    frame_rel[view] = f"frames/{fname}"
                    total_bytes += len(raw)

                # Pair observation t with the action applied from observation t -> t+1
                next_entry = trajectory[idx + 1] if idx + 1 < len(trajectory) else None
                next_action = next_entry["action"] if next_entry is not None else None
                # Export the tracked commanded target (HOME_Q + summed applied deltas), not measured joint_pos + dq
                target_joint_pos = (
                    next_entry.get("target_joint_pos")
                    if next_entry is not None
                    else None
                )
                step_record = {
                    "schema_version": obs["schema_version"],
                    "episode_id": obs["episode_id"],
                    "step": step_idx,
                    "task_id": obs["task_id"],
                    "instruction": obs["instruction"],
                    "proprio": obs["proprio"],
                    "action": next_action,
                    "target_joint_pos": target_joint_pos,
                    "frames": frame_rel,
                }
                line = json.dumps(step_record, ensure_ascii=False) + "\n"
                fh.write(line)
                total_bytes += len(line.encode("utf-8"))

        if ep_dir.exists():
            shutil.rmtree(ep_dir, ignore_errors=True)
        os.replace(staging_dir, ep_dir)
    except Exception:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    return total_bytes


def _build_export_zip(
    episodes_root: Path,
    episodes: list[dict[str, Any]],
    fieldnames: list[str],
) -> Path:
    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    tmp_path = Path(tmp.name)
    tmp.close()

    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_STORED) as zf:
            included_episodes: list[dict[str, Any]] = []
            for ep in episodes:
                ep_dir = episodes_root / ep["storage_dir"]
                if not ep_dir.is_dir() or not (ep_dir / "steps.jsonl").is_file():
                    continue
                files = [f for f in sorted(ep_dir.rglob("*")) if f.is_file()]
                ep_complete = True
                for file_path in files:
                    rel = file_path.relative_to(ep_dir)
                    try:
                        zf.write(file_path, arcname=f"episodes/{ep['episode_id']}/{rel.as_posix()}")
                    except FileNotFoundError:
                        ep_complete = False
                        break
                if ep_complete:
                    included_episodes.append(ep)

            jsonl_body = "\n".join(json.dumps(ep, ensure_ascii=False) for ep in included_episodes)
            if jsonl_body:
                jsonl_body += "\n"
            zf.writestr("manifest.jsonl", jsonl_body)

            csv_buf = io.StringIO()
            writer = csv.DictWriter(csv_buf, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for ep in included_episodes:
                writer.writerow({k: _csv_safe(ep.get(k, "")) for k in fieldnames})
            zf.writestr("metadata.csv", csv_buf.getvalue())
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return tmp_path


def create_app(data_dir: Path | None = None) -> Starlette:
    resolved_data_dir = Path(
        data_dir or os.environ.get("RC_DATA_DIR") or (PACKAGE_DIR / "data")
    ).resolve()
    episodes_dir = resolved_data_dir / "episodes"
    episodes_dir.mkdir(parents=True, exist_ok=True)
    db = CollectorDB(resolved_data_dir / "collector.db")

    # Resumable per-token WebSocket episode cache (survives brief network drops)
    resumable_sessions: dict[str, dict[str, Any]] = {}
    storage_lock = asyncio.Lock()
    RESUME_TTL_S = 300.0
    MAX_RESUMABLE_SESSIONS = 16
    MAX_BYTES_CEIL = 1024 * 1024 * 1024 * 1024  # 1 TiB
    MAX_SESSION_EPISODES = _parse_int(os.environ.get("RC_MAX_SESSION_EPISODES"), default=50, min_val=1)
    MAX_SESSION_BYTES = _parse_int(
        os.environ.get("RC_MAX_SESSION_BYTES"),
        default=250 * 1024 * 1024,
        min_val=1024 * 1024,
        max_val=MAX_BYTES_CEIL,
    )
    MAX_TOTAL_BYTES = _parse_int(
        os.environ.get("RC_MAX_TOTAL_BYTES"),
        default=10 * 1024 * 1024 * 1024,
        min_val=1024 * 1024,
        max_val=MAX_BYTES_CEIL,
    )

    def _evict_expired_resumable() -> None:
        now = time.monotonic()
        expired = [k for k, v in resumable_sessions.items() if now - v["disconnected_at"] > RESUME_TTL_S]
        for k in expired:
            entry = resumable_sessions.pop(k, None)
            if entry:
                entry["sim"].close()

    def _wire_snapshot(snapshot: dict[str, Any], *, include_goal: bool) -> dict[str, Any]:
        """Strip duplicate goal JPEGs on step > 0 to cut slow-link bandwidth in half."""
        if include_goal:
            return {"type": "state", **snapshot}
        obs_light = {k: v for k, v in snapshot["observation"].items() if k != "goal"}
        return {
            "type": "state",
            "observation": obs_light,
            "action": snapshot["action"],
            "status": snapshot["status"],
        }

    EXPORT_FIELDS = [
        "episode_id",
        "prolific_pid",
        "study_id",
        "session_id",
        "task_id",
        "instruction",
        "sim_backend",
        "seed",
        "num_steps",
        "duration_ms",
        "task_complete",
        "wrong_part_penalty",
        "total_bytes",
        "notes",
        "review_status",
        "review_note",
        "recorded_at",
    ]

    async def healthz(_request: Request) -> JSONResponse:
        backend_name, _ = get_backend_info()
        return JSONResponse({"ok": True, "sim_backend": backend_name})

    async def index(_request: Request) -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    async def admin_page(_request: Request) -> FileResponse:
        return FileResponse(STATIC_DIR / "admin.html")

    async def api_config(_request: Request) -> JSONResponse:
        backend_name, backend_label = get_backend_info()
        cfg = get_public_study_config(backend_name=backend_name, backend_label=backend_label)
        cfg["tasks"] = await anyio.to_thread.run_sync(get_active_tasks)
        return JSONResponse(cfg)

    async def api_admin_config(request: Request) -> JSONResponse:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        backend_name, backend_label = get_backend_info()
        cfg = get_public_study_config(backend_name=backend_name, backend_label=backend_label)
        cfg["tasks"] = await anyio.to_thread.run_sync(get_active_tasks)
        cfg.update(get_completion_details())
        cfg["admin_token_enabled"] = bool(os.environ.get("RC_ADMIN_TOKEN", "").strip())
        return JSONResponse(cfg)

    async def api_create_session(request: Request) -> JSONResponse:
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON body"}, status_code=400)
        if not isinstance(body, dict):
            return JSONResponse({"error": "JSON body must be an object"}, status_code=400)

        prolific_pid = _sanitize_text(body.get("prolific_pid"), 128)
        if not prolific_pid or not SAFE_ID_RE.fullmatch(prolific_pid):
            return JSONResponse(
                {"error": "prolific_pid must be 4-128 URL-safe characters"},
                status_code=400,
            )

        consent_given = body.get("consent_given") is True
        if not consent_given:
            return JSONResponse({"error": "Participant consent is required"}, status_code=400)

        study_id = _sanitize_text(body.get("study_id"), 128)
        session_id = _sanitize_text(body.get("session_id"), 128)
        user_agent = _sanitize_text(request.headers.get("user-agent", ""), 256)
        supplied_token = (request.cookies.get("rc_session_token") or "").strip()

        # Resolve fallible engine task catalog BEFORE creating/updating the session row
        backend_name, backend_label = get_backend_info()
        cfg = get_public_study_config(backend_name=backend_name, backend_label=backend_label)
        try:
            active_tasks = await anyio.to_thread.run_sync(get_active_tasks)
        except Exception as exc:
            return JSONResponse({"error": f"Simulator backend unavailable: {exc}"}, status_code=503)

        try:
            result = db.upsert_session(
                prolific_pid=prolific_pid,
                study_id=study_id,
                session_id=session_id,
                consent_given=True,
                user_agent=user_agent,
                supplied_token=supplied_token,
            )
        except PermissionError as exc:
            return JSONResponse({"error": str(exc)}, status_code=403)

        allowed_task_ids = {t["id"] for t in active_tasks}
        progress = db.get_session_progress(
            prolific_pid,
            study_id,
            session_id,
            sim_backend=backend_name,
            allowed_task_ids=allowed_task_ids,
        )
        result["target_episodes"] = cfg["target_episodes"]
        total_saved = progress["episodes_submitted"]
        req_complete = require_task_complete()
        if req_complete:
            qualifying_count = (
                len(set(progress["completed_task_ids"]))
                if cfg["target_episodes"] <= len(active_tasks)
                else progress["completed_episodes_submitted"]
            )
        else:
            qualifying_count = total_saved
        result["episodes_submitted"] = qualifying_count
        result["total_episodes_saved"] = total_saved
        result["completed_task_ids"] = progress["completed_task_ids"]
        result["qualifying_task_ids"] = (
            progress["completed_task_ids"] if req_complete else progress["all_task_ids"]
        )
        if qualifying_count >= cfg["target_episodes"]:
            result.update(get_completion_details())
        is_https = (
            request.url.scheme == "https"
            or request.headers.get("x-forwarded-proto", "").lower() == "https"
        )
        resp = JSONResponse(result)
        resp.set_cookie(
            key="rc_session_token",
            value=result["session_token"],
            httponly=True,
            samesite="lax",
            secure=is_https,
            path="/",
        )
        return resp

    async def ws_teleop(websocket: WebSocket) -> None:
        _evict_expired_resumable()
        origin = (websocket.headers.get("origin") or "").strip()
        if origin:
            origin_host = origin.split("://", 1)[-1].split("/", 1)[0].lower()
            allowed_hosts: set[str] = set()
            for hdr in (websocket.headers.get("host"), websocket.headers.get("x-forwarded-host")):
                if hdr:
                    allowed_hosts.add(hdr.split(",", 1)[0].strip().lower())
            pub_origin = os.environ.get("RC_PUBLIC_ORIGIN", "").strip()
            if pub_origin:
                allowed_hosts.add(pub_origin.split("://", 1)[-1].split("/", 1)[0].lower())
            if allowed_hosts and origin_host not in allowed_hosts:
                await websocket.close(code=4403, reason="Cross-origin WebSocket rejected")
                return
        token = (
            websocket.cookies.get("rc_session_token")
            or websocket.query_params.get("token")
            or ""
        ).strip()
        active_tasks = await anyio.to_thread.run_sync(get_active_tasks)
        allowed_task_ids = {t["id"] for t in active_tasks}
        default_task = active_tasks[0]["id"] if active_tasks else load_tasks()[0]["id"]
        requested_task = (websocket.query_params.get("task_id") or default_task).strip()
        task_id = requested_task if requested_task in allowed_task_ids else default_task
        session_rec = db.get_session_by_token(token)
        expected_pid = (websocket.query_params.get("pid") or "").strip()
        expected_study = (websocket.query_params.get("study_id") or "").strip()
        expected_session = (websocket.query_params.get("session_id") or "").strip()
        if (
            not session_rec
            or not session_rec["consent_given"]
            or (expected_pid and session_rec["prolific_pid"] != expected_pid)
            or (expected_study and session_rec["study_id"] != expected_study)
            or (expected_session and session_rec["session_id"] != expected_session)
        ):
            await websocket.close(code=4401, reason="Valid participant session token required")
            return

        await websocket.accept()
        resumed = resumable_sessions.pop(token, None)
        sim: BaseSimSession | None = None
        snapshot: dict[str, Any] = {}
        trajectory: list[dict[str, Any]] = []
        ep_start_ts = time.monotonic()
        last_activity_ts = ep_start_ts
        episode_committed = False
        engine_state_uncertain = False
        keep_resumable = False
        idle_timeout_s = float(_parse_int(os.environ.get("RC_IDLE_TIMEOUT_S"), default=300, min_val=30))
        try:
            if resumed is not None:
                sim = resumed["sim"]
                trajectory = resumed["trajectory"]
                ep_start_ts = resumed["ep_start_ts"]
                last_activity_ts = time.monotonic()
                task_id = resumed["task_id"]
                engine_state_uncertain = bool(resumed.get("engine_state_uncertain", False))
                snapshot = trajectory[-1]
                resumed_snap = {
                    "observation": {**snapshot["observation"], "goal": trajectory[0]["observation"].get("goal")},
                    "action": snapshot["action"],
                    "status": {**snapshot["status"], "resumed": True},
                }
                await websocket.send_json(_wire_snapshot(resumed_snap, include_goal=True))
            else:
                failed_urls: set[str] = set()
                while True:
                    try:
                        candidate = create_sim_session(exclude_urls=failed_urls)
                    except EngineBusyError as exc:
                        await websocket.send_json({"type": "error", "error": str(exc)})
                        await websocket.close(code=4429, reason="All simulator slots busy")
                        return
                    try:
                        snapshot = await anyio.to_thread.run_sync(candidate.reset, task_id)
                        sim = candidate
                        break
                    except Exception as exc:
                        candidate_url = getattr(candidate, "base_url", None)
                        candidate.close()
                        if candidate_url:
                            failed_urls.add(candidate_url)
                            continue
                        await websocket.send_json({"type": "error", "error": f"Simulator reset failed: {exc}"})
                        await websocket.close(code=1011, reason="Simulator reset failed")
                        return
                trajectory = [snapshot]
                ep_start_ts = time.monotonic()
                last_activity_ts = ep_start_ts
                await websocket.send_json(_wire_snapshot(snapshot, include_goal=True))

            while True:
                remaining_idle = idle_timeout_s - (time.monotonic() - last_activity_ts)
                if remaining_idle <= 0:
                    await websocket.send_json(
                        {"type": "error", "error": "Session closed after prolonged inactivity."}
                    )
                    await websocket.close(code=4408, reason="Idle timeout")
                    return
                try:
                    msg = await asyncio.wait_for(websocket.receive_json(), timeout=remaining_idle)
                except asyncio.TimeoutError:
                    await websocket.send_json(
                        {"type": "error", "error": "Session closed after prolonged inactivity."}
                    )
                    await websocket.close(code=4408, reason="Idle timeout")
                    return

                mtype = msg.get("type")

                if mtype == "release":
                    keep_resumable = False
                    await websocket.close(code=1000, reason="Session released")
                    return

                if mtype == "reset":
                    next_task = _sanitize_text(msg.get("task_id") or task_id, 128)
                    if next_task not in allowed_task_ids:
                        await websocket.send_json(
                            {"type": "error", "error": f"Unknown task_id: {next_task}"}
                        )
                        continue
                    task_id = next_task
                    snapshot = await anyio.to_thread.run_sync(sim.reset, task_id)
                    trajectory = [snapshot]
                    ep_start_ts = time.monotonic()
                    last_activity_ts = ep_start_ts
                    episode_committed = False
                    engine_state_uncertain = False
                    await websocket.send_json(_wire_snapshot(snapshot, include_goal=True))

                elif mtype == "step":
                    if engine_state_uncertain:
                        await websocket.send_json(
                            {"type": "error", "error": "Simulator step failed earlier. Save your recorded prefix or click Reset."}
                        )
                        continue
                    if snapshot["status"].get("done"):
                        await websocket.send_json(
                            {"type": "error", "error": "Episode finished. Save or reset to continue."}
                        )
                        continue
                    max_steps = int(snapshot["status"].get("max_steps", 400))
                    if len(trajectory) > max_steps:
                        await websocket.send_json(
                            {
                                "type": "error",
                                "error": f"Episode reached max_steps ({max_steps}). Save or reset to continue.",
                            }
                        )
                        continue
                    dx = float(msg.get("dx", 0.0))
                    dy = float(msg.get("dy", 0.0))
                    dz = float(msg.get("dz", 0.0))
                    dyaw = float(msg.get("dyaw", 0.0))
                    grip = None if msg.get("gripper") is None else float(msg["gripper"])
                    try:
                        snapshot = await anyio.to_thread.run_sync(
                            lambda: sim.step_cartesian(dx=dx, dy=dy, dz=dz, dyaw=dyaw, gripper=grip)
                        )
                    except Exception as exc:
                        engine_state_uncertain = True
                        await websocket.send_json(
                            {
                                "type": "error",
                                "error": f"Simulator step error ({exc}); you can Save the recorded steps so far or Reset.",
                            }
                        )
                        continue
                    trajectory.append(snapshot)
                    if dx or dy or dz or dyaw or grip is not None:
                        last_activity_ts = time.monotonic()
                    await websocket.send_json(_wire_snapshot(snapshot, include_goal=False))

                elif mtype == "joint_delta":
                    if engine_state_uncertain:
                        await websocket.send_json(
                            {"type": "error", "error": "Simulator step failed earlier. Save your recorded prefix or click Reset."}
                        )
                        continue
                    if snapshot["status"].get("done"):
                        await websocket.send_json(
                            {"type": "error", "error": "Episode finished. Save or reset to continue."}
                        )
                        continue
                    max_steps = int(snapshot["status"].get("max_steps", 400))
                    if len(trajectory) > max_steps:
                        await websocket.send_json(
                            {
                                "type": "error",
                                "error": f"Episode reached max_steps ({max_steps}). Save or reset to continue.",
                            }
                        )
                        continue
                    values = msg.get("values") or [0.0] * 6
                    gripper = float(msg.get("gripper", 1.0))
                    try:
                        snapshot = await anyio.to_thread.run_sync(sim.step_joint_delta, values, gripper)
                    except Exception as exc:
                        engine_state_uncertain = True
                        await websocket.send_json(
                            {
                                "type": "error",
                                "error": f"Simulator step error ({exc}); you can Save the recorded steps so far or Reset.",
                            }
                        )
                        continue
                    trajectory.append(snapshot)
                    last_activity_ts = time.monotonic()
                    await websocket.send_json(_wire_snapshot(snapshot, include_goal=False))

                elif mtype == "save":
                    if len(trajectory) < 2:
                        await websocket.send_json(
                            {"type": "error", "error": "Move the robot before saving an episode."}
                        )
                        continue

                    obs0 = trajectory[0]["observation"]
                    last_status = trajectory[-1]["status"]
                    ep_id = obs0["episode_id"]
                    notes = _sanitize_text(msg.get("notes"), 512)
                    duration_ms = max(0, int((time.monotonic() - ep_start_ts) * 1000))

                    # Idempotent save: if this episode_id was already committed, do not rewrite disk
                    existing_rec = db.get_episode(ep_id)
                    if existing_rec is not None:
                        record = existing_rec
                    else:
                        est_bytes = sum(
                            len(v) * 3 // 4
                            for entry in trajectory
                            for v in entry["observation"].get("images", {}).values()
                        ) + sum(len(v) * 3 // 4 for v in obs0.get("goal", {}).values())
                        async with storage_lock:
                            usage = db.get_storage_usage(
                                session_rec["prolific_pid"],
                                session_rec["study_id"],
                                session_rec["session_id"],
                            )
                            if (
                                usage["session_episodes"] + 1 > MAX_SESSION_EPISODES
                                or usage["session_bytes"] + est_bytes > MAX_SESSION_BYTES
                                or usage["total_bytes"] + est_bytes > MAX_TOTAL_BYTES
                            ):
                                await websocket.send_json(
                                    {
                                        "type": "error",
                                        "error": "Storage quota reached; cannot save more episodes.",
                                    }
                                )
                                continue

                            try:
                                total_bytes = await anyio.to_thread.run_sync(
                                    lambda: _persist_episode_files(
                                        episodes_dir,
                                        episode_id=ep_id,
                                        goal_images=obs0["goal"],
                                        trajectory=trajectory,
                                    )
                                )
                            except Exception:
                                logger.exception("Failed to write episode files for %s", ep_id)
                                await websocket.send_json(
                                    {"type": "error", "error": "Failed to write episode files; please retry Save."}
                                )
                                continue

                            wrong_part_val = last_status.get("wrong_part_penalty")
                            wrong_part_db = None if wrong_part_val is None else (1 if wrong_part_val else 0)
                            try:
                                record = db.insert_episode(
                                    {
                                        "episode_id": ep_id,
                                        "prolific_pid": session_rec["prolific_pid"],
                                        "study_id": session_rec["study_id"],
                                        "session_id": session_rec["session_id"],
                                        # Use the catalog task_id for study progress (steps.jsonl keeps obs0["task_id"] wire_id)
                                        "task_id": task_id,
                                        "instruction": obs0["instruction"],
                                        "sim_backend": last_status["backend"],
                                        "seed": getattr(sim, "seed", 0),
                                        "num_steps": len(trajectory),
                                        "duration_ms": duration_ms,
                                        "task_complete": 1 if last_status["task_complete"] else 0,
                                        "wrong_part_penalty": wrong_part_db,
                                        "storage_dir": ep_id,
                                        "total_bytes": total_bytes,
                                        "notes": notes,
                                        "review_status": "pending",
                                        "review_note": "",
                                        "recorded_at": utc_now_iso(),
                                    }
                                )
                            except Exception:
                                logger.exception("Failed to save episode %s to database", ep_id)
                                shutil.rmtree(episodes_dir / ep_id, ignore_errors=True)
                                await websocket.send_json(
                                    {"type": "error", "error": "Failed to save episode; please retry Save."}
                                )
                                continue
                    episode_committed = True

                    backend_name, backend_label = get_backend_info()
                    progress = db.get_session_progress(
                        session_rec["prolific_pid"],
                        session_rec["study_id"],
                        session_rec["session_id"],
                        sim_backend=backend_name,
                        allowed_task_ids=allowed_task_ids,
                    )
                    cfg = get_public_study_config(
                        backend_name=backend_name, backend_label=backend_label
                    )
                    req_complete = require_task_complete()
                    if req_complete:
                        qualifying_count = (
                            len(set(progress["completed_task_ids"]))
                            if cfg["target_episodes"] <= len(active_tasks)
                            else progress["completed_episodes_submitted"]
                        )
                    else:
                        qualifying_count = progress["episodes_submitted"]
                    payload: dict[str, Any] = {
                        "type": "saved",
                        "episode": record,
                        "episodes_submitted": qualifying_count,
                        "total_episodes_saved": progress["episodes_submitted"],
                        "target_episodes": cfg["target_episodes"],
                        "completed_task_ids": progress["completed_task_ids"],
                        "qualifying_task_ids": (
                            progress["completed_task_ids"]
                            if req_complete
                            else progress["all_task_ids"]
                        ),
                    }
                    if qualifying_count >= cfg["target_episodes"]:
                        payload.update(get_completion_details())
                    await websocket.send_json(payload)

                    # Auto-reset for the next episode
                    snapshot = await anyio.to_thread.run_sync(sim.reset, task_id)
                    trajectory = [snapshot]
                    ep_start_ts = time.monotonic()
                    last_activity_ts = ep_start_ts
                    episode_committed = False
                    engine_state_uncertain = False
                    await websocket.send_json(_wire_snapshot(snapshot, include_goal=True))

        except WebSocketDisconnect:
            if sim is not None and len(trajectory) >= 2 and not episode_committed:
                _evict_expired_resumable()
                displaced = resumable_sessions.pop(token, None)
                if displaced is not None:
                    displaced["sim"].close()
                while len(resumable_sessions) >= MAX_RESUMABLE_SESSIONS:
                    oldest_key = min(resumable_sessions, key=lambda k: resumable_sessions[k]["disconnected_at"])
                    old_entry = resumable_sessions.pop(oldest_key, None)
                    if old_entry is not None:
                        old_entry["sim"].close()
                resumable_sessions[token] = {
                    "sim": sim,
                    "trajectory": trajectory,
                    "ep_start_ts": ep_start_ts,
                    "task_id": task_id,
                    "engine_state_uncertain": engine_state_uncertain,
                    "disconnected_at": time.monotonic(),
                }
                keep_resumable = True
            return
        finally:
            if sim is not None and not keep_resumable:
                sim.close()

    async def api_list_episodes(request: Request) -> JSONResponse:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        params = request.query_params
        prolific_pid = params.get("prolific_pid") or None
        status = params.get("status") or None
        task_id = params.get("task_id") or None
        limit = _parse_int(params.get("limit"), 50, 1, 500)
        offset = _parse_int(params.get("offset"), 0, 0, 1_000_000)

        episodes, total_matching = db.list_episodes(
            prolific_pid=prolific_pid,
            status=status,
            task_id=task_id,
            limit=limit,
            offset=offset,
        )
        return JSONResponse(
            {
                "episodes": episodes,
                "total_matching": total_matching,
                "limit": limit,
                "offset": offset,
                "has_more": (offset + len(episodes)) < total_matching,
                "stats": db.get_stats(),
            }
        )

    async def api_get_episode(request: Request) -> JSONResponse:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        episode_id = request.path_params["episode_id"]
        ep = db.get_episode(episode_id)
        if not ep:
            return JSONResponse({"error": "Episode not found"}, status_code=404)

        steps_path = episodes_dir / ep["storage_dir"] / "steps.jsonl"
        steps: list[dict[str, Any]] = []
        if steps_path.is_file():
            for line in steps_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    steps.append(json.loads(line))
        return JSONResponse({"episode": ep, "steps": steps})

    async def api_get_episode_frame(request: Request) -> Response:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        episode_id = request.path_params["episode_id"]
        view = request.path_params["view"]
        if view not in VALID_VIEWS:
            return JSONResponse({"error": "Invalid camera view"}, status_code=400)

        ep = db.get_episode(episode_id)
        if not ep:
            return JSONResponse({"error": "Episode not found"}, status_code=404)

        ep_dir = episodes_dir / ep["storage_dir"]
        if request.query_params.get("goal") == "1":
            img_path = ep_dir / f"goal_{view}.jpg"
        else:
            step = _parse_int(request.query_params.get("step"), 0, 0, 100_000)
            img_path = ep_dir / "frames" / f"step_{step:04d}_{view}.jpg"

        if not img_path.is_file():
            return JSONResponse({"error": "Frame not found"}, status_code=404)
        return FileResponse(img_path, media_type="image/jpeg")

    async def api_update_episode(request: Request) -> JSONResponse:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        episode_id = request.path_params["episode_id"]
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

        review_status = body.get("review_status")
        if review_status is not None and review_status not in VALID_REVIEW_STATUSES:
            return JSONResponse(
                {"error": f"review_status must be one of {sorted(VALID_REVIEW_STATUSES)}"},
                status_code=400,
            )

        review_note = _sanitize_text(body.get("review_note"), 512) if "review_note" in body else None
        updated = db.update_episode(episode_id, review_status=review_status, review_note=review_note)
        if not updated:
            return JSONResponse({"error": "Episode not found"}, status_code=404)
        return JSONResponse({"episode": updated, "stats": db.get_stats()})

    async def api_delete_episode(request: Request) -> JSONResponse:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        episode_id = request.path_params["episode_id"]
        deleted = db.delete_episode(episode_id)
        if not deleted:
            return JSONResponse({"error": "Episode not found"}, status_code=404)
        ep_dir = episodes_dir / deleted["storage_dir"]
        if ep_dir.is_dir():
            shutil.rmtree(ep_dir, ignore_errors=True)
        return JSONResponse({"deleted": episode_id, "stats": db.get_stats()})

    async def api_export_jsonl(request: Request) -> Response:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        status = request.query_params.get("status") or None
        episodes, _ = db.list_episodes(status=status, limit=100_000, offset=0)
        lines = "\n".join(json.dumps(ep, ensure_ascii=False) for ep in episodes)
        if lines:
            lines += "\n"
        return PlainTextResponse(
            lines,
            media_type="application/x-ndjson",
            headers={"Content-Disposition": 'attachment; filename="manifest.jsonl"'},
        )

    async def api_export_csv(request: Request) -> Response:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        status = request.query_params.get("status") or None
        episodes, _ = db.list_episodes(status=status, limit=100_000, offset=0)
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=EXPORT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for ep in episodes:
            writer.writerow({k: _csv_safe(ep.get(k, "")) for k in EXPORT_FIELDS})
        return PlainTextResponse(
            buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="metadata.csv"'},
        )

    async def api_export_zip(request: Request) -> Response:
        auth_err = _check_admin_auth(request)
        if auth_err:
            return auth_err
        status = request.query_params.get("status") or None
        episodes, _ = db.list_episodes(status=status, limit=100_000, offset=0)
        tmp_path = await anyio.to_thread.run_sync(
            _build_export_zip, episodes_dir, episodes, EXPORT_FIELDS
        )
        suffix = f"-{status}" if status and status != "all" else ""
        return FileResponse(
            tmp_path,
            media_type="application/zip",
            filename=f"realitycheck-sim-dataset{suffix}.zip",
            background=BackgroundTask(lambda: tmp_path.unlink(missing_ok=True)),
        )

    async def api_admin_login(request: Request) -> JSONResponse:
        expected = os.environ.get("RC_ADMIN_TOKEN", "").strip()
        if not expected and not _allow_unauthenticated_admin():
            return JSONResponse(
                {"error": "Admin routes disabled: set RC_ADMIN_TOKEN on the server"},
                status_code=503,
            )
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON body"}, status_code=400)
        token = str(body.get("token") or "").strip()
        if expected and token != expected:
            return JSONResponse({"error": "Invalid admin token"}, status_code=401)
        resp = JSONResponse({"ok": True})
        if expected:
            resp.set_cookie(
                "rc_admin_token",
                token,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
                path="/api",
            )
        return resp

    routes = [
        Route("/healthz", healthz),
        Route("/", index),
        Route("/admin", admin_page),
        Route("/api/config", api_config, methods=["GET"]),
        Route("/api/admin/login", api_admin_login, methods=["POST"]),
        Route("/api/admin/config", api_admin_config, methods=["GET"]),
        Route("/api/sessions", api_create_session, methods=["POST"]),
        WebSocketRoute("/ws/teleop", ws_teleop),
        Route("/api/episodes", api_list_episodes, methods=["GET"]),
        Route("/api/episodes/{episode_id}", api_get_episode, methods=["GET"]),
        Route("/api/episodes/{episode_id}/frame/{view}", api_get_episode_frame, methods=["GET"]),
        Route("/api/episodes/{episode_id}", api_update_episode, methods=["PATCH"]),
        Route("/api/episodes/{episode_id}", api_delete_episode, methods=["DELETE"]),
        Route("/api/export/jsonl", api_export_jsonl, methods=["GET"]),
        Route("/api/export/csv", api_export_csv, methods=["GET"]),
        Route("/api/export/zip", api_export_zip, methods=["GET"]),
        Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
    ]
    return Starlette(routes=routes)
