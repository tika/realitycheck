"""Verify local overlays, and render one episode's original and augmented views."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw
import pyarrow.parquet as pq

from pipeline import CAMERAS, FPS, HEIGHT, TRAIN, WIDTH, decode


def check_video(path, length):
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-threads", "1", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,avg_frame_rate,nb_read_frames,start_time", "-of", "json", str(path),
    ]))["streams"]
    stream, = streams
    assert (stream["width"], stream["height"], Fraction(stream["avg_frame_rate"])) == (WIDTH, HEIGHT, FPS), path
    assert int(stream["nb_read_frames"]) == length and float(stream["start_time"]) == 0, path


def verify(source, output):
    manifests = []
    for path in sorted(output.glob("episode-*/manifest.json")):
        manifest = json.loads(path.read_text())
        original = pq.read_table(
            source / manifest["parquet"], filters=[("episode_index", "=", manifest["episode"])]
        )
        copy = pq.read_table(path.parent / manifest["parquet"])
        assert manifest["split"] == "train" and manifest["episode"] in TRAIN, path
        assert len(copy) == manifest["length"] and original.equals(copy, check_metadata=True), path
        assert set(manifest["cameras"]) == set(CAMERAS), path
        for camera in manifest["cameras"].values():
            check_video(path.parent / camera["video"], len(copy))
        manifests.append((path.parent, manifest))
    if not manifests:
        raise ValueError("No episode manifests found")
    print(f"Verified {len(manifests)} exact Parquet copies and {len(manifests) * len(CAMERAS)} MP4s")
    return manifests


def draw_grid(source, manifests, episode, frame, path):
    variants = sorted(
        [(folder, m) for folder, m in manifests if m["episode"] == episode], key=lambda item: item[1]["variant"]
    )
    if not variants or not 0 <= frame < variants[0][1]["length"]:
        raise ValueError("Preview episode or frame not found")
    tw, th, header, gutter = 320, 180, 24, 8
    canvas = Image.new("RGB", ((tw + gutter) * (len(variants) + 1) + gutter, (th + header + gutter) * 3 + header), "#171a1e")
    title = ImageDraw.Draw(canvas)
    title.text((gutter, 5), f"Local pilot | real demo {episode:03d}, frame {frame:03d} ({frame / FPS:.2f} s)", fill="white")
    for row, camera in enumerate(CAMERAS):
        meta = variants[0][1]["cameras"][camera]
        inputs = [(source / meta["source_video"], meta["source_start_frame"] + frame, "original")]
        inputs.extend((folder / m["cameras"][camera]["video"], frame, f"variant {m['variant']}") for folder, m in variants)
        for column, (video, index, label) in enumerate(inputs):
            rgb = subprocess.check_output(decode(video, index, 1))
            sample = Image.frombytes("RGB", (WIDTH, HEIGHT), rgb).resize((tw, th), Image.Resampling.LANCZOS)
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
    args = parser.parse_args()
    draw_grid(args.source, verify(args.source, args.output), args.episode, args.frame, args.grid)
