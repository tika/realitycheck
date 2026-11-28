"""Simulator-only ACT demonstration teacher for the bolt and washer tray instructions.

Adapted by Astra from the team's ES controller (faa9956). Construct after each
TabletopEnv.reset(seed) and call act() exactly once per simulator step.
"""

from __future__ import annotations

import mujoco
import numpy as np

NUM_JOINTS = 6
CLAMP = 0.05

# name: (initial value, ES step scale)
PARAMS = {
    "hover": (0.10, 0.03),
    "z_lying": (0.0, 0.02),
    "z_stand": (0.0, 0.02),
    "z_washer": (0.0, 0.02),
    "along": (0.0, 0.02),
    "lateral": (0.0, 0.01),
    "yaw_off": (0.0, 0.15),
    "close_steps": (15.0, 5.0),
    "lift": (0.32, 0.04),
    "tray_dx": (0.0, 0.02),
    "tray_dy": (0.0, 0.02),
    "drop": (0.06, 0.02),
    "gain": (8.0, 2.0),
    "along_lean": (-0.03, 0.02),
    "z_lean": (0.0, 0.02),
}
NAMES = list(PARAMS)
INIT = np.array([v[0] for v in PARAMS.values()])
SCALE = np.array([v[1] for v in PARAMS.values()])
PAD_DEPTH = (
    0.115  # gripperframe site sits this far above the open fingertips' lowest point
)
MIN_TIP_Z = 0.003  # keep the open fingertips just off the table


def _yaw_dir(yaw: float) -> np.ndarray:
    return np.array([np.cos(yaw), np.sin(yaw), 0.0])


class Teacher:
    def __init__(self, env):
        self.env = env
        self.p = dict(zip(NAMES, INIT))
        self.m = env.model
        self.site = env.tip
        self.jacp = np.zeros((3, self.m.nv))
        self.jacr = np.zeros((3, self.m.nv))
        self.phase = 0
        self.scratch = mujoco.MjData(self.m)
        self._sol, self._sol_key = None, None
        self.timer = 0
        if env.task.task_id != "bolt_to_tray":
            raise ValueError("Teacher requires bolt_to_tray")
        self.part = env.task.goals[0].part
        self.shape = env._parts[self.part].part.shape
        tray = env.seats["tray"]
        self.tray_xy = np.asarray(
            tray.world((self.p["tray_dx"], self.p["tray_dy"])), dtype=float
        )
        self.tray_top = float(tray.top_z)
        self.tray_close_dir = _yaw_dir(
            float(tray.yaw)
        )  # tray local x: across the tray, so bolts lie along y
        self._plan_grasp()

    def _plan_grasp(self) -> None:
        env, p = self.env, self.p
        pos, rot = env.part_pose(self.part)
        axis = rot[:, 0]
        if self.shape == "bolt":
            tilt = abs(axis[2])
            h = np.array([axis[0], axis[1], 0.0])
            h /= np.linalg.norm(h) + 1e-9
            if tilt > 0.95:  # standing on its head
                g = pos + p["along"] * axis
                z = g[2] + p["z_stand"]
                close = self._current_close_dir()
            elif (
                tilt > 0.3
            ):  # leaning on the fixture: pinch the raised shank across its axis
                g = pos + p["along_lean"] * axis
                z = g[2] + p["z_lean"]
                close = np.array([-h[1], h[0], 0.0])
            else:  # lying
                g = pos + p["along"] * axis
                z = pos[2] + p["z_lying"]
                close = np.array([-h[1], h[0], 0.0])
            g = g + p["lateral"] * close
        else:
            g, z, close = pos.copy(), pos[2] + p["z_washer"], self._current_close_dir()
        yaw = np.arctan2(close[1], close[0]) + p["yaw_off"]
        self.grasp_xy, self.grasp_z = g[:2], max(z, MIN_TIP_Z) + PAD_DEPTH
        self.grasp_close = self._nearest(_yaw_dir(yaw))
        self.place_close = self._nearest(self.tray_close_dir)

    def _current_close_dir(self) -> np.ndarray:
        y = self.env.data.site_xmat[self.site].reshape(3, 3)[:, 1].copy()
        y[2] = 0.0
        return y / (np.linalg.norm(y) + 1e-9)

    def _nearest(self, c: np.ndarray) -> np.ndarray:
        """Closing direction is 180-degree symmetric: pick the sign needing less wrist rotation."""
        return c if c @ self._current_close_dir() >= 0 else -c

    def _solve(self, target: np.ndarray, close: np.ndarray) -> np.ndarray:
        """Damped-least-squares IK for the gripperframe site on a scratch copy, from the commanded joints."""
        m, d = self.m, self.scratch
        d.qpos[:] = self.env.data.qpos
        q = np.array(self.env.target, dtype=float)
        z_des = np.array([0.0, 0.0, -1.0])
        Rd = np.stack([np.cross(close, z_des), close, z_des], axis=1)
        for _ in range(200):
            d.qpos[:NUM_JOINTS] = q
            mujoco.mj_kinematics(m, d)
            mujoco.mj_comPos(m, d)
            R = d.site_xmat[self.site].reshape(3, 3)
            e_p = target - d.site_xpos[self.site]
            e_r = 0.5 * sum(np.cross(R[:, i], Rd[:, i]) for i in range(3))
            if np.linalg.norm(e_p) < 1e-4 and np.linalg.norm(e_r) < 1e-3:
                break
            mujoco.mj_jacSite(m, d, self.jacp, self.jacr, self.site)
            J = np.vstack([self.jacp[:, :NUM_JOINTS], self.jacr[:, :NUM_JOINTS]])
            e = np.concatenate([e_p, e_r])
            q = q + np.clip(
                J.T @ np.linalg.solve(J @ J.T + 1e-3 * np.eye(6), e), -0.2, 0.2
            )
        return q

    def _ik(self, target: np.ndarray, close: np.ndarray) -> np.ndarray:
        key = (self.phase, tuple(np.round(target, 5)))
        if key != self._sol_key:
            self._sol, self._sol_key = self._solve(target, close), key
        dq = self._sol - np.asarray(self.env.target)
        frac = min(1.0, self.p["gain"] / 8.0)
        step = np.clip(dq * frac, -CLAMP, CLAMP)
        tcp, elbow = self.env._speed.speeds(np.asarray(self.env.target) + step, step)
        return step * min(1.0, 0.32 / max(tcp, elbow, 1e-9))

    def _err(self, target: np.ndarray) -> float:
        return float(np.linalg.norm(self.env.data.site_xpos[self.site] - target))

    def act(self) -> tuple[np.ndarray, float]:
        p = self.p
        gxy, gz = self.grasp_xy, self.grasp_z
        txy = self.tray_xy
        phases = [  # (target xyz, closing dir, gripper, done test)
            (np.r_[gxy, gz + p["hover"]], self.grasp_close, 1.0, "reach"),
            (np.r_[gxy, gz], self.grasp_close, 1.0, "reach"),
            (np.r_[gxy, gz], self.grasp_close, 0.0, "wait"),
            (np.r_[gxy, p["lift"]], self.grasp_close, 0.0, "reach"),
            (np.r_[txy, p["lift"]], self.place_close, 0.0, "reach"),
            (
                np.r_[txy, self.tray_top + PAD_DEPTH + p["drop"]],
                self.place_close,
                0.0,
                "reach",
            ),
            (
                np.r_[txy, self.tray_top + PAD_DEPTH + p["drop"]],
                self.place_close,
                1.0,
                "wait",
            ),
            (np.r_[txy, p["lift"]], self.place_close, 1.0, "hold"),
        ]
        target, close, grip, test = phases[self.phase]
        dq = self._ik(target, close)
        self.timer += 1
        done = False
        if test == "reach":
            done = self._err(target) < 0.008 or self.timer > 150
        elif test == "wait":
            done = self.timer >= max(1, round(p["close_steps"]))
        if done and self.phase < len(phases) - 1:
            self.phase += 1
            self.timer = 0
        return dq, grip
