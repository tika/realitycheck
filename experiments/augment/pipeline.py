"""Train-only video overlays for the pinned Reality Check screw demonstrations."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import cv2
import numpy as np
import pyarrow.parquet as pq


REVISION = "39a058fa0a71ab0ae60dbdc14a83bab9e4964551"
HELD_OUT = frozenset({1, 2, 4, 11, 18, 20, 21, 36, 39, 46, 49, 63, 71, 80, 82, 83, 86, 89})
TRAIN = frozenset(range(90)) - HELD_OUT
CAMERAS = ("wrist", "left", "right")
WIDTH, HEIGHT, FPS = 640, 360, 20
FRAME_BYTES = WIDTH * HEIGHT * 3


@dataclass(frozen=True)
class Job:
    episode: int
    variant: int
    seed: int = 0

    def __post_init__(self):
        if self.episode not in TRAIN:
            raise ValueError(f"Episode {self.episode} is not in the pinned training split")
        if self.variant < 1 or self.seed < 0:
            raise ValueError("Variants must be positive and seeds nonnegative")


def jobs(episodes, variants, seed):
    if variants < 1 or not episodes or len(set(episodes)) != len(episodes):
        raise ValueError("Request unique training episode IDs and at least one variant")
    return [Job(episode, variant, seed) for episode in episodes for variant in range(1, variants + 1)]


def parameters(job, camera):
    rng = np.random.default_rng(np.random.SeedSequence([job.seed, job.episode, job.variant, CAMERAS.index(camera)]))
    return {
        "shift": rng.uniform(-3, 3, 2).tolist(),
        "rotation": float(rng.uniform(-1, 1)),
        "phase": rng.uniform(0, 2 * np.pi, 3).tolist(),
        "frequency_hz": rng.uniform(0.25, 0.75, 3).tolist(),
        "shake": [1.5, 1.5, 0.45],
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


def transform(params):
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


def recording(root, episode):
    info = json.loads((root / "meta/info.json").read_text())
    if (info["codebase_version"], info["total_frames"], info["total_episodes"], info["fps"]) != (
        "v3.0", 22410, 90, FPS
    ):
        raise ValueError(f"Expected w3joe/reality-check-dataset at {REVISION}")
    for path in sorted(root.glob("meta/episodes/**/*.parquet")):
        row = pq.read_table(path, filters=[("episode_index", "=", episode)]).to_pylist()
        if row:
            return info, row[0]
    raise ValueError(f"Missing episode metadata for {episode}")


def source_video(root, meta, camera):
    key = f"videos/observation.images.{camera}/"
    chunk, file = (meta[key + suffix] for suffix in ("chunk_index", "file_index"))
    start, end = (meta[key + suffix] for suffix in ("from_timestamp", "to_timestamp"))
    start_frame = round(start * FPS)
    if round(end * FPS) - start_frame != meta["length"]:
        raise ValueError(f"{camera}: incorrect episode length in video metadata")
    return root / key / f"chunk-{chunk:03d}/file-{file:03d}.mp4", start_frame


def decode(path, start, length):
    return [
        "ffmpeg", "-nostdin", "-v", "error", "-ss", f"{start / FPS:.6f}",
        "-threads", "1", "-i", str(path), "-frames:v", str(length),
        "-vsync", "0", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "-",
    ]


def write_video(source, start, length, output, params):
    output.parent.mkdir(parents=True)
    encode = [
        "ffmpeg", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
        "-threads", "1", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output),
    ]
    apply_frame = transform(params)
    with subprocess.Popen(decode(source, start, length), stdout=subprocess.PIPE) as reader:
        with subprocess.Popen(encode, stdin=subprocess.PIPE) as writer:
            try:
                for index in range(length):
                    raw = reader.stdout.read(FRAME_BYTES)
                    if len(raw) != FRAME_BYTES:
                        raise ValueError(f"{source}: missing or short frame {start + index}")
                    frame = np.frombuffer(raw, dtype=np.uint8).reshape(HEIGHT, WIDTH, 3)
                    writer.stdin.write(apply_frame(frame, index).tobytes())
                if reader.stdout.read(1) or reader.wait():
                    raise RuntimeError(f"Unexpected decoder output: {source}")
            except BaseException:
                reader.kill()
                writer.kill()
                raise
            finally:
                writer.stdin.close()
            if writer.wait():
                raise RuntimeError(f"Could not write {output}")


def augment(source, output, job):
    cv2.setNumThreads(1)
    info, meta = recording(source, job.episode)
    data_path = Path(info["data_path"].format(
        chunk_index=meta["data/chunk_index"], file_index=meta["data/file_index"]
    ))
    rows = pq.read_table(source / data_path, filters=[("episode_index", "=", job.episode)])
    expected = list(range(meta["length"]))
    if rows["frame_index"].to_pylist() != expected or not np.allclose(
        rows["timestamp"].to_numpy(), np.arange(len(expected)) / FPS, rtol=0, atol=1e-5
    ):
        raise ValueError(f"Episode {job.episode}: frame indices or timestamps do not match the 20 Hz grid")
    output.mkdir(parents=True, exist_ok=True)
    destination = output / f"episode-{job.episode:03d}-variant-{job.variant:03d}"
    if destination.exists():
        raise FileExistsError(destination)
    manifest = {
        **asdict(job), "source": "w3joe/reality-check-dataset", "revision": REVISION, "split": "train",
        "length": meta["length"], "fps": FPS, "parquet": str(data_path), "cameras": {},
    }
    with TemporaryDirectory(dir=output) as temporary:
        work = Path(temporary) / "episode"
        (work / data_path).parent.mkdir(parents=True)
        pq.write_table(rows, work / data_path)
        for camera in CAMERAS:
            path, start = source_video(source, meta, camera)
            video = Path(info["video_path"].format(
                video_key=f"observation.images.{camera}", chunk_index=0, file_index=0
            ))
            params = parameters(job, camera)
            write_video(path, start, meta["length"], work / video, params)
            manifest["cameras"][camera] = {
                "video": str(video), "source_video": str(path.relative_to(source)),
                "source_start_frame": start, "start_frame": 0, "params": params,
            }
        (work / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        work.rename(destination)
    return str(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--episodes", type=int, nargs="+", required=True)
    parser.add_argument("--variants", type=int, default=3)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    planned = jobs(args.episodes, args.variants, args.seed)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(augment, [args.source] * len(planned), [args.output] * len(planned), planned):
            print(result, flush=True)


if __name__ == "__main__":
    main()
