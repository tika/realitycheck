"""Evaluate a frozen NoisePolicy directly on complete, encoded public observations."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "rc_sdk"), str(REPO / "experiments/astra_public")]
from observe import TASKS, TabletopEnv
from policy.noise import NoisePolicy
from rc_engine.schema import encode_obs, parse_action


def evaluate(policy, digest, env, seed, folder):
    folder.mkdir(parents=True, exist_ok=False)
    task = env.spec.task_id
    raw = env.reset(seed)
    poses = [env.data.qpos.copy()]
    targets = [goal.part for goal in env.task.goals]
    touched = set()
    goals_ever_met = set()
    actions, timeline, latencies = [], [], []
    for step in range(env.spec.episode_length):
        observation = encode_obs(env.spec, step, raw, jpeg_quality=90)
        observation["episode_id"] = f"noise-{task}-{seed}"
        start = perf_counter()
        command = policy.act(observation)
        latencies.append(perf_counter() - start)
        (action,) = parse_action(command)
        result = env.step(action)
        raw = result.obs
        actions.append([*action.values, action.gripper])
        poses.append(env.data.qpos.copy())
        evaluation = env.last_eval
        touched.update(set(targets).intersection(env._contact_parts()))
        goals_ever_met.update(goal.goal.part for goal in evaluation.goals if goal.met)
        timeline.append(["Noise / Dust", evaluation.counted, float(result.score)])
        if (step + 1) % 300 == 0:
            print(f"{task} seed {seed}: {step + 1} steps", flush=True)
        if result.done:
            break
    if not result.done:
        raise RuntimeError("Engine did not terminate at its declared episode limit")
    report = {
        "task": task,
        "seed": seed,
        "mode": "noise",
        "checkpoint_sha256": digest,
        "steps": env.step_count,
        "seconds": env.step_count / env.spec.control_hz,
        "success": bool(result.success),
        "score": float(result.score),
        "quality": float(result.quality),
        "goals": {
            g.goal.part: {
                "seat": g.goal.seat,
                "met": bool(g.met),
                "pose_ok": bool(g.pose_ok),
                "released": bool(g.released),
                "at_rest": bool(g.at_rest),
                "wrong_seat": g.wrong_seat,
            }
            for g in evaluation.goals
        },
        "violations": evaluation.violations,
        "pixels": {},
        "targets_touching_robot_at_control_steps": sorted(touched),
        "goals_ever_met": sorted(goals_ever_met),
        "max_joint_excursion_rad": float(
            np.max(np.abs(np.asarray(poses)[:, :6] - poses[0][:6]))
        ),
        "policy_time_seconds": sum(latencies),
        "policy_median_ms": 1000 * float(np.median(latencies)),
        "policy_p95_ms": 1000 * float(np.quantile(latencies, 0.95)),
    }
    np.savez_compressed(folder / "trajectory.npz", qpos=poses, actions=actions)
    (folder / "timeline.json").write_text(json.dumps(timeline))
    (folder / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"{task} seed {seed}: score {result.score:.3f}, success {result.success}",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("seeds", type=int, nargs="+")
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    digest = hashlib.sha256(
        (args.weights / "noise.safetensors").read_bytes()
    ).hexdigest()
    if digest != json.loads((args.weights / "training.json").read_text())["sha256"]:
        raise ValueError("Checkpoint does not match the training report")
    policy = NoisePolicy()
    policy.load(args.weights)
    env = TabletopEnv(args.task)
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        for seed in args.seeds:
            destination = args.out / f"{args.task}-{seed}"
            if destination.exists():
                raise FileExistsError(f"Run already exists: {destination}")
            with TemporaryDirectory(dir=args.out) as temporary:
                work = Path(temporary) / "episode"
                evaluate(policy, digest, env, seed, work)
                work.rename(destination)
    finally:
        env.close()
