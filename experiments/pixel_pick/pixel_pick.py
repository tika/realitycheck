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
     "model": "...", "rationale": "..."}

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
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
ENGINE_DIR = Path(os.environ.get("RC_ENGINE_DIR") or REPO / "pack" / "reality-check-practice" / "engine")
if not (ENGINE_DIR / "rc_engine").is_dir():
    sys.exit(f"engine not found at {ENGINE_DIR}: set RC_ENGINE_DIR to the pack's engine/ folder")
sys.path.insert(0, str(ENGINE_DIR))

import mujoco  # noqa: E402  (after the engine path is set up)
from PIL import Image, ImageDraw  # noqa: E402
from rc_engine.tasks import fixture as fx  # noqa: E402
from rc_engine.tasks import tabletop as tb  # noqa: E402

WIDTH, HEIGHT = 640, 360
VIEWS = ("wrist", "left", "right")
CAMERA = "right"
GRID_STEP, GRID_SCALE = 40, 2

MAX_JOINT_STEP = 0.04        # rad per 50 ms step, under the engine's 0.05 clamp
IK_GAIN = 0.5
IK_DAMPING = 3e-4
MAX_POS_ERROR = 0.06         # metres of position error fed to one IK step
REACHED = 0.004              # metres: a stage's target counts as reached inside this
TURNED = 0.05                # radians: and the tool frame within this of its target
MIN_PIXEL_GAP = 5.0          # two pixels that define a direction must be at least this far apart
GRIPPER_STILL = 0.002        # opening change per step under which the fingers count as stopped
GRIPPER_STILL_STEPS = 4      # for this many steps in a row

TABLE_CLEARANCE = 0.003      # pad bottom above the table when closing on a part
PINCH_PLANE_Z = 0.015        # height at which the pinch pixel is taken to lie: an M30 shaft's axis
PLACE_PLANE_Z = 0.012        # height at which the place pixel is taken to lie: just above the tray floor
HOVER_Z = 0.16               # pad centre height for moves across the table
RELEASE_Z = 0.07             # pad centre height when letting go: pad bottoms clear the tray wall
RELEASE_OPENING = 0.4        # partial opening to let go without swinging a pad into the fixture block


class EngineError(RuntimeError):
    pass


class StageFailed(RuntimeError):
    """A motion stage used all its steps without arriving: going on would act on a wrong pose."""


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
        self.reach_openings, self.reach_offsets = self._finger_reach(env)
        self.set_joints(np.asarray(tb.HOME_Q))
        self.eye = self.data.cam_xpos[self.camera].copy()           # nominal pose: no episode jitter
        self.cam_rot = self.data.cam_xmat[self.camera].reshape(3, 3).copy()
        self.focal = (HEIGHT / 2) / np.tan(np.radians(self.model.cam_fovy[self.camera]) / 2)

    def _finger_reach(self, env: tb.TabletopEnv) -> tuple[np.ndarray, np.ndarray]:
        """How far the pads travel along the tool's approach axis as the gripper closes.

        The 2F-140's fingertips swing on a linkage: closing moves the pads towards whatever the tool
        points at. Closing with the pads just above the table therefore drives them into it and the
        fingers stall. This closes the gripper once in free air, arm held at home, and returns
        (opening, pad travel in metres) so the controller can back the wrist off by that much.
        """
        data = mujoco.MjData(self.model)
        data.qpos[:6] = data.ctrl[:6] = tb.HOME_Q
        data.ctrl[env.grip_act] = env.grip_open_ctrl
        for _ in range(200):
            mujoco.mj_step(self.model, data)

        def sample() -> tuple[float, float]:
            opening = (data.qpos[env.grip_qadr] - env.grip_closed_q) / (env.grip_open_q - env.grip_closed_q)
            rot = data.site_xmat[self.site].reshape(3, 3)
            return float(np.clip(opening, 0, 1)), float(rot[:, 2] @ (data.geom_xpos[self.pads].mean(axis=0) - data.site_xpos[self.site]))

        _, open_reach = sample()
        samples = [(1.0, 0.0)]
        data.ctrl[env.grip_act] = env.grip_closed_ctrl
        for step in range(3000):
            mujoco.mj_step(self.model, data)
            if step % 10 == 0:
                opening, reach = sample()
                samples.append((opening, reach - open_reach))
        samples.sort()
        openings, offsets = (np.array(column) for column in zip(*samples))
        return openings, offsets

    def finger_reach(self, opening: float) -> float:
        return float(np.interp(opening, self.reach_openings, self.reach_offsets))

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

    def step_towards(self, joints: np.ndarray, opening: float, target: np.ndarray,
                     rot_target: np.ndarray) -> tuple[np.ndarray, float, float]:
        """One damped least-squares step towards the target pose.

        Returns (joint deltas, metres still to go, radians still to turn)."""
        self.set_joints(joints)
        jac_pos, jac_rot = np.zeros((3, self.model.nv)), np.zeros((3, self.model.nv))
        point = self.grip_point(opening)
        mujoco.mj_jac(self.model, self.data, jac_pos, jac_rot, point, self.body)
        pos_error = target - point
        distance = float(np.linalg.norm(pos_error))
        if distance > MAX_POS_ERROR:
            pos_error *= MAX_POS_ERROR / distance
        current = self.rotation()
        rot_error = 0.5 * sum(np.cross(current[:, i], rot_target[:, i]) for i in range(3))
        jac = np.vstack((jac_pos[:, :6], jac_rot[:, :6]))
        update = np.linalg.solve(jac.T @ jac + IK_DAMPING * np.eye(6), jac.T @ np.concatenate((pos_error, rot_error)))
        return np.clip(IK_GAIN * update, -MAX_JOINT_STEP, MAX_JOINT_STEP), distance, float(np.linalg.norm(rot_error))


def tool_rotation(axis_xy: np.ndarray, current: np.ndarray) -> np.ndarray:
    """Tool frame pointing straight down with the fingers closing across `axis_xy`."""
    axis = axis_xy / np.linalg.norm(axis_xy)
    closing = np.array([-axis[1], axis[0], 0.0])
    if closing @ current[:, 1] < 0:      # of the two ways round, the one nearer the wrist's current turn
        closing = -closing
    down = np.array([0.0, 0.0, -1.0])
    return np.column_stack((np.cross(closing, down), closing, down))


def run_stages(port: int, episode_id: str, arm: Arm, stages: list, state: dict, out: Path) -> dict:
    """Drive the arm through `stages`, one `/step` per control step; returns the last engine response."""
    joints, opening = np.asarray(state["joints"], float), float(state["opening"])
    response = None
    for name, target, rotation, gripper, limit, ends_on in stages:
        distance, turn, still, last_opening, arrived = float("nan"), float("nan"), 0, None, False
        for _ in range(limit):
            delta, distance, turn = arm.step_towards(joints, opening, target, rotation)
            if ends_on == "reached" and distance < REACHED and turn < TURNED:
                arrived = True
                break
            action = {"type": "joint_delta", "values": [round(float(v), 6) for v in delta], "gripper": gripper}
            # `step` makes the engine refuse the action if it is not at the step this script thinks it is,
            # which is what happens when a call is repeated after its reply was lost.
            response = post(port, "/step", {"episode_id": episode_id, "step": state["steps"], "action": action})
            state["steps"] = int(response["step"])
            proprio = response["observation"]["proprio"]
            joints, opening = np.asarray(proprio["joint_pos"], float), float(proprio["gripper"])
            moved = None if last_opening is None else abs(opening - last_opening)
            still = still + 1 if moved is not None and moved < GRIPPER_STILL else 0
            last_opening = opening
            if response["done"] or (ends_on == "still" and still >= GRIPPER_STILL_STEPS):
                break
        state["stages"].append({"stage": name, "steps_so_far": state["steps"],
                                "distance_to_target_mm": round(distance * 1000, 1), "gripper_opening": round(opening, 3)})
        print(f"{name:9s} step {state['steps']:4d}  {distance * 1000:6.1f} mm from target  gripper {opening:.2f}", flush=True)
        if response is not None:
            save_frames(response["observation"], out, f"after-{name}")
            state["last"] = {key: response.get(key) for key in ("done", "success", "score", "quality", "quality_limit", "doneness")}
        state["joints"], state["opening"] = joints.tolist(), opening
        if response is not None and response["done"]:
            break
        if ends_on == "reached" and not arrived:
            raise StageFailed(f"stage '{name}' used all {limit} steps and is still {distance * 1000:.1f} mm and "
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


def pick(args: argparse.Namespace) -> None:
    """Approach, close on the part and lift it; then save a frame for the calibration look."""
    out = Path(args.out)
    episode = json.loads((out / "episode.json").read_text(encoding="utf-8"))
    decision, decision_hash = read_decision(out / "decision.json")
    (out / "state.json").unlink(missing_ok=True)       # never leave an earlier run's state for `place` to pick up
    (out / "lift-grid.png").unlink(missing_ok=True)
    arm = Arm()
    pinch_xy = arm.pixel_to_table(decision["pinch"], PINCH_PLANE_Z)
    a, b = (arm.pixel_to_table(pixel, PINCH_PLANE_Z) for pixel in decision["axis"])
    state = {"joints": episode["proprio"]["joint_pos"], "opening": episode["proprio"]["gripper"], "steps": 0,
             "stages": [], "last": None}
    arm.set_joints(np.asarray(state["joints"], float))
    rotation = tool_rotation(b - a, arm.rotation())
    grasp_z = TABLE_CLEARANCE + arm.pad_half_height()
    # (name, grip-point target, tool rotation, gripper 1 open .. 0 closed, most steps, what ends the stage)
    # "reached": the grip point is at the target. "still": the fingers have stopped moving (they
    # start slowly, so a fixed count lifts before they have closed). "count": run every step.
    stages = [
        ("approach", at(pinch_xy, HOVER_Z), rotation, 1.0, 160, "reached"),
        ("descend", at(pinch_xy, grasp_z), rotation, 1.0, 90, "reached"),
        ("close", at(pinch_xy, grasp_z), rotation, 0.0, 120, "still"),
        ("lift", at(pinch_xy, HOVER_Z), rotation, 0.0, 70, "reached"),
    ]
    state = run_stages(args.port, episode["episode_id"], arm, stages, state, out)
    if (state["last"] or {}).get("done"):
        raise StageFailed("the engine ended the episode during the pick: " + json.dumps(state["last"]))
    arm.set_joints(np.asarray(state["joints"], float))
    state.update({
        "episode_id": episode["episode_id"], "decision_sha256": decision_hash,
        "pinch_xy": pinch_xy.tolist(), "grasp_rotation": rotation.tolist(),
        "axis_deg": round(float(np.degrees(np.arctan2(*(b - a)[::-1]))), 1),
        "holding": bool(0.08 < state["opening"] < 0.95),
        # where the nominal calibration says the grip point now is in the frame; the model marks where it really is
        "grip_point_expected_pixel": [round(float(v), 1) for v in arm.world_to_pixel(arm.grip_point(state["opening"]))],
    })
    (out / "state.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    save_grid(out / f"after-lift-{CAMERA}.jpg", out / f"lift-grid.png")
    print(f"holding a part: {state['holding']} (opening {state['opening']:.2f})")
    print(f"look at {out / 'lift-grid.png'}: mark the middle of the part between the two fingers, then run place --fingers U V")


def place(args: argparse.Namespace) -> None:
    """Carry the part to the place pixel, corrected by the calibration look, and let go."""
    out = Path(args.out)
    episode = json.loads((out / "episode.json").read_text(encoding="utf-8"))
    decision, decision_hash = read_decision(out / "decision.json")
    state = json.loads((out / "state.json").read_text(encoding="utf-8"))
    if state.get("episode_id") != episode["episode_id"] or state.get("decision_sha256") != decision_hash:
        raise ValueError("state.json is not from a pick of this episode with this decision.json: run `pick` again")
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
    rotation = tool_rotation(d - c, np.asarray(state["grasp_rotation"]))
    stages = [
        ("carry", at(place_xy, HOVER_Z), rotation, 0.0, 170, "reached"),
        ("lower", at(place_xy, RELEASE_Z), rotation, 0.0, 80, "reached"),
        ("release", at(place_xy, RELEASE_Z), rotation, RELEASE_OPENING, 120, "still"),
        ("retreat", at(place_xy, HOVER_Z), rotation, RELEASE_OPENING, 60, "reached"),
        ("wait", at(place_xy, HOVER_Z), rotation, 1.0, 80, "count"),
    ]
    state = run_stages(args.port, episode["episode_id"], arm, stages, state, out)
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
