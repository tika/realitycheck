"""Fixture placements as stage plans: a nut into its matching hex pocket, a lying bolt into its matching hole.

Ported from Tika's privileged expert (experiments/es/fixture_expert.py) to camera-only inputs: the part's
pose comes from perception once, and after the grasp the part is assumed rigid in the hand (an ablation of
that expert kept 26/30 with this assumption and up to ~2 mm of perception error, natalie/perception).
The bolt plan is a fallback until keanucodex's camera-only insertion recipe plugs in.
"""
from __future__ import annotations

import math

import numpy as np

from .geometry import CELL, NOMINAL, fixture_to_world, keypoint_local3
from .strategy import HOVER_Z, TABLE_CLEARANCE, Stage, at, tool_rotation

UP = np.array([0.0, 0.0, 1.0])
NUT_ABOVE = 0.004          # nut bottom this far above the pocket floor when let go
BOLT_TURN_Z = 0.28         # grip point height while turning a bolt head-up (its 5 cm shank hangs below)
BOLT_RELEASE_DEPTH = 0.015  # tip this far below the bore mouth when let go (keanucodex's recipe)
BOLT_PINCH_FROM_ORIGIN = 0.007  # metres toward the head from the bolt's origin (~ its centre of mass)


def seat_for(part_id: str) -> str | None:
    """The matching seat of a kit part: its bore for a bolt, its hex pocket for a nut."""
    if part_id.startswith("bolt_m"):
        return "bore_m" + part_id.split("_m")[1].split("x")[0]
    if part_id.startswith("nut_m") and part_id in ("nut_m24", "nut_m30", "nut_m36"):
        return "hex_m" + part_id.split("_m")[1]
    return None


def seat_world(name: str, fixture) -> np.ndarray:
    return fixture_to_world(keypoint_local3(name), *fixture)


def _unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) + 1e-12)


def _rot90(v):
    return np.array([-v[1], v[0]])


# ---------------------------------------------------------------- nut
def nut_grasp_axis(part) -> np.ndarray:
    """Axis to pass to pick_stages so the fingers close across two flats (closing = a flat normal)."""
    if part.flat_yaw is None:
        return np.asarray(part.axis_xy, float)
    n = np.array([math.cos(part.flat_yaw), math.sin(part.flat_yaw)])
    return _rot90(n)  # tool_rotation closes across its axis argument, i.e. along the normal


def nut_place_stages(kin, q, part, grasp_rot, grasp_point, fixture) -> list[Stage]:
    seat_name = seat_for(part.part_id)
    seat = CELL["seats_nominal_world"][seat_name]
    p = CELL["parts"][part.part_id]
    pocket = seat_world(seat_name, fixture)
    centre_at_grasp = np.r_[part.xy, 0.5 * p["thickness"]]
    c_tool = grasp_rot.T @ (centre_at_grasp - grasp_point)
    # Pocket flat normals every 60 deg, turned with the fixture; pick the one nearest the current closing.
    normal = seat["flat_normal_yaw"] + (fixture[2] - NOMINAL["yaw"])
    cur = math.atan2(grasp_rot[1, 1], grasp_rot[0, 1])
    k = round((cur - normal) / (math.pi / 3))
    yaw = normal + k * math.pi / 3
    closing = np.array([math.cos(yaw), math.sin(yaw)])
    rot = tool_rotation(_rot90(closing), grasp_rot)
    target_centre = np.r_[pocket[:2], seat["floor_z"] + 0.5 * p["thickness"] + NUT_ABOVE]
    gp = target_centre - rot @ c_tool
    hover = np.r_[gp[:2], max(HOVER_Z + 0.04, gp[2] + 0.08)]
    return [Stage("carry", hover, rot, 0.0, 240, "reached"),
            Stage("lower", gp, rot, 0.0, 110, "reached"),
            Stage("release", gp, rot, 1.0, 80, "still"),
            Stage("retreat", hover, rot, 1.0, 80, "count")]


# ---------------------------------------------------------------- bolt (fallback insertion)
def bolt_pinch(part) -> np.ndarray:
    com_x = CELL["parts"][part.part_id]["com"][0]
    origin = np.asarray(part.xy) - com_x * np.asarray(part.axis_xy)
    return origin + BOLT_PINCH_FROM_ORIGIN * np.asarray(part.axis_xy)


def bolt_insert_stages(kin, q, part, grasp_rot, grasp_point, fixture) -> list[Stage]:
    """Lying bolt already pinched across its shank: turn it head-up over its bore, lower the tip in, let go."""
    p = CELL["parts"][part.part_id]
    seat_name = seat_for(part.part_id)
    hole = seat_world(seat_name, fixture)
    axis = np.r_[_unit(part.axis_xy), 0.0]            # tip -> head, world
    com_x = p["com"][0]
    origin = np.r_[np.asarray(part.xy) - com_x * axis[:2], 0.5 * p["diameter"]]
    tip = origin + p["tip_x"] * axis
    t_tool = grasp_rot.T @ (tip - grasp_point)
    a_tool = grasp_rot.T @ axis
    e_y = np.array([0.0, 1.0, 0.0])                    # finger-closing axis of the tool frame
    a_h = _unit(a_tool - a_tool[1] * e_y)
    radial = _unit(np.r_[hole[:2], 0.0] * [1, 1, 0])   # robot base at the world xy origin
    y_new = _unit(np.cross(radial, UP))
    rot = np.column_stack([UP, y_new, np.cross(UP, y_new)]) @ np.column_stack([a_h, e_y, np.cross(a_h, e_y)]).T
    # The tool must point outward, away from the robot base: then the wrist (about 0.35 m behind the
    # grasp with the tool level) stays on the robot's side, inside the safety box. Turning 180 deg about
    # vertical keeps the bolt head-up and flips that direction.
    if rot[:, 2] @ radial < 0:
        rz = np.array([[-1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0]])
        rot = rz @ rot

    def gp_for_tip(dz):
        return np.r_[hole[:2], hole[2] + dz] - rot @ t_tool

    above = np.r_[hole[:2] - 0.10 * radial[:2], BOLT_TURN_Z]
    final = gp_for_tip(-BOLT_RELEASE_DEPTH)
    return [Stage("turn", above, rot, 0.0, 240, "reached"),
            Stage("over", gp_for_tip(0.06), rot, 0.0, 160, "reached"),
            Stage("align", gp_for_tip(0.015), rot, 0.0, 120, "reached"),
            Stage("lower", final, rot, 0.0, 110, "reached"),
            Stage("release", final, rot, 1.0, 80, "still"),
            Stage("retreat", final + np.r_[0.0, 0.0, 0.12], rot, 1.0, 80, "count")]
