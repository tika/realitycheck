"""Forward and inverse kinematics from the nominal robot drawing."""

import json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

SPEC = json.loads(Path(__file__).with_name("robot.json").read_text())
HOME = np.array(SPEC["home"])
A = np.array(SPEC["anchors"])
W = np.array(SPEC["axes"])
P = np.array(SPEC["pos"])
R0 = np.array(SPEC["rot"])
OFFSET = np.array(SPEC["campos"])
MOUNT = np.array(SPEC["camrot"])


def fk(q):
    r = np.eye(3)
    t = np.zeros(3)
    axes = []
    anchors = []
    turns = Rotation.from_rotvec(W * (q - HOME)[:, None]).as_matrix()
    for a, w, turn in zip(A, W, turns):
        axes.append(r @ w)
        anchors.append(r @ a + t)
        t += r @ (a - turn @ a)
        r = r @ turn
    tip = r @ P + t
    jac = np.vstack((np.cross(axes, tip - np.array(anchors)).T, np.array(axes).T))
    return tip, r @ R0, jac


def solve(q, p, r):
    q = q.copy()
    for _ in range(120):
        pos, rot, j = fk(q)
        e = np.r_[p - pos, Rotation.from_matrix(r @ rot.T).as_rotvec()]
        if np.linalg.norm(e) < 0.0003:
            break
        q += np.clip(
            j.T @ np.linalg.solve(j @ j.T + np.eye(6) * 0.0005, e), -0.18, 0.18
        )
    return q


def camera(pos, rot):
    return pos + rot @ OFFSET, rot @ MOUNT


def ray(uv, z, eye, rot, f):
    u, v = uv
    d = rot @ np.array([(u - 319.5) / f, (179.5 - v) / f, -1])
    return eye + d * ((z - eye[2]) / d[2])


def down(yaw):
    return Rotation.from_euler("z", yaw).as_matrix() @ np.diag([1, -1, -1])


def survey():
    # Park fingers along the edge of the workcell and look back toward its centre.
    rot = down(np.pi / 2)
    z = 0.52
    eye, cam = camera(np.array([0.0, 0.0, z]), rot)
    middle = ray([319.5, 179.5], 0.02, eye, cam, SPEC["focal"])
    return np.r_[[0.62, -0.15] - middle[:2], z], rot


def scan_pose(second=False):
    center = np.array([0.625, -0.205, 0.0])
    eye = center + np.array([0.0, -0.15 if second else 0.0, 0.56])
    back = eye - center
    back /= np.linalg.norm(back)
    right = np.array([1.0, 0.0, 0.0])
    up = np.cross(back, right)
    cam = np.column_stack([right, up, back])
    palm = cam @ MOUNT.T
    return eye - palm @ OFFSET, palm


def project(x, eye, rot, focal):
    xyz = (np.asarray(x) - eye) @ rot
    return np.stack(
        (
            319.5 - focal * xyz[..., 0] / xyz[..., 2],
            179.5 + focal * xyz[..., 1] / xyz[..., 2],
        ),
        axis=-1,
    )
