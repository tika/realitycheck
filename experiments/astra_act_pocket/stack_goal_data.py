"""Save the contestant goal views from author-generated two-stage assembly scenes."""

import argparse
import base64
from pathlib import Path

from experiments.astra_act_ring.scenes import env_for


def record(directory, task, first, count):
    directory.mkdir(parents=True, exist_ok=True)
    env = env_for(task)
    try:
        for seed in range(first, first + count):
            env.reset(seed)
            views = env.spec.episode_goal.jpeg(90)
            for camera in ("left", "right"):
                output = directory / f"{task}-{seed}-{camera}.jpg"
                output.write_bytes(base64.b64decode(views[camera]))
    finally:
        env.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("task", choices=("stack_24", "stack_30"))
    parser.add_argument("first", type=int)
    parser.add_argument("count", type=int)
    record(**vars(parser.parse_args()))
