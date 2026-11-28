"""Fault injection for RouterPolicy.act (natalie/router-robust-runtime): fakes only, no simulator, no weights.

A fake specialist and a fake rc_v1 sit behind the real router act loop, SafetyFilter, watchdog and hand-back,
with the real kinematics (MuJoCo model only) and a small plant: the engine's command is HOME plus every delta,
the measured joints follow it with a lag (or stay blocked), the gripper opening follows its target. Every step
asserts the router answered a valid action within the time limit and that the measured flange speed stays under
the 0.6 m/s protective stop; each case then checks where the episode went.

  ~/Desktop/hackathons/rc-venv/bin/python tests/test_router_runtime.py        (or pytest tests/)
"""
from __future__ import annotations

import os
import sys
import time
import traceback

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import policy.router as R  # noqa: E402
from policy.rc_v1.geometry import CELL  # noqa: E402
from policy.rc_v1.kinematics import Kinematics  # noqa: E402
from policy.rc_v1.policy import EpisodeState, NataliePolicyV1  # noqa: E402

HOME = np.asarray(CELL["home_q"], float)
RING = "Put the washer on the M24 bolt."
STACK = "Place the washer over the M30 hole, then put the bolt through the washer."
KIN = Kinematics()
FLANGE = KIN.model.body("tool0").id
STOP_SPEED = 0.6
CALL_LIMIT_S = 1.0        # every router call in these tests must answer within this (the runner allows 10 s)


def runner_accepts(a) -> bool:
    """The judged runner's rules for an answer (runner/rc_runner/motion.py HOLD_REASONS): a joint_delta with
    exactly six finite values and a finite gripper and no unknown field, or an action_chunk of 1 to 16 of them.
    Anything else is answered by the runner with a hold. Independent of the router's own check on purpose."""
    def one(x):
        if not isinstance(x, dict) or set(x) - {"type", "values", "gripper"} or x.get("type") != "joint_delta":
            return False
        v = x.get("values")
        if not isinstance(v, list) or len(v) != 6 or not all(isinstance(e, (int, float)) for e in v):
            return False
        g = x.get("gripper")
        return bool(np.all(np.isfinite(v))) and isinstance(g, (int, float)) and np.isfinite(g) and 0.0 <= g <= 1.0
    if isinstance(a, dict) and a.get("type") == "action_chunk":
        acts = a.get("actions")
        return (not set(a) - {"type", "actions"} and isinstance(acts, list) and 1 <= len(acts) <= 16
                and all(one(x) for x in acts))
    return one(a)


class FakeRC:
    """rc_v1 stand-in: the router's kinematics, home pose and _out; act() moves joint 0 a little (or raises)."""
    ACT_SOFT_BUDGET_S = 1.2
    _out = staticmethod(NataliePolicyV1._out)

    def __init__(self, raises: bool = False, chunk: bool = False):
        self.kin = KIN
        self.episodes: dict[str, EpisodeState] = {}
        KIN.set_joints(HOME)
        self.home_point, self.home_rot = KIN.grip_point(1.0), KIN.rotation()
        self.raises, self.chunk, self.calls = raises, chunk, []
        self.first_q = None       # measured joints at rc_v1's first call (where the hand-over left the arm)

    def act(self, obs):
        self.calls.append(int(obs["step"]))
        if self.first_q is None:
            self.first_q = np.asarray(obs["proprio"]["joint_pos"], float)
        if self.raises:
            raise RuntimeError("rc_v1 boom")
        st = self.episodes.setdefault(str(obs["episode_id"]), EpisodeState())
        st.phase = "rc"
        if self.chunk:
            return NataliePolicyV1._hold_chunk(16)
        return {"type": "joint_delta", "values": [0.001, 0, 0, 0, 0, 0], "gripper": 1.0}


class FakeSpecialist:
    """Moves its joint command toward `pose` (its own command, like ring_act) with 4-step chunks, closes the hand
    at step 20, and misbehaves as asked from `at` on."""

    def __init__(self, mode: str = "ok", at: int = 10**9, pose=None, chunk: int = 4, done_at: int = 10**9):
        self.mode, self.at, self.chunk, self.done_at = mode, at, chunk, done_at
        self.pose = HOME + np.array([0.3, -0.25, 0.3, 0.0, 0.0, 0.0]) if pose is None else np.asarray(pose, float)
        self.q = HOME.copy()
        self.episodes = {}
        self.phase = "start"

    def act(self, obs):
        step = int(obs["step"])
        if step >= self.at:
            m = self.mode
            if m == "raise":
                raise RuntimeError("specialist boom")
            if m == "slow":
                time.sleep(1.5)
            if m == "hang":
                time.sleep(3.0)
            if m == "nan":
                return {"type": "joint_delta", "values": [float("nan")] + [0.0] * 5, "gripper": 1.0}
            if m == "nan_grip":
                return {"type": "joint_delta", "values": [0.0] * 6, "gripper": float("nan")}
            if m == "inf":
                return {"type": "action_chunk", "actions": [{"type": "joint_delta", "values": [0, 0, float("inf"), 0, 0, 0], "gripper": 0}]}
            if m == "short":
                return {"type": "joint_delta", "values": [0.0] * 5, "gripper": 1.0}
            if m == "long":
                return {"type": "joint_delta", "values": [0.0] * 7, "gripper": 1.0}
            if m == "empty":
                return {"type": "action_chunk", "actions": []}
            if m == "huge_chunk":
                return {"type": "action_chunk", "actions": [{"type": "joint_delta", "values": [0.0] * 6, "gripper": 1.0}] * 40}
            if m == "none":
                return None
            if m == "garbage":
                return "move please"
            if m == "strings":
                return {"type": "joint_delta", "values": ["a"] * 6, "gripper": 1.0}
            if m == "extra":     # extra fields are fine: the router rebuilds its own action
                out = self._step(step)
                out["debug"] = {"x": 1}
                for a in out["actions"]:
                    a["note"] = "hi"
                return out
            if m == "stall":     # stops dead, same phase, forever (ring_act over an empty spot)
                return {"type": "action_chunk", "actions": [{"type": "joint_delta", "values": [0.0] * 6, "gripper": 0.0}] * 4}
        return self._step(step)

    def _step(self, step):
        acts = []
        for _ in range(self.chunk):
            dq = np.clip(self.pose - self.q, -0.03, 0.03)
            self.q = self.q + dq
            acts.append({"type": "joint_delta", "values": dq.tolist(), "gripper": 0.0 if step >= 20 else 1.0})
        self.phase = "hold" if step >= self.done_at else f"moving {int(np.max(np.abs(self.pose - self.q)) * 100)}"
        return {"type": "action_chunk", "actions": acts}


class Plant:
    """The engine's side: command = HOME + deltas; measured joints follow with a lag unless blocked."""

    def __init__(self, q0=None, blocked=None):
        self.target = HOME.copy() if q0 is None else np.asarray(q0, float).copy()
        self.q = self.target.copy()
        self.opening, self.grip = 1.0, 1.0
        self.blocked = blocked or (lambda step: False)
        self.max_speed = 0.0

    def apply(self, action, step):
        acts = action["actions"] if action["type"] == "action_chunk" else [action]
        a = acts[0]      # the runner applies one element per control step; holds are all-zero anyway
        self.target = self.target + np.clip(np.asarray(a["values"], float), -0.05, 0.05)
        self.grip = float(a["gripper"])
        before = self.q.copy()
        if not self.blocked(step):
            self.q = self.q + 0.4 * (self.target - self.q)
        KIN.set_joints(before)
        jp = np.zeros((3, KIN.model.nv))
        KIN.mj.mj_jacBody(KIN.model, KIN.data, jp, None, FLANGE)
        self.max_speed = max(self.max_speed, float(np.linalg.norm(jp[:, :6] @ (self.q - before))) / 0.05)
        self.opening += 0.3 * (self.grip - self.opening)


def make_router(spec, rc=None, family=("ring", "stack")):
    r = R.RouterPolicy.__new__(R.RouterPolicy)
    r.rc = rc or FakeRC()
    r.episodes, r.route_notes, r.load_errors = {}, {}, {}
    r.routes = {**R.ROUTES, **{f: ("fake",) for f in family}}
    r.delegates = {"fake": R.SafetyFilter(spec, KIN, state_of=lambda p: p.phase)}
    return r


def obs_at(step, plant, text=RING, ep="ep1", **over):
    o = {"episode_id": ep, "step": step, "instruction": text,
         "proprio": {"joint_pos": plant.q.tolist(), "gripper": plant.opening},
         "images": {v: "AAAA" for v in R.VIEWS}, "goal": {v: "AAAA" for v in R.VIEWS}}
    o.update(over)
    return o


def run(router, steps=400, start=0, plant=None, text=RING, obs_patch=None, ep="ep1"):
    plant = plant or Plant()
    worst = 0.0
    for step in range(start, start + steps):
        o = obs_at(step, plant, text, ep)
        if obs_patch:
            o = obs_patch(o, step)
        t = time.monotonic()
        a = router.act(o)
        dt = time.monotonic() - t
        worst = max(worst, dt)
        assert runner_accepts(a), f"step {step}: invalid action {str(a)[:200]}"
        assert dt < CALL_LIMIT_S, f"step {step}: router took {dt:.2f}s"
        plant.apply(a, step)
        assert plant.max_speed < STOP_SPEED, f"step {step}: flange {plant.max_speed:.2f} m/s"
    return plant, worst


def where(router, ep="ep1"):
    st = router.episodes.get(ep)
    return "specialist" if isinstance(st, R.FilteredEpisode) else ("rc_v1" if st is not None else None)


def notes(router, ep="ep1"):
    st = router.episodes.get(ep)
    return list(getattr(st, "notes", []) or [])


# ---------------------------------------------------------------------------------------------------- cases
def case_healthy():
    spec = FakeSpecialist()
    r = make_router(spec)
    run(r, 70)
    assert where(r) == "specialist", notes(r)


def _handed(mode, at, steps=500, expect_home=True, **kw):
    spec = FakeSpecialist(mode, at, **kw)
    r = make_router(spec)
    plant, worst = run(r, steps)
    assert where(r) == "rc_v1", (mode, notes(r))
    assert r.rc.calls, f"{mode}: rc_v1 never asked"
    if expect_home:
        off = np.max(np.abs(r.rc.first_q - HOME))
        assert off < 0.05, f"{mode}@{at}: rc_v1 started {off:.3f} rad from home"
    return r, plant


def case_raise_step0():
    r, _ = _handed("raise", 0, steps=50)
    assert r.rc.calls[0] <= 1, r.rc.calls[:3]


def case_raise_mid():
    _handed("raise", 60)


def case_malformed():
    bad = []
    for mode in ("nan", "nan_grip", "inf", "short", "long", "empty", "huge_chunk", "none", "garbage", "strings"):
        for at in (0, 60):
            try:
                _handed(mode, at)
            except Exception as exc:
                bad.append(f"{mode}@{at}: {type(exc).__name__}: {str(exc)[:90]}")
    assert not bad, " | ".join(bad)


def case_extra_fields():
    spec = FakeSpecialist("extra", 0)
    r = make_router(spec)
    run(r, 120)
    assert where(r) == "specialist", notes(r)


def case_slow_call():
    # a call that answers, but late (1.5 s, over SLOW_CALL_S): that answer is the specialist's last
    global CALL_LIMIT_S
    old, old_lim = getattr(R, "SLOW_CALL_S", None), CALL_LIMIT_S
    R.SLOW_CALL_S, CALL_LIMIT_S = 1.0, 1.5 + 0.3
    try:
        _handed("slow", 40)
    finally:
        R.SLOW_CALL_S, CALL_LIMIT_S = old, old_lim


def case_hanging_call():
    # a call that does not answer within CALL_TIMEOUT_S (here 0.5 s): abandoned, the router answers anyway
    old_t = getattr(R, "CALL_TIMEOUT_S", None)
    R.CALL_TIMEOUT_S = 0.5
    try:
        r, _ = _handed("hang", 40)
        # a second episode while the abandoned call still runs goes straight to rc_v1
        plant = Plant()
        a = r.act(obs_at(0, plant, ep="ep2"))
        assert runner_accepts(a) and where(r, "ep2") == "rc_v1", notes(r, "ep2")
        time.sleep(3.2)
    finally:
        R.CALL_TIMEOUT_S = old_t


def case_stall():
    r, _ = _handed("stall", 80)
    assert any("watchdog" in n for n in notes(r)), notes(r)


def case_finished_without_success():
    r, _ = _handed("ok", 10**9, done_at=45)
    assert any("finished" in n for n in notes(r)), notes(r)


def case_budget():
    # keeps moving slowly (a far pose): only the step budget hands it back
    spec = FakeSpecialist(pose=HOME + np.array([0.0, 0.0, 0.0, 0.0, 0.0, 30.0]), chunk=4)
    r = make_router(spec, family=("ring",))
    run(r, getattr(R, "WATCH", {"ring": {"budget": 500}})["ring"]["budget"] + 300)
    assert where(r) == "rc_v1" and any("budget" in n for n in notes(r)), notes(r)


def case_box_blocked():
    # the arm stands at the box edge (blocked), the specialist's own command and phase run on: not progress
    spec = FakeSpecialist(pose=HOME + np.array([0.0, 1.2, -1.5, 0.0, 0.0, 0.0]))
    r = make_router(spec)
    run(r, 600, plant=Plant(blocked=lambda s: 30 <= s < 1000))
    assert where(r) == "rc_v1", notes(r)


def case_blocked_then_free():
    # contact holds the arm while the specialist keeps commanding; when it frees no snap past the stop
    spec = FakeSpecialist()
    r = make_router(spec)
    plant, _ = run(r, 300, plant=Plant(blocked=lambda s: 15 <= s < 45))
    assert plant.max_speed < 0.5, plant.max_speed


def case_handback_while_blocked():
    # R4: the specialist fails while contact holds the arm and its command leads: the way home starts from the
    # real command (no jump), and when the arm frees it does not snap past the stop
    for at in (25, 40, 70):
        spec = FakeSpecialist("raise", at)
        r = make_router(spec)
        plant, _ = run(r, 500, plant=Plant(blocked=lambda s: 15 <= s < 90))
        assert where(r) == "rc_v1", notes(r)
        assert plant.max_speed < 0.5, (at, plant.max_speed)


def case_handback_every_step():
    # R4: a hand-back at any step of a moving specialist leaves a valid command and no speed stop
    for at in range(1, 80, 3):
        r = make_router(FakeSpecialist("raise", at))
        plant, _ = run(r, 260)
        assert where(r) == "rc_v1", (at, notes(r))
        assert np.max(np.abs(r.rc.first_q - HOME)) < 0.05, (at, r.rc.first_q - HOME)


def case_not_step0():
    spec = FakeSpecialist()
    r = make_router(spec)
    run(r, 40, start=7)
    assert where(r) == "rc_v1", notes(r)


def case_not_home():
    spec = FakeSpecialist()
    r = make_router(spec)
    run(r, 40, plant=Plant(q0=HOME + 0.2))
    assert where(r) == "rc_v1", notes(r)


def case_missing_views():
    def drop(o, step):
        o["images"].pop("wrist", None)
        o.pop("goal", None) if step == 0 else None
        return o
    spec = FakeSpecialist()
    r = make_router(spec)
    run(r, 30, obs_patch=drop)
    assert where(r) == "rc_v1", notes(r)


def case_instructions():
    long = "put the washer on the bolt " * 4000
    for text in ("", "   ", "asdf qwer zxcv", "☃☃ \x00", long, None, 12345):
        spec = FakeSpecialist()
        r = make_router(spec)
        plant = Plant()
        for step in range(5):
            t = time.monotonic()
            a = r.act(obs_at(step, plant, text=text))
            dt = time.monotonic() - t
            assert runner_accepts(a), str(a)[:200]
            assert dt < CALL_LIMIT_S, f"{repr(text)[:30]} step {step}: {dt:.2f}s"
            plant.apply(a, step)


def case_rc_raises():
    spec = FakeSpecialist("raise", 30)
    r = make_router(spec, rc=FakeRC(raises=True))
    run(r, 300)
    plant = Plant()
    r2 = make_router(FakeSpecialist(), rc=FakeRC(raises=True))
    run(r2, 50, text="put the nut in the tray", plant=plant)


def case_rc_chunks():
    r, _ = _handed("raise", 50)
    r2 = make_router(FakeSpecialist("raise", 50), rc=FakeRC(chunk=True))
    run(r2, 400)


def case_garbage_obs():
    r = make_router(FakeSpecialist())
    for o in (None, {}, {"episode_id": "x"}, {"episode_id": "y", "step": "zero"},
              {"episode_id": "z", "step": 0, "instruction": RING, "proprio": {"joint_pos": [float("nan")] * 6, "gripper": 1.0}}):
        a = r.act(o)
        assert runner_accepts(a), (o, a)


def case_stack_family():
    _handed("stall", 80, steps=700, expect_home=True)
    r, _ = _handed("raise", 100)


CASES = [v for k, v in sorted(globals().items()) if k.startswith("case_")]


def test_all():
    R.PICTURE_VETO = False      # the fake rc_v1 has no goal reader
    for case in CASES:
        case()


if __name__ == "__main__":
    R.PICTURE_VETO = False
    failed = 0
    for case in CASES:
        t = time.monotonic()
        try:
            case()
            print(f"ok    {case.__name__:32s} {time.monotonic() - t:5.2f}s")
        except Exception as exc:
            failed += 1
            print(f"FAIL  {case.__name__:32s} {type(exc).__name__}: {str(exc)[:400]}")
            traceback.print_exc(limit=3)
    print(f"{len(CASES) - failed}/{len(CASES)} cases passed")
    sys.exit(1 if failed else 0)
