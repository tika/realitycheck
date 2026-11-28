"""Write policy/rc_v1/assets/sim_assets.json: the few numbers sim_check.py needs to match the engine's physics.

* gripper: convex-hull vertices (body frame, metres) of the Robotiq 2F-140 link meshes the engine collides with
  (BSD licence, ROS-Industrial: assets/LICENSE-2F140). MuJoCo collides a mesh as its convex hull, so the hull is
  the whole collision shape.
* parts: volume, centre of mass and inertia per unit density of each fastener, and the nut collision hulls, from
  the engine's converted SimReady Hardware kit ("SimReady Hardware" by projectsim, CC BY 4.0,
  https://huggingface.co/datasets/projectsim/simready-hardware; converted by the Reality Check team).

Run from the repo root with the engine source at RC_ENGINE_SRC (default: the practice pack):
  ~/Desktop/hackathons/rc-venv/bin/python tools/export_sim_assets.py
"""
from __future__ import annotations

import json
import os
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

REPO = Path(__file__).resolve().parents[1]
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
ASSETS = ENGINE / "rc_engine" / "assets"
GRIPPER = {"base_mount": "base_mount", "base": "base", "right_driver": "driver", "left_driver": "driver",
           "right_coupler": "coupler", "left_coupler": "coupler", "right_spring_link": "spring_link",
           "left_spring_link": "spring_link", "right_follower": "follower", "left_follower": "follower"}


def stl_vertices(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    n = struct.unpack("<I", raw[80:84])[0]
    tri = np.frombuffer(raw[84:84 + 50 * n], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", 9), ("a", "<u2")]))
    return np.unique(tri["v"].reshape(-1, 3).astype(float), axis=0)


def obj_vertices(path: Path) -> np.ndarray:
    return np.array([[float(t) for t in line.split()[1:4]] for line in path.read_text().splitlines() if line.startswith("v ")])


def hull(points: np.ndarray, decimals: int = 6) -> list:
    h = ConvexHull(points)
    return np.round(points[h.vertices], decimals).tolist()


def main() -> None:
    meshes = {name: hull(stl_vertices(ASSETS / "robotiq_2f140" / "assets" / f"{name}.stl") * 0.001)
              for name in set(GRIPPER.values())}
    manifest = json.loads((ASSETS / "fasteners" / "manifest.json").read_text())
    parts = {}
    for p in manifest["parts"]:
        pid = Path(p["file"]).stem
        entry = {k: p[k] for k in ("volume_m3", "com", "inertia_per_density", "colliders") if k in p}
        if "collision_mesh" in p:
            entry["hull"] = hull(obj_vertices(ASSETS / "fasteners" / p["collision_mesh"]))
        parts[pid] = entry
    out = {
        "note": "sim_check.py physics data. Gripper hulls: Robotiq 2F-140 meshes, BSD (assets/LICENSE-2F140). "
                "Parts: 'SimReady Hardware' by projectsim (https://huggingface.co/datasets/projectsim/simready-hardware), "
                "CC BY 4.0, as converted by the Reality Check team; mass = volume x 680 kg/m3 (printed PLA).",
        "gripper_meshes": meshes, "gripper_bodies": GRIPPER, "parts": parts,
    }
    dst = REPO / "policy" / "rc_v1" / "assets" / "sim_assets.json"
    dst.write_text(json.dumps(out, separators=(",", ":")))
    print(dst, dst.stat().st_size, "bytes", {k: len(v) for k, v in meshes.items()}, list(parts))


if __name__ == "__main__":
    main()
