"""IK and motion primitives for privileged scripted experts (gripperframe site, joint-space moves)."""
from __future__ import annotations

import mujoco
import numpy as np

NUM_JOINTS = 6
CLAMP = 0.05
DOWN = np.array([0.0, 0.0, -1.0])
UP = -DOWN


def unit(v: np.ndarray) -> np.ndarray:
    return v / (np.linalg.norm(v) + 1e-12)


def frame(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Rotation with columns x, y, x cross y (y re-orthogonalised against x)."""
    x = unit(x)
    y = unit(y - (y @ x) * x)
    return np.stack([x, y, np.cross(x, y)], axis=1)


def down_frame(close: np.ndarray) -> np.ndarray:
    """Gripper pointing down, fingers closing along horizontal `close`."""
    return frame(np.cross(close, DOWN), close)


class Arm:
    def __init__(self, env):
        self.env = env
        self.m = env.model
        self.site = env.tip
        self.scratch = mujoco.MjData(self.m)
        self.jacp = np.zeros((3, self.m.nv))
        self.jacr = np.zeros((3, self.m.nv))
        self._key = None
        self._sol = None

    @property
    def pos(self) -> np.ndarray:
        return self.env.data.site_xpos[self.site].copy()

    @property
    def rot(self) -> np.ndarray:
        return self.env.data.site_xmat[self.site].reshape(3, 3).copy()

    def close_dir(self) -> np.ndarray:
        y = self.rot[:, 1]
        return unit(np.array([y[0], y[1], 0.0]))

    def nearest_close(self, c: np.ndarray) -> np.ndarray:
        return c if c @ self.close_dir() >= 0 else -c

    def solve(self, target: np.ndarray, Rd: np.ndarray, iters: int = 300) -> np.ndarray:
        m, d = self.m, self.scratch
        d.qpos[:] = self.env.data.qpos
        q = np.array(self.env.target, dtype=float)
        for _ in range(iters):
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
            q = q + np.clip(J.T @ np.linalg.solve(J @ J.T + 1e-3 * np.eye(6), np.concatenate([e_p, e_r])), -0.2, 0.2)
        return q

    def step_to(self, target: np.ndarray, Rd: np.ndarray, speed: float = 1.0) -> np.ndarray:
        key = (tuple(np.round(target, 3)), tuple(np.round(Rd, 3).ravel()))
        if key != self._key:
            self._sol, self._key = self.solve(target, Rd), key
        return np.clip((self._sol - np.asarray(self.env.target)) * speed, -CLAMP, CLAMP)

    # Generator primitives: each yields (dq, gripper) once per control step.
    def move(self, target_fn, Rd, grip: float, tol: float = 0.006, timeout: int = 150, speed: float = 1.0):
        for t in range(timeout):
            target = target_fn() if callable(target_fn) else target_fn
            yield self.step_to(np.asarray(target, dtype=float), Rd, speed), grip
            if np.linalg.norm(self.pos - target) < tol and t > 2:
                return True
        return False

    def hold(self, target, Rd, grip: float, steps: int):
        for _ in range(max(1, int(round(steps)))):
            yield self.step_to(np.asarray(target, dtype=float), Rd), grip


def _quat(R: np.ndarray) -> np.ndarray:
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, np.ascontiguousarray(R).ravel())
    return q


def _mat(q: np.ndarray) -> np.ndarray:
    R = np.zeros(9)
    mujoco.mju_quat2Mat(R, q)
    return R.reshape(3, 3)


def slerp(R0: np.ndarray, R1: np.ndarray, s: float) -> np.ndarray:
    q0, q1 = _quat(R0), _quat(R1)
    if q0 @ q1 < 0:
        q1 = -q1
    dot = float(np.clip(q0 @ q1, -1.0, 1.0))
    if dot > 0.9995:
        q = q0 + s * (q1 - q0)
    else:
        th = np.arccos(dot)
        q = (np.sin((1 - s) * th) * q0 + np.sin(s * th) * q1) / np.sin(th)
    return _mat(q / np.linalg.norm(q))


def turn(arm: Arm, target, Rd, grip: float, n: int = 30, max_sub: int = 8):
    """Move and reorient along a slerp path, re-solving IK from the previous waypoint (no wild joint flips)."""
    p0, R0 = arm.pos, arm.rot
    target = np.asarray(target, dtype=float)
    for i in range(1, n + 1):
        s = i / n
        pi, Ri = p0 + s * (target - p0), slerp(R0, Rd, s)
        for _ in range(max_sub):
            dq = arm.step_to(pi, Ri)
            yield dq, grip
            if np.abs(arm._sol - np.asarray(arm.env.target)).max() < 0.01:  # noqa: SLF001
                break
