"""The shared policy's protective-stop checks, applied to the actions Tika's policy returns.

Same three checks as policy/rc_v1/strategy.py Mover._safe, with its constants and its kinematics module:
  * the flange speed implied by the whole command lead (commanded target minus measured joints) stays
    under FLANGE_SPEED_CAP
  * joints 1 and 3 stay inside J1_RANGE / J3_RANGE
  * no joint origin is commanded outside the safety box (the step is shrunk, else held)

One deliberate difference, the speed model. Mover._safe takes the arm to cover the whole lead in one
control step (speed = lead / 50 ms): right for a policy that re-plans every step from the measured
joints, but the engine's arm servo follows a moving command about SERVO_LAG behind (kv / kp of the
shoulder joints in robot.xml, 0.12 s), so a steady 0.44 m/s move, which his planner already limits
itself to and which trips nothing, carries a 75 mm lead that the one-step model would read as 1.5 m/s
and throttle to a third. Here the predicted flange speed is lead / (SERVO_LAG + 50 ms): unchanged for
steady motion under the cap, and a command that has piled up against a blocked arm is pulled back
before the arm can snap to it.

His policy answers with chunks of up to 16 joint deltas that the engine plays without looking again, so
inside a chunk the measured joints are predicted with the same first-order lag. When nothing is over a
limit the action passes through untouched, bit for bit.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from .rc_v1.kinematics import Kinematics
from .rc_v1.strategy import BOX_BODIES, BOX_HI, BOX_LO, CONTROL_DT, FLANGE_SPEED_CAP, J1_RANGE, J3_RANGE

MAX_DELTA = 0.05          # rad per control step: the engine's own clamp
SERVO_LAG = 0.12          # s: how far the arm trails a moving command (kv / kp, shoulder joints)
CHANGED = 1e-6
MAX_EPISODES = 8


class SafetyFilter:
    def __init__(self) -> None:
        self.kin = Kinematics()                      # its own model: never touches the shared policy's state
        self.flange = self.kin.model.body("tool0").id
        self.box_ids = [self.kin.model.body(name).id for name in BOX_BODIES]
        self.answered: dict[str, tuple[int, dict[str, Any], int, np.ndarray]] = {}

    def _safe(self, q: np.ndarray, dq: np.ndarray, base: np.ndarray) -> np.ndarray:
        kin = self.kin
        nxt = base + dq
        nxt[0] = np.clip(nxt[0], *J1_RANGE)
        nxt[2] = np.clip(nxt[2], *J3_RANGE)
        kin.set_joints(q)
        jp = np.zeros((3, kin.model.nv))
        kin.mj.mj_jacBody(kin.model, kin.data, jp, None, self.flange)
        lead = nxt - q
        speed = float(np.linalg.norm(jp[:, :6] @ lead)) / (SERVO_LAG + CONTROL_DT)
        if speed > FLANGE_SPEED_CAP:
            lead = lead * (FLANGE_SPEED_CAP / speed)
        dq_out = np.clip(q + lead - base, -MAX_DELTA, MAX_DELTA)
        if float(np.max(np.abs(dq_out - dq))) <= CHANGED:
            dq_out = dq.copy()                       # nothing to correct: hand back his numbers exactly
        # Never command a pose with a joint origin outside the safety box: shrink the step, else hold.
        # A command that is already outside (it never is when every step came through here) may only move inwards.
        before = self._box_margin(base)
        for scale in (1.0, 0.5, 0.25):
            margin = self._box_margin(base + scale * dq_out)
            if margin >= 0.0 or margin > before:
                return scale * dq_out
        return np.zeros(6)

    def _follow(self, q: np.ndarray, command: np.ndarray) -> np.ndarray:
        """How far the arm is predicted to move in one control step: the first-order lag, and never faster
        than the speed cap (an arm that is being held back must not be predicted to have caught up)."""
        move = (command - q) * (CONTROL_DT / (SERVO_LAG + CONTROL_DT))
        self.kin.set_joints(q)
        jp = np.zeros((3, self.kin.model.nv))
        self.kin.mj.mj_jacBody(self.kin.model, self.kin.data, jp, None, self.flange)
        speed = float(np.linalg.norm(jp[:, :6] @ move)) / CONTROL_DT
        return move if speed <= FLANGE_SPEED_CAP else move * (FLANGE_SPEED_CAP / speed)

    def _box_margin(self, joints: np.ndarray) -> float:
        """Smallest distance (m) of the joint origins inside the box at `joints`; negative when one is outside."""
        self.kin.set_joints(joints)
        pos = self.kin.data.xpos[self.box_ids]
        return float(min((pos - BOX_LO).min(), (BOX_HI - pos).min()))

    def apply(self, ep_id: str, obs: dict[str, Any], action: dict[str, Any],
              believed: np.ndarray) -> tuple[dict[str, Any], int, np.ndarray]:
        """(filtered action, sub-steps changed, commanded target after it). `believed` is the commanded
        target his planner holds after producing `action` (its q_target): the command before the action
        is that minus the action's own deltas, so an untouched action leaves both in agreement."""
        step = int(obs.get("step", 0))
        seen = self.answered.get(ep_id)
        if seen is not None and seen[0] == step:     # a repeated request: the same answer
            return seen[1], seen[2], seen[3]
        q = np.asarray(obs["proprio"]["joint_pos"], float)
        chunk = action.get("type") == "action_chunk"
        subs = list(action["actions"]) if chunk else [action]
        wanted = [np.clip(np.asarray(sub["values"], float), -MAX_DELTA, MAX_DELTA) for sub in subs]
        command = np.asarray(believed, float) - np.sum(wanted, axis=0)
        predicted, out, changed = q.copy(), [], 0
        for sub, dq in zip(subs, wanted):
            safe = self._safe(predicted, dq, command)
            touched = float(np.max(np.abs(safe - dq))) > CHANGED
            changed += int(touched)
            command = command + safe
            predicted = predicted + self._follow(predicted, command)
            out.append({**sub, "values": [float(v) for v in safe]} if touched else sub)
        filtered = action if not changed else ({"type": "action_chunk", "actions": out} if chunk else out[0])
        self.answered[ep_id] = (step, filtered, changed, command)
        while len(self.answered) > MAX_EPISODES:
            self.answered.pop(next(iter(self.answered)))
        return filtered, changed, command
