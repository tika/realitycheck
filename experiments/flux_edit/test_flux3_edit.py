import base64
from contextlib import redirect_stderr, redirect_stdout
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image

from experiments.flux_edit import flux3_edit


def sample_image():
    stream = io.BytesIO()
    Image.new("RGB", (2, 2)).save(stream, format="JPEG")
    return stream.getvalue()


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
        poll_url = "https://api.us1.bfl.ai/poll"
        ready = {"status": "Ready", "result": {}}
        with (
            patch.object(flux3_edit.time, "sleep"),
            patch.object(flux3_edit, "call", side_effect=[
                {"id": "mock-id", "polling_url": poll_url},
                {"status": "Pending"}, {"status": "Reasoning"}, {"status": "Generating"}, ready,
            ]) as call,
        ):
            task = flux3_edit.submit("test-only", b"source image", "prompt", "768sq")
            result = flux3_edit.poll("test-only", task)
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
                    return io.BytesIO(sample_image())
                if url.full_url == flux3_edit.ENDPOINT:
                    body = json.loads(url.data)
                    uploaded.append(base64.b64decode(body["images"][0]))
                    if len(uploaded) == 1:
                        sources[0].write_bytes(b"changed during request")
                    result = {"id": "mock-id", "polling_url": "https://api.us1.bfl.ai/poll"}
                else:
                    self.assertEqual(url.full_url, "https://api.us1.bfl.ai/poll")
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
                patch.object(flux3_edit.urllib.request, "build_opener") as opener,
                patch.object(flux3_edit.time, "sleep"),
                redirect_stdout(io.StringIO()),
            ):
                opener.return_value.open.side_effect = request
                run("0.09")
                first, second = labels()
                self.assertEqual(uploaded, [b"\x00", b"\x01"])
                self.assertEqual(first["source_sha256"], hashlib.sha256(uploaded[0]).hexdigest())
                self.assertNotEqual(first["job_id"], second["job_id"])
                sources[0].write_bytes(uploaded[0])
                run("0")
                self.assertEqual(len(uploaded), 2)
                run("0", "--source-license", "Corrected provenance")
                self.assertEqual({row["source_license"] for row in labels()}, {"Corrected provenance"})
                self.assertEqual(len(uploaded), 2)
                with self.assertRaisesRegex(SystemExit, "exceeds --max-usd"):
                    run("0", "--resolution", "1k")
                self.assertEqual(len(uploaded), 2)
                (output / first["file"]).write_bytes(b"stale output")
                run("0.05")
                self.assertEqual(uploaded[-1], b"\x00")
                self.assertEqual(len(uploaded), 3)
                self.assertEqual(labels()[-1]["job_id"], first["job_id"])
                self.assertNotEqual(labels()[-1]["file"], first["file"])
                self.assertEqual(len({row["file"] for row in labels()}), 3)
                first["resolution"] = "1k"
                (output / "labels.jsonl").write_text(
                    "\n".join(json.dumps(row) for row in (first, second)) + "\n"
                )
                run("0.05")
                self.assertEqual(uploaded[-1], b"\x00")
                self.assertEqual(len(uploaded), 4)

    def test_auth_refuses_unsafe_polling_urls_and_redirects(self):
        request = flux3_edit.urllib.request.Request(flux3_edit.ENDPOINT, headers={"x-key": "test-only"})
        handler = flux3_edit.BFLRedirectHandler()
        with patch.object(flux3_edit.urllib.request, "build_opener") as opener:
            for url in ("http://api.bfl.ai/poll", "https://api.bfl.ai.example.invalid/poll", "https://example.invalid/poll"):
                with self.subTest(url=url):
                    with self.assertRaisesRegex(ValueError, "HTTPS"):
                        flux3_edit.call(url, "test-only")
                    with self.assertRaisesRegex(ValueError, "HTTPS"):
                        handler.redirect_request(request, None, 302, "Found", {}, url)
            opener.assert_not_called()
        safe = handler.redirect_request(request, None, 302, "Found", {}, "https://api.eu1.bfl.ai/poll")
        self.assertEqual(safe.get_header("X-key"), "test-only")

    def test_download_redirects_must_stay_https(self):
        original = "https://example.invalid/image"
        with patch.object(flux3_edit.urllib.request, "build_opener") as opener:
            opener.return_value.open.return_value = io.BytesIO(sample_image())
            flux3_edit.download_image(original)
            handler, = opener.call_args.args
            request = flux3_edit.urllib.request.Request(original)
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                handler.redirect_request(request, None, 302, "Found", {}, "http://example.invalid/image")
            redirect = handler.redirect_request(request, None, 302, "Found", {}, "https://cdn.example.invalid/image")
            self.assertFalse(redirect.has_header("X-key"))
            opener.return_value.open.assert_called_once_with(original, timeout=60)

    def test_invalid_download_resumes_accepted_task_without_resubmitting(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.jpg"
            source.write_bytes(b"mock source")
            out = root / "output"
            args = [str(source), "--out", str(out), "--run", "--loose", "1", "--seated", "0", "--holes", "3"]
            task = {"id": "accepted", "polling_url": "https://api.us1.bfl.ai/poll"}
            with (
                patch.dict(os.environ, {"BFL_API_KEY": "test-only"}),
                patch.object(flux3_edit, "submit", return_value=task) as submit,
                patch.object(flux3_edit, "poll", return_value={"result": {"sample": "https://example.invalid/image"}}) as poll,
                patch.object(flux3_edit, "download_image", side_effect=[b"not an image", sample_image()]),
                redirect_stdout(io.StringIO()),
            ):
                with self.assertRaisesRegex(ValueError, "decodable"):
                    flux3_edit.main(args)
                state, = out.glob("*.task.json")
                self.assertEqual(json.loads(state.read_text()), task)
                flux3_edit.main([*args, "--max-usd", "0"])
                submit.assert_called_once()
                self.assertEqual(poll.call_count, 2)
            row, = flux3_edit.read_rows(out / "labels.jsonl")
            self.assertEqual(row["task_id"], "accepted")
            self.assertFalse(state.exists())
            self.assertTrue((out / row["file"]).is_file())

    def test_terminal_failure_requires_an_explicit_budgeted_retry(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.jpg"
            source.write_bytes(b"mock source")
            out = root / "output"
            args = [str(source), "--out", str(out), "--run", "--loose", "1", "--seated", "0", "--holes", "3"]
            poll_url = "https://api.us1.bfl.ai/poll"
            submitted = []

            def call(url, key, body=None):
                if url == flux3_edit.ENDPOINT:
                    with (out / ".flux-edit.lock").open("a") as second_lock:
                        with self.assertRaises(BlockingIOError):
                            fcntl.flock(second_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    submitted.append(len(submitted) + 1)
                    return {"id": str(submitted[-1]), "polling_url": poll_url}
                self.assertEqual(url, poll_url)
                if len(submitted) == 1:
                    return {"status": "Error"}
                return {"status": "Ready", "result": {"sample": "https://example.invalid/image"}}

            with (
                patch.dict(os.environ, {"BFL_API_KEY": "test-only"}),
                patch.object(flux3_edit, "call", side_effect=call),
                patch.object(flux3_edit, "download_image", return_value=sample_image()),
                patch.object(flux3_edit.time, "sleep"),
                redirect_stdout(io.StringIO()),
            ):
                with patch.dict(sys.modules, {"PIL": None}):
                    with self.assertRaises(ImportError):
                        flux3_edit.main(args)
                self.assertEqual(submitted, [])
                with self.assertRaises(flux3_edit.TerminalFailure):
                    flux3_edit.main(args)
                failed, = out.glob("*.failed.json")
                self.assertEqual(json.loads(failed.read_text()), {"id": "1", "status": "Error"})
                flux3_edit.main(args)
                with self.assertRaisesRegex(SystemExit, "exceeds --max-usd"):
                    flux3_edit.main([*args, "--retry-failed", "--max-usd", "0"])
                self.assertEqual(submitted, [1])
                flux3_edit.main([*args, "--retry-failed", "--max-usd", "0.05"])
                self.assertEqual(submitted, [1, 2])
                row, = flux3_edit.read_rows(out / "labels.jsonl")
                self.assertEqual(row["task_id"], "2")

    def test_polling_http_responses_control_replacement_without_losing_checkpoints(self):
        for code, payload, terminal in (
            (200, b'{"status":"Task not found"}', "Task not found"),
            (503, b'{"status":"Error"}', "Error"),
            (503, b'{"status":"Task not found"}', "Task not found"),
            (503, b'{"status":"Generating"}', None),
            (503, b'{"status":[]}', None),
            (503, b"service unavailable", None),
        ):
            with self.subTest(code=code, payload=payload), TemporaryDirectory() as temp:
                source = Path(temp) / "input.jpg"
                source.write_bytes(b"mock source")
                out = Path(temp) / "out"
                args = [
                    str(source), "--out", str(out), "--run",
                    "--loose", "1", "--seated", "0", "--holes", "3",
                ]
                poll_url = "https://api.us1.bfl.ai/poll"
                submitted = []
                polls = []

                def request(req, **kwargs):
                    if req.full_url == flux3_edit.ENDPOINT:
                        task = {"id": str(len(submitted) + 1), "polling_url": poll_url}
                        submitted.append(task)
                        return io.BytesIO(json.dumps(task).encode())
                    self.assertEqual(req.full_url, poll_url)
                    polls.append(req)
                    if len(polls) == 1:
                        if code == 503:
                            raise HTTPError(poll_url, code, "Unavailable", {}, io.BytesIO(payload))
                        return io.BytesIO(payload)
                    return io.BytesIO(b'{"status":"Ready","result":{"sample":"https://example.invalid/image"}}')

                with (
                    patch.dict(os.environ, {"BFL_API_KEY": "test-only"}),
                    patch.object(flux3_edit.urllib.request, "build_opener") as opener,
                    patch.object(flux3_edit, "download_image", return_value=sample_image()),
                    patch.object(flux3_edit.time, "sleep"),
                    redirect_stdout(io.StringIO()),
                ):
                    opener.return_value.open.side_effect = request
                    with self.assertRaises(flux3_edit.TerminalFailure if terminal else HTTPError):
                        flux3_edit.main(args)
                    state, = out.glob("*.task.json")
                    self.assertEqual(json.loads(state.read_text()), submitted[0])
                    if terminal:
                        failure, = out.glob("*.failed.json")
                        self.assertEqual(json.loads(failure.read_text()), {"id": "1", "status": terminal})
                        flux3_edit.main([*args, "--max-usd", "0"])
                        with self.assertRaisesRegex(SystemExit, "exceeds --max-usd"):
                            flux3_edit.main([*args, "--retry-failed", "--max-usd", "0"])
                        self.assertEqual((len(submitted), len(polls)), (1, 1))
                        flux3_edit.main([*args, "--retry-failed", "--max-usd", "0.05"])
                        self.assertEqual((len(submitted), len(polls)), (2, 2))
                    else:
                        self.assertEqual(list(out.glob("*.failed.json")), [])
                        flux3_edit.main([*args, "--max-usd", "0"])
                        self.assertEqual((len(submitted), len(polls)), (1, 2))
                    row, = flux3_edit.read_rows(out / "labels.jsonl")
                    self.assertEqual(row["task_id"], submitted[-1]["id"])

    def test_bundle_loader_rejects_tampered_images(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            image = root / "reviewed.jpg"
            image.write_bytes(b"verified image")
            row = {"file": image.name, "output_sha256": hashlib.sha256(image.read_bytes()).hexdigest()}
            with patch.object(flux3_edit, "read_rows", return_value=[row]):
                self.assertEqual(flux3_edit.load_reviewed_bundle(root), [row])
                image.write_bytes(b"tampered image")
                with self.assertRaisesRegex(ValueError, "Reviewed image hash mismatch"):
                    flux3_edit.load_reviewed_bundle(root)


if __name__ == "__main__":
    unittest.main()
