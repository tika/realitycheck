"""End-to-end HTTP tests for the pickup data collection web platform."""

from __future__ import annotations

import io
import json
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import uvicorn

from collector.app import create_app


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _encode_multipart(fields: dict[str, str], file_field: str, filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = "----RealityCheckTestBoundary7MA4YWxkTrZu0gW"
    lines: list[bytes] = []
    for k, v in fields.items():
        lines.append(f"--{boundary}\r\n".encode())
        lines.append(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode())
        lines.append(f"{v}\r\n".encode())
    lines.append(f"--{boundary}\r\n".encode())
    lines.append(
        f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'.encode()
    )
    lines.append(f"Content-Type: {content_type}\r\n\r\n".encode())
    lines.append(content + b"\r\n")
    lines.append(f"--{boundary}--\r\n".encode())
    return b"".join(lines), f"multipart/form-data; boundary={boundary}"


class CollectorServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.data_dir = Path(cls.tmpdir.name)
        cls.port = _free_port()
        cls.base_url = f"http://127.0.0.1:{cls.port}"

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

    def _get_json(self, path: str) -> dict:
        with urllib.request.urlopen(f"{self.base_url}{path}", timeout=5) as resp:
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

    def test_pages_and_config(self) -> None:
        for path in ("/", "/admin", "/static/styles.css", "/static/app.js", "/static/admin.js"):
            with urllib.request.urlopen(f"{self.base_url}{path}", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertGreater(len(resp.read()), 50)

        cfg = self._get_json("/api/config")
        self.assertGreaterEqual(cfg["target_clips"], 1)
        self.assertTrue(cfg["completion_code"])
        self.assertGreaterEqual(len(cfg["tasks"]), 3)

    def test_full_prolific_upload_review_and_export_flow(self) -> None:
        # 1. Register participant session
        status, sess = self._request_json(
            "POST",
            "/api/sessions",
            {
                "prolific_pid": "65f1a2b3c4d5e6f7a8b9c0d1",
                "study_id": "study_001",
                "session_id": "sess_001",
                "consent_given": True,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(sess["clips_submitted"], 0)

        # 2. Upload a pickup clip
        fake_webm = b"\x1a\x45\xdf\xa3" + b"\x00" * 512
        body, content_type = _encode_multipart(
            fields={
                "prolific_pid": "65f1a2b3c4d5e6f7a8b9c0d1",
                "study_id": "study_001",
                "session_id": "sess_001",
                "task_id": "pickup_cup",
                "task_prompt": "Pick up a cup",
                "object_label": "ceramic mug",
                "hand_used": "right",
                "duration_ms": "4200",
                "width": "1280",
                "height": "720",
                "mime_type": "video/webm",
                "notes": "clean grasp",
            },
            file_field="video",
            filename="pickup_cup.webm",
            content=fake_webm,
            content_type="video/webm",
        )
        req = urllib.request.Request(
            f"{self.base_url}/api/clips",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 201)
            uploaded = json.loads(resp.read().decode("utf-8"))

        clip_id = uploaded["clip"]["clip_id"]
        self.assertEqual(uploaded["clips_submitted"], 1)
        self.assertEqual(uploaded["clip"]["object_label"], "ceramic mug")

        # 3. Stream video back
        with urllib.request.urlopen(f"{self.base_url}/api/clips/{clip_id}/video", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.read(), fake_webm)

        # 4. List clips and approve
        listed = self._get_json("/api/clips?prolific_pid=65f1a2b3")
        self.assertEqual(len(listed["clips"]), 1)
        self.assertEqual(listed["stats"]["pending_clips"], 1)

        status, updated = self._request_json(
            "PATCH",
            f"/api/clips/{clip_id}",
            {"review_status": "approved", "review_note": "good framing"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["clip"]["review_status"], "approved")
        self.assertEqual(updated["stats"]["approved_clips"], 1)

        # 5. Export JSONL, CSV, and ZIP
        with urllib.request.urlopen(f"{self.base_url}/api/export/jsonl?status=approved", timeout=5) as resp:
            lines = [json.loads(line) for line in resp.read().decode("utf-8").splitlines() if line.strip()]
            self.assertEqual(len(lines), 1)
            self.assertEqual(lines[0]["clip_id"], clip_id)

        with urllib.request.urlopen(f"{self.base_url}/api/export/csv?status=approved", timeout=5) as resp:
            csv_text = resp.read().decode("utf-8")
            self.assertIn("ceramic mug", csv_text)
            self.assertIn("65f1a2b3c4d5e6f7a8b9c0d1", csv_text)

        with urllib.request.urlopen(f"{self.base_url}/api/export/zip?status=approved", timeout=5) as resp:
            zf_bytes = resp.read()
        with zipfile.ZipFile(io.BytesIO(zf_bytes)) as zf:
            names = set(zf.namelist())
            self.assertIn("manifest.jsonl", names)
            self.assertIn("metadata.csv", names)
            self.assertIn(f"clips/{clip_id}.webm", names)

        # 6. Delete clip
        del_req = urllib.request.Request(f"{self.base_url}/api/clips/{clip_id}", method="DELETE")
        with urllib.request.urlopen(del_req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
        self.assertEqual(len(self._get_json("/api/clips")["clips"]), 0)


if __name__ == "__main__":
    unittest.main()
