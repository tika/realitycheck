"""Packaging shim for Tika's VisionIKPolicyV3 (origin/tikadevin/modal-vla-ik @ 67360b0). No policy logic here.

`modal_rc/` next to this file holds the three modules of his package that the policy imports
(vision_ik_v3, vision_ik_policy, goal_graph), byte for byte; his training and Modal tooling is left out.
Two things make it run inside a judged container, where neither his folder layout nor the simulator source exists:

  1. His modules import each other as the top-level package `modal_rc`: this folder goes on sys.path.
  2. His ArmKinematics asks `rc_engine.embodiment` for the robot model. A judged policy image has no
     rc_engine, so a stand-in module hands him the robot the shared policy already ships
     (policy/rc_v1/assets/robot.xml, the engine's own robot with the meshes removed). Checked against
     the engine's robot_spec() on 200 random poses: site, camera, body positions and the flange
     Jacobian agree to under one micrometre.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ASSETS = _HERE.parent / "rc_v1" / "assets"

if str(_HERE) not in sys.path:
    sys.path.append(str(_HERE))


def _install_robot_model() -> None:
    cell = json.loads((_ASSETS / "cell.json").read_text())

    def robot_spec(**_ignored: object):
        import mujoco
        return mujoco.MjSpec.from_file(str(_ASSETS / "robot.xml"))

    embodiment = types.ModuleType("rc_engine.embodiment")
    embodiment.GRIPPERFRAME = cell["gripperframe"]
    embodiment.WRIST_CAMERA = cell["wrist_camera"]
    embodiment.robot_spec = robot_spec
    package = sys.modules.get("rc_engine") or types.ModuleType("rc_engine")
    package.embodiment = embodiment
    sys.modules.setdefault("rc_engine", package)
    sys.modules["rc_engine.embodiment"] = embodiment


_install_robot_model()

from modal_rc.vision_ik_v3 import VisionIKPolicyV3  # noqa: E402

__all__ = ["VisionIKPolicyV3"]
