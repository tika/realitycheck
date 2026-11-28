"""Estimate the lowering speed from two M24 Neon episodes with public proprioception."""

import argparse
from pathlib import Path

import numpy as np
from policy.rc_v1.kinematics import Kinematics


def median_lower_speed(episode: Path, kin: Kinematics) -> float:
    with np.load(episode, allow_pickle=False) as data:
        states = data["states"]
        gripper_targets = data["actions"][:, 6]
    edges = np.flatnonzero(np.diff(gripper_targets > 0.5)) + 1
    close, release = edges[:2]
    if gripper_targets[close] > 0.5 or gripper_targets[release] <= 0.5:
        raise ValueError(f"Expected a close followed by a release in {episode}")

    heights = []
    for state in states[close + 25 : release + 1]:
        kin.set_joints(state[:6])
        heights.append(kin.grip_point(float(state[12]))[2])
    heights = np.asarray(heights)
    speed = -20.0 * np.diff(heights)
    near_pocket = (heights[1:] > 0.145) & (heights[1:] < 0.18)
    descent = speed[near_pocket & (speed > 0.005)]
    if not descent.size:
        raise ValueError(f"No downward motion near the pocket in {episode}")
    return float(np.median(descent))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episodes", type=Path, nargs="+")
    args = parser.parse_args()
    kinematics = Kinematics()
    medians = [median_lower_speed(path, kinematics) for path in args.episodes]
    for path, speed in zip(args.episodes, medians):
        print(f"{path.name}  {speed:.5f} m/s")
    # The tested cap was derived from per-demonstration values recorded to four decimals.
    print(f"Control speed  {np.mean(np.round(medians, 4)):.5f} m/s")
