"""Simulate before acting: rebuild the perceived scene in MuJoCo and run a candidate plan in it.

Everything here is built from what the policy already ships: the arm and 2F-140 from assets/robot.xml
(UR12e and Robotiq licences in assets/), the fixture's seats from assets/cell.json, and the parts from
their ISO 4017 / 4032 / 7089 dimensions (cell.json `parts`). assets/sim_assets.json (tools/export_sim_assets.py)
adds the 2F-140 link collision hulls (BSD, LICENSE-2F140) and the parts' mass properties and nut hulls
(SimReady Hardware, CC BY 4.0, attribution in the file). No engine file is copied: the fixture is our own
primitive rebuild (boxes for the slab, tray and block; 24-sided rings of boxes for each bore and its 45
degree mouth chamfer; six walls for each hex pocket and its lead-in).

A candidate is what the rc_v1 Mover already runs: a list of Stage (name, world grip-point target, tool
rotation, gripper 1 open .. 0 closed, step limit, end condition). `simulate()` runs a fresh rc_v1 Mover in a
closed loop against the simulated arm, with the engine's servo law (20 Hz joint deltas, 10 substeps of
5 ms, 0.1 s servoJ lookahead, PD gains as in robot.xml) and its TCP-force protective stop, and reports
the part's pose after each stage. A plan's lazy stage targets are cloned with their closures, so a
simulated run never writes into the plan that will really run.

    sim = SimCheck()
    scene = sim.scene(target, fixture)               # target = perception.PartEstimate, fixture = (x, y, yaw)
    out = sim.simulate(scene, stages, q, opening)    # dict: lifted, final pose, per-stage log, stop, timing

In the policy (all off by default):
  RC_SIM_CHOOSE=1   where rc_v1 loads a whole bolt plan (families insert / stand_tray / standing_tray /
                    leaning_tray, RC_SIM_FAMILIES), simulate rc_v1's plan and its candidates on the estimate
                    and K-1 perturbed samples (RC_SIM_K, default 4) over a few held /act calls (0.7 s each)
                    and run the best; rc_v1's plan is kept unless another does strictly better.
  RC_SIM_HELD=1     for a leaning bolt's insertion, add the candidate "sim_held": rc_v1's plan lining the bolt
                    up from its simulated in-hand pose (insert_plan's measure_held hook).
  RC_SIM_POSES      only engage for these estimated poses, e.g. "leaning".
Other skills join as candidates with register_candidate(family, name, builder(kin, q, target) -> stages).
"""
from __future__ import annotations

import copy
import math
import os
import time
import types
from dataclasses import dataclass, field

import numpy as np

from .geometry import ASSETS, BASE_Z, CELL, seat_local
from .strategy import Mover
from .kinematics import Kinematics as _Kinematics


SIM_CHOOSE = os.environ.get("RC_SIM_CHOOSE", "0") == "1"
PHYSICS_DT = 0.005
SUBSTEPS = 10
CONTROL_DT = SUBSTEPS * PHYSICS_DT
LOOKAHEAD_ALPHA = PHYSICS_DT / 0.1
ARM_KP = np.array([2000.0, 2000.0, 2000.0, 500.0, 500.0, 500.0])
ARM_KV = np.array([237.0, 232.0, 105.0, 13.0, 11.0, 10.0])
JOINT_STEP_CLAMP = 0.05
TCP_FORCE_LIMIT = 150.0                  # N: the protective stop (contestants/SAFETY.md)

PART_FRICTION = [1.2, 0.04, 0.001]       # parts against the table and pads (engine values)
FIXTURE_FRICTION = [0.4, 0.02, 0.001]    # printed PLA; priority 1 so part-fixture contacts use it
TABLE_FRICTION = [1.1, 0.005, 0.0001]
PART_DENSITY = 680.0
# Dataset masses (g) of the printed parts: our primitives drop the threads, so densities are scaled to these.
PART_MASS_G = {"bolt_m16x50": 9.2, "bolt_m24x70": 29.7, "bolt_m30x100": 64.5, "nut_m24": 10.6, "nut_m30": 21.0,
               "nut_m36": 36.2, "washer_m33": 6.5, "nut_m12": 1.4, "nut_m16": 3.3, "nut_m20": 6.2,
               "washer_m12": 0.5, "washer_m16": 1.0, "washer_m20": 1.5}
FIXTURE = {"half": (0.125, 0.115), "slab_z": 0.004, "tray_x": (-0.121, -0.026), "tray_y": 0.111,
           "wall": 0.004, "wall_top": 0.022, "block_x": (-0.026, 0.125), "top": 0.115}
RING = 24          # the engine's hole polygon: 24 sides, inradius = the bore radius
MARGIN = 0.004
PART_JOINT_DAMPING = 0.002
try:   # engine-matched physics data (tools/export_sim_assets.py): gripper link hulls, part mass properties
    import json as _json
    SIM_ASSETS = _json.loads((ASSETS / "sim_assets.json").read_text())
except (OSError, ValueError):
    SIM_ASSETS = {}


def _rotz(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def _roty(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def _quat(R: np.ndarray) -> list[float]:
    import mujoco
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, np.ascontiguousarray(R, float).reshape(-1))
    return [float(v) for v in q]


def _frame_x_to(u: np.ndarray, up_hint=(0.0, 0.0, 1.0)) -> np.ndarray:
    """Rotation whose x column is `u` (unit), z as close to `up_hint` as possible."""
    u = np.asarray(u, float) / np.linalg.norm(u)
    h = np.asarray(up_hint, float)
    if abs(u @ h) > 0.95:
        h = np.array([1.0, 0.0, 0.0]) if abs(u[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    z = h - (h @ u) * u
    z /= np.linalg.norm(z)
    return np.column_stack((u, np.cross(z, u), z))


@dataclass
class Scene:
    """The perceived world one candidate is checked in (all world frame, metres)."""
    part_id: str
    pos: np.ndarray
    rot: np.ndarray
    fixture: tuple
    pose: str = "lying"
    others: list = field(default_factory=list)   # [(part_id, pos, rot)] parts near the target


def _hex_verts(across_flats: float, half: float, axis: str) -> list[float]:
    """Hexagonal prism about `axis`: a bolt head (x; one flat facing -z) or a nut (z; flats facing +-x)."""
    rc = across_flats / math.sqrt(3.0)
    out = []
    for sgn in (-1.0, 1.0):
        for k in range(6):
            if axis == "x":    # corners at 0, 60.. deg in the y-z plane: flats at 30 + 60k, one facing -z
                a = math.radians(60 * k)
                out += [sgn * half, rc * math.cos(a), rc * math.sin(a)]
            else:              # z axis: corners at 30 + 60k, so the flats face +-x
                a = math.radians(30 + 60 * k)
                out += [rc * math.cos(a), rc * math.sin(a), sgn * half]
    return out


def _clone_value(v, memo):
    if isinstance(v, types.FunctionType):
        return _clone_fn(v, memo)
    return copy.deepcopy(v, memo)


def _clone_fn(f, memo):
    """A copy of `f` with its own closure: plans keep per-plan state (a dict, a _Path) in the closures of
    their lazy stage targets, and a simulated run must not write into the real plan's state."""
    if id(f) in memo:
        return memo[id(f)]
    cells = None
    if f.__closure__:
        cells = []
        for c in f.__closure__:
            try:
                cells.append(types.CellType(_clone_value(c.cell_contents, memo)))
            except ValueError:          # an empty cell (a name assigned later in the enclosing function)
                cells.append(types.CellType())
        cells = tuple(cells)
    g = types.FunctionType(f.__code__, f.__globals__, f.__name__, f.__defaults__, cells)
    g.__kwdefaults__ = f.__kwdefaults__
    memo[id(f)] = g
    return g


def clone_stages(stages) -> list:
    """Deep copy of a plan, its lazy targets' closures included (shared once per plan, as in the original)."""
    memo: dict = {}
    out = []
    for st in stages:
        c = copy.copy(st)
        c.target = _clone_value(st.target, memo)
        c.rotation = _clone_value(st.rotation, memo)
        out.append(c)
    return out


def fast_kinematics():
    """The policy's Kinematics with set_joints doing positions and Jacobian terms only (mj_kinematics +
    mj_comPos): the Mover reads joint origins, the grip point and Jacobians, never contacts, so its
    numbers are unchanged, but a full mj_forward (collisions and the constraint solve) cost up to 0.7 ms
    a call in folded poses."""
    from . import kinematics as K

    class FastKinematics(K.Kinematics):
        def set_joints(self, q) -> None:
            self.data.qpos[:6] = q
            self.mj.mj_kinematics(self.model, self.data)
            self.mj.mj_comPos(self.model, self.data)

        def step_towards(self, q, opening: float, target, rot_target):
            """Kinematics.step_towards with the rotation error as one row-wise cross product (same numbers)."""
            mj, m = self.mj, self.model
            self.set_joints(q)
            jp, jr = np.zeros((3, m.nv)), np.zeros((3, m.nv))
            point = self.grip_point(opening)
            mj.mj_jac(m, self.data, jp, jr, point - K.OFFSET, self.body)
            err = np.asarray(target, float) - point
            dist = float(np.linalg.norm(err))
            if dist > K.MAX_POS_ERROR:
                err *= K.MAX_POS_ERROR / dist
            cur = self.data.site_xmat[self.site].reshape(3, 3)
            rerr = 0.5 * np.cross(cur.T, np.asarray(rot_target, float).T).sum(0)
            J = np.vstack((jp[:, :6], jr[:, :6]))
            upd = np.linalg.solve(J.T @ J + K.IK_DAMPING * np.eye(6), J.T @ np.concatenate((err, rerr)))
            return np.clip(K.IK_GAIN * upd, -K.MAX_JOINT_STEP, K.MAX_JOINT_STEP), dist, float(np.linalg.norm(rerr))

    return FastKinematics()


class SimCheck:
    def __init__(self, kin=None):
        import mujoco
        self.mj = mujoco
        # its own kinematics: the Mover's IK and safety checks run on it exactly as in the real loop
        self.kin = kin if kin is not None else fast_kinematics()
        self.g = CELL["gripper"]
        self.robot_xml = (ASSETS / "robot.xml").read_text()
        # A plan's lazy stage targets keep the arm kinematics in their closures (directly or in a _Path):
        # copying a plan for simulation shares it instead of duplicating its MuJoCo model. Set on first use, so
        # the policy is untouched while RC_SIM_CHOOSE is off.
        _Kinematics.__deepcopy__ = lambda self_, memo: self_
        self.build_s = 0.0

    # ------------------------------------------------------------------ scene
    def scene(self, part, fixture, others=()) -> Scene:
        """Scene from a perception.PartEstimate (xy, axis_xy, pose, head_xyz/tip_xyz, flat_yaw)."""
        pid = part.part_id
        p = CELL["parts"][pid]
        pose = getattr(part, "pose", None) or ("lying" if p["shape"] == "bolt" else "flat")
        xy = np.asarray(part.xy, float)
        if p["shape"] == "bolt":
            half_total = 0.5 * (p["length"] + p["head_height"])
            head_x = p["head_local_x"]
            axis = np.r_[np.asarray(part.axis_xy, float), 0.0]
            head, tip = getattr(part, "head_xyz", None), getattr(part, "tip_xyz", None)
            if pose == "standing":
                hint = axis if np.linalg.norm(axis) > 0 else np.array([1.0, 0.0, 0.0])
                rot = _frame_x_to(np.array([0.0, 0.0, -1.0]), up_hint=hint)
                pos = np.r_[xy, half_total + 0.0005]
            elif pose == "leaning" and head is not None and tip is not None:
                u = np.asarray(head, float) - np.asarray(tip, float)
                u /= np.linalg.norm(u)
                rot = _frame_x_to(u)
                pos = np.asarray(head, float) - head_x * u
            else:
                if head is not None and tip is not None and np.linalg.norm(np.asarray(head)[:2] - np.asarray(tip)[:2]) > 1e-3:
                    axis = np.r_[np.asarray(head, float)[:2] - np.asarray(tip, float)[:2], 0.0]
                axis /= max(np.linalg.norm(axis), 1e-9)
                rot = _frame_x_to(axis)
                pos = np.r_[xy, 0.5 * p["across_flats"] + 0.0005]
                pose = "lying"
        elif p["shape"] == "nut":
            yaw = float(part.flat_yaw) if getattr(part, "flat_yaw", None) is not None else 0.0
            if pose == "on_edge":
                z = np.r_[np.asarray(part.axis_xy, float), 0.0]
                z /= max(np.linalg.norm(z), 1e-9)
                x = np.array([0.0, 0.0, -1.0])     # body z (the hole) horizontal, a flat (body x) facing down
                rot = np.column_stack((x, np.cross(z, x), z))
                pos = np.r_[xy, 0.5 * p["across_flats"] + 0.0005]
            else:
                rot = _rotz(yaw)
                pos = np.r_[xy, 0.5 * p["thickness"] + 0.0005]
                pose = "flat"
        else:
            rot = np.eye(3)
            pos = np.r_[xy, 0.5 * p["thickness"] + 0.0005]
            pose = "flat"
        return Scene(pid, pos, rot, tuple(float(v) for v in fixture), pose, list(others))

    def _add_part(self, spec, name: str, pid: str, pos, rot) -> None:
        mj = self.mj
        p = CELL["parts"][pid]
        body = spec.worldbody.add_body(name=name, pos=[float(v) for v in pos], quat=_quat(rot))
        joint = body.add_freejoint(name=f"{name}_free")
        joint.damping = [PART_JOINT_DAMPING, 0.0, 0.0]
        data = SIM_ASSETS.get("parts", {}).get(pid, {})
        geoms = []
        if p["shape"] == "bolt":
            half_total = 0.5 * (p["length"] + p["head_height"])
            mesh = f"{name}_head"
            spec.add_mesh(name=mesh, uservert=_hex_verts(p["across_flats"], 0.5 * p["head_height"], "x"))
            geoms.append(dict(type=mj.mjtGeom.mjGEOM_MESH, meshname=mesh, pos=[p["head_local_x"], 0, 0]))
            geoms.append(dict(type=mj.mjtGeom.mjGEOM_CYLINDER, size=[0.5 * p["diameter"], 0.5 * p["length"], 0],
                              pos=[-half_total + 0.5 * p["length"], 0, 0],
                              quat=[math.cos(math.pi / 4), 0.0, math.sin(math.pi / 4), 0.0]))
            vol = math.sqrt(3) / 2 * p["across_flats"] ** 2 * p["head_height"] \
                + math.pi * (0.5 * p["diameter"]) ** 2 * p["length"]
        elif p["shape"] == "nut":
            mesh = f"{name}_hull"
            verts = [c for v in data["hull"] for c in v] if "hull" in data else \
                _hex_verts(p["across_flats"], 0.5 * p["thickness"], "z")
            spec.add_mesh(name=mesh, uservert=verts)
            geoms.append(dict(type=mj.mjtGeom.mjGEOM_MESH, meshname=mesh))
            vol = math.sqrt(3) / 2 * p["across_flats"] ** 2 * p["thickness"]
        else:
            r_in, r_out, t = 0.5 * p["hole"], 0.5 * p["outer_diameter"], p["thickness"]
            rc = 0.5 * (r_in + r_out)
            for k in range(16):
                a = 2 * math.pi * k / 16
                geoms.append(dict(type=mj.mjtGeom.mjGEOM_BOX, pos=[rc * math.cos(a), rc * math.sin(a), 0],
                                  quat=_quat(_rotz(a)), size=[0.5 * (r_out - r_in), math.tan(math.pi / 16) * r_out, 0.5 * t]))
            vol = math.pi * (r_out ** 2 - r_in ** 2) * t
        density = PART_MASS_G.get(pid, PART_DENSITY * vol * 1000) / 1000.0 / vol
        if "inertia_per_density" in data:     # the engine's own mass properties (dataset volume x 680 kg/m3)
            body.explicitinertial = 1
            body.mass = float(data["volume_m3"]) * PART_DENSITY
            body.ipos = [float(v) for v in data["com"]]
            body.fullinertia = [PART_DENSITY * float(v) for v in data["inertia_per_density"]]
            density = 0.0
        for i, kw in enumerate(geoms):
            body.add_geom(name=f"{name}_hit{i}", friction=PART_FRICTION, density=density, condim=4,
                          solref=[0.01, 1.0], **kw)

    def _add_fixture(self, spec, fixture) -> None:
        """Our primitive rebuild of the printed fixture at world pose (x, y, yaw)."""
        mj = self.mj
        fx, fy, fyaw = fixture
        Rf = _rotz(fyaw)
        wb = spec.worldbody
        n = [0]

        def box(c_local, half, R_local=np.eye(3)):
            c = Rf @ np.asarray(c_local, float) + [fx, fy, 0.0]
            n[0] += 1
            wb.add_geom(name=f"fix{n[0]}", type=mj.mjtGeom.mjGEOM_BOX, pos=[float(v) for v in c],
                        quat=_quat(Rf @ R_local), size=[float(v) for v in half], friction=FIXTURE_FRICTION,
                        priority=1, condim=4, solref=[0.01, 1.0], rgba=[0.1, 0.8, 0.9, 1])

        F = FIXTURE
        hx, hy = F["half"]
        box([0, 0, 0.5 * F["slab_z"]], [hx, hy, 0.5 * F["slab_z"]])
        # tray walls: outer -x wall and the two +-y walls (the block face is the +x wall)
        wz = 0.5 * (F["wall_top"] + F["slab_z"])
        wh = 0.5 * (F["wall_top"] - F["slab_z"])
        x0, x1 = -hx, F["block_x"][0]
        box([x0 + 0.5 * F["wall"], 0, wz], [0.5 * F["wall"], hy, wh])
        for s in (-1, 1):
            box([0.5 * (x0 + x1), s * (hy - 0.5 * F["wall"]), wz], [0.5 * (x1 - x0), 0.5 * F["wall"], wh])
        # block: solid except a square cut around each seat, filled by the seat's own geometry
        feats = []
        for name, seat in CELL["seats_nominal_world"].items():
            if seat["kind"] == "hole_vertical":
                feats.append((name, seat, seat_local(name), 0.5 * seat["diameter"] + seat["chamfer"] + MARGIN))
            elif seat["kind"] == "hex_pocket":
                feats.append((name, seat, seat_local(name), seat["across_flats"] / math.sqrt(3.0) + seat["chamfer"] + MARGIN))
        bx0, bx1 = F["block_x"]
        top, base = F["top"], F["slab_z"]
        xs = sorted({bx0, bx1, *[c[0] - h for _, _, c, h in feats], *[c[0] + h for _, _, c, h in feats]})
        ys = sorted({-hy, hy, *[c[1] - h for _, _, c, h in feats], *[c[1] + h for _, _, c, h in feats]})
        for i in range(len(xs) - 1):
            run = None
            for j in range(len(ys) - 1):
                cx, cy = 0.5 * (xs[i] + xs[i + 1]), 0.5 * (ys[j] + ys[j + 1])
                inside = any(abs(cx - c[0]) < h and abs(cy - c[1]) < h for _, _, c, h in feats)
                if not inside and run is None:
                    run = ys[j]
                last = j == len(ys) - 2
                if (inside or last) and run is not None:
                    yend = ys[j] if inside else ys[j + 1]
                    if yend - run > 1e-6:
                        box([cx, 0.5 * (run + yend), 0.5 * (top + base)],
                            [0.5 * (xs[i + 1] - xs[i]), 0.5 * (yend - run), 0.5 * (top - base)])
                    run = None
        for name, seat, c, h in feats:
            floor, ch = seat["floor_z"], seat["chamfer"]
            box([c[0], c[1], 0.5 * (floor + base)], [h, h, 0.5 * (floor - base)])
            if seat["kind"] == "hole_vertical":
                r, sides, flat0 = 0.5 * seat["diameter"], RING, math.pi / RING
            else:
                r, sides, flat0 = 0.5 * seat["across_flats"], 6, math.pi / 2   # flats facing +-y
            r_out = h * math.sqrt(2.0)
            tw = math.tan(math.pi / sides)
            for k in range(sides):
                a = flat0 + 2 * math.pi * k / sides
                Rz = _rotz(a)
                er = Rz[:, 0]
                rad = 0.5 * (r + r_out)            # wall below the mouth chamfer, inner face at r
                box([c[0] + rad * er[0], c[1] + rad * er[1], 0.5 * (floor + top - ch)],
                    [0.5 * (r_out - r), tw * r_out, 0.5 * (top - ch - floor)], Rz)
                rad2 = 0.5 * (r + ch + r_out)      # wall beside the chamfer, inner face at r + ch
                box([c[0] + rad2 * er[0], c[1] + rad2 * er[1], top - 0.5 * ch],
                    [0.5 * (r_out - r - ch), tw * r_out, 0.5 * ch], Rz)
                # the 45 degree chamfer: a slab whose top face runs from (r, top - ch) to (r + ch, top)
                mid = np.array([r + 0.5 * ch, top - 0.5 * ch])
                nrm = np.array([-1.0, 1.0]) / math.sqrt(2.0)
                cen = mid - 0.5 * ch * nrm
                box([c[0] + cen[0] * er[0], c[1] + cen[0] * er[1], cen[1]],
                    [0.5 * ch * math.sqrt(2.0), tw * (r + ch), 0.5 * ch], Rz @ _roty(-math.pi / 4))

    def build(self, scene: Scene):
        mj = self.mj
        t0 = time.perf_counter()
        spec = mj.MjSpec.from_string(self.robot_xml)
        spec.option.timestep = PHYSICS_DT
        spec.body("base_link").pos = [0.0, 0.0, BASE_Z]
        spec.worldbody.add_geom(name="table", type=mj.mjtGeom.mjGEOM_BOX, pos=[0.6, 0.0, -0.02],
                                size=[0.9, 0.9, 0.02], friction=TABLE_FRICTION)
        self._add_fixture(spec, scene.fixture)
        meshes = SIM_ASSETS.get("gripper_meshes", {})
        for body_name, mesh in SIM_ASSETS.get("gripper_bodies", {}).items():   # the finger links' colliders
            if f"m_{mesh}" not in self._meshes_added(spec):
                spec.add_mesh(name=f"m_{mesh}", uservert=[c for v in meshes[mesh] for c in v])
            spec.body(f"gripper/{body_name}").add_geom(
                name=f"hit_{body_name}", type=mj.mjtGeom.mjGEOM_MESH, meshname=f"m_{mesh}", condim=4, group=3,
                density=0, mass=0)
        self._add_part(spec, "target", scene.part_id, scene.pos, scene.rot)
        for i, (pid, pos, rot) in enumerate(scene.others):
            self._add_part(spec, f"other{i}", pid, pos, rot)
        model = spec.compile()
        self.build_s = time.perf_counter() - t0
        return model

    @staticmethod
    def _meshes_added(spec) -> set:
        return {m.name for m in spec.meshes}

    # ------------------------------------------------------------------ run
    def simulate(self, scene: Scene, stages, q, opening: float = 1.0, q_cmd=None, settle_s: float = 0.15,
                 max_steps: int = 600, stop_after: str | None = None, wall_budget_s: float = 5.0,
                 model=None, keep_data: bool = False, after_lift=None) -> dict:
        """Run `stages` through a fresh rc_v1 Mover against the simulated scene. Returns the outcome."""
        ctl: dict = {}
        gen = self.run(scene, stages, q, opening, q_cmd, settle_s, max_steps, stop_after, model, keep_data,
                       after_lift, ctl)
        t0 = time.perf_counter()
        try:
            while True:
                next(gen)
                if time.perf_counter() - t0 > wall_budget_s:
                    ctl["stop"] = True
        except StopIteration as done:
            return done.value

    def run(self, scene: Scene, stages, q, opening: float = 1.0, q_cmd=None, settle_s: float = 0.15,
            max_steps: int = 600, stop_after: str | None = None, model=None, keep_data: bool = False,
            after_lift=None, ctl: dict | None = None):
        """The simulation as a generator: it yields after every control step, so a caller can spread one run
        over several /act calls; set ctl["stop"] to end it as timed out. Its return value is the outcome."""
        mj = self.mj
        t0 = time.perf_counter()
        m = model if model is not None else self.build(scene)
        d = mj.MjData(m)
        g = self.g
        q = np.asarray(q, float)
        d.qpos[:6] = q
        d.qpos[g["qadr"]] = g["grip_closed_q"] + opening * (g["grip_open_q"] - g["grip_closed_q"])
        d.ctrl[:6] = q
        d.ctrl[g["actuator"]] = g["grip_closed_ctrl"] + opening * (g["grip_open_ctrl"] - g["grip_closed_ctrl"])
        bid = m.body("target").id
        mj.mj_forward(m, d)
        pads = {m.geom("gripper/left_pad1").id, m.geom("gripper/right_pad1").id}
        part_geoms = set(range(m.body_geomadr[bid], m.body_geomadr[bid] + m.body_geomnum[bid]))
        for _ in range(int(settle_s / PHYSICS_DT)):        # let the part come to rest where physics puts it
            mj.mj_step(m, d)
            d.qpos[:6] = q
            d.qvel[:6] = 0.0
        start_pos = d.xpos[bid].copy()
        start_rot = d.xmat[bid].reshape(3, 3).copy()
        target = q.copy() if q_cmd is None else np.asarray(q_cmd, float).copy()
        servo = d.qpos[:6].copy()
        mover = Mover(self.kin)
        mover.load(clone_stages(stages))
        mover.after_lift = after_lift
        stage_log, steps, timed_out, last_stage, error = [], 0, False, None, None
        peak_force, stopped = 0.0, None
        gripper_geom = np.array([(m.body(int(m.geom_bodyid[i])).name or "").startswith("gripper/") for i in range(m.ngeom)])
        f6 = np.zeros(6)

        def tcp_force():
            """The engine's TCP force sample (arm_limits.SafetyMeter): |sum of contact forces on gripper geoms
            from every other geom| (a grasp's squeeze cancels)."""
            n = int(d.ncon)
            if not n:
                return 0.0
            geoms = np.asarray(d.contact.geom[:n])
            g1, g2 = gripper_geom[geoms[:, 0]], gripper_geom[geoms[:, 1]]
            total = np.zeros(3)
            for i in np.flatnonzero(g1 != g2):
                mj.mj_contactForce(m, d, int(i), f6)
                world = np.asarray(d.contact.frame[i]).reshape(3, 3).T @ f6[:3]
                total += world if g2[i] else -world
            return float(np.linalg.norm(total))

        def opening_now():
            return float(np.clip((d.qpos[g["qadr"]] - g["grip_closed_q"]) / (g["grip_open_q"] - g["grip_closed_q"]), 0, 1))

        def pad_contacts():
            hit = set()
            for i in range(d.ncon):
                a, b = int(d.contact.geom1[i]), int(d.contact.geom2[i])
                if a in part_geoms and b in pads:
                    hit.add(b)
                elif b in part_geoms and a in pads:
                    hit.add(a)
            return len(hit)

        def snapshot(name):
            R = d.xmat[bid].reshape(3, 3)
            return {"stage": name, "pos": [round(float(v), 4) for v in d.xpos[bid]],
                    "axis_z": round(float(R[2, 0]), 3), "opening": round(opening_now(), 3),
                    "pads": pad_contacts(), "step": steps}

        while steps < max_steps:
            yield
            if ctl is not None and ctl.get("stop"):
                timed_out = True
                break
            n_log = len(mover.log)
            try:
                a = mover.action(d.qpos[:6].copy(), opening_now(), target)
            except (ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, np.linalg.LinAlgError) as exc:
                error = f"{type(exc).__name__}: {exc}"     # a stage's lazy target refused (the real one would too)
                break
            if len(mover.log) > n_log:
                for e in mover.log[n_log:]:
                    stage_log.append({**snapshot(e["stage"]), "end": e.get("end")})
                    last_stage = e["stage"]
                if stop_after is not None and last_stage == stop_after:
                    break
            if a is None:
                break
            dq, grip = a
            values = np.clip(np.asarray(dq, float), -JOINT_STEP_CLAMP, JOINT_STEP_CLAMP)
            target = target + values
            qd_des = values / CONTROL_DT
            d.ctrl[g["actuator"]] = g["grip_closed_ctrl"] + grip * (g["grip_open_ctrl"] - g["grip_closed_ctrl"])
            force = 0.0
            for _ in range(SUBSTEPS):
                servo += LOOKAHEAD_ALPHA * (target - servo)
                d.ctrl[:6] = servo + (ARM_KV / ARM_KP) * qd_des
                mj.mj_step(m, d)
                force += tcp_force()
            steps += 1
            force /= SUBSTEPS                      # the engine's control-step mean of the substep samples
            if force > peak_force:
                peak_force = force
            if force > TCP_FORCE_LIMIT:
                stopped = f"tcp_force_n {force:.0f} N at step {steps}"
                break
        R = d.xmat[bid].reshape(3, 3)
        lift = next((s for s in stage_log if s["stage"] == "lift"), None)
        out = {
            "part_id": scene.part_id, "pose": scene.pose,
            "start_pos": [round(float(v), 4) for v in start_pos],
            "final_pos": [round(float(v), 4) for v in d.xpos[bid]],
            "final_axis_z": round(float(R[2, 0]), 3),          # bolt: +1 head up, -1 head down
            "tilt_change_deg": round(math.degrees(math.acos(np.clip(np.trace(start_rot.T @ R) * 0.5 - 0.5, -1, 1))), 1),
            "lifted_after_lift": None if lift is None else bool(lift["pos"][2] > start_pos[2] + 0.03),
            "held_after_lift": None if lift is None else bool(lift["pads"] >= 1 and 0.03 < lift["opening"] < 0.95),
            "stages": stage_log, "steps": steps, "sim_s": round(steps * CONTROL_DT, 2),
            "wall_s": round(time.perf_counter() - t0, 3), "build_s": round(self.build_s, 3),
            "timed_out": timed_out, "finished": mover.done, "error": error,
            "peak_tcp_force_n": round(peak_force, 1), "protective_stop": stopped,
        }
        if keep_data:
            out["d"], out["m"] = d, m
        return out


# ---------------------------------------------------------------------- outcomes
def seated_in_bore(out: dict, seat_xy, seat: dict, pid: str) -> bool:
    """Our approximation of the engine's bolt-in-hole test: upright head up, in the bore, resting deep."""
    p = CELL["parts"][pid]
    pos = np.asarray(out["final_pos"])
    upright = out["final_axis_z"] > math.cos(math.radians(10))
    centred = np.linalg.norm(pos[:2] - np.asarray(seat_xy)[:2]) < 0.5 * seat["diameter"]
    low = pos[2] < seat["top_z"] + 0.5 * (p["length"] + p["head_height"])
    return bool(upright and centred and low)


def in_tray(out: dict, fixture) -> bool:
    fx, fy, fyaw = fixture
    pos = np.asarray(out["final_pos"])
    local = _rotz(-fyaw) @ (pos - [fx, fy, 0.0])
    (x0, x1), y = FIXTURE["tray_x"], FIXTURE["tray_y"]
    return bool(x0 < local[0] < x1 and abs(local[1]) < y and pos[2] < 0.075)   # an M30 stands at 0.063


def predicted_ok(out: dict, goal: str, fixture, seat_name: str | None = None) -> bool:
    """Did the candidate do its job in simulation (goal: 'tray' | 'bore' | 'pocket' | 'grasp')."""
    if out.get("protective_stop") or out.get("error"):
        return False
    if goal == "grasp":
        return bool(out["held_after_lift"])
    if goal == "tray":
        return in_tray(out, fixture) and not out["timed_out"]
    if goal == "stand":    # a bolt standing on its head in the tray
        return in_tray(out, fixture) and out["final_axis_z"] < -math.cos(math.radians(10)) and not out["timed_out"]
    if goal in ("bore", "pocket") and seat_name:
        from .geometry import fixture_to_world, keypoint_local3
        seat = CELL["seats_nominal_world"][seat_name]
        xy = fixture_to_world(keypoint_local3(seat_name), *fixture)
        if goal == "bore":
            return seated_in_bore(out, xy, seat, out["part_id"])
        pos = np.asarray(out["final_pos"])
        return bool(np.linalg.norm(pos[:2] - xy[:2]) < 0.006 and pos[2] < seat["top_z"] and abs(out["final_axis_z"]) < 0.2)
    return False


def choose(sim: SimCheck, scene: Scene, candidates: dict, q, opening: float, goal: str, seat_name=None,
           budget_s: float = 1.0, max_steps: int = 600) -> tuple[str | None, dict]:
    """Simulate each candidate (name -> stage list) in order and return the first the simulation says works,
    with every outcome. None: no candidate passed (the caller keeps its own plan)."""
    results = {}
    model = sim.build(scene)
    t_end = time.perf_counter() + budget_s
    for name, stages in candidates.items():
        left = t_end - time.perf_counter()
        if left <= 0.05:
            break
        out = sim.simulate(scene, stages, q, opening, max_steps=max_steps, wall_budget_s=left, model=model)
        out["ok"] = (not out["timed_out"]) and predicted_ok(out, goal, scene.fixture, seat_name)
        results[name] = out
        if out["ok"]:
            return name, results
    return None, results


# ---------------------------------------------------------------------- robustness to perception error
POSE_SIGMA = {"xy": 0.003, "yaw": math.radians(4.0), "tilt": math.radians(2.0)}   # side-camera estimate
SPECIALIST_SIGMA = {"xy": 0.001, "yaw": math.radians(1.5), "tilt": math.radians(1.3)}


def perturbed(scene: Scene, rng: np.random.Generator, sigma: dict = POSE_SIGMA) -> Scene:
    """One sample of the world the estimate could have come from: xy, yaw about z, and a small tilt."""
    dx = rng.normal(0.0, sigma["xy"], 2)
    yaw = rng.normal(0.0, sigma["yaw"])
    tilt_axis = rng.normal(0.0, 1.0, 2)
    tilt = rng.normal(0.0, sigma["tilt"]) if scene.pose != "lying" else 0.0
    k = np.r_[tilt_axis / max(np.linalg.norm(tilt_axis), 1e-9), 0.0]
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    R_tilt = np.eye(3) + math.sin(tilt) * K + (1 - math.cos(tilt)) * K @ K
    R = R_tilt @ _rotz(yaw)
    # rotate about the part's footprint centre (on the table), so a standing bolt stays on its head
    c = np.r_[scene.pos[:2], 0.0]
    pos = c + R @ (np.asarray(scene.pos, float) - c) + np.r_[dx, 0.0]
    return Scene(scene.part_id, pos, R @ scene.rot, scene.fixture, scene.pose, scene.others)


def robust_choose(sim: SimCheck, scene: Scene, candidates: dict, q, opening: float, goal: str, seat_name=None,
                  k: int = 4, budget_s: float = 1.0, sigma: dict = POSE_SIGMA, seed: int = 0,
                  max_steps: int = 600, q_cmd=None, after_lift=None) -> tuple[str | None, dict]:
    """Each candidate on the estimate and on k-1 perturbed samples of it (the same samples for every
    candidate). Returns the candidate with the highest simulated success rate (ties: the earlier one, so
    list rc_v1's own plan first), or None when none succeeded anywhere or nothing finished in the budget."""
    rng = np.random.default_rng(seed)
    scenes = [scene] + [perturbed(scene, rng, sigma) for _ in range(max(0, k - 1))]
    t_end = time.perf_counter() + budget_s
    tally = {name: {"ok": 0, "n": 0, "wall_s": 0.0} for name in candidates}
    for sc in scenes:   # round robin: every candidate sees sample i before any sees sample i + 1
        if time.perf_counter() > t_end - 0.05:
            break
        model = sim.build(sc)
        for name, stages in candidates.items():
            left = t_end - time.perf_counter()
            if left <= 0.05:
                break
            out = sim.simulate(sc, stages, q, opening, q_cmd=q_cmd, max_steps=max_steps, wall_budget_s=left,
                               model=model, after_lift=after_lift)
            if out["timed_out"]:
                break
            tally[name]["n"] += 1
            tally[name]["ok"] += int(predicted_ok(out, goal, sc.fixture, seat_name))
            tally[name]["wall_s"] += out["wall_s"]
    done = {n: t for n, t in tally.items() if t["n"] > 0}
    if not done:
        return None, tally
    order = list(candidates)
    best = max(done, key=lambda n: (done[n]["ok"] / done[n]["n"], -order.index(n)))
    if done[best]["ok"] == 0:
        return None, tally
    return best, tally


# ---------------------------------------------------------------------- the chooser (RC_SIM_CHOOSE=1)
# A candidate is (name, builder): builder(kin, q, target) -> list[Stage]. rc_v1's own plan is always first.
# Other skills (natalie's direct leaning grasp, keanudevin's tilted standing M16 grasp) plug in with
# register_candidate(family, name, builder); families: "insert", "standing_tray", "leaning_tray", "stand_tray".
REGISTRY: dict[str, list] = {}
SIM_K = int(os.environ.get("RC_SIM_K", "4"))                         # scenes per candidate: estimate + K-1 samples
SIM_FAMILIES = set(filter(None, os.environ.get("RC_SIM_FAMILIES", "insert,standing_tray,leaning_tray,stand_tray").split(",")))
CALL_BUDGET_S = float(os.environ.get("RC_SIM_CALL_S", "0.7"))       # simulation time per /act call
# only these estimated poses (empty: every pose); e.g. "leaning", where rc_v1's insertion misses
SIM_POSES = set(filter(None, os.environ.get("RC_SIM_POSES", "").split(",")))
MAX_CALLS = 14                                                       # then decide with what has run


def register_candidate(family: str, name: str, builder) -> None:
    REGISTRY.setdefault(family, []).append((name, builder))


class _patched:
    """Temporarily set module attributes (a variant of an rc_v1 skill, not a new skill)."""

    def __init__(self, module, **values):
        self.module, self.values, self.saved = module, values, {}

    def __enter__(self):
        for k, v in self.values.items():
            self.saved[k] = getattr(self.module, k)
            setattr(self.module, k, v)

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            setattr(self.module, k, v)


def _variants(family: str, part_id: str, pose: str | None = None) -> list:
    """Parametric variants of rc_v1's own skill for this family: (name, context manager factory)."""
    from dataclasses import replace

    from . import bolt_strategies as bs
    from . import hidden_stand as hs
    from . import insert_plan as ip
    out = []
    if family == "insert" and part_id in ip._BOLTS and pose in (None, "lying"):
        b = ip._BOLTS[part_id]
        for d in (-0.008, 0.008):    # pinch 8 mm nearer the head / the tip
            bolts = dict(ip._BOLTS)
            bolts[part_id] = replace(b, grasp_offset=b.grasp_offset + d)
            out.append((f"grasp{d * 1000:+.0f}mm", lambda bolts=bolts: _patched(ip, _BOLTS=bolts)))
    elif family == "standing_tray":
        for deg in (62.0, 48.0):
            out.append((f"tilt{deg:.0f}", lambda deg=deg: _patched(bs, STANDING_GRASP_TILT=math.radians(deg))))
    elif family == "leaning_tray":
        for f in (0.35, 0.65):
            out.append((f"frac{f:.2f}", lambda f=f: _patched(bs, LEAN_GRASP_FRACTION=f)))
    elif family == "stand_tray" and part_id in hs.GRASP_FROM_TIP:
        for d in (0.006, -0.006):
            g = dict(hs.GRASP_FROM_TIP)
            g[part_id] = max(0.008, g[part_id] + d)
            out.append((f"tip{d * 1000:+.0f}mm", lambda g=g: _patched(hs, GRASP_FROM_TIP=g)))
    return out


@dataclass
class Pending:
    family: str
    goal: str
    seat_name: str | None
    candidates: dict
    scenes: list
    q: np.ndarray
    opening: float
    q_cmd: np.ndarray | None
    after_lift: object
    target: object
    note: str
    tally: dict = field(default_factory=dict)
    jobs: list = field(default_factory=list)
    real: dict = field(default_factory=dict)
    makers: dict = field(default_factory=dict)
    kin: object = None
    current: object = None              # ((sample, candidate), running simulation generator)
    model: object = None                # (sample, compiled model)
    calls: int = 0
    wall_s: float = 0.0


_SIM: SimCheck | None = None


def _sim() -> SimCheck:
    global _SIM
    if _SIM is None:
        _SIM = SimCheck()
    return _SIM


def _with(make, fn):
    with make():
        return fn()


def begin(policy, st, q, opening, family: str, goal: str, seat_name, build, rc_stages, note: str) -> bool:
    """Called where rc_v1 is about to load a whole plan (`rc_stages`, or None when it declined). Builds the
    candidates and puts the episode in the "sim_choose" phase; False (nothing to choose) leaves rc_v1 alone."""
    if not SIM_CHOOSE or family not in SIM_FAMILIES or st.target is None or st.fixture is None:
        return False
    if SIM_POSES and getattr(st.target, "pose", None) not in SIM_POSES:
        return False
    t0 = time.perf_counter()
    sim = _sim()
    # every candidate as a thunk kin -> stages: simulated copies are built on the sim's own (faster, same numbers)
    # kinematics, and the winner is rebuilt on the policy's for the real run (rc_v1's own plan is used as built)
    makers = {}
    if rc_stages is not None:
        makers["rc_v1"] = lambda kin: build(kin, q, st.target)
    for name, make in _variants(family, st.target.part_id, getattr(st.target, "pose", None)):
        makers[name] = lambda kin, make=make: _with(make, lambda: build(kin, q, st.target))
    for name, builder in REGISTRY.get(family, []):
        makers[name] = lambda kin, builder=builder: builder(kin, q, st.target)
    deferred = set()
    if SIM_HELD and family == "insert" and getattr(st.target, "pose", None) == "leaning":
        makers["sim_held"] = _held_maker(st, q, opening, build)
        deferred.add("sim_held")
    cands = {}
    for name, mk in makers.items():
        if name in deferred:
            cands[name] = None          # built in the first sim_choose call (it runs simulations itself)
            continue
        try:
            cands[name] = mk(sim.kin)
        except (ValueError, KeyError, TypeError, IndexError):
            if name == "rc_v1":
                cands[name] = rc_stages
            continue
    policy.kin.set_joints(q)
    if not cands or (list(cands) == ["rc_v1"]):
        return False
    scene = sim.scene(st.target, st.fixture)
    sigma = SPECIALIST_SIGMA if getattr(st.target, "pose_source", "") == "specialist" else POSE_SIGMA
    rng = np.random.default_rng(int(1000 * abs(float(scene.pos[0]) + float(scene.pos[1]))) % (2 ** 31))
    scenes = [scene] + [perturbed(scene, rng, sigma) for _ in range(max(0, SIM_K - 1))]
    p = Pending(family, goal, seat_name, cands, scenes, np.asarray(q, float).copy(), float(opening),
                None if getattr(st, "q_cmd", None) is None else np.asarray(st.q_cmd, float).copy(),
                getattr(st.mover, "after_lift", None), st.target, note)
    p.tally = {n: {"ok": 0, "n": 0} for n in cands}
    p.real = {"rc_v1": rc_stages} if rc_stages is not None else {}
    p.makers = makers
    p.kin = policy.kin
    # rc_v1's own plan on every sample first (if it passes them all there is nothing to choose), then the
    # others round robin over the samples
    first = [(i, "rc_v1") for i in range(len(scenes))] if "rc_v1" in cands else []
    p.jobs = first + [(i, n) for i in range(len(scenes)) for n in cands if n != "rc_v1"]
    p.wall_s = time.perf_counter() - t0
    st.sim_pending = p
    st.phase = "sim_choose"
    return True


def step(policy, st):
    """One /act call of the "sim_choose" phase: run simulations for up to CALL_BUDGET_S, then hold; when every
    job ran (or MAX_CALLS calls passed), load the winner and return True (the caller continues in "place")."""
    p: Pending = st.sim_pending
    sim = _sim()
    t0 = time.perf_counter()
    # policy._deadline is on time.monotonic(): convert it to perf_counter time
    left = getattr(policy, "_deadline", time.monotonic() + CALL_BUDGET_S + 0.1) - time.monotonic() - 0.1
    deadline = t0 + min(CALL_BUDGET_S, left)
    p.calls += 1
    for name in [n for n, c in p.candidates.items() if c is None]:
        try:      # a deferred candidate gets this call's budget for its own simulations
            p.candidates[name] = p.makers[name](sim.kin, max(0.3, deadline - time.perf_counter()))
        except (ValueError, KeyError, TypeError, IndexError):
            p.candidates[name] = False
        if p.candidates[name] is False:
            p.jobs = [j for j in p.jobs if j[1] != name]
            p.tally.pop(name, None)
            p.makers.pop(name, None)
        policy.kin.set_joints(p.q)
    p.candidates = {n: c for n, c in p.candidates.items() if c is not False}
    while p.jobs and time.perf_counter() < deadline - 0.02:
        i, name = p.jobs[0]
        sc = p.scenes[i]
        if p.current is None or p.current[0] != (i, name):
            if p.model is None or p.model[0] != i:
                p.model = (i, sim.build(sc))
            p.current = ((i, name), sim.run(sc, p.candidates[name], p.q, p.opening, p.q_cmd, max_steps=900,
                                            model=p.model[1], after_lift=p.after_lift))
        gen = p.current[1]
        out = None
        try:
            while time.perf_counter() < deadline - 0.02:
                next(gen)
        except StopIteration as done:
            out = done.value
        if out is None:
            break                       # out of time: this run carries on in the next call
        p.current = None
        p.jobs.pop(0)
        p.tally[name]["n"] += 1
        p.tally[name]["ok"] += int(predicted_ok(out, p.goal, sc.fixture, p.seat_name))
        t = p.tally[name]
        if t["n"] == len(p.scenes) and t["ok"] == t["n"] and (name == "rc_v1" or "rc_v1" not in p.candidates):
            p.jobs = []                 # passes every sample: take it (rc_v1 first, so rc_v1 is kept when it does)
    p.wall_s += time.perf_counter() - t0
    if p.jobs and p.calls < MAX_CALLS:
        return False
    order = list(p.candidates)
    done = {n: t for n, t in p.tally.items() if t["n"] > 0}
    best = None
    if done:
        best = max(done, key=lambda n: (done[n]["ok"] / done[n]["n"], -order.index(n)))
        if done[best]["ok"] == 0:
            best = None
    rc = "rc_v1" if "rc_v1" in p.candidates else None
    pick = best or rc
    summary = " ".join(f"{n}={t['ok']}/{t['n']}" for n, t in p.tally.items())
    st.notes.append(f"goal {st.gi}: sim chose {pick or 'nothing (declined)'} [{summary}] in {p.calls} calls, "
                    f"{p.wall_s:.2f}s")
    st.sim_pending = None
    if pick is None:
        return None
    stages = p.real.get(pick)
    if stages is None:
        try:
            stages = p.makers[pick](p.kin)
        except (ValueError, KeyError, TypeError, IndexError):
            stages = p.candidates[pick]
        p.kin.set_joints(p.q)
    st.mover.load(stages)
    st.notes.append(p.note + ("" if pick == "rc_v1" else f" (sim variant {pick})"))
    return True


# ---------------------------------------------------------------------- in-hand pose by simulation (RC_SIM_HELD=1)
# A leaning bolt shifts in the pads as they close and lift it off the block: rc_v1's insertion then lines the
# bolt up from where it was seen, not where it ended up in the hand, and misses the bore by ~25 mm (5/5 leaning
# insertions in the fidelity runs; the sim reproduces all five from the true poses). insert_plan already takes
# an optional part.measure_held(kin, q) -> (head, tip) at "held-look"; this supplies it from a simulation of
# the same plan up to the end of the turn.
SIM_HELD = os.environ.get("RC_SIM_HELD", "0") == "1"
HELD_K = int(os.environ.get("RC_SIM_HELD_K", "3"))      # estimate + K-1 perturbed samples, averaged


def _held_maker(st, q, opening, build):
    """Builder kin -> stages of rc_v1's insertion with the simulated in-hand pose (computed once, then cached)."""
    cache = {}

    def make(kin, budget_s: float = 0.7):
        if "measure" not in cache:
            cache["measure"] = _held_measure_fn(st, q, opening, build, budget_s)
        if cache["measure"] is None:
            return False
        tgt = copy.copy(st.target)
        tgt.measure_held = cache["measure"]
        return build(kin, q, tgt)
    return make


def _held_measure_fn(st, q, opening, build, budget_s: float = 0.7):
    sim = _sim()
    probe = copy.copy(st.target)
    probe.measure_held = None
    try:
        stages = build(sim.kin, q, probe)
    except (ValueError, KeyError, TypeError, IndexError):
        return None
    scene = sim.scene(st.target, st.fixture)
    rng = np.random.default_rng(7)
    scenes = [scene] + [perturbed(scene, rng, POSE_SIGMA) for _ in range(max(0, HELD_K - 1))]
    t0 = time.perf_counter()
    rels = []
    for sc_ in scenes:
        left = budget_s - (time.perf_counter() - t0)
        if left < 0.1:
            break
        r = held_offsets(sim, sc_, stages, q, opening, HELD_OPENING, q_cmd=getattr(st, "q_cmd", None),
                         after_lift=getattr(st.mover, "after_lift", None), budget_s=left)
        if r is not None:
            rels.append(r)
    if not rels:
        return None
    rel_head = np.mean([r[0] for r in rels], axis=0)
    rel_tip = np.mean([r[1] for r in rels], axis=0)

    def measure_held(kin, q_now):
        kin.set_joints(q_now)
        grip, R = kin.grip_point(HELD_OPENING), kin.rotation()
        return grip + R @ rel_head, grip + R @ rel_tip
    return measure_held


def held_offsets(sim: SimCheck, scene: Scene, stages, q, opening, held_opening: float, q_cmd=None,
                 after_lift=None, until: str = "turn-12", budget_s: float = 2.0):
    """(head, tip) of the simulated bolt in the tool frame at `held_opening`'s grip point, when stage `until`
    ends, or None (the plan did not get there in simulation)."""
    out = sim.simulate(scene, stages, q, opening, q_cmd=q_cmd, max_steps=600, stop_after=until,
                       wall_budget_s=budget_s, keep_data=True, after_lift=after_lift)
    if out.get("error") or out["timed_out"] or not out["stages"] or out["stages"][-1]["stage"] != until:
        return None
    d, m = out["d"], out["m"]
    b = m.body("target").id
    p = CELL["parts"][scene.part_id]
    axis = d.xmat[b].reshape(3, 3)[:, 0]
    head, tip = d.xpos[b] + axis * p["head_local_x"], d.xpos[b] + axis * p["tip_x"]
    kin = sim.kin
    kin.set_joints(d.qpos[:6].copy())
    grip, R = kin.grip_point(held_opening), kin.rotation()
    return R.T @ (head - grip), R.T @ (tip - grip)


HELD_OPENING = 0.2   # any fixed opening: grip points at two openings differ by a constant along the tool axis

