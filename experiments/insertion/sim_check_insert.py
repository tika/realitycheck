"""Exercise insert_plan through the exported, unmodified rc_v1 Mover over HTTP."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

import mujoco
import numpy as np
from rc_engine.arm_limits import over_limit
from rc_engine.tasks import tabletop as tb

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "natalie_ref"))
import policy.rc_v1
from policy.rc_v1 import bolt_strategies as bs
from policy.rc_v1.geometry import CELL, fixture_to_world, keypoint_local3
from policy.rc_v1.kinematics import Kinematics
from policy.rc_v1.perception import PartEstimate, Perception, decode_jpeg, nominal_cameras
from policy.rc_v1.strategy import Mover

policy.rc_v1.__path__.append(str(HERE))
from policy.rc_v1.insert_plan import plan_insert_bolt


def post(port, path, body):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read())


def rotation(quat):
    matrix = np.empty(9)
    mujoco.mju_quat2Mat(matrix, np.asarray(quat, float))
    return matrix.reshape(3, 3)


def endpoints(reply, task_part):
    bodies = reply["render_pose"]["bodies"]  # measurement only: her perception supplies these in the policy
    body = np.asarray(bodies[task_part.body], float)
    axis = rotation(body[3:])[:, 0]
    return (body[:3] + task_part.part.head_local_x * axis,
            body[:3] + task_part.part.tip_x * axis)


def measurements(reply, spec, goal):
    part = spec.part(goal.part)
    head, tip = endpoints(reply, part)
    axis = (head - tip) / np.linalg.norm(head - tip)
    pose = "standing" if axis[2] < -.98 else "leaning" if axis[2] < -.25 else "lying"
    # measurement only: her perception supplies these in the policy
    fixture = np.asarray(reply["render_pose"]["bodies"]["fixture"], float)
    rot = rotation(fixture[3:])
    fixture = (fixture[0], fixture[1], float(np.arctan2(rot[1, 0], rot[0, 0])))
    estimate = PartEstimate(part.part.part_id, .5 * (head[:2] + tip[:2]),
                            axis[:2], "measurement", 1., head_known=True,
                            pose=pose, head_xyz=head, tip_xyz=tip)
    seat = fixture_to_world(keypoint_local3(goal.seat), *fixture)
    return estimate, seat, fixture


def camera_estimate(perception, kin, observation, part_id, seat_name):
    q = observation["proprio"]["joint_pos"]
    views = {name: decode_jpeg(jpeg) for name, jpeg in observation["images"].items()}
    cameras = nominal_cameras(kin.wrist_camera(q))
    keypoints = {name: perception.detect_seats(image) for name, image in views.items()}
    fixture = perception.fixture_pose(views, cameras, keypoints=keypoints)
    if fixture is None:
        raise ValueError("fixture was not detected")
    cameras = perception.calibrate_sides(keypoints, fixture, cameras)
    parts = perception.find_all(part_id, views, cameras)
    if not parts or not parts[0].head_known:
        raise ValueError("bolt or head direction was not detected")
    part = parts[0]
    try:
        pose = bs.classify_bolt_pose(part.camera, part.head_px, part.tip_px, part.part_id, fixture)
    except ValueError:
        pass  # leave the calibrated 2D fields available for the plan's lying fallback
    else:
        part = bs.with_pose(part, pose)
    return part, fixture_to_world(keypoint_local3(seat_name), *fixture), fixture


def result(env, goal, response, fixture):
    snapshot = response["simulator_state"]  # measurement only: score the replay with the engine's goal test
    mujoco.mj_setState(env.model, env.data, np.asarray(snapshot["state"]), mujoco.mjtState.mjSTATE_INTEGRATION)
    mujoco.mj_forward(env.model, env.data)
    env.seats = tb.seats_for(env.task.fixture_spec or tb.FIXTURE_SPEC, tb.FixturePose(*fixture))
    scored = next(state for state in env.evaluate().goals if state.goal == goal)
    return scored.met, {
        m.label.split()[-1]: [round(m.err, 5), round(m.tol, 5)]
        for m in (env.goal_measures(goal) or [])
    }


def check(args, kin, env, goal, seed, perception):
    response = post(args.port, "/reset", {
        "task_id": args.task, "seed": seed, "render_pose": True, "max_steps": 1200,
    })
    part, seat, fixture = measurements(response, env.task, goal)
    true_part, true_seat, true_fixture = part, seat, fixture
    estimate_ready = perception is None
    q_cmd = np.asarray(CELL["home_q"], float).copy()
    mover = Mover(kin)
    mover.after_lift = bs.holding
    stage = "plan"
    failed, error, stop = None, None, None
    records, safety = {}, {}
    try:
        if perception is not None:
            stage = "perception"
            part, seat, fixture = camera_estimate(
                perception, kin, response["observation"], env.task.part(goal.part).part.part_id, goal.seat,
            )
            estimate_ready = True
        stage = "plan"
        prop = response["observation"]["proprio"]
        mover.load(plan_insert_bolt(kin, np.asarray(prop["joint_pos"]), part, seat, fixture))
        previous = None
        while not response["done"]:
            if args.deadline and dt.datetime.now().strftime("%H:%M:%S") >= args.deadline:
                raise TimeoutError("submission report deadline")
            prop = response["observation"]["proprio"]
            q, opening = np.asarray(prop["joint_pos"]), float(prop["gripper"])
            stage = mover.stages[mover.i].name if not mover.done else "settle"
            action = mover.action(q, opening, q_cmd)
            if action is None:
                if mover.log and mover.log[-1]["end"] in ("timeout", "empty-grasp"):
                    failed = mover.log[-1]["stage"]
                break
            stage = mover.stages[mover.i].name
            if stage != previous:
                head, tip = endpoints(response, env.task.part(goal.part))
                kin.set_joints(q)
                grip, rot = kin.grip_point(opening), kin.rotation()
                records[stage] = {
                    "step": response["step"], "opening": round(opening, 4), "joints": q.tolist(),
                    "tip_rel_seat": (tip - seat).tolist(), "tip_tool": (rot.T @ (tip - grip)).tolist(),
                    "head_tool": (rot.T @ (head - grip)).tolist(),
                }
                previous = stage
            delta, gripper = action
            delta = np.round(delta, 6)
            response = post(args.port, "/step", {
                "episode_id": response["episode_id"], "step": response["step"], "render_pose": True,
                "action": {"type": "joint_delta", "values": delta.tolist(), "gripper": float(gripper)},
            })
            q_cmd += delta
            info = response["info"]
            safety = info.get("safety_peaks", safety)
            stop = info.get("protective_stop")
            if stop is not None:
                failed = stage
            if (exceeded := over_limit(safety)) is not None and stop is None:
                failed, error = stage, f"measurement exceeded {exceeded[0]}: {exceeded[1]}"
                break
    except (ValueError, TimeoutError) as exc:
        if not mover.done:
            stage = mover.stages[mover.i].name
        failed, error = stage, str(exc)
    met, measures = result(env, goal, response, true_fixture)
    if not met and failed is None:
        failed = "seating"
    return {
        "task": args.task, "seed": seed, "pose": part.pose if estimate_ready else None,
        "true_pose": true_part.pose, "seated": met,
        "steps": response["step"], "protective_stop": stop, "failed_stage": failed, "error": error,
        "seat_error_mm": round(float(np.linalg.norm(true_seat - seat)) * 1000, 2) if estimate_ready else None,
        "box_holds": mover.box_holds, "safety_peaks": safety, "measures": measures,
        "log": mover.log, "stage_starts": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", default="bolt_and_nut_to_fixture")
    parser.add_argument("--task-dir", type=Path, default=REPO.parent / "practice-tasks")
    parser.add_argument("--port", type=int, default=8095)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(range(20)))
    parser.add_argument("--deadline", default="17:15:00")
    parser.add_argument("--camera-weights", type=Path, help="rc_v1 weights directory for a camera-input check")
    args = parser.parse_args()
    spec = tb.TASKS.get(args.task) or tb.load_task_file(
        args.task_dir / f"{args.task}.json", default_visibility="public",
    )
    goal, = (g for g in spec.goals if g.seat is not None and g.seat.startswith("bore_"))
    kin, env = Kinematics(), tb.TabletopEnv(spec)
    perception = None
    if args.camera_weights:
        os.environ.setdefault("YOLO_CONFIG_DIR", str(HERE / ".bench" / "ultralytics"))
        os.environ.setdefault("YOLO_OFFLINE", "1")
        perception = Perception(str(args.camera_weights / "part_seg.pt"),
                                str(args.camera_weights / "fixture_pose.pt"))
    for seed in args.seeds:
        if args.deadline and dt.datetime.now().strftime("%H:%M:%S") >= args.deadline:
            break
        print(json.dumps(check(args, kin, env, goal, seed, perception)), flush=True)


if __name__ == "__main__":
    main()
