"""Sweep one FixtureExpert parameter on leaning-bolt seeds; success = the engine's own goal check for the bolt."""
import sys
from multiprocessing import Pool

import numpy as np

import fixture_expert as fe
import rollout
from rc_engine.schema import JointDelta

SEEDS = [1, 3, 6, 13, 15, 8]


def run(args):
    name, val, seed = args
    th = np.array(fe.INIT, dtype=float)
    th[list(fe.PARAMS).index(name)] = val
    env = rollout.get_env("bolt_and_nut_to_fixture")
    env.reset(seed)
    x = fe.FixtureExpert(env, th)
    for _ in range(1200):
        dq, g = x.act()
        r = env.step(JointDelta(values=tuple(float(v) for v in dq), gripper=float(g)))
        if r.done or x.stage.startswith(("nut", "done", "aborted")):
            break
    for _ in range(20):  # let the released bolt settle before the engine checks it
        env.step(JointDelta(values=(0.0,) * 6, gripper=1.0))
    return val, seed, env.evaluate().goals[0].met


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "lean_along"
    vals = [float(v) for v in sys.argv[2:]] or [-0.015, 0.012, 0.022]
    with Pool(8) as pool:
        res = pool.map(run, [(name, v, s) for v in vals for s in SEEDS])
    for v in vals:
        print(name, v, [(s, ok) for vv, s, ok in res if vv == v])
