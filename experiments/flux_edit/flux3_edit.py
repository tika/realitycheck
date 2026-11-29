"""Screws x holes edits of real scene images with BFL FLUX 3 Image (edit mode).

Endpoint: POST https://api.bfl.ai/v1/flux-3-image (docs.bfl.ml/flux_3/flux3_image_layout.md).
Dry run by default; --run needs BFL_API_KEY. Outputs are perception examples only:
they carry no robot actions and must not be joined to demonstration trajectories.
BFL developer terms forbid training other AI models on Outputs without a training-data license.
"""

import argparse
import base64
import fcntl
import hashlib
import io
import itertools
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from tempfile import NamedTemporaryFile

ENDPOINT = "https://api.bfl.ai/v1/flux-3-image"
API_HOSTS = frozenset({"api.bfl.ai", "api.us1.bfl.ai", "api.eu1.bfl.ai"})
MODEL = "flux-3-image"
PRICE_USD = {"768sq": 0.041, "1k": 0.048}
WORDS = ["no", "one", "two", "three", "four", "five"]
TRAINING_NOTE = "Training eligibility requires a recorded BFL training-data licence."
TERMINAL_FAILURES = frozenset({
    "Error", "Failed", "Request Moderated", "Content Moderated", "Cancelled", "Canceled", "Task not found",
})


def bolts(n):
    return f"{WORDS[n]} grey steel hex-head bolt{'s' if n != 1 else ''}"


def prompt(loose, seated, holes):
    return (
        f"In this photo of a robot work cell, edit only the bolts and the blue fixture. "
        f"Afterwards exactly {bolts(loose)} lie loose on the dark wooden table, and exactly "
        f"{bolts(seated)} stand upright, head up, seated in the round holes of the blue fixture, "
        f"which has exactly {WORDS[holes]} round bolt holes in its top face; every other hole is empty. "
        f"Bolts match the existing bolt in size, thread and finish. Keep the camera viewpoint, robot arm, "
        f"gripper, table, lighting, background and image framing exactly unchanged. "
        "Keep any printed reference marker, including the embossed REALITY CHECK lettering on the fixture, "
        "exactly unchanged in shape, position and colour."
    )


def cells(loose, seated, holes):
    return [(l, s, h) for l, s, h in itertools.product(loose, seated, holes) if s <= h]


def count(value):
    number = int(value)
    if not 0 <= number < len(WORDS):
        raise argparse.ArgumentTypeError("counts must be between 0 and 5")
    return number


def identity(source_sha256, target, text, resolution):
    job = {
        "source_sha256": source_sha256, "target": target, "prompt": text,
        "resolution": resolution, "model": MODEL, "endpoint": ENDPOINT,
    }
    job_id = hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()
    return {**job, "job_id": job_id}


def read_rows(path):
    if not path.is_file():
        return []
    with path.open() as manifest:
        return [json.loads(line) for line in manifest if line.strip()]


def image_path(root, name):
    if not isinstance(name, str) or Path(name).name != name or name in ("", ".", ".."):
        raise ValueError("Expected an image filename without a directory")
    path = root / name
    if path.is_symlink():
        raise ValueError("Image paths must not be symlinks")
    return path


def reusable(out, label, job):
    if label is None or any(label.get(key) != value for key, value in job.items()):
        return False
    image = image_path(out, label.get("file"))
    if not image.is_file():
        return False
    data = image.read_bytes()
    return bool(data) and hashlib.sha256(data).hexdigest() == label.get("output_sha256")


def planned_jobs(images, configs, resolution):
    seen = set()
    for img in dict.fromkeys(Path(img) for img in images):
        data = img.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        for loose, seated, holes in configs:
            target = {"loose_bolts": loose, "seated_bolts": seated, "fixture_holes": holes}
            job = identity(digest, target, prompt(loose, seated, holes), resolution)
            job_id = job["job_id"]
            if job_id not in seen:
                yield img, data, job
            seen.add(job_id)


def require_https(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Expected an HTTPS URL")
    return parsed


def require_bfl_url(url):
    parsed = require_https(url)
    if (
        parsed.hostname not in API_HOSTS or parsed.port not in (None, 443)
        or parsed.username is not None or parsed.password is not None
    ):
        raise ValueError("Refusing to send BFL credentials outside the HTTPS API allowlist")


class HTTPSRedirectHandler(urllib.request.HTTPRedirectHandler):
    validate = staticmethod(require_https)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.validate(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class BFLRedirectHandler(HTTPSRedirectHandler):
    validate = staticmethod(require_bfl_url)


def call(url, key, body=None):
    require_bfl_url(url)
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"x-key": key, "Content-Type": "application/json", "accept": "application/json"})
    with urllib.request.build_opener(BFLRedirectHandler()).open(req, timeout=60) as r:
        return json.load(r)


def submit(key, image, text, resolution):
    encoded = base64.b64encode(image).decode()
    return call(ENDPOINT, key, {"prompt": text, "images": [encoded], "resolution": resolution, "grounding": False})


class TerminalFailure(RuntimeError):
    def __init__(self, task_id, status):
        self.status = status
        super().__init__(f"BFL task {task_id}: {status}")


def poll(key, task):
    for _ in range(300):
        time.sleep(1.5)
        try:
            res = call(task["polling_url"], key)
        except urllib.error.HTTPError as error:
            if error.code != 503:
                raise
            with error:
                try:
                    payload = json.load(error)
                except ValueError:
                    payload = None
            status = payload.get("status") if isinstance(payload, dict) else None
            if isinstance(status, str) and status in TERMINAL_FAILURES:
                raise TerminalFailure(task["id"], status) from error
            raise
        status = res.get("status")
        if status == "Ready":
            return res
        if status in TERMINAL_FAILURES:
            raise TerminalFailure(task["id"], status)
        if status not in ("Pending", "Processing", "Queued", "Reasoning", "Generating", None):
            raise RuntimeError(f"BFL task {task['id']}: unrecognized polling status")
    raise TimeoutError(task["id"])


def atomic_write(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def checkpoint(out, job):
    return out / f"{job['job_id']}.task.json"


def load_checkpoint(path):
    if not path.is_file():
        return None
    task = json.loads(path.read_text())
    if not isinstance(task.get("id"), str) or not isinstance(task.get("polling_url"), str):
        raise ValueError("Invalid BFL task checkpoint")
    require_bfl_url(task["polling_url"])
    return task


def image_extension(data, image_module):
    formats = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
    try:
        with image_module.open(io.BytesIO(data)) as image:
            extension = formats[image.format]
            image.verify()
        with image_module.open(io.BytesIO(data)) as image:
            image.load()
    except (KeyError, OSError, SyntaxError, ValueError, image_module.DecompressionBombError) as error:
        raise ValueError("Expected a decodable JPEG, PNG or WebP image") from error
    return extension


def download_image(url):
    require_https(url)
    with urllib.request.build_opener(HTTPSRedirectHandler()).open(url, timeout=60) as response:
        return response.read()


def load_reviewed_bundle(bundle):
    rows = read_rows(Path(__file__).with_name("labels.jsonl"))
    if not rows or len({row["file"] for row in rows}) != len(rows):
        raise ValueError("Missing reviewed labels or duplicate image filenames")
    for row in rows:
        data = image_path(bundle, row["file"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != row["output_sha256"]:
            raise ValueError(f"Reviewed image hash mismatch: {row['file']}")
    return rows


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("images", nargs="*", help="licensed real scene images (local files)")
    p.add_argument("--out", default="out")
    p.add_argument("--loose", type=count, nargs="+", default=[1, 2, 3])
    p.add_argument("--seated", type=count, nargs="+", default=[0, 1, 2])
    p.add_argument("--holes", type=count, nargs="+", default=[3])
    p.add_argument("--resolution", default="768sq", choices=PRICE_USD)
    p.add_argument("--source-license", help="license/provenance of the input images, including reused results")
    p.add_argument("--max-usd", type=float, default=2.0)
    p.add_argument("--run", action="store_true", help="call the paid API (otherwise dry run)")
    p.add_argument("--retry-failed", action="store_true", help="submit replacements for confirmed terminal failures")
    p.add_argument("--verify-bundle", type=Path, help="verify an unpacked private bundle against the reviewed labels")
    a = p.parse_args(argv)
    if a.verify_bundle is not None:
        if a.images or a.run:
            p.error("--verify-bundle cannot be combined with input images or --run")
        print(f"Verified {len(load_reviewed_bundle(a.verify_bundle))} reviewed image hashes")
        return
    if not a.images:
        p.error("at least one input image is required")
    if not math.isfinite(a.max_usd) or a.max_usd < 0:
        p.error("--max-usd must be finite and nonnegative")

    configs = cells(a.loose, a.seated, a.holes)
    price = PRICE_USD[a.resolution]
    if not a.run:
        size = len(a.images) * len(configs)
        print(f"{MODEL}: up to {size} edits, ~${size * price:.2f} at {a.resolution}")
        for img in a.images:
            for l, s, h in configs:
                print(f"- {Path(img).name} loose={l} seated={s} holes={h}: {prompt(l, s, h)}")
        return

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / ".flux-edit.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        run_batch(a, out, configs, price)


def write_rows(manifest, rows):
    atomic_write(manifest, "".join(json.dumps(row) + "\n" for row in rows).encode())


def failure_path(out, job):
    return out / f"{job['job_id']}.failed.json"


def run_batch(a, out, configs, price):
    manifest = out / "labels.jsonl"
    rows = read_rows(manifest)
    labels = {row["job_id"]: row for row in rows if "job_id" in row}
    pending = []
    corrected = False
    skipped = 0
    for img, data, job in planned_jobs(a.images, configs, a.resolution):
        label = labels.get(job["job_id"])
        if reusable(out, label, job):
            if a.source_license is not None and label.get("source_license") != a.source_license:
                label["source_license"] = a.source_license
                corrected = True
            continue
        task = load_checkpoint(checkpoint(out, job))
        failed = failure_path(out, job)
        if failed.is_file() and (task is None or task["id"] == json.loads(failed.read_text())["id"]):
            if not a.retry_failed:
                skipped += 1
                continue
            task = None
        pending.append((img, data, job, task))
    new = sum(task is None for _, _, _, task in pending)
    est = new * price
    print(f"{MODEL}: {new} new edits, {len(pending) - new} to resume, ~${est:.2f} at {a.resolution}")
    if est > a.max_usd:
        sys.exit(f"estimate ${est:.2f} exceeds --max-usd {a.max_usd}")
    if skipped:
        print(f"Skipped {skipped} confirmed terminal failures (use --retry-failed to resubmit)")
    if corrected:
        write_rows(manifest, rows)
    if not pending:
        return
    from PIL import Image

    key = os.environ.get("BFL_API_KEY") or sys.exit("BFL_API_KEY is not set")
    for img, data, job, task in pending:
        state = checkpoint(out, job)
        if task is None:
            task = submit(key, data, job["prompt"], job["resolution"])
            record = {field: task[field] for field in ("id", "polling_url", "cost") if field in task}
            atomic_write(state, json.dumps(record).encode())
            task = load_checkpoint(state)
        failed = failure_path(out, job)
        try:
            res = poll(key, task)
        except TerminalFailure as error:
            atomic_write(failed, json.dumps({"id": task["id"], "status": error.status}).encode())
            raise
        generated = download_image(res["result"]["sample"])
        extension = image_extension(generated, Image)
        image = out / f"{job['job_id']}-{uuid.uuid4().hex}.{extension}"
        atomic_write(image, generated)
        rows.append({
            **job, "file": image.name, "kind": "perception_example", "synthetic": True, "has_actions": False,
            "task_id": task["id"], "cost_credits": task.get("cost"), "source_image": img.name,
            "output_sha256": hashlib.sha256(generated).hexdigest(),
            "source_license": a.source_license if a.source_license is not None else "UNKNOWN",
            "expanded_prompt": res["result"].get("prompt"), "verified_counts": None, "usable_for_training": False,
            "training_eligibility_note": TRAINING_NOTE,
            "terms_note": "BFL Output: no training of other AI models without a BFL training-data license",
        })
        write_rows(manifest, rows)
        state.unlink()
        failed.unlink(missing_ok=True)
        print(image)


if __name__ == "__main__":
    main()
