"""Observation-only grasping policy. The public schema is the sole live input."""

import threading
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from scipy.spatial.transform import Rotation, Slerp
from motion import fk, HOME, solve, down, camera, scan_pose
from selector import Selector, bgr
from vision import detect, measure, seat_map, project, RIGHT
from registration import (
    fixture as fit_fixture,
    nut as fit_nut,
    bolt as fit_bolt,
    held_tip,
    held_nut,
)

from rc_sdk.policy import Policy

# Protective stop: flange over 0.6 m/s on any substep (contestants/SAFETY.md). Stay well under it,
# bounding the flange by palm speed + |omega| x palm offset, and bounding the command's lead
# over the measured joints so a stall cannot store up a snap.
FLANGE_CAP = float(__import__("os").environ.get("RC_FLANGE_CAP", "0.30"))
DT = 0.05
PALM_OFFSET = 0.20


def flange_speed(q, dq):
    _, _, j = fk(q)
    v = j @ dq
    return (np.linalg.norm(v[:3]) + np.linalg.norm(v[3:]) * PALM_OFFSET) / DT


class CameraPolicy(Policy):
    def load(self):
        self.selector = Selector()
        self.lock = threading.Lock()
        self.episode_id = None
        self.responses = {}

    def act(self, obs):
        with self.lock:
            return self._act(obs)

    def _act(self, obs):
        episode = obs["episode_id"]
        step = obs["step"]
        if self.episode_id != episode:
            if step != 0:
                raise ValueError("New episode requires an initial observation")
            self.responses = {}
            self.episode_id = episode
            self.command = HOME.copy()
            self.plan = self.episode()
        if step in self.responses:
            return self.responses[step]
        self.obs = obs
        try:
            actions = next(self.plan)
        except StopIteration:
            actions = self.chunk(np.zeros((16, 6)), 1)
        self.responses[step] = {"type": "action_chunk", "actions": actions}
        return self.responses[step]

    def chunk(self, deltas, grip):
        return [
            dict(type="joint_delta", values=d.tolist(), gripper=float(grip))
            for d in deltas
        ]

    def current(self):
        p = self.obs["proprio"]
        return np.array(p["ee_pos"]) + [0, 0, 0.187], Rotation.from_quat(
            p["ee_quat"], scalar_first=True
        ).as_matrix()

    def wait(self, count, grip):
        while count:
            n = min(count, 16)
            yield self.chunk(np.zeros((n, 6)), grip)
            count -= n

    def unwind(self, grip):
        # After a stall the command can lead the arm; pull it back so it never snaps.
        for _ in range(20):
            measured = np.array(self.obs["proprio"]["joint_pos"])
            lead = self.command - measured
            if flange_speed(measured, lead) <= FLANGE_CAP:
                return
            back = np.clip(-lead * 0.8, -0.05, 0.05)
            self.command += back
            yield self.chunk(back[None, :], grip)

    def move(self, pos, rot, grip, speed=0.045, settle=3):
        q = solve(self.command, np.asarray(pos), rot)
        q = np.clip(
            q,
            [-6.283, -6.283, -2.7925, -6.283, -6.283, -6.283],
            [6.283, 6.283, 2.7925, 6.283, 6.283, 6.283],
        )
        yield from self.unwind(grip)
        for _ in range(400):
            residual = q - self.command
            if max(abs(residual)) < 0.0002:
                break
            # Keep each joint's incremental move within the action bounds.
            n = min(12, int(np.ceil(max(abs(residual)) / speed)))
            steps = np.arange(n + 1)[:, None]
            path = np.clip(residual, -steps * speed, steps * speed)
            ds = np.diff(path, axis=0)
            v = max(flange_speed(self.command, d) for d in ds)
            if v > FLANGE_CAP:
                ds = ds * (FLANGE_CAP / v)
            self.command += ds.sum(axis=0)
            yield self.chunk(ds, grip)
        yield from self.wait(settle, grip)

    def align(self, target, rotation, grip):
        # A safety limit can scale a requested step. Correct residual palm error
        # from the next proprioceptive observation, including after long transfers.
        for _ in range(5):
            pos, r = self.current()
            error = np.r_[
                np.asarray(target) - pos,
                Rotation.from_matrix(rotation @ r.T).as_rotvec(),
            ]
            if np.linalg.norm(error[:3]) < 0.0015 and np.linalg.norm(error[3:]) < 0.035:
                return
            _, _, j = fk(np.array(self.obs["proprio"]["joint_pos"]))
            dq = np.clip(
                j.T @ np.linalg.solve(j @ j.T + np.eye(6) * 0.0005, error),
                -0.028,
                0.028,
            )
            v = flange_speed(self.command, dq)
            if v > FLANGE_CAP:
                dq = dq * (FLANGE_CAP / v)
            self.command += dq
            yield self.chunk(dq[None, :], grip)
            yield from self.wait(3, grip)

    def turn(self, pos, rot, grip):
        p, r = self.current()
        path = Slerp([0, 1], Rotation.from_matrix([r, rot]))
        for t in np.linspace(0.1, 1, 10):
            yield from self.move(
                p * (1 - t) + pos * t, path(t).as_matrix(), grip, settle=0
            )
        yield from self.wait(5, grip)

    def scan(self, picks):
        frames = []
        seat = None
        for side in (False, True):
            yield from self.move(*scan_pose(side), 1, settle=8)
            pos, rot = self.current()
            eye, cam = camera(pos, rot)
            im = bgr(self.obs["images"]["wrist"])
            frames.append(detect(im, eye, cam, picks))
            if not side:
                first_view = (im, eye, cam)
            candidate = fit_fixture(im, eye, cam) if not side or seat is None else None
            if candidate is None and seat is None:
                candidate = seat_map(im, eye, cam)
            if candidate and seat is None:
                seat = candidate
        measured = {k: measure(k, m, frames[1].get(k)) for k, m in frames[0].items()}
        if seat:
            seats, angle = seat
            toward = np.array([np.sin(angle), -np.cos(angle)])
            bore = seats["bore_m16"][:2]
            for name in ("bolt", "small_bolt"):
                if name not in measured:
                    continue
                p, theta, tilted, length = measured[name]
                gap = (p[:2] - bore) @ toward - 0.118
                p, theta, tilted = fit_bolt(
                    *first_view, p, name, angle, -0.035 < gap < 0.075
                )
                measured[name] = (p, theta, tilted, length)
        if "nut" in measured:
            p, theta, tilted, length = measured["nut"]
            if not tilted:
                p[:2], normal = fit_nut(*first_view, p)
                theta = normal + np.pi / 2
                measured["nut"] = (p, theta, tilted, length)
        print("wrist fit", measured, seat, file=sys.stderr, flush=True)
        return measured, seat

    def grasp(self, p, R, correct=True):
        above = p + [0, 0, 0.20]
        gz = p + [0, 0, 0.115]
        yield from self.move(above, R, 1)
        yield from self.move(gz, R, 1, settle=5)
        if correct:
            yield from self.align(gz, R, 1)
        yield from self.wait(15, 0)
        lift = np.r_[p[:2], 0.32]
        yield from self.move(lift, R, 0, settle=5)

    def episode(self):
        inst = self.obs["instruction"].lower()
        fixture = "nut" in inst and ("pocket" in inst or "hole" in inst)
        parts = (
            ["nut", "small_bolt"]
            if fixture
            else ["washer" if "washer" in inst else "bolt"]
        )
        picks = self.selector.choose(self.obs, parts)
        objects, seat = yield from self.scan(picks)
        if not seat:
            return
        seats, yaw = seat
        for name in parts:
            if name not in objects:
                continue
            pos, theta, tilted, _ = objects[name]
            R = down(theta)
            if not fixture:
                if tilted:
                    bore = seats["bore_m16"][:2]
                    toward = np.array([np.sin(yaw), -np.cos(yaw)])
                    if (pos[:2] - bore) @ toward < 0.19:
                        R = down(yaw - np.pi / 2)
                        pos = pos.copy()
                        pos[:2] -= 0.016 * toward
                        pos[2] += 0.025
                    else:
                        R = down(yaw)
                yield from self.grasp(pos, R)
                place = seats["tray"]
                Rt = down(yaw)
                yield from self.move(np.r_[place[:2], 0.32], Rt, 0)
                yield from self.move(np.r_[place[:2], 0.196], Rt, 0)
                yield from self.wait(16, 1)
                yield from self.move(np.r_[place[:2], 0.32], Rt, 1)
            elif name == "nut":
                if not tilted:
                    yield from self.grasp(pos, R, correct=False)
                    target = yaw + np.pi / 2
                    Rt = down(
                        target + round((theta - target) / (np.pi / 3)) * np.pi / 3
                    )
                    place = seats["hex_m30"]
                    yield from self.move(np.r_[place[:2], 0.31], Rt, 0)
                    yield from self.move(
                        np.r_[place[:2], place[2] + 0.131], Rt, 0, settle=8
                    )
                    yield from self.wait(15, 1)
                    yield from self.move(np.r_[place[:2], 0.33], Rt, 1)
                    continue
                if tilted:
                    # Push the upper half of an edge-standing nut, then remeasure it.
                    normal = np.array([-np.sin(theta), np.cos(theta), 0.0])
                    if normal[0] > 0:
                        normal = -normal
                    shove = down(np.arctan2(normal[1], normal[0]))
                    start = np.r_[pos[:2], 0.159] - 0.07 * normal
                    yield from self.move(start + [0, 0, 0.12], shove, 1)
                    yield from self.wait(18, 0)
                    yield from self.move(start, shove, 0)
                    for dist in np.linspace(0.015, 0.115, 8):
                        yield from self.move(start + dist * normal, shove, 0, settle=0)
                    yield from self.move(
                        start + 0.115 * normal + [0, 0, 0.13], shove, 1
                    )
                    estimate = pos + 0.04 * normal
                    again, _ = yield from self.scan(
                        {name: {"uv": project(estimate, *RIGHT).tolist()}}
                    )
                    if name in again:
                        pos, theta, tilted, _ = again[name]
                        R = down(theta)
                yield from self.grasp(pos, R)
                offset, normal = held_nut(bgr(self.obs["images"]["wrist"]))
                target = yaw + normal
                Rt = down(target + round((theta - target) / (np.pi / 3)) * np.pi / 3)
                place = seats["hex_m30"]
                destination = place + [0, 0, 0.013] - Rt @ offset
                above = destination + [0, 0, 0.07]
                yield from self.move(above, Rt, 0)
                yield from self.align(above, Rt, 0)
                # Release just above the mouth without storing a downward contact force in the arm.
                yield from self.move(
                    destination + [0, 0, 0.014], Rt, 0, speed=0.023, settle=6
                )
                yield from self.wait(12, 0.62)
                yield from self.move(np.r_[place[:2], 0.34], Rt, 0.62)
                yield from self.wait(6, 1)
            else:
                if tilted:
                    toward = np.array([np.cos(theta), np.sin(theta), 0.0])
                    # Sweep the upper shank away from the fixture with closed fingers.
                    # Reacquire the loose part from a fresh camera image after moving it.
                    tangent = np.array([-toward[1], toward[0], 0.0])
                    side = 1 if (seats["bore_m16"][0] - pos[0]) * tangent[0] > 0 else -1
                    tangent *= side
                    shove = down(np.arctan2(toward[1], toward[0]))
                    start = pos - 0.045 * tangent
                    start[2] = 0.179
                    yield from self.move(start + [0, 0, 0.12], shove, 1)
                    yield from self.wait(16, 0)
                    yield from self.move(start, shove, 0, settle=4)
                    for distance in np.linspace(0.012, 0.091, 8):
                        yield from self.move(
                            start
                            + distance * tangent
                            + max(0.0, distance - 0.035) * toward,
                            shove,
                            0,
                            settle=1,
                        )
                    yield from self.move(
                        start + 0.09 * tangent + 0.06 * toward + [0, 0, 0.15], shove, 0
                    )
                    yield from self.wait(6, 1)
                    homepos, homerot, _ = fk(HOME)
                    yield from self.move(homepos, homerot, 1, settle=8)
                    fresh = self.selector.choose(self.obs, [name])
                    again, _ = yield from self.scan(fresh)
                    if name in again:
                        pos, theta, tilted, _ = again[name]
                        R = down(theta)
                axis = np.array([np.cos(theta), np.sin(theta), 0.0])
                g = pos + 0.007 * axis
                yield from self.grasp(g, R, correct=False)
                hole = seats["bore_m16"][:2]
                radial = np.r_[hole, 0.0]
                radial /= np.linalg.norm(radial)
                up = np.array([0.0, 0.0, 1.0])
                upright = np.column_stack([up, np.cross(radial, up), radial])
                dest = np.r_[hole - 0.13 * radial[:2], 0.29]
                yield from self.turn(dest, upright, 0)
                # Measure the position of the held shaft relative to the palm in the wrist image.
                tip = held_tip(bgr(self.obs["images"]["wrist"]))
                base = np.r_[hole, 0.115] - upright @ tip
                yield from self.move(base + [0, 0, 0.045], upright, 0, settle=7)
                yield from self.align(base + [0, 0, 0.045], upright, 0)
                tip = held_tip(bgr(self.obs["images"]["wrist"]))
                base = np.r_[hole, 0.115] - upright @ tip
                yield from self.move(
                    base + [0, 0, 0.008], upright, 0, speed=0.025, settle=8
                )
                yield from self.move(
                    base + [0, 0, -0.026], upright, 0, speed=0.022, settle=12
                )
                yield from self.wait(15, 1)
                yield from self.move(base + [0, 0, 0.115], upright, 1)
