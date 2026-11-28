"""Collect teacher corrections after short bursts of ACT control in training scenes."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from rc_engine.tasks.tabletop import TabletopEnv

from .record import command, scene, state
from .student import Student
from .teacher import Teacher


def collect(args):
    torch.set_num_threads(1)
    policy = Student(args.checkpoint, stride=8, cap=0.044, gain=1.0, guard=False)
    args.directory.mkdir(parents=True, exist_ok=True)
    env = TabletopEnv("bolt_to_tray")
    env.render = False
    try:
        for seed in range(args.start, args.start + args.number):
            path = args.directory / f"{seed}.npz"
            if path.exists():
                continue
            obs = env.reset(seed)
            frames = scene(env)
            instruction = env.spec.sentence()
            policy.reset(frames, instruction)
            teacher = Teacher(env)
            rng = np.random.default_rng(seed)
            cuts = [
                (rng.integers(4, 38), rng.integers(8, 22)),
                (rng.integers(53, 100), rng.integers(10, 26)),
            ]
            states, actions, expert = [], [], []
            for step in range(350):
                s = state(obs, step)
                dq, grip = teacher.act()
                use_teacher = not any(t <= step < t + n for t, n in cuts)
                if use_teacher:
                    action = np.r_[dq, grip]
                    policy.commanded += dq
                    policy.queue.clear()
                else:
                    action = policy.act(s)
                states.append(s)
                actions.append(action)
                expert.append(use_teacher)
                result = env.step(command(action))
                obs = result.obs
                if result.done:
                    break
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
                actions=np.array(actions, np.float32),
                expert=expert,
                meta=json.dumps(meta),
            )
            path.with_suffix(".tmp.npz").replace(path)
            print(json.dumps(meta), flush=True)
    finally:
        env.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("checkpoint", type=Path)
    p.add_argument("directory", type=Path)
    p.add_argument("start", type=int)
    p.add_argument("number", type=int)
    collect(p.parse_args())
