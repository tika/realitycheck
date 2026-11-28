"""Write policy_kp/constants.py: every number the submitted policy needs from the contestant pack.

    RC_ENGINE_DIR=<pack>/engine MUJOCO_GL=cgl <pack>/engine/.venv/bin/python experiments/pixel_pick/export_policy_constants.py

The judged image has no pack, so the policy cannot build the arm model from it. This copies the
kinematics as numbers (link offsets and joint axes of the six arm joints, and where the tool
frame, the flange and the finger pads sit on the last link), the gripper's measured finger
tables, the nominal right-camera pose, the fixture drawing's seats and the safety limits. No
model file or mesh is copied. `--check` compares the standalone kinematics with the pack's
model on random joint poses.
"""

from __future__ import annotations

import pprint
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pixel_pick as pp  # noqa: E402

OUT = pp.REPO / "policy_kp" / "constants.py"


def relative(rot_parent: np.ndarray, pos_parent: np.ndarray, rot: np.ndarray, pos: np.ndarray) -> tuple[list, list]:
    return (rot_parent.T @ (pos - pos_parent)).tolist(), (rot_parent.T @ rot).tolist()


def export() -> dict:
    arm = pp.Arm()
    model, data = arm.model, arm.data
    arm.set_joints(np.zeros(6))
    # The chain of bodies from the world to the last arm link, each with at most one of the six arm joints.
    last = model.jnt_bodyid[5]
    path = []
    body = last
    while body != 0:
        path.append(body)
        body = model.body_parentid[body]
    chain = []
    for body in reversed(path):
        quat = model.body_quat[body]
        rot = np.zeros(9)
        pp.mujoco.mju_quat2Mat(rot, quat)
        joints = [j for j in range(model.njnt) if model.jnt_bodyid[j] == body]
        if len(joints) > 1 or any(j > 5 or model.jnt_type[j] != pp.mujoco.mjtJoint.mjJNT_HINGE for j in joints):
            raise SystemExit(f"body {model.body(body).name}: not a single arm hinge")
        if joints and np.linalg.norm(model.jnt_pos[joints[0]]) > 1e-12:
            raise SystemExit("an arm joint is not at its body's origin")
        chain.append({"name": model.body(body).name, "pos": model.body_pos[body].tolist(), "rot": rot.reshape(3, 3).tolist(),
                      "joint": int(joints[0]) if joints else None,
                      "axis": model.jnt_axis[joints[0]].tolist() if joints else None})
    wrist_rot, wrist_pos = data.xmat[last].reshape(3, 3).copy(), data.xpos[last].copy()
    site = relative(wrist_rot, wrist_pos, data.site_xmat[arm.site].reshape(3, 3), data.site_xpos[arm.site])
    flange = relative(wrist_rot, wrist_pos, data.xmat[arm.flange].reshape(3, 3), data.xpos[arm.flange])
    pads = [relative(wrist_rot, wrist_pos, data.geom_xmat[pad].reshape(3, 3), data.geom_xpos[pad]) for pad in arm.pads]
    tray = pp.fx.SEATS["tray"]
    face_point, face_inward, _span = pp.fx.lean_face(pp.fx.FIXTURE_SPEC, pp.fx.NOMINAL_POSE)
    return {
        "chain": chain, "site": site, "flange": flange, "pads": pads,
        "pad_size": model.geom_size[arm.pads[0]].tolist(),
        "box_bodies": [name for name in pp.BOX_BODIES if name != pp.FLANGE],
        "safety_planes": {name: list(plane) for name, plane in pp.SAFETY_PLANES.items()},
        "joint_ranges": {name: [index, list(span)] for name, (index, span) in pp.JOINT_RANGES.items()},
        "home_q": list(pp.tb.HOME_Q), "control_dt": float(pp.tb.CONTROL_DT),
        "reach_openings": arm.reach_openings.tolist(), "reach_offsets": arm.reach_offsets.tolist(),
        "pad_offsets": arm.pad_offsets.tolist(),
        "camera": {"eye": arm.eye.tolist(), "rot": arm.cam_rot.tolist(), "focal": float(arm.focal)},
        "block_top_z": float(pp.fx.BLOCK_TOP_Z),
        "bore_far": list(pp.fx.SEATS["bore_m30"].xy), "bore_near": list(pp.fx.SEATS["bore_m24"].xy),
        "tray": {"xy": list(tray.xy), "half": list(tray.half), "floor_z": float(tray.floor_z), "top_z": float(tray.top_z)},
        "lean_face": {"point": np.asarray(face_point, float).tolist(), "inward": np.asarray(face_inward, float).tolist()},
    }


def check(samples: int = 20) -> None:
    sys.path.insert(0, str(pp.REPO))
    from policy_kp import kinematics  # noqa: PLC0415

    pack, alone = pp.Arm(), kinematics.Arm()
    rng = np.random.default_rng(0)
    worst = {"grip point mm": 0.0, "rotation": 0.0, "flange jacobian": 0.0, "box margin mm": 0.0, "pad half height mm": 0.0}
    for _ in range(samples):
        joints = np.asarray(pp.tb.HOME_Q) + rng.uniform(-1.0, 1.0, 6)
        opening = float(rng.uniform(0.0, 1.0))
        pack.set_joints(joints)
        alone.set_joints(joints)
        worst["grip point mm"] = max(worst["grip point mm"], 1000 * float(np.linalg.norm(pack.grip_point(opening) - alone.grip_point(opening))))
        worst["rotation"] = max(worst["rotation"], float(np.abs(pack.rotation() - alone.rotation()).max()))
        worst["pad half height mm"] = max(worst["pad half height mm"], 1000 * abs(pack.pad_half_height() - alone.pad_half_height()))
        jac = np.zeros((3, pack.model.nv))
        pp.mujoco.mj_jacBody(pack.model, pack.data, jac, None, pack.flange)
        worst["flange jacobian"] = max(worst["flange jacobian"], float(np.abs(jac[:, :6] - alone.flange_jacobian()).max()))
        worst["box margin mm"] = max(worst["box margin mm"], 1000 * abs(pack.box_margin(joints) - alone.box_margin(joints)))
        target, rotation = pack.grip_point(opening) + rng.uniform(-0.05, 0.05, 3), pack.rotation()
        steps = []
        for arm, refused in ((pack, pp.StageFailed), (alone, kinematics.Blocked)):
            try:
                steps.append(arm.step_towards(joints, opening, target, rotation)[0])
            except refused:
                steps.append(None)      # a random pose can sit outside the safety box: both must refuse it
        if (steps[0] is None) != (steps[1] is None):
            raise SystemExit("the two models disagree on whether a step is allowed")
        if steps[0] is not None:
            worst["ik step rad"] = max(worst.get("ik step rad", 0.0), float(np.abs(steps[0] - steps[1]).max()))
    print(f"standalone kinematics against the pack's model on {samples} random poses, largest differences:")
    for name, value in worst.items():
        print(f"  {name}: {value:.2e}")


if __name__ == "__main__":
    if "--check" in sys.argv:
        check()
    else:
        text = ('"""Numbers copied from the contestant pack by experiments/pixel_pick/export_policy_constants.py. Do not edit."""\n\n'
                "K = " + pprint.pformat(export(), width=140, sort_dicts=False) + "\n")
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT} ({len(text)} bytes)")
