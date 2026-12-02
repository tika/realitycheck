"""A model looks at one camera frame and picks pixels; this script turns them into a pick and place.

Run with the contestant pack's engine Python (it has MuJoCo and Pillow), against a running engine:

    python pixel_pick.py observe --port 8090 --task bolt_to_tray --seed 2 --out runs/fable-seed2
    # the model reads <out>/right-grid.png and writes <out>/decision.json
    python pixel_pick.py pick --port 8090 --out runs/fable-seed2
    # the model reads <out>/lift-grid.png and marks the held part between the fingers
    python pixel_pick.py place --port 8090 --out runs/fable-seed2 --fingers U V

`observe` resets an episode and saves the three camera frames, the goal frames and a 2x copy of
the right-camera frame with a labelled pixel grid. `pick` and `place` drive the arm through the
engine's own `/step` (joint deltas at 20 Hz); `place` saves the engine's verdict. The second look
(`--fingers`) is a calibration: the side cameras are moved a little every episode, and the gap
between where the gripper is seen and where the nominal calibration expects it corrects the
place pixel. Without it a place can land several centimetres off.

decision.json, all pixels in the 640x360 right-camera frame:

    {"pinch": [u, v],                  where to close the gripper on the part
     "axis": [[u, v], [u, v]],         two points along the part's long axis
     "bore_far": [u, v],               centre of the round hole on the block's top face farthest from the camera
     "bore_near": [u, v],              centre of the round hole nearest the camera (the tray is found from the two)
     "part": "bolt_m30x100",           optional: which kit part was chosen (its drawing gives the dimensions)
     "head": [u, v], "tip": [u, v],    optional, a bolt: centre of its head and end of its shank
     "model": "...", "rationale": "..."}

With "part", "head" and "tip" the script works out whether the bolt lies, stands on its head or leans
on the block (bolt_pose.py) and grasps it accordingly; without them it takes the part to lie flat.

What the script knows that a judged policy would also know: the nominal camera calibration and
the arm model from the pack, and the joint positions in each observation. What it does not use:
the simulator's part poses, or the per-episode camera pose.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
ENGINE_DIR = Path(os.environ.get("RC_ENGINE_DIR") or REPO / "pack" / "reality-check-practice" / "engine")
if not (ENGINE_DIR / "rc_engine").is_dir():
    sys.exit(f"engine not found at {ENGINE_DIR}: set RC_ENGINE_DIR to the pack's engine/ folder")
sys.path.insert(0, str(ENGINE_DIR))

import mujoco  # noqa: E402  (after the engine path is set up)
from PIL import Image, ImageDraw  # noqa: E402
from rc_engine import arm_limits  # noqa: E402
from rc_engine.tasks import fixture as fx  # noqa: E402
from rc_engine.tasks import tabletop as tb  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bolt_pose as bp  # noqa: E402

WIDTH, HEIGHT = 640, 360
VIEWS = ("wrist", "left", "right")
CAMERA = "right"
GRID_STEP, GRID_SCALE = 40, 2

MAX_JOINT_STEP = 0.04        # rad per 50 ms step, under the engine's 0.05 clamp
ENGINE_JOINT_STEP = 0.05     # the engine's clamp itself
IK_GAIN = 0.5
IK_DAMPING = 3e-4
MAX_POS_ERROR = 0.06         # metres of position error fed to one IK step
MAX_ROT_ERROR = 0.30         # and of rotation error (the sine of the turn still to make)
REACHED = 0.004              # metres: a stage's target counts as reached inside this
TURNED = 0.05                # radians: and the tool frame within this of its target
MIN_PIXEL_GAP = 5.0          # two pixels that define a direction must be at least this far apart
GRIPPER_STILL = 0.002        # opening change per step under which the fingers count as stopped
GRIPPER_STILL_STEPS = 4      # for this many steps in a row
GRIPPER_STARTED = 0.01       # ... once they have moved this much, or were already this close to where they were sent
PROBE_REACH = 0.006          # metres of position error fed to one IK step while feeling for a surface: 3 mm a step
STALLED = 0.0015             # metres: a probing move that gains less than this over STALLED_STEPS steps has met something
STALLED_STEPS = 3

TABLE_CLEARANCE = 0.003      # pad bottom above the table when closing on a part
PINCH_PLANE_Z = 0.015        # height at which the pinch pixel is taken to lie: an M30 shaft's axis
PLACE_PLANE_Z = 0.012        # height at which the place pixel is taken to lie: just above the tray floor
HOVER_Z = 0.16               # pad centre height for moves across the table
RELEASE_Z = 0.088            # pad centre height when letting go of a part held flat: the finger links, which stand
                             # out past the pads from 35 mm above their middle, stay clear of the block top
RELEASE_OPENING = 0.4        # partial opening to let go without swinging a pad into the fixture block
HOLDING = (0.08, 0.95)       # gripper opening between these after closing: something is between the pads

# A bolt that stands or leans is pinched on its shank from above and carried hanging from the pads.
OVER_PART = 0.03             # pad bottoms this far above a standing or leaning bolt on the way in
STANDING_GRASP_Z = 0.085     # standing: pad centre height, so the tipped pads stay above a bolt lying there instead
STANDING_GRASP_TILT = np.radians(55.0)   # standing: tool tipped this far over about its closing axis (see shank_grasp)
LEAN_GRASP_FRACTION = 0.5    # leaning: pinch this far from the head towards the tip
LEAN_BACK_OFF = 0.005        # leaning: and this far back from the block the bolt leans on
CARRY_CLEARANCE = 0.03       # lowest point of a hanging bolt above the block top during the carry
RELEASE_TILT = np.radians(55.0)   # let go with the bolt at least this far off vertical: well past its tip-over angle
RELEASE_GAP = 0.008          # and its head this far above the tray floor
RELEASE_EXTRA = 0.15         # open at least this much wider than the part was held (a bolt held by its head is wide)

# The tray is 95 mm wide and the nominal calibration puts it up to 4 cm off, so the gripper feels for the
# block: it comes down on the far side of the tray's middle and moves towards the block until a finger meets it.
PROBE_STANDOFF = 0.0225      # come down this far from the tray's estimated middle line, away from the block
PROBE_TRAVEL = 0.12          # and move at most this far towards the block
PROBE_TRUSTED = 0.07         # a touch further than this from where the block was expected is not the block
PAD_OVER_BLOCK = 0.012       # pad centres this far above the block top while probing: only the flat lower part of a
                             # pad can then meet the face (from the pad's middle up, the finger's links stand out further)
PAD_SHORT = 0.002            # the touch is noticed with the pad's face still this far from the block, as the arm model
                             # reads it (measured: 20.8 to 21.2 mm grip point to face, against a modelled 18.7 to 18.9)

# The pack's safety limits (contestants/SAFETY.md). A pack without them (before the rule) has no checks.
SAFETY_PLANES = getattr(arm_limits, "SAFETY_PLANES", {})
BOX_BODIES = getattr(arm_limits, "BOX_BODIES", ())
JOINT_RANGES = getattr(arm_limits, "JOINT_RANGES", {})
FLANGE = "tool0"
FLANGE_SPEED = 0.40          # m/s commanded at the flange: the stop is at 0.6, measured on the moving arm
JOINT_MARGIN = np.radians(4.0)    # stay this far inside the J1 and J3 ranges
BOX_MARGIN = 0.02            # and every joint origin this far inside the safety box
LEAD_SPEED = 0.35            # m/s: the flange speed the whole lead of the commanded joints over the measured ones may
LEAD_LIMIT = LEAD_SPEED * tb.CONTROL_DT   # imply. The engine adds every joint step to its own target, so pushing on
                             # something winds the target up and the arm snaps to it when it comes free (0.75 m/s was
                             # measured: a protective stop). The command is never allowed further ahead than this.
STUCK = 0.001                # metres: an arriving stage that gains less than this over STUCK_STEPS steps is blocked
STUCK_STEPS = 10
ROTATION_WEIGHT = 0.1        # metres per radian: how a turn still to make counts as progress next to a distance


class EngineError(RuntimeError):
    pass


class StageFailed(RuntimeError):
    """A motion stage used all its steps without arriving: going on would act on a wrong pose."""


class ProtectiveStop(StageFailed):
    """The engine ended the episode because the arm broke a safety limit."""


def read_decision(path: Path) -> tuple[dict, str]:
    """The model's decision, checked, and the SHA-256 of the file it came from."""
    raw = path.read_bytes()
    decision = json.loads(raw)
    pairs = [("axis", decision.get("axis"))]
    points = {"pinch": decision.get("pinch")}
    if "bore_far" in decision or "bore_near" in decision:
        points.update(bore_far=decision.get("bore_far"), bore_near=decision.get("bore_near"))
        pairs.append(("bore_far and bore_near", [decision.get("bore_far"), decision.get("bore_near")]))
    else:
        points["place"] = decision.get("place")
        pairs.append(("place_axis", decision.get("place_axis")))
    for name, pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"decision: {name} must be two pixels")
        points.update({f"{name}[0]": pair[0], f"{name}[1]": pair[1]})
    for name in ("head", "tip"):
        if name in decision:
            points[name] = decision[name]
    if "part" in decision and not isinstance(decision["part"], str):
        raise ValueError(f"decision: part must be a kit part name, got {decision['part']!r}")
    for name, pixel in points.items():
        ok = (isinstance(pixel, list) and len(pixel) == 2 and all(isinstance(v, (int, float)) and np.isfinite(v) for v in pixel)
              and 0 <= pixel[0] < WIDTH and 0 <= pixel[1] < HEIGHT)
        if not ok:
            raise ValueError(f"decision: {name} must be a pixel [u, v] inside the {WIDTH}x{HEIGHT} frame, got {pixel!r}")
    for name, pair in pairs:
        if np.linalg.norm(np.subtract(pair[0], pair[1])) < MIN_PIXEL_GAP:
            raise ValueError(f"decision: the two pixels of {name} are closer than {MIN_PIXEL_GAP:.0f} px, so they give no direction")
    return decision, hashlib.sha256(raw).hexdigest()


def post(port: int, path: str, body: dict) -> dict:
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as err:
        raise EngineError(f"{path} -> HTTP {err.code}: {err.read().decode(errors='replace')[:300]}") from err
    except urllib.error.URLError as err:
        raise EngineError(f"no engine on port {port}: {err.reason}") from err


def save_frames(observation: dict, out: Path, prefix: str, kinds=("images",)) -> None:
    for kind in kinds:
        for view in VIEWS:
            label = prefix if kind == "images" else "goal"
            (out / f"{label}-{view}.jpg").write_bytes(base64.b64decode(observation[kind][view]))


def save_grid(source: Path, target: Path) -> None:
    """A 2x copy with a labelled pixel grid, so a model can read coordinates off the picture."""
    with Image.open(source) as frame:
        big = frame.convert("RGB").resize((WIDTH * GRID_SCALE, HEIGHT * GRID_SCALE), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(big)
    for u in range(0, WIDTH + 1, GRID_STEP):
        x = u * GRID_SCALE
        draw.line([(x, 0), (x, HEIGHT * GRID_SCALE)], fill=(255, 255, 0), width=1)
        draw.text((x + 3, 2), str(u), fill=(255, 255, 0))
    for v in range(0, HEIGHT + 1, GRID_STEP):
        y = v * GRID_SCALE
        draw.line([(0, y), (WIDTH * GRID_SCALE, y)], fill=(255, 255, 0), width=1)
        draw.text((3, y + 2), str(v), fill=(255, 255, 0))
    big.save(target)


def observe(args: argparse.Namespace) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    reset = post(args.port, "/reset", {"task_id": args.task, "seed": args.seed})
    observation = reset["observation"]
    save_frames(observation, out, "start", kinds=("images", "goal"))
    save_grid(out / f"start-{CAMERA}.jpg", out / f"{CAMERA}-grid.png")
    for stale in ("state.json", "result.json", "protective_stop.json"):
        (out / stale).unlink(missing_ok=True)      # never leave an earlier run's files for a later command
    episode = {"episode_id": reset["episode_id"], "task": args.task, "seed": args.seed, "port": args.port,
               "instruction": observation["instruction"], "proprio": observation["proprio"]}
    (out / "episode.json").write_text(json.dumps(episode, indent=2) + "\n", encoding="utf-8")
    print(f"instruction: {observation['instruction']}")
    print(f"look at {out / (CAMERA + '-grid.png')} (2x, grid in original pixels), then write {out / 'decision.json'}")


class Arm:
    """The pack's arm model as a kinematic twin: forward kinematics and Jacobians from joint angles."""

    def __init__(self) -> None:
        env = tb.TabletopEnv("bolt_to_tray")
        self.model, self.data = env.model, mujoco.MjData(env.model)
        self.site = self.model.site(tb.GRIPPERFRAME).id
        self.body = self.model.site_bodyid[self.site]
        self.pads = [self.model.geom(f"gripper/{side}_pad1").id for side in ("left", "right")]
        self.camera = self.model.camera(CAMERA).id
        self.flange, self.base = self.model.body(FLANGE).id, self.model.body("base_link").id
        self.box_bodies = [self.model.body(name).id for name in BOX_BODIES]
        self.reach_openings, self.reach_offsets, self.pad_offsets = self._finger_reach(env)
        self.set_joints(np.asarray(tb.HOME_Q))
        self.eye = self.data.cam_xpos[self.camera].copy()           # nominal pose: no episode jitter
        self.cam_rot = self.data.cam_xmat[self.camera].reshape(3, 3).copy()
        self.focal = (HEIGHT / 2) / np.tan(np.radians(self.model.cam_fovy[self.camera]) / 2)

    def _finger_reach(self, env: tb.TabletopEnv) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """How far the pads travel along the tool's approach axis as the gripper closes.

        The 2F-140's fingertips swing on a linkage: closing moves the pads towards whatever the tool
        points at. Closing with the pads just above the table therefore drives them into it and the
        fingers stall. This closes the gripper once in free air, arm held at home, and returns
        (opening, pad travel in metres) so the controller can back the wrist off by that much, and
        with them how far each pad's middle is from the grip point along the closing axis.
        """
        data = mujoco.MjData(self.model)
        data.qpos[:6] = data.ctrl[:6] = tb.HOME_Q
        data.ctrl[env.grip_act] = env.grip_open_ctrl
        for _ in range(200):
            mujoco.mj_step(self.model, data)

        def sample() -> tuple[float, float, float]:
            opening = (data.qpos[env.grip_qadr] - env.grip_closed_q) / (env.grip_open_q - env.grip_closed_q)
            rot = data.site_xmat[self.site].reshape(3, 3)
            left, right = data.geom_xpos[self.pads]
            return (float(np.clip(opening, 0, 1)), float(rot[:, 2] @ (0.5 * (left + right) - data.site_xpos[self.site])),
                    0.5 * abs(float(rot[:, 1] @ (left - right))))

        _, open_reach, open_apart = sample()
        samples = [(1.0, 0.0, open_apart)]
        data.ctrl[env.grip_act] = env.grip_closed_ctrl
        for step in range(3000):
            mujoco.mj_step(self.model, data)
            if step % 10 == 0:
                opening, reach, apart = sample()
                samples.append((opening, reach - open_reach, apart))
        samples.sort()
        openings, offsets, apart = (np.array(column) for column in zip(*samples))
        return openings, offsets, apart

    def finger_reach(self, opening: float) -> float:
        return float(np.interp(opening, self.reach_openings, self.reach_offsets))

    def pad_outside(self, opening: float) -> float:
        """Grip point to the outer face of a pad along the closing axis, at this gripper opening."""
        return float(np.interp(opening, self.reach_openings, self.pad_offsets)) + float(self.model.geom_size[self.pads[0]][2])

    def set_joints(self, joints: np.ndarray) -> None:
        self.data.qpos[:6] = joints
        mujoco.mj_forward(self.model, self.data)

    def grip_point(self, opening: float = 1.0) -> np.ndarray:
        """The middle of the two finger pads at this gripper opening: the point the IK moves."""
        return self.data.geom_xpos[self.pads].mean(axis=0) + self.rotation()[:, 2] * self.finger_reach(opening)

    def pad_half_height(self) -> float:
        """Half the pads' extent along world z in the current pose (they are boxes, turned with the wrist)."""
        return float(np.mean([np.abs(self.data.geom_xmat[pad].reshape(3, 3)[2]) @ self.model.geom_size[pad]
                              for pad in self.pads]))

    def rotation(self) -> np.ndarray:
        return self.data.site_xmat[self.site].reshape(3, 3)

    def pinhole(self) -> bp.Camera:
        """The nominal camera as bolt_pose takes it."""
        return bp.Camera(tuple(self.eye), tuple(tuple(row) for row in self.cam_rot), float(self.focal), WIDTH, HEIGHT)

    def box_margin(self, joints: np.ndarray) -> float:
        """How far inside the safety box the nearest joint origin is at these joint angles (negative: outside)."""
        if not SAFETY_PLANES:
            return float("inf")
        self.set_joints(joints)
        return arm_limits.box_margin(self.data.xpos[self.box_bodies] - self.data.xpos[self.base], SAFETY_PLANES)

    def safe_step(self, joints: np.ndarray, delta: np.ndarray) -> np.ndarray:
        """The joint step held inside the pack's safety limits: J1 and J3 in range, flange speed, the box.

        The engine stops the episode on the first violation and scales nothing for us. A step that
        would take a joint origin closer than BOX_MARGIN to a plane (and closer than it is now) is
        refused with StageFailed, because the target behind it cannot be reached safely."""
        delta = np.array(delta, float)
        for index, (low, high) in JOINT_RANGES.values():
            delta[index] = np.clip(delta[index], low + JOINT_MARGIN - joints[index], high - JOINT_MARGIN - joints[index])
        self.set_joints(joints)
        jac = np.zeros((3, self.model.nv))
        mujoco.mj_jacBody(self.model, self.data, jac, None, self.flange)
        speed = float(np.linalg.norm(jac[:, :6] @ delta)) / tb.CONTROL_DT
        if speed > FLANGE_SPEED:
            delta *= FLANGE_SPEED / speed
        after = self.box_margin(joints + delta)
        if after < BOX_MARGIN and after < self.box_margin(joints):
            raise StageFailed(f"the next step would bring a joint origin within {after * 1000:.0f} mm of the safety box")
        self.set_joints(joints)
        return delta

    def solve(self, joints: np.ndarray, opening: float, target: np.ndarray, rotation: np.ndarray,
              most_steps: int = 400) -> np.ndarray | None:
        """Joint angles that put the grip point at the target pose, found by running the controller on the
        kinematic twin alone; None when it cannot get there inside the safety limits. For choosing between
        ways to do something before the real arm moves."""
        joints = np.array(joints, float)
        try:
            for _ in range(most_steps):
                delta, distance, turn = self.step_towards(joints, opening, target, rotation)
                if distance < REACHED and turn < TURNED:
                    return joints
                joints = joints + delta
        except StageFailed:
            return None
        return None

    def limit_lead(self, joints: np.ndarray, commanded: np.ndarray, delta: np.ndarray) -> np.ndarray:
        """The joint step changed so that the commanded joints end within LEAD_LIMIT of the measured ones at the flange.

        The whole lead after the step (command + step - measured) is scaled back to the limit, so a command
        that has run ahead is pulled in again and the step still points the way the controller asked."""
        self.set_joints(joints)
        jac = np.zeros((3, self.model.nv))
        mujoco.mj_jacBody(self.model, self.data, jac, None, self.flange)
        lead = commanded + delta - joints
        ahead = float(np.linalg.norm(jac[:, :6] @ lead))
        if ahead <= LEAD_LIMIT:
            return delta
        return np.clip(lead * (LEAD_LIMIT / ahead) - (commanded - joints), -ENGINE_JOINT_STEP, ENGINE_JOINT_STEP)

    def world_to_pixel(self, point: np.ndarray) -> np.ndarray:
        """Where a world point appears in the frame under the nominal calibration."""
        rel = self.cam_rot.T @ (np.asarray(point, float) - self.eye)
        return np.array([(WIDTH - 1) / 2 + self.focal * rel[0] / -rel[2], (HEIGHT - 1) / 2 - self.focal * rel[1] / -rel[2]])

    def pixel_to_table(self, pixel, plane_z: float) -> np.ndarray:
        """World xy where the ray through a pixel meets the horizontal plane at `plane_z`."""
        u, v = pixel
        ray = self.cam_rot @ np.array([(u - (WIDTH - 1) / 2) / self.focal, ((HEIGHT - 1) / 2 - v) / self.focal, -1.0])
        if ray[2] >= -1e-6:
            raise ValueError(f"pixel {pixel} does not look down at the table")
        return (self.eye + ray * ((plane_z - self.eye[2]) / ray[2]))[:2]

    def step_towards(self, joints: np.ndarray, opening: float, target: np.ndarray, rot_target: np.ndarray,
                     reach: float = MAX_POS_ERROR) -> tuple[np.ndarray, float, float]:
        """One damped least-squares step towards the target pose.

        Returns (joint deltas, metres still to go, radians still to turn)."""
        self.set_joints(joints)
        jac_pos, jac_rot = np.zeros((3, self.model.nv)), np.zeros((3, self.model.nv))
        point = self.grip_point(opening)
        mujoco.mj_jac(self.model, self.data, jac_pos, jac_rot, point, self.body)
        pos_error = target - point
        distance = float(np.linalg.norm(pos_error))
        if distance > reach:
            pos_error *= reach / distance
        current = self.rotation()
        rot_error = 0.5 * sum(np.cross(current[:, i], rot_target[:, i]) for i in range(3))
        turn = float(np.linalg.norm(rot_error))
        fed = rot_error * min(1.0, MAX_ROT_ERROR / max(turn, 1e-9))
        jac = np.vstack((jac_pos[:, :6], jac_rot[:, :6]))
        update = np.linalg.solve(jac.T @ jac + IK_DAMPING * np.eye(6), jac.T @ np.concatenate((pos_error, fed)))
        step = IK_GAIN * update
        step *= min(1.0, MAX_JOINT_STEP / max(float(np.abs(step).max()), 1e-9))   # one factor: the direction is kept
        return self.safe_step(joints, step), distance, turn


def tool_rotation(axis_xy: np.ndarray, current: np.ndarray) -> np.ndarray:
    """Tool frame pointing straight down with the fingers closing across `axis_xy`."""
    axis = axis_xy / np.linalg.norm(axis_xy)
    closing = np.array([-axis[1], axis[0], 0.0])
    if closing @ current[:, 1] < 0:      # of the two ways round, the one nearer the wrist's current turn
        closing = -closing
    down = np.array([0.0, 0.0, -1.0])
    return np.column_stack((np.cross(closing, down), closing, down))


def rotation_about(axis: np.ndarray, angle: float) -> np.ndarray:
    """Rotation by `angle` radians about a unit `axis` (Rodrigues)."""
    x, y, z = axis
    cross = np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])
    return np.eye(3) + np.sin(angle) * cross + (1.0 - np.cos(angle)) * cross @ cross


def holding(opening: float) -> bool:
    """Is something between the pads, going by how far the closed gripper stayed open?"""
    return bool(HOLDING[0] < opening < HOLDING[1])


@dataclass(frozen=True)
class Stage:
    """One leg of a motion: take the grip point to `target` with the tool at `rotation`, gripper commanded
    to `gripper` (1 open .. 0 closed), in at most `limit` steps. What ends it:

    "reached"  the grip point is at the target.
    "still"    the fingers have stopped moving (they start slowly, so a fixed count ends before they have closed).
    "count"    every step is run.
    "touch"    like "reached", but slow, and it also ends when the arm stops gaining on the target
               because something is in the way: then `state["touched"]` is set.
    """

    name: str
    target: np.ndarray
    rotation: np.ndarray
    gripper: float
    limit: int
    ends_on: str = "reached"


def run_stages(port: int, episode_id: str, arm: Arm, stages: list[Stage], state: dict, out: Path) -> dict:
    """Drive the arm through `stages`, one `/step` per control step; returns the state, updated."""
    joints, opening = np.asarray(state["joints"], float), float(state["opening"])
    commanded = np.asarray(state.get("commanded", state["joints"]), float)   # what the engine's own joint target should be
    response = None
    for stage in stages:
        name, target, rotation = stage.name, np.asarray(stage.target, float), np.asarray(stage.rotation, float)
        reach = PROBE_REACH if stage.ends_on == "touch" else MAX_POS_ERROR
        arriving = stage.ends_on in ("reached", "touch")
        distance, turn, still, last_opening, arrived = float("nan"), float("nan"), 0, None, False
        first_opening, gains, touched = opening, [], False
        for _ in range(stage.limit):
            delta, distance, turn = arm.step_towards(joints, opening, target, rotation, reach)
            if arriving and distance < REACHED and turn < TURNED:
                arrived = True
                break
            gains.append(distance + ROTATION_WEIGHT * turn)
            if stage.ends_on == "touch" and len(gains) > 2 * STALLED_STEPS and gains[-1 - STALLED_STEPS] - gains[-1] < STALLED:
                touched = True
                break
            if stage.ends_on == "reached" and len(gains) > 2 * STUCK_STEPS and gains[-1 - STUCK_STEPS] - gains[-1] < STUCK:
                break       # blocked: more steps would only push harder
            delta = arm.limit_lead(joints, commanded, delta)
            commanded = commanded + delta
            action = {"type": "joint_delta", "values": [round(float(v), 6) for v in delta], "gripper": stage.gripper}
            # `step` makes the engine refuse the action if it is not at the step this script thinks it is,
            # which is what happens when a call is repeated after its reply was lost.
            response = post(port, "/step", {"episode_id": episode_id, "step": state["steps"], "action": action})
            state["steps"] = int(response["step"])
            proprio = response["observation"]["proprio"]
            joints, opening = np.asarray(proprio["joint_pos"], float), float(proprio["gripper"])
            moved = None if last_opening is None else abs(opening - last_opening)
            started = abs(opening - first_opening) > GRIPPER_STARTED or abs(opening - stage.gripper) < GRIPPER_STARTED
            still = still + 1 if started and moved is not None and moved < GRIPPER_STILL else 0
            last_opening = opening
            stop = (response.get("info") or {}).get("protective_stop")
            if stop:
                record = {"stage": name, **stop}
                (out / "protective_stop.json").write_text(json.dumps(record) + "\n", encoding="utf-8")
                raise ProtectiveStop(f"protective stop in stage '{name}': limit {stop.get('limit')}, value {stop.get('value')}, "
                                     f"step {stop.get('step')}")
            if response["done"] or (stage.ends_on == "still" and still >= GRIPPER_STILL_STEPS):
                break
        else:
            if arriving:   # the last allowed step may be the one that arrives
                _, distance, turn = arm.step_towards(joints, opening, target, rotation, reach)
                arrived = distance < REACHED and turn < TURNED
        arm.set_joints(joints)
        state["stages"].append({"stage": name, "steps_so_far": state["steps"], "distance_to_target_mm": round(distance * 1000, 1),
                                "gripper_opening": round(opening, 3), **({"touched": touched} if stage.ends_on == "touch" else {})})
        print(f"{name:9s} step {state['steps']:4d}  {distance * 1000:6.1f} mm from target  gripper {opening:.2f}"
              + ("  touched" if touched else ""), flush=True)
        if response is not None:
            save_frames(response["observation"], out, f"after-{name}")
            state["last"] = {key: response.get(key) for key in ("done", "success", "score", "quality", "quality_limit", "doneness")}
        state["joints"], state["opening"], state["commanded"] = joints.tolist(), opening, commanded.tolist()
        state["touched"], state["grip_point"] = touched, arm.grip_point(opening).tolist()
        if response is not None and response["done"]:
            break
        if stage.ends_on == "reached" and not arrived:
            raise StageFailed(f"stage '{name}' stopped after {len(gains)} of {stage.limit} steps, still {distance * 1000:.1f} mm and "
                              f"{np.degrees(turn):.1f} degrees from its target")
    return state


def tray_from_bores(far: np.ndarray, near: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Tray centre and long axis from the two outer bolt holes on the block's top face.

    From the right camera the block hides most of the tray floor, so a pixel "in the tray" lands on its
    far wall. The round holes on top are always in view and sit at a known height, and the pack's
    fixture drawing gives the tray's place relative to them. Returns (centre xy, axis xy, hole spacing
    measured / drawn), the last as a check on the two pixels.
    """
    drawn_far, drawn_near = (np.array(fx.SEATS[name].xy) for name in ("bore_m30", "bore_m24"))
    drawn_tray = np.array(fx.SEATS["tray"].xy)
    drawn_axis = (drawn_near - drawn_far) / np.linalg.norm(drawn_near - drawn_far)
    drawn_side = np.array([-drawn_axis[1], drawn_axis[0]])
    along, across = (drawn_tray - drawn_far) @ drawn_axis, (drawn_tray - drawn_far) @ drawn_side
    axis = (near - far) / np.linalg.norm(near - far)
    side = np.array([-axis[1], axis[0]])
    spacing = float(np.linalg.norm(near - far) / np.linalg.norm(drawn_near - drawn_far))
    return far + along * axis + across * side, axis, spacing


def at(xy: np.ndarray, z: float) -> np.ndarray:
    return np.array([xy[0], xy[1], z])


def lean_face_from_bores(far: np.ndarray, near: np.ndarray) -> bp.LeanFace:
    """The block face a bolt can lean on, placed by the two outer holes like the tray (fixture drawing)."""
    drawn_far, drawn_near = (np.array(fx.SEATS[name].xy) for name in ("bore_m30", "bore_m24"))
    drawn_point, drawn_inward, _span = fx.lean_face(fx.FIXTURE_SPEC, fx.NOMINAL_POSE)
    drawn_axis = (drawn_near - drawn_far) / np.linalg.norm(drawn_near - drawn_far)
    drawn_side = np.array([-drawn_axis[1], drawn_axis[0]])
    axis = (near - far) / np.linalg.norm(near - far)
    side = np.array([-axis[1], axis[0]])

    def placed(vector: np.ndarray) -> np.ndarray:
        return (vector @ drawn_axis) * axis + (vector @ drawn_side) * side

    return bp.LeanFace(tuple(far + placed(drawn_point - drawn_far)), tuple(placed(np.asarray(drawn_inward, float))))


def flat_grasp(decision: dict, arm: Arm) -> dict:
    """Top-down pinch at table height on a part that lies flat: the pinch and axis pixels on the table plane."""
    pinch_xy = arm.pixel_to_table(decision["pinch"], PINCH_PLANE_Z)
    a, b = (arm.pixel_to_table(pixel, PINCH_PLANE_Z) for pixel in decision["axis"])
    rotation = tool_rotation(b - a, arm.rotation())
    return {"kind": bp.LYING, "point": at(pinch_xy, TABLE_CLEARANCE + arm.pad_half_height()).tolist(),
            "rotation": rotation.tolist(), "approach_z": HOVER_Z, "lift_z": HOVER_Z,
            "axis_deg": round(float(np.degrees(np.arctan2(*(b - a)[::-1]))), 1)}


def shank_grasp(pose: bp.BoltPose, drawing: bp.BoltDrawing, arm: Arm, joints: np.ndarray) -> dict:
    """A pinch from above on the shank of a bolt that stands on its head or leans on the block.

    The pads are 65 mm long and 27 mm wide, and a round shank squirts out sideways when a pad's edge
    rather than its face meets it. The nominal calibration is off by a couple of centimetres every
    episode, so the grasp has to forgive that in both directions:

    - along the closing direction the open gripper spans 140 mm, so the fingers close along the
      direction that is least certain (standing: the camera's line of sight; leaning: along the
      block face, which is nearly the same);
    - across it, the pads are set at an angle to the shank, so that the shank crosses each pad's
      face wherever it is within about 25 mm. A leaning bolt is already at an angle to a tool that
      points straight down. For a standing bolt the tool is tipped over about its closing axis,
      to whichever side leaves the arm more room inside the safety box.

    The bolt hangs from the pads afterwards: `head_tool` and `axis_tool` say how, in the tool frame."""
    head, axis = np.asarray(pose.head, float), pose.axis
    half = arm.pad_half_height()
    if pose.pose == bp.STANDING:
        line_of_sight = head[:2] - arm.eye[:2]
        across = np.array([-line_of_sight[1], line_of_sight[0]])
        point = at(head[:2], STANDING_GRASP_Z)
        down = tool_rotation(across, arm.rotation())
        tipped = [rotation_about(down[:, 1], sign * STANDING_GRASP_TILT) @ down for sign in (1.0, -1.0)]
        above = at(point, pose.tip[2] + OVER_PART + half)
        reached = [(arm.box_margin(found), index) for index, option in enumerate(tipped)
                   if (over := arm.solve(joints, 1.0, above, option)) is not None
                   and (found := arm.solve(over, 1.0, point, option)) is not None]
        rotation = tipped[max(reached)[1]] if reached else down
    else:
        across = axis[:2]
        point = pose.along(LEAN_GRASP_FRACTION * drawing.head_to_tip) - LEAN_BACK_OFF * np.append(across / np.linalg.norm(across), 0.0)
        point[2] = max(point[2], TABLE_CLEARANCE + half)
        rotation = tool_rotation(across, arm.rotation())
    carry_z = max(HOVER_Z, fx.BLOCK_TOP_Z + point[2] + CARRY_CLEARANCE)   # the bolt hangs as far below the pads as they were off the table
    return {"kind": pose.pose, "point": point.tolist(), "rotation": rotation.tolist(),
            "approach_z": float(max(pose.tip[2], pose.head[2]) + OVER_PART + half), "lift_z": float(carry_z),
            "head_tool": (rotation.T @ (head - point)).tolist(), "axis_tool": (rotation.T @ axis).tolist(),
            "tilt_deg": round(float(np.degrees(pose.tilt)), 1),
            "axis_deg": round(float(np.degrees(np.arctan2(across[1], across[0]))), 1)}


def grasp_plans(decision: dict, arm: Arm, joints: np.ndarray) -> tuple[list[dict], dict | None]:
    """The grasps to try, in order, and the bolt pose they came from (None for a part taken to lie flat).

    A bolt whose two pixels fit more than one pose gets one grasp per pose, most upright first: a
    pinch at shank height closes on nothing over a lying bolt and leaves it where it was."""
    flat = flat_grasp(decision, arm)
    drawing = bp.DRAWINGS.get(decision.get("part", ""))
    if drawing is None or "head" not in decision or "tip" not in decision:
        return [flat], None
    face = None
    if "bore_far" in decision:
        face = lean_face_from_bores(*(arm.pixel_to_table(decision[key], fx.BLOCK_TOP_Z) for key in ("bore_far", "bore_near")))
    try:
        pose = bp.reconstruct(arm.pinhole(), decision["head"], decision["tip"], drawing, lean_face=face)
    except ValueError as err:
        print(f"bolt pose: {err}; taking it to lie flat", flush=True)
        return [flat], {"pose": None, "error": str(err)}
    record = {"pose": pose.pose, "tilt_deg": round(float(np.degrees(pose.tilt)), 1), "head": np.round(pose.head, 4).tolist(),
              "tip": np.round(pose.tip, 4).tolist(), "misfit_m": pose.fits, "alternatives": list(pose.alternatives)}
    print(f"bolt pose: {pose.pose} (misfit m {pose.fits}; also fits {list(pose.alternatives) or 'nothing else'})", flush=True)
    shank = shank_grasp(pose, drawing, arm, joints)
    arm.set_joints(joints)
    return [flat if name == bp.LYING else shank for name in (pose.pose, *pose.alternatives)], record


def pick(args: argparse.Namespace) -> None:
    """Approach, close on the part and lift it; then save a frame for the calibration look."""
    out = Path(args.out)
    episode = json.loads((out / "episode.json").read_text(encoding="utf-8"))
    decision, decision_hash = read_decision(out / "decision.json")
    (out / "state.json").unlink(missing_ok=True)       # never leave an earlier run's state for `place` to pick up
    (out / "lift-grid.png").unlink(missing_ok=True)
    arm = Arm()
    state = {"joints": episode["proprio"]["joint_pos"], "opening": episode["proprio"]["gripper"], "steps": 0,
             "stages": [], "last": None}
    arm.set_joints(np.asarray(state["joints"], float))
    plans, pose = grasp_plans(decision, arm, np.asarray(state["joints"], float))
    grasp = None
    for number, plan in enumerate(plans):
        point, rotation = np.asarray(plan["point"]), np.asarray(plan["rotation"])
        above, tag = at(point, plan["approach_z"]), "" if number == 0 else f"-{number + 1}"
        state = run_stages(args.port, episode["episode_id"], arm, [
            Stage("approach" + tag, above, rotation, 1.0, 200),
            Stage("descend" + tag, point, rotation, 1.0, 110),
            Stage("close" + tag, point, rotation, 0.0, 120, "still"),
        ], state, out)
        if (state["last"] or {}).get("done"):
            break
        if holding(state["opening"]):
            grasp = plan
            break
        print(f"closed on nothing (opening {state['opening']:.2f}) with the {plan['kind']} grasp", flush=True)
        if number + 1 < len(plans):     # open again above the spot, clear of whatever is there, and try the next pose
            state = run_stages(args.port, episode["episode_id"], arm, [
                Stage("reopen" + tag, above, rotation, 1.0, 120), Stage("opened" + tag, above, rotation, 1.0, 60, "still"),
            ], state, out)
    if (state["last"] or {}).get("done"):
        raise StageFailed("the engine ended the episode during the pick: " + json.dumps(state["last"]))
    if grasp is None:
        raise StageFailed(f"pick failed: the gripper closed on nothing (opening {state['opening']:.2f}) "
                          f"after trying {[plan['kind'] for plan in plans]}")
    point, rotation = np.asarray(grasp["point"]), np.asarray(grasp["rotation"])
    state = run_stages(args.port, episode["episode_id"], arm,
                       [Stage("lift", at(point, grasp["lift_z"]), rotation, 0.0, 110)], state, out)
    if (state["last"] or {}).get("done"):
        raise StageFailed("the engine ended the episode during the pick: " + json.dumps(state["last"]))
    if not holding(state["opening"]):      # the part slipped out on the way up: placing nothing would only waste the episode
        raise StageFailed(f"pick failed: the gripper is empty after the lift (opening {state['opening']:.2f})")
    arm.set_joints(np.asarray(state["joints"], float))
    state.update({
        "episode_id": episode["episode_id"], "decision_sha256": decision_hash,
        "pinch_xy": point[:2].tolist(), "grasp_rotation": grasp["rotation"], "axis_deg": grasp["axis_deg"],
        "grasp": grasp, "bolt_pose": pose, "holding": True,
        # where the nominal calibration says the grip point now is in the frame; the model marks where it really is
        "grip_point_expected_pixel": [round(float(v), 1) for v in arm.world_to_pixel(arm.grip_point(state["opening"]))],
    })
    (out / "state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    save_grid(out / f"after-lift-{CAMERA}.jpg", out / f"lift-grid.png")
    print(f"holding a part: True (opening {state['opening']:.2f}, {grasp['kind']} grasp)")
    print(f"look at {out / 'lift-grid.png'}: mark the middle of the part between the two fingers, then run place --fingers U V")


def tilted_release(grasp: dict, drawing: bp.BoltDrawing, tray_xy: np.ndarray, tray_axis: np.ndarray,
                   current: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where to let go of a bolt hanging from the pads so that it falls flat along the tray.

    The tray is narrower than the bolt is long, so the bolt must end up along it. The tool turns to
    close across the tray, then tips about its closing axis until the bolt is RELEASE_TILT off
    vertical (more if it already hangs further over): past its tip-over angle, so once its head is
    down it falls the way it leans. Returns (tool rotation above the tray, tool rotation at the
    release, grip point at the release). Of the two ways to tip, the smaller turn wins, then the
    one that keeps the wrist on the robot's side of the tray."""
    top = tool_rotation(tray_axis, current)
    closing, up = top[:, 1], np.array([0.0, 0.0, 1.0])
    head_tool, axis_tool = np.asarray(grasp["head_tool"], float), np.asarray(grasp["axis_tool"], float)
    have = top @ axis_tool
    tilt = max(RELEASE_TILT, float(np.arccos(np.clip(have[2], -1.0, 1.0))))
    options = []
    for sign in (1.0, -1.0):
        along = sign * top[:, 0]                      # horizontal, along the tray: the way the bolt will fall
        want = np.sin(tilt) * along + np.cos(tilt) * up
        turn = float(np.arctan2(closing @ np.cross(have, want), have @ want))
        rotation = rotation_about(closing, turn) @ top
        options.append((round(abs(turn), 2), -float(rotation[:2, 2] @ tray_xy), rotation, along))
    _, _, rotation, along = min(options, key=lambda option: option[:2])
    head_offset = rotation @ head_tool
    floor = fx.SEATS["tray"].floor_z
    xy = tray_xy - 0.5 * drawing.head_to_tip * along[:2] - head_offset[:2]   # the fallen bolt's middle on the tray's
    z = floor + RELEASE_GAP + drawing.head_z(tilt) - head_offset[2]
    return top, rotation, at(xy, z)


def place(args: argparse.Namespace) -> None:
    """Carry the part to the place pixel, corrected by the calibration look, and let go."""
    out = Path(args.out)
    episode = json.loads((out / "episode.json").read_text(encoding="utf-8"))
    decision, decision_hash = read_decision(out / "decision.json")
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    if state.get("episode_id") != episode["episode_id"] or state.get("decision_sha256") != decision_hash:
        raise ValueError("state.json is not from a pick of this episode with this decision.json: run `pick` again")
    if not state.get("holding"):
        raise ValueError("the pick did not end with a part in the gripper: nothing to place")
    arm = Arm()
    # The side cameras are moved a little every episode. To first order that slides the whole frame, so the
    # gap between where the gripper is seen and where the nominal calibration puts it corrects other pixels.
    offset = np.zeros(2) if args.fingers is None else np.asarray(args.fingers, float) - np.asarray(state["grip_point_expected_pixel"])
    spacing = None
    if "bore_far" in decision:   # preferred: find the tray from the two outer holes on the block's top
        far, near = (arm.pixel_to_table(np.asarray(decision[key], float) - offset, fx.BLOCK_TOP_Z)
                     for key in ("bore_far", "bore_near"))
        place_xy, axis, spacing = tray_from_bores(far, near)
        c, d = place_xy, place_xy + axis
    else:
        place_xy = arm.pixel_to_table(np.asarray(decision["place"], float) - offset, PLACE_PLANE_Z)
        c, d = (arm.pixel_to_table(np.asarray(pixel, float) - offset, PLACE_PLANE_Z) for pixel in decision["place_axis"])
    grasp = state.get("grasp") or {"kind": bp.LYING}
    tray_axis = (d - c) / np.linalg.norm(d - c)
    release_opening = float(min(1.0, max(RELEASE_OPENING, state["opening"] + RELEASE_EXTRA)))
    if grasp["kind"] == bp.LYING:
        top = tilted = tool_rotation(tray_axis, np.asarray(state["grasp_rotation"]))
        along, carry_z, release_z = np.zeros(2), HOVER_Z, RELEASE_Z
    else:
        top, tilted, release = tilted_release(grasp, bp.DRAWINGS[decision["part"]], place_xy, tray_axis,
                                              np.asarray(state["grasp_rotation"]))
        along, carry_z, release_z = release[:2] - place_xy, grasp["lift_z"], float(release[2])
    episode_id, drop_xy, probe = episode["episode_id"], place_xy + along, None
    if "bore_far" in decision:
        # Feel for the block face on the tray's side: the fingers close across the tray, so one of them meets it.
        away = np.array([-tray_axis[1], tray_axis[0]])        # across the tray, from the block towards the outer wall
        half_width = fx.SEATS["tray"].half[0]
        probe_z = fx.BLOCK_TOP_Z + PAD_OVER_BLOCK
        start = drop_xy + PROBE_STANDOFF * away
        state = run_stages(args.port, episode_id, arm, [
            Stage("carry", at(start, carry_z), top, 0.0, 240),
            Stage("drop", at(start, probe_z), top, 0.0, 120),
            Stage("probe", at(start - PROBE_TRAVEL * away, probe_z), top, 0.0, 80, "touch"),
        ], state, out)
        if not (state["last"] or {}).get("done"):
            middle = float(np.asarray(state["grip_point"])[:2] @ away) - (arm.pad_outside(state["opening"]) + PAD_SHORT) + half_width
            shift = middle - float(place_xy @ away)
            probe = {"touched": bool(state["touched"]), "shift_mm": round(shift * 1000, 1), "opening": round(state["opening"], 3),
                     "grip_point": np.round(state["grip_point"], 4).tolist()}
            if state["touched"] and abs(shift) <= PROBE_TRUSTED:
                drop_xy = drop_xy + shift * away
                probe["used"] = True
            print(f"probe: {probe}", flush=True)
        stages = [Stage("centre", at(drop_xy, probe_z), top, 0.0, 80)]
    else:
        stages = [Stage("carry", at(drop_xy, carry_z), top, 0.0, 240)]
    stages += [
        # lowered slowly, and let go where the part or a finger meets something, if that comes first
        Stage("lower", at(drop_xy, release_z), tilted, 0.0, 160, "touch"),
        Stage("release", at(drop_xy, release_z), tilted, release_opening, 120, "still"),
        Stage("retreat", at(drop_xy, carry_z), tilted, release_opening, 110),
        Stage("wait", at(drop_xy, carry_z), tilted, 1.0, 80, "count"),
    ]
    if not (state["last"] or {}).get("done"):
        state = run_stages(args.port, episode_id, arm, stages, state, out)
    last = state["last"] or {}
    finished = bool(last.get("done"))
    result = {
        "model": decision.get("model"), "task": episode["task"], "seed": episode["seed"],
        "instruction": episode["instruction"], "steps": state["steps"], **last,
        # The engine only gives a final score when it ends the episode. If the stages ran out first, the
        # numbers above are the engine's running estimate, not a result.
        "episode_finished": finished,
        "calibration_offset_pixels": offset.round(1).tolist(), "fingers_marked": args.fingers,
        "bore_spacing_measured_over_drawn": None if spacing is None else round(spacing, 3),
        "chosen_world_xy": {"pinch": np.round(state["pinch_xy"], 4).tolist(), "place": place_xy.round(4).tolist(),
                            "axis_deg": state["axis_deg"],
                            "place_axis_deg": round(float(np.degrees(np.arctan2(*(d - c)[::-1]))), 1)},
        "grasp": grasp.get("kind"), "bolt_pose": state.get("bolt_pose"), "probe": probe,
        "decision": decision, "stages": state["stages"],
    }
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if finished:
        print(f"success {last.get('success')}  score {last.get('score')}  steps {state['steps']}  -> {out / 'result.json'}")
    else:
        print(f"NOT FINISHED: the stages ended at step {state['steps']} before the engine ended the episode; "
              f"running score {last.get('score')} is not a result  -> {out / 'result.json'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    look = sub.add_parser("observe", help="reset an episode and save the frames a model should look at")
    look.add_argument("--task", default="bolt_to_tray")
    look.add_argument("--seed", type=int, required=True)
    grab = sub.add_parser("pick", help="approach, grasp and lift, from decision.json")
    drop = sub.add_parser("place", help="carry to the place pixel and let go")
    drop.add_argument("--fingers", type=float, nargs=2, metavar=("U", "V"),
                      help="pixel of the held part between the fingers in after-lift frame (the calibration look)")
    for command in (look, grab, drop):
        command.add_argument("--port", type=int, default=8090)
        command.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        {"observe": observe, "pick": pick, "place": place}[args.command](args)
    except (EngineError, StageFailed, ValueError, KeyError, FileNotFoundError) as err:
        sys.exit(f"pixel_pick {args.command} failed: {err}")


if __name__ == "__main__":
    main()
