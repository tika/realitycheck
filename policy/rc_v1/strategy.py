"""Stage-by-stage motion, one action per control step, safe under the always-on protective stop.

Stages follow Keanu's PR #7 executor (approach, descend, close, lift, carry, lower, release, retreat),
with three changes found by testing (natalie/perception):
  * release when lowering stalls a few cm short (the held part already touching down) instead of aborting
  * the flange (tool0) speed is capped well under the 0.6 m/s protective stop (contestants/SAFETY.md)
  * joints 1 and 3 are kept inside their protective-stop ranges
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .kinematics import Kinematics

CONTROL_DT = 0.05
FLANGE_SPEED_CAP = 0.45          # m/s implied by the command lead; the stop is 0.6 m/s on any 5 ms substep
J1_RANGE = (math.radians(-258 + 6), math.radians(-78 - 6))
J3_RANGE = (math.radians(-160 + 8), math.radians(-30 - 8))
# Safety box on every UR joint origin, robot base frame (contestants/SAFETY.md), with a 2 cm margin.
BOX_LO = np.array([-0.50, -0.60, -0.20]) + 0.02
BOX_HI = np.array([0.95, 0.45, np.inf]) - np.array([0.02, 0.02, 0.0])
BOX_BODIES = ("shoulder_link", "upper_arm_link", "forearm_link", "wrist_1_link", "wrist_2_link", "wrist_3_link", "tool0")
REACHED = 0.004                  # metres
TURNED = 0.05                    # radians
GRIPPER_STILL = 0.002
GRIPPER_STILL_STEPS = 4
TABLE_CLEARANCE = 0.003
HOVER_Z = 0.16
RELEASE_Z = 0.07
RELEASE_OPENING = 0.4
RELEASE_MARGIN = 0.15            # the tray release opens at least this far past the held opening (a 60 mm washer
                                 # is held at ~0.43: opening to 0.4 kept it in the hand until the final wait stage)
STALL_RELEASE = 0.03             # lowering that ends this close to its target lets go anyway
# Open-loop chunks (natalie/chunked-moves, RC_CHUNK_MOVES=1): on a free-space stage (no contact expected, nothing
# to look at until it ends) the Mover plans the next steps itself and the policy answers them as one action_chunk.
# The measured joints are predicted with the servo's lag (servoj 0.1 s lookahead: about 40% of the command's lead
# closes per 50 ms step) and every element goes through the same _safe as in closed loop on the predicted joints
# (lead cap, J1/J3 margins, safety box on the command), so a chunk follows the closed-loop trajectory; on top, each
# element's own flange step is capped at CHUNK_SPEED_CAP. A chunk never takes a stage's first step (targets resolve
# on measured joints), stops CHUNK_STOP_DIST before the stage's end (the stage ends, and the next starts, on
# measured joints) and stops before any step the box or the J1/J3 margins would change. When the arm is found off
# the prediction at the next call by more than CHUNK_PRED_TOL (contact, a lagging arm), the rest of that stage runs
# closed loop.
FREE_STAGES = frozenset(("approach", "home", "lift", "carry", "transfer", "held-look", "bolt-look", "ring-search",
                         "ring-top"))
CHUNK_SPEED_CAP = 0.35           # m/s, the commanded flange speed of any chunk element
CHUNK_SERVO_GAIN = 0.4           # fraction of the command's lead the arm is predicted to close per step
CHUNK_STOP_DIST = 0.02           # metres to go at which the chunk ends (the stage's end runs closed loop)
CHUNK_PRED_TOL = 0.01            # metres: flange off its predicted place at the next call -> stage closed loop
# RC_CHUNK_WAITS=1: the rest of a waiting stage (WAIT_STAGES, ends on a step count: the arm parked at hover after a
# release while the hand opens) goes as one chunk of zero steps once the arm has reached the stage's pose and
# settled on its command. The way up to that pose stays one step per call.
CHUNK_WAITS = __import__("os").environ.get("RC_CHUNK_WAITS", "0") == "1"
WAIT_STAGES = frozenset(("wait", "retreat", "lay-wait"))
WAIT_LEAD_SPEED = 0.05           # m/s: the arm counts as settled on its command below this implied lead


@dataclass
class Stage:
    """One motion stage. `target` and `rotation` may be callables f(kin, q, log) -> value, resolved when
    the stage starts, so a stage can depend on where the previous one ended (log: finished stages, each
    {stage, steps, mm_to_go, end, grip_point}). The runner applies the speed and joint safety."""
    name: str
    target: object               # world grip-point target (xyz) or callable
    rotation: object             # tool frame target (3x3) or callable
    gripper: float               # 1 open .. 0 closed
    limit: int                   # most steps
    ends_on: str                 # "reached" | "still" | "count"


def tool_rotation(axis_xy, current: np.ndarray) -> np.ndarray:
    """Tool pointing straight down, fingers closing across `axis_xy` (the nearer of the two turns)."""
    axis = np.asarray(axis_xy, float)
    axis = axis / np.linalg.norm(axis)
    closing = np.array([-axis[1], axis[0], 0.0])
    if closing @ current[:, 1] < 0:
        closing = -closing
    down = np.array([0.0, 0.0, -1.0])
    return np.column_stack((np.cross(closing, down), closing, down))


def at(xy, z: float) -> np.ndarray:
    return np.array([xy[0], xy[1], z], float)


class Mover:
    """Runs stages: call `action(joints, opening)` once per control step."""

    def __init__(self, kin: Kinematics):
        self.kin = kin
        self.stages: list[Stage] = []
        self.i = 0
        self.steps = 0
        self.still = 0
        self.last_opening = None
        self.log: list[dict] = []
        self.flange = kin.model.body("tool0").id
        self.box_ids = [kin.model.body(n).id for n in BOX_BODIES]
        self.after_lift = None   # optional callable(opening) -> bool: False drops the rest (empty grasp)
        self.box_holds = 0
        self.chunk_pred = None   # (stage index, predicted joints at the next call) after an open-loop chunk
        self.chunk_off = -1      # stage index found off the prediction: it runs closed loop
        self.chunk_stats = {"chunks": 0, "steps": 0, "off_prediction": 0, "max_pred_err_mm": 0.0}

    def load(self, stages: list[Stage]) -> None:
        self.stages, self.i, self.steps, self.still, self.last_opening = list(stages), 0, 0, 0, None
        self.chunk_pred, self.chunk_off = None, -1   # stage indices start again

    @property
    def done(self) -> bool:
        return self.i >= len(self.stages)

    def _finish(self, distance: float, why: str) -> None:
        st = self.stages[self.i]
        if st.name == "lift" and self.after_lift is not None and not self.after_lift(self.last_opening or 1.0):
            self.log.append({"stage": "lift", "steps": self.steps, "end": "empty-grasp"})
            self.stages = self.stages[: self.i]            # nothing in the hand: stop this plan
            return
        self.log.append({"stage": st.name, "steps": self.steps, "mm_to_go": round(distance * 1000, 1), "end": why,
                         "grip_point": [round(float(v), 4) for v in self.kin.grip_point(self.last_opening or 1.0)]})
        self.i += 1
        self.steps, self.still, self.last_opening = 0, 0, None

    def _safe(self, q: np.ndarray, dq: np.ndarray, q_cmd: np.ndarray | None) -> np.ndarray:
        """Bound the flange speed implied by the whole command, not just this step's delta.

        The engine's commanded target is HOME plus every delta sent. If the arm is blocked (a part pressed
        on the table), deltas pile up in the command and the arm snaps to it when it frees: a speed stop.
        So the next command may lead the measured joints by at most what keeps the flange under the cap."""
        kin = self.kin
        base = q if q_cmd is None else q_cmd
        nxt = base + dq
        nxt[0] = np.clip(nxt[0], *J1_RANGE)
        nxt[2] = np.clip(nxt[2], *J3_RANGE)
        kin.set_joints(q)
        jp = np.zeros((3, kin.model.nv))
        kin.mj.mj_jacBody(kin.model, kin.data, jp, None, self.flange)
        lead = nxt - q                                   # where the servo will drive the arm next
        speed = float(np.linalg.norm(jp[:, :6] @ lead)) / CONTROL_DT
        if speed > FLANGE_SPEED_CAP:
            lead = lead * (FLANGE_SPEED_CAP / speed)
        nxt = q + lead
        dq_out = np.clip(nxt - base, -0.05, 0.05)
        # Never command a pose with a joint origin outside the safety box: shrink the step, else hold.
        for scale in (1.0, 0.5, 0.25, 0.0):
            cand = base + scale * dq_out
            kin.set_joints(cand)
            pos = kin.data.xpos[self.box_ids]          # robot model frame = base frame
            if np.all(pos >= BOX_LO) and np.all(pos <= BOX_HI):
                if scale < 1.0:
                    self.box_holds += 1
                return scale * dq_out
        self.box_holds += 1
        return np.zeros(6)

    def lead_speed(self, q: np.ndarray, lead: np.ndarray) -> float:
        """Flange speed (m/s) if the arm closed `lead` (joints) in one control step."""
        kin = self.kin
        kin.set_joints(q)
        jp = np.zeros((3, kin.model.nv))
        kin.mj.mj_jacBody(kin.model, kin.data, jp, None, self.flange)
        return float(np.linalg.norm(jp[:, :6] @ lead)) / CONTROL_DT

    def _flange_step(self, q: np.ndarray, d: np.ndarray) -> float:
        """Flange displacement (m) of joint step `d` at joints `q` (linearised)."""
        return self.lead_speed(q, d) * CONTROL_DT

    def _box_ok(self, cand: np.ndarray) -> bool:
        self.kin.set_joints(cand)
        pos = self.kin.data.xpos[self.box_ids]
        return bool(np.all(pos >= BOX_LO) and np.all(pos <= BOX_HI))

    def plan_chunk(self, q, opening: float, q_cmd, kmax: int, moves: bool = True) -> list[tuple[np.ndarray, float]]:
        """Up to `kmax` more steps of the current stage, planned open loop (see FREE_STAGES above), to follow the
        step `action()` just returned. `q` is the measured joints that step was planned on and `q_cmd` the command
        after it. Empty when the stage is not a free-space move or the arm was off the last chunk's prediction.
        The planned steps count as taken (the stage's step count moves on)."""
        stats = self.chunk_stats
        pred, self.chunk_pred = self.chunk_pred, None
        if kmax < 1 or self.done:
            return []
        st = self.stages[self.i]
        q = np.asarray(q, float)
        if pred is not None and pred[0] == self.i:
            err = self._flange_step(q, q - pred[1])
            stats["max_pred_err_mm"] = max(stats["max_pred_err_mm"], round(1000 * err, 1))
            if err > CHUNK_PRED_TOL:
                stats["off_prediction"] += 1
                self.chunk_off = self.i          # off the prediction: this stage goes on closed loop
        if (CHUNK_WAITS and st.name in WAIT_STAGES and st.ends_on == "count" and self.steps >= 1
                and not callable(st.target) and not callable(st.rotation)):
            _dq, dist, turn = self.kin.step_towards(q, opening, st.target, st.rotation)
            n = min(kmax, st.limit - self.steps)
            if (n >= 1 and dist < REACHED and turn < TURNED
                    and self.lead_speed(q, np.asarray(q_cmd, float) - q) < WAIT_LEAD_SPEED):
                self.steps += n
                stats["wait_chunks"] = stats.get("wait_chunks", 0) + 1
                return [(np.zeros(6), st.gripper)] * n
            return []
        if (not moves or st.name not in FREE_STAGES or st.ends_on != "reached" or self.steps < 1
                or self.chunk_off == self.i or callable(st.target) or callable(st.rotation)):
            return []
        qc = np.asarray(q_cmd, float).copy()
        qp = q + CHUNK_SERVO_GAIN * (qc - q)     # predicted joints when the next element applies
        out, steps, holds = [], self.steps, self.box_holds
        while len(out) < kmax and steps < st.limit:
            dq, dist, _turn = self.kin.step_towards(qp, opening, st.target, st.rotation)
            if dist < CHUNK_STOP_DIST:
                break
            want = qc + dq
            if not (J1_RANGE[0] <= want[0] <= J1_RANGE[1] and J3_RANGE[0] <= want[2] <= J3_RANGE[1]):
                break                             # a margin would clip this step: closed loop from here
            d = self._safe(qp, dq.copy(), qc)
            if self.box_holds != holds:           # the box would shorten this step: closed loop from here
                self.box_holds = holds
                break
            step_m = self._flange_step(qc, d)
            if step_m > CHUNK_SPEED_CAP * CONTROL_DT:
                d = d * (CHUNK_SPEED_CAP * CONTROL_DT / step_m)
                if not self._box_ok(qc + d):
                    break
            out.append((d, st.gripper))
            steps += 1
            qc = qc + d
            qp = qp + CHUNK_SERVO_GAIN * (qc - qp)   # predicted joints when the next step applies
        self.steps = steps
        self.last_opening = opening
        if out:
            self.chunk_pred = (self.i, qp)
            stats["chunks"] += 1
            stats["steps"] += len(out)
        return out

    def action(self, q, opening: float, q_cmd=None) -> tuple[np.ndarray, float] | None:
        """Joint deltas and gripper target for this step, or None when every stage is finished.
        `q_cmd` is the engine's commanded target (HOME + every delta sent), tracked by the caller."""
        q = np.asarray(q, float)
        q_cmd = None if q_cmd is None else np.asarray(q_cmd, float)
        while not self.done:
            st = self.stages[self.i]
            if self.steps == 0:  # resolve lazily computed targets when the stage starts
                if callable(st.target):
                    st.target = np.asarray(st.target(self.kin, q, self.log), float)
                if callable(st.rotation):
                    st.rotation = np.asarray(st.rotation(self.kin, q, self.log), float)
            dq, dist, turn = self.kin.step_towards(q, opening, st.target, st.rotation)
            moved = None if self.last_opening is None else abs(opening - self.last_opening)
            self.still = self.still + 1 if moved is not None and moved < GRIPPER_STILL else 0
            self.last_opening = opening
            if st.ends_on == "reached" and dist < REACHED and turn < TURNED:
                self._finish(dist, "reached")
                continue
            if st.ends_on == "still" and self.still >= GRIPPER_STILL_STEPS:
                self._finish(dist, "still")
                continue
            if self.steps >= st.limit:
                if st.ends_on == "reached" and not (st.name == "lower" and dist < STALL_RELEASE):
                    self._finish(dist, "timeout")
                    self.stages = self.stages[: self.i]  # stop: acting on from a wrong pose does harm
                    return None
                self._finish(dist, "stalled-release" if st.name == "lower" else "count")
                continue
            self.steps += 1
            return self._safe(q, dq, q_cmd), st.gripper
        return None


def pick_stages(kin: Kinematics, q, pinch_xy, axis_xy) -> list[Stage]:
    kin.set_joints(q)
    rot = tool_rotation(axis_xy, kin.rotation())
    grasp_z = TABLE_CLEARANCE + kin.pad_half_height()
    return [Stage("approach", at(pinch_xy, HOVER_Z), rot, 1.0, 200, "reached"),
            Stage("descend", at(pinch_xy, grasp_z), rot, 1.0, 110, "reached"),
            Stage("close", at(pinch_xy, grasp_z), rot, 0.0, 120, "still"),
            Stage("lift", at(pinch_xy, HOVER_Z), rot, 0.0, 90, "reached")]


def place_in_tray_stages(kin: Kinematics, q, grasp_rot: np.ndarray, tray_xy, tray_axis_xy,
                         held_opening: float | None = None) -> list[Stage]:
    kin.set_joints(q)
    rot = tool_rotation(tray_axis_xy, grasp_rot)
    release = RELEASE_OPENING if held_opening is None else min(1.0, max(RELEASE_OPENING, held_opening + RELEASE_MARGIN))
    return [Stage("carry", at(tray_xy, HOVER_Z), rot, 0.0, 220, "reached"),
            Stage("lower", at(tray_xy, RELEASE_Z), rot, 0.0, 90, "reached"),
            Stage("release", at(tray_xy, RELEASE_Z), rot, release, 120, "still"),
            Stage("retreat", at(tray_xy, HOVER_Z), rot, release, 80, "count"),
            Stage("wait", at(tray_xy, HOVER_Z), rot, 1.0, 80, "count")]
