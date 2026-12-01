"""Replay the saved joint commands in a fresh instance of the public task."""
import argparse
import json
from pathlib import Path

import numpy as np

from observe import TabletopEnv
from rc_engine.schema import JointDelta


def verify(folder):
    expected = json.loads((folder / "result.json").read_text())
    env = TabletopEnv(expected["task"])
    env.render = False
    env.reset(expected["seed"])
    try:
        with np.load(folder / "trajectory.npz") as trace:
            poses, actions = trace["qpos"], trace["actions"]
            assert len(poses) == 1 + len(actions) == 1 + expected["steps"]
            np.testing.assert_array_equal(poses[0], env.data.qpos)
            for step, action in enumerate(actions, start=1):
                res = env.step(JointDelta(values=tuple(action[:6]), gripper=float(action[6])))
                np.testing.assert_array_equal(env.data.qpos, poses[step])
                assert bool(res.done) == (step == len(actions))
        assert bool(res.success) == expected["success"]
        assert float(res.score) == expected["score"]
        ev = env.evaluate()
        assert {g.goal.part:bool(g.met) for g in ev.goals} == {k:v["met"] for k,v in expected["goals"].items()}
        print(f"{folder.parent.name}/{folder.name}: {len(actions)} actions, score {res.score:.3f}, verified", flush=True)
    finally:
        env.close()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", type=Path, nargs="+")
    for path in parser.parse_args().folders:
        verify(path)
