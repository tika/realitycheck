"""Camera-only M16 bolt insertion benchmark against the public HTTP engine."""

from __future__ import annotations

import argparse
import base64
import json
import math
import subprocess
from pathlib import Path

import numpy as np

from insert import (
    BOLT, GRASP_OFFSET, LIFT_Z, PAD_Z, RELEASE_OPENING, SEAT, TASK, UP,
    InsertionArm, MotionEpisode, MotionFailure, StageFailed, fx, mujoco, tb, tool_rotation,
)
from camera_geometry import Calibrator
from pixel_pick import bp, holding

DRAWING = bp.DRAWINGS["bolt_m16x50"]
RELEASE_DEPTH = .006
INSERT_TOLERANCE = .0015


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

    def __init__(self):
        self.env = tb.TabletopEnv(TASK)
        self.reset()

    def reset(self):
        self.decoy_contact = False
        self.start_kind = None
        self.grasp_mm = self.bore_mm = None
        self.release_offset_mm = self.release_depth_mm = self.release_tilt_deg = None

    def read(self, response):
        env = self.env
        state = np.asarray(response["simulator_state"]["state"])  # measurement only
        mujoco.mj_setState(env.model, env.data, state, mujoco.mjtState.mjSTATE_INTEGRATION)
        mujoco.mj_forward(env.model, env.data)
        self.decoy_contact |= "large_bolt" in env._contact_parts()  # measurement only

    def scene(self):
        env = self.env
        pos = env.data.mocap_pos[env.fixture_mocap]  # measurement only
        quat = env.data.mocap_quat[env.fixture_mocap]  # measurement only
        yaw = 2 * math.atan2(quat[3], quat[0])
        seats = fx.seats_for(fx.FIXTURE_SPEC, fx.FixturePose(*pos[:2], yaw))
        return seats, env.bolt_points(BOLT)  # measurement only

    def start(self, response, grasp=None, bore=None):
        self.read(response)
        seats, bolt = self.scene()
        axis = -bolt["axis"]
        if abs(axis[2]) <= math.sin(tb._FLAT_TILT):
            self.start_kind = bp.LYING
        else:
            self.start_kind = bp.LEANING if abs(axis[2]) < .98 else bp.STANDING
        if grasp is not None:
            self.grasp_mm = round(1000 * np.linalg.norm(grasp - bolt["under_head"] - GRASP_OFFSET * axis), 2)
        if bore is not None:
            seat = seats[SEAT]
            self.bore_mm = round(1000 * np.linalg.norm(bore - [*seat.xy, seat.top_z]), 2)

    def release(self):
        seats, bolt = self.scene()
        seat = seats[SEAT]
        tip = bolt["tip"]
        self.release_offset_mm = round(1000 * np.linalg.norm(tip[:2] - seat.xy), 2)
        self.release_depth_mm = round(1000 * (seat.top_z - tip[2]), 2)
        self.release_tilt_deg = round(math.degrees(math.acos(np.clip(bolt["axis"][2], -1., 1.))), 2)

    def result(self, response):
        self.read(response)
        self.env.seats, _ = self.scene()
        goal = self.env.evaluate().goals[0]  # measurement only
        measures = self.env.goal_measures(goal.goal)  # measurement only
        return {
            "bolt_goal": goal.met, "start_kind": self.start_kind, "decoy_contact": self.decoy_contact,
            "grasp_error_mm": self.grasp_mm, "bore_error_mm": self.bore_mm,
            "release_tip_offset_mm": self.release_offset_mm, "release_depth_mm": self.release_depth_mm,
            "release_tilt_deg": self.release_tilt_deg,
            "measures": None if measures is None else {
                m.label: [round(m.err, 5), round(m.tol, 5)] for m in measures
            },
        }


class CameraEpisode(MotionEpisode):
    def __init__(self, args, seed, arm, calibrator, predict, measurements):
        super().__init__(args.port, seed, args.verbose, arm)
        self.predict, self.calibrator = predict, calibrator
        self.measurements = measurements
        self.seed = seed
        self.capture = args.capture
        self.calibration = self.pose = None
        self.local_tip = self.local_axis = None
        self.measurements.reset()
        self.measurements.start(self.response)

    def inspect_step(self):
        self.measurements.read(self.response)

    def report(self, **extra):
        super().report(**extra)
        if self.capture is None:
            return
        names = {"grasp", "lift", "turn", "line up", "approach bore", "insert", "release", "settle"}
        if self.stage in names:
            prefix = self.capture / f"{self.seed}-{self.stage.replace(' ', '_')}"
            for camera in ("right", "wrist"):
                prefix.with_name(f"{prefix.name}-{camera}.jpg").write_bytes(self.image(camera))
            self.arm.set_joints(self.q)
            _, truth = self.measurements.scene()  # measurement only
            rotation, grip = self.arm.rotation(), self.arm.grip_point(self.opening)
            body = {key: (rotation.T @ (value - grip)).tolist()
                    for key, value in truth.items() if key in {"tip", "head"}}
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
        keypoints = self.predict(self.response["observation"]["images"]["right"])
        self.calibration = self.calibrator.fit(
            self.calibrator.wrist(self.q), self.image("wrist"), self.image("right"), keypoints
        )
        fixture = self.calibration.fixture
        seat = fx.seats_for(fx.FIXTURE_SPEC, fixture)[SEAT]
        self.hole = np.r_[seat.xy, seat.top_z]
        self.measurements.start(self.response, bore=self.hole)

        point, inward, _ = fx.lean_face(fx.FIXTURE_SPEC, fixture)
        face = bp.LeanFace(tuple(point), tuple(inward))
        head, tip = (keypoints[f"bolt_m16x50.{name}"] for name in ("head", "tip"))
        if min(head["score"], tip["score"]) < .3:
            raise ValueError("M16 bolt endpoints have low confidence")
        camera = self.calibration.camera
        pose = bp.reconstruct(camera, head["uv"], tip["uv"], DRAWING, lean_face=face)
        if pose.pose == bp.STANDING and bp.LYING in pose.alternatives:
            # The public task uses lying or leaning starts. A nearby standing solution
            # can arise when the lying shank is foreshortened in the side view.
            head_z, tip_z = DRAWING.lying_heights
            pose = bp.BoltPose(bp.LYING, camera.at_height(head["uv"], head_z),
                               camera.at_height(tip["uv"], tip_z),
                               DRAWING.lying_tilt, pose.fits[bp.LYING], pose.fits)
        grasp = pose.along(.5 * DRAWING.head_height + GRASP_OFFSET)
        self.measurements.start(self.response, grasp, self.hole)
        return pose, grasp

    def bolt(self):
        """Predict held tip and axis from the grasp transform and current proprioception."""
        self.arm.set_joints(self.q)
        rotation = self.arm.rotation()
        tip = self.arm.grip_point(self.opening) + rotation @ self.local_tip
        axis = rotation @ self.local_axis
        return tip, tip + DRAWING.length * axis, axis

    def run(self):
        self.stage = "perception"
        try:
            self.pose, grasp = self.perceive()
        except ValueError as exc:
            raise MotionFailure(str(exc)) from exc
        if self.pose.pose != bp.LYING:
            return "skipped"

        arm = self.arm
        arm.set_joints(self.q)
        rotation = tool_rotation(self.pose.axis[:2], arm.rotation())
        point = grasp.copy()
        point[2] = PAD_Z
        hover = point + .10 * UP
        lift = point.copy()
        lift[2] = LIFT_Z
        self.move("approach", hover, rotation, 1.)
        self.move("descend", point, rotation, 1., speed=.20, tol=.001)
        self.wait("grasp", 0., 25, point, rotation)
        arm.set_joints(self.q)
        actual_rotation = arm.rotation()
        grip = arm.grip_point(self.opening)
        tip = grasp + (DRAWING.length - GRASP_OFFSET) * self.pose.axis
        self.local_tip = actual_rotation.T @ (tip - grip)
        self.local_axis = actual_rotation.T @ -self.pose.axis
        self.move("lift", lift, rotation, 0.)
        if not holding(self.opening):
            raise MotionFailure(f"gripper opening {self.opening:.3f} after lift")
        rot1 = self.transfer(rotation)
        if not holding(self.opening):
            raise MotionFailure(f"gripper opening {self.opening:.3f} after turn")

        # Release into the lead-in so the bore can guide the bolt as it drops.
        for name, height, speed, tolerance in (
            ("line up", .030, .20, .0015), ("approach bore", .004, .10, .0008),
            ("insert", -RELEASE_DEPTH, .08, INSERT_TOLERANCE),
        ):
            tip, _, _ = self.bolt()
            point = arm.grip_point(self.opening) + self.hole + height * UP - tip
            self.move(name, point, rot1, 0., speed=speed, tol=tolerance, limit=90)
        self.measurements.release()
        self.wait("release", RELEASE_OPENING, 18)
        arm.set_joints(self.q)
        retreat = arm.grip_point(self.opening) + .095 * UP
        self.move("retreat", retreat, rot1, RELEASE_OPENING, speed=.18)
        self.wait("settle", RELEASE_OPENING, 12)
        return "finished"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8094, type=int)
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
    measurement = Measurements()
    predict = Keypoints(args.keypoint_python, args.weights)
    try:
        for seed in args.seeds:
            episode = CameraEpisode(args, seed, arm, calibrator, predict, measurement)
            error = failure = None
            try:
                status = episode.run()
            except (MotionFailure, StageFailed) as exc:
                status, error, failure = "failed", str(exc), episode.stage
            metrics = measurement.result(episode.response)
            if not metrics["bolt_goal"] and status == "finished":
                failure = "seating"
            print(json.dumps({
                "seed": seed, "steps": episode.step, "skipped": status == "skipped",
                "perceived_start": None if episode.pose is None else episode.pose.pose,
                "failure_stage": failure, "error": error, "protective_stop": episode.stop,
                "command_peak_mps": round(episode.peak_command, 4),
                "sampled_flange_peak_mps": round(episode.peak_measured, 4),
                "used_high_transfer": episode.used_high_transfer,
                "wrist_fit_px": None if episode.calibration is None else round(episode.calibration.wrist_residual_px, 2),
                "right_seat_fit_px": None if episode.calibration is None else round(episode.calibration.right_keypoint_residual_px, 2),
                "doneness": episode.response.get("doneness"), **metrics,
            }), flush=True)
    finally:
        predict.close()


if __name__ == "__main__":
    main()
