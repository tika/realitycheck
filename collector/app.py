"""Starlette web application for Reality Check pickup data collection."""

from __future__ import annotations

import csv
import io
import json
import os
import re
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from collector.db import CollectorDB, utc_now_iso
from collector.tasks import get_study_config

PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
VALID_REVIEW_STATUSES = {"pending", "approved", "rejected"}
VALID_HANDS = {"left", "right", "both"}
ALLOWED_EXTENSIONS = {".webm", ".mp4", ".mov", ".mkv", ".ogv"}
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._:@-]{1,128}$")


def _sanitize_text(value: Any, max_len: int = 256) -> str:
    if value is None:
        return ""
    return str(value).strip()[:max_len]


def _parse_int(value: Any, default: int = 0, min_val: int = 0, max_val: int = 10_000_000) -> int:
    try:
        parsed = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(min_val, min(max_val, parsed))


def _extension_for_upload(filename: str, mime_type: str) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix in ALLOWED_EXTENSIONS:
        return suffix
    lower_mime = (mime_type or "").lower()
    if "mp4" in lower_mime:
        return ".mp4"
    if "quicktime" in lower_mime:
        return ".mov"
    if "matroska" in lower_mime:
        return ".mkv"
    return ".webm"


def create_app(data_dir: Path | None = None) -> Starlette:
    resolved_data_dir = Path(
        data_dir or os.environ.get("RC_DATA_DIR") or (PACKAGE_DIR / "data")
    ).resolve()
    clips_dir = resolved_data_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    db = CollectorDB(resolved_data_dir / "collector.db")

    async def healthz(_request: Request) -> JSONResponse:
        return JSONResponse({"ok": True})

    async def index(_request: Request) -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    async def admin_page(_request: Request) -> FileResponse:
        return FileResponse(STATIC_DIR / "admin.html")

    async def api_config(_request: Request) -> JSONResponse:
        return JSONResponse(get_study_config())

    async def api_create_session(request: Request) -> JSONResponse:
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

        prolific_pid = _sanitize_text(body.get("prolific_pid"), 128)
        if not prolific_pid or not SAFE_ID_RE.fullmatch(prolific_pid):
            return JSONResponse(
                {"error": "prolific_pid must be 1-128 URL-safe characters"},
                status_code=400,
            )

        study_id = _sanitize_text(body.get("study_id"), 128)
        session_id = _sanitize_text(body.get("session_id"), 128)
        consent_given = bool(body.get("consent_given", True))
        camera_label = _sanitize_text(body.get("camera_label"), 256)
        user_agent = _sanitize_text(request.headers.get("user-agent", ""), 256)

        result = db.upsert_session(
            prolific_pid=prolific_pid,
            study_id=study_id,
            session_id=session_id,
            consent_given=consent_given,
            camera_label=camera_label,
            user_agent=user_agent,
        )
        config = get_study_config()
        result["target_clips"] = config["target_clips"]
        if result["clips_submitted"] >= config["target_clips"]:
            result["completion_code"] = config["completion_code"]
            result["prolific_redirect_url"] = config["prolific_redirect_url"]
        return JSONResponse(result)

    async def api_upload_clip(request: Request) -> JSONResponse:
        config = get_study_config()
        max_bytes = config["max_upload_mb"] * 1024 * 1024

        form = await request.form(max_part_size=max_bytes)
        upload = form.get("video")
        if upload is None or not hasattr(upload, "read"):
            return JSONResponse({"error": "Missing video file in form field 'video'"}, status_code=400)

        prolific_pid = _sanitize_text(form.get("prolific_pid"), 128)
        if not prolific_pid or not SAFE_ID_RE.fullmatch(prolific_pid):
            return JSONResponse(
                {"error": "prolific_pid is required and must be URL-safe"},
                status_code=400,
            )

        study_id = _sanitize_text(form.get("study_id"), 128)
        session_id = _sanitize_text(form.get("session_id"), 128)
        task_id = _sanitize_text(form.get("task_id"), 128) or "pickup_free_choice"
        task_prompt = _sanitize_text(form.get("task_prompt"), 512)
        object_label = _sanitize_text(form.get("object_label"), 128)
        hand_used = _sanitize_text(form.get("hand_used"), 16).lower()
        if hand_used not in VALID_HANDS:
            hand_used = "right"
        duration_ms = _parse_int(form.get("duration_ms"), 0)
        width = _parse_int(form.get("width"), 0, 0, 10000)
        height = _parse_int(form.get("height"), 0, 0, 10000)
        notes = _sanitize_text(form.get("notes"), 512)
        mime_type = _sanitize_text(
            form.get("mime_type") or getattr(upload, "content_type", "") or "video/webm",
            128,
        )

        payload = await upload.read()
        if not payload:
            return JSONResponse({"error": "Uploaded video is empty"}, status_code=400)
        if len(payload) > max_bytes:
            return JSONResponse(
                {"error": f"Video exceeds maximum size of {config['max_upload_mb']} MB"},
                status_code=413,
            )

        clip_id = f"clip_{uuid.uuid4().hex[:12]}"
        ext = _extension_for_upload(getattr(upload, "filename", ""), mime_type)
        file_name = f"{clip_id}{ext}"
        dest = clips_dir / file_name
        dest.write_bytes(payload)

        # Ensure participant session record exists
        db.upsert_session(
            prolific_pid=prolific_pid,
            study_id=study_id,
            session_id=session_id,
            consent_given=True,
            user_agent=_sanitize_text(request.headers.get("user-agent", ""), 256),
        )

        record = db.insert_clip(
            {
                "clip_id": clip_id,
                "prolific_pid": prolific_pid,
                "study_id": study_id,
                "session_id": session_id,
                "task_id": task_id,
                "task_prompt": task_prompt,
                "object_label": object_label,
                "hand_used": hand_used,
                "duration_ms": duration_ms,
                "width": width,
                "height": height,
                "mime_type": mime_type,
                "file_name": file_name,
                "file_size_bytes": len(payload),
                "notes": notes,
                "review_status": "pending",
                "review_note": "",
                "recorded_at": utc_now_iso(),
            }
        )

        progress = db.upsert_session(
            prolific_pid=prolific_pid,
            study_id=study_id,
            session_id=session_id,
            consent_given=True,
        )
        response_data: dict[str, Any] = {
            "clip": record,
            "clips_submitted": progress["clips_submitted"],
            "target_clips": config["target_clips"],
            "completed_task_ids": progress["completed_task_ids"],
        }
        if progress["clips_submitted"] >= config["target_clips"]:
            response_data["completion_code"] = config["completion_code"]
            response_data["prolific_redirect_url"] = config["prolific_redirect_url"]
        return JSONResponse(response_data, status_code=201)

    async def api_list_clips(request: Request) -> JSONResponse:
        params = request.query_params
        prolific_pid = params.get("prolific_pid") or None
        status = params.get("status") or None
        task_id = params.get("task_id") or None
        limit = _parse_int(params.get("limit"), 200, 1, 1000)
        offset = _parse_int(params.get("offset"), 0, 0, 1_000_000)

        clips = db.list_clips(
            prolific_pid=prolific_pid,
            status=status,
            task_id=task_id,
            limit=limit,
            offset=offset,
        )
        for clip in clips:
            clip["video_url"] = f"/api/clips/{clip['clip_id']}/video"
        return JSONResponse({"clips": clips, "stats": db.get_stats()})

    async def api_get_clip(request: Request) -> JSONResponse:
        clip_id = request.path_params["clip_id"]
        clip = db.get_clip(clip_id)
        if not clip:
            return JSONResponse({"error": "Clip not found"}, status_code=404)
        clip["video_url"] = f"/api/clips/{clip['clip_id']}/video"
        return JSONResponse(clip)

    async def api_get_clip_video(request: Request) -> Response:
        clip_id = request.path_params["clip_id"]
        clip = db.get_clip(clip_id)
        if not clip:
            return JSONResponse({"error": "Clip not found"}, status_code=404)
        file_path = clips_dir / clip["file_name"]
        if not file_path.is_file():
            return JSONResponse({"error": "Video file missing on disk"}, status_code=404)
        media_type = clip["mime_type"].split(";")[0].strip() or "video/webm"
        return FileResponse(file_path, media_type=media_type, filename=clip["file_name"])

    async def api_update_clip(request: Request) -> JSONResponse:
        clip_id = request.path_params["clip_id"]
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
        object_label = _sanitize_text(body.get("object_label"), 128) if "object_label" in body else None

        updated = db.update_clip(
            clip_id,
            review_status=review_status,
            review_note=review_note,
            object_label=object_label,
        )
        if not updated:
            return JSONResponse({"error": "Clip not found"}, status_code=404)
        updated["video_url"] = f"/api/clips/{updated['clip_id']}/video"
        return JSONResponse({"clip": updated, "stats": db.get_stats()})

    async def api_delete_clip(request: Request) -> JSONResponse:
        clip_id = request.path_params["clip_id"]
        deleted = db.delete_clip(clip_id)
        if not deleted:
            return JSONResponse({"error": "Clip not found"}, status_code=404)
        file_path = clips_dir / deleted["file_name"]
        if file_path.is_file():
            file_path.unlink(missing_ok=True)
        return JSONResponse({"deleted": clip_id, "stats": db.get_stats()})

    def _export_rows(status: str | None) -> list[dict[str, Any]]:
        clips = db.list_clips(status=status, limit=100_000, offset=0)
        for clip in clips:
            clip["relative_path"] = f"clips/{clip['file_name']}"
        return clips

    async def api_export_jsonl(request: Request) -> PlainTextResponse:
        status = request.query_params.get("status") or None
        clips = _export_rows(status)
        lines = "\n".join(json.dumps(c, ensure_ascii=False) for c in clips)
        if lines:
            lines += "\n"
        return PlainTextResponse(
            lines,
            media_type="application/x-ndjson",
            headers={"Content-Disposition": 'attachment; filename="manifest.jsonl"'},
        )

    async def api_export_csv(request: Request) -> PlainTextResponse:
        status = request.query_params.get("status") or None
        clips = _export_rows(status)
        fieldnames = [
            "clip_id",
            "prolific_pid",
            "study_id",
            "session_id",
            "task_id",
            "task_prompt",
            "object_label",
            "hand_used",
            "duration_ms",
            "width",
            "height",
            "mime_type",
            "file_name",
            "relative_path",
            "file_size_bytes",
            "notes",
            "review_status",
            "review_note",
            "recorded_at",
        ]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for clip in clips:
            writer.writerow(clip)
        return PlainTextResponse(
            buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="metadata.csv"'},
        )

    async def api_export_zip(request: Request) -> FileResponse:
        status = request.query_params.get("status") or None
        clips = _export_rows(status)
        tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
        tmp_path = Path(tmp.name)
        tmp.close()

        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_STORED) as zf:
            jsonl_body = "\n".join(json.dumps(c, ensure_ascii=False) for c in clips)
            if jsonl_body:
                jsonl_body += "\n"
            zf.writestr("manifest.jsonl", jsonl_body)

            fieldnames = [
                "clip_id",
                "prolific_pid",
                "study_id",
                "session_id",
                "task_id",
                "task_prompt",
                "object_label",
                "hand_used",
                "duration_ms",
                "width",
                "height",
                "mime_type",
                "file_name",
                "relative_path",
                "file_size_bytes",
                "notes",
                "review_status",
                "review_note",
                "recorded_at",
            ]
            csv_buf = io.StringIO()
            writer = csv.DictWriter(csv_buf, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for clip in clips:
                writer.writerow(clip)
            zf.writestr("metadata.csv", csv_buf.getvalue())

            for clip in clips:
                file_path = clips_dir / clip["file_name"]
                if file_path.is_file():
                    zf.write(file_path, arcname=f"clips/{clip['file_name']}")

        suffix = f"-{status}" if status and status != "all" else ""
        return FileResponse(
            tmp_path,
            media_type="application/zip",
            filename=f"realitycheck-pickup-dataset{suffix}.zip",
            background=BackgroundTask(lambda: tmp_path.unlink(missing_ok=True)),
        )

    routes = [
        Route("/healthz", healthz),
        Route("/", index),
        Route("/admin", admin_page),
        Route("/api/config", api_config, methods=["GET"]),
        Route("/api/sessions", api_create_session, methods=["POST"]),
        Route("/api/clips", api_upload_clip, methods=["POST"]),
        Route("/api/clips", api_list_clips, methods=["GET"]),
        Route("/api/clips/{clip_id}", api_get_clip, methods=["GET"]),
        Route("/api/clips/{clip_id}/video", api_get_clip_video, methods=["GET"]),
        Route("/api/clips/{clip_id}", api_update_clip, methods=["PATCH"]),
        Route("/api/clips/{clip_id}", api_delete_clip, methods=["DELETE"]),
        Route("/api/export/jsonl", api_export_jsonl, methods=["GET"]),
        Route("/api/export/csv", api_export_csv, methods=["GET"]),
        Route("/api/export/zip", api_export_zip, methods=["GET"]),
        Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
    ]
    return Starlette(routes=routes)


app = create_app()
