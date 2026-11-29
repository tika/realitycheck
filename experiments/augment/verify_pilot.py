"""Verify local overlays, and render one episode's original and augmented views."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw

if __package__:
    from .pipeline import CAMERAS, FPS, HEIGHT, WIDTH, Job, child_path, prepare_variant, read_frames, validate_variant
else:
    from pipeline import CAMERAS, FPS, HEIGHT, WIDTH, Job, child_path, prepare_variant, read_frames, validate_variant


def check_video(path, frame_indices):
    report = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-threads", "1", "-show_frames", "-select_streams", "v:0",
        "-show_entries", "frame=pts,pkt_pts:stream=width,height,avg_frame_rate,start_time,time_base",
        "-of", "json", str(path),
    ]))
    streams, frames = report.get("streams", []), report.get("frames", [])
    stream, = streams
    if (stream["width"], stream["height"], Fraction(stream["avg_frame_rate"])) != (WIDTH, HEIGHT, FPS):
        raise ValueError(f"{path}: unexpected video dimensions or rate")
    if len(frames) != len(frame_indices) or Fraction(stream["start_time"]) != 0:
        raise ValueError(f"{path}: unexpected frame count or start time")
    time_base = Fraction(stream["time_base"])
    for frame, index in zip(frames, frame_indices):
        pts = frame.get("pts", frame.get("pkt_pts"))
        if pts is None or int(pts) * time_base != Fraction(index, FPS):
            raise ValueError(f"{path}: PTS mismatch for row frame {index}")


def verify(source, output):
    manifests = []
    for path in sorted(output.glob("episode-*/manifest.json")):
        folder = child_path(output, path.parent.name)
        manifest = json.loads(child_path(folder, "manifest.json").read_text())
        job = Job(**{key: manifest[key] for key in ("episode", "variant", "seed", "preset", "shake")})
        if folder.name != f"episode-{job.episode:03d}-variant-{job.variant:03d}":
            raise ValueError(f"{folder}: directory does not match manifest episode and variant")
        original, expected, _ = prepare_variant(source, job)
        manifest = validate_variant(folder, original, expected)
        frame_indices = original["frame_index"].to_pylist()
        for camera in manifest["cameras"].values():
            check_video(child_path(folder, camera["video"]), frame_indices)
        manifests.append((folder, manifest))
    if not manifests:
        raise ValueError("No episode manifests found")
    print(f"Verified {len(manifests)} exact Parquet copies and {len(manifests) * len(CAMERAS)} MP4s")
    return manifests


def draw_grid(source, manifests, episode, frame, path, label):
    variants = sorted(
        [(folder, m) for folder, m in manifests if m["episode"] == episode], key=lambda item: item[1]["variant"]
    )
    if not variants or not 0 <= frame < variants[0][1]["length"]:
        raise ValueError("Preview episode or frame not found")
    tw, th, header, gutter = 320, 180, 24, 8
    canvas = Image.new("RGB", ((tw + gutter) * (len(variants) + 1) + gutter, (th + header + gutter) * 3 + header), "#171a1e")
    title = ImageDraw.Draw(canvas)
    title.text((gutter, 5), f"{label} | real demo {episode:03d}, frame {frame:03d} ({frame / FPS:.2f} s)", fill="white")
    for row, camera in enumerate(CAMERAS):
        meta = variants[0][1]["cameras"][camera]
        inputs = [(source / meta["source_video"], meta["source_start_frame"] + frame, "original")]
        inputs.extend((folder / m["cameras"][camera]["video"], frame, f"variant {m['variant']}") for folder, m in variants)
        for column, (video, index, label) in enumerate(inputs):
            image, = read_frames(video, index, 1)
            sample = Image.fromarray(image).resize((tw, th), Image.Resampling.LANCZOS)
            x, y = column * (tw + gutter) + gutter, row * (th + header + gutter) + header
            title.text((x, y + 5), f"{camera} | {label}", fill="white")
            canvas.paste(sample, (x, y + header))
    canvas.save(path)
    print(f"Preview: {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--grid", type=Path, required=True)
    parser.add_argument("--episode", type=int, required=True)
    parser.add_argument("--frame", type=int, default=40)
    parser.add_argument("--label", default="Local pilot")
    args = parser.parse_args()
    draw_grid(args.source, verify(args.source, args.output), args.episode, args.frame, args.grid, args.label)
