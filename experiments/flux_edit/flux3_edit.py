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


def encode(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


def call(url, key, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"x-key": key, "Content-Type": "application/json", "accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def edit(key, image, text, resolution):
    task = call(ENDPOINT, key, {"prompt": text, "images": [encode(image)], "resolution": resolution, "grounding": False})
    for _ in range(300):
        time.sleep(1.5)
        res = call(task["polling_url"], key)
        if res.get("status") == "Ready":
            return task, res
        if res.get("status") not in ("Pending", "Processing", "Queued", None):
            raise RuntimeError(f"task {task['id']}: {res.get('status')} {res.get('details')}")
    raise TimeoutError(task["id"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("images", nargs="+", help="licensed real scene images (local files)")
    p.add_argument("--out", default="out")
    p.add_argument("--loose", type=int, nargs="+", default=[1, 2, 3])
    p.add_argument("--seated", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--holes", type=int, nargs="+", default=[3])
    p.add_argument("--resolution", default="768sq", choices=["768sq", "1k", "match_input"])
    p.add_argument("--source-license", default="UNKNOWN", help="license/provenance of the input images")
    p.add_argument("--max-usd", type=float, default=2.0)
    p.add_argument("--run", action="store_true", help="call the paid API (otherwise dry run)")
    a = p.parse_args()

    plan = [(img, c) for img in a.images for c in cells(a.loose, a.seated, a.holes)]
    est = len(plan) * PRICE_USD.get(a.resolution, 0.048)
    print(f"{MODEL}: {len(plan)} edits, ~${est:.2f} at {a.resolution}")
    if est > a.max_usd:
        sys.exit(f"estimate ${est:.2f} exceeds --max-usd {a.max_usd}")
    if not a.run:
        for img, (l, s, h) in plan:
            print(f"- {Path(img).name} loose={l} seated={s} holes={h}: {prompt(l, s, h)}")
        return
    key = os.environ.get("BFL_API_KEY") or sys.exit("BFL_API_KEY is not set")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "labels.jsonl", "a") as log:
        for img, (l, s, h) in plan:
            stem = f"{Path(img).stem}_l{l}_s{s}_h{h}"
            if (out / f"{stem}.jpg").exists():
                continue
            text = prompt(l, s, h)
            task, res = edit(key, img, text, a.resolution)
            with urllib.request.urlopen(res["result"]["sample"], timeout=60) as r:
                (out / f"{stem}.jpg").write_bytes(r.read())
            log.write(json.dumps({
                "file": f"{stem}.jpg", "kind": "perception_example", "synthetic": True, "has_actions": False,
                "model": MODEL, "endpoint": ENDPOINT, "task_id": task["id"], "cost_credits": task.get("cost"),
                "source_image": Path(img).name, "source_sha256": hashlib.sha256(Path(img).read_bytes()).hexdigest(),
                "source_license": a.source_license, "prompt": text, "expanded_prompt": res["result"].get("prompt"),
                "target": {"loose_bolts": l, "seated_bolts": s, "fixture_holes": h}, "verified_counts": None,
                "terms_note": "BFL Output: no training of other AI models without a BFL training-data license",
            }) + "\n")
            print(out / f"{stem}.jpg")


if __name__ == "__main__":
    main()
