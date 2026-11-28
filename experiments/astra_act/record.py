"""Record pre-action observations, original teacher commands and terminal scores."""

import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image
from rc_engine.schema import JointDelta
from rc_engine.tasks.tabletop import TabletopEnv

from .teacher import Teacher


def jpeg(frame):
    buf = io.BytesIO()
    Image.fromarray(frame).save(buf, format="JPEG", quality=90)
    return np.frombuffer(buf.getvalue(), dtype=np.uint8)


def scene(env):
    goal = env.spec.episode_goal.frames()
    frames = {}
    for view in ("left", "right"):
        frames[view] = jpeg(env._grab(env.data, view, (640, 360)))
        frames["goal_" + view] = jpeg(goal[view])
    return frames


def state(obs, step):
    return np.asarray(
        [
            *obs.joint_pos,
            *obs.joint_vel,
            obs.gripper,
            *obs.ee_pos,
            *obs.ee_quat,
            step / 160,
        ],
        dtype=np.float32,
    )


def command(row):
    return JointDelta(values=tuple(map(float, row[:6])), gripper=float(row[6]))


def record(env, seed, path):
    obs = env.reset(seed)
    frames = scene(env)
    instruction = env.spec.sentence()
    teacher = Teacher(env)
    states, actions = [], []
    for step in range(env.spec.episode_length):
        states.append(state(obs, step))
        dq, grip = teacher.act()
        actions.append([*dq, grip])
        result = env.step(command(actions[-1]))
        if result.done:
            break
        obs = result.obs
    meta = {
        "seed": seed,
        "success": bool(result.success),
        "score": float(result.score),
        "stop": env.protective_stop,
        "steps": step + 1,
        "instruction": instruction,
    }
    np.savez_compressed(
        path.with_suffix(".tmp.npz"),
        **frames,
        states=states,
        actions=np.array(actions, dtype=np.float32),
        meta=json.dumps(meta),
    )
    path.with_suffix(".tmp.npz").replace(path)
    print(json.dumps(meta), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("start", type=int)
    parser.add_argument("number", type=int)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    env = TabletopEnv("bolt_to_tray")
    env.render = False
    try:
        for seed in range(args.start, args.start + args.number):
            path = args.directory / f"{seed}.npz"
            if not path.exists():
                record(env, seed, path)
    finally:
        env.close()
