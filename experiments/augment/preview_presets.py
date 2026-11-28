"""Render fixed-exposure and fixture-tint examples on a matched three-camera frame."""

import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from pipeline import CAMERAS, PRESETS, Job, fixture_mask, parameters, read_frames, recording, source_video, transform


def draw_grid(source, episode, frame, destination):
    _, meta = recording(source, episode)
    if not 0 <= frame < meta["length"]:
        raise ValueError("Frame outside episode")
    width, height, gap, label_height, top = 320, 180, 8, 23, 24
    columns = ("original", "darker | -1 EV", "brighter | +1 EV", "fixture tint only", "fixture mask overlay")
    canvas = Image.new("RGB", ((width + gap) * len(columns) + gap, top + 3 * (height + gap + label_height)), "#171a1e")
    draw = ImageDraw.Draw(canvas)
    draw.text((gap, 5), f"Real screw demo {episode:03d}, frame {frame:03d} | local visual comparison", fill="white")
    for row, camera in enumerate(CAMERAS):
        path, offset = source_video(source, meta, camera)
        rgb, = read_frames(path, offset + frame, 1)
        examples = [transform(parameters(Job(episode, 1, preset=name), camera))(rgb, frame) for name in PRESETS]
        mask = fixture_mask(rgb)
        if not mask.any() or not np.array_equal(rgb[~mask], examples[-1][~mask]):
            raise ValueError(f"{camera}: tint is not confined to a nonempty fixture mask")
        overlay = rgb.copy()
        overlay[mask] = np.rint(rgb[mask] * 0.48 + np.array([255, 64, 165]) * 0.52).astype(np.uint8)
        print(f"{camera}: {mask.sum()} masked pixels; no changes outside the mask")
        for column, (name, example) in enumerate(zip(columns, [rgb, *examples, overlay])):
            x = gap + column * (width + gap)
            y = top + row * (height + gap + label_height)
            draw.text((x, y + 3), f"{camera} | {name}", fill="white")
            canvas.paste(Image.fromarray(example).resize((width, height), Image.Resampling.LANCZOS), (x, y + label_height))
    canvas.save(destination)
    print(f"Preview: {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--episode", type=int, default=3)
    parser.add_argument("--frame", type=int, default=40)
    args = parser.parse_args()
    draw_grid(args.source, args.episode, args.frame, args.output)
