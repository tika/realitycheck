"""SQLite persistence for participant sessions and recorded pickup clips."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class CollectorDB:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS participant_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prolific_pid TEXT NOT NULL,
                    study_id TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL DEFAULT '',
                    consent_given INTEGER NOT NULL DEFAULT 0,
                    camera_label TEXT NOT NULL DEFAULT '',
                    user_agent TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(prolific_pid, study_id, session_id)
                );

                CREATE TABLE IF NOT EXISTS clips (
                    clip_id TEXT PRIMARY KEY,
                    prolific_pid TEXT NOT NULL,
                    study_id TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL DEFAULT '',
                    task_id TEXT NOT NULL,
                    task_prompt TEXT NOT NULL DEFAULT '',
                    object_label TEXT NOT NULL DEFAULT '',
                    hand_used TEXT NOT NULL DEFAULT 'right',
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    width INTEGER NOT NULL DEFAULT 0,
                    height INTEGER NOT NULL DEFAULT 0,
                    mime_type TEXT NOT NULL DEFAULT 'video/webm',
                    file_name TEXT NOT NULL,
                    file_size_bytes INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    review_status TEXT NOT NULL DEFAULT 'pending',
                    review_note TEXT NOT NULL DEFAULT '',
                    recorded_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_clips_pid ON clips(prolific_pid);
                CREATE INDEX IF NOT EXISTS idx_clips_status ON clips(review_status);
                CREATE INDEX IF NOT EXISTS idx_clips_recorded ON clips(recorded_at DESC);
                """
            )

    def upsert_session(
        self,
        *,
        prolific_pid: str,
        study_id: str = "",
        session_id: str = "",
        consent_given: bool = True,
        camera_label: str = "",
        user_agent: str = "",
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO participant_sessions (
                    prolific_pid, study_id, session_id, consent_given,
                    camera_label, user_agent, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(prolific_pid, study_id, session_id) DO UPDATE SET
                    consent_given = MAX(consent_given, excluded.consent_given),
                    camera_label = CASE WHEN excluded.camera_label != '' THEN excluded.camera_label ELSE camera_label END,
                    user_agent = CASE WHEN excluded.user_agent != '' THEN excluded.user_agent ELSE user_agent END,
                    updated_at = excluded.updated_at
                """,
                (
                    prolific_pid,
                    study_id,
                    session_id,
                    1 if consent_given else 0,
                    camera_label,
                    user_agent,
                    now,
                    now,
                ),
            )
            clips = conn.execute(
                """
                SELECT clip_id, task_id, object_label, duration_ms, review_status, recorded_at
                FROM clips
                WHERE prolific_pid = ? AND study_id = ? AND session_id = ?
                ORDER BY recorded_at ASC
                """,
                (prolific_pid, study_id, session_id),
            ).fetchall()

        clip_list = [dict(row) for row in clips]
        return {
            "prolific_pid": prolific_pid,
            "study_id": study_id,
            "session_id": session_id,
            "clips_submitted": len(clip_list),
            "completed_task_ids": [c["task_id"] for c in clip_list],
            "clips": clip_list,
        }

    def insert_clip(self, clip: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO clips (
                    clip_id, prolific_pid, study_id, session_id,
                    task_id, task_prompt, object_label, hand_used,
                    duration_ms, width, height, mime_type,
                    file_name, file_size_bytes, notes,
                    review_status, review_note, recorded_at
                ) VALUES (
                    :clip_id, :prolific_pid, :study_id, :session_id,
                    :task_id, :task_prompt, :object_label, :hand_used,
                    :duration_ms, :width, :height, :mime_type,
                    :file_name, :file_size_bytes, :notes,
                    :review_status, :review_note, :recorded_at
                )
                """,
                clip,
            )
            row = conn.execute("SELECT * FROM clips WHERE clip_id = ?", (clip["clip_id"],)).fetchone()
        return dict(row)

    def get_clip(self, clip_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM clips WHERE clip_id = ?", (clip_id,)).fetchone()
        return dict(row) if row else None

    def list_clips(
        self,
        *,
        prolific_pid: str | None = None,
        status: str | None = None,
        task_id: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if prolific_pid:
            clauses.append("prolific_pid LIKE ?")
            params.append(f"%{prolific_pid}%")
        if status and status != "all":
            clauses.append("review_status = ?")
            params.append(status)
        if task_id and task_id != "all":
            clauses.append("task_id = ?")
            params.append(task_id)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM clips {where_sql} ORDER BY recorded_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def update_clip(
        self,
        clip_id: str,
        *,
        review_status: str | None = None,
        review_note: str | None = None,
        object_label: str | None = None,
    ) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        if review_status is not None:
            updates.append("review_status = ?")
            params.append(review_status)
        if review_note is not None:
            updates.append("review_note = ?")
            params.append(review_note)
        if object_label is not None:
            updates.append("object_label = ?")
            params.append(object_label)
        if not updates:
            return self.get_clip(clip_id)

        params.append(clip_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE clips SET {', '.join(updates)} WHERE clip_id = ?", params)
            row = conn.execute("SELECT * FROM clips WHERE clip_id = ?", (clip_id,)).fetchone()
        return dict(row) if row else None

    def delete_clip(self, clip_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM clips WHERE clip_id = ?", (clip_id,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM clips WHERE clip_id = ?", (clip_id,))
        return dict(row)

    def get_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            totals = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_clips,
                    COUNT(DISTINCT prolific_pid) AS unique_participants,
                    COALESCE(SUM(duration_ms), 0) AS total_duration_ms,
                    COALESCE(SUM(file_size_bytes), 0) AS total_bytes,
                    SUM(CASE WHEN review_status = 'pending' THEN 1 ELSE 0 END) AS pending_clips,
                    SUM(CASE WHEN review_status = 'approved' THEN 1 ELSE 0 END) AS approved_clips,
                    SUM(CASE WHEN review_status = 'rejected' THEN 1 ELSE 0 END) AS rejected_clips
                FROM clips
                """
            ).fetchone()
        return {
            "total_clips": totals["total_clips"] or 0,
            "unique_participants": totals["unique_participants"] or 0,
            "total_duration_ms": totals["total_duration_ms"] or 0,
            "total_bytes": totals["total_bytes"] or 0,
            "pending_clips": totals["pending_clips"] or 0,
            "approved_clips": totals["approved_clips"] or 0,
            "rejected_clips": totals["rejected_clips"] or 0,
        }
