"""Privileged MuJoCo simulation expert + hidden-pattern task specs (§2 & §3).

Provides:
- `HIDDEN_PATTERN_SPECS`: 4 valid `TableTask.from_json` specs covering unseen
  manipulation patterns (washer+bolt stack, washer on standing bolt, standing
  bolt in tray, M24+M36 size match with M30 decoy).
- `PrivilegedExpert`: ground-truth state-machine expert reading exact poses from
  `TabletopEnv` and emitting safe `JointDelta` actions with per-step subtask
  labels from `modal_rc.goal_graph`.
"""
from __future__ import annotations

import math
from typing import Any

import mujoco
import numpy as np
from rc_engine.schema import JointDelta, RawObs
from rc_engine.tasks.tabletop import TableTask, TabletopEnv

from modal_rc.goal_graph import skill_pick, skill_place, skill_recover
from modal_rc.vision_ik_policy import (
    CONTROL_DT,
    ELBOW_SPEED_CAP,
    FIXTURE_BLOCK_TOP_Z,
    FIXTURE_SEATS_LOCAL,
    FIXTURE_TRAY_FLOOR_Z,
    HOME_Q,
    MAX_JOINT_DELTA,
    PART_SPECS,
    TABLE_Z,
    TCP_SPEED_CAP,
    ArmKinematics,
    horizontal_upright_bolt_rot,
    rotation_error_vec,
    top_down_rot,
)

# ---------------------------------------------------------------------------
# Safety & Hardware Constants
# ---------------------------------------------------------------------------

# Tighter safe joint bounds matching real cell limits
EXPERT_JOINT_LOW = np.array(
    [
        math.radians(-255.0),  # J1 min
        -6.28,
        math.radians(-157.0),  # J3 min
        -6.28,
        -6.28,
        -6.28,
    ],
    dtype=np.float64,
)
EXPERT_JOINT_HIGH = np.array(
    [
        math.radians(-81.0),  # J1 max
        6.28,
        math.radians(-33.0),  # J3 max
        6.28,
        6.28,
        6.28,
    ],
    dtype=np.float64,
)

TOOL0_SPEED_CAP = 0.44  # m/s (< 0.45 m/s flange speed limit)
CLOSED_PAD_OFFSET = 0.1056  # m along gripperframe +Z (exact closed pad centre)
PAD_TIP_OFFSET_CLOSED = 0.1381  # m along gripperframe +Z to lowest fingertip edge when closed
PAD_TIP_OFFSET_WASHER = 0.1337  # m along gripperframe +Z to lowest fingertip edge at 60 mm width
GRIPPER_STALL_THRESH = 0.11  # gripper_meas > 0.11 when closed indicates a grasped part
HIGH_TRANSIT_EE_Z = TABLE_Z + FIXTURE_BLOCK_TOP_Z + 0.30  # clears fixture block + held bolts


# ---------------------------------------------------------------------------
# §3 Hidden-Pattern Task Specs (4 valid TableTask.from_json specs)
# ---------------------------------------------------------------------------

HIDDEN_PATTERN_SPECS: dict[str, dict[str, Any]] = {
    "hidden_washer_bolt_stack": {
        "task_id": "hidden_washer_bolt_stack",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "1",
        "description": "Lay the M33 washer flat over bore_m30, then insert the M30x100 bolt through the washer into bore_m30.",
        "instructions": [
            "Place the washer over the M30 hole first, then insert the bolt through the washer into the hole.",
            "Lay the washer over the largest hole, then insert the bolt through it.",
        ],
        "parts": [
            {
                "id": "washer",
                "part": "washer_m33",
                "spawn": {
                    "xy": [0.70, -0.13],
                    "jitter": [0.025, 0.025],
                    "yaw_deg": 0,
                    "yaw_jitter_deg": 30,
                },
            },
            {
                "id": "bolt",
                "part": "bolt_m30x100",
                "spawn": {
                    "xy": [0.72, -0.34],
                    "jitter": [0.025, 0.025],
                    "yaw_deg": 0,
                    "yaw_jitter_deg": 45,
                },
            },
        ],
        "goals": [
            {"part": "washer", "seat": "bore_m30"},
            {"part": "bolt", "seat": "bore_m30", "on": "washer"},
        ],
        "ordered": True,
    },
    "hidden_washer_on_standing_bolt": {
        "task_id": "hidden_washer_on_standing_bolt",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "2",
        "description": "Drop the M33 washer onto the standing M30x100 bolt without knocking the bolt over.",
        "instructions": [
            "Drop the washer onto the standing bolt.",
            "Place the washer over the shank of the standing bolt so it rests on the head.",
        ],
        "parts": [
            {
                "id": "bolt",
                "part": "bolt_m30x100",
                "spawn": {
                    "xy": [0.70, -0.13],
                    "jitter": [0.025, 0.025],
                    "yaw_deg": 0,
                    "yaw_jitter_deg": 30,
                    "pose": "standing",
                },
            },
            {
                "id": "washer",
                "part": "washer_m33",
                "spawn": {
                    "xy": [0.74, -0.34],
                    "jitter": [0.025, 0.025],
                    "yaw_deg": 0,
                    "yaw_jitter_deg": 30,
                },
            },
        ],
        "goals": [
            {"part": "washer", "on": "bolt"},
        ],
        "ordered": False,
    },
    "hidden_stand_bolt_tray": {
        "task_id": "hidden_stand_bolt_tray",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "3",
        "description": "Pick up the M24x70 bolt and stand it upright on its head in the tray.",
        "instructions": [
            "Stand the bolt on its head in the tray.",
            "Pick up the bolt and stand it upright on its head inside the tray.",
        ],
        "parts": [
            {
                "id": "bolt",
                "part": "bolt_m24x70",
                "spawn": {
                    "xy": [0.72, -0.22],
                    "jitter": [0.04, 0.04],
                    "yaw_deg": 0,
                    "yaw_jitter_deg": 90,
                },
            },
        ],
        "goals": [
            {"part": "bolt", "seat": "tray", "pose": "standing"},
        ],
        "ordered": False,
    },
    "hidden_m24_m36_match": {
        "task_id": "hidden_m24_m36_match",
        "kind": "tabletop",
        "visibility": "hidden",
        "wire_id": "4",
        "description": "Insert the smaller M24x70 bolt into bore_m24 and seat the M36 nut in hex_m36; leave the M30x100 decoy untouched.",
        "instructions": [
            "Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size.",
            "Put the shorter bolt in its matching hole and the nut in its matching hex pocket.",
        ],
        "parts": [
            {
                "id": "bolt",
                "part": "bolt_m24x70",
                "spawn": {
                    "xy": [0.70, -0.15],
                    "jitter": [0.03, 0.025],
                    "yaw_deg": 0,
                    "yaw_jitter_deg": 30,
                },
            },
            {
                "id": "decoy_bolt",
                "part": "bolt_m30x100",
                "spawn": {
                    "xy": [0.70, -0.34],
                    "jitter": [0.03, 0.025],
                    "yaw_deg": 0,
                    "yaw_jitter_deg": 30,
                },
            },
            {
                "id": "nut",
                "part": "nut_m36",
                "spawn": {
                    "xy": [0.87, -0.10],
                    "jitter": [0.03, 0.03],
                    "yaw_deg": 0,
                    "yaw_jitter_deg": 30,
                },
            },
        ],
        "goals": [
            {"part": "bolt", "seat": "bore_m24"},
            {"part": "nut", "seat": "hex_m36"},
        ],
        "decoys": [
            {"part": "decoy_bolt", "not_in": ["bore_m16", "bore_m24", "bore_m30"]},
        ],
        "ordered": False,
    },
}


def build_hidden_tasks() -> dict[str, TableTask]:
    """Validate and compile all 4 hidden-pattern TableTask definitions."""
    return {
        name: TableTask.from_json(spec)
        for name, spec in HIDDEN_PATTERN_SPECS.items()
    }


# ---------------------------------------------------------------------------
# Orientation & IK Helpers
# ---------------------------------------------------------------------------


def _horizontal_bolt_rot(approach_yaw: float, x_up: bool = True) -> np.ndarray:
    """Gripperframe rotation with +Z_ee horizontal along `approach_yaw` and +X_ee vertical.

    If `x_up=True`, +X_ee = [0, 0, +1] (matches `horizontal_upright_bolt_rot`).
    If `x_up=False`, +X_ee = [0, 0, -1] (flips bolt upside-down relative to +X_ee).
    """
    if x_up:
        return horizontal_upright_bolt_rot(approach_yaw)
    x_ee = np.array([0.0, 0.0, -1.0], dtype=np.float64)
    z_ee = np.array([math.cos(approach_yaw), math.sin(approach_yaw), 0.0], dtype=np.float64)
    y_ee = np.cross(z_ee, x_ee)
    return np.column_stack([x_ee, y_ee, z_ee])


def _wrap_angle(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _world_to_base(p_world: np.ndarray) -> np.ndarray:
    """Convert TabletopEnv world-frame point (table at z=0) to robot base frame (table at TABLE_Z)."""
    return np.array([float(p_world[0]), float(p_world[1]), float(p_world[2]) + TABLE_Z], dtype=np.float64)


# ---------------------------------------------------------------------------
# §2 Privileged MuJoCo Sim Expert
# ---------------------------------------------------------------------------


class PrivilegedExpert:
    """Privileged ground-truth expert for TabletopEnv generating clean JointDelta trajectories.

    Reads exact ground-truth poses from `env` (`env.data.xpos`, `env.data.xmat`,
    `env.fixture_pose`, `env.task.goals`) and exposes `current_subtask`,
    `target_part_name`, and `target_seat_id` at every control step.
    """

    def __init__(self, kin: ArmKinematics | None = None) -> None:
        self.kin: ArmKinematics = kin if kin is not None else ArmKinematics()
        self.tool0_body_id = int(self.kin.model.body("tool0").id)
        self._jt0 = np.zeros((3, self.kin.model.nv), dtype=np.float64)

        # Public per-step annotations for demo recording
        self.current_subtask: str = ""
        self.target_part_name: str = ""
        self.target_seat_id: str = ""

        # Internal episode state
        self._q_target: np.ndarray = HOME_Q.copy()
        self._goal_idx: int = 0
        self._waypoints: list[tuple[np.ndarray, float, str, int, float]] = []
        # Each waypoint tuple: (q_goal, gripper_cmd, phase_tag, hold_steps, speed_scale)
        self._wp_idx: int = 0
        self._wp_hold: int = 0
        self._wp_steps: int = 0
        self._stage: str = "pick"  # "pick" | "place" | "done"
        self._need_plan: bool = True
        self._recovering: bool = False
        self._retries: int = 0
        self._fy_grasp: float = 0.0
        self._laying_flat_step: bool = False  # True when flipping on_edge nut / leaning bolt flat first
        self._bolt_was_standing: bool = False

    def reset(self, env: TabletopEnv) -> None:
        """Reset expert state for a fresh episode of `env`."""
        self._q_target = np.array(HOME_Q, dtype=np.float64)
        self._goal_idx = 0
        self._waypoints = []
        self._wp_idx = 0
        self._wp_hold = 0
        self._wp_steps = 0
        self._stage = "pick"
        self._need_plan = True
        self._recovering = False
        self._retries = 0
        self._fy_grasp = 0.0
        self._laying_flat_step = False
        self._bolt_was_standing = False
        self._update_goal_labels(env)

    # ------------------------------------------------------------------
    # Safe IK & Step Clamping (J1/J3 bounds, ±0.048 rad/step, tool0 < 0.45 m/s)
    # ------------------------------------------------------------------

    def _solve_ik_bounded(
        self,
        target_pos: np.ndarray,
        target_rot: np.ndarray,
        q_init: np.ndarray,
        q_pref: np.ndarray | None = None,
        max_iters: int = 90,
    ) -> tuple[np.ndarray, float, float]:
        """Damped least-squares IK enforcing EXPERT_JOINT_LOW/HIGH (J1, J3 bounds)."""
        if q_pref is None:
            q_pref = HOME_Q
        m, d = self.kin.model, self.kin.data
        q = np.clip(np.asarray(q_init, dtype=np.float64).copy(), EXPERT_JOINT_LOW, EXPERT_JOINT_HIGH)
        target_pos = np.asarray(target_pos, dtype=np.float64)
        target_rot = np.asarray(target_rot, dtype=np.float64)

        damping = 0.025
        I6 = np.eye(6, dtype=np.float64)
        pos_err = 1e9
        rot_err = 1e9

        for _ in range(max_iters):
            d.qpos[self.kin.qadr] = q
            mujoco.mj_kinematics(m, d)
            mujoco.mj_comPos(m, d)

            cur_pos = d.site_xpos[self.kin.site_id]
            cur_rot = d.site_xmat[self.kin.site_id].reshape(3, 3)

            e_pos = target_pos - cur_pos
            e_rot = rotation_error_vec(target_rot, cur_rot)
            pos_err = float(np.linalg.norm(e_pos))
            rot_err = float(np.linalg.norm(e_rot))
            if pos_err < 5e-4 and rot_err < 5e-3:
                break

            mujoco.mj_jacSite(m, d, self.kin._jp, self.kin._jr, self.kin.site_id)
            J = np.vstack([self.kin._jp[:, self.kin.dofs], self.kin._jr[:, self.kin.dofs]])
            err = np.concatenate([e_pos, 0.6 * e_rot])

            JtJ = J.T @ J + (damping * damping) * I6
            rhs = J.T @ err + 1e-4 * (q_pref - q)
            try:
                dq = np.linalg.solve(JtJ, rhs)
            except np.linalg.LinAlgError:
                break

            step_norm = float(np.linalg.norm(dq))
            if step_norm > 0.35:
                dq *= 0.35 / step_norm
            q = np.clip(q + dq, EXPERT_JOINT_LOW, EXPERT_JOINT_HIGH)

        return q, pos_err, rot_err

    def _solve_top_down_min_yaw(
        self,
        target_pos: np.ndarray,
        base_yaw: float,
        q_cur: np.ndarray,
        sym_period: float = math.pi,
    ) -> tuple[np.ndarray, float, float, float]:
        """Solve top-down IK picking `base_yaw + k * sym_period` with minimal wrist rotation.

        Returns `(q_sol, chosen_yaw, pos_err, rot_err)`.
        """
        n_sym = max(1, int(round(2.0 * math.pi / sym_period)))
        best_q = q_cur.copy()
        best_yaw = base_yaw
        best_pe = 1e9
        best_re = 1e9
        best_cost = 1e9

        for k in range(n_sym):
            yaw = _wrap_angle(base_yaw + k * sym_period)
            R = top_down_rot(yaw)
            q_sol, pe, re = self._solve_ik_bounded(target_pos, R, q_cur, q_pref=q_cur, max_iters=80)
            # Also try seeding from HOME_Q if q_cur seed didn't converge tightly
            if pe > 0.005 or re > 0.05:
                q_h, pe_h, re_h = self._solve_ik_bounded(target_pos, R, HOME_Q, q_pref=q_cur, max_iters=80)
                if pe_h + 0.1 * re_h < pe + 0.1 * re:
                    q_sol, pe, re = q_h, pe_h, re_h
            wrist_delta = abs(float(q_sol[5] - q_cur[5]))
            joint_dist = float(np.linalg.norm(q_sol - q_cur))
            cost = 80.0 * pe + 8.0 * re + 0.5 * wrist_delta + 0.3 * joint_dist
            if cost < best_cost:
                best_cost = cost
                best_q = q_sol
                best_yaw = yaw
                best_pe = pe
                best_re = re

        return best_q, best_yaw, best_pe, best_re

    def _solve_horizontal_bolt_bounded(
        self,
        target_part_pos: np.ndarray,
        part_in_ee: np.ndarray,
        q_cur: np.ndarray,
        x_up: bool = True,
    ) -> tuple[np.ndarray, float, float]:
        """Solve collision-free IK placing grasped part origin at `target_part_pos` vertically.

        Uses exact `ee_pos = target_part_pos - R_horiz @ part_in_ee` and searches
        horizontal approach headings to keep wrist links above the table and inside J1/J3 limits.
        """
        best_q = q_cur.copy()
        best_yaw = 0.0
        best_pe = 1e9
        best_cost = 1e9

        for deg in range(-180, 180, 20):
            yaw = math.radians(deg)
            R = _horizontal_bolt_rot(yaw, x_up=x_up)
            ee_pos = target_part_pos - R @ part_in_ee
            q_sol, pe, re = self._solve_ik_bounded(ee_pos, R, q_cur, q_pref=q_cur, max_iters=70)
            if pe > 0.008 or re > 0.08:
                q_h, pe_h, re_h = self._solve_ik_bounded(ee_pos, R, HOME_Q, q_pref=q_cur, max_iters=70)
                if pe_h + 0.1 * re_h < pe + 0.1 * re:
                    q_sol, pe, re = q_h, pe_h, re_h
            if pe > 0.012 or re > 0.10:
                continue
            min_wz = self.kin.min_wrist_height(q_sol)
            if min_wz < TABLE_Z + 0.090:
                continue
            dist = float(np.linalg.norm(q_sol - q_cur))
            clear_pen = max(0.0, (TABLE_Z + 0.15) - min_wz) * 12.0
            cost = 60.0 * pe + 6.0 * re + dist + clear_pen
            if cost < best_cost:
                best_cost = cost
                best_q = q_sol
                best_yaw = yaw
                best_pe = pe

        return best_q, best_yaw, best_pe

    def _clamp_safe_step(self, q_start: np.ndarray, dq_raw: np.ndarray, speed_scale: float = 1.0) -> np.ndarray:
        """Clamp joint delta to ±0.048 rad, J1/J3 bounds, tool0 < 0.45 m/s, TCP/elbow < 1.42 m/s."""
        step_cap = MAX_JOINT_DELTA * float(np.clip(speed_scale, 0.15, 1.0))
        max_abs = float(np.max(np.abs(dq_raw)))
        if max_abs > step_cap:
            dq_c = dq_raw * (step_cap / max_abs)
        else:
            dq_c = dq_raw.copy()

        q_next = np.clip(q_start + dq_c, EXPERT_JOINT_LOW, EXPERT_JOINT_HIGH)
        dq_c = q_next - q_start
        if float(np.linalg.norm(dq_c)) < 1e-9:
            return np.zeros(6, dtype=np.float64)

        m, d = self.kin.model, self.kin.data
        d.qpos[self.kin.qadr] = q_next
        mujoco.mj_kinematics(m, d)
        mujoco.mj_comPos(m, d)
        mujoco.mj_jacSite(m, d, self.kin._jp, None, self.kin.site_id)
        mujoco.mj_jacBody(m, d, self.kin._je, None, self.kin.elbow_body_id)
        mujoco.mj_jacBody(m, d, self._jt0, None, self.tool0_body_id)

        tcp_v = float(np.linalg.norm(self.kin._jp[:, self.kin.dofs] @ dq_c)) / CONTROL_DT
        elbow_v = float(np.linalg.norm(self.kin._je[:, self.kin.dofs] @ dq_c)) / CONTROL_DT
        tool0_v = float(np.linalg.norm(self._jt0[:, self.kin.dofs] @ dq_c)) / CONTROL_DT

        tool0_cap = TOOL0_SPEED_CAP * float(np.clip(speed_scale, 0.25, 1.0))
        ratio = max(
            tool0_v / tool0_cap,
            tcp_v / TCP_SPEED_CAP,
            elbow_v / ELBOW_SPEED_CAP,
        )
        if ratio > 1.0:
            dq_c = dq_c / ratio
        return dq_c

    # ------------------------------------------------------------------
    # Goal Labels & Planning
    # ------------------------------------------------------------------

    def _active_goal(self, env: TabletopEnv):
        if self._goal_idx >= len(env.task.goals):
            return None
        return env.task.goals[self._goal_idx]

    def _update_goal_labels(self, env: TabletopEnv, phase: str = "pick") -> None:
        goal = self._active_goal(env)
        if goal is None:
            self.target_part_name = ""
            self.target_seat_id = ""
            self.current_subtask = ""
            return

        tp = env.task.part(goal.part)
        part_cls = tp.part.part_id
        on_cls = env.task.part(goal.on).part.part_id if goal.on else ""
        self.target_part_name = goal.part
        self.target_seat_id = goal.seat

        if self._recovering:
            self.current_subtask = skill_recover(part_cls)
        elif phase in ("pick", "approach", "grasp", "close", "lift"):
            self.current_subtask = skill_pick(part_cls)
        else:
            self.current_subtask = skill_place(part_cls, goal.seat, goal.pose, on_cls)

    def _plan_pick(self, env: TabletopEnv, q_cur: np.ndarray) -> None:
        """Stage 1: plan collision-free pick waypoints (above -> grasp -> close -> lift)."""
        goal = self._active_goal(env)
        if goal is None:
            self._waypoints = [(HOME_Q.copy(), 1.0, "done", 10, 1.0)]
            self._wp_idx = 0
            self._wp_hold = 0
            self._wp_steps = 0
            self._stage = "done"
            self._need_plan = False
            return

        tp = env.task.part(goal.part)
        part = tp.part
        part_cls = part.part_id
        kind = part.shape

        b_id = env.part_body[goal.part]
        pos_w = env.data.xpos[b_id].copy()
        rot_w = env.data.xmat[b_id].reshape(3, 3).copy()
        pos_b = _world_to_base(pos_w)

        self._laying_flat_step = False
        self._bolt_was_standing = False

        nut_on_edge = (kind == "nut") and (abs(float(rot_w[2, 2])) < 0.70)
        bolt_axis_w = rot_w[:, 0]  # points toward bolt head
        bolt_standing = (kind == "bolt") and (float(bolt_axis_w[2]) < -0.75)
        bolt_leaning = (kind == "bolt") and (-0.75 <= float(bolt_axis_w[2]) < -0.30)

        need_vertical_insert = (kind == "bolt" and goal.seat != "" and env.seats[goal.seat].kind == "hole_vertical")
        need_tray_standing = (kind == "bolt" and goal.seat == "tray" and goal.pose == "standing")

        if kind == "bolt":
            if bolt_standing or bolt_leaning:
                self._bolt_was_standing = bolt_standing
                if need_vertical_insert:
                    self._laying_flat_step = True
                grasp_pt_b = pos_b.copy()
                horiz = bolt_axis_w[:2]
                if float(np.linalg.norm(horiz)) > 0.05:
                    lean_yaw = math.atan2(float(horiz[1]), float(horiz[0]))
                    base_fy = lean_yaw + 0.5 * math.pi  # fingers open parallel to fixture face
                else:
                    base_fy = 0.0
                # Closed pad centre at CLOSED_PAD_OFFSET (0.1056 m) above shank midpoint,
                # keeping fingertip strictly above table
                grasp_ee_z = max(float(pos_b[2]) + CLOSED_PAD_OFFSET, TABLE_Z + PAD_TIP_OFFSET_CLOSED + 0.008)
                grasp_ee = np.array([grasp_pt_b[0], grasp_pt_b[1], grasp_ee_z])
                above_ee = np.array([grasp_pt_b[0], grasp_pt_b[1], max(HIGH_TRANSIT_EE_Z, grasp_ee_z + 0.12)])
                q_above, fy_chosen, _, _ = self._solve_top_down_min_yaw(above_ee, base_fy, q_cur, sym_period=math.pi)
                R_grasp = top_down_rot(fy_chosen)
                q_grasp, _, _ = self._solve_ik_bounded(grasp_ee, R_grasp, q_above, q_pref=q_above)
                q_lift, _, _ = self._solve_ik_bounded(above_ee, R_grasp, q_grasp, q_pref=q_above)
            else:
                bolt_yaw = math.atan2(float(bolt_axis_w[1]), float(bolt_axis_w[0]))
                if need_vertical_insert:
                    # Grasp toward head so full shank hangs below fingers
                    axial_off = 0.55 * float(part.head_local_x)
                elif need_tray_standing:
                    # Grasp toward shank tip so head hangs below fingers
                    axial_off = -0.35 * float(part.length)
                else:
                    axial_off = 0.0
                grasp_pt_w = pos_w + axial_off * bolt_axis_w
                grasp_pt_b = _world_to_base(grasp_pt_w)
                # Keep fingertips 4-6 mm above table so closing catches bolt cleanly without slamming table
                grasp_ee_z = max(
                    TABLE_Z + PAD_TIP_OFFSET_CLOSED + 0.003,
                    float(grasp_pt_b[2]) + CLOSED_PAD_OFFSET + 0.020,
                )
                grasp_ee = np.array([grasp_pt_b[0], grasp_pt_b[1], grasp_ee_z])
                above_ee = np.array([grasp_pt_b[0], grasp_pt_b[1], HIGH_TRANSIT_EE_Z])
                base_fy = _wrap_angle(bolt_yaw - 0.5 * math.pi)
                q_above, fy_chosen, _, _ = self._solve_top_down_min_yaw(above_ee, base_fy, q_cur, sym_period=math.pi)
                R_grasp = top_down_rot(fy_chosen)
                q_grasp, _, _ = self._solve_ik_bounded(grasp_ee, R_grasp, q_above, q_pref=q_above)
                q_lift, _, _ = self._solve_ik_bounded(above_ee, R_grasp, q_grasp, q_pref=q_above)

        elif kind == "nut":
            if nut_on_edge:
                self._laying_flat_step = True
                axis_xy = rot_w[:2, 2]
                base_fy = math.atan2(float(axis_xy[1]), float(axis_xy[0]))
                grasp_ee_z = max(float(pos_b[2]) + CLOSED_PAD_OFFSET, TABLE_Z + PAD_TIP_OFFSET_CLOSED + 0.008)
                grasp_ee = np.array([pos_b[0], pos_b[1], grasp_ee_z])
                above_ee = np.array([pos_b[0], pos_b[1], HIGH_TRANSIT_EE_Z])
                q_above, fy_chosen, _, _ = self._solve_top_down_min_yaw(above_ee, base_fy, q_cur, sym_period=math.pi)
                R_grasp = top_down_rot(fy_chosen)
                q_grasp, _, _ = self._solve_ik_bounded(grasp_ee, R_grasp, q_above, q_pref=q_above)
                q_lift, _, _ = self._solve_ik_bounded(above_ee, R_grasp, q_grasp, q_pref=q_above)
            else:
                nut_yaw = math.atan2(float(rot_w[1, 0]), float(rot_w[0, 0]))
                grasp_ee_z = TABLE_Z + PAD_TIP_OFFSET_CLOSED + 0.004
                grasp_ee = np.array([pos_b[0], pos_b[1], grasp_ee_z])
                above_ee = np.array([pos_b[0], pos_b[1], HIGH_TRANSIT_EE_Z])
                q_above, fy_chosen, _, _ = self._solve_top_down_min_yaw(
                    above_ee, nut_yaw, q_cur, sym_period=math.pi / 3.0
                )
                R_grasp = top_down_rot(fy_chosen)
                q_grasp, _, _ = self._solve_ik_bounded(grasp_ee, R_grasp, q_above, q_pref=q_above)
                q_lift, _, _ = self._solve_ik_bounded(above_ee, R_grasp, q_grasp, q_pref=q_above)

        else:  # washer
            # At 60 mm OD width, lowest fingertip is at PAD_TIP_OFFSET_WASHER (0.1337 m).
            # Reference from washer underside (pos_b[2] - 0.5*thickness) so it works on table or fixture block!
            washer_base_z = float(pos_b[2]) - 0.5 * float(part.thickness)
            grasp_ee_z = washer_base_z + PAD_TIP_OFFSET_WASHER + 0.0018
            grasp_ee = np.array([pos_b[0], pos_b[1], grasp_ee_z])
            above_ee = np.array([pos_b[0], pos_b[1], max(HIGH_TRANSIT_EE_Z, grasp_ee_z + 0.12)])
            q_above, fy_chosen, _, _ = self._solve_top_down_min_yaw(above_ee, 0.0, q_cur, sym_period=math.pi / 2.0)
            R_grasp = top_down_rot(fy_chosen)
            q_grasp, _, _ = self._solve_ik_bounded(grasp_ee, R_grasp, q_above, q_pref=q_above)
            q_lift, _, _ = self._solve_ik_bounded(above_ee, R_grasp, q_grasp, q_pref=q_above)

        self._fy_grasp = fy_chosen
        self._waypoints = [
            (q_above, 1.0, "pick", 0, 1.0),
            (q_grasp, 1.0, "pick", 3, 0.65),
            (q_grasp, 0.0, "close", 20, 0.5),
            (q_lift, 0.0, "lift", 0, 0.90),
        ]
        self._wp_idx = 0
        self._wp_hold = 0
        self._wp_steps = 0
        self._stage = "pick"
        self._need_plan = False

    def _plan_place(self, env: TabletopEnv, q_cur: np.ndarray) -> None:
        """Stage 2: plan exact place/insert/seat/lay/drop waypoints using live grasped `part_in_ee`."""
        goal = self._active_goal(env)
        if goal is None:
            self._stage = "done"
            self._waypoints = [(HOME_Q.copy(), 1.0, "done", 10, 1.0)]
            self._wp_idx = 0
            return

        tp = env.task.part(goal.part)
        part = tp.part
        kind = part.shape

        # Measure EXACT held part pose in gripperframe right now!
        ee_p_w = env.data.site_xpos[env.tip].copy()
        ee_R_w = env.data.site_xmat[env.tip].reshape(3, 3).copy()
        part_p_w, part_R_w = env.part_pose(goal.part)
        part_in_ee = ee_R_w.T @ (part_p_w - ee_p_w)
        part_R_in_ee = ee_R_w.T @ part_R_w

        wps: list[tuple[np.ndarray, float, str, int, float]] = []

        if self._laying_flat_step:
            # Lay an on-edge nut or leaning/standing bolt flat on a clear table spot, then re-pick
            drop_xy = np.array([float(part_p_w[0]), min(float(part_p_w[1]) - 0.04, -0.20)])
            drop_part_b = np.array([drop_xy[0], drop_xy[1], TABLE_Z + 0.035])
            q_lay, _, _ = self._solve_horizontal_bolt_bounded(drop_part_b, part_in_ee, q_cur, x_up=True)
            q_up = q_cur.copy()
            wps.extend([
                (q_lay, 0.0, "place", 0, 0.80),
                (q_lay, 1.0, "place", 10, 0.5),
                (q_up, 1.0, "place", 0, 0.95),
            ])
            self._waypoints = wps
            self._wp_idx = 0
            self._wp_hold = 0
            self._wp_steps = 0
            self._stage = "place"
            return

        if not goal.seat and goal.on:
            # Drop washer onto standing bolt (off-fixture)
            pts = env.bolt_points(goal.on)
            base_xy = pts["under_head"][:2]
            tip_z_b = float(pts["tip"][2]) + TABLE_Z
            under_z_b = float(pts["under_head"][2]) + TABLE_Z

            q_p_high, fy_p, _, _ = self._solve_top_down_min_yaw(
                np.array([float(base_xy[0]), float(base_xy[1]), max(HIGH_TRANSIT_EE_Z, tip_z_b + 0.06 + CLOSED_PAD_OFFSET)]),
                self._fy_grasp,
                q_cur,
                sym_period=math.pi,
            )
            R_place = top_down_rot(fy_p)
            p_high = np.array([float(base_xy[0]), float(base_xy[1]), tip_z_b + 0.055]) - R_place @ part_in_ee
            p_mid = np.array([float(base_xy[0]), float(base_xy[1]), tip_z_b + 0.020]) - R_place @ part_in_ee
            p_drop = np.array([float(base_xy[0]), float(base_xy[1]), under_z_b + 0.022]) - R_place @ part_in_ee

            q_p_high, _, _ = self._solve_ik_bounded(p_high, R_place, q_p_high, q_pref=q_p_high)
            q_p_mid, _, _ = self._solve_ik_bounded(p_mid, R_place, q_p_high, q_pref=q_p_high)
            q_p_drop, _, _ = self._solve_ik_bounded(p_drop, R_place, q_p_mid, q_pref=q_p_mid)

            wps.extend([
                (q_p_high, 0.0, "place", 0, 0.90),
                (q_p_mid, 0.0, "place", 2, 0.55),
                (q_p_drop, 0.0, "place", 4, 0.45),
                (q_p_drop, 1.0, "place", 10, 0.5),
                (q_p_high, 1.0, "place", 0, 0.95),
            ])

        else:
            seat = env.seats[goal.seat]
            sx, sy = float(seat.xy[0]), float(seat.xy[1])

            if seat.kind == "tray":
                if kind == "bolt" and goal.pose == "standing":
                    # Stand bolt on its head in tray
                    target_part_z_b = TABLE_Z + float(seat.floor_z) + 0.5 * (part.length + part.head_height) + 0.003
                    if self._bolt_was_standing:
                        q_p_above, fy_p, _, _ = self._solve_top_down_min_yaw(
                            np.array([sx, sy, HIGH_TRANSIT_EE_Z]), self._fy_grasp, q_cur, sym_period=math.pi
                        )
                        R_place = top_down_rot(fy_p)
                        ee_above = np.array([sx, sy, target_part_z_b + 0.10]) - R_place @ part_in_ee
                        ee_place = np.array([sx, sy, target_part_z_b]) - R_place @ part_in_ee
                        q_p_above, _, _ = self._solve_ik_bounded(ee_above, R_place, q_p_above, q_pref=q_p_above)
                        q_p_place, _, _ = self._solve_ik_bounded(ee_place, R_place, q_p_above, q_pref=q_p_above)
                        wps.extend([
                            (q_p_above, 0.0, "place", 0, 0.90),
                            (q_p_place, 0.0, "place", 6, 0.40),
                            (q_p_place, 1.0, "place", 10, 0.5),
                            (q_p_above, 1.0, "place", 0, 0.95),
                        ])
                    else:
                        # Want bolt axis (+X_part = part_R_in_ee[:, 0]) pointing straight DOWN [0, 0, -1]
                        axis_in_ee = part_R_in_ee[:, 0]
                        x_up_for_head_down = float(axis_in_ee[0]) < 0.0
                        hover_part_b = np.array([sx, sy, target_part_z_b + 0.09])
                        place_part_b = np.array([sx, sy, target_part_z_b])

                        q_p_above, app_yaw, _ = self._solve_horizontal_bolt_bounded(
                            hover_part_b, part_in_ee, q_cur, x_up=x_up_for_head_down
                        )
                        R_horiz = _horizontal_bolt_rot(app_yaw, x_up=x_up_for_head_down)
                        ee_place = place_part_b - R_horiz @ part_in_ee
                        q_p_place, _, _ = self._solve_ik_bounded(ee_place, R_horiz, q_p_above, q_pref=q_p_above)
                        # Back out along -Z_ee after releasing so open fingers don't knock the standing bolt
                        ee_back = ee_place - 0.055 * R_horiz[:, 2] + np.array([0.0, 0.0, 0.015])
                        q_p_back, _, _ = self._solve_ik_bounded(ee_back, R_horiz, q_p_place, q_pref=q_p_place)

                        wps.extend([
                            (q_p_above, 0.0, "place", 2, 0.80),
                            (q_p_place, 0.0, "place", 8, 0.35),
                            (q_p_place, 1.0, "place", 10, 0.5),
                            (q_p_back, 1.0, "place", 0, 0.65),
                            (q_p_above, 1.0, "place", 0, 0.95),
                        ])
                else:
                    # Standard tray placement
                    desired_fy = env.fixture_pose.yaw if kind == "bolt" else self._fy_grasp
                    q_p_above, fy_p, _, _ = self._solve_top_down_min_yaw(
                        np.array([sx, sy, HIGH_TRANSIT_EE_Z]), desired_fy, q_cur, sym_period=math.pi
                    )
                    R_place = top_down_rot(fy_p)
                    ee_above = np.array([sx, sy, TABLE_Z + FIXTURE_BLOCK_TOP_Z + 0.08]) - R_place @ part_in_ee
                    ee_place = np.array([sx, sy, TABLE_Z + FIXTURE_TRAY_FLOOR_Z + 0.030]) - R_place @ part_in_ee
                    q_p_above, _, _ = self._solve_ik_bounded(ee_above, R_place, q_p_above, q_pref=q_p_above)
                    q_p_place, _, _ = self._solve_ik_bounded(ee_place, R_place, q_p_above, q_pref=q_p_above)
                    wps.extend([
                        (q_p_above, 0.0, "place", 0, 0.95),
                        (q_p_place, 0.0, "place", 2, 0.65),
                        (q_p_place, 1.0, "place", 10, 0.5),
                        (q_p_above, 1.0, "place", 0, 0.95),
                    ])

            elif seat.kind == "hex_pocket":
                # Exact nut flat alignment: in top_down_rot(fy), world angle of part +X is (fy + pi/2) - alpha
                nut_x_in_ee = part_R_in_ee[:, 0]
                alpha = math.atan2(float(nut_x_in_ee[1]), float(nut_x_in_ee[0]))
                desired_fy = _wrap_angle(seat.flat_normal_yaw + alpha - 0.5 * math.pi)

                q_p_above, fy_p, _, _ = self._solve_top_down_min_yaw(
                    np.array([sx, sy, HIGH_TRANSIT_EE_Z]), desired_fy, q_cur, sym_period=math.pi / 3.0
                )
                R_place = top_down_rot(fy_p)
                hover_z_b = TABLE_Z + FIXTURE_BLOCK_TOP_Z + 0.028
                place_z_b = TABLE_Z + float(seat.floor_z) + 0.5 * float(part.thickness) + 0.004

                ee_above = np.array([sx, sy, TABLE_Z + FIXTURE_BLOCK_TOP_Z + 0.11]) - R_place @ part_in_ee
                ee_hover = np.array([sx, sy, hover_z_b]) - R_place @ part_in_ee
                ee_place = np.array([sx, sy, place_z_b]) - R_place @ part_in_ee

                q_p_above, _, _ = self._solve_ik_bounded(ee_above, R_place, q_p_above, q_pref=q_p_above)
                q_p_hover, _, _ = self._solve_ik_bounded(ee_hover, R_place, q_p_above, q_pref=q_p_above)
                q_p_place, _, _ = self._solve_ik_bounded(ee_place, R_place, q_p_hover, q_pref=q_p_hover)
                wps.extend([
                    (q_p_above, 0.0, "place", 0, 0.90),
                    (q_p_hover, 0.0, "place", 2, 0.55),
                    (q_p_place, 0.0, "place", 4, 0.40),
                    (q_p_place, 1.0, "place", 10, 0.5),
                    (q_p_above, 1.0, "place", 0, 0.95),
                ])

            elif seat.kind == "hole_vertical":
                if kind == "washer":
                    q_p_above, fy_p, _, _ = self._solve_top_down_min_yaw(
                        np.array([sx, sy, HIGH_TRANSIT_EE_Z]), self._fy_grasp, q_cur, sym_period=math.pi
                    )
                    R_place = top_down_rot(fy_p)
                    ee_above = np.array([sx, sy, TABLE_Z + FIXTURE_BLOCK_TOP_Z + 0.10]) - R_place @ part_in_ee
                    ee_hover = np.array([sx, sy, TABLE_Z + FIXTURE_BLOCK_TOP_Z + 0.025]) - R_place @ part_in_ee
                    ee_place = np.array([sx, sy, TABLE_Z + FIXTURE_BLOCK_TOP_Z + 0.5 * part.thickness + 0.0015]) - R_place @ part_in_ee
                    q_p_above, _, _ = self._solve_ik_bounded(ee_above, R_place, q_p_above, q_pref=q_p_above)
                    q_p_hover, _, _ = self._solve_ik_bounded(ee_hover, R_place, q_p_above, q_pref=q_p_above)
                    q_p_place, _, _ = self._solve_ik_bounded(ee_place, R_place, q_p_hover, q_pref=q_p_hover)
                    wps.extend([
                        (q_p_above, 0.0, "place", 0, 0.90),
                        (q_p_hover, 0.0, "place", 2, 0.55),
                        (q_p_place, 0.0, "place", 6, 0.30),
                        (q_p_place, 1.0, "place", 10, 0.5),
                        (q_p_above, 1.0, "place", 0, 0.95),
                    ])
                else:
                    # Vertical bolt insertion (head UP): want bolt axis (+X_part) pointing straight UP [0, 0, +1]
                    axis_in_ee = part_R_in_ee[:, 0]
                    x_up = float(axis_in_ee[0]) >= 0.0
                    washer_h = env.task.part(goal.on).part.thickness if goal.on else 0.0
                    rest_z_w = float(seat.top_z) + washer_h if goal.on else float(seat.top_z) - env.head_sink(part, seat)
                    seated_part_z_w = rest_z_w - float(part.under_head_x)

                    # Hover: shank tip 22 mm above bore mouth (or washer top)
                    hover_part_z_b = TABLE_Z + float(seat.top_z) + washer_h - float(part.tip_x) + 0.022
                    # Insert: lower until bolt head bearing face is only 14 mm above rest_z
                    # (so fingers stay above block top while 85%+ of shank is guided inside the bore!)
                    insert_part_z_b = TABLE_Z + seated_part_z_w + 0.014

                    hover_part_b = np.array([sx, sy, hover_part_z_b])
                    insert_part_b = np.array([sx, sy, insert_part_z_b])

                    q_p_above, app_yaw, _ = self._solve_horizontal_bolt_bounded(
                        hover_part_b, part_in_ee, q_cur, x_up=x_up
                    )
                    R_horiz = _horizontal_bolt_rot(app_yaw, x_up=x_up)
                    ee_insert = insert_part_b - R_horiz @ part_in_ee
                    q_p_insert, _, _ = self._solve_ik_bounded(ee_insert, R_horiz, q_p_above, q_pref=q_p_above)

                    # Retract cleanly backward along -Z_ee and up
                    ee_retract = ee_insert - 0.045 * R_horiz[:, 2] + np.array([0.0, 0.0, 0.05])
                    q_p_retract, _, _ = self._solve_ik_bounded(ee_retract, R_horiz, q_p_insert, q_pref=q_p_above)

                    wps.extend([
                        (q_p_above, 0.0, "place", 3, 0.80),
                        (q_p_insert, 0.0, "place", 4, 0.45),
                        (q_p_insert, 1.0, "place", 10, 0.5),
                        (q_p_retract, 1.0, "place", 0, 0.80),
                        (q_p_above, 1.0, "place", 0, 0.95),
                    ])

        self._waypoints = wps
        self._wp_idx = 0
        self._wp_hold = 0
        self._wp_steps = 0
        self._stage = "place"

    # ------------------------------------------------------------------
    # Control Step
    # ------------------------------------------------------------------

    def act(self, env: TabletopEnv, obs: RawObs) -> JointDelta:
        """Compute one safe `JointDelta` step and update subtask/target metadata."""
        q_meas = np.asarray(obs.joint_pos, dtype=np.float64)
        gripper_meas = float(obs.gripper)

        # Advance goal index if current goal is already satisfied and we're ready to plan
        while self._goal_idx < len(env.task.goals) and self._need_plan:
            if env._goal_ok(env.task.goals[self._goal_idx]):
                self._goal_idx += 1
                self._retries = 0
                self._recovering = False
            else:
                break

        if self._need_plan:
            self._plan_pick(env, q_meas)

        if self._wp_idx >= len(self._waypoints):
            if self._stage == "pick":
                # Pick + lift finished -> now plan exact placement using live grasped part_in_ee!
                self._plan_place(env, q_meas)
            elif self._laying_flat_step:
                # Just laid an on-edge nut / leaning bolt flat -> now pick it lying flat
                self._laying_flat_step = False
                self._need_plan = True
                self._plan_pick(env, q_meas)
            else:
                goal = self._active_goal(env)
                if goal is not None and env._goal_ok(goal):
                    self._goal_idx += 1
                    self._retries = 0
                    self._recovering = False
                    self._need_plan = True
                    self._plan_pick(env, q_meas)
                elif goal is not None and self._retries < 3:
                    self._retries += 1
                    self._recovering = True
                    self._need_plan = True
                    self._plan_pick(env, q_meas)
                else:
                    self._update_goal_labels(env, "done")
                    return JointDelta(values=(0.0,) * 6, gripper=1.0)

        q_goal, grip_cmd, phase, hold_req, speed_scale = self._waypoints[self._wp_idx]
        self._update_goal_labels(env, phase)

        diff = q_goal - self._q_target
        max_target_err = float(np.max(np.abs(diff)))
        max_meas_err = float(np.max(np.abs(q_goal - q_meas)))

        self._wp_steps += 1
        arrived = (max_target_err < 0.004 and max_meas_err < 0.025) or self._wp_steps > 140

        if arrived:
            self._wp_hold += 1
            if self._wp_hold > hold_req:
                # Gripper stall check immediately after closing on part
                if phase == "close" and gripper_meas <= GRIPPER_STALL_THRESH:
                    self._retries += 1
                    self._recovering = True
                    self._stage = "place"  # trigger retry at end of waypoint list
                    self._need_plan = True
                    self._wp_idx = len(self._waypoints)
                    return JointDelta(values=(0.0,) * 6, gripper=1.0)
                if phase == "close":
                    self._recovering = False

                self._wp_idx += 1
                self._wp_hold = 0
                self._wp_steps = 0
                if self._wp_idx < len(self._waypoints):
                    q_goal, grip_cmd, phase, hold_req, speed_scale = self._waypoints[self._wp_idx]
                    self._update_goal_labels(env, phase)
                    diff = q_goal - self._q_target
                elif self._stage == "pick":
                    # Immediately transition to place planning on next step
                    self._plan_place(env, q_meas)
                    q_goal, grip_cmd, phase, hold_req, speed_scale = self._waypoints[self._wp_idx]
                    self._update_goal_labels(env, phase)
                    diff = q_goal - self._q_target

        dq = self._clamp_safe_step(self._q_target, diff, speed_scale=speed_scale)
        self._q_target = np.clip(self._q_target + dq, EXPERT_JOINT_LOW, EXPERT_JOINT_HIGH)
        return JointDelta(values=tuple(float(v) for v in dq), gripper=float(grip_cmd))


# ---------------------------------------------------------------------------
# Local Verification CLI (`python -m modal_rc.expert`)
# ---------------------------------------------------------------------------


def run_episode(
    task: str | TableTask,
    seed: int,
    expert: PrivilegedExpert,
    render: bool = False,
    max_steps: int = 1200,
) -> dict[str, Any]:
    """Run one episode of `PrivilegedExpert` on `task` at `seed` and return score summary."""
    env = TabletopEnv(task)
    env.render = render
    obs = env.reset(seed)
    expert.reset(env)

    subtasks_seen: list[str] = []
    res = None
    for _ in range(max_steps):
        action = expert.act(env, obs)
        st = expert.current_subtask
        if st and (not subtasks_seen or subtasks_seen[-1] != st):
            subtasks_seen.append(st)
        res = env.step(action)
        obs = res.obs
        if res.done:
            break

    assert res is not None
    return {
        "task_id": env.task.task_id,
        "seed": seed,
        "success": bool(res.success),
        "score": float(res.score),
        "steps": int(env.step_count),
        "subtasks": subtasks_seen,
        "safety_peaks": dict(env.safety_peaks),
        "violations": list(env.last_eval.violations) if env.last_eval else [],
    }


def _main() -> None:
    kin = ArmKinematics()
    expert = PrivilegedExpert(kin=kin)

    # 1. Validate all 4 hidden-pattern specs via TableTask.from_json
    hidden_tasks = build_hidden_tasks()
    print(f"Validated {len(hidden_tasks)} HIDDEN_PATTERN_SPECS: {list(hidden_tasks.keys())}")

    # 2. Run required public verification tasks + all 4 hidden-pattern tasks
    suite: list[tuple[str | TableTask, int]] = [
        ("bolt_to_tray", 0),
        ("bolt_to_tray", 1),
        ("bolt_and_nut_to_fixture", 0),
        (hidden_tasks["hidden_washer_bolt_stack"], 0),
        (hidden_tasks["hidden_washer_on_standing_bolt"], 0),
        (hidden_tasks["hidden_stand_bolt_tray"], 0),
        (hidden_tasks["hidden_m24_m36_match"], 0),
    ]

    results: list[dict[str, Any]] = []
    for task, seed in suite:
        r = run_episode(task, seed, expert, render=False)
        results.append(r)
        print(
            f"[{r['task_id']} seed={r['seed']}] "
            f"success={r['success']} score={r['score']:.3f} steps={r['steps']} "
            f"subtasks={r['subtasks']} violations={r['violations']}"
        )

    n_ok = sum(1 for r in results if r["success"])
    mean_score = sum(r["score"] for r in results) / max(len(results), 1)
    print(f"\nSummary: {n_ok}/{len(results)} succeeded ({100.0 * n_ok / len(results):.1f}%), mean score={mean_score:.3f}")


if __name__ == "__main__":
    _main()
