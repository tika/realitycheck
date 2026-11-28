import base64
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from experiments.flux_edit import flux3_edit


class FluxEditTests(unittest.TestCase):
    def test_match_input_is_rejected_before_any_request(self):
        with (
            patch.object(flux3_edit.urllib.request, "urlopen") as request,
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as error,
        ):
            flux3_edit.main(["source.jpg", "--run", "--resolution", "match_input"])
        self.assertEqual(error.exception.code, 2)
        request.assert_not_called()

    def test_polls_through_reasoning_and_generating_after_one_submission(self):
        poll_url = "https://example.invalid/poll"
        ready = {"status": "Ready", "result": {}}
        with (
            patch.object(flux3_edit.time, "sleep"),
            patch.object(flux3_edit, "call", side_effect=[
                {"id": "mock-id", "polling_url": poll_url},
                {"status": "Pending"}, {"status": "Reasoning"}, {"status": "Generating"}, ready,
            ]) as call,
        ):
            task, result = flux3_edit.edit("test-only", b"source image", "prompt", "768sq")
        self.assertEqual(task["id"], "mock-id")
        self.assertEqual(result, ready)
        self.assertEqual([request.args[0] for request in call.call_args_list], [flux3_edit.ENDPOINT, *[poll_url] * 4])

    def test_invalid_counts_fail_before_any_request(self):
        with patch.object(flux3_edit.urllib.request, "urlopen") as request, redirect_stderr(io.StringIO()):
            for flag, value in (("--loose", "-1"), ("--seated", "6"), ("--holes", "6")):
                with self.subTest(flag=flag), self.assertRaises(SystemExit) as error:
                    flux3_edit.main(["source.jpg", "--run", flag, value])
                self.assertEqual(error.exception.code, 2)
        request.assert_not_called()

    def test_resume_uses_matching_label_and_image_and_budgets_only_pending(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            sources = [root / name / "input.jpg" for name in ("one", "two")]
            for index, source in enumerate(sources):
                source.parent.mkdir()
                source.write_bytes(bytes([index]))
            output = root / "output"
            uploaded = []

            def request(url, **kwargs):
                if url == "https://example.invalid/result.jpg":
                    return io.BytesIO(b"mock generated image")
                if url.full_url == flux3_edit.ENDPOINT:
                    body = json.loads(url.data)
                    uploaded.append(base64.b64decode(body["images"][0]))
                    if len(uploaded) == 1:
                        sources[0].write_bytes(b"changed during request")
                    result = {"id": "mock-id", "polling_url": "https://example.invalid/poll"}
                else:
                    self.assertEqual(url.full_url, "https://example.invalid/poll")
                    result = {"status": "Ready", "result": {"sample": "https://example.invalid/result.jpg"}}
                return io.BytesIO(json.dumps(result).encode())

            def run(budget, *extra):
                flux3_edit.main([
                    *(str(source) for source in sources), "--out", str(output), "--run",
                    "--loose", "1", "--seated", "0", "--holes", "3", "--max-usd", budget, *extra,
                ])

            def labels():
                return [json.loads(line) for line in (output / "labels.jsonl").read_text().splitlines()]

            with (
                patch.dict(os.environ, {"BFL_API_KEY": "test-only"}),
                patch.object(flux3_edit.urllib.request, "urlopen", side_effect=request),
                patch.object(flux3_edit.time, "sleep"),
                redirect_stdout(io.StringIO()),
            ):
                run("0.09")
                first, second = labels()
                self.assertEqual(uploaded, [b"\x00", b"\x01"])
                self.assertEqual(first["source_sha256"], hashlib.sha256(uploaded[0]).hexdigest())
                self.assertNotEqual(first["job_id"], second["job_id"])
                sources[0].write_bytes(uploaded[0])
                run("0")
                self.assertEqual(len(uploaded), 2)
                with self.assertRaisesRegex(SystemExit, "exceeds --max-usd"):
                    run("0", "--resolution", "1k")
                self.assertEqual(len(uploaded), 2)
                (output / first["file"]).write_bytes(b"stale output")
                run("0.05")
                self.assertEqual(uploaded[-1], b"\x00")
                self.assertEqual(len(uploaded), 3)
                self.assertEqual(labels()[-1]["job_id"], first["job_id"])
                first["resolution"] = "1k"
                (output / "labels.jsonl").write_text(
                    "\n".join(json.dumps(row) for row in (first, second)) + "\n"
                )
                run("0.05")
                self.assertEqual(uploaded[-1], b"\x00")
                self.assertEqual(len(uploaded), 4)


if __name__ == "__main__":
    unittest.main()
