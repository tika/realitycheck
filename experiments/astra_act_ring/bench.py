import argparse
import base64
import json
from pathlib import Path

import numpy as np
from rc_engine.schema import JointDelta, encode_proprio, parse_action

from experiments.astra_act.policy import TrayACTPolicy

from .motion import RingMotion
from .scenes import env_for, frames


def run(args):
    env = env_for(args.task)
    motion = RingMotion()
    if args.mode in ("tray", "routed", "act"):
        from .policy import RoutedACT, RoutedWaypointACT

        tray = {"tray": TrayACTPolicy, "routed": RoutedACT, "act": RoutedWaypointACT}[
            args.mode
        ]()
        tray.load()
    if args.mode == "learned":
        from .fit import Predictor

        model = Predictor(args.weights)
    try:
        for seed in range(args.start, args.start + args.n):
            obs = env.reset(seed)
            start = frames(env) if args.mode != "oracle" else {}
            gt = env.task.goals[0]
            truth = np.r_[env.part_pose(gt.part)[0][:2], env.bolt_points(gt.on)["tip"]]
            if args.mode == "oracle":
                pred = truth
            elif args.mode == "learned":
                pred = model.predict(start, env.spec.sentence())
            if args.mode in ("oracle", "learned"):
                motion.reset(pred[:2], pred[2:])
            todo = []
            for step in range(env.spec.episode_length):
                if args.mode in ("tray", "routed", "act"):
                    if not todo:
                        sentence = (
                            "Place the washer over the shank of the standing bolt."
                            if args.generic
                            else env.spec.sentence()
                        )
                        packet = {
                            "step": step,
                            "instruction": sentence,
                            "proprio": encode_proprio(obs),
                        }
                        if not step:
                            for key, prefix in [("images", ""), ("goal", "goal_")]:
                                packet[key] = {
                                    v: base64.b64encode(start[prefix + v]).decode()
                                    for v in ("left", "right", "wrist")
                                }
                        if step and args.mode in ("routed", "act") and not tray.moving:
                            from rc_engine.schema import _jpeg_b64

                            packet["images"] = {
                                "wrist": _jpeg_b64(
                                    env._grab(env.data, "wrist", (640, 360)), 90
                                )
                            }
                        todo = list(parse_action(tray.act(packet)))
                    a = todo.pop(0)
                else:
                    dq, grip = motion.act(obs.joint_pos)
                    a = JointDelta(tuple(map(float, dq)), grip)
                res = env.step(a)
                obs = res.obs
                if res.done:
                    break
            row = {
                "mode": args.mode,
                "task": args.task,
                "seed": seed,
                "score": float(res.score),
                "success": bool(res.success),
                "steps": step + 1,
                "stop": env.protective_stop,
            }
            if args.mode in ("routed", "act"):
                pred = tray.pred
            if args.mode != "tray":
                row.update(
                    pick_err_mm=float(1000 * np.linalg.norm(pred[:2] - truth[:2])),
                    tip_err_mm=float(1000 * np.linalg.norm(pred[2:4] - truth[2:4])),
                )
            print(json.dumps(row), flush=True)
    finally:
        env.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("oracle", "learned", "tray", "routed", "act"))
    p.add_argument("task")
    p.add_argument("start", type=int)
    p.add_argument("n", type=int)
    p.add_argument("--weights", type=Path)
    p.add_argument("--generic", action="store_true")
    run(p.parse_args())
