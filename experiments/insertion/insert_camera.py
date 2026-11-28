"""Camera-only bolt insertion benchmark against the public HTTP engine."""

from __future__ import annotations

import argparse
import base64
import json
import math
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from insert import UP, InsertionArm, MotionEpisode, MotionFailure, StageFailed, fx, mujoco, orientation, tb, tool_rotation
from bolt_silhouette import WristBolts, fit_held
from camera_geometry import Calibrator
from pixel_pick import bp, holding, rotation_about

BORES = {seat.intended_part.lower(): seat for seat in fx.SEATS.values()
         if seat.kind == "hole_vertical"}


@dataclass(frozen=True)
class Recipe:
    grasp_offset: float
    pad_z: float
    release_depth: float
    insert_tolerance: float
    release_opening: float


RECIPES = {
    "bolt_m16x50": Recipe(.014, .037, .010, .0015, .55),
    "bolt_m24x70": Recipe(.021, .040, .018, .0025, .65),
    "bolt_m30x100": Recipe(.030, .043, .020, .0025, .72),
}


def endpoints(keypoints, part):
    return tuple(keypoints[f"{part}.{point}"] for point in ("head", "tip"))


def resolved(pair, threshold=.3):
    return all(kp["score"] >= threshold and np.isfinite(kp["uv"]).all() for kp in pair)


def select_bolt(instruction, keypoints, calibration):
    """Resolve a named bolt or a relative size from the instruction and visible channels."""
    text = instruction.lower().replace("×", "x")
    names = re.findall(r"\b(m\d+(?:\s*x\s*\d+)?)\s+bolt\b|\bbolt\s+(m\d+(?:\s*x\s*\d+)?)\b", text)
    sizes = {re.sub(r"\s+", "", first or second) for first, second in names}
    if len(sizes) == 1:
        size, = sizes
        candidates = [name for name in RECIPES if size in (name.removeprefix("bolt_"), name[5:].split("x")[0])]
        if len(candidates) != 1:
            raise ValueError(f"{size.upper()} has no matching bolt drawing")
        return candidates[0]
    if sizes:
        raise ValueError("instruction names multiple bolt sizes")
    visible = [name for name in RECIPES if resolved(endpoints(keypoints, name))]
    if re.search(r"\b(smaller|smallest|shorter|shortest)( of (the )?two)? bolts?\b", text):
        if len(visible) >= 2:
            return min(visible, key=lambda name: tb.KIT[name].diameter)
        smallest = min(RECIPES, key=lambda name: tb.KIT[name].diameter)
        if smallest in visible:
            return smallest
        raise ValueError("the smaller bolt could not be identified")
    if re.search(r"\b(larger|largest|longer|longest)( of (the )?two)? bolts?\b", text):
        if len(visible) >= 2:
            return max(visible, key=lambda name: tb.KIT[name].diameter)
        largest = max(RECIPES, key=lambda name: tb.KIT[name].diameter)
        if largest in visible:
            return largest
        raise ValueError("the larger bolt could not be identified")
    if len(visible) >= 2 and re.search(r"\bbolt near(?:er|est| to) (?:to )?the tray\b", text):
        tray = fx.seats_for(fx.FIXTURE_SPEC, calibration.fixture)["tray"]
        return min(visible, key=lambda name: np.linalg.norm(
            calibration.camera.at_height(endpoints(keypoints, name)[0]["uv"], .02)[:2] - tray.xy
        ))
    if len(visible) == 1 and "insert" in text:
        return visible[0]
    raise ValueError(f"cannot select a bolt from instruction {instruction!r}")


class Keypoints:
    """Keep the model loaded while the engine Python handles IK and scoring."""

    def __init__(self, python, weights):
        if python:
            command = [python]
        else:
            command = ["uv", "run", "--quiet", "--no-project", "--python", "3.12"]
            for package in ("torch", "torchvision", "safetensors", "pillow", "numpy"):
                command.extend(("--with", package))
            command.append("python")
        self.process = subprocess.Popen(
            [*command, str(Path(__file__).with_name("camera_keypoints.py")), str(weights)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        )

    def __call__(self, frame):
        try:
            self.process.stdin.write(frame + "\n")
            self.process.stdin.flush()
        except BrokenPipeError as exc:
            raise RuntimeError("keypoint worker exited before inference") from exc
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("keypoint worker returned no result")
        return json.loads(line)

    def close(self):
        self.process.stdin.close()
        self.process.stdout.close()
        self.process.wait()


class Measurements:
    """Read replay state for the benchmark. The controller receives no results from here."""

    def __init__(self, task_id, task_dir):
        task = tb.TASKS.get(task_id)
        if task is None:
            if task_dir is None:
                raise ValueError(f"pass --task-dir to score the local task {task_id!r}")
            task = tb.load_task_file(task_dir / f"{task_id}.json", default_visibility="public")
        self.env = tb.TabletopEnv(task)
        self.goal_spec, = (goal for goal in task.goals if task.part(goal.part).part.shape == "bolt"
                           and goal.seat and task.seats[goal.seat].kind == "hole_vertical")
        self.part = task.part(self.goal_spec.part)
        self.decoys = {decoy.part for decoy in task.decoys}
        self.reset()

    def reset(self):
        self.decoy_contact = False
        self.start_kind = None
        self.grasp_mm = self.bore_mm = None
        self.release_offset_mm = self.release_depth_mm = self.release_tilt_deg = None
        self.held_tip_before_mm = self.held_tip_after_mm = None
        self.bodies = None

    def read(self, response):
        env = self.env
        self.bodies = response.get("render_pose", {}).get("bodies")
        state = np.asarray(response["simulator_state"]["state"])  # measurement only
        mujoco.mj_setState(env.model, env.data, state, mujoco.mjtState.mjSTATE_INTEGRATION)
        mujoco.mj_forward(env.model, env.data)
        self.decoy_contact |= bool(self.decoys & env._contact_parts())

    def scene(self):
        env = self.env
        if self.bodies is not None:
            fixture = np.asarray(self.bodies["fixture"])
            pos, quat = fixture[:3], fixture[3:]
            body = np.asarray(self.bodies[self.part.body])
            centre, axis = body[:3], orientation(body[3:])[:, 0]
            part = self.part.part
            bolt = {"head": centre + part.head_local_x * axis, "tip": centre + part.tip_x * axis,
                    "under_head": centre + part.under_head_x * axis, "axis": axis}
        else:
            pos = env.data.mocap_pos[env.fixture_mocap]
            quat = env.data.mocap_quat[env.fixture_mocap]
            bolt = env.bolt_points(self.part.name)
        yaw = 2 * math.atan2(quat[3], quat[0])
        seats = fx.seats_for(fx.FIXTURE_SPEC, fx.FixturePose(*pos[:2], yaw))
        return seats, bolt

    def start(self, response, grasp=None, bore=None):
        self.read(response)
        seats, bolt = self.scene()
        axis = -bolt["axis"]
        if self.start_kind is None:
            if abs(axis[2]) <= math.sin(tb._FLAT_TILT):
                self.start_kind = bp.LYING
            else:
                self.start_kind = bp.LEANING if abs(axis[2]) < .98 else bp.STANDING
        if grasp is not None:
            offset = RECIPES[self.part.part.part_id].grasp_offset
            self.grasp_mm = round(1000 * np.linalg.norm(grasp - bolt["under_head"] - offset * axis), 2)
        if bore is not None:
            seat = seats[self.goal_spec.seat]
            self.bore_mm = round(1000 * np.linalg.norm(bore - [*seat.xy, seat.top_z]), 2)

    def release(self):
        seats, bolt = self.scene()
        seat = seats[self.goal_spec.seat]
        tip = bolt["tip"]
        self.release_offset_mm = round(1000 * np.linalg.norm(tip[:2] - seat.xy), 2)
        self.release_depth_mm = round(1000 * (seat.top_z - tip[2]), 2)
        self.release_tilt_deg = round(math.degrees(math.acos(np.clip(bolt["axis"][2], -1., 1.))), 2)

    def held_tip(self, grip, rotation, before, after):
        _, bolt = self.scene()
        actual = rotation.T @ (bolt["tip"] - grip)
        self.held_tip_before_mm = round(1000 * np.linalg.norm(before - actual), 2)
        self.held_tip_after_mm = round(1000 * np.linalg.norm(after - actual), 2)

    def result(self, response):
        self.read(response)
        self.env.seats, _ = self.scene()
        goal = next(state for state in self.env.evaluate().goals if state.goal == self.goal_spec)
        measures = self.env.goal_measures(goal.goal)  # measurement only
        return {
            "bolt_goal": goal.met, "start_kind": self.start_kind, "decoy_contact": self.decoy_contact,
            "grasp_error_mm": self.grasp_mm, "bore_error_mm": self.bore_mm,
            "release_tip_offset_mm": self.release_offset_mm, "release_depth_mm": self.release_depth_mm,
            "release_tilt_deg": self.release_tilt_deg,
            "held_tip_before_mm": self.held_tip_before_mm, "held_tip_after_mm": self.held_tip_after_mm,
            "measures": None if measures is None else {
                m.label: [round(m.err, 5), round(m.tol, 5)] for m in measures
            },
        }


class CameraEpisode(MotionEpisode):
    def __init__(self, args, task, seed, arm, calibrator, predict, measurements):
        super().__init__(args.port, seed, args.verbose, arm, task=task, max_steps=None,
                         render_pose=measurements is not None)
        self.predict, self.calibrator = predict, calibrator
        self.measurements = measurements
        self.seed = seed
        self.task_id = task
        self.capture = args.capture
        self.calibration = self.pose = None
        self.initial_pose = None
        self.pose_source = None
        self.held_fit = None
        self.local_tip = self.local_axis = None
        if measurements is not None:
            measurements.reset()
            measurements.start(self.response)

    def inspect_step(self):
        if self.measurements is not None:
            self.measurements.read(self.response)

    def report(self, **extra):
        super().report(**extra)
        if self.capture is None:
            return
        names = {"tip over", "return to view", "approach", "descend", "grasp", "lift", "turn", "held pose",
                 "line up", "approach bore", "insert", "release", "settle"}
        if self.stage in names:
            prefix = self.capture / f"{self.task_id}-{self.seed}-{self.stage.replace(' ', '_')}"
            for camera in ("right", "wrist"):
                prefix.with_name(f"{prefix.name}-{camera}.jpg").write_bytes(self.image(camera))
            self.arm.set_joints(self.q)
            rotation, grip = self.arm.rotation(), self.arm.grip_point(self.opening)
            body = None
            if self.measurements is not None:
                _, truth = self.measurements.scene()
                body = {key: (rotation.T @ (truth[key] - grip)).tolist() for key in ("head", "tip")}
                body["axis"] = (rotation.T @ truth["axis"]).tolist()
            prefix.with_suffix(".json").write_text(json.dumps({
                "truth_tool": body, "joints": self.q.tolist(), "opening": self.opening,
                "grip": grip.tolist(), "rotation": rotation.tolist(), "step": self.step,
                "estimated_tip_tool": None if self.local_tip is None else self.local_tip.tolist(),
                "estimated_axis_tool": None if self.local_axis is None else self.local_axis.tolist(),
            }))

    def image(self, camera):
        return base64.b64decode(self.response["observation"]["images"][camera])

    def perceive(self):
        observation = self.response["observation"]
        keypoints = self.predict(observation["images"]["right"])
        wrist = self.calibrator.wrist(self.q)
        wrist_image = self.image("wrist")
        self.calibration = self.calibrator.fit(wrist, wrist_image, self.image("right"), keypoints)
        self.part_key = select_bolt(observation["instruction"], keypoints, self.calibration)
        part = tb.KIT[self.part_key]
        self.drawing = bp.BoltDrawing(part.length, part.head_height, part.across_flats, part.diameter)
        self.recipe = RECIPES[self.part_key]
        bore = BORES[self.part_key.removeprefix("bolt_")]
        self.turn_depth = min(self.recipe.release_depth, .008)
        fixture = self.calibration.fixture
        seat = fx.seats_for(fx.FIXTURE_SPEC, fixture)[bore.seat_id]
        self.hole = np.r_[seat.xy, seat.top_z]
        if self.measurements is not None:
            self.measurements.start(self.response, bore=self.hole)

        point, inward, _ = fx.lean_face(fx.FIXTURE_SPEC, fixture)
        face = bp.LeanFace(tuple(point), tuple(inward))
        head, tip = endpoints(keypoints, self.part_key)
        camera = self.calibration.camera
        drawing = self.drawing
        pose = None
        if resolved((head, tip)):
            try:
                pose = bp.reconstruct(camera, head["uv"], tip["uv"], drawing, lean_face=face)
            except ValueError:
                pass
        if pose is None:
            others = [np.array([kp["uv"] for kp in pair]) for key in RECIPES if tb.KIT[key].diameter > part.diameter
                      and resolved(pair := endpoints(keypoints, key), .65)]
            pose, _ = WristBolts(wrist_image, wrist, fixture).fit(
                part, drawing, camera, self.image("right"), (head, tip), others
            )
            self.pose_source = "wrist"
        else:
            self.pose_source = "right"
        if (pose.pose == bp.STANDING and bp.LYING in pose.alternatives
                and re.search(r"\b(smaller|shorter)( of the two)? bolts?\b", observation["instruction"].lower())):
            # The public smaller-bolt prompt has no standing starts.
            head_z, tip_z = drawing.lying_heights
            pose = bp.BoltPose(bp.LYING, camera.at_height(head["uv"], head_z),
                               camera.at_height(tip["uv"], tip_z),
                               drawing.lying_tilt, pose.fits[bp.LYING], pose.fits)
        if pose.pose == bp.LEANING and drawing.length <= .05:
            self.turn_depth = .004
        grasp = pose.along(.5 * drawing.head_height + self.recipe.grasp_offset)
        if self.measurements is not None:
            self.measurements.start(self.response, grasp, self.hole)
        return pose, grasp

    def grasp_plan(self, grasp):
        arm, pose = self.arm, self.pose
        joints = self.q
        arm.set_joints(joints)
        current = arm.rotation().copy()
        point = grasp.copy()
        axis = pose.axis[:2] / np.linalg.norm(pose.axis[:2])
        if pose.pose == bp.LEANING:
            # The short shank needs more length below the jaws for the final approach.
            fraction = .32 if self.drawing.length <= .05 else .50
            point = pose.along(fraction * self.drawing.head_to_tip)
            point[:2] -= .010 * axis
        else:
            point[2] = self.recipe.pad_z
        down = tool_rotation(axis, current)
        rotations = [down, down @ np.diag([-1., -1., 1.])]
        if pose.pose == bp.LEANING:
            tilt = math.radians(55.)
            rotations = [rotation_about(base[:, 1], math.copysign(tilt, base[:2, 0] @ axis)) @ base
                         for base in rotations]
        for rotation in rotations:
            target = point.copy()
            if pose.pose == bp.LEANING:
                face, inward, _ = fx.lean_face(fx.FIXTURE_SPEC, self.calibration.fixture)
                half_pad = arm.model.geom_size[arm.pads[0]][[0, 2, 1]]
                minimum_z = np.abs(rotation[2]) @ half_pad + .004
                target[2] = max(target[2], minimum_z)
                extent = abs(inward @ rotation[:2]) @ half_pad
                gap = (face - target[:2]) @ inward
                target[:2] -= max(0., extent + .006 - gap) * inward
            hover = target.copy()
            hover[2] = max(target[2] + .10, float(pose.tip[2]) + .075)
            if pose.pose != bp.LYING:
                hover[:2] -= .055 * rotation[:2, 2]
            above = arm.solve(joints, self.opening, hover, rotation)
            if above is None:
                continue
            end = arm.solve(above, self.opening, target, rotation)
            if end is not None and arm.wrist_clear() and arm.table_clearance(end) >= .003:
                if pose.pose == bp.LYING or all(
                    arm.safe(q) and arm.wrist_clear() and arm.table_clearance(q) >= .012
                    and arm.grip_point(self.opening)[2] >= .125
                    for q in np.linspace(joints, above, 20)
                ):
                    return target, hover, rotation, above
        raise MotionFailure("no safe grasp approach")

    def tip_over(self):
        """Tip a head-down bolt onto the tabletop with the closed fingertips, then take a fresh view."""
        arm = self.arm
        arm.set_joints(self.q)
        head = np.asarray(self.pose.head)
        heading = arm.rotation().copy()
        pad_size = arm.model.geom_size[arm.pads[0]]
        radius = .5 * self.drawing.diameter
        fixture = self.calibration.fixture
        for direction in np.array([[-1., 0., 0.], [1., 0., 0.], [0., -1., 0.], [0., 1., 0.]]):
            fall = head + self.drawing.head_to_tip * direction
            if not (tb.SPAWN_X[0] + radius < fall[0] < tb.SPAWN_X[1] - radius
                    and tb.SPAWN_Y[0] + radius < fall[1] < tb.SPAWN_Y[1] - radius):
                continue
            if any(fixture.distance(p) < radius + .006 for p in np.linspace(head, fall, 7)):
                continue
            rotation = tool_rotation(direction[:2], heading)
            point = head - (radius + pad_size[0] + .012) * direction
            point[2] = head[2] + .60 * self.drawing.head_to_tip + pad_size[1]
            hover = point + .11 * UP
            end = point + (radius + pad_size[0] + .042) * direction
            if arm.solve(self.q, self.opening, hover, rotation) is not None:
                break
        else:
            raise MotionFailure("no clear direction to tip the standing bolt")
        self.move("approach standing", hover, rotation, 1., tol=.0035, limit=145)
        self.wait("close pusher", 0., 18, hover, rotation)
        self.move("lower pusher", point, rotation, 0., speed=.12, tol=.002)
        self.move("tip over", end, rotation, 0., speed=.08, tol=.003, limit=75)
        self.move("raise pusher", end + .23 * UP, rotation, 0., speed=.20, tol=.003)
        self.move_joints("return to view", np.asarray(tb.HOME_Q), 1.)

    def bolt(self):
        """Predict held tip and axis from the grasp transform and current proprioception."""
        self.arm.set_joints(self.q)
        rotation = self.arm.rotation()
        tip = self.arm.grip_point(self.opening) + rotation @ self.local_tip
        axis = rotation @ self.local_axis
        return tip, tip + self.drawing.head_to_tip * axis, axis

    def align_held_bolt(self, rotation):
        arm = self.arm
        wrist = self.calibrator.wrist(self.q)
        grip, actual_rotation = arm.grip_point(self.opening), arm.rotation().copy()
        views = [(wrist, self.image("wrist"), 29), (self.calibration.camera, self.image("right"), 13)]
        pad_size = arm.model.geom_size[arm.pads[0]][[0, 2, 1]]
        prior = self.local_tip
        # Closing the linkage advances the pad centre farther than the shaft settles.
        self.local_tip = prior - np.array([0., 0., .25 * self.drawing.diameter])
        result = fit_held(views, self.drawing, grip, actual_rotation,
                          arm.pad_outside(self.opening) - pad_size[1], pad_size,
                          self.local_tip, self.local_axis)
        if result is not None:
            self.local_tip, self.local_axis, before, after = result
            self.held_fit = [round(float(before), 3), round(float(after), 3)]
        if self.measurements is not None:
            self.measurements.held_tip(grip, actual_rotation, prior, self.local_tip)
        self.report(wrist_fit=self.held_fit)
        axis = rotation @ self.local_axis
        cross = np.cross(axis, UP)
        sine = np.linalg.norm(cross)
        if sine < 1e-6:
            return rotation
        return rotation_about(cross / sine, math.atan2(sine, axis[2])) @ rotation

    def lower_into_bore(self, rotation, depth):
        centre = self.hole - rotation @ self.local_tip
        self.move("line up", centre + .030 * UP, rotation, 0., speed=.20, tol=.0015)
        fore_aft = np.r_[rotation[:2, 2], 0.]
        fore_aft /= np.linalg.norm(fore_aft)
        for attempt, offset in enumerate((0., .003, -.003)):
            target = centre + offset * fore_aft
            self.move("approach bore", target + .004 * UP, rotation, 0., speed=.10, tol=.0008)
            try:
                self.move("insert", target - depth * UP, rotation, 0., speed=.08,
                          tol=self.recipe.insert_tolerance, limit=44)
                return
            except MotionFailure:
                if attempt == 2 or self.response["done"] or self.safety_abort is not None:
                    raise
                self.move("clear bore", target + .015 * UP, rotation, 0., speed=.10)

    def run(self):
        self.stage = "perception"
        try:
            self.pose, grasp = self.perceive()
            self.initial_pose = self.pose.pose
            if self.pose.pose == bp.STANDING:
                self.tip_over()
                self.stage = "reacquire"
                self.pose, grasp = self.perceive()
                if self.pose.pose == bp.STANDING:
                    raise MotionFailure("bolt was still standing after tipping")
        except ValueError as exc:
            raise MotionFailure(str(exc)) from exc
        arm = self.arm
        self.stage = "plan grasp"
        point, hover, rotation, approach = self.grasp_plan(grasp)
        lift = point.copy()
        if self.pose.pose == bp.LYING:
            self.move("approach", hover, rotation, 1., tol=.0035, limit=145)
        else:
            self.move_joints("approach", approach, 1.)
            self.lift_height = .27
        lift[2] = self.lift_height
        self.move("descend", point, rotation, 1., speed=.20, tol=.001)
        self.wait("grasp", 0., 25, point, rotation)
        arm.set_joints(self.q)
        actual_rotation = arm.rotation()
        grip = arm.grip_point(self.opening)
        tip = grasp + (self.drawing.length - self.recipe.grasp_offset) * self.pose.axis
        self.local_tip = actual_rotation.T @ (tip - grip)
        self.local_axis = actual_rotation.T @ -self.pose.axis
        self.move("lift", lift, rotation, 0.)
        if not holding(self.opening):
            raise MotionFailure(f"gripper opening {self.opening:.3f} after lift")
        rot1 = self.transfer(rotation)
        if not holding(self.opening):
            raise MotionFailure(f"gripper opening {self.opening:.3f} after turn")
        self.stage = "held pose"
        rot1 = self.align_held_bolt(rot1)

        # Release into the lead-in so the bore can guide the bolt as it drops.
        pad_size = arm.model.geom_size[arm.pads[0]][[0, 2, 1]]
        pad_extent = np.abs(rot1[2]) @ pad_size
        pad_extent += abs(rot1[2, 1]) * arm.pad_outside(self.recipe.release_opening)
        clearance = -(rot1 @ self.local_tip)[2] - pad_extent - .005
        depth = min(self.recipe.release_depth, clearance)
        if self.held_fit is None:
            depth = min(depth, .010)
        if depth < .003:
            raise MotionFailure("grasp leaves insufficient clearance to release into the bore")
        self.lower_into_bore(rot1, depth)
        if self.measurements is not None:
            self.measurements.release()
        release = self.recipe.release_opening
        arm.set_joints(self.q)
        release_point = arm.grip_point(self.opening)
        self.wait("release", release, 24, release_point, rot1)
        self.stage = "clear fingers"
        for back in (.040, .025, .012, 0.):
            clearance = .012 + .5 * (.040 - back)
            clear = release_point - back * rot1[:, 2] + clearance * UP
            if arm.solve(self.q, self.opening, clear, rot1) is not None:
                self.move("clear fingers", clear, rot1, release, speed=.12, tol=.003)
                break
        else:
            raise MotionFailure("no safe retreat from the bore")
        arm.set_joints(self.q)
        retreat = arm.grip_point(self.opening) + .095 * UP
        self.move("retreat", retreat, rot1, release, speed=.18)
        self.wait("settle", release, 12)
        return "finished"


def benchmark(args, task, arm, calibrator, predict):
    measurement = Measurements(task, args.task_dir) if task in tb.TASKS or args.task_dir else None
    for seed in args.seeds:
        episode = CameraEpisode(args, task, seed, arm, calibrator, predict, measurement)
        error = failure = None
        try:
            status = episode.run()
        except (MotionFailure, StageFailed) as exc:
            if episode.response.get("success"):
                status = "finished"
            else:
                status, error, failure = "failed", str(exc), episode.stage
        metrics = measurement.result(episode.response) if measurement is not None else {"bolt_goal": None}
        if metrics["bolt_goal"] is False and status == "finished":
            failure = "seating"
        print(json.dumps({
            "task": task, "seed": seed, "steps": episode.step, "skipped": status == "skipped",
            "perceived_start": episode.initial_pose,
            "pickup_pose": None if episode.pose is None else episode.pose.pose,
            "pose_source": episode.pose_source,
            "held_fit": episode.held_fit,
            "failure_stage": failure, "error": error, "protective_stop": episode.stop,
            "safety_abort": episode.safety_abort,
            "safety_peaks": episode.response.get("info", {}).get("safety_peaks"),
            "command_peak_mps": round(episode.peak_command, 4),
            "sampled_flange_peak_mps": round(episode.peak_measured, 4),
            "used_high_transfer": episode.used_high_transfer,
            "wrist_fit_px": None if episode.calibration is None else round(episode.calibration.wrist_residual_px, 2),
            "right_seat_fit_px": None if episode.calibration is None else round(episode.calibration.right_keypoint_residual_px, 2),
            "success": episode.response.get("success", False),
            "doneness": episode.response.get("doneness"), **metrics,
        }), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8095, type=int)
    parser.add_argument("--task", nargs="+", required=True, help="HTTP engine task IDs to benchmark")
    parser.add_argument("--task-dir", type=Path, help="local task JSON directory for measurement")
    parser.add_argument("--seeds", nargs="+", type=int, default=list(range(20)))
    parser.add_argument("--weights", type=Path, default=Path(__file__).resolve().parents[2] / "weights/keypoints.safetensors")
    parser.add_argument("--keypoint-python", help="Python with the keypoint model dependencies already installed")
    parser.add_argument("--capture", type=Path, help="save selected HTTP frames and measurement diagnostics")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    if args.capture:
        args.capture.mkdir(parents=True, exist_ok=True)
    arm = InsertionArm()
    calibrator = Calibrator(arm)
    predict = Keypoints(args.keypoint_python, args.weights)
    try:
        for task in args.task:
            benchmark(args, task, arm, calibrator, predict)
    finally:
        predict.close()


if __name__ == "__main__":
    main()
