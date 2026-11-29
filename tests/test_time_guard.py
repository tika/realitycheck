"""The router's time guard with a fake policy step (no weights, no simulator): every call answers within
CALL_WAIT_S plus a little, a slow step's answer arrives later with zero-delta holds at the current grip in
between, and the per-repetition governor switches to cheap mode and then to hold chunks before 90 s.
  ~/Desktop/hackathons/rc-venv/bin/python tests/test_time_guard.py
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import policy.router as R  # noqa: E402


class FakeRC:
    ACT_SOFT_BUDGET_S = 1.2


def make(slow_steps, delay):
    r = R.RouterPolicy.__new__(R.RouterPolicy)
    r.rc, r.delegates, r.episodes = FakeRC(), {}, {}
    seen = []

    def route(obs):
        seen.append(obs["step"])
        if obs["step"] in slow_steps:
            time.sleep(delay)
        grip = 0.0 if obs["step"] >= 5 else 1.0
        return {"type": "joint_delta", "values": [0.001] * 6, "gripper": grip}

    r._route_act = route
    return r, seen


def test_all():
    R.CALL_WAIT_S = 0.3
    r, seen = make({10}, 1.0)
    out = []
    for step in range(30):
        t = time.monotonic()
        a = r.act({"episode_id": "e", "step": step})
        assert time.monotonic() - t < R.CALL_WAIT_S + 0.1, step
        out.append(a)
    holds = [i for i, a in enumerate(out) if a["values"] == [0.0] * 6]
    assert holds and all(10 <= i <= 14 for i in holds), holds          # the slow step spread over a few calls
    assert all(out[i]["gripper"] == 0.0 for i in holds)                  # holds keep the grip (closed here)
    assert len(seen) == 30 - len(holds), (len(seen), len(holds))        # no policy step lost or doubled
    # governor: a clock past CHEAP_AFTER_S gives the short soft budget, past HOLD_AFTER_S hold chunks
    r, _ = make(set(), 0.0)
    r.act({"episode_id": "g", "step": 0})
    r._clocks["g"].spent = R.CHEAP_AFTER_S + 1
    r.act({"episode_id": "g", "step": 1})
    assert r._clocks["g"].mode == "cheap" and r.rc.ACT_SOFT_BUDGET_S == R.CHEAP_SOFT_BUDGET_S
    r._clocks["g"].spent = R.HOLD_AFTER_S + 1
    a = r.act({"episode_id": "g", "step": 2})
    assert a["type"] == "action_chunk" and len(a["actions"]) == 16 and r._clocks["g"].mode == "hold"
    # a new repetition starts with a fresh clock and the normal soft budget
    r.act({"episode_id": "h", "step": 0})
    assert r.rc.ACT_SOFT_BUDGET_S == 1.2 and r._clocks["h"].mode == "normal"
    # a step that raises: hold, then the next step is asked normally
    r, seen = make(set(), 0.0)

    def boom(obs):
        if obs["step"] == 3:
            raise RuntimeError("x")
        return {"type": "joint_delta", "values": [0.0] * 6, "gripper": 1.0}
    r._route_act = boom
    for step in range(6):
        a = r.act({"episode_id": "b", "step": step})
        assert a["type"] == "joint_delta"


if __name__ == "__main__":
    test_all()
    print("time guard: all cases passed")
