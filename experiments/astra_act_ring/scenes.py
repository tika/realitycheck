"""Generate paired teacher labels and legal reset JPEGs for the ring specialist."""

import argparse
import base64
from pathlib import Path

import numpy as np
from rc_engine.schema import _jpeg_b64
from rc_engine.tasks.tabletop import TabletopEnv, load_task_file


def env_for(name):
    folder = Path.home() / ".local/share/realitycheck/synthetic-data/tasks"
    env = TabletopEnv(
        load_task_file(folder / f"{name}.json", default_visibility="hidden")
    )
    env.render = False
    return env


def frames(env):
    result = {}
    goals = env.spec.episode_goal.jpeg(90)
    for cam in ("left", "right", "wrist"):
        for prefix, encoded in (
            ("", _jpeg_b64(env._grab(env.data, cam, (640, 360)), 90)),
            ("goal_", goals[cam]),
        ):
            result[prefix + cam] = np.frombuffer(base64.b64decode(encoded), np.uint8)
    return result


def record(args):
    args.directory.mkdir(parents=True, exist_ok=True)
    env = env_for(args.task)
    try:
        for seed in range(args.start, args.start + args.count):
            out = args.directory / f"{args.task}-{seed}.npz"
            if out.exists():
                continue
            env.reset(seed)
            goal = env.task.goals[0]
            pick = env.part_pose(goal.part)[0]
            tip = env.bolt_points(goal.on)["tip"]
            np.savez(
                out, **frames(env), pick=pick, tip=tip, instruction=env.spec.sentence()
            )
    finally:
        env.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("task")
    p.add_argument("start", type=int)
    p.add_argument("count", type=int)
    record(p.parse_args())
