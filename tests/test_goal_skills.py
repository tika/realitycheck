"""rc_v1 per-goal skills (policy/rc_v1/goal_skills.py) with a fake controller: no weights, no simulator.

Checks that a skill takes only the goal it wants, that done moves rc_v1 on to the next goal, and that an
abstain, a raise, a missed grasp, a nut left on its edge, a stall or the step budget give the goal back to
rc_v1's own skill (open, lift, home, then rc_v1's look), with every answer a valid joint_delta.
  ~/Desktop/hackathons/rc-venv/bin/python tests/test_goal_skills.py
"""
from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from policy.rc_v1 import goal_skills as gs  # noqa: E402
from policy.rc_v1.geometry import CELL  # noqa: E402
from policy.rc_v1.instructions import parse_goals  # noqa: E402
from policy.rc_v1.kinematics import Kinematics  # noqa: E402
from policy.rc_v1.policy import EpisodeState, NataliePolicyV1, supported  # noqa: E402
from policy.rc_v1.strategy import Mover  # noqa: E402

HOME = np.asarray(CELL["home_q"], float)
KIN = Kinematics()


class FakeController:
    """survey (2 steps) -> estimate -> approach (3) -> pick (3) -> place (3) -> done; misbehaves as asked."""

    def __init__(self, mode="ok"):
        self.mode = mode
        self.vision = SimpleNamespace(predict=self._predict)

    def _predict(self, bgr, q):
        if self.mode == "vision_raises":
            raise ValueError("Fixture not visible in wrist survey")
        seat = (2.0, 0.0) if self.mode == "seat_off_table" else (0.75, 0.05)
        return np.array([0.6, -0.2]), self.mode == "edge", 0.3, np.array(seat), 0.0

    def reset(self):
        self.phase, self.n, self.command = "survey", 0, HOME.copy()
        self.part = SimpleNamespace(part_id="nut_m36", pose="lying")

    def action(self, q, opening, estimate):
        self.n += 1
        if self.mode == "stall":
            return np.zeros(6), 1.0
        if self.phase == "survey" and self.n >= 2:
            est = estimate()
            self.part.pose = "on_edge" if est[1] else "lying"
            self.phase = "done" if est[1] else "approach"
            self.n = 0
        elif self.phase == "approach" and self.n >= 3:
            self.phase, self.n = "pick", 0
            if self.mode == "raise":
                raise RuntimeError("controller boom")
        elif self.phase == "pick" and self.n >= 3:
            self.phase, self.n = "place", 0
        elif self.phase == "place" and self.n >= 3:
            self.phase = "done"
        return np.array([0.001, 0, 0, 0, 0, 0]), 0.0 if self.phase in ("pick", "place") else 1.0


def policy_with(mode):
    p = NataliePolicyV1.__new__(NataliePolicyV1)
    p.kin = KIN
    KIN.set_joints(HOME)
    p.home_point, p.home_rot = KIN.grip_point(1.0), KIN.rotation()
    p.goal_skills = {"m36": (gs.wants_m36, FakeController(mode), "hex_m36")}
    return p


def episode(text):
    st = EpisodeState()
    st.goals = [g for g in parse_goals(text) if supported(g)]
    st.word_goals = list(st.goals)
    st.mover, st.q_cmd, st.phase, st.fixture = Mover(KIN), HOME.copy(), "look", None
    return st


def drive(mode, text="Insert the M24 bolt into its bore and seat the M36 nut in its pocket.", gi=1, opening=0.4,
          steps=40):
    p, st = policy_with(mode), episode(text)
    st.gi = gi
    obs = {"step": 0, "images": {"wrist": ""}, "proprio": {"joint_pos": HOME.tolist(), "gripper": opening}}
    import policy.rc_v1.policy as P
    P.decode_jpeg = lambda b: np.zeros((360, 640, 3), np.uint8)      # no real pictures in this test
    took = p._skill_begin(st, obs, HOME)
    for step in range(steps):
        if st.phase != "skill":
            break
        obs["step"] = step
        a = p._skill_step(st, obs, HOME + 0.0005 * step, opening)
        assert a["type"] == "joint_delta" and len(a["values"]) == 6 and np.all(np.isfinite(a["values"])), a
    return took, st


def test_all():
    took, st = drive("ok")
    assert took and st.gi == 2 and st.phase == "hold", (st.phase, st.notes)          # done -> next goal (last)
    took, st = drive("ok", gi=0)
    assert not took and st.phase == "look", st.notes                              # the bolt goal stays rc_v1's
    took, st = drive("ok", text="Seat the nut in its hex pocket and the smaller bolt in its hole.", gi=0)
    assert not took                                                                  # no size in the words
    for mode in ("vision_raises", "seat_off_table", "raise", "edge"):
        took, st = drive(mode)
        assert took and st.gi == 1 and st.phase == "go_look" and 1 in st.skills_tried, (mode, st.phase, st.notes)
        assert any("gives it back" in n for n in st.notes), (mode, st.notes)
    took, st = drive("ok", opening=0.01)                                            # closed on nothing
    assert st.phase == "go_look" and any("grasp missed" in n for n in st.notes), st.notes
    old = gs.STALL_STEPS
    gs.STALL_STEPS = 10
    try:
        took, st = drive("stall", steps=60)
        assert st.phase == "go_look" and any("no progress" in n or "budget" in n for n in st.notes), st.notes
    finally:
        gs.STALL_STEPS = old
    # rc_v1's own skill afterwards: the goal is not offered to the skill again
    p = policy_with("ok")
    assert not p._skill_begin(st, {"step": 99}, HOME)


if __name__ == "__main__":
    test_all()
    print("goal skills: all cases passed")
