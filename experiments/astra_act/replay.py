"""Render a synchronized comparison from the actual scored teacher and ACT commands."""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from rc_engine.tasks.tabletop import TabletopEnv

from .record import command
from .teacher import Teacher


def frames(seed, actions, steps, label):
    env = TabletopEnv("bolt_to_tray")
    env.render = False
    images = []
    try:
        env.reset(seed)
        teacher = Teacher(env) if actions is None else None
        for index in range(steps if teacher else min(steps, len(actions))):
            if teacher:
                dq, grip = teacher.act()
                action = [*dq, grip]
            else:
                action = actions[index]
            result = env.step(command(action))
            if index % 2 == 0 or result.done:
                frame = Image.fromarray(env._grab(env.data, "right", (480, 270)))
                image = Image.new("RGB", (480, 304), (20, 25, 30))
                image.paste(frame, (0, 34))
                draw = ImageDraw.Draw(image)
                status = "complete" if result.success else f"step {index + 1}"
                draw.text(
                    (10, 10),
                    f"{label}   |   {status}   |   score {result.score:.1f}",
                    fill="white",
                )
                images.append(image)
            if result.done:
                break
        return images, result
    finally:
        env.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("teacher", type=Path)
    parser.add_argument("actions", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--steps", type=int, default=210)
    args = parser.parse_args()
    with np.load(args.teacher) as z:
        recorded = json.loads(str(z["meta"]))
        seed = recorded["seed"]
        left, result = frames(seed, None, args.steps, "Astra teacher")
        if (
            recorded["steps"] <= args.steps
            and abs(result.score - recorded["score"]) > 1e-5
        ):
            raise RuntimeError("Teacher replay diverged from scored run")
    right, _ = frames(seed, np.load(args.actions), args.steps, "ACT student")
    process = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "960x304",
            "-r",
            "10",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(args.output),
        ],
        stdin=subprocess.PIPE,
    )
    for i in range(max(len(left), len(right))):
        image = Image.new("RGB", (960, 304))
        image.paste(left[min(i, len(left) - 1)], (0, 0))
        image.paste(right[min(i, len(right) - 1)], (480, 0))
        process.stdin.write(image.tobytes())
    process.stdin.close()
    if process.wait():
        raise RuntimeError("ffmpeg encoding failed")
