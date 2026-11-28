"""Screws x holes edits of real scene images with BFL FLUX 3 Image (edit mode).

Endpoint: POST https://api.bfl.ai/v1/flux-3-image (docs.bfl.ml/flux_3/flux3_image_layout.md).
Dry run by default; --run needs BFL_API_KEY. Outputs are perception examples only:
they carry no robot actions and must not be joined to demonstration trajectories.
BFL developer terms forbid training other AI models on Outputs without a training-data license.
"""

import argparse
import base64
import hashlib
import itertools
import json
import math
import os
import sys
import time
import urllib.request
from pathlib import Path

ENDPOINT = "https://api.bfl.ai/v1/flux-3-image"
MODEL = "flux-3-image"
PRICE_USD = {"768sq": 0.041, "1k": 0.048}
WORDS = ["no", "one", "two", "three", "four", "five"]


def bolts(n):
    return f"{WORDS[n]} grey steel hex-head bolt{'s' if n != 1 else ''}"


def prompt(loose, seated, holes):
    return (
        f"In this photo of a robot work cell, edit only the bolts and the blue fixture. "
        f"Afterwards exactly {bolts(loose)} lie loose on the dark wooden table, and exactly "
        f"{bolts(seated)} stand upright, head up, seated in the round holes of the blue fixture, "
        f"which has exactly {WORDS[holes]} round bolt holes in its top face; every other hole is empty. "
        f"Bolts match the existing bolt in size, thread and finish. Keep the camera viewpoint, robot arm, "
        f"gripper, table, lighting, background and image framing exactly unchanged."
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
    return {**job, "job_id": job_id, "file": f"{job_id}.jpg"}


def read_labels(path):
    if not path.is_file():
        return {}
    with path.open() as manifest:
        rows = (json.loads(line) for line in manifest if line.strip())
        return {row["job_id"]: row for row in rows if "job_id" in row}


def reusable(out, label, job):
    if label is None or any(label.get(key) != value for key, value in job.items()):
        return False
    image = out / job["file"]
    if not image.is_file():
        return False
    data = image.read_bytes()
    return bool(data) and hashlib.sha256(data).hexdigest() == label.get("output_sha256")


def pending_jobs(images, configs, resolution, out, labels):
    seen = set()
    for img in dict.fromkeys(Path(img) for img in images):
        data = img.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        for loose, seated, holes in configs:
            target = {"loose_bolts": loose, "seated_bolts": seated, "fixture_holes": holes}
            job = identity(digest, target, prompt(loose, seated, holes), resolution)
            job_id = job["job_id"]
            if job_id not in seen and not reusable(out, labels.get(job_id), job):
                yield img, data, job
            seen.add(job_id)


def call(url, key, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"x-key": key, "Content-Type": "application/json", "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def edit(key, image, text, resolution):
    encoded = base64.b64encode(image).decode()
    task = call(ENDPOINT, key, {"prompt": text, "images": [encoded], "resolution": resolution, "grounding": False})
    for _ in range(300):
        time.sleep(1.5)
        res = call(task["polling_url"], key)
        if res.get("status") == "Ready":
            return task, res
        if res.get("status") not in ("Pending", "Processing", "Queued", None):
            raise RuntimeError(f"task {task['id']}: {res.get('status')} {res.get('details')}")
    raise TimeoutError(task["id"])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("images", nargs="+", help="licensed real scene images (local files)")
    p.add_argument("--out", default="out")
    p.add_argument("--loose", type=count, nargs="+", default=[1, 2, 3])
    p.add_argument("--seated", type=count, nargs="+", default=[0, 1, 2])
    p.add_argument("--holes", type=count, nargs="+", default=[3])
    p.add_argument("--resolution", default="768sq", choices=["768sq", "1k", "match_input"])
    p.add_argument("--source-license", default="UNKNOWN", help="license/provenance of the input images")
    p.add_argument("--max-usd", type=float, default=2.0)
    p.add_argument("--run", action="store_true", help="call the paid API (otherwise dry run)")
    a = p.parse_args(argv)
    if not math.isfinite(a.max_usd) or a.max_usd < 0:
        p.error("--max-usd must be finite and nonnegative")

    configs = cells(a.loose, a.seated, a.holes)
    price = PRICE_USD.get(a.resolution, 0.048)
    if not a.run:
        size = len(a.images) * len(configs)
        print(f"{MODEL}: up to {size} edits, ~${size * price:.2f} at {a.resolution}")
        for img in a.images:
            for l, s, h in configs:
                print(f"- {Path(img).name} loose={l} seated={s} holes={h}: {prompt(l, s, h)}")
        return

    out = Path(a.out)
    manifest = out / "labels.jsonl"
    pending = list(pending_jobs(a.images, configs, a.resolution, out, read_labels(manifest)))
    est = len(pending) * price
    print(f"{MODEL}: {len(pending)} pending edits, ~${est:.2f} at {a.resolution}")
    if est > a.max_usd:
        sys.exit(f"estimate ${est:.2f} exceeds --max-usd {a.max_usd}")
    if not pending:
        return
    key = os.environ.get("BFL_API_KEY") or sys.exit("BFL_API_KEY is not set")
    out.mkdir(parents=True, exist_ok=True)
    with manifest.open("a") as log:
        for img, data, job in pending:
            task, res = edit(key, data, job["prompt"], job["resolution"])
            with urllib.request.urlopen(res["result"]["sample"], timeout=60) as r:
                generated = r.read()
            if not generated:
                raise ValueError(f"No image returned for {job['job_id']}")
            image = out / job["file"]
            image.write_bytes(generated)
            log.write(json.dumps({
                **job, "kind": "perception_example", "synthetic": True, "has_actions": False,
                "task_id": task["id"], "cost_credits": task.get("cost"), "source_image": img.name,
                "output_sha256": hashlib.sha256(generated).hexdigest(), "source_license": a.source_license,
                "expanded_prompt": res["result"].get("prompt"), "verified_counts": None,
                "terms_note": "BFL Output: no training of other AI models without a BFL training-data license",
            }) + "\n")
            log.flush()
            print(image)


if __name__ == "__main__":
    main()
