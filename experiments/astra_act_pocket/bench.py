"""Compare closed-loop camera estimates and supervised pose diagnostics in the practice engine."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from rc_engine.schema import JointDelta

from experiments.astra_act_ring.scenes import env_for

from .controller import PocketController
from .vision import angle_features


def run(a):
    env = env_for(f"pocket_{a.size}")
    model = PocketController(a.weights, a.size)
    try:
        for seed in range(a.first, a.first + a.n):
            obs = env.reset(seed)
            model.reset()
            looks = []
            for step in range(env.spec.episode_length):

                def estimate(obs=obs, looks=looks):
                    goal = env.task.goals[0]
                    pos, rot = env.part_pose(goal.part)
                    edge, unit = angle_features(rot)
                    yaw = np.arctan2(unit[1], unit[0]) / (2 if edge else 6)
                    seat = env.seats[goal.seat]
                    truth = (
                        pos[:2],
                        edge,
                        yaw,
                        np.asarray(seat.xy),
                        seat.flat_normal_yaw,
                    )
                    if a.mode == "oracle":
                        return truth
                    rgb = env._grab(env.data, "wrist", (640, 360))
                    jpeg = cv2.imencode(
                        ".jpg", rgb[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90]
                    )[1]
                    result = model.vision.predict(
                        cv2.imdecode(jpeg, cv2.IMREAD_COLOR), obs.joint_pos
                    )
                    looks.append(
                        {
                            "edge": bool(edge),
                            "edge_pred": bool(result[1]),
                            "pick_mm": float(
                                1000 * np.linalg.norm(result[0] - truth[0])
                            ),
                            "seat_mm": float(
                                1000 * np.linalg.norm(result[3] - truth[3])
                            ),
                            "yaw_deg": float(
                                np.degrees(
                                    ((result[2] - yaw + np.pi / 6) % (np.pi / 3))
                                    - np.pi / 6
                                )
                            ),
                        }
                    )
                    return result

                try:
                    dq, grip = model.action(obs.joint_pos, obs.gripper, estimate)
                except ValueError as exc:
                    model.phase = "done"
                    looks.append({"declined": str(exc)})
                    dq, grip = np.zeros(6), 1.0
                res = env.step(JointDelta(tuple(dq), float(grip)))
                obs = res.obs
                if res.done:
                    break
            print(
                json.dumps(
                    {
                        "seed": seed,
                        "score": res.score,
                        "success": res.success,
                        "stop": env.protective_stop,
                        "steps": step + 1,
                        "phase": model.phase,
                        "last_stage": (
                            model.mover.stages[model.mover.i].name
                            if not model.mover.done
                            else None
                        ),
                        "looks": looks,
                    }
                ),
                flush=True,
            )
    finally:
        env.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("weights", type=Path)
    p.add_argument("mode", choices=["oracle", "camera"])
    p.add_argument("first", type=int)
    p.add_argument("n", type=int)
    p.add_argument("--size", type=int, choices=(24, 30, 36), default=36)
    run(p.parse_args())
