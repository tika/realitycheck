"""Privileged scripted expert for bolt_and_nut_to_fixture: M16 bolt head-up into bore_m16, M30 nut into hex_m30.

Bolt: top-down pinch across the shank near the head, lift, turn the hand so the bolt stands head up
(approach horizontal), servo the bolt tip over the bore from its true pose, lower, release.
Nut: top-down pinch across two flats, turn so a flat faces a pocket flat, servo over the pocket, lower, release.
"""
from __future__ import annotations

import math

import numpy as np

from arm import UP, Arm, down_frame, frame, turn, unit

PARAMS = {
    "hover": (0.08, 0.02),
    "bolt_along": (0.008, 0.005),
    "bolt_z": (0.0, 0.01),
    "close_steps": (15.0, 5.0),
    "lift": (0.30, 0.04),
    "tip_above": (0.015, 0.01),
    "tip_insert": (0.025, 0.01),
    "nut_z": (0.0, 0.01),
    "nut_above": (0.004, 0.004),
    "release_steps": (10.0, 4.0),
    "turn_n": (40.0, 10.0),
    "lean_along": (0.012, 0.01),
    "lay_dist": (0.12, 0.02),
    "lay_z": (0.03, 0.01),
    "nut_lay_z": (0.045, 0.01),
}
NAMES = list(PARAMS)
INIT = np.array([v[0] for v in PARAMS.values()])
SCALE = np.array([v[1] for v in PARAMS.values()])
OPEN_TIP_DEPTH = 0.115  # gripperframe above the open fingertips' lowest point
MIN_TIP_Z = 0.003


class _Abort(Exception):
    pass


class FixtureExpert:
    def __init__(self, env, theta):
        self.env = env
        self.p = dict(zip(NAMES, np.asarray(theta, dtype=float)))
        self.arm = Arm(env)
        self.base_xy = env.data.xpos[env.model.body("base_link").id][:2].copy() if _has_body(env, "base_link") else np.zeros(2)
        self.stage = "start"
        self.failures: list[str] = []  # stages whose move timed out (labels for data generation)
        self._gen = self._script()

    def act(self):
        try:
            return next(self._gen)
        except StopIteration:
            return np.zeros(6), 1.0

    def _script(self):
        try:
            yield from self._bolt()
            yield from self._nut()
            self.stage = "done"
        except _Abort:
            self.stage = f"aborted:{self.stage}"
        while True:
            yield np.zeros(6), 0.0 if self.stage.startswith("aborted") else 1.0

    def _go(self, *args, must: bool = False, **kw):
        """arm.move that records a timeout; with must=True a timeout aborts the episode before any release."""
        ok = yield from self.arm.move(*args, **kw)
        if not ok:
            self.failures.append(self.stage)
            if must:
                raise _Abort
        return ok

    # ---------------------------------------------------------------- bolt
    def _fixture_xy(self):
        return np.mean([np.array(st.xy, dtype=float) for st in self.env.seats.values()], axis=0)

    def _drop_spot(self, xy):
        """A spot lay_dist from xy, at least 0.15 m from the fixture, preferring a comfortable reach (~0.55 m)."""
        fx = self._fixture_xy()
        best = None
        for ang in np.linspace(0, 2 * np.pi, 24, endpoint=False):
            c = xy + self.p["lay_dist"] * np.array([np.cos(ang), np.sin(ang)])
            cost = abs(np.linalg.norm(c - self.base_xy) - 0.55) + 5.0 * max(0.0, 0.15 - np.linalg.norm(c - fx))
            if best is None or cost < best[0]:
                best = (cost, c)
        return best[1]

    def _lay_down(self):
        """Leaning bolt: grasp it, carry it clear of the fixture and drop it lying flat, so the lying routine applies."""
        env, arm, p = self.env, self.arm, self.p
        self.stage = "bolt_regrasp"
        pts = env.bolt_points("small_bolt")
        a = pts["axis"]
        h = unit(np.array([a[0], a[1], 0.0]))
        c0 = arm.nearest_close(np.array([-h[1], h[0], 0.0]))
        g = pts["centre"] + p["lean_along"] * a
        gz = max(g[2] + p["bolt_z"], MIN_TIP_Z) + OPEN_TIP_DEPTH
        hover = np.r_[g[:2], gz + p["hover"]]
        for c in (c0, -c0):  # IK can stall in a bad wrist branch; try the flipped closing direction
            R0 = down_frame(c)
            yield from turn(arm, hover, R0, 1.0, n=int(p["turn_n"]))
            yield from arm.move(hover, R0, 1.0, timeout=60)
            if np.linalg.norm(arm.pos - hover) < 0.02:
                break
        yield from self._go(np.r_[g[:2], gz], R0, 1.0)
        yield from arm.hold(np.r_[g[:2], gz], R0, 0.0, p["close_steps"])
        yield from self._go(np.r_[g[:2], p["lift"]], R0, 0.0)
        fx = self._fixture_xy()
        drop = g[:2] + p["lay_dist"] * unit(np.r_[g[:2] - fx, 0.0])[:2]
        a_h = arm.rot.T @ env.bolt_points("small_bolt")["axis"]
        a_h = unit(a_h - a_h[1] * np.array([0.0, 1.0, 0.0]))
        e_y = np.array([0.0, 1.0, 0.0])
        y0 = unit(np.r_[arm.rot[:2, 1], 0.0])
        H = np.column_stack([a_h, e_y, np.cross(a_h, e_y)]).T
        away = unit(np.r_[drop - fx, 0.0])
        best = None
        for sy in (1.0, -1.0):
            for sh in (1.0, -1.0):
                y_w = sy * y0
                h_w = sh * np.cross(y_w, UP)
                Rh = np.column_stack([h_w, y_w, np.cross(h_w, y_w)]) @ H
                if Rh[2, 2] < 0 and (best is None or Rh[:, 2] @ away < best[0]):
                    best = (Rh[:, 2] @ away, Rh)  # fingers lean toward the fixture so the wrist stays clear of it
        Rh = best[1]
        yield from turn(arm, np.r_[drop, p["lift"]], Rh, 0.0, n=int(p["turn_n"]))
        yield from self._go(np.r_[drop, OPEN_TIP_DEPTH + p["lay_z"]], Rh, 0.0, tol=0.006, timeout=120)
        yield from arm.hold(arm.pos, Rh, 1.0, p["release_steps"])
        yield from self._go(np.r_[drop, p["lift"]], Rh, 1.0, tol=0.01, timeout=80)
        yield from turn(arm, np.r_[drop, p["lift"]], down_frame(arm.nearest_close(arm.rot[:, 1])), 1.0, n=int(p["turn_n"]))
        yield from arm.hold(arm.pos, arm.rot, 1.0, 10)

    def _bolt(self):
        env, arm, p = self.env, self.arm, self.p
        if abs(env.bolt_points("small_bolt")["axis"][2]) > 0.3:
            yield from self._lay_down()
        self.stage = "bolt_grasp"
        pts = env.bolt_points("small_bolt")
        a = pts["axis"]
        h = unit(np.array([a[0], a[1], 0.0]))
        close = arm.nearest_close(np.array([-h[1], h[0], 0.0]))
        R0 = down_frame(close)
        g = pts["centre"] + p["bolt_along"] * a
        gz = max(g[2] + p["bolt_z"], MIN_TIP_Z) + OPEN_TIP_DEPTH
        yield from self._go(np.r_[g[:2], gz + p["hover"]], R0, 1.0)
        yield from self._go(np.r_[g[:2], gz], R0, 1.0)
        yield from arm.hold(np.r_[g[:2], gz], R0, 0.0, p["close_steps"])
        yield from self._go(np.r_[g[:2], p["lift"]], R0, 0.0)
        # Turn the hand: bolt axis (head) to world up, approach horizontal and radial from the robot base.
        self.stage = "bolt_turn"
        seat = env.seats["bore_m16"]
        hole = np.array(seat.xy, dtype=float)
        # Rotate so the bolt's in-hand axis maps to world up, finger-closing axis horizontal and across the radial r.
        r = unit(np.r_[hole - self.base_xy, 0.0])
        a_h = arm.rot.T @ env.bolt_points("small_bolt")["axis"]
        a_h = unit(a_h - a_h[1] * np.array([0.0, 1.0, 0.0]))
        e_y = np.array([0.0, 1.0, 0.0])
        y_new = np.cross(r, UP)
        R1 = np.column_stack([UP, y_new, np.cross(UP, y_new)]) @ np.column_stack([a_h, e_y, np.cross(a_h, e_y)]).T
        above = np.r_[hole - 0.10 * r[:2], p["lift"]]
        yield from turn(arm, above, R1, 0.0, n=int(p["turn_n"]))
        yield from self._go(above, R1, 0.0, tol=0.01, timeout=60)
        # Servo the tip over the bore from the bolt's true pose.
        self.stage = "bolt_insert"

        def tip_target(dz):
            def f():
                off = env.bolt_points("small_bolt")["tip"] - arm.pos
                return np.r_[hole, seat.top_z + dz] - off
            return f
        yield from self._go(tip_target(p["tip_above"] + 0.05), R1, 0.0, tol=0.003, timeout=150)
        yield from self._go(tip_target(p["tip_above"]), R1, 0.0, tol=0.002, timeout=100, speed=0.5)
        yield from self._go(tip_target(-p["tip_insert"]), R1, 0.0, tol=0.003, timeout=100, speed=0.5)
        here = arm.pos
        yield from arm.hold(here, R1, 1.0, p["release_steps"])
        up = np.r_[here[:2], max(p["lift"], here[2] + 0.12)]
        yield from self._go(up, R1, 1.0, tol=0.01, timeout=80)
        yield from self._go(up - 0.10 * r, R1, 1.0, tol=0.01, timeout=80)

    # ----------------------------------------------------------------- nut
    def _nut_lay_down(self):
        """Nut on its edge: pinch across its thickness, roll the hand so the nut is flat, set it down clear of the fixture."""
        env, arm, p = self.env, self.arm, self.p
        self.stage = "nut_regrasp"
        pos, rot = env.part_pose("nut")
        c0 = arm.nearest_close(unit(np.array([rot[0, 2], rot[1, 2], 0.0])))
        gz = max(pos[2] + p["nut_z"], MIN_TIP_Z) + OPEN_TIP_DEPTH
        hover = np.r_[pos[:2], gz + p["hover"]]
        for c in (c0, -c0):
            R0 = down_frame(c)
            yield from turn(arm, hover, R0, 1.0, n=int(p["turn_n"]))
            yield from arm.move(hover, R0, 1.0, timeout=60)
            if np.linalg.norm(arm.pos - hover) < 0.02:
                break
        yield from self._go(np.r_[pos[:2], gz], R0, 1.0)
        yield from arm.hold(np.r_[pos[:2], gz], R0, 0.0, p["close_steps"])
        yield from self._go(np.r_[pos[:2], p["lift"]], R0, 0.0)
        fx = self._fixture_xy()
        drop = self._drop_spot(pos[:2])
        r = unit(np.r_[drop - self.base_xy, 0.0])
        Rv = frame(np.cross(UP, r), UP)  # fingers close vertically, approach horizontal and outward
        yield from turn(arm, np.r_[drop, p["lift"]], Rv, 0.0, n=int(p["turn_n"]))
        yield from self._go(np.r_[drop, p["nut_lay_z"]], Rv, 0.0, tol=0.006, timeout=120)
        yield from arm.hold(arm.pos, Rv, 1.0, p["release_steps"])
        yield from self._go(arm.pos - 0.08 * r, Rv, 1.0, tol=0.01, timeout=60)
        yield from self._go(np.r_[arm.pos[:2], p["lift"]], Rv, 1.0, tol=0.01, timeout=80)

    def _nut(self):
        env, arm, p = self.env, self.arm, self.p
        if abs(env.part_pose("nut")[1][2, 2]) < 0.5:
            yield from self._nut_lay_down()
        self.stage = "nut_grasp"
        pos, rot = env.part_pose("nut")
        flat = unit(np.array([rot[0, 0], rot[1, 0], 0.0]))  # body x is a flat normal
        close = arm.nearest_close(flat)
        R0 = down_frame(close)
        gz = max(pos[2] + p["nut_z"], MIN_TIP_Z) + OPEN_TIP_DEPTH
        yield from turn(arm, np.r_[pos[:2], p["lift"]], R0, 1.0, n=int(p["turn_n"]))
        yield from self._go(np.r_[pos[:2], gz + p["hover"]], R0, 1.0, tol=0.01, timeout=100)
        yield from self._go(np.r_[pos[:2], gz], R0, 1.0)
        yield from arm.hold(np.r_[pos[:2], gz], R0, 0.0, p["close_steps"])
        yield from self._go(np.r_[pos[:2], p["lift"]], R0, 0.0)
        self.stage = "nut_place"
        seat = env.seats["hex_m30"]
        pocket = np.array(seat.xy, dtype=float)
        # Closing direction onto a pocket flat normal (normals every 60 degrees): pick the one nearest now.
        cur = math.atan2(arm.close_dir()[1], arm.close_dir()[0])
        k = round((cur - seat.flat_normal_yaw) / (math.pi / 3))
        yaw = seat.flat_normal_yaw + k * math.pi / 3
        R1 = down_frame(np.array([math.cos(yaw), math.sin(yaw), 0.0]))
        nut_z = seat.floor_z + 0.5 * env._parts["nut"].part.thickness  # noqa: SLF001

        def nut_target(dz):
            def f():
                off = env.part_pose("nut")[0] - arm.pos
                return np.r_[pocket, nut_z + dz] - off
            return f
        yield from self._go(nut_target(0.06), R1, 0.0, tol=0.004, timeout=200)
        yield from self._go(nut_target(p["nut_above"]), R1, 0.0, tol=0.002, timeout=120, speed=0.5)
        here = arm.pos
        yield from arm.hold(here, R1, 1.0, p["release_steps"])
        yield from self._go(np.r_[here[:2], p["lift"]], R1, 1.0, tol=0.01, timeout=80)


def _has_body(env, name: str) -> bool:
    try:
        env.model.body(name)
        return True
    except KeyError:
        return False
