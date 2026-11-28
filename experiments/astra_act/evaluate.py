"""Compare the frozen ACT policy and its teacher on identical held-out starts."""

import argparse
import base64
import json
import os
from pathlib import Path

import numpy as np
import torch
from rc_engine.schema import _jpeg_b64, encode_proprio, parse_action
from rc_engine.tasks.tabletop import TabletopEnv

from .model import CHUNK
from .policy import TrayACTPolicy
from .student import Student


def evaluate(args):
    torch.set_num_threads(1)
    policy = Student(args.checkpoint, args.stride, args.cap, args.gain)
    wrapper = TrayACTPolicy()
    wrapper.student = policy
    env = TabletopEnv("bolt_to_tray")
    env.render = False
    rows = []
    try:
        for f in sorted(args.split.glob("[0-9]*.npz"))[: args.limit]:
            with np.load(f) as z:
                teacher = json.loads(str(z["meta"]))
                states, actions = z["states"], z["actions"]
            obs = env.reset(teacher["seed"])
            images = {
                view: _jpeg_b64(env._grab(env.data, view, (640, 360)), 90)
                for view in ("left", "right")
            }
            goals = env.spec.episode_goal.jpeg(90)
            frames = {
                prefix + view: np.frombuffer(base64.b64decode(source[view]), np.uint8)
                for prefix, source in (("", images), ("goal_", goals))
                for view in images
            }
            policy.reset(frames, env.spec.sentence())
            positions = np.cumsum(actions[:, :6], axis=0)
            errors, delta_errors, grip_errors = [], [], []
            for start in range(0, len(states), CHUNK):
                p = policy.predict(
                    states[start],
                    positions[start - 1] if start else np.zeros(6, np.float32),
                )
                target = positions[start : start + CHUNK]
                p = p[: len(target)]
                pred_delta = np.diff(
                    p[:, :6],
                    axis=0,
                    prepend=positions[start - 1 : start] if start else np.zeros((1, 6)),
                )
                errors.extend(abs(p[:, :6] - target).mean(1))
                delta_errors.extend(
                    abs(pred_delta - actions[start : start + CHUNK, :6]).mean(1)
                )
                grip_errors.extend(p[:, 6] != actions[start : start + CHUNK, 6])
            executed = []
            pending = []
            for step in range(env.spec.episode_length):
                if not pending:
                    msg = {
                        "step": step,
                        "instruction": env.spec.sentence(),
                        "proprio": encode_proprio(obs),
                    }
                    if step == 0:
                        msg["images"] = images
                        msg["goal"] = goals
                    pending = list(parse_action(wrapper.act(msg)))
                action = pending.pop(0)
                executed.append([*action.values, action.gripper])
                result = env.step(action)
                obs = result.obs
                if result.done:
                    break
            row = {
                "seed": teacher["seed"],
                "instruction": teacher["instruction"],
                "teacher_success": teacher["success"],
                "teacher_score": teacher["score"],
                "teacher_steps": teacher["steps"],
                "teacher_stop": teacher["stop"],
                "student_success": bool(result.success),
                "student_score": float(result.score),
                "student_steps": step + 1,
                "student_stop": env.protective_stop,
                "joint_target_mae": float(np.mean(errors)),
                "raw_chunk_delta_mae": float(np.mean(delta_errors)),
                "idle_delta_mae": float(np.abs(actions[:, :6]).mean()),
                "grip_agreement": 1 - float(np.mean(grip_errors)),
            }
            if args.actions:
                args.actions.mkdir(exist_ok=True, parents=True)
                np.save(args.actions / f"{teacher['seed']}.npy", np.array(executed))
            rows.append(row)
            print(json.dumps(row), flush=True)
    finally:
        env.close()
    summary = {
        "episodes": len(rows),
        "checkpoint": args.checkpoint.name,
        "stride": args.stride,
        "cap": args.cap,
        "gain": args.gain,
        "force_mode": os.getenv("RC_SAFETY_STOP", "measure"),
    }
    for k in (
        "teacher_success",
        "student_success",
        "teacher_score",
        "student_score",
        "joint_target_mae",
        "raw_chunk_delta_mae",
        "idle_delta_mae",
        "grip_agreement",
    ):
        summary[k] = float(np.mean([r[k] for r in rows]))
    summary["student_stops"] = sum(r["student_stop"] is not None for r in rows)
    args.output.write_text(
        json.dumps({"summary": summary, "episodes": rows}, indent=2) + "\n"
    )
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("checkpoint", type=Path)
    p.add_argument("split", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--stride", type=int, default=4)
    p.add_argument("--gain", type=float, default=0.6)
    p.add_argument("--cap", type=float, default=0.024)
    p.add_argument("--actions", type=Path)
    evaluate(p.parse_args())
