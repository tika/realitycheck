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
from collector.sim_backend import (  # noqa: E402
    EngineBusyError,
    MockRealityCheckSession,
    create_sim_session,
    get_active_tasks,
    get_backend_info,
)
from collector.tasks import get_completion_details, load_tasks  # noqa: E402


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class SimContractTest(unittest.TestCase):
    def test_mock_sim_matches_rc_sdk_contract_and_gripper_convention(self) -> None:
        sim = MockRealityCheckSession()
        snap0 = sim.reset("mock_bolt_to_tray", seed=42)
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
        sim.reset("mock_m30_bolt_with_clutter", seed=7)
        bolt = next(p for p in sim.parts if p["id"] == "bolt_m30")
        sim.held_part_id = bolt["id"]
        sim.gripper = 0.0
        # Position inside both hole_m24 and hole_m30 snap radii, much closer to hole_m30 (-0.06, 0.045)
        sim.ee_pos = [-0.056, 0.042, 0.14]
        sim.joint_pos = sim._ee_to_joints(sim.ee_pos, 0.0)
        snap = sim.step_cartesian(gripper=1.0)
        self.assertEqual(bolt["seated_in"], "hole_m30")
        self.assertTrue(snap["status"]["task_complete"])

    def test_high_drop_wrong_size_and_workspace_boundary_clamping(self) -> None:
        sim = MockRealityCheckSession()
        sim.reset("mock_bolt_to_tray", seed=11)
        bolt = sim.parts[0]

        # Dropping from 24 cm above the tray must NOT seat the bolt
        sim.held_part_id = bolt["id"]
        sim.gripper = 0.0
        sim.ee_pos = [0.10, 0.0, 0.24]
        sim.joint_pos = sim._ee_to_joints(sim.ee_pos, 0.0)
        snap_drop = sim.step_cartesian(gripper=1.0)
        self.assertIsNone(bolt["seated_in"])
        self.assertFalse(snap_drop["status"]["task_complete"])

        # M24 bolt must NOT fit into hole_m30 or hex_m30
        sim.held_part_id = bolt["id"]
        sim.gripper = 0.0
        sim.ee_pos = [-0.05, 0.045, 0.13]  # hole_m30
        sim.joint_pos = sim._ee_to_joints(sim.ee_pos, 0.0)
        sim.step_cartesian(gripper=1.0)
        self.assertIsNone(bolt["seated_in"])

        # Pushing into the floor must not drift joints or slide sideways
        sim.ee_pos = [0.0, -0.10, sim.EE_MIN[2]]
        sim.joint_pos = sim._ee_to_joints(sim.ee_pos, 0.0)
        y_before = sim.ee_pos[1]
        q_before = list(sim.joint_pos)
        for _ in range(15):
            sim.step_cartesian(dz=-0.02)
        self.assertAlmostEqual(sim.ee_pos[1], y_before, places=4)
        self.assertAlmostEqual(sim.joint_pos[0], q_before[0], places=4)

    def test_mock_tasks_do_not_reuse_judged_ids_or_hardcoded_code(self) -> None:
        ids = {t["id"] for t in load_tasks()}
        self.assertNotIn("bolt_to_tray", ids)
        self.assertNotIn("bolt_and_nut_to_fixture", ids)
        for task in load_tasks():
            low = task["instruction"].lower()
            self.assertNotIn("blue", low)
            self.assertNotIn("cyan", low)

        prev_code = os.environ.pop("PROLIFIC_COMPLETION_CODE", None)
        try:
            self.assertEqual(get_completion_details(), {})
        finally:
            if prev_code is not None:
                os.environ["PROLIFIC_COMPLETION_CODE"] = prev_code

        backend_name, _ = get_backend_info()
        self.assertEqual(backend_name, "mock_ur12e")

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
            with db._connect() as conn:
                row = conn.execute(
                    "SELECT session_token FROM participant_sessions WHERE prolific_pid = 'legacy_pid'"
                ).fetchone()
            self.assertTrue(row and row["session_token"])
            with self.assertRaises(PermissionError):
                db.upsert_session(prolific_pid="legacy_pid", study_id="study1", session_id="sess1")
            existing = db.upsert_session(
                prolific_pid="legacy_pid",
                study_id="study1",
                session_id="sess1",
                supplied_token=row["session_token"],
            )
            self.assertEqual(existing["session_token"], row["session_token"])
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
        cls.admin_token = "test-admin-secret"
        cls.admin_headers = {"X-Admin-Token": cls.admin_token}
        cls._saved_env = {
            k: os.environ.get(k)
            for k in (
                "RC_TARGET_EPISODES",
                "RC_ADMIN_TOKEN",
                "PROLIFIC_COMPLETION_CODE",
                "RC_REQUIRE_TASK_COMPLETE",
            )
        }
        os.environ["RC_TARGET_EPISODES"] = "1"
        os.environ["RC_ADMIN_TOKEN"] = cls.admin_token
        os.environ["PROLIFIC_COMPLETION_CODE"] = "TEST-CODE-99"
        os.environ["RC_REQUIRE_TASK_COMPLETE"] = "1"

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
        for k, v in cls._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def _get_json(self, path: str, headers: dict[str, str] | None = None) -> dict:
        req = urllib.request.Request(f"{self.base_url}{path}", headers=headers or {})
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _request_json(
        self, method: str, path: str, body: dict, headers: dict[str, str] | None = None
    ) -> tuple[int, dict]:
        req_headers = {"Content-Type": "application/json", **(headers or {})}
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(body).encode("utf-8"),
            headers=req_headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_admin_fails_closed_without_token_and_config_hides_code(self) -> None:
        for path in ("/", "/admin", "/static/styles.css", "/static/app.js", "/static/admin.js"):
            with urllib.request.urlopen(f"{self.base_url}{path}", timeout=5) as resp:
                self.assertEqual(resp.status, 200)

        cfg = self._get_json("/api/config")
        self.assertNotIn("completion_code", cfg)
        self.assertNotIn("prolific_redirect_url", cfg)
        self.assertEqual(cfg["sim_backend"], "mock_ur12e")
        self.assertTrue(cfg["require_task_complete"])

        # Unauthenticated admin call rejected with 401
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(f"{self.base_url}/api/admin/config", timeout=5)
        self.assertEqual(ctx.exception.code, 401)

        # Unset RC_ADMIN_TOKEN fails closed with 503
        os.environ.pop("RC_ADMIN_TOKEN", None)
        try:
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"{self.base_url}/api/admin/config", timeout=5)
            self.assertEqual(ctx.exception.code, 503)
        finally:
            os.environ["RC_ADMIN_TOKEN"] = self.admin_token

    def test_websocket_teleop_action_alignment_completion_gate_and_export(self) -> None:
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
                    f"{self.ws_url}/ws/teleop?token={token}&task_id=mock_bolt_to_tray"
                ) as ws:
                    init_msg = await ws.receive_json()
                    self.assertEqual(init_msg["type"], "state")
                    self.assertIsNone(observation_error(init_msg["observation"]))

                    # Step 1: close gripper (0.0) with positive dx (wire payload omits duplicate goal JPEGs)
                    await ws.send_json({"type": "step", "dx": 0.015, "dy": 0.0, "dz": 0.0, "gripper": 0.0})
                    step1 = await ws.receive_json()
                    self.assertEqual(step1["status"]["step"], 1)
                    self.assertNotIn("goal", step1["observation"])
                    self.assertIsNone(
                        observation_error({**step1["observation"], "goal": init_msg["observation"]["goal"]})
                    )

                    # Step 2: open gripper (1.0) with negative dx
                    await ws.send_json({"type": "step", "dx": -0.015, "dy": 0.0, "dz": 0.0, "gripper": 1.0})
                    step2 = await ws.receive_json()
                    self.assertEqual(step2["status"]["step"], 2)
                    self.assertIsNone(
                        observation_error({**step2["observation"], "goal": init_msg["observation"]["goal"]})
                    )

                    await ws.send_json({"type": "save", "notes": "=CMD() formula test"})
                    saved = await ws.receive_json()
                    self.assertEqual(saved["type"], "saved")
                    return saved

        saved = asyncio.run(_drive_ws())
        ep_id = saved["episode"]["episode_id"]
        # Incomplete episode does NOT earn Prolific completion code when RC_REQUIRE_TASK_COMPLETE=1
        self.assertEqual(saved["episodes_submitted"], 0)
        self.assertEqual(saved["total_episodes_saved"], 1)
        self.assertNotIn("completion_code", saved)

        # Verify action alignment: row 0 has step-1 action (close=0.0), row 1 has step-2 action (open=1.0), row 2 has None
        detail = self._get_json(f"/api/episodes/{ep_id}", headers=self.admin_headers)
        steps = detail["steps"]
        self.assertEqual(len(steps), 3)
        self.assertEqual(steps[0]["proprio"]["gripper"], 1.0)
        self.assertEqual(steps[0]["action"]["gripper"], 0.0)
        self.assertEqual(steps[1]["proprio"]["gripper"], 0.0)
        self.assertEqual(steps[1]["action"]["gripper"], 1.0)
        self.assertIsNone(steps[2]["action"])

        req_frame = urllib.request.Request(
            f"{self.base_url}/api/episodes/{ep_id}/frame/wrist?step=1",
            headers=self.admin_headers,
        )
        with urllib.request.urlopen(req_frame, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertTrue(resp.read().startswith(b"\xff\xd8"))

        # Approve and verify CSV formula escaping + ZIP export
        code, updated = self._request_json(
            "PATCH",
            f"/api/episodes/{ep_id}",
            {"review_status": "approved"},
            headers=self.admin_headers,
        )
        self.assertEqual(code, 200)
        self.assertEqual(updated["episode"]["review_status"], "approved")

        req_csv = urllib.request.Request(
            f"{self.base_url}/api/export/csv?status=approved", headers=self.admin_headers
        )
        with urllib.request.urlopen(req_csv, timeout=5) as resp:
            csv_text = resp.read().decode("utf-8")
            self.assertIn("'=CMD() formula test", csv_text)

        req_zip = urllib.request.Request(
            f"{self.base_url}/api/export/zip?status=approved", headers=self.admin_headers
        )
        with urllib.request.urlopen(req_zip, timeout=5) as resp:
            zf_bytes = resp.read()
        with zipfile.ZipFile(io.BytesIO(zf_bytes)) as zf:
            names = set(zf.namelist())
            self.assertIn("manifest.jsonl", names)
            self.assertIn("metadata.csv", names)
            self.assertIn(f"episodes/{ep_id}/steps.jsonl", names)
            self.assertIn(f"episodes/{ep_id}/goal_wrist.jpg", names)
            self.assertIn(f"episodes/{ep_id}/frames/step_0001_wrist.jpg", names)

        # Query-string admin_token must be rejected
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(
                f"{self.base_url}/api/admin/config?admin_token={self.admin_token}", timeout=5
            )
        self.assertEqual(ctx.exception.code, 401)

        # Delete episode
        del_req = urllib.request.Request(
            f"{self.base_url}/api/episodes/{ep_id}",
            method="DELETE",
            headers=self.admin_headers,
        )
        with urllib.request.urlopen(del_req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
        self.assertEqual(
            self._get_json("/api/episodes", headers=self.admin_headers)["total_matching"], 0
        )

    def test_session_validation_cookie_and_direct_joint_delta(self) -> None:
        # Non-object JSON, string "false" consent, and short PID "x" must return 400
        code, _ = self._request_json("POST", "/api/sessions", [])  # type: ignore[arg-type]
        self.assertEqual(code, 400)
        code, _ = self._request_json(
            "POST", "/api/sessions", {"prolific_pid": "valid_pid", "consent_given": "false"}
        )
        self.assertEqual(code, 400)
        code, _ = self._request_json(
            "POST", "/api/sessions", {"prolific_pid": "x", "consent_given": True}
        )
        self.assertEqual(code, 400)

        # Existing session cannot be hijacked without its cookie
        code, created = self._request_json(
            "POST",
            "/api/sessions",
            {"prolific_pid": "cookie_owner_1", "study_id": "s1", "session_id": "sess1", "consent_given": True},
        )
        self.assertEqual(code, 200)
        code, _ = self._request_json(
            "POST",
            "/api/sessions",
            {"prolific_pid": "cookie_owner_1", "study_id": "s1", "session_id": "sess1", "consent_given": True},
        )
        self.assertEqual(code, 403)
        code, resumed = self._request_json(
            "POST",
            "/api/sessions",
            {"prolific_pid": "cookie_owner_1", "study_id": "s1", "session_id": "sess1", "consent_given": True},
            headers={"Cookie": f"rc_session_token={created['session_token']}"},
        )
        self.assertEqual(code, 200)
        self.assertEqual(resumed["session_token"], created["session_token"])

        # Direct 6-joint delta inside workspace bounds preserves joints 3 and 4
        sim = MockRealityCheckSession()
        sim.reset("mock_bolt_to_tray", seed=3)
        q3_before = sim.joint_pos[3]
        snap = sim.step_joint_delta([0.0, 0.0, 0.0, 0.05, 0.0, 0.0], 1.0)
        self.assertAlmostEqual(sim.joint_pos[3] - q3_before, 0.05, places=5)
        self.assertAlmostEqual(snap["action"]["values"][3], 0.05, places=5)

    def test_rc_engine_http_adapter_contract_and_slot_lease(self) -> None:
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from collector.sim_backend import HOME_Q

        state = {"step": 0, "ep_id": "eng_ep_1", "reset_seed": None, "last_step_action": None}

        class FakeEngineHandler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:
                if self.path == "/tasks":
                    body = json.dumps({"tasks": [{"id": "bolt_to_tray", "title": "Bolt to Tray", "instruction": "Place bolt."}]}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                if self.path == "/reset":
                    if not isinstance(payload.get("seed"), int):
                        self.send_response(400)
                        self.end_headers()
                        self.wfile.write(b'{"error":"seed must be int"}')
                        return
                    state["step"] = 0
                    state["reset_seed"] = payload["seed"]
                    resp = {
                        "episode_id": state["ep_id"],
                        "done": False,
                        "observation": {
                            "schema_version": 3,
                            "step": 0,
                            "task_id": payload["task_id"],
                            "instruction": "Engine washer variant instruction",
                            "images": {"left": "", "wrist": "", "right": ""},
                            "goal": {"left": "", "wrist": "", "right": ""},
                            "proprio": {
                                "joint_pos": list(HOME_Q),
                                "joint_vel": [0.0] * 6,
                                "ee_pos": [0.5, 0.0, 0.4],
                                "ee_quat": [0.0, 0.0, 1.0, 0.0],
                                "gripper": 1.0,
                            },
                        },
                    }
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps(resp).encode())
                    return
                if self.path == "/step":
                    if payload.get("episode_id") != state["ep_id"]:
                        self.send_response(409)
                        self.end_headers()
                        self.wfile.write(b'{"error":"unknown_episode"}')
                        return
                    if state["step"] >= 2:
                        self.send_response(409)
                        self.end_headers()
                        self.wfile.write(b'{"error":"episode_done"}')
                        return
                    state["step"] += 1
                    state["last_step_action"] = payload["action"]
                    # Simulate lagging measured joint_pos and partial gripper opening (0.65)
                    lagged_q = [q - 0.02 for q in HOME_Q]
                    resp = {
                        "episode_id": state["ep_id"],
                        "done": state["step"] >= 2,
                        "success": state["step"] >= 2,
                        "info": {
                            "speed_scaled": {
                                "tcp_speed": 1 if state["step"] >= 2 else 0,
                                "elbow_speed": 0,
                                "joint_clamp": 0,
                            }
                        },
                        "observation": {
                            "schema_version": 3,
                            "step": state["step"],
                            "task_id": "bolt_to_tray",
                            "instruction": "Engine washer variant instruction",
                            "images": {"left": "", "wrist": "", "right": ""},
                            "goal": {"left": "", "wrist": "", "right": ""},
                            "proprio": {
                                "joint_pos": lagged_q,
                                "joint_vel": [0.0] * 6,
                                "ee_pos": [0.5, 0.0, 0.4],
                                "ee_quat": [0.0, 0.0, 1.0, 0.0],
                                "gripper": 0.65,
                            },
                        },
                    }
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps(resp).encode())
                    return

        srv = HTTPServer(("127.0.0.1", 0), FakeEngineHandler)
        eng_port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        prev_url = os.environ.get("RC_ENGINE_URL")
        os.environ["RC_ENGINE_URL"] = f"http://127.0.0.1:{eng_port}"
        try:
            tasks = get_active_tasks()
            self.assertEqual([tk["id"] for tk in tasks], ["bolt_to_tray"])

            sess = create_sim_session()
            try:
                # Second concurrent session must fail with EngineBusyError while slot is held
                with self.assertRaises(EngineBusyError):
                    create_sim_session()

                s0 = sess.reset("bolt_to_tray")
                self.assertIsInstance(state["reset_seed"], int)
                self.assertEqual(s0["observation"]["episode_id"], "eng_ep_1")
                self.assertIsNone(s0["status"]["wrong_part_penalty"])

                # Command gripper close (0.0), then move without gripper override -> must keep 0.0, not measured 0.65
                s1 = sess.step_cartesian(dx=0.01, gripper=0.0)
                self.assertEqual(s1["action"]["gripper"], 0.0)
                # All-zero speed_scaled dict must NOT invalidate target_joint_pos
                self.assertAlmostEqual(s1["target_joint_pos"][0], HOME_Q[0] + 0.02, places=5)
                s2 = sess.step_cartesian(dx=0.01)
                self.assertEqual(state["last_step_action"]["gripper"], 0.0)
                self.assertTrue(s2["status"]["done"])
                # Non-zero speed_scaled count invalidates target_joint_pos for the rest of the episode
                self.assertIsNone(s2["target_joint_pos"])
                # Stepping after done=True short-circuits instead of hitting 409 episode_done
                s3 = sess.step_cartesian(dx=0.01)
                self.assertEqual(s3["observation"]["step"], 2)
            finally:
                sess.close()

            # Slot is released after close()
            sess2 = create_sim_session()
            sess2.close()
        finally:
            if prev_url is None:
                os.environ.pop("RC_ENGINE_URL", None)
            else:
                os.environ["RC_ENGINE_URL"] = prev_url
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
