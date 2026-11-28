"""Labelled camera frames from the organisers' simulator, for training a keypoint model.

Each sample is one episode start: the side-camera frames a policy would see at step 0, and for every
part and fixture seat the pixel where it appears in each frame. Labels come from the simulator's own
part poses projected through that episode's cameras (which the engine moves a little every episode),
so they are exact; a policy never sees them.

    python gen.py --task bolt_to_tray --seeds 0 50 --out data/tray-0-50.npz
    python gen.py --task bolt_to_tray --seeds 0 4 --out /tmp/x.npz --preview /tmp/preview

Run with the contestant pack's engine Python. The engine is found at
pack/reality-check-practice/engine, or set RC_ENGINE_DIR.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
ENGINE_DIR = Path(os.environ.get("RC_ENGINE_DIR") or REPO / "pack" / "reality-check-practice" / "engine")
if not (ENGINE_DIR / "rc_engine").is_dir():
    sys.exit(f"engine not found at {ENGINE_DIR}: set RC_ENGINE_DIR to the pack's engine/ folder")
sys.path.insert(0, str(ENGINE_DIR))

import mujoco  # noqa: E402  (after the engine path is set up)
from PIL import Image, ImageDraw  # noqa: E402
from rc_engine.tasks.tabletop import TabletopEnv  # noqa: E402

WIDTH, HEIGHT = 640, 360
CAMERAS = ("right", "left")
JPEG_QUALITY = 90           # the engine's default for policy frames
OCCLUSION_SLACK = 0.012     # metres: a ray may stop this far short of a point and still count as seeing it

# Every keypoint the model predicts, in channel order. Bolts get head and tip (their axis and pinch
# point follow from those and the part's drawing); nuts and the washer get their centre; the fixture
# gets the top centre of each hole and hex pocket, and the tray centre.
PART_KEYPOINTS = {
    "bolt_m16x50": ("head", "tip"), "bolt_m24x70": ("head", "tip"), "bolt_m30x100": ("head", "tip"),
    "nut_m24": ("centre",), "nut_m30": ("centre",), "nut_m36": ("centre",), "washer_m33": ("centre",),
}
SEATS = ("bore_m16", "bore_m24", "bore_m30", "hex_m24", "hex_m30", "hex_m36", "tray")
CHANNELS = tuple(f"{part}.{point}" for part, points in PART_KEYPOINTS.items() for point in points) + \
    tuple(f"fixture.{seat}" for seat in SEATS)


def project(env: TabletopEnv, camera: str, point: np.ndarray) -> tuple[float, float, float]:
    """(u, v, depth) of a world point in this episode's camera, depth along the viewing direction."""
    cam = env.model.camera(camera).id
    rel = env.data.cam_xmat[cam].reshape(3, 3).T @ (np.asarray(point, float) - env.data.cam_xpos[cam])
    focal = (HEIGHT / 2) / np.tan(np.radians(env.model.cam_fovy[cam]) / 2)
    depth = -rel[2]
    if depth <= 1e-6:
        return float("nan"), float("nan"), float(depth)
    return float((WIDTH - 1) / 2 + focal * rel[0] / depth), float((HEIGHT - 1) / 2 - focal * rel[1] / depth), float(depth)


def visible(env: TabletopEnv, camera: str, point: np.ndarray, own_body: int) -> bool:
    """True if nothing but the point's own body lies between the camera and the point."""
    cam = env.model.camera(camera).id
    eye = env.data.cam_xpos[cam].copy()
    ray = np.asarray(point, float) - eye
    distance = float(np.linalg.norm(ray))
    hit = np.zeros(1, dtype=np.int32)
    reached = mujoco.mj_ray(env.model, env.data, eye, ray / distance, None, 1, own_body, hit)
    return reached < 0 or reached >= distance - OCCLUSION_SLACK


def keypoints(env: TabletopEnv) -> dict[str, tuple[np.ndarray, int]]:
    """Channel name -> (world point, body id to ignore when testing occlusion) for this episode."""
    points: dict[str, tuple[np.ndarray, int]] = {}
    names = [part.name for part in env.task.parts] + list(env.active_clutter)
    for name in names:
        part = env._parts[name].part  # noqa: SLF001 (the engine has no public accessor for a part's drawing)
        wanted = PART_KEYPOINTS.get(part.part_id)
        if wanted is None:
            continue  # a small clutter part: the model should learn to leave it alone
        body = env.part_body[name]
        if part.shape == "bolt":
            bolt = env.bolt_points(name)
            for point in wanted:
                points[f"{part.part_id}.{point}"] = (bolt[point], body)
        else:
            points[f"{part.part_id}.centre"] = (env.part_pose(name)[0], body)
    for seat_id in SEATS:
        seat = env.seats[seat_id]
        height = seat.floor_z if seat_id == "tray" else seat.top_z
        # No body is ignored for seats: a hole's top centre is in open air, so only something in front of
        # it hides it, and the tray floor is correctly reported hidden when the block is in the way.
        points[f"fixture.{seat_id}"] = (np.array([seat.xy[0], seat.xy[1], height]), -1)
    return points


def sample(env: TabletopEnv, task: str, seed: int) -> tuple[dict[str, bytes], dict]:
    """One episode start: JPEG bytes per camera, and the labels."""
    obs = env.reset(seed)
    frames = {}
    for camera in CAMERAS:
        buffer = io.BytesIO()
        Image.fromarray(obs.images[camera]).save(buffer, format="JPEG", quality=JPEG_QUALITY)
        frames[camera] = buffer.getvalue()
    labels = {"task": task, "seed": seed, "instruction": env.episode.instruction, "room": env.episode.room,
              "fixture": [env.fixture_pose.x, env.fixture_pose.y, env.fixture_pose.yaw], "keypoints": {}}
    for channel, (point, body) in keypoints(env).items():
        entry = {"world": [round(float(v), 5) for v in point]}
        for camera in CAMERAS:
            u, v, depth = project(env, camera, point)
            in_frame = bool(np.isfinite(u) and 0 <= u < WIDTH and 0 <= v < HEIGHT)
            entry[camera] = {"uv": [round(u, 2), round(v, 2)] if np.isfinite(u) else None, "in_frame": in_frame,
                             "visible": bool(in_frame and visible(env, camera, point, body)), "depth": round(depth, 4)}
        labels["keypoints"][channel] = entry
    return frames, labels


def preview(frames: dict[str, bytes], labels: dict, folder: Path) -> None:
    """Draw the labels on the frames: green if visible, red if hidden."""
    folder.mkdir(parents=True, exist_ok=True)
    for camera in CAMERAS:
        with Image.open(io.BytesIO(frames[camera])) as frame:
            big = frame.convert("RGB").resize((WIDTH * 2, HEIGHT * 2), Image.Resampling.LANCZOS)
        draw = ImageDraw.Draw(big)
        for channel, entry in labels["keypoints"].items():
            mark = entry[camera]
            if not mark["in_frame"]:
                continue
            x, y = mark["uv"][0] * 2, mark["uv"][1] * 2
            colour = (0, 255, 0) if mark["visible"] else (255, 60, 60)
            draw.ellipse([x - 4, y - 4, x + 4, y + 4], outline=colour, width=2)
            draw.text((x + 6, y - 6), channel.replace("fixture.", "").replace("bolt_", "b").replace("nut_", "n"), fill=colour)
        big.save(folder / f"{labels['task']}-{labels['seed']}-{camera}.png")


def generate(task: str, first: int, last: int, preview_dir: Path | None = None) -> dict:
    """Samples for seeds first..last-1 as arrays ready for np.savez."""
    env = TabletopEnv(task)
    frames_by_camera = {camera: [] for camera in CAMERAS}
    all_labels = []
    for seed in range(first, last):
        frames, labels = sample(env, task, seed)
        for camera in CAMERAS:
            frames_by_camera[camera].append(np.frombuffer(frames[camera], dtype=np.uint8))
        all_labels.append(json.dumps(labels))
        if preview_dir is not None:
            preview(frames, labels, preview_dir)
    env.close()
    return pack(frames_by_camera, all_labels)


def pack(frames_by_camera: dict[str, list], all_labels: list[str]) -> dict:
    """Plain arrays only, so a shard loads with allow_pickle=False.

    Each camera's JPEGs are one long byte array plus the offset where each frame starts and ends.
    """
    arrays = {}
    for camera, frames in frames_by_camera.items():
        arrays[f"jpeg_{camera}_bytes"] = np.concatenate([np.asarray(frame, dtype=np.uint8) for frame in frames])
        arrays[f"jpeg_{camera}_offsets"] = np.cumsum([0] + [len(frame) for frame in frames]).astype(np.int64)
    arrays["labels"] = np.array(all_labels)
    arrays["channels"] = np.array(CHANNELS)
    return arrays


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--task", default="bolt_to_tray")
    parser.add_argument("--seeds", type=int, nargs=2, required=True, metavar=("FIRST", "LAST"), help="LAST is excluded")
    parser.add_argument("--out", required=True)
    parser.add_argument("--preview", default="", help="folder for frames with the labels drawn on them")
    args = parser.parse_args()
    started = time.monotonic()
    arrays = generate(args.task, args.seeds[0], args.seeds[1], Path(args.preview) if args.preview else None)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    np.savez(args.out, **arrays)
    count = args.seeds[1] - args.seeds[0]
    print(f"{count} samples of {args.task} in {time.monotonic() - started:.1f} s -> {args.out}")


if __name__ == "__main__":
    main()
