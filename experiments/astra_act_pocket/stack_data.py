"""Record a wrist images and training labels for washer and bore localization."""

import argparse
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image

from experiments.astra_act_ring.scenes import env_for
from experiments.astra_act_ring.survey import Survey


def record(directory, task, first, count):
    env = env_for(task)
    survey = Survey()
    directory.mkdir(exist_ok=True, parents=True)
    try:
        for seed in range(first, first + count):
            env.reset(seed)
            g = env.task.goals[0]
            pos, rot = env.part_pose(g.part)
            bolt = env.bolt_points(env.task.goals[1].part)
            seat = env.seats[g.seat]
            targets = [
                np.r_[env.seats[n].xy, env.seats[n].top_z]
                for n in ("bore_m24", "bore_m30")
            ]
            q = survey.pose + np.random.default_rng(seed).uniform(-0.006, 0.006, 6)
            scratch = mujoco.MjData(env.model)
            scratch.mocap_pos[:] = env.data.mocap_pos
            scratch.mocap_quat[:] = env.data.mocap_quat
            scratch.qpos[:] = env.data.qpos
            scratch.qpos[:6] = q
            mujoco.mj_forward(env.model, scratch)
            image = env._grab(scratch, "wrist", (640, 360))
            file = directory / f"{task}-{seed}"
            Image.fromarray(image).save(file.with_suffix(".jpg"), quality=90)
            np.savez(
                file.with_suffix(".npz"),
                q=q,
                pos=pos,
                bolt_head=bolt["head"],
                bolt_tip=bolt["tip"],
                rot=rot,
                seat=targets,
                seat_yaw=seat.flat_normal_yaw,
                px=np.array([survey.pixel(q, p) for p in (pos, *targets)]),
            )
    finally:
        env.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("task", choices=("stack_24", "stack_30"))
    p.add_argument("first", type=int)
    p.add_argument("count", type=int)
    record(**vars(p.parse_args()))
