"""Write camera-only episode starts and privileged annotations as portable training shards."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import time

from PIL import Image
import numpy as np

from generate import ENGINE, HERE, SPLITS, TASKS, WIDE, jobs, labels, tabletop, variation

# Read Keanu's existing keypoint generator at the revision used to produce our labels.
PERCEPTION_REV = "162353d45f1dd5cfe8c53d2a08732cae9c7ff603"
PERCEPTION_PATH = "experiments/perception/gen.py"


def load_keypoints(tmp):
    src = os.environ.get("RC_KEYPOINT_SOURCE")
    path = Path(src) if src else tmp / "keypoints.py"
    if not src:
        path.write_bytes(subprocess.check_output(["git", "show", f"{PERCEPTION_REV}:{PERCEPTION_PATH}"],
                                                 cwd=HERE))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != "7f2339181a67d111baca2ab0782e8e64475471f015e6dac742c2145ad588b272":
        raise ValueError("keypoint source differs from the dataset revision")
    spec = importlib.util.spec_from_file_location("rc_keypoints", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def add_bytes(archive, name, data):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    archive.addfile(info, io.BytesIO(data))


def encode(value):
    return json.dumps(value, allow_nan=False, separators=(",", ":")).encode()


def annotate(env, kp):
    points = {}
    for name, (world, body) in kp.keypoints(env).items():
        entry = {}
        for camera in kp.CAMERAS:
            x, y, depth = kp.project(env, camera, world)
            in_frame = bool(0 <= x < kp.WIDTH and 0 <= y < kp.HEIGHT)
            entry[camera] = {"uv": [x, y] if np.isfinite([x, y]).all() else None,
                             "depth": depth, "in_frame": in_frame,
                             "visible": in_frame and bool(kp.visible(env, camera, world, body))}
        points[name] = entry
    return points


def shard_config(split, start, count):
    pack = (ENGINE.parent / "PUBLISHED_FROM").read_text().strip()
    code = hashlib.sha256(b"".join((HERE / n).read_bytes() for n in
                                   ("start_shards.py", "generate.py", "matrix.py"))).hexdigest()
    profile = "public" if split == "heldout-public" else "eval"
    header = {"version": 1, "split": split, "first": start, "count": count,
              "pack": pack, "generator_sha256": code, "keypoint_revision": PERCEPTION_REV,
              "profile": WIDE if profile == "eval" else "public"}
    return header, f"{split}-{start:07d}-{count}-{code[:8]}-{pack[:8]}.tar"


def write_shard(split, start, count, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    header, name = shard_config(split, start, count)
    profile = "public" if split == "heldout-public" else "eval"
    dest = out / name
    groups = defaultdict(list)
    for index, key, seed in jobs(split, start, count):
        groups[key].append((index, seed))
    if dest.exists():
        with tarfile.open(dest) as archive:
            if json.load(archive.extractfile("manifest.json"))["config"] != header:
                raise ValueError(f"incompatible existing shard: {dest}")
        return dest
    started = time.monotonic()
    with tempfile.TemporaryDirectory(dir=out) as folder:
        tmp = Path(folder)
        kp = load_keypoints(tmp)
        if profile == "eval":
            (tmp / "profiles").mkdir()
            (tmp / "profiles/eval.json").write_bytes(encode(WIDE))
            variation.load_eval_profile(tmp)
        with tarfile.open(tmp / "shard.tar", "w") as archive:
            for key, seeds in groups.items():
                env = tabletop.TabletopEnv(tabletop.TableTask.from_json(TASKS[key], default_visibility="public"))
                try:
                    env.render = False
                    for index, seed in seeds:
                        env.reset(seed, options={"profile": profile})
                        prefix = f"{index:07d}/"
                        quality = 90 if profile == "public" else int(np.random.default_rng(seed).integers(75, 96))
                        for camera in kp.CAMERAS:
                            rgb = env._grab(env.data, camera, (kp.WIDTH, kp.HEIGHT))
                            buf = io.BytesIO()
                            Image.fromarray(rgb).save(buf, format="JPEG", quality=quality)
                            add_bytes(archive, prefix + camera + ".jpg", buf.getvalue())
                        sample = {"index": index, "seed": seed, "task": key, "instruction": env.episode.instruction,
                                  "room": env.episode.room, "jpeg_quality": quality, "parts": labels(env),
                                  "fixture": [env.fixture_pose.x, env.fixture_pose.y, env.fixture_pose.yaw],
                                  "keypoints": annotate(env, kp)}
                        add_bytes(archive, prefix + "labels.json", encode(sample))
                finally:
                    env.close()
            add_bytes(archive, "manifest.json", encode({"config": header, "frames": 2 * count,
                                                       "seconds": time.monotonic() - started}))
        (tmp / "shard.tar").replace(dest)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(write_shard(args.split, args.start, args.count, args.out))
