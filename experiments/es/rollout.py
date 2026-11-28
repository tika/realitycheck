"""Run the scripted controller headless in the engine and return points per seed."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("MUJOCO_GL", "osmesa")
ENGINE = os.environ.get("RC_ENGINE_DIR") or os.environ.get("RC_ENGINE_SRC") or os.path.expanduser("~/repos/reality-check-practice/engine")
sys.path.insert(0, ENGINE)

import numpy as np  # noqa: E402
from rc_engine.schema import JointDelta  # noqa: E402
from rc_engine.tasks.tabletop import TabletopEnv  # noqa: E402

from controller import INIT, ScriptedController  # noqa: E402

_ENVS: dict[str, TabletopEnv] = {}


def get_env(task: str) -> TabletopEnv:
    if task not in _ENVS:
        env = TabletopEnv(task)
        env.render = False  # no images needed: the controller reads sim state
        _ENVS[task] = env
    return _ENVS[task]


def episode(theta, seed: int, task: str = "bolt_to_tray", max_steps: int = 1200) -> dict:
    if task != "bolt_to_tray":
        raise ValueError(f"ScriptedController only solves bolt_to_tray, not {task}; use fixture_expert for the fixture task")
    env = get_env(task)
    env.reset(seed)
    ctl = ScriptedController(env, theta)
    r = None
    for _ in range(max_steps):
        dq, grip = ctl.act()
        r = env.step(JointDelta(values=tuple(float(v) for v in dq), gripper=float(grip)))
        if r.done:
            break
    return {"seed": seed, "score": float(r.score), "success": bool(r.success), "steps": env.step_count,
            "phase": ctl.phase, "shape": ctl.shape}


if __name__ == "__main__":
    import time
    seeds = range(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
    t = time.time()
    for s in seeds:
        print(episode(INIT, s), flush=True)
    print(f"{time.time() - t:.1f}s")
