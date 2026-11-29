"""Train-only video overlays for the pinned Reality Check screw demonstrations."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile
import warnings

import cv2
import numpy as np
import pyarrow.parquet as pq


REVISION = "39a058fa0a71ab0ae60dbdc14a83bab9e4964551"
SOURCE_DIGESTS = json.loads(Path(__file__).with_name("source_sha256.json").read_text())
TASK_EPISODES = {
    0: (*range(30), *range(59, 76)),
    1: (*range(30, 45), *range(76, 86)),
    2: (*range(45, 59), *range(86, 90)),
}


def held_out_split(task_episodes):
    rng = np.random.default_rng(0)
    held = set()
    for task in sorted(task_episodes):
        ids = sorted(task_episodes[task])
        held.update(rng.permutation(ids)[: max(1, round(len(ids) * 0.2))].tolist())
    return frozenset(held)


HELD_OUT = held_out_split(TASK_EPISODES)
TRAIN = frozenset(range(90)) - HELD_OUT
CAMERAS = ("wrist", "left", "right")
WIDTH, HEIGHT, FPS = 640, 360, 20
FRAME_BYTES = WIDTH * HEIGHT * 3
PRESETS = ("light_dark", "light_bright", "fixture_tint")


@dataclass(frozen=True)
class Job:
    episode: int
    variant: int
    seed: int = 0
    preset: str | None = None
    shake: bool = False

    def __post_init__(self):
        if self.episode not in TRAIN:
            raise ValueError(f"Episode {self.episode} is not in the pinned training split")
        if self.variant < 1 or self.seed < 0:
            raise ValueError("Variants must be positive and seeds nonnegative")
        if self.preset is not None and self.preset not in PRESETS:
            raise ValueError(f"Unknown preset: {self.preset}")
        if self.preset is not None and self.variant != 1:
            raise ValueError("Fixed presets support only one variant per episode")


def jobs(episodes, variants, seed, preset=None, shake=False):
    if variants is None:
        variants = 1 if preset is not None else 3
    if variants < 1 or not episodes or len(set(episodes)) != len(episodes):
        raise ValueError("Request unique training episode IDs and at least one variant")
    return [Job(episode, variant, seed, preset, shake) for episode in episodes for variant in range(1, variants + 1)]


def parameters(job, camera):
    if job.preset in ("light_dark", "light_bright"):
        return {"preset": job.preset, "ev": -1 if job.preset == "light_dark" else 1}
    if job.preset == "fixture_tint":
        return {"preset": job.preset, "hue": 6, "saturation": 1.11}
    rng = np.random.default_rng(np.random.SeedSequence([job.seed, job.episode, job.variant, CAMERAS.index(camera)]))
    side = camera != "wrist"
    return {
        "shift": rng.uniform(-22, 22, 2).tolist() if side else [0, 0],
        "rotation": float(rng.uniform(-2, 2)) if side else 0,
        "phase": rng.uniform(0, 2 * np.pi, 3).tolist(),
        "frequency_hz": rng.uniform(0.25, 0.75, 3).tolist(),
        "shake": [1.5, 1.5, 0.45] if side and job.shake else [0, 0, 0],
        "brightness": float(rng.uniform(0.87, 1.13)),
        "gamma": float(rng.uniform(0.88, 1.12)),
        "gradient": rng.uniform(-0.07, 0.07, 2).tolist(),
        "vignette": float(rng.uniform(0, 0.1)),
        "hue": int(rng.integers(-3, 4)),
        "saturation": float(rng.uniform(0.85, 1.15)),
        "white_balance_rgb": rng.uniform(0.92, 1.08, 3).tolist(),
        "blur_sigma": float(rng.uniform(0, 0.65)),
        "jpeg_quality": int(rng.integers(83, 96)),
    }


def fixture_mask(rgb):
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    mask = cv2.inRange(hsv, (82, 82, 55), (112, 255, 255))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count == 1:
        return np.zeros(mask.shape, dtype=bool)
    largest = int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) + 1
    core = (labels == largest) & (stats[largest, cv2.CC_STAT_AREA] >= 1000)
    if not core.any():
        return core
    points = cv2.findNonZero(core.astype(np.uint8))
    hull = cv2.fillConvexPoly(np.zeros_like(mask), cv2.convexHull(points), 1)
    neighborhood = cv2.dilate(hull, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))).astype(bool)
    weak = cv2.inRange(hsv, (77, 43, 25), (116, 255, 255)).astype(bool)
    candidates = np.uint8(core | (neighborhood & weak))
    candidates = cv2.morphologyEx(candidates, cv2.MORPH_OPEN, kernel)
    candidates |= core
    _, regions = cv2.connectedComponents(candidates)
    return np.isin(regions, np.unique(regions[core]))


def transform(params, on_empty_mask=None):
    if params.get("preset") in ("light_dark", "light_bright"):
        srgb = np.arange(256) / 255
        linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
        exposed = np.clip(linear * 2 ** params["ev"], 0, 1)
        srgb = np.where(exposed <= 0.0031308, exposed * 12.92, 1.055 * exposed ** (1 / 2.4) - 0.055)
        lut = np.rint(srgb * 255).astype(np.uint8)
        return lambda rgb, _: cv2.LUT(rgb, lut)
    if params.get("preset") == "fixture_tint":
        def tint(rgb, _):
            mask = fixture_mask(rgb)
            if not mask.any():
                if on_empty_mask is not None:
                    on_empty_mask()
                return rgb
            hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
            hsv[mask, 0] = (hsv[mask, 0].astype(np.int16) + params["hue"]) % 180
            hsv[mask, 1] = np.rint(hsv[mask, 1] * params["saturation"]).clip(0, 255).astype(np.uint8)
            output = rgb.copy()
            output[mask] = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)[mask]
            return output

        return tint
    frequency = np.array(params["frequency_hz"]) * (2 * np.pi / FPS)
    anchor = np.array([*params["shift"], params["rotation"]])
    gx = np.linspace(-1, 1, WIDTH, dtype=np.float32)[None, :]
    gy = np.linspace(-1, 1, HEIGHT, dtype=np.float32)[:, None]
    light = (
        params["brightness"] + params["gradient"][0] * gx + params["gradient"][1] * gy
        - params["vignette"] * (gx**2 + gy**2) / 2
    )
    gain = light[..., None] * np.array(params["white_balance_rgb"], dtype=np.float32)
    gamma = ((np.arange(256) / 255) ** params["gamma"] * 255).round().astype(np.uint8)

    def frame(rgb, index):
        moved = rgb
        if anchor.any() or any(params["shake"]):
            dx, dy, angle = anchor + params["shake"] * np.sin(frequency * index + params["phase"])
            warp = cv2.getRotationMatrix2D((WIDTH / 2, HEIGHT / 2), angle, 1)
            warp[:, 2] += [dx, dy]
            moved = cv2.warpAffine(rgb, warp, (WIDTH, HEIGHT), borderMode=cv2.BORDER_REFLECT_101)
        exposed = (cv2.LUT(moved, gamma) * gain).clip(0, 255).astype(np.uint8)
        hsv = cv2.cvtColor(exposed, cv2.COLOR_RGB2HSV)
        hsv[:, :, 0] = (hsv[:, :, 0].astype(np.int16) + params["hue"]) % 180
        hsv[:, :, 1] = (hsv[:, :, 1] * params["saturation"]).clip(0, 255).astype(np.uint8)
        bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
        if params["blur_sigma"] >= 0.2:
            bgr = cv2.GaussianBlur(bgr, (3, 3), params["blur_sigma"])
        ok, encoded = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, params["jpeg_quality"]])
        if not ok:
            raise RuntimeError("Could not encode augmented JPEG")
        return cv2.cvtColor(cv2.imdecode(encoded, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)

    return frame


def child_path(root, relative):
    root = Path(root).resolve()
    relative = Path(relative)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"Unsafe path: {relative}")
    path = (root / relative).resolve()
    if path == root or not path.is_relative_to(root):
        raise ValueError(f"Path escapes its root: {relative}")
    return path


@lru_cache(maxsize=128)
def file_digest(path, identity):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def checksum(path):
    stat = path.stat()
    return file_digest(path, (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))


def verify_shard(root, relative):
    path = child_path(root, relative)
    expected = SOURCE_DIGESTS.get(str(relative))
    if expected is None or checksum(path) != expected:
        raise ValueError(f"Pinned SHA-256 mismatch for {relative}")
    return path


def recording(root, episode):
    info = json.loads(verify_shard(root, "meta/info.json").read_text())
    if (info["codebase_version"], info["total_frames"], info["total_episodes"], info["fps"]) != (
        "v3.0", 22410, 90, FPS
    ):
        raise ValueError(f"Expected w3joe/reality-check-dataset at {REVISION}")
    tasks = {
        row["task"]: row["task_index"]
        for row in pq.read_table(verify_shard(root, "meta/tasks.parquet")).to_pylist()
    }
    groups = {}
    selected = None
    for relative in sorted(key for key in SOURCE_DIGESTS if key.startswith("meta/episodes/")):
        rows = pq.read_table(verify_shard(root, relative)).to_pylist()
        for row in rows:
            task, = row["tasks"]
            groups.setdefault(tasks[task], []).append(row["episode_index"])
            if row["episode_index"] == episode:
                selected = row
    if {task: tuple(sorted(ids)) for task, ids in groups.items()} != TASK_EPISODES or held_out_split(groups) != HELD_OUT:
        raise ValueError("Pinned dataset task / held-out split mismatch")
    if selected is not None:
        return info, selected
    raise ValueError(f"Missing episode metadata for {episode}")


def source_video(root, meta, camera):
    key = f"videos/observation.images.{camera}/"
    chunk, file = (meta[key + suffix] for suffix in ("chunk_index", "file_index"))
    start, end = (meta[key + suffix] for suffix in ("from_timestamp", "to_timestamp"))
    start_frame = round(start * FPS)
    if round(end * FPS) - start_frame != meta["length"]:
        raise ValueError(f"{camera}: incorrect episode length in video metadata")
    return verify_shard(root, Path(key) / f"chunk-{chunk:03d}/file-{file:03d}.mp4"), start_frame


def decode(path, start, length):
    first, end = start / FPS, (start + length) / FPS
    return [
        "ffmpeg", "-nostdin", "-hide_banner", "-v", "info", "-copyts", "-ss", f"{first:.6f}",
        "-threads", "1", "-i", str(path), "-to", f"{end:.6f}",
        "-vf", f"trim=start={first:.6f}:end={end:.6f},showinfo",
        "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "-",
    ]


def check_timestamps(log, start, length, path):
    bases = set(re.findall(r"config in time_base: (\d+/\d+)", log))
    frames = re.findall(r"\bn:\s*(\d+)\s+pts:\s*(-?\d+).*?\bs:(\d+x\d+)", log)
    if len(bases) != 1 or len(frames) != length:
        raise ValueError(f"{path}: missing or extra frame timestamps")
    base = Fraction(bases.pop())
    for i, (index, pts, size) in enumerate(frames):
        if int(index) != i or int(pts) * base != Fraction(start + i, FPS) or size != f"{WIDTH}x{HEIGHT}":
            raise ValueError(f"{path}: timestamp or dimensions mismatch at frame {start + i}")


def read_frames(path, start, length):
    with TemporaryFile() as log:
        with subprocess.Popen(decode(path, start, length), stdout=subprocess.PIPE, stderr=log) as reader:
            try:
                for index in range(length):
                    raw = reader.stdout.read(FRAME_BYTES)
                    if len(raw) != FRAME_BYTES:
                        raise ValueError(f"{path}: missing or short frame {start + index}")
                    yield np.frombuffer(raw, dtype=np.uint8).reshape(HEIGHT, WIDTH, 3)
                if reader.stdout.read(1) or reader.wait():
                    raise ValueError(f"{path}: unexpected decoder output")
            finally:
                if reader.poll() is None:
                    reader.kill()
        log.seek(0)
        check_timestamps(log.read().decode(errors="replace"), start, length, path)


def write_video(source, start, length, output, params):
    output.parent.mkdir(parents=True)
    encode = [
        "ffmpeg", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
        "-threads", "1", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output),
    ]
    empty_masks = 0

    def count_empty_mask():
        nonlocal empty_masks
        empty_masks += 1

    apply_frame = transform(params, count_empty_mask)
    with subprocess.Popen(encode, stdin=subprocess.PIPE) as writer:
        try:
            for index, frame in enumerate(read_frames(source, start, length)):
                writer.stdin.write(apply_frame(frame, index).tobytes())
        except BaseException:
            writer.kill()
            raise
        finally:
            writer.stdin.close()
        if writer.wait():
            raise RuntimeError(f"Could not write {output}")
    return {"frame_total": length, "fixture_mask_empty_frames": empty_masks if params.get("preset") == "fixture_tint" else None}


def prepare_variant(source, job):
    info, meta = recording(source, job.episode)
    data_path = Path(info["data_path"].format(
        chunk_index=meta["data/chunk_index"], file_index=meta["data/file_index"]
    ))
    rows = pq.read_table(verify_shard(source, data_path), filters=[("episode_index", "=", job.episode)])
    expected = list(range(meta["length"]))
    if rows["frame_index"].to_pylist() != expected or not np.allclose(
        rows["timestamp"].to_numpy(), np.arange(len(expected)) / FPS, rtol=0, atol=1e-5
    ):
        raise ValueError(f"Episode {job.episode}: frame indices or timestamps do not match the 20 Hz grid")
    manifest = {
        **asdict(job), "source": "w3joe/reality-check-dataset", "revision": REVISION, "split": "train",
        "length": meta["length"], "fps": FPS, "parquet": str(data_path), "cameras": {},
    }
    videos = {}
    for camera in CAMERAS:
        path, start = source_video(source, meta, camera)
        video = info["video_path"].format(video_key=f"observation.images.{camera}", chunk_index=0, file_index=0)
        manifest["cameras"][camera] = {
            "video": video, "source_video": str(path.relative_to(source.resolve())),
            "source_start_frame": start, "start_frame": 0, "params": parameters(job, camera),
        }
        videos[camera] = path
    return rows, manifest, videos


def artifact_paths(folder, manifest):
    relatives = [manifest["parquet"], *(entry["video"] for entry in manifest["cameras"].values())]
    paths = {relative: child_path(folder, relative) for relative in relatives}
    if len(set(paths.values())) != 1 + len(CAMERAS):
        raise ValueError("Expected distinct Parquet and camera output paths")
    return paths


def validate_variant(folder, rows, expected):
    manifest = json.loads(child_path(folder, "manifest.json").read_text())
    digests = manifest.pop("artifact_sha256", None)
    stats = manifest.pop("frame_stats", {})
    if manifest != expected:
        raise ValueError(f"{folder}: manifest does not match the requested variant and source provenance")
    paths = artifact_paths(folder, manifest)
    if digests != {relative: checksum(path) for relative, path in paths.items()}:
        raise ValueError(f"{folder}: output artifact SHA-256 mismatch")
    if not rows.equals(pq.read_table(paths[manifest["parquet"]]), check_metadata=True):
        raise ValueError(f"{folder}: Parquet rows differ from the original episode")
    if set(stats) != set(CAMERAS):
        raise ValueError(f"{folder}: missing or unexpected camera frame stats")
    for camera, values in stats.items():
        empty = values.get("fixture_mask_empty_frames")
        total = values.get("frame_total")
        if (
            set(values) != {"frame_total", "fixture_mask_empty_frames"}
            or type(total) is not int
            or total != len(rows)
            or (manifest["preset"] == "fixture_tint" and (type(empty) is not int or not 0 <= empty <= total))
            or (manifest["preset"] != "fixture_tint" and empty is not None)
        ):
            raise ValueError(f"{folder}: invalid frame stats for {camera}")
    manifest["artifact_sha256"] = digests
    manifest["frame_stats"] = stats
    return manifest


def warn_empty_masks(manifest):
    for camera, values in manifest["frame_stats"].items():
        empty = values["fixture_mask_empty_frames"]
        if empty:
            warnings.warn(
                f"Episode {manifest['episode']} variant {manifest['variant']} {camera}: "
                f"empty fixture mask in {empty}/{values['frame_total']} frames",
                stacklevel=2,
            )


def augment(source, output, job):
    cv2.setNumThreads(1)
    rows, manifest, videos = prepare_variant(source, job)
    output.mkdir(parents=True, exist_ok=True)
    destination = child_path(output, f"episode-{job.episode:03d}-variant-{job.variant:03d}")
    if destination.exists():
        warn_empty_masks(validate_variant(destination, rows, manifest))
        return str(destination)
    with TemporaryDirectory(dir=output) as temporary:
        work = Path(temporary) / "episode"
        paths = artifact_paths(work, manifest)
        data = paths[manifest["parquet"]]
        data.parent.mkdir(parents=True)
        pq.write_table(rows, data)
        manifest["frame_stats"] = {
            camera: write_video(
                videos[camera], entry["source_start_frame"], manifest["length"], paths[entry["video"]], entry["params"]
            )
            for camera, entry in manifest["cameras"].items()
        }
        manifest["artifact_sha256"] = {relative: checksum(path) for relative, path in paths.items()}
        child_path(work, "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        work.rename(destination)
    warn_empty_masks(manifest)
    return str(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--episodes", type=int, nargs="+", required=True)
    parser.add_argument("--variants", type=int, help="Variants per episode (default: 3, or 1 with a preset)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--preset", choices=PRESETS)
    parser.add_argument("--shake", action="store_true")
    args = parser.parse_args()
    planned = jobs(args.episodes, args.variants, args.seed, args.preset, args.shake)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(augment, [args.source] * len(planned), [args.output] * len(planned), planned):
            print(result, flush=True)


if __name__ == "__main__":
    main()
