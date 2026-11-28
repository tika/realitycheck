"""SQLite persistence for participant sessions and simulated 3-camera teleop episodes."""

from __future__ import annotations

import secrets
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
                    session_token TEXT NOT NULL UNIQUE,
                    prolific_pid TEXT NOT NULL,
                    study_id TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL DEFAULT '',
                    consent_given INTEGER NOT NULL DEFAULT 0,
                    user_agent TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(prolific_pid, study_id, session_id)
                );

                CREATE TABLE IF NOT EXISTS episodes (
                    episode_id TEXT PRIMARY KEY,
                    prolific_pid TEXT NOT NULL,
                    study_id TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL DEFAULT '',
                    task_id TEXT NOT NULL,
                    instruction TEXT NOT NULL DEFAULT '',
                    sim_backend TEXT NOT NULL DEFAULT 'mock_ur12e',
                    seed INTEGER NOT NULL DEFAULT 0,
                    num_steps INTEGER NOT NULL DEFAULT 0,
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    task_complete INTEGER NOT NULL DEFAULT 0,
                    wrong_part_penalty INTEGER DEFAULT NULL,
                    storage_dir TEXT NOT NULL,
                    total_bytes INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    review_status TEXT NOT NULL DEFAULT 'pending',
                    review_note TEXT NOT NULL DEFAULT '',
                    recorded_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_episodes_pid ON episodes(prolific_pid);
                CREATE INDEX IF NOT EXISTS idx_episodes_status ON episodes(review_status);
                CREATE INDEX IF NOT EXISTS idx_episodes_recorded ON episodes(recorded_at DESC);
                """
            )
            self._migrate_participant_sessions_if_needed(conn)
            self._migrate_episodes_wrong_part_nullable_if_needed(conn)

    def _migrate_episodes_wrong_part_nullable_if_needed(self, conn: sqlite3.Connection) -> None:
        """Allow NULL in episodes.wrong_part_penalty for existing DBs upgraded to engine mode."""
        cols = conn.execute("PRAGMA table_info(episodes)").fetchall()
        wp_col = next((c for c in cols if c["name"] == "wrong_part_penalty"), None)
        if wp_col is None or wp_col["notnull"] == 0:
            return
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DROP TABLE IF EXISTS episodes_new")
        conn.execute(
            """
            CREATE TABLE episodes_new (
                episode_id TEXT PRIMARY KEY,
                prolific_pid TEXT NOT NULL,
                study_id TEXT NOT NULL DEFAULT '',
                session_id TEXT NOT NULL DEFAULT '',
                task_id TEXT NOT NULL,
                instruction TEXT NOT NULL DEFAULT '',
                sim_backend TEXT NOT NULL DEFAULT 'mock_ur12e',
                seed INTEGER NOT NULL DEFAULT 0,
                num_steps INTEGER NOT NULL DEFAULT 0,
                duration_ms INTEGER NOT NULL DEFAULT 0,
                task_complete INTEGER NOT NULL DEFAULT 0,
                wrong_part_penalty INTEGER DEFAULT NULL,
                storage_dir TEXT NOT NULL,
                total_bytes INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                review_status TEXT NOT NULL DEFAULT 'pending',
                review_note TEXT NOT NULL DEFAULT '',
                recorded_at TEXT NOT NULL
            )
            """
        )
        conn.execute("INSERT INTO episodes_new SELECT * FROM episodes")
        conn.execute("DROP TABLE episodes")
        conn.execute("ALTER TABLE episodes_new RENAME TO episodes")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_episodes_pid ON episodes(prolific_pid)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_episodes_status ON episodes(review_status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_episodes_recorded ON episodes(recorded_at DESC)")

    def _migrate_participant_sessions_if_needed(self, conn: sqlite3.Connection) -> None:
        conn.execute("BEGIN IMMEDIATE")
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(participant_sessions)").fetchall()}
        if "session_token" in cols:
            conn.commit()
            return
        existing = conn.execute(
            """
            SELECT id, prolific_pid, study_id, session_id, consent_given, user_agent, created_at, updated_at
            FROM participant_sessions
            """
        ).fetchall()
        conn.execute(
            """
            CREATE TABLE participant_sessions_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_token TEXT NOT NULL UNIQUE,
                prolific_pid TEXT NOT NULL,
                study_id TEXT NOT NULL DEFAULT '',
                session_id TEXT NOT NULL DEFAULT '',
                consent_given INTEGER NOT NULL DEFAULT 0,
                user_agent TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(prolific_pid, study_id, session_id)
            )
            """
        )
        for row in existing:
            conn.execute(
                """
                INSERT INTO participant_sessions_new (
                    id, session_token, prolific_pid, study_id, session_id,
                    consent_given, user_agent, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["id"],
                    secrets.token_urlsafe(24),
                    row["prolific_pid"],
                    row["study_id"],
                    row["session_id"],
                    row["consent_given"],
                    row["user_agent"],
                    row["created_at"],
                    row["updated_at"],
                ),
            )
        conn.execute("DROP TABLE participant_sessions")
        conn.execute("ALTER TABLE participant_sessions_new RENAME TO participant_sessions")

    def upsert_session(
        self,
        *,
        prolific_pid: str,
        study_id: str = "",
        session_id: str = "",
        consent_given: bool = True,
        user_agent: str = "",
        supplied_token: str = "",
    ) -> dict[str, Any]:
        now = utc_now_iso()
        new_token = secrets.token_urlsafe(24)
        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT session_token FROM participant_sessions
                WHERE prolific_pid = ? AND study_id = ? AND session_id = ?
                """,
                (prolific_pid, study_id, session_id),
            ).fetchone()

            if existing:
                token = existing["session_token"]
                if not supplied_token or not secrets.compare_digest(supplied_token, token):
                    raise PermissionError(
                        "Existing participant session requires its original browser session cookie."
                    )
                conn.execute(
                    """
                    UPDATE participant_sessions
                    SET consent_given = MAX(consent_given, ?),
                        user_agent = CASE WHEN ? != '' THEN ? ELSE user_agent END,
                        updated_at = ?
                    WHERE session_token = ?
                    """,
                    (1 if consent_given else 0, user_agent, user_agent, now, token),
                )
            else:
                # Reject creating a new SESSION_ID for an existing (prolific_pid, study_id) without its original cookie
                prior_rows = conn.execute(
                    """
                    SELECT session_token FROM participant_sessions
                    WHERE prolific_pid = ? AND study_id = ?
                    """,
                    (prolific_pid, study_id),
                ).fetchall()
                if prior_rows:
                    matched = any(
                        supplied_token and secrets.compare_digest(supplied_token, r["session_token"])
                        for r in prior_rows
                    )
                    if not matched:
                        raise PermissionError(
                            "Existing participant identity requires its original browser session cookie."
                        )
                token = new_token
                conn.execute(
                    """
                    INSERT INTO participant_sessions (
                        session_token, prolific_pid, study_id, session_id,
                        consent_given, user_agent, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        token,
                        prolific_pid,
                        study_id,
                        session_id,
                        1 if consent_given else 0,
                        user_agent,
                        now,
                        now,
                    ),
                )

            episodes = conn.execute(
                """
                SELECT episode_id, task_id, num_steps, task_complete, review_status, recorded_at
                FROM episodes
                WHERE prolific_pid = ? AND study_id = ? AND session_id = ?
                ORDER BY recorded_at ASC
                """,
                (prolific_pid, study_id, session_id),
            ).fetchall()

        ep_list = [dict(row) for row in episodes]
        completed = [e for e in ep_list if e["task_complete"]]
        return {
            "session_token": token,
            "prolific_pid": prolific_pid,
            "study_id": study_id,
            "session_id": session_id,
            "episodes_submitted": len(ep_list),
            "completed_episodes_submitted": len(completed),
            "completed_task_ids": [e["task_id"] for e in completed],
            "all_task_ids": [e["task_id"] for e in ep_list],
            "episodes": ep_list,
        }

    def get_session_by_token(self, session_token: str) -> dict[str, Any] | None:
        if not session_token:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM participant_sessions WHERE session_token = ?",
                (session_token,),
            ).fetchone()
        return dict(row) if row else None

    def get_session_progress(
        self,
        prolific_pid: str,
        study_id: str,
        session_id: str,
        *,
        sim_backend: str | None = None,
        allowed_task_ids: set[str] | None = None,
    ) -> dict[str, Any]:
        # Scope progress by exact (prolific_pid, study_id) so changing only SESSION_ID cannot reset a finished PID
        clauses = ["prolific_pid = ?", "study_id = ?"]
        params: list[Any] = [prolific_pid, study_id]
        if sim_backend:
            clauses.append("sim_backend = ?")
            params.append(sim_backend)
        with self._connect() as conn:
            episodes = conn.execute(
                f"""
                SELECT episode_id, task_id, num_steps, task_complete, review_status, recorded_at
                FROM episodes
                WHERE {' AND '.join(clauses)}
                ORDER BY recorded_at ASC
                """,
                params,
            ).fetchall()
        ep_list = [
            dict(row)
            for row in episodes
            if allowed_task_ids is None or row["task_id"] in allowed_task_ids
        ]
        completed = [e for e in ep_list if e["task_complete"]]
        return {
            "episodes_submitted": len(ep_list),
            "completed_episodes_submitted": len(completed),
            "completed_task_ids": [e["task_id"] for e in completed],
            "all_task_ids": [e["task_id"] for e in ep_list],
            "episodes": ep_list,
        }

    def get_storage_usage(self, prolific_pid: str, study_id: str, session_id: str) -> dict[str, int]:
        with self._connect() as conn:
            sess = conn.execute(
                """
                SELECT COUNT(*) AS n, COALESCE(SUM(total_bytes), 0) AS b
                FROM episodes
                WHERE prolific_pid = ? AND study_id = ? AND session_id = ?
                """,
                (prolific_pid, study_id, session_id),
            ).fetchone()
            glob = conn.execute(
                "SELECT COALESCE(SUM(total_bytes), 0) AS b FROM episodes"
            ).fetchone()
        return {
            "session_episodes": int(sess["n"]),
            "session_bytes": int(sess["b"]),
            "total_bytes": int(glob["b"]),
        }

    def insert_episode(self, episode: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO episodes (
                    episode_id, prolific_pid, study_id, session_id,
                    task_id, instruction, sim_backend, seed,
                    num_steps, duration_ms, task_complete, wrong_part_penalty,
                    storage_dir, total_bytes, notes,
                    review_status, review_note, recorded_at
                ) VALUES (
                    :episode_id, :prolific_pid, :study_id, :session_id,
                    :task_id, :instruction, :sim_backend, :seed,
                    :num_steps, :duration_ms, :task_complete, :wrong_part_penalty,
                    :storage_dir, :total_bytes, :notes,
                    :review_status, :review_note, :recorded_at
                )
                """,
                episode,
            )
            row = conn.execute(
                "SELECT * FROM episodes WHERE episode_id = ?",
                (episode["episode_id"],),
            ).fetchone()
        return dict(row)

    def get_episode(self, episode_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM episodes WHERE episode_id = ?",
                (episode_id,),
            ).fetchone()
        return dict(row) if row else None

    def list_episodes(
        self,
        *,
        prolific_pid: str | None = None,
        status: str | None = None,
        task_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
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
        count_sql = f"SELECT COUNT(*) AS cnt FROM episodes {where_sql}"
        list_sql = f"SELECT * FROM episodes {where_sql} ORDER BY recorded_at DESC LIMIT ? OFFSET ?"

        with self._connect() as conn:
            total = conn.execute(count_sql, params).fetchone()["cnt"]
            rows = conn.execute(list_sql, [*params, limit, offset]).fetchall()
        return [dict(r) for r in rows], int(total)

    def update_episode(
        self,
        episode_id: str,
        *,
        review_status: str | None = None,
        review_note: str | None = None,
    ) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        if review_status is not None:
            updates.append("review_status = ?")
            params.append(review_status)
        if review_note is not None:
            updates.append("review_note = ?")
            params.append(review_note)
        if not updates:
            return self.get_episode(episode_id)

        params.append(episode_id)
        with self._connect() as conn:
            conn.execute(f"UPDATE episodes SET {', '.join(updates)} WHERE episode_id = ?", params)
            row = conn.execute("SELECT * FROM episodes WHERE episode_id = ?", (episode_id,)).fetchone()
        return dict(row) if row else None

    def delete_episode(self, episode_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM episodes WHERE episode_id = ?", (episode_id,)).fetchone()
            if not row:
                return None
            conn.execute("DELETE FROM episodes WHERE episode_id = ?", (episode_id,))
        return dict(row)

    def get_stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            totals = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_episodes,
                    COUNT(DISTINCT prolific_pid) AS unique_participants,
                    COALESCE(SUM(num_steps), 0) AS total_steps,
                    COALESCE(SUM(duration_ms), 0) AS total_duration_ms,
                    COALESCE(SUM(total_bytes), 0) AS total_bytes,
                    SUM(CASE WHEN task_complete = 1 THEN 1 ELSE 0 END) AS completed_episodes,
                    SUM(CASE WHEN review_status = 'pending' THEN 1 ELSE 0 END) AS pending_episodes,
                    SUM(CASE WHEN review_status = 'approved' THEN 1 ELSE 0 END) AS approved_episodes,
                    SUM(CASE WHEN review_status = 'rejected' THEN 1 ELSE 0 END) AS rejected_episodes
                FROM episodes
                """
            ).fetchone()
        return {
            "total_episodes": totals["total_episodes"] or 0,
            "unique_participants": totals["unique_participants"] or 0,
            "total_steps": totals["total_steps"] or 0,
            "total_duration_ms": totals["total_duration_ms"] or 0,
            "total_bytes": totals["total_bytes"] or 0,
            "completed_episodes": totals["completed_episodes"] or 0,
            "pending_episodes": totals["pending_episodes"] or 0,
            "approved_episodes": totals["approved_episodes"] or 0,
            "rejected_episodes": totals["rejected_episodes"] or 0,
        }
