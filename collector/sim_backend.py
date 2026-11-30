"""Pluggable 3-camera simulation backend for Reality Check teleoperation.

Provides:
- `BaseSimSession`: interface matching `rc_sdk.contract` (schema_version 3:
  640x360 wrist/left/right JPEGs, 3 goal JPEGs, 6-joint proprio, joint_delta + gripper).
- `MockRealityCheckSession`: fast pure-Python + PIL 3-camera UR12e + Robotiq 2F-140
  tabletop simulator with cyan Reality Check fixture, bolts/nuts, grasp/release physics,
  and automatic task completion detection. Works out-of-the-box with zero extra deps.
- `RcEngineSession`: pluggable adapter for the official hackathon `rc_engine`
  (auto-detected via `RC_ENGINE_DIR` or `<repo>/pack/engine`).
"""

from __future__ import annotations

import base64
import copy
import io
import json
import math
import os
import random
import sys
import threading
import urllib.request
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from collector.tasks import get_task_by_id

SCHEMA_VERSION = 3
MAX_JOINT_DELTA = 0.05
HOME_Q = (-2.932028, -1.278959, -2.076159, -1.365526, 1.570474, 0.615173307)
IMG_W, IMG_H = 640, 360

# Fixture seats in table frame (meters)
FIXTURE_SEATS: dict[str, dict[str, Any]] = {
    "tray": {"pos": [0.10, 0.0, 0.015], "radius": 0.055, "label": "Tray"},
    "hole_m16": {"pos": [-0.05, -0.045, 0.075], "radius": 0.025, "label": "M16 Hole"},
    "hole_m24": {"pos": [-0.05, 0.00, 0.075], "radius": 0.028, "label": "M24 Hole"},
    "hole_m30": {"pos": [-0.05, 0.045, 0.075], "radius": 0.032, "label": "M30 Hole"},
    "hex_m24": {"pos": [0.015, -0.045, 0.075], "radius": 0.028, "label": "M24 Hex"},
    "hex_m30": {"pos": [0.015, 0.00, 0.075], "radius": 0.032, "label": "M30 Hex"},
    "hex_m36": {"pos": [0.015, 0.045, 0.075], "radius": 0.035, "label": "M36 Hex"},
}

PART_DIMENSIONS: dict[str, tuple[float, float]] = {
    "M16": (0.012, 0.045),
    "M24": (0.016, 0.060),
    "M30": (0.020, 0.075),
    "M36": (0.024, 0.035),
}


def _vec_sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _vec_cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _vec_dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vec_norm(a: tuple[float, float, float]) -> tuple[float, float, float]:
    n = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]) or 1e-9
    return (a[0] / n, a[1] / n, a[2] / n)


class _Camera:
    """Simple pinhole 3D->2D camera for fast PIL rendering."""

    def __init__(
        self,
        eye: tuple[float, float, float],
        target: tuple[float, float, float],
        up: tuple[float, float, float] = (0.0, 0.0, 1.0),
        fov_deg: float = 52.0,
        width: int = IMG_W,
        height: int = IMG_H,
    ) -> None:
        self.eye = eye
        self.fwd = _vec_norm(_vec_sub(target, eye))
        self.right = _vec_norm(_vec_cross(self.fwd, up))
        self.up = _vec_cross(self.right, self.fwd)
        self.width = width
        self.height = height
        self.f = (height / 2.0) / math.tan(math.radians(fov_deg) / 2.0)

    def project(self, pt: tuple[float, float, float]) -> tuple[float, float, float] | None:
        rel = _vec_sub(pt, self.eye)
        z = _vec_dot(rel, self.fwd)
        if z <= 0.02:
            return None
        x = _vec_dot(rel, self.right)
        y = _vec_dot(rel, self.up)
        u = (self.width / 2.0) + (x / z) * self.f
        v = (self.height / 2.0) - (y / z) * self.f
        return (u, v, z)


def _encode_jpeg_b64(img: Image.Image, quality: int = 60) -> str:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _yaw_to_downward_quat_wxyz(yaw: float) -> list[float]:
    """Unit quaternion (w, x, y, z) for downward-pointing gripper rotated by yaw."""
    # 180 deg around X (pointing down) followed by yaw around Z
    half = yaw * 0.5
    q = [0.0, math.cos(half), math.sin(half), 0.0]
    norm = math.hypot(*q) or 1.0
    return [c / norm for c in q]


class BaseSimSession(ABC):
    backend_name: str = "base"
    backend_label: str = "Base Simulator"

    @abstractmethod
    def reset(self, task_id: str, seed: int | None = None) -> dict[str, Any]:
        """Reset episode and return initial state payload containing `observation` and `status`."""

    @abstractmethod
    def step_cartesian(
        self,
        *,
        dx: float = 0.0,
        dy: float = 0.0,
        dz: float = 0.0,
        dyaw: float = 0.0,
        gripper: float | None = None,
    ) -> dict[str, Any]:
        """Apply a teleop Cartesian delta, clamp to MAX_JOINT_DELTA, and return updated state + action."""

    @abstractmethod
    def step_joint_delta(self, values: list[float], gripper: float) -> dict[str, Any]:
        """Apply a direct Reality Check action and return updated state + action."""

    @abstractmethod
    def get_snapshot(self) -> dict[str, Any]:
        """Return current observation, action, and status without stepping."""

    def close(self) -> None:
        """Release any backend resources (e.g., an exclusive engine slot)."""


class MockRealityCheckSession(BaseSimSession):
    """Lightweight 3-camera UR12e + Robotiq 2F-140 tabletop simulator."""

    backend_name = "mock_ur12e"
    backend_label = "Mock 3-Cam UR12e Prototype (NOT judged kinematics — set RC_ENGINE_URL for MuJoCo rc_engine)"

    # Workspace bounds for end-effector (meters)
    EE_MIN = (-0.28, -0.22, 0.02)
    EE_MAX = (0.28, 0.22, 0.28)
    HOME_EE = (0.0, -0.14, 0.21)

    def __init__(self) -> None:
        self.episode_id: str = ""
        self.task: dict[str, Any] = get_task_by_id("mock_bolt_to_tray")
        self.step_idx: int = 0
        self.seed: int = 0
        self.ee_pos: list[float] = list(self.HOME_EE)
        self.ee_yaw: float = 0.0
        self.gripper: float = 1.0  # 0 = closed, 1 = open (matches rc_sdk / smolvla)
        self.joint_pos: list[float] = list(HOME_Q)
        self.joint_vel: list[float] = [0.0] * 6
        self.parts: list[dict[str, Any]] = []
        self.held_part_id: str | None = None
        self.goal_images: dict[str, str] = {}
        self.task_complete: bool = False
        self.wrong_part_penalty: bool = False
        self.last_action: dict[str, Any] = {
            "type": "joint_delta",
            "values": [0.0] * 6,
            "gripper": 1.0,
        }
        self.reset("mock_bolt_to_tray")

    def _ee_to_joints(self, ee: list[float], yaw: float) -> list[float]:
        """Smooth, invertible surrogate IK mapping tabletop ee_pos + yaw to 6 UR12e joints."""
        dx = ee[0] - self.HOME_EE[0]
        dy = ee[1] - self.HOME_EE[1]
        dz = ee[2] - self.HOME_EE[2]
        return [
            HOME_Q[0] + dx * 2.4,
            HOME_Q[1] - dz * 2.6 + dy * 0.8,
            HOME_Q[2] + dz * 2.1 - dy * 1.4,
            HOME_Q[3] + dy * 1.2 + dz * 0.5,
            HOME_Q[4] - dx * 0.4,
            HOME_Q[5] + yaw,
        ]

    def _joints_to_ee_unclamped(self, q: list[float]) -> tuple[list[float], float]:
        """Exact linear inverse of _ee_to_joints without workspace clamping."""
        dx = (q[0] - HOME_Q[0]) / 2.4
        a = q[1] - HOME_Q[1]
        b = q[2] - HOME_Q[2]
        det = (-2.6) * (-1.4) - (0.8) * (2.1)  # 1.96
        dz = (a * (-1.4) - 0.8 * b) / det
        dy = ((-2.6) * b - a * 2.1) / det
        return [self.HOME_EE[0] + dx, self.HOME_EE[1] + dy, self.HOME_EE[2] + dz], q[5] - HOME_Q[5]

    def _joints_to_ee(self, q: list[float]) -> tuple[list[float], float]:
        """Approximate inverse of _ee_to_joints for direct joint_delta steps."""
        raw_ee, yaw = self._joints_to_ee_unclamped(q)
        ee = [
            max(self.EE_MIN[0], min(self.EE_MAX[0], raw_ee[0])),
            max(self.EE_MIN[1], min(self.EE_MAX[1], raw_ee[1])),
            max(self.EE_MIN[2], min(self.EE_MAX[2], raw_ee[2])),
        ]
        return ee, yaw

    def reset(self, task_id: str, seed: int | None = None) -> dict[str, Any]:
        self.task = copy.deepcopy(get_task_by_id(task_id))
        self.episode_id = f"ep_{uuid.uuid4().hex[:12]}"
        self.seed = seed if seed is not None else random.randint(1, 99999)
        rng = random.Random(self.seed)

        self.step_idx = 0
        self.ee_pos = list(self.HOME_EE)
        self.ee_yaw = 0.0
        self.gripper = 1.0
        self.joint_pos = self._ee_to_joints(self.ee_pos, self.ee_yaw)
        self.joint_vel = [0.0] * 6
        self.held_part_id = None
        self.task_complete = False
        self.wrong_part_penalty = False
        self.last_action = {"type": "joint_delta", "values": [0.0] * 6, "gripper": 1.0}

        self.parts = []
        for spec in self.task["parts"]:
            radius, height = PART_DIMENSIONS.get(spec["size"], (0.016, 0.06))
            jx = rng.uniform(-0.025, 0.025)
            jy = rng.uniform(-0.025, 0.025)
            self.parts.append(
                {
                    "id": spec["id"],
                    "kind": spec["kind"],
                    "size": spec["size"],
                    "pos": [spec["pos"][0] + jx, spec["pos"][1] + jy, 0.0],
                    "radius": radius,
                    "height": height,
                    "target_seat": spec.get("target_seat"),
                    "seated_in": None,
                }
            )

        # Render the 3 goal JPEGs with target parts placed in their target seats
        goal_parts = copy.deepcopy(self.parts)
        for p in goal_parts:
            seat_name = p.get("target_seat")
            if seat_name and seat_name in FIXTURE_SEATS:
                seat = FIXTURE_SEATS[seat_name]
                p["pos"] = list(seat["pos"])
                p["seated_in"] = seat_name
        self.goal_images = self._render_all_views(goal_parts, self.HOME_EE, 1.0)
        return self.get_snapshot()

    def step_cartesian(
        self,
        *,
        dx: float = 0.0,
        dy: float = 0.0,
        dz: float = 0.0,
        dyaw: float = 0.0,
        gripper: float | None = None,
    ) -> dict[str, Any]:
        target_ee = [
            max(self.EE_MIN[0], min(self.EE_MAX[0], self.ee_pos[0] + dx)),
            max(self.EE_MIN[1], min(self.EE_MAX[1], self.ee_pos[1] + dy)),
            max(self.EE_MIN[2], min(self.EE_MAX[2], self.ee_pos[2] + dz)),
        ]
        target_yaw = max(-math.pi, min(math.pi, self.ee_yaw + dyaw))
        target_q = self._ee_to_joints(target_ee, target_yaw)
        raw_deltas = [target_q[i] - self.joint_pos[i] for i in range(6)]
        clipped_deltas = [max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, d)) for d in raw_deltas]
        next_gripper = self.gripper if gripper is None else max(0.0, min(1.0, float(gripper)))
        return self.step_joint_delta(clipped_deltas, next_gripper)

    def step_joint_delta(self, values: list[float], gripper: float) -> dict[str, Any]:
        deltas = [max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, float(v))) for v in values[:6]]
        while len(deltas) < 6:
            deltas.append(0.0)
        next_gripper = max(0.0, min(1.0, float(gripper)))

        prev_q = list(self.joint_pos)
        candidate_q = [prev_q[i] + deltas[i] for i in range(6)]
        raw_ee, raw_yaw = self._joints_to_ee_unclamped(candidate_q)
        raw_x, raw_y, raw_z = raw_ee
        out_of_bounds = (
            raw_x < self.EE_MIN[0]
            or raw_x > self.EE_MAX[0]
            or raw_y < self.EE_MIN[1]
            or raw_y > self.EE_MAX[1]
            or raw_z < self.EE_MIN[2]
            or raw_z > self.EE_MAX[2]
            or raw_yaw < -math.pi
            or raw_yaw > math.pi
        )
        if out_of_bounds:
            # Clamp only the out-of-bounds axes while preserving joints 3 and 4
            clamped_ee = [
                max(self.EE_MIN[0], min(self.EE_MAX[0], raw_x)),
                max(self.EE_MIN[1], min(self.EE_MAX[1], raw_y)),
                max(self.EE_MIN[2], min(self.EE_MAX[2], raw_z)),
            ]
            clamped_yaw = max(-math.pi, min(math.pi, raw_yaw))
            surrogate_q = self._ee_to_joints(clamped_ee, clamped_yaw)
            target_q = [
                surrogate_q[0],
                surrogate_q[1],
                surrogate_q[2],
                candidate_q[3],
                candidate_q[4],
                surrogate_q[5],
            ]
            applied_deltas = [
                max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, target_q[i] - prev_q[i]))
                for i in range(6)
            ]
        else:
            applied_deltas = deltas

        self.joint_pos = [prev_q[i] + applied_deltas[i] for i in range(6)]
        self.ee_pos, self.ee_yaw = self._joints_to_ee(self.joint_pos)
        self.joint_vel = [d / 0.05 for d in applied_deltas]  # 50 ms step

        prev_gripper = self.gripper
        self.gripper = next_gripper
        self.step_idx += 1
        self.last_action = {
            "type": "joint_delta",
            "values": [round(d, 6) for d in applied_deltas],
            "gripper": round(next_gripper, 4),
        }

        self._update_grasp_and_parts(prev_gripper)
        self._evaluate_task()
        return self.get_snapshot()

    @staticmethod
    def _part_fits_seat(part: dict[str, Any], seat_name: str) -> bool:
        if seat_name == "tray":
            return True
        if seat_name.startswith("hole_"):
            return part.get("kind") == "bolt" and part.get("size", "").lower() == seat_name[5:]
        if seat_name.startswith("hex_"):
            return part.get("kind") == "nut" and part.get("size", "").lower() == seat_name[4:]
        return False

    def _update_grasp_and_parts(self, prev_gripper: float) -> None:
        # Grasp when closing gripper (0.0 = closed, 1.0 = open) near an unheld part
        if self.held_part_id is None and self.gripper <= 0.45:
            best = None
            best_dist = 1e9
            for part in self.parts:
                d_xy = math.hypot(self.ee_pos[0] - part["pos"][0], self.ee_pos[1] - part["pos"][1])
                d_z = abs(self.ee_pos[2] - (part["pos"][2] + part["height"] * 0.6))
                if d_xy < 0.042 and d_z < 0.055 and d_xy < best_dist:
                    best = part
                    best_dist = d_xy
            if best is not None:
                self.held_part_id = best["id"]
                best["seated_in"] = None

        # Carry held part or release when gripper opens
        if self.held_part_id is not None:
            part = next((p for p in self.parts if p["id"] == self.held_part_id), None)
            if part is None:
                self.held_part_id = None
            elif self.gripper >= 0.55 and prev_gripper <= 1.0:
                # Release part: only seat if lowered near a compatible fixture seat, else drop onto table
                self.held_part_id = None
                snapped = None
                best_seat_dist = 1e9
                for seat_name, seat in FIXTURE_SEATS.items():
                    if not self._part_fits_seat(part, seat_name):
                        continue
                    d_xy = math.hypot(self.ee_pos[0] - seat["pos"][0], self.ee_pos[1] - seat["pos"][1])
                    max_release_z = seat["pos"][2] + part["height"] + 0.045
                    if d_xy <= seat["radius"] + 0.015 and self.ee_pos[2] <= max_release_z and d_xy < best_seat_dist:
                        snapped = (seat_name, seat)
                        best_seat_dist = d_xy
                if snapped is not None:
                    seat_name, seat = snapped
                    part["pos"] = [seat["pos"][0], seat["pos"][1], seat["pos"][2]]
                    part["seated_in"] = seat_name
                else:
                    part["pos"] = [self.ee_pos[0], self.ee_pos[1], 0.0]
                    part["seated_in"] = None
            else:
                part["pos"] = [
                    self.ee_pos[0],
                    self.ee_pos[1],
                    max(0.0, self.ee_pos[2] - part["height"] * 0.5),
                ]

    def _evaluate_task(self) -> None:
        required_targets = [p for p in self.parts if p.get("target_seat")]
        target_seat_names = {p["target_seat"] for p in required_targets}

        # Check wrong-part penalty (decoy or wrong part placed in a goal seat)
        self.wrong_part_penalty = False
        for p in self.parts:
            if p["seated_in"] in target_seat_names and p["seated_in"] != p.get("target_seat"):
                self.wrong_part_penalty = True

        all_seated = all(
            p["seated_in"] == p["target_seat"] and self.held_part_id != p["id"]
            for p in required_targets
        )
        self.task_complete = bool(required_targets) and all_seated and not self.wrong_part_penalty

    def _render_all_views(
        self,
        parts: list[dict[str, Any]],
        ee_pos: list[float],
        gripper: float,
    ) -> dict[str, str]:
        return {
            "left": _encode_jpeg_b64(self._render_side_view("left", parts, ee_pos, gripper)),
            "right": _encode_jpeg_b64(self._render_side_view("right", parts, ee_pos, gripper)),
            "wrist": _encode_jpeg_b64(self._render_wrist_view(parts, ee_pos, gripper)),
        }

    def _draw_box(
        self,
        draw: ImageDraw.ImageDraw,
        cam: _Camera,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        top_color: tuple[int, int, int],
        side_color: tuple[int, int, int],
        outline: tuple[int, int, int] | None = None,
    ) -> None:
        cx, cy, cz = center
        hx, hy, hz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
        # 8 corners: bottom (0..3), top (4..7)
        corners = [
            (cx - hx, cy - hy, cz),
            (cx + hx, cy - hy, cz),
            (cx + hx, cy + hy, cz),
            (cx - hx, cy + hy, cz),
            (cx - hx, cy - hy, cz + size[2]),
            (cx + hx, cy - hy, cz + size[2]),
            (cx + hx, cy + hy, cz + size[2]),
            (cx - hx, cy + hy, cz + size[2]),
        ]
        proj = [cam.project(c) for c in corners]
        if any(p is None for p in proj):
            return
        pts = [(p[0], p[1]) for p in proj if p is not None]
        # Draw visible side faces sorted back-to-front by average depth
        faces = [
            ([0, 1, 5, 4], side_color),
            ([1, 2, 6, 5], tuple(max(0, c - 18) for c in side_color)),
            ([2, 3, 7, 6], tuple(max(0, c - 26) for c in side_color)),
            ([3, 0, 4, 7], tuple(max(0, c - 10) for c in side_color)),
            ([4, 5, 6, 7], top_color),
        ]
        faces.sort(
            key=lambda f: sum(proj[i][2] for i in f[0]) / 4.0,  # type: ignore[index]
            reverse=True,
        )
        for idxs, color in faces:
            draw.polygon([pts[i] for i in idxs], fill=color, outline=outline)

    def _render_side_view(
        self,
        side: str,
        parts: list[dict[str, Any]],
        ee_pos: list[float],
        gripper: float,
    ) -> Image.Image:
        img = Image.new("RGB", (IMG_W, IMG_H), (48, 52, 58))
        draw = ImageDraw.Draw(img)

        eye = (-0.42, -0.34, 0.29) if side == "left" else (0.42, -0.34, 0.29)
        cam = _Camera(eye=eye, target=(0.0, 0.0, 0.05), fov_deg=50.0)

        # Back wall & dark wood tabletop
        draw.rectangle([0, 0, IMG_W, int(IMG_H * 0.42)], fill=(124, 120, 114))
        table_corners = [(-0.45, -0.32, 0.0), (0.45, -0.32, 0.0), (0.45, 0.35, 0.0), (-0.45, 0.35, 0.0)]
        t_proj = [cam.project(c) for c in table_corners]
        if all(p is not None for p in t_proj):
            draw.polygon([(p[0], p[1]) for p in t_proj if p is not None], fill=(78, 72, 62), outline=(55, 50, 44))

        # Cyan Reality Check fixture: main block + side tray
        self._draw_box(draw, cam, (-0.015, 0.0, 0.0), (0.15, 0.14, 0.075), (56, 212, 245), (30, 168, 212), (18, 120, 155))
        self._draw_box(draw, cam, (0.10, 0.0, 0.0), (0.08, 0.14, 0.014), (72, 224, 252), (38, 180, 220), (18, 120, 155))

        # Fixture seats (holes + hex pockets) with subtle labels
        seat_short = {
            "hole_m16": "H16",
            "hole_m24": "H24",
            "hole_m30": "H30",
            "hex_m24": "X24",
            "hex_m30": "X30",
            "hex_m36": "X36",
        }
        for seat_name, seat in FIXTURE_SEATS.items():
            if seat_name == "tray":
                tp = cam.project((seat["pos"][0], seat["pos"][1], 0.016))
                if tp:
                    draw.text((tp[0] - 12, tp[1] - 5), "TRAY", fill=(10, 68, 92))
                continue
            p = cam.project((seat["pos"][0], seat["pos"][1], 0.076))
            if p:
                r = max(4, int(seat["radius"] * cam.f / p[2] * 0.55))
                fill = (16, 118, 148) if "hole" in seat_name else (22, 145, 178)
                draw.ellipse([p[0] - r, p[1] - r * 0.7, p[0] + r, p[1] + r * 0.7], fill=fill, outline=(12, 92, 118))
                lbl = seat_short.get(seat_name, "")
                if lbl:
                    draw.text((p[0] - 9, p[1] - 5), lbl, fill=(215, 246, 255))

        # Draw parts sorted back-to-front
        part_items = []
        for part in parts:
            p = cam.project((part["pos"][0], part["pos"][1], part["pos"][2] + part["height"] * 0.5))
            if p:
                part_items.append((p[2], part))
        part_items.sort(key=lambda item: item[0], reverse=True)

        for _, part in part_items:
            r = part["radius"]
            h = part["height"]
            is_target = bool(part.get("target_seat"))
            is_nut = part.get("kind") == "nut"
            top_c = (210, 198, 168) if (is_nut and is_target) else ((198, 204, 212) if is_target else (145, 150, 158))
            side_c = (166, 154, 126) if (is_nut and is_target) else ((152, 158, 166) if is_target else (112, 117, 124))
            outline = (92, 98, 108)
            self._draw_box(draw, cam, (part["pos"][0], part["pos"][1], part["pos"][2]), (r * 2, r * 2, h), top_c, side_c, outline)
            if is_nut:
                top_p = cam.project((part["pos"][0], part["pos"][1], part["pos"][2] + h + 0.002))
                if top_p:
                    hr = max(3, int(r * 0.45 * cam.f / top_p[2]))
                    draw.ellipse([top_p[0] - hr, top_p[1] - hr * 0.7, top_p[0] + hr, top_p[1] + hr * 0.7], fill=(58, 54, 48))

        # Draw UR12e pedestal + arm segments + Robotiq 2F-140 gripper
        base = (0.0, 0.24, 0.0)
        shoulder = (0.0, 0.24, 0.28)
        elbow = (ee_pos[0] * 0.55, (ee_pos[1] + 0.24) * 0.5, max(ee_pos[2] + 0.16, 0.28))
        wrist = (ee_pos[0], ee_pos[1], ee_pos[2] + 0.08)
        ee_tip = (ee_pos[0], ee_pos[1], ee_pos[2])

        # Shadow on table directly under gripper
        sh = cam.project((ee_pos[0], ee_pos[1], 0.002))
        if sh:
            draw.ellipse([sh[0] - 18, sh[1] - 8, sh[0] + 18, sh[1] + 8], fill=(42, 39, 34))

        pts = [cam.project(p) for p in (base, shoulder, elbow, wrist, ee_tip)]
        if pts[0] and pts[1]:
            draw.line([(pts[0][0], pts[0][1]), (pts[1][0], pts[1][1])], fill=(62, 66, 74), width=26)
        if pts[1] and pts[2]:
            draw.line([(pts[1][0], pts[1][1]), (pts[2][0], pts[2][1])], fill=(216, 222, 228), width=16)
            draw.ellipse([pts[1][0] - 14, pts[1][1] - 14, pts[1][0] + 14, pts[1][1] + 14], fill=(116, 178, 224))
        if pts[2] and pts[3]:
            draw.line([(pts[2][0], pts[2][1]), (pts[3][0], pts[3][1])], fill=(205, 212, 220), width=13)
            draw.ellipse([pts[2][0] - 11, pts[2][1] - 11, pts[2][0] + 11, pts[2][1] + 11], fill=(116, 178, 224))
        if pts[3] and pts[4]:
            draw.line([(pts[3][0], pts[3][1]), (pts[4][0], pts[4][1])], fill=(54, 58, 66), width=10)
            # Two gripper fingers (gripper=1.0 open, 0.0 closed)
            spread = 0.045 * (0.28 + gripper * 0.72)
            fl = cam.project((ee_pos[0] - spread, ee_pos[1], ee_pos[2]))
            fr = cam.project((ee_pos[0] + spread, ee_pos[1], ee_pos[2]))
            wl = cam.project((ee_pos[0] - spread, ee_pos[1], ee_pos[2] + 0.055))
            wr = cam.project((ee_pos[0] + spread, ee_pos[1], ee_pos[2] + 0.055))
            if fl and wl:
                draw.line([(wl[0], wl[1]), (fl[0], fl[1])], fill=(40, 44, 50), width=6)
            if fr and wr:
                draw.line([(wr[0], wr[1]), (fr[0], fr[1])], fill=(40, 44, 50), width=6)

        # Camera label badge
        draw.rectangle([10, 10, 128, 34], fill=(15, 20, 28))
        draw.text((18, 16), f"{side.upper()} CAM", fill=(180, 228, 255))
        return img

    def _render_wrist_view(
        self,
        parts: list[dict[str, Any]],
        ee_pos: list[float],
        gripper: float,
    ) -> Image.Image:
        img = Image.new("RGB", (IMG_W, IMG_H), (76, 70, 60))
        draw = ImageDraw.Draw(img)

        # Top-down wrist camera slightly offset looking down at gripper workspace
        scale = 1150.0 / max(0.14, ee_pos[2] + 0.14)
        cx, cy = IMG_W / 2.0, IMG_H / 2.0

        def to_px(wx: float, wy: float) -> tuple[float, float]:
            # Rotate world relative to ee_pos by -ee_yaw
            rx = wx - ee_pos[0]
            ry = wy - ee_pos[1]
            c = math.cos(-self.ee_yaw)
            s = math.sin(-self.ee_yaw)
            ux = rx * c - ry * s
            uy = rx * s + ry * c
            return (cx + ux * scale, cy - uy * scale)

        # Subtle wood grain lines
        for row in range(0, IMG_H, 18):
            draw.line([(0, row), (IMG_W, row)], fill=(68, 63, 54), width=1)

        # Cyan fixture block + tray in top-down view
        block_corners = [to_px(-0.09, -0.07), to_px(0.06, -0.07), to_px(0.06, 0.07), to_px(-0.09, 0.07)]
        tray_corners = [to_px(0.06, -0.07), to_px(0.14, -0.07), to_px(0.14, 0.07), to_px(0.06, 0.07)]
        draw.polygon(tray_corners, fill=(62, 212, 245), outline=(22, 130, 165))
        draw.polygon(block_corners, fill=(48, 200, 238), outline=(18, 120, 155))

        for seat_name, seat in FIXTURE_SEATS.items():
            if seat_name == "tray":
                continue
            sx, sy = to_px(seat["pos"][0], seat["pos"][1])
            r = max(6, int(seat["radius"] * scale * 0.6))
            fill = (18, 118, 148) if "hole" in seat_name else (26, 142, 175)
            draw.ellipse([sx - r, sy - r, sx + r, sy + r], fill=fill, outline=(12, 86, 110))

        # Parts
        for part in parts:
            px, py = to_px(part["pos"][0], part["pos"][1])
            r = max(8, int(part["radius"] * scale))
            fill = (205, 212, 220) if part.get("target_seat") else (142, 148, 156)
            draw.ellipse([px - r, py - r, px + r, py + r], fill=fill, outline=(72, 78, 86), width=2)
            draw.text((px - 12, py - 6), part["size"], fill=(30, 34, 40))

        # Center crosshair + Robotiq 2F-140 gripper fingers at bottom edges
        draw.line([(cx - 10, cy), (cx + 10, cy)], fill=(56, 189, 248), width=1)
        draw.line([(cx, cy - 10), (cx, cy + 10)], fill=(56, 189, 248), width=1)

        finger_offset = int(145 * (0.38 + gripper * 0.62))
        # Left finger
        draw.polygon(
            [
                (cx - finger_offset - 52, IMG_H),
                (cx - finger_offset - 16, IMG_H - 115),
                (cx - finger_offset, IMG_H - 108),
                (cx - finger_offset - 24, IMG_H),
            ],
            fill=(42, 46, 54),
            outline=(90, 96, 108),
        )
        # Right finger
        draw.polygon(
            [
                (cx + finger_offset + 52, IMG_H),
                (cx + finger_offset + 16, IMG_H - 115),
                (cx + finger_offset, IMG_H - 108),
                (cx + finger_offset + 24, IMG_H),
            ],
            fill=(42, 46, 54),
            outline=(90, 96, 108),
        )

        draw.rectangle([10, 10, 140, 34], fill=(15, 20, 28))
        draw.text((18, 16), "WRIST CAM", fill=(180, 228, 255))
        return img

    def get_snapshot(self) -> dict[str, Any]:
        images = self._render_all_views(self.parts, self.ee_pos, self.gripper)
        observation = {
            "schema_version": SCHEMA_VERSION,
            "episode_id": self.episode_id,
            "step": self.step_idx,
            "task_id": self.task["id"],
            "instruction": self.task["instruction"],
            "images": images,
            "goal": self.goal_images,
            "proprio": {
                "joint_pos": [round(v, 6) for v in self.joint_pos],
                "joint_vel": [round(v, 6) for v in self.joint_vel],
                "ee_pos": [round(v, 5) for v in self.ee_pos],
                "ee_quat": [round(v, 6) for v in _yaw_to_downward_quat_wxyz(self.ee_yaw)],
                "gripper": round(self.gripper, 4),
            },
        }
        status = {
            "backend": self.backend_name,
            "episode_id": self.episode_id,
            "task_id": self.task["id"],
            "step": self.step_idx,
            "max_steps": self.task.get("max_steps", 400),
            "held_part_id": self.held_part_id,
            "task_complete": self.task_complete,
            "wrong_part_penalty": self.wrong_part_penalty,
            "parts": [
                {
                    "id": p["id"],
                    "size": p["size"],
                    "kind": p["kind"],
                    "seated_in": p["seated_in"],
                    "target_seat": p["target_seat"],
                }
                for p in self.parts
            ],
        }
        return {
            "observation": observation,
            "action": copy.deepcopy(self.last_action),
            "target_joint_pos": [round(q, 6) for q in self.joint_pos],
            "status": status,
        }


class EngineBusyError(RuntimeError):
    """Raised when every configured `rc_engine` URL is currently leased by another session."""


_ENGINE_POOL_LOCK = threading.Lock()
_IN_USE_ENGINES: set[str] = set()


def _get_rc_engine_urls() -> list[str]:
    raw = os.environ.get("RC_ENGINE_URLS") or os.environ.get("RC_ENGINE_URL") or ""
    return [u.strip().rstrip("/") for u in raw.split(",") if u.strip()]


def _acquire_engine_url(exclude_urls: set[str] | None = None) -> str:
    urls = _get_rc_engine_urls()
    excluded = exclude_urls or set()
    with _ENGINE_POOL_LOCK:
        for url in urls:
            if url not in _IN_USE_ENGINES and url not in excluded:
                _IN_USE_ENGINES.add(url)
                return url
    raise EngineBusyError(
        "All simulator engine slots are currently in use; please wait a moment and try again."
    )


def _release_engine_url(url: str) -> None:
    with _ENGINE_POOL_LOCK:
        _IN_USE_ENGINES.discard(url)


_ENGINE_TASKS_CACHE: dict[str, Any] = {"urls": None, "tasks": None}


def fetch_engine_tasks(base_url: str) -> list[dict[str, Any]]:
    """Fetch task definitions from a running `rc_engine` server (`GET /tasks`)."""
    req = urllib.request.Request(f"{base_url.rstrip('/')}/tasks", method="GET")
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    items = raw.get("tasks", raw) if isinstance(raw, dict) else raw
    tasks: list[dict[str, Any]] = []
    for item in items:
        if isinstance(item, str):
            tasks.append({"id": item, "title": item, "instruction": "", "max_steps": 1200})
        elif isinstance(item, dict):
            tid = str(item.get("id") or item.get("task_id") or "")
            if not tid:
                continue
            tasks.append(
                {
                    "id": tid,
                    "title": str(item.get("title") or item.get("name") or tid),
                    "instruction": str(item.get("instruction") or ""),
                    "max_steps": int(item.get("episode_length") or item.get("max_steps") or 1200),
                }
            )
    return tasks


def get_active_tasks() -> list[dict[str, Any]]:
    """Return tasks from `rc_engine` (`GET /tasks`, failing over across URLs) when configured, else local mock tasks."""
    urls = _get_rc_engine_urls()
    if urls:
        last_exc: Exception | None = None
        for url in urls:
            try:
                tasks = fetch_engine_tasks(url)
                if tasks:
                    _ENGINE_TASKS_CACHE["urls"] = tuple(urls)
                    _ENGINE_TASKS_CACHE["tasks"] = tasks
                    return tasks
            except Exception as exc:
                last_exc = exc
        if _ENGINE_TASKS_CACHE["urls"] == tuple(urls) and _ENGINE_TASKS_CACHE["tasks"]:
            return copy.deepcopy(_ENGINE_TASKS_CACHE["tasks"])
        if last_exc is not None:
            raise last_exc
        return []
    from collector.tasks import load_tasks

    return load_tasks()


class RcEngineHttpSession(BaseSimSession):
    """Client adapter driving a real `rc_engine` HTTP server (`/reset`, `/step`, `/tasks`)."""

    backend_name = "rc_engine_http"
    backend_label = "MuJoCo rc_engine (HTTP)"

    def __init__(self, base_url: str, *, release_on_close: bool = True) -> None:
        self.base_url = base_url.rstrip("/")
        self._release_on_close = release_on_close
        self._closed = False
        self.episode_id = ""
        self.seed = 0
        self.done = False
        self.commanded_target_q: list[float] = list(HOME_Q)
        self.target_q_reliable = True
        self.last_snapshot: dict[str, Any] = {}
        self.last_action: dict[str, Any] = {"type": "joint_delta", "values": [0.0] * 6, "gripper": 1.0}
        self.max_steps = 1200

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            if self._release_on_close:
                _release_engine_url(self.base_url)

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _wrap_response(self, resp: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
        raw_obs = resp.get("observation") if isinstance(resp.get("observation"), dict) else resp
        obs = copy.deepcopy(raw_obs)
        # Engine returns episode_id at the top level; copy into observation for downstream consumers
        top_ep_id = resp.get("episode_id") or obs.get("episode_id") or self.episode_id
        self.episode_id = str(top_ep_id)
        obs["episode_id"] = self.episode_id

        self.done = bool(resp.get("done", False))
        self.last_action = action
        info = resp.get("info") if isinstance(resp.get("info"), dict) else {}
        speed_scaled = info.get("speed_scaled")
        if isinstance(speed_scaled, dict):
            if any(speed_scaled.values()):
                self.target_q_reliable = False
        elif speed_scaled:
            self.target_q_reliable = False
        wrong_part = resp.get("wrong_part_penalty") if "wrong_part_penalty" in resp else None
        status = {
            "backend": self.backend_name,
            "episode_id": self.episode_id,
            "step": int(obs.get("step", 0)),
            "max_steps": int(resp.get("episode_length") or resp.get("max_steps") or self.max_steps),
            "done": self.done,
            "task_complete": bool(resp.get("success", resp.get("task_complete", False))),
            "wrong_part_penalty": None if wrong_part is None else bool(wrong_part),
            "held_part_id": resp.get("held_part_id"),
            "parts": resp.get("parts", []),
        }
        self.last_snapshot = {
            "observation": obs,
            "action": copy.deepcopy(action),
            "target_joint_pos": [round(q, 6) for q in self.commanded_target_q] if self.target_q_reliable else None,
            "status": status,
        }
        return self.last_snapshot

    def reset(self, task_id: str, seed: int | None = None) -> dict[str, Any]:
        chosen_seed = int(seed) if seed is not None else random.randint(0, 2**31 - 1)
        self.seed = chosen_seed
        self.done = False
        self.commanded_target_q = list(HOME_Q)
        self.target_q_reliable = True
        for t in (_ENGINE_TASKS_CACHE.get("tasks") or []):
            if t.get("id") == task_id and t.get("max_steps"):
                self.max_steps = int(t["max_steps"])
                break
        resp = self._post("/reset", {"task_id": task_id, "seed": chosen_seed})
        if "seed" in resp:
            self.seed = int(resp["seed"])
        return self._wrap_response(
            resp, {"type": "joint_delta", "values": [0.0] * 6, "gripper": 1.0}
        )

    def step_cartesian(
        self,
        *,
        dx: float = 0.0,
        dy: float = 0.0,
        dz: float = 0.0,
        dyaw: float = 0.0,
        gripper: float | None = None,
    ) -> dict[str, Any]:
        # Note: true Cartesian IK on the UR12e requires `mink`/`ikpy` with `engine/rc_engine/embodiment.py`.
        if self.done and self.last_snapshot:
            return self.last_snapshot
        # Preserve last commanded gripper target instead of overwriting with measured proprio opening
        cur_g = float(self.last_action.get("gripper", 1.0))
        next_g = cur_g if gripper is None else max(0.0, min(1.0, float(gripper)))
        deltas = [
            max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, dx * 2.0)),
            max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, -dz * 2.0)),
            max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, dy * 2.0)),
            0.0,
            0.0,
            max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, dyaw)),
        ]
        return self.step_joint_delta(deltas, next_g)

    def step_joint_delta(self, values: list[float], gripper: float) -> dict[str, Any]:
        if self.done and self.last_snapshot:
            return self.last_snapshot
        clipped = [max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, float(v))) for v in values[:6]]
        while len(clipped) < 6:
            clipped.append(0.0)
        next_g = max(0.0, min(1.0, float(gripper)))
        action = {"type": "joint_delta", "values": [round(v, 6) for v in clipped], "gripper": round(next_g, 4)}
        resp = self._post("/step", {"episode_id": self.episode_id, "action": action})
        # Accumulate commanded target from HOME_Q + applied deltas (not measured joint_pos)
        self.commanded_target_q = [self.commanded_target_q[i] + clipped[i] for i in range(6)]
        return self._wrap_response(resp, action)

    def get_snapshot(self) -> dict[str, Any]:
        return self.last_snapshot


def get_backend_info() -> tuple[str, str]:
    """Report the backend that `create_sim_session()` will actually instantiate."""
    urls = _get_rc_engine_urls()
    if urls:
        return (
            RcEngineHttpSession.backend_name,
            f"{RcEngineHttpSession.backend_label} ({len(urls)} slot{'s' if len(urls) != 1 else ''})",
        )
    return (MockRealityCheckSession.backend_name, MockRealityCheckSession.backend_label)


def create_sim_session(exclude_urls: set[str] | None = None) -> BaseSimSession:
    """Acquire an `RcEngineHttpSession` from `RC_ENGINE_URL(S)` when set, else `MockRealityCheckSession`."""
    if _get_rc_engine_urls():
        url = _acquire_engine_url(exclude_urls=exclude_urls)
        return RcEngineHttpSession(url, release_on_close=True)
    return MockRealityCheckSession()
