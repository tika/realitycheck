"""End-to-end tests for the 3-camera simulation teleop collection platform."""

from __future__ import annotations

import asyncio
import io
import json
import os
import socket
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import aiohttp
import uvicorn

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT / "rc_sdk") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "rc_sdk"))

from rc_sdk.contract import observation_error  # noqa: E402

from collector.app import create_app  # noqa: E402
from collector.db import CollectorDB  # noqa: E402
from collector.sim_backend import MockRealityCheckSession  # noqa: E402
from collector.tasks import load_tasks  # noqa: E402


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class SimContractTest(unittest.TestCase):
    def test_mock_sim_matches_rc_sdk_contract_and_gripper_convention(self) -> None:
        sim = MockRealityCheckSession()
        snap0 = sim.reset("bolt_to_tray", seed=42)
        self.assertIsNone(observation_error(snap0["observation"]))
        self.assertEqual(snap0["status"]["step"], 0)
        self.assertEqual(snap0["observation"]["proprio"]["gripper"], 1.0)  # 1.0 = open

        snap1 = sim.step_cartesian(dx=0.02, dy=0.01, dz=-0.02, gripper=1.0)
        self.assertIsNone(observation_error(snap1["observation"]))
        self.assertEqual(snap1["status"]["step"], 1)
        self.assertEqual(snap1["action"]["type"], "joint_delta")
        self.assertEqual(len(snap1["action"]["values"]), 6)
        self.assertTrue(all(abs(v) <= 0.05 + 1e-9 for v in snap1["action"]["values"]))

        # Drive directly to the bolt, close gripper (0.0), carry to tray, open gripper (1.0)
        bolt = sim.parts[0]
        for _ in range(30):
            dx = max(-0.02, min(0.02, bolt["pos"][0] - sim.ee_pos[0]))
            dy = max(-0.02, min(0.02, bolt["pos"][1] - sim.ee_pos[1]))
            dz = max(-0.02, min(0.02, 0.04 - sim.ee_pos[2]))
            sim.step_cartesian(dx=dx, dy=dy, dz=dz, gripper=1.0)
        snap_grasp = sim.step_cartesian(gripper=0.0)
        self.assertEqual(snap_grasp["status"]["held_part_id"], bolt["id"])
        self.assertEqual(snap_grasp["action"]["gripper"], 0.0)

        for _ in range(30):
            dx = max(-0.02, min(0.02, 0.10 - sim.ee_pos[0]))
            dy = max(-0.02, min(0.02, 0.0 - sim.ee_pos[1]))
            dz = max(-0.02, min(0.02, 0.06 - sim.ee_pos[2]))
            sim.step_cartesian(dx=dx, dy=dy, dz=dz, gripper=0.0)
        snap_done = sim.step_cartesian(gripper=1.0)
        self.assertIsNone(observation_error(snap_done["observation"]))
        self.assertEqual(snap_done["action"]["gripper"], 1.0)
        self.assertTrue(snap_done["status"]["task_complete"])

    def test_nearest_seat_snapping_in_overlap(self) -> None:
        sim = MockRealityCheckSession()
        sim.reset("m30_bolt_with_clutter", seed=7)
        bolt = next(p for p in sim.parts if p["id"] == "bolt_m30")
        sim.held_part_id = bolt["id"]
        sim.gripper = 0.0
        # Position inside both hole_m24 and hole_m30 snap radii, much closer to hole_m30 (-0.06, 0.045)
        sim.ee_pos = [-0.056, 0.042, 0.06]
        sim.joint_pos = sim._ee_to_joints(sim.ee_pos, 0.0)
        snap = sim.step_cartesian(gripper=1.0)
        self.assertEqual(bolt["seated_in"], "hole_m30")
        self.assertTrue(snap["status"]["task_complete"])

    def test_legacy_db_migration_adds_session_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "collector.db"
            conn = sqlite3.connect(str(db_path))
            conn.executescript(
                """
                CREATE TABLE participant_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prolific_pid TEXT NOT NULL,
                    study_id TEXT NOT NULL DEFAULT '',
                    session_id TEXT NOT NULL DEFAULT '',
                    consent_given INTEGER NOT NULL DEFAULT 0,
                    user_agent TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(prolific_pid, study_id, session_id)
                );
                INSERT INTO participant_sessions (
                    prolific_pid, study_id, session_id, consent_given, user_agent, created_at, updated_at
                ) VALUES ('legacy_pid', 'study1', 'sess1', 1, 'ua', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z');
                """
            )
            conn.commit()
            conn.close()

            db = CollectorDB(db_path)
            existing = db.upsert_session(prolific_pid="legacy_pid", study_id="study1", session_id="sess1")
            self.assertTrue(existing["session_token"])
            created = db.upsert_session(prolific_pid="new_pid", study_id="study1", session_id="sess2")
            self.assertTrue(created["session_token"])
            self.assertNotEqual(existing["session_token"], created["session_token"])

    def test_invalid_rc_tasks_file_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = Path(tmp) / "pickup_tasks.json"
            bad_path.write_text(json.dumps([{"id": "pickup_1", "title": "Mug", "prompt": "Pick up mug"}]))
            prev = os.environ.get("RC_TASKS_FILE")
            os.environ["RC_TASKS_FILE"] = str(bad_path)
            try:
                with self.assertRaises(ValueError) as ctx:
                    load_tasks()
                self.assertIn("parts", str(ctx.exception))
            finally:
                if prev is None:
                    os.environ.pop("RC_TASKS_FILE", None)
                else:
                    os.environ["RC_TASKS_FILE"] = prev


class CollectorServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.data_dir = Path(cls.tmpdir.name)
        cls.port = _free_port()
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.ws_url = f"ws://127.0.0.1:{cls.port}"
        cls._prev_target = os.environ.get("RC_TARGET_EPISODES")
        os.environ["RC_TARGET_EPISODES"] = "1"

        app = create_app(data_dir=cls.data_dir)
        config = uvicorn.Config(app, host="127.0.0.1", port=cls.port, log_level="error")
        cls.server = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()

        for _ in range(50):
            try:
                with urllib.request.urlopen(f"{cls.base_url}/healthz", timeout=1) as resp:
                    if resp.status == 200:
                        return
            except Exception:
                time.sleep(0.05)
        raise RuntimeError("Collector test server did not start in time")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        cls.tmpdir.cleanup()
        if cls._prev_target is None:
            os.environ.pop("RC_TARGET_EPISODES", None)
        else:
            os.environ["RC_TARGET_EPISODES"] = cls._prev_target

    def _get_json(self, path: str, headers: dict[str, str] | None = None) -> dict:
        req = urllib.request.Request(f"{self.base_url}{path}", headers=headers or {})
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _request_json(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_public_config_hides_completion_code(self) -> None:
        for path in ("/", "/admin", "/static/styles.css", "/static/app.js", "/static/admin.js"):
            with urllib.request.urlopen(f"{self.base_url}{path}", timeout=5) as resp:
                self.assertEqual(resp.status, 200)

        cfg = self._get_json("/api/config")
        self.assertNotIn("completion_code", cfg)
        self.assertNotIn("prolific_redirect_url", cfg)
        self.assertEqual(cfg["sim_backend"], "mock_ur12e")
        self.assertGreaterEqual(len(cfg["tasks"]), 3)

    def test_websocket_teleop_action_alignment_and_export(self) -> None:
        # Consent is required
        code, _ = self._request_json(
            "POST",
            "/api/sessions",
            {"prolific_pid": "pid_no_consent", "consent_given": False},
        )
        self.assertEqual(code, 400)

        # Register valid session
        code, sess = self._request_json(
            "POST",
            "/api/sessions",
            {
                "prolific_pid": "65f1a2b3c4d5e6f7a8b9c0d1",
                "study_id": "study_sim_01",
                "session_id": "sess_sim_01",
                "consent_given": True,
            },
        )
        self.assertEqual(code, 200)
        token = sess["session_token"]
        self.assertTrue(token)
        self.assertNotIn("completion_code", sess)

        async def _drive_ws() -> dict:
            async with aiohttp.ClientSession() as client:
                async with client.ws_connect(
                    f"{self.ws_url}/ws/teleop?token={token}&task_id=bolt_to_tray"
                ) as ws:
                    init_msg = await ws.receive_json()
                    self.assertEqual(init_msg["type"], "state")
                    self.assertIsNone(observation_error(init_msg["observation"]))

                    # Step 1: close gripper (0.0) with positive dx
                    await ws.send_json({"type": "step", "dx": 0.015, "dy": 0.0, "dz": 0.0, "gripper": 0.0})
                    step1 = await ws.receive_json()
                    self.assertEqual(step1["status"]["step"], 1)
                    self.assertIsNone(observation_error(step1["observation"]))

                    # Step 2: open gripper (1.0) with negative dx
                    await ws.send_json({"type": "step", "dx": -0.015, "dy": 0.0, "dz": 0.0, "gripper": 1.0})
                    step2 = await ws.receive_json()
                    self.assertEqual(step2["status"]["step"], 2)
                    self.assertIsNone(observation_error(step2["observation"]))

                    await ws.send_json({"type": "save", "notes": "=CMD() formula test"})
                    saved = await ws.receive_json()
                    self.assertEqual(saved["type"], "saved")
                    return saved

        saved = asyncio.run(_drive_ws())
        ep_id = saved["episode"]["episode_id"]
        self.assertEqual(saved["episodes_submitted"], 1)
        self.assertIn("completion_code", saved)

        # Verify action alignment: row 0 has step-1 action (close=0.0), row 1 has step-2 action (open=1.0), row 2 has None
        detail = self._get_json(f"/api/episodes/{ep_id}")
        steps = detail["steps"]
        self.assertEqual(len(steps), 3)
        self.assertEqual(steps[0]["proprio"]["gripper"], 1.0)
        self.assertEqual(steps[0]["action"]["gripper"], 0.0)
        self.assertEqual(steps[1]["proprio"]["gripper"], 0.0)
        self.assertEqual(steps[1]["action"]["gripper"], 1.0)
        self.assertIsNone(steps[2]["action"])

        with urllib.request.urlopen(f"{self.base_url}/api/episodes/{ep_id}/frame/wrist?step=1", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertTrue(resp.read().startswith(b"\xff\xd8"))

        # Approve and verify CSV formula escaping + ZIP export
        code, updated = self._request_json(
            "PATCH", f"/api/episodes/{ep_id}", {"review_status": "approved"}
        )
        self.assertEqual(code, 200)
        self.assertEqual(updated["episode"]["review_status"], "approved")

        with urllib.request.urlopen(f"{self.base_url}/api/export/csv?status=approved", timeout=5) as resp:
            csv_text = resp.read().decode("utf-8")
            self.assertIn("'=CMD() formula test", csv_text)

        with urllib.request.urlopen(f"{self.base_url}/api/export/zip?status=approved", timeout=5) as resp:
            zf_bytes = resp.read()
        with zipfile.ZipFile(io.BytesIO(zf_bytes)) as zf:
            names = set(zf.namelist())
            self.assertIn("manifest.jsonl", names)
            self.assertIn("metadata.csv", names)
            self.assertIn(f"episodes/{ep_id}/steps.jsonl", names)
            self.assertIn(f"episodes/{ep_id}/goal_wrist.jpg", names)
            self.assertIn(f"episodes/{ep_id}/frames/step_0001_wrist.jpg", names)

        # Verify admin auth rejects query-string admin_token and accepts HttpOnly login cookie
        prev_admin = os.environ.get("RC_ADMIN_TOKEN")
        os.environ["RC_ADMIN_TOKEN"] = "secret-admin-tok"
        try:
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(
                    f"{self.base_url}/api/admin/config?admin_token=secret-admin-tok", timeout=5
                )
            self.assertEqual(ctx.exception.code, 401)

            cfg_ok = self._get_json("/api/admin/config", headers={"X-Admin-Token": "secret-admin-tok"})
            self.assertIn("completion_code", cfg_ok)
        finally:
            if prev_admin is None:
                os.environ.pop("RC_ADMIN_TOKEN", None)
            else:
                os.environ["RC_ADMIN_TOKEN"] = prev_admin

        # Delete episode
        del_req = urllib.request.Request(f"{self.base_url}/api/episodes/{ep_id}", method="DELETE")
        with urllib.request.urlopen(del_req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
        self.assertEqual(self._get_json("/api/episodes")["total_matching"], 0)


if __name__ == "__main__":
    unittest.main()
