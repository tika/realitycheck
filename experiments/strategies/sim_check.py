"""Drive the rc_v1 runner (Mover, unmodified) with the standing and leaning bolt plans against a running engine.

    RC_ENGINE_DIR=<pack>/engine MUJOCO_GL=cgl <pack>/engine/.venv/bin/python experiments/strategies/sim_check.py \\
        --policy-root <folder holding policy/rc_v1> --weights runs/perception-out/v2/keypoints.safetensors \\
        --port 8092 --seeds 6 8 18 --out runs/strategies-check

Per seed: reset, run the keypoint chooser on the right frame (its own torch environment), rebuild the
bolt pose with the NOMINAL right camera (this check has no per-episode calibration: the policy's
calibrated cameras are better), take the fixture pose from the two outer bore keypoints, plan, and
step the engine with the runner's actions. Lying bolts and washers are skipped: not this module's job.
`--dry` only checks that every stage of the plan is reached on the kinematic model, with no engine.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CHOOSER = REPO / "experiments" / "perception" / "chooser.py"
TORCH_ENV = ["uv", "run", "--quiet", "--no-project", "--python", "3.12", "--with", "torch", "--with", "torchvision",
             "--with", "safetensors", "--with", "pillow", "--with", "numpy", "python"]
sys.path.insert(0, str(HERE))
import bolt_strategies as bs  # noqa: E402


def post(port: int, path: str, body: dict) -> dict:
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--policy-root", required=True)
    parser.add_argument("--weights", required=True)
    parser.add_argument("--port", type=int, default=8092)
    parser.add_argument("--seeds", type=int, nargs="+", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(Path(args.policy_root).resolve()))
    from policy.rc_v1 import geometry  # noqa: PLC0415
    from policy.rc_v1.kinematics import Kinematics  # noqa: PLC0415
    from policy.rc_v1.perception import PartEstimate  # noqa: PLC0415
    from policy.rc_v1.strategy import Mover  # noqa: PLC0415

    kin, camera = Kinematics(), geometry.side_camera("right")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in args.seeds:
        reset = post(args.port, "/reset", {"task_id": "bolt_to_tray", "seed": seed})
        obs, episode = reset["observation"], reset["episode_id"]
        row = {"seed": seed, "instruction": obs["instruction"]}
        folder = out / f"seed-{seed}"
        folder.mkdir(exist_ok=True)
        (folder / "right.jpg").write_bytes(base64.b64decode(obs["images"]["right"]))
        done = subprocess.run([*TORCH_ENV, str(CHOOSER), "--weights", args.weights, "--frame", str(folder / "right.jpg"),
                               "--instruction", obs["instruction"], "--out", str(folder / "decision.json")],
                              capture_output=True, text=True, timeout=300)
        if done.returncode != 0:
            rows.append({**row, "skipped": "chooser failed: " + (done.stdout + done.stderr).strip()[-200:]})
            continue
        decision = json.loads((folder / "decision.json").read_text())
        if "head" not in decision:
            rows.append({**row, "skipped": "not a bolt"})
            continue
        # fixture (x, y, yaw) from the two outer bores on the block top, nominal camera
        far, near = (camera.to_plane(decision[key], bs.BLOCK_TOP_Z)[:2] for key in ("bore_far", "bore_near"))
        along = (near - far) / np.linalg.norm(near - far)
        yaw = math.atan2(-along[0], along[1])
        origin = far - geometry._rot2(yaw) @ geometry.seat_local("bore_m30")
        fixture = (float(origin[0]), float(origin[1]), yaw)
        seat = geometry.fixture_to_world(geometry.keypoint_local3("tray"), *fixture)
        try:
            pose = bs.classify_bolt_pose(camera, decision["head"], decision["tip"], decision["part"], fixture)
        except ValueError as err:
            rows.append({**row, "skipped": f"pose: {err}"})
            continue
        row["pose"] = pose.pose
        if pose.pose == bs.LYING:
            rows.append({**row, "skipped": "lying: not this module"})
            print(f"seed {seed:3d}  lying: skipped", flush=True)
            continue
        part = bs.with_pose(PartEstimate(decision["part"], np.asarray(pose.head[:2]), np.zeros(2), "right", 1.0), pose)
        q, opening = np.asarray(obs["proprio"]["joint_pos"], float), float(obs["proprio"]["gripper"])
        plan = bs.plan_standing_bolt if pose.pose == bs.STANDING else bs.plan_leaning_bolt
        mover = Mover(kin)
        mover.load(plan(kin, q, part, seat, fixture))
        q_cmd, steps, last, checked = q.copy(), 0, {}, False
        while True:
            if not checked and mover.log and mover.log[-1]["stage"] == bs.GRASP_CHECK_AFTER:
                checked = True
                if not bs.holding(opening):       # the grasp check this module asks the runner to make
                    row["grasp"] = f"empty after the lift (opening {opening:.2f})"
                    break
            action = mover.action(q, opening, q_cmd)
            if action is None:
                break
            delta, gripper = action
            if args.dry:
                q, steps = q + delta, steps + 1
                opening = max(0.26, opening - 0.06) if gripper == 0.0 else min(1.0, opening + 0.06)
                continue
            last = post(args.port, "/step", {"episode_id": episode, "step": steps, "action": {
                "type": "joint_delta", "values": [round(float(v), 6) for v in delta], "gripper": float(gripper)}})
            q_cmd, steps = q_cmd + delta, int(last["step"])
            proprio = last["observation"]["proprio"]
            q, opening = np.asarray(proprio["joint_pos"], float), float(proprio["gripper"])
            if last["done"]:
                break
        stop = (last.get("info") or {}).get("protective_stop")
        row.update(success=bool(last.get("success")), steps=steps, protective_stop=stop,
                   stages=[f"{entry['stage']}:{entry['end']}" for entry in mover.log])
        rows.append(row)
        print(f"seed {seed:3d}  {pose.pose:9s} success {row['success']}  steps {steps}  stop {stop}  {row.get('grasp', '')}  "
              f"{' '.join(row['stages'])}", flush=True)
    (out / "results.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    for kind in (bs.STANDING, bs.LEANING):
        of = [row for row in rows if row.get("pose") == kind]
        print(f"{kind}: {sum(bool(row.get('success')) for row in of)}/{len(of)} succeeded, "
              f"{sum(bool(row.get('protective_stop')) for row in of)} protective stops")


if __name__ == "__main__":
    main()
