"""Isolated policy process. Receives JSON observations and returns action envelopes."""

import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy import CameraPolicy

p = CameraPolicy()
p.load()
print("READY", flush=True)
for line in sys.stdin:
    obs = json.loads(line)
    assert set(obs) == {
        "step",
        "episode_id",
        "schema_version",
        "instruction",
        "task_id",
        "images",
        "goal",
        "proprio",
    }
    assert set(obs["proprio"]) == {
        "joint_pos",
        "joint_vel",
        "gripper",
        "ee_pos",
        "ee_quat",
    }
    msg = {"episode_id": obs["episode_id"], "step": obs["step"], "action": p.act(obs)}
    assert "mujoco" not in sys.modules and not any(
        name.startswith("rc_engine") for name in sys.modules
    )
    print(json.dumps(msg), flush=True)
