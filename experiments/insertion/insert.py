"""Pose-assisted M16 insertion against the public practice engine."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pixel_pick"))
from pixel_pick import Arm, StageFailed, fx, mujoco, post, tb, tool_rotation  # noqa: E402
from rc_engine.arm_limits import JOINT_RANGES, SafetyBox, box_margin, over_limit  # noqa: E402

TASK = "bolt_and_nut_to_fixture"
BOLT = "small_bolt"
SEAT = "bore_m16"
UP = np.array([0., 0., 1.])
CAP = 0.35
MAX_STEPS = 599
GRASP_OFFSET = 0.014  # toward the tip from the bearing face
PAD_Z = 0.037
LIFT_Z = 0.25
TIP_DEPTH = 0.016
RELEASE_OPENING = 0.35


class MotionFailure(RuntimeError):
    pass


def unit(v):
    return v / np.linalg.norm(v)


def orientation(quat):
    rotation = np.empty(9)
    mujoco.mju_quat2Mat(rotation, np.asarray(quat, dtype=float))
    return rotation.reshape(3, 3)


def frame(first, second):
    first = unit(first)
    second = unit(second - first * (first @ second))
    return np.column_stack((first, second, np.cross(first, second)))


class InsertionArm(Arm):
    def __init__(self):
        super().__init__()
        self.flange = self.model.body("tool0").id
        self.arm_geoms = set(np.flatnonzero(
            (self.model.geom_bodyid >= 3) & (self.model.geom_bodyid <= self.flange)
        ))
        self.box = SafetyBox(self.model)
        self.jacobian = np.zeros((3, self.model.nv))
        self.table_colliders = [
            geom for geom in range(self.model.ngeom)
            if 3 <= self.model.geom_bodyid[geom] <= self.flange and self.model.geom_contype[geom]
        ]

    def safe(self, joints):
        low, high = self.model.actuator_ctrlrange[:6].T
        if np.any((joints < low) | (joints > high)):
            return False
        if any(not lo + .01 <= joints[i] <= hi - .01 for i, (lo, hi) in JOINT_RANGES.values()):
            return False
        self.set_joints(joints)
        return box_margin(self.box.points(self.data)) >= .004

    def wrist_clear(self):
        """Check the twin's enabled contacts between arm links at its current pose."""
        return not any(
            int(c.geom1) in self.arm_geoms and int(c.geom2) in self.arm_geoms
            for c in self.data.contact
        )

    def table_clearance(self, joints):
        self.set_joints(joints)
        bottom = float("inf")
        for geom in self.table_colliders:
            vertical = self.data.geom_xmat[geom].reshape(3, 3)[2]
            size = self.model.geom_size[geom]
            kind = self.model.geom_type[geom]
            if kind == mujoco.mjtGeom.mjGEOM_CAPSULE:
                extent = size[0] + size[1] * abs(vertical[2])
            elif kind == mujoco.mjtGeom.mjGEOM_CYLINDER:
                extent = size[0] * np.linalg.norm(vertical[:2]) + size[1] * abs(vertical[2])
            else:
                extent = np.abs(vertical) @ size
            bottom = min(bottom, self.data.geom_xpos[geom, 2] - extent)
        return bottom

    def solve(self, seed, opening, point, rotation):
        joints = seed.copy()
        for _ in range(160):
            try:
                delta, distance, turn = self.step_towards(joints, opening, point, rotation)
            except StageFailed:
                return None
            if distance < .00015 and turn < .002:
                if self.safe(joints):
                    return joints
                break
            joints += delta
        return None


class MotionEpisode:
    """HTTP motion and proprioceptive IK shared by the two insertion experiments."""

    def __init__(self, port, seed, verbose, arm, *, task=TASK, max_steps=MAX_STEPS, render_pose=False):
        self.port, self.arm, self.verbose = port, arm, verbose
        self.stage = "reset"
        self.step_options = {"render_pose": True} if render_pose else {}
        self.response = post(port, "/reset", {
            "task_id": task, "seed": seed, "max_steps": max_steps, **self.step_options,
        })
        self.id = self.response["episode_id"]
        self.q_cmd = np.array(tb.HOME_Q)
        self.peak_command = 0.
        self.peak_measured = 0.
        self.used_high_transfer = False
        self.turn_depth = TIP_DEPTH
        self.lift_height = LIFT_Z
        self.safety_abort = None

    @property
    def step(self):
        return self.response["step"]

    @property
    def proprio(self):
        return self.response["observation"]["proprio"]

    @property
    def q(self):
        return np.array(self.proprio["joint_pos"])

    @property
    def opening(self):
        return self.proprio["gripper"]

    @property
    def stop(self):
        return self.response.get("info", {}).get("protective_stop")

    def command(self, desired, grip, speed=CAP):
        arm = self.arm
        measured = self.q
        arm.set_joints(measured)
        mujoco.mj_jacBody(arm.model, arm.data, arm.jacobian, None, arm.flange)
        jac = arm.jacobian[:, :6]
        # Cap the accumulated servo target's lag at the measured flange Jacobian.
        lag = desired - measured
        ratio = np.linalg.norm(jac @ lag) / (tb.CONTROL_DT * speed)
        desired = measured + lag / max(1., ratio)
        delta = np.clip(desired - self.q_cmd, -.04, .04)
        proposed = self.q_cmd + delta
        predicted = float(np.linalg.norm(jac @ (proposed - measured)) / tb.CONTROL_DT)
        if predicted > CAP + 1e-9:
            # Componentwise clipping can change direction. Recenter toward the measured arm.
            delta = np.clip(measured - self.q_cmd, -.04, .04)
            proposed = self.q_cmd + delta
            predicted = float(np.linalg.norm(jac @ (proposed - measured)) / tb.CONTROL_DT)
        if predicted > CAP + 1e-9 or not arm.safe(proposed):
            raise MotionFailure(f"unsafe proposed command, estimated flange speed {predicted:.3f} m/s")
        self.response = post(self.port, "/step", {
            "episode_id": self.id, "step": self.step,
            **self.step_options,
            "action": {"type": "joint_delta", "values": delta.tolist(), "gripper": grip},
        })
        self.q_cmd = proposed
        self.peak_command = max(self.peak_command, predicted)
        arm.set_joints(self.q)
        mujoco.mj_jacBody(arm.model, arm.data, arm.jacobian, None, arm.flange)
        velocity = np.asarray(self.proprio["joint_vel"])
        self.peak_measured = max(self.peak_measured, float(np.linalg.norm(arm.jacobian[:, :6] @ velocity)))
        exceeded = over_limit(self.response.get("info", {}).get("safety_peaks", {}))
        if exceeded and self.stop is None:
            name, value = exceeded
            self.safety_abort = {"limit": name, "value": value, "step": self.step}
            raise MotionFailure(f"engine telemetry exceeded {name}: {value:.1f}")
        if self.response["done"]:
            raise MotionFailure(f"engine ended episode (success={self.response['success']})")
        if any(self.response["info"]["speed_scaled"].values()):
            raise MotionFailure("engine scaled the joint delta")
        self.inspect_step()

    def inspect_step(self):
        """Optional step telemetry."""

    def report(self, **extra):
        if self.verbose:
            print(self.stage, self.step, f"grip={self.opening:.3f}", extra, flush=True)

    def move(self, name, point, rotation, grip, *, speed=CAP, tol=.002, limit=100):
        self.stage = name
        for _ in range(limit):
            joints = self.q
            delta, distance, turn = self.arm.step_towards(joints, self.opening, point, rotation)
            if distance < tol and turn < .015:
                self.report(distance=round(distance, 4))
                return
            self.command(joints + delta, grip, speed)
        self.report(distance=round(distance, 4), turn=round(turn, 4))
        raise MotionFailure(f"pose error {distance * 1000:.1f} mm, {math.degrees(turn):.1f} deg")

    def wait(self, name, grip, count, point=None, rotation=None):
        self.stage = name
        hold = self.q.copy()
        for _ in range(count):
            if point is not None:
                joints = self.q
                delta, _, _ = self.arm.step_towards(joints, self.opening, point, rotation)
                hold = joints + delta
            self.command(hold, grip, .18)
        self.report()

    def turn_plan(self):
        arm = self.arm
        joints = self.q
        arm.set_joints(joints)
        rotation = arm.rotation().copy()
        tip, _, axis = self.bolt()
        local_axis = rotation.T @ axis
        local_tip = rotation.T @ (tip - arm.grip_point(self.opening))
        start_frame = frame(local_axis, np.array([0., 1., 0.]))
        radial = unit(np.r_[self.hole[:2], 0.])
        trials = []
        for degrees in (0, 20, -20, 40, -40, 65, -65, 90, -90, 120, -120, 150, -150, 180):
            a = math.radians(degrees)
            heading = math.cos(a) * radial + math.sin(a) * np.cross(UP, radial)
            for sign in (1, -1):
                close = sign * np.cross(heading, UP)
                target_rot = frame(UP, close) @ start_frame.T
                final_tip = self.hole - self.turn_depth * UP
                final = final_tip - target_rot @ local_tip
                hover = final.copy()
                hover[2] = self.lift_height
                hover_q = arm.solve(joints, self.opening, hover, target_rot)
                if hover_q is None:
                    continue
                viable = True
                for q in np.linspace(joints, hover_q, 20):
                    if (not arm.safe(q) or not arm.wrist_clear() or arm.table_clearance(q) < .012
                            or arm.grip_point(self.opening)[2] < .19):
                        viable = False
                        break
                if not viable:
                    continue
                end_q = arm.solve(hover_q, self.opening, final, target_rot)
                if end_q is None or not arm.wrist_clear() or arm.table_clearance(end_q) < .008:
                    continue
                # Favor a nearby wrist branch and clearance beneath the horizontal forearm.
                span = hover_q - joints
                cost = np.max(np.abs(span)) + .35 * np.linalg.norm(span) + .004 * abs(degrees)
                trials.append((cost, hover_q, target_rot))
        if not trials:
            raise MotionFailure("no safe horizontal insertion pose")
        _, hover, target = min(trials, key=lambda t: t[0])
        return hover, target

    def move_joints(self, name, target, grip):
        self.stage = name
        for _ in range(220):
            joints = self.q
            residual = target - joints
            size = np.max(np.abs(residual))
            if size < .005:
                self.report()
                return
            self.command(joints + residual / max(1., size / .09), grip, .30)
        self.report(joints=self.q.round(3), target=target.round(3))
        raise MotionFailure("joint transfer did not settle")

    def transfer(self, rotation):
        self.stage = "plan turn"
        try:
            transfer, rot1 = self.turn_plan()
        except MotionFailure:
            waypoint = self.hole + np.array([.04, -.12, self.lift_height - self.hole[2]])
            self.used_high_transfer = True
            self.move("high transfer", waypoint, rotation, 0., speed=.27)
            self.stage = "plan turn"
            transfer, rot1 = self.turn_plan()
        self.move_joints("turn", transfer, 0.)
        return rot1


class Episode(MotionEpisode):
    def __init__(self, port, seed, arm, evaluator, verbose):
        self.evaluator = evaluator
        super().__init__(port, seed, verbose, arm, render_pose=True)  # privileged: baseline
        self.struck_decoy = False
        self.release_depth = None
        self.release_offset = None
        self.release_tilt = None
        fixture = self.body("fixture")  # privileged: baseline
        r = orientation(fixture[3:])
        pose = fx.FixturePose(*fixture[:2], math.atan2(r[1, 0], r[0, 0]))
        self.seat = fx.seats_for(fx.FIXTURE_SPEC, pose)[SEAT]  # privileged: baseline
        self.hole = np.r_[self.seat.xy, self.seat.top_z]
        self.evaluator.seats = fx.seats_for(fx.FIXTURE_SPEC, pose)  # privileged: baseline
        self.part = self.evaluator.task.part(BOLT).part

    def body(self, name):
        return np.array(self.response["render_pose"]["bodies"][name])  # privileged: baseline

    def bolt(self):
        body = self.body("part_small_bolt")  # privileged: baseline
        axis = orientation(body[3:])[:, 0]
        return body[:3] + self.part.tip_x * axis, body[:3] + self.part.under_head_x * axis, axis

    def check_scene(self):
        # Reconstruct the public replay in the matching model for the engine's contact and goal tests.
        env = self.evaluator
        state = np.array(self.response["simulator_state"]["state"])  # privileged: baseline contact gate
        mujoco.mj_setState(env.model, env.data, state, mujoco.mjtState.mjSTATE_INTEGRATION)
        mujoco.mj_forward(env.model, env.data)
        self.struck_decoy |= "large_bolt" in env._contact_parts()  # privileged: baseline abort

    def evaluate(self):
        self.check_scene()
        state = self.evaluator.evaluate().goals[0]  # measurement only
        measures = self.evaluator.goal_measures(state.goal)  # measurement only
        return state.met, {m.label: [round(m.err, 5), round(m.tol, 5)] for m in measures}

    def inspect_step(self):
        self.check_scene()
        if self.struck_decoy:
            raise MotionFailure("robot contacted the M24 decoy")

    def report(self, **extra):
        if self.verbose:
            tip, under, axis = self.bolt()
            print(self.stage, self.step, f"grip={self.opening:.3f}",
                  "tip=", np.round(tip - self.hole, 4), "axis=", np.round(axis, 3), extra, flush=True)

    def run(self):
        arm = self.arm
        tip, under, axis = self.bolt()
        if abs(axis[2]) > math.sin(tb._FLAT_TILT):
            return "skipped"
        arm.set_joints(self.q)
        rot = tool_rotation(axis[:2], arm.rotation())
        grasp = under - GRASP_OFFSET * axis
        grasp[2] = PAD_Z
        hover = grasp + .10 * UP
        lift = grasp.copy()
        lift[2] = LIFT_Z
        self.move("approach", hover, rot, 1.)
        self.move("descend", grasp, rot, 1., speed=.20, tol=.001)
        self.wait("grasp", 0., 25, grasp, rot)
        self.move("lift", lift, rot, 0.)
        if self.bolt()[0][2] < .10:
            raise MotionFailure("bolt did not lift")
        rot1 = self.transfer(rot)

        # Re-estimate the bolt's actual position in the fingers after the turn.
        for name, height, speed, tolerance in (
            ("line up", .030, .20, .0015), ("approach bore", .004, .10, .0008),
            ("insert", -TIP_DEPTH, .08, .001),
        ):
            tip, _, axis = self.bolt()
            if axis[2] < .98 or tip[2] < self.hole[2] - .04:
                self.stage = name
                raise MotionFailure("held bolt slipped or tilted")
            arm.set_joints(self.q)
            point = arm.grip_point(self.opening) + self.hole + height * UP - tip
            self.move(name, point, rot1, 0., speed=speed, tol=tolerance, limit=90)
        tip, _, axis = self.bolt()
        self.release_depth = round(1000 * (self.hole[2] - tip[2]), 2)
        self.release_offset = round(1000 * np.linalg.norm(self.hole[:2] - tip[:2]), 2)
        self.release_tilt = round(math.degrees(math.acos(np.clip(axis[2], -1., 1.))), 2)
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
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    arm = InsertionArm()
    evaluator = tb.TabletopEnv(TASK)
    for seed in args.seeds:
        episode = Episode(args.port, seed, arm, evaluator, args.verbose)
        error = failure = None
        try:
            result = episode.run()
        except (MotionFailure, StageFailed) as exc:
            result, error, failure = "failed", str(exc), episode.stage
        met, measures = episode.evaluate()
        if not met and result == "finished":
            failure = "seating"
        print(json.dumps({
            "seed": seed, "bolt_goal": met, "skipped": result == "skipped", "steps": episode.step,
            "protective_stop": episode.stop, "failure_stage": failure, "error": error,
            "decoy_contact": episode.struck_decoy, "doneness": episode.response.get("doneness"),
            "score": episode.response.get("score"), "done": episode.response["done"],
            "success": episode.response.get("success"), "command_peak_mps": round(episode.peak_command, 4),
            "sampled_flange_peak_mps": round(episode.peak_measured, 4), "measures": measures,
            "release_depth_mm": episode.release_depth, "release_tip_offset_mm": episode.release_offset,
            "release_tilt_deg": episode.release_tilt,
            "used_high_transfer": episode.used_high_transfer,
        }), flush=True)


if __name__ == "__main__":
    main()
