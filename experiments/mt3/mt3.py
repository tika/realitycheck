"""MT3-style skill (Dreczkowski et al., "Learning a Thousand Tasks in a Day", arxiv 2511.10110).

Decomposition + retrieval + trajectory transfer, adapted to the Reality Check cell:
  * a demo is a teacher episode split at every gripper close into pick/place cycles;
  * each cycle's APPROACH (until the gripper closes) is stored in the frame of the part it picks,
    its INTERACTION (carry, place, release, retreat) in the frame of the place target: the seat
    (fixture yaw) for seat goals, or the start pose of the `on` part for stacking goals;
  * at test time the demo whose key (goal family, part drawings, start pose class) matches and whose
    relative geometry is nearest is retrieved, re-expressed in the perceived frames, and replayed as
    natalie's Stage list, so her Mover applies speed, joint and safety-box limits.

Frames are planar: (x, y, yaw) plus z kept absolute (the table and fixture heights do not move).
"""
from __future__ import annotations

import math
import pickle
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------- frames


def yaw_of(R: np.ndarray, kind: str) -> float:
    """Planar yaw of a part from its body rotation. Bolt body x points tip->head (engine convention)."""
    x = R[:, 0]
    if abs(x[2]) > 0.9:            # axis vertical (standing bolt): fall back to body y
        x = R[:, 1]
    return math.atan2(x[1], x[0])


def pose_class(R: np.ndarray, kind: str) -> str:
    if kind != "bolt":
        return "lying" if abs(R[2, 2]) > 0.7 else "on_edge"
    z = R[2, 0]                    # head direction, vertical component
    if z < -0.75:
        return "standing"
    if z < -0.30:
        return "leaning"
    return "lying"


def rotz(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


@dataclass
class Frame:
    x: float
    y: float
    yaw: float

    def to_local(self, p, R):
        Rz = rotz(-self.yaw)
        q = Rz @ (np.asarray(p) - [self.x, self.y, 0.0])
        return q, Rz @ R

    def to_world(self, p, R):
        Rz = rotz(self.yaw)
        return Rz @ np.asarray(p) + [self.x, self.y, 0.0], Rz @ R


# ---------------------------------------------------------------- demos


@dataclass
class Cycle:
    part: str                      # task part id picked in this cycle
    drawing: str                   # e.g. bolt_m24x70
    pose: str                      # start pose class of the picked part
    target: str                    # "seat:<id>" or "on:<part id>"
    approach: list                 # [(p_local_part, R_local_part, gripper)]
    interact: list                 # [(p_local_target, R_local_target, gripper)]
    rel: np.ndarray = field(default_factory=lambda: np.zeros(3))  # part frame in target frame (x, y, yaw)
    held: np.ndarray = field(default_factory=lambda: np.zeros(2))  # held part xy minus grip xy after lift, target frame


@dataclass
class Demo:
    task: str
    family: str
    seed: int
    score: float
    cycles: list


def family_of(task_id: str) -> str:
    return task_id.split("_")[0]


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def segment(task, start, fixture, seats, traj, keep_every=4, part_xy=None, handled=None) -> list[Cycle]:
    """Split a recorded trajectory [(grip_xyz, R, gripper_cmd)] at every gripper close into cycles.
    handled[i]: id of the part the teacher works on at step i. A goal may take several cycles (regrasp):
    first approach -> part start frame; later approaches -> "relocate:<part>" (re-measured at replay);
    intermediate put-downs -> "start0:<part>" (world-aligned frame at the part's start); last -> goal target."""
    goals = {g["part"]: g for g in task["goals"]}
    closes = [i for i in range(1, len(traj)) if traj[i][2] < 0.5 <= traj[i - 1][2]]
    who = [(handled[c] if handled else list(goals)[min(k, len(goals) - 1)]) for k, c in enumerate(closes)]
    cycles, prev_end, seen = [], 0, set()
    for k, c in enumerate(closes):
        pid = who[k]
        if pid not in goals:
            continue
        g = goals[pid]
        drawing = next(p["part"] for p in task["parts"] if p["id"] == pid)
        kind = drawing.split("_")[0]
        p0, R0 = start[pid]
        first = pid not in seen
        seen.add(pid)
        last = all(w != pid for w in who[k + 1:])
        end = closes[k + 1] if k + 1 < len(closes) else len(traj)
        if first:
            pf, app_frame = Frame(p0[0], p0[1], yaw_of(R0, kind)), "part:" + pid
        else:
            pp = part_xy[c][pid] if part_xy is not None else p0
            pf, app_frame = Frame(pp[0], pp[1], 0.0), "relocate:" + pid
        if last:
            if g.get("seat"):
                s_ = seats[g["seat"]]
                tf, target = Frame(s_[0], s_[1], fixture[2]), "seat:" + g["seat"]
            else:
                q0, Q0 = start[g["on"]]
                okind = next(p["part"] for p in task["parts"] if p["id"] == g["on"]).split("_")[0]
                tf, target = Frame(q0[0], q0[1], yaw_of(Q0, okind)), "on:" + g["on"]
        else:
            tf, target = Frame(p0[0], p0[1], 0.0), "start0:" + pid
        cl = min(c + 16, end - 1)
        app_idx = list(range(prev_end, c + 1, keep_every)) + [c, cl]
        int_idx = list(range(cl, end, keep_every)) + [end - 1]
        approach = [(*pf.to_local(traj[i][0], traj[i][1]), traj[i][2]) for i in app_idx]
        interact = [(*tf.to_local(traj[i][0], traj[i][1]), traj[i][2]) for i in int_idx]
        rel_p, _ = tf.to_local([pf.x, pf.y, 0.0], np.eye(3))
        cyc = Cycle(pid, drawing, pose_class(R0, kind) if first else "regrasp", target, approach, interact,
                    np.array([rel_p[0], rel_p[1], wrap(pf.yaw - tf.yaw)]))
        cyc.app_frame = app_frame
        cycles.append(cyc)
        prev_end = end
    return cycles


class Library:
    def __init__(self, demos: list[Demo]):
        self.demos = demos

    @classmethod
    def load(cls, path) -> "Library":
        return cls(pickle.loads(Path(path).read_bytes()))

    def save(self, path) -> None:
        Path(path).write_bytes(pickle.dumps(self.demos))

    def retrieve(self, family: str, keys: list[tuple[str, str]], rels: list[np.ndarray]) -> Demo | None:
        """keys: per cycle (drawing, pose class). rels: per cycle part-in-target (x, y, yaw)."""
        best, best_d = None, math.inf
        for d in self.demos:
            firsts = [c for c in d.cycles if c.pose != "regrasp"]
            if d.family != family or len(firsts) != len(keys):
                continue
            if any((c.drawing.split("_")[0], c.pose) != (k[0].split("_")[0], k[1]) for c, k in zip(firsts, keys)):
                continue
            size_pen = sum(0.0 if c.drawing == k[0] else 0.05 for c, k in zip(firsts, keys))
            dist = size_pen + sum(np.linalg.norm(c.rel[:2] - r[:2]) + 0.05 * abs(wrap(c.rel[2] - r[2]))
                                  for c, r in zip(firsts, rels))
            if dist < best_d:
                best, best_d = d, dist
        return best


# ---------------------------------------------------------------- replay as natalie Stages

NEAR_XY = 0.09     # m, horizontal radius around the object that is transferred from the demo
NEAR_Z = 0.22      # m, world z below which demo points are transferred
TRANSIT_Z = 0.26   # m, grip-point height for moves between objects
import os as _os
SOFT = _os.environ.get('MT3_SOFT', '0') == '1'
SOFT_STEPS = int(_os.environ.get('MT3_SOFT_STEPS', '10'))


def plan_from_demo(demo: Demo, part_frames: dict, target_frames: dict, Stage, limit=60, locate=None, **_):
    """Re-express a retrieved demo in the perceived frames and return natalie Stage objects.
    part_frames / target_frames: part id -> Frame (start pose of the part / its goal target).
    locate(pid) -> current world xy of a part (re-measured before a re-pick)."""
    stages = []
    for c in demo.cycles:
        pid = c.part
        pf0 = part_frames[pid]
        af = getattr(c, "app_frame", "part:" + pid)
        if af.startswith("relocate:"):
            cache = {}

            def frame_fn(pid=pid, cache=cache):
                if "f" not in cache:
                    xy = locate(pid) if locate else (pf0.x, pf0.y)
                    cache["f"] = Frame(float(xy[0]), float(xy[1]), 0.0)
                return cache["f"]
        else:
            frame_fn = (lambda f=pf0: f)
        if c.target.startswith("start0:"):
            tfn = (lambda f=Frame(pf0.x, pf0.y, 0.0): f)
        else:
            tfn = (lambda f=target_frames[pid]: f)
        for seg, ffn, tag in ((c.approach, frame_fn, "app"), (c.interact, tfn, "int")):
            near = [i for i, (pp, _, _) in enumerate(seg) if math.hypot(pp[0], pp[1]) < NEAR_XY and pp[2] < NEAR_Z]
            if not near:
                continue
            seg = seg[near[0]:near[-1] + 1]

            def W(p, R, ffn=ffn):
                return ffn().to_world(p, R)

            def lazy(p, R, z=None, ffn=ffn):
                def t(kin, q, log):
                    w = ffn().to_world(p, R)[0]
                    return w if z is None else np.r_[w[:2], z]
                return t

            def lazyR(p, R, ffn=ffn):
                return lambda kin, q, log: ffn().to_world(p, R)[1]

            g0 = 0.0 if seg[0][2] < 0.5 else 1.0
            stages.append(Stage(f"{tag}-transit", lazy(seg[0][0], seg[0][1], TRANSIT_Z), lazyR(seg[0][0], seg[0][1]),
                                g0, 250, "reached"))
            last_g = None
            for j, (pp, R, g) in enumerate(seg):
                gc = 0.0 if g < 0.5 else 1.0
                if last_g is not None and gc != last_g:
                    ahead = j
                    while ahead + 1 < len(seg) and (seg[ahead + 1][2] < 0.5) == (g < 0.5) and ahead - j < 4:
                        ahead += 1
                    stages.append(Stage(f"{tag}-grip{j}", lazy(seg[ahead][0], seg[ahead][1]), lazyR(pp, R), gc, 30, "still"))
                else:
                    if SOFT and j < len(seg) - 1:
                        # in-between waypoint: move toward it for a bounded number of steps, then go on
                        stages.append(Stage(f"{tag}-{j}", lazy(pp, R), lazyR(pp, R), gc, SOFT_STEPS, "count"))
                    else:
                        stages.append(Stage(f"{tag}-{j}", lazy(pp, R), lazyR(pp, R), gc, limit, "reached"))
                last_g = gc
            stages.append(Stage(f"{tag}-up", lazy(seg[-1][0], seg[-1][1], TRANSIT_Z), lazyR(seg[-1][0], seg[-1][1]),
                                0.0 if seg[-1][2] < 0.5 else 1.0, 120, "reached"))
    return stages
