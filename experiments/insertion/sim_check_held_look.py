"""Compare both held-look settings using the full exported policy and one HTTP simulator."""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BENCH = HERE / ".bench"
PATCHED = BENCH / "policy_patched"
TASK = "bolt_and_nut_to_fixture"
TRACE_STAGES = {"lift", "transfer", "turn-12", "held-look", "bore-approach",
                "bore-align", "insert", "insert-confirm", "insert-settle", "release", "clear-fingers", "retreat"}


def request(port, endpoint, body=None):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{endpoint}", None if body is None else json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{endpoint} returned {exc.code}: {exc.read().decode()}") from exc


def prepare_copy():
    source = ROOT / "natalie_ref"
    shutil.copytree(source, PATCHED, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    subprocess.run(["patch", "--batch", "-p1", "-d", str(PATCHED), "-i",
                    str(HERE / "held_look_policy.diff")], check=True)
    for name in ("held_look.py", "insert_plan.py"):
        shutil.copyfile(HERE / name, PATCHED / "policy" / "rc_v1" / name)
    sys.path.insert(0, str(PATCHED))
    sys.path.append(str(ROOT / "rc_sdk"))


def load_audit():
    # Use the engine's pure pose checks on HTTP replay coordinates. No environment or renderer.
    import mujoco
    import numpy as np
    from rc_engine.tasks import tabletop as tb

    scene = tb.TASKS[TASK]

    class PoseAudit:
        _seat_measures = tb.TabletopEnv._seat_measures
        _bolt_in_hole_measures = tb.TabletopEnv._bolt_in_hole_measures
        _measure = tb.TabletopEnv._measure
        _occupies = tb.TabletopEnv._occupies
        _low_in_tray = tb.TabletopEnv._low_in_tray
        _tilt = tb.TabletopEnv._tilt
        _tilt_measure = tb.TabletopEnv._tilt_measure
        bolt_points = tb.TabletopEnv.bolt_points
        head_sink = staticmethod(tb.TabletopEnv.head_sink)

        def __init__(self, response):
            self.bodies = response["render_pose"]["bodies"]
            self._parts = {p.name: p for p in (*scene.parts, *scene.clutter)}
            xy, rot = self.pose("fixture")
            pose = tb.FixturePose(*xy[:2], math.atan2(rot[1, 0], rot[0, 0]))
            self.seats = tb.seats_for(scene.fixture_spec or tb.FIXTURE_SPEC, pose)

        def pose(self, body):
            xyz, quat = np.split(np.asarray(self.bodies[body], float), [3])
            matrix = np.empty(9)
            mujoco.mju_quat2Mat(matrix, quat)
            return xyz, matrix.reshape(3, 3)

        def part_pose(self, name, data=None):
            return self.pose(self._parts[name].body)

        def trace(self):
            bolt = self.bolt_points("small_bolt")
            seat = self.seats["bore_m16"]
            tip_delta = bolt["tip"] - [*seat.xy, seat.top_z]
            return {"tip_delta_mm": (tip_delta * 1000).round(2).tolist(),
                    "head_mm": (bolt["head"] * 1000).round(2).tolist(),
                    "axis": bolt["axis"].round(5).tolist()}

        def placements(self, response):
            snapshot = response["simulator_state"]
            placed = {}
            for i, goal in enumerate(scene.goals):
                measures = self._seat_measures(goal.part, self.seats[goal.seat])
                wrong = [seat.seat_id for seat in self.seats.values()
                         if seat.seat_id != goal.seat and seat.kind != "tray"
                         and self._occupies(goal.part, seat)]
                placed[goal.part] = {
                    "pose_ok": all(m.err <= m.tol for m in measures),
                    "wrong_seats": wrong, "first_met": snapshot["goal_first_met"][i],
                    "measures": {m.label.split(" ", 1)[1]: [round(m.err, 5), round(m.tol, 5)] for m in measures},
                }
            return placed

    return PoseAudit


def limits_over(peaks):
    from rc_engine.arm_limits import over_limit
    return over_limit(peaks)


def get_stage(state):
    mover = None if state is None else state.mover
    return None if mover is None or mover.done else mover.stages[mover.i]


def run(args, policy, audit_class, seed, mode, safety_mode, frame_dir):
    policy.use_held_look = mode == "on"
    t0 = time.monotonic()
    reset = {"task_id": TASK, "seed": seed, "max_steps": args.max_steps,
             "options": {"profile": args.profile}, "render_pose": True}
    response = request(args.port, "/reset", reset)
    start = audit_class(response).trace()
    episode = response["episode_id"]
    trace = []
    measurements = []
    seen_stages = set()
    exposures = None
    policy_s = 0.
    while not response["done"]:
        obs = {**response["observation"], "episode_id": episode}
        t = time.monotonic()
        action = policy.act(obs)
        policy_s += time.monotonic() - t
        state = policy.episodes[episode]
        stage = get_stage(state)
        measurement = getattr(state.target, "measure_held", None)
        diagnostics = getattr(measurement, "diagnostics", None)
        if diagnostics is not None and diagnostics not in measurements:
            measurements.append(diagnostics)
        tracing_bolt = (state.phase == "place" and state.target.part_id.startswith("bolt")
                        and state.goals[state.gi]["seat"] == "hole")
        if tracing_bolt and stage is not None and stage.name in TRACE_STAGES:
            from policy.rc_v1.geometry import fixture_to_world, keypoint_local3
            from policy.rc_v1.policy import goal_seat

            audit = audit_class(response)
            q = obs["proprio"]["joint_pos"]
            opening = obs["proprio"]["gripper"]
            policy.kin.set_joints(q)
            pose = audit.trace()
            grip = policy.kin.grip_point(opening)
            rot = policy.kin.rotation()
            seat = audit.seats["bore_m16"]
            seat_name = goal_seat(state.goals[state.gi], state.target.part_id)
            estimated_seat = fixture_to_world(keypoint_local3(seat_name), *state.fixture)
            pose.update({
                "step": obs["step"], "stage": stage.name, "opening": round(opening, 5),
                "grip_mm": (grip * 1000).round(3).tolist(), "rot": rot.round(6).tolist(),
                "bore_mm": [seat.xy[0] * 1000, seat.xy[1] * 1000, seat.top_z * 1000],
                "target_mm": (stage.target * 1000).round(3).tolist(),
                "target_rot": stage.rotation.round(6).tolist(),
                "estimated_bore_mm": (estimated_seat * 1000).round(3).tolist(),
                "target_part_id": state.target.part_id,
            })
            trace.append(pose)
            if frame_dir is not None and stage.name not in seen_stages and stage.name in {
                "held-look", "bore-align", "insert-settle", "release"
            }:
                frame_dir.mkdir(parents=True, exist_ok=True)
                for camera, jpeg in obs["images"].items():
                    (frame_dir / f"{seed}-{mode}-{obs['step']}-{stage.name}-{camera}.jpg").write_bytes(
                        base64.b64decode(jpeg)
                    )
                (frame_dir / f"{seed}-{mode}-{obs['step']}-{stage.name}.json").write_text(
                    json.dumps({"pose": pose, "proprio": obs["proprio"], "measurement": diagnostics})
                )
            seen_stages.add(stage.name)
        response = request(args.port, "/step", {"episode_id": episode, "step": obs["step"],
                                               "action": action, "render_pose": True})
        if exposures is None:
            peaks = response["info"].get("safety_peaks", {})
            over = limits_over(peaks)
            if over is not None:
                exposures = {"limit": over[0], "value": over[1], "step": response["step"],
                             "stage": None if stage is None else stage.name,
                             "part": None if state.target is None else state.target.part_id}
    audit = audit_class(response)
    placements = audit.placements(response)
    missing = [name for name, result in placements.items()
               if not result["pose_ok"] or result["wrong_seats"] or result["first_met"] < 0]
    completed = response["success"]
    points = response["score"]
    if completed:
        missing = []
    elif (7.5 <= points < 15.) != (len(missing) == 1):
        # The pose and first-met fields cannot distinguish contact from a free placement at every step.
        missing = None
    return {"seed": seed, "held_look": mode, "profile": args.profile, "safety_mode": safety_mode,
            "completed": completed, "points": round(points, 3), "steps": response["step"],
            "protective_stop": response["info"].get("protective_stop"), "measured_over_limit": exposures,
            "safety_peaks": response["info"].get("safety_peaks"), "missing": missing,
            "placements": placements, "start": start, "final": audit.trace(),
            "instruction": obs["instruction"], "notes": state.notes,
            "stages": [] if state.mover is None else state.mover.log,
            "measurements": measurements, "trace": trace,
            "policy_s": round(policy_s, 2), "wall_s": round(time.monotonic() - t0, 2)}


def summarize(rows):
    groups = {}
    for key in sorted({(r["profile"], r["safety_mode"], r["held_look"]) for r in rows}):
        arm = [r for r in rows if (r["profile"], r["safety_mode"], r["held_look"]) == key]
        groups["/".join(key)] = {
            "runs": len(arm), "completed": sum(r["completed"] for r in arm),
            "bolt_placed": sum(r["missing"] is not None and "small_bolt" not in r["missing"] for r in arm),
            "protective_stops": sum(r["protective_stop"] is not None for r in arm),
            "measured_over_limit": sum(r["measured_over_limit"] is not None for r in arm),
            "mean_steps": round(sum(r["steps"] for r in arm) / len(arm), 2),
            "mean_points": round(sum(r["points"] for r in arm) / len(arm), 2),
        }
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8092)
    parser.add_argument("--profile", choices=("public", "eval"), default="public")
    parser.add_argument("--mode", choices=("off", "on", "both"), default="both")
    parser.add_argument("--start", type=int, default=900)
    parser.add_argument("--stop", type=int, default=920)
    parser.add_argument("--seeds", type=int, nargs="+", help="explicit seeds instead of the start/stop range")
    parser.add_argument("--max-steps", type=int, default=1200)
    parser.add_argument("--out", type=Path, default=BENCH / "held_look.jsonl")
    parser.add_argument("--frames", type=Path)
    parser.add_argument("--require-enforce", action="store_true")
    args = parser.parse_args()
    seeds = args.seeds if args.seeds is not None else list(range(args.start, args.stop))
    if not seeds or min(seeds) < 0 or not 0 < args.max_steps <= 1200:
        parser.error("provide a nonempty set of nonnegative seeds and 1 <= max-steps <= 1200")
    if args.out.exists():
        parser.error(f"output path already exists: {args.out}")

    safety_mode = request(args.port, "/readyz")["build"]["safety_stop"]
    if args.require_enforce and safety_mode != "enforce":
        parser.error(f"server reports safety_stop={safety_mode}")
    prepare_copy()
    os.environ.setdefault("RC_WEIGHTS_DIR", str(ROOT / "natalie_weights"))
    os.environ.setdefault("YOLO_CONFIG_DIR", str(BENCH / "ultralytics"))
    os.environ.setdefault("MPLCONFIGDIR", str(BENCH / "matplotlib"))
    os.environ.setdefault("YOLO_OFFLINE", "1")

    import torch
    from policy.rc_v1.policy import NataliePolicyV1
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    policy = NataliePolicyV1()
    policy.load()
    audit = load_audit()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with args.out.open("x", encoding="utf-8") as output:
        modes = ("off", "on") if args.mode == "both" else (args.mode,)
        for seed in seeds:
            for mode in modes:
                row = run(args, policy, audit, seed, mode, safety_mode, args.frames)
                rows.append(row)
                output.write(json.dumps(row) + "\n")
                output.flush()
                print(json.dumps({k: row[k] for k in ("seed", "held_look", "completed", "points", "steps",
                                                       "protective_stop", "measured_over_limit", "missing",
                                                       "policy_s", "wall_s")}), flush=True)
    print(json.dumps(summarize(rows)), flush=True)


if __name__ == "__main__":
    main()
