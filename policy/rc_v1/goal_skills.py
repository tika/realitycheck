"""Per-goal delegation: one goal of an rc_v1 episode handed to a specialist skill, rc_v1 doing the others.

A registry of skills, each a goal predicate and a controller for that one goal (the pattern of jooncodex's
pocket_act, generalised). At the look for a goal a skill wants, from the home look pose, rc_v1 starts the skill
instead of its own look; the skill surveys, estimates, and either abstains (its estimate fails rc_v1's sanity
checks) or does the goal; rc_v1 then goes on with the next goal. A skill that abstains, raises, runs past its
step budget or stops making progress gives the goal back to rc_v1's own skill: open, lift, home, then rc_v1's
look for the same goal (the skill is not tried again in that episode).

  name  goal (from the parsed goals, words naming the size)        controller (weights under RC_WEIGHTS_DIR)
  m36   an M36 nut into its hex pocket                              lean_stack PocketController, lean_stack/m36_pose.pt
  m30   an M30 nut into its hex pocket, the words name 30 mm        lean_stack PocketController, lean_stack/m30_pair_pose.pt
        (not the public fixture task: "the nut" by size rule)       (jooncodex-medium-pocket-12afec8, tip clearance 31 mm)

RC_GOAL_SKILLS="m36,m30" turns skills on (default: none). A skill whose weights are missing does not load and
its goals stay rc_v1's. Only the router's rc_v1 loads skills (subclasses such as lean_stack never do).

Measured (Modal L40S, eval profile, seeds 0:4, router on dfb3bb4's tree, rc-weights-2148 + m30_pair_pose.pt, 0 stops):
  task              skills off          skills m36,m30
  pocket_36         3/4  64.78          2/4  44.85
  pocket_30         2/4  48.00          2/4  44.58
  pair_24_36_any    1/4  23.38          2/4  40.50
  pair_16_30_any    1/4  21.35          1/4  21.70
  all               7/16 39.38          7/16 37.91
No gain overall on these 16 starts (rc_v1's own pocket skill is faster where both succeed; three skill runs hit
the 520-step budget and gave the goal back, one of which rc_v1 then completed): left off by default.
"""
from __future__ import annotations

import copy
import os
from pathlib import Path

import numpy as np

from .geometry import fixture_to_world, keypoint_local3
from .strategy import Mover, Stage

ENABLED = tuple(s.strip() for s in os.environ.get("RC_GOAL_SKILLS", "").split(",") if s.strip())
STEP_BUDGET = int(os.environ.get("RC_GOAL_SKILL_STEPS", "520"))   # steps one skill may spend on its goal
STALL_STEPS = 120          # steps without measured motion or a phase change: the skill is stuck
SEAT_AGREE_M = 0.035       # the skill's seat estimate within this of rc_v1's fixture estimate (when rc_v1 has one)
TABLE_X, TABLE_Y = (0.2, 1.05), (-0.65, 0.5)   # a part estimate outside this is not on the table
RETURN_LIFT_Z = 0.25


def _sizes(goal: dict) -> set:
    return {goal[k] for k in ("size_mm", "seat_mm") if goal.get(k) is not None}


def _plain_nut(goal: dict, size: int) -> bool:
    return (goal.get("shape") == "nut" and goal.get("seat") == "pocket" and _sizes(goal) == {size}
            and not any(goal.get(k) for k in ("on", "near", "size", "pose")))


def _named(words: list[dict], size: int) -> bool:
    return any(w.get("shape") == "nut" and size in _sizes(w) for w in words)


def wants_m36(goal: dict, words: list[dict]) -> bool:
    return _plain_nut(goal, 36) and _named(words, 36)     # as pocket_act's m36(): the words name the M36 nut


def wants_m30(goal: dict, words: list[dict]) -> bool:
    # The words must name the 30 mm nut: the public fixture task's "the nut" (size rule) gets its size from the
    # goal pictures, and rc_v1 already does that task well.
    return _plain_nut(goal, 30) and _named(words, 30)


def _pocket(weights: Path, file: str, size: int, tip_clearance: float):
    from ..lean_stack.controller import PocketController
    path = weights / "lean_stack" / file
    if not path.is_file():
        raise FileNotFoundError(f"no {path}")
    return PocketController(path, size, tip_clearance=tip_clearance)


REGISTRY = {
    "m36": (wants_m36, lambda w: _pocket(w, "m36_pose.pt", 36, 0.011), "hex_m36"),
    "m30": (wants_m30, lambda w: _pocket(w, "m30_pair_pose.pt", 30, 0.031), "hex_m30"),
}


def load(weights: Path, names=ENABLED) -> tuple[dict, dict]:
    """(name -> (predicate, prototype controller, seat), name -> load error) for the enabled skills."""
    skills, errors = {}, {}
    for name in names:
        if name not in REGISTRY:
            errors[name] = "unknown skill"
            continue
        wants, make, seat = REGISTRY[name]
        try:
            skills[name] = (wants, make(weights), seat)
        except Exception as exc:
            errors[name] = f"{type(exc).__name__}: {exc}"
    return skills, errors


class Run:
    """One skill on one goal of one episode."""

    def __init__(self, name: str, proto, seat: str, gi: int, step: int, q_cmd: np.ndarray, q: np.ndarray):
        self.name, self.seat, self.gi, self.start = name, seat, gi, step
        self.ctrl = copy.copy(proto)
        self.ctrl.reset()
        self.ctrl.command = np.asarray(q_cmd, float).copy()
        self.last_phase, self.last_q, self.last_progress = self.ctrl.phase, np.asarray(q, float).copy(), step
        self.observed = False


def checked_estimate(run: Run, estimate, fixture):
    """The skill's estimate, or ValueError (abstain) when it fails rc_v1's sanity checks."""
    xy, edge, yaw, seat, s_yaw = estimate
    xy, seat = np.asarray(xy, float), np.asarray(seat, float)
    if not (np.all(np.isfinite(xy)) and np.all(np.isfinite(seat)) and np.isfinite(float(yaw)) and np.isfinite(float(s_yaw))):
        raise ValueError("estimate not finite")
    for name, p in (("part", xy), ("seat", seat)):
        if not (TABLE_X[0] <= p[0] <= TABLE_X[1] and TABLE_Y[0] <= p[1] <= TABLE_Y[1]):
            raise ValueError(f"{name} estimate off the table at {np.round(p, 3).tolist()}")
    if fixture is not None:
        mine = fixture_to_world(keypoint_local3(run.seat), *fixture)[:2]
        gap = float(np.linalg.norm(mine - seat[:2]))
        if gap > SEAT_AGREE_M:
            raise ValueError(f"its {run.seat} is {gap * 1000:.0f} mm from rc_v1's")
    run.observed = True
    return estimate


def give_back_stages(kin, q, opening: float, home_point, home_rot) -> list[Stage]:
    """Open, lift, home: what rc_v1 does before taking a goal back from a skill (as the router does)."""
    kin.set_joints(q)
    here, rot = np.asarray(kin.grip_point(opening), float), np.asarray(kin.rotation(), float)
    up = np.array([here[0], here[1], max(float(here[2]), RETURN_LIFT_Z)])
    return [Stage("open", here, rot, 1.0, 12, "count"), Stage("lift", up, rot, 1.0, 120, "reached"),
            Stage("home", home_point, home_rot, 1.0, 260, "reached")]


def stuck(run: Run, step: int, q: np.ndarray) -> str | None:
    """Why the skill must give its goal back now (None: it keeps going)."""
    if run.ctrl.phase != run.last_phase or float(np.max(np.abs(q - run.last_q))) > 0.02:
        run.last_phase, run.last_q, run.last_progress = run.ctrl.phase, q.copy(), step
    if step - run.start > STEP_BUDGET:
        return f"over its {STEP_BUDGET}-step budget"
    if step - run.last_progress > STALL_STEPS:
        return f"no progress for {step - run.last_progress} steps"
    return None


def ended_on_edge(run: Run) -> bool:
    """The controller stops ("done") without placing when the nut is still on its edge after one tip."""
    part = getattr(run.ctrl, "part", None)
    return getattr(part, "pose", None) == "on_edge"


def new_mover(kin) -> Mover:
    return Mover(kin)
