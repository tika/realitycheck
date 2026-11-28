"""Generate deterministic, resumable, per-episode start-state data and expert benchmarks."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time

import numpy as np
from PIL import Image

from matrix import FAMILIES, matrix

HERE = Path(__file__).resolve().parent
ENGINE = Path(os.environ["RC_ENGINE_DIR"]).resolve()
sys.path[:0] = [str(ENGINE), str(HERE.parent / "es")]
from rc_engine.schema import JointDelta
from rc_engine.tasks import tabletop, variation
from controller import INIT as TRAY_PARAMS, ScriptedController
from fixture_expert import INIT as FIXTURE_PARAMS, FixtureExpert, _Abort

TASKS = matrix()
# Disjoint ranges, including the team's 900-999 policy evaluation.
SPLITS = {"train": 1_000_000, "heldout-public": 2_000_000, "heldout-wide": 3_000_000}
WIDE = {"profile": "eval", "fixture_pose": {"xy_m": 0.06, "yaw_deg": 30},
        "camera_jitter": {"pos_m": 0.03, "rot_deg": 3}, "clutter": {"max": 3},
        "light": {"azimuth_deg": 70, "elevation_deg": [43, 89], "intensity": [.7, 1.3],
                  "kelvin": [3500, 8000], "ambient": [.8, 1.2]}, "sky_rotation": True,
        "part_shade": .08, "table_tint": .12, "fixture_shade": .12}


class SeatView:
    """Let the existing single-size primitives address this task's matching seat."""
    def __init__(self, env):
        self.env = env
        self.seats = dict(env.seats)
        for goal in env.task.goals:
            if goal.part == "small_bolt":
                self.seats["bore_m16"] = env.seats[goal.seat]
            if goal.part == "nut":
                self.seats["hex_m30"] = env.seats[goal.seat]

    def __getattr__(self, name):
        return getattr(self.env, name)


class MatrixFixtureExpert(FixtureExpert):
    def _script(self):
        try:
            for goal in self.env.task.goals:
                if goal.part == "small_bolt":
                    yield from self._bolt()
                else:
                    yield from self._nut()
            self.stage = "done"
        except _Abort:
            self.stage = f"aborted:{self.stage}"
        while True:
            yield np.zeros(6), float(self.stage == "done")


def jobs(split, start, count):
    if start < 0 or count < 1 or start + count > 1_000_000:
        raise ValueError("episode indices must lie in [0, 1000000)")
    for index in range(start, start + count):
        cycle, offset = divmod(index, len(FAMILIES))
        family = FAMILIES[offset]
        variants = [k for k in TASKS if k.startswith(family + "_")]
        # Cycle through all variants before revisiting any one.
        yield index, variants[(cycle * 7) % len(variants)], SPLITS[split] + index


def labels(env):
    rows = []
    for name in [p.name for p in env.task.parts] + list(env.active_clutter):
        drawing = env._parts[name].part
        pos, rot = env.part_pose(name)
        axis = rot[:, 0 if drawing.shape == "bolt" else 2]
        if drawing.shape == "bolt":
            cosine = abs(axis[2])
            state = "standing" if cosine > np.cos(np.deg2rad(10)) else "lying" if cosine < np.sin(np.deg2rad(15)) else "leaning"
        else:
            state = "on_edge" if abs(axis[2]) < .5 else "lying"
        rows.append(dict(name=name, drawing=drawing.part_id, shape=drawing.shape, state=state,
                         centre_world=pos.tolist(), axis_world=axis.tolist()))
    return rows


def capture(env, path, cameras, quality):
    for camera in cameras:
        rgb = env._grab(env.data, camera, (640, 360))
        Image.fromarray(rgb).save(path / f"{camera}.jpg", quality=quality)


def run_job(args):
    index, key, seed, split, out, mode = args
    profile = "public" if split == "heldout-public" else "eval"
    pack = (ENGINE.parent / "PUBLISHED_FROM").read_text().strip()
    family = key.split("_")[0]
    base = Path(out) / mode / split
    base.mkdir(parents=True, exist_ok=True)
    dest = base / f"{index:07d}"
    # Any implementation, engine or profile change gets its own dataset root.
    signature = hashlib.sha256()
    for file in [Path(__file__), HERE / "matrix.py", *sorted((HERE.parent / "es").glob("*.py"))]:
        signature.update(file.read_bytes())
    spec = dict(index=index, task=key, seed=seed, split=split, mode=mode, pack=pack,
                generator=signature.hexdigest(), profile=profile, safety=os.environ.get("RC_SAFETY_STOP", "default"))
    def existing():
        record = json.loads((dest / "result.json").read_text())
        if any(record[k] != v for k, v in spec.items()):
            raise ValueError(f"conflicting configuration for {dest}; use a new output root")
        return record
    if dest.exists():
        return existing()
    started = time.monotonic()
    with tempfile.TemporaryDirectory(dir=base, prefix=".work-") as tmp:
        tmp = Path(tmp)
        episode = tmp / "episode"
        episode.mkdir()
        if profile == "eval":
            profile_dir = tmp / "profiles"
            profile_dir.mkdir()
            (profile_dir / "eval.json").write_text(json.dumps(WIDE))
            variation.load_eval_profile(tmp)
        env = tabletop.TabletopEnv(tabletop.TableTask.from_json(TASKS[key], default_visibility="public"))
        try:
            env.render = False
            env.reset(seed, options={"profile": profile})
            parts = labels(env)
            quality = int(np.random.default_rng(seed).integers(75, 96)) if profile == "eval" else 90
            images = 0
            if mode == "frames":
                capture(env, episode, ("left", "right"), quality)
                images = 2
            expert = None
            if family == "tray":
                expert = ScriptedController(env, TRAY_PARAMS)
            elif family in ("pocket", "bore", "pair"):
                expert = MatrixFixtureExpert(SeatView(env), FIXTURE_PARAMS)
            result = None
            wrist = []
            if expert:
                for step in range(1200):
                    stage = str(expert.phase if family == "tray" else expert.stage)
                    if mode == "frames" and step % 16 == 0:
                        folder = episode / f"step-{step:04d}"
                        folder.mkdir()
                        capture(env, folder, ("wrist",), quality)
                        wrist.append({"step": step, "stage": stage, "parts": labels(env)})
                        images += 1
                    dq, grip = expert.act()
                    result = env.step(JointDelta(values=tuple(np.clip(dq, -.05, .05)), gripper=float(grip)))
                    if result.done:
                        break
            record = dict(**spec, family=family, instruction=env.episode.instruction, room=env.episode.room,
                          fixture=[env.fixture_pose.x, env.fixture_pose.y, env.fixture_pose.yaw],
                          jpeg_quality=quality, parts=parts, wrist=wrist, images=images,
                          expert="unavailable" if expert is None else type(expert).__name__,
                          success=None if result is None else bool(result.success),
                          score=None if result is None else float(result.score), steps=env.step_count,
                          protective_stop=env.protective_stop, seconds=round(time.monotonic()-started, 4))
            record["image_bytes"] = sum(p.stat().st_size for p in episode.rglob("*.jpg"))
            (episode / "result.json").write_text(json.dumps(record, allow_nan=False) + "\n")
        finally:
            env.close()
        try:
            episode.rename(dest)
        except OSError:
            if not dest.is_dir():
                raise
            return existing()
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--mode", choices=("ceiling", "frames"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    work = [(*job, args.split, args.out, args.mode) for job in jobs(args.split, args.start, args.count)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        counts = Counter()
        for row in pool.map(run_job, work):
            counts[row["expert"]] += 1
            print(row["index"], row["task"], row["steps"], row["success"], flush=True)
    print(dict(counts))


if __name__ == "__main__":
    main()
