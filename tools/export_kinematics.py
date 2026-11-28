"""Export what the policy needs from the organisers' engine as plain data (run once, engine venv).

Writes into policy/rc_v1/assets/:
  robot.xml   the engine's own robot (robot_spec(): UR12e + bracket + Robotiq 2F-140 + wrist camera +
              gripperframe), with every mesh geom and mesh asset removed so the file is self-contained.
              Kinematics, sites, the wrist camera, the gripper linkage and its pads are kept.
  cell.json   nominal side-camera poses (world), BASE_Z, HOME_Q, fixture nominal pose, the fixture
              drawing's seat positions (nominal-pose world xy) and heights, part dimensions.
  LICENSE-UR12e (BSD-3-Clause), LICENSE-2F140 (BSD-2-Clause): the model's upstream licences.

A judged policy cannot import rc_engine (not in the image), hence this export.

Usage:
  cd <pack>/engine && MUJOCO_GL=cgl .venv/bin/python <repo>/tools/export_kinematics.py <repo>/policy/rc_v1/assets
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import mujoco

from rc_engine import cell
from rc_engine import embodiment as emb
from rc_engine.tasks import fixture as fx
from rc_engine.tasks.tabletop import KIT, TabletopEnv


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    spec = emb.robot_spec()
    full = spec.compile()
    # Freeze every body's compiled inertia so removing the mesh geoms does not leave massless links.
    for b in spec.bodies:
        if not b.name or b.name == "world":
            continue
        i = mujoco.mj_name2id(full, mujoco.mjtObj.mjOBJ_BODY, b.name)
        if i <= 0:
            continue
        b.explicitinertial = True
        b.mass = float(max(full.body_mass[i], 1e-4))
        b.inertia = [float(max(v, 1e-8)) for v in full.body_inertia[i]]
        b.ipos = [float(v) for v in full.body_ipos[i]]
        b.iquat = [float(v) for v in full.body_iquat[i]]
    for g in list(spec.geoms):
        if g.type == mujoco.mjtGeom.mjGEOM_MESH:
            spec.delete(g)
    for m in list(spec.meshes):
        spec.delete(m)
    model = spec.compile()
    (out / "robot.xml").write_text(spec.to_xml())
    check = mujoco.MjModel.from_xml_path(str(out / "robot.xml"))
    assert check.nq == model.nq and check.ncam == 1, "exported robot does not round-trip"

    seats = {}
    for name, st in fx.SEATS.items():
        seats[name] = {k: (list(v) if isinstance(v, tuple) else v) for k, v in vars(st).items()
                       if isinstance(v, (int, float, str, tuple)) and not k.startswith("_")}
    parts = {}
    for p in KIT.values():  # the whole parts package (engine assets/fasteners/manifest.json)
        parts.setdefault(p.part_id, {k: getattr(p, k) for k in ("shape", "diameter", "length", "head_height",
                                                               "across_flats", "thickness", "hole", "outer_diameter")}
                         | {"com": list(p.com), "head_local_x": getattr(p, "head_local_x", None),
                            "tip_x": getattr(p, "tip_x", None)})
    env = TabletopEnv("bolt_to_tray")
    gripper = {k: float(getattr(env, k)) for k in ("grip_open_q", "grip_closed_q", "grip_open_ctrl", "grip_closed_ctrl")}
    gripper.update(actuator=int(env.grip_act), qadr=int(env.grip_qadr))
    doc = {
        "gripper": gripper,
        "arm_ctrl_range": env.ctrl_range[:6].tolist(),
        "source": "organisers' engine (contestant pack), exported by tools/export_kinematics.py",
        "base_z": float(cell.BASE_Z),
        "home_q": list(emb.HOME_Q),
        "gripperframe": emb.GRIPPERFRAME,
        "wrist_camera": emb.WRIST_CAMERA,
        "side_cameras": {k: {"pos": list(map(float, v[0])), "xyaxes": list(map(float, v[1])), "fovy": float(v[2])}
                         for k, v in cell.side_cameras().items()},
        "image_size": [640, 360],
        "fixture_nominal": {"x": fx.NOMINAL_POSE.x, "y": fx.NOMINAL_POSE.y, "yaw": fx.NOMINAL_POSE.yaw},
        "block_top_z": float(fx.BLOCK_TOP_Z),
        "half_footprint": [float(v) for v in fx.HALF_FOOTPRINT],
        "seats_nominal_world": seats,
        "parts": parts,
    }
    (out / "cell.json").write_text(json.dumps(doc, indent=1, default=float))
    assets = Path(emb.__file__).resolve().parent / "assets"
    shutil.copy(assets / "ur12e" / "LICENSE", out / "LICENSE-UR12e")
    shutil.copy(assets / "robotiq_2f140" / "LICENSE", out / "LICENSE-2F140")
    print(f"robot.xml: nq={check.nq} nbody={check.nbody} ngeom={check.ngeom}; cell.json: "
          f"{len(seats)} seats, {len(parts)} part types -> {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
