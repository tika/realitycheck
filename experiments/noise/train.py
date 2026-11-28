"""Train a robot action readout with the direct-output estimator in QLabs Noise/Dust."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import warnings

import numpy as np
import pyarrow.parquet as pq
from safetensors.numpy import save_file


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "rc_sdk")]
from policy.noise import GRID, WIDTH, features
from rc_sdk.contract import MAX_JOINT_DELTA

UPSTREAM = "https://github.com/qlabs-eng/noise/blob/fbd6ed5deac1ce7e88b709c3bd74cfc656cdef0c/train/val/dust.py"
STATE = Path.home() / ".local/share/realitycheck"
HOME_Q = (-2.932028, -1.278959, -2.076159, -1.365526, 1.570474, 0.615173307)
HOME_TOLERANCE_RAD = 0.01


def command_deltas(initial_joints, next_joints):
    """Produce bounded increments of the commanded target for one episode.

    The engine may also scale the whole step when hand or elbow speed would
    exceed 1.5 m/s (info.speed_scaled). Offline labels cannot model that scaling,
    so fast moves can still drift in replay.
    """
    target = np.asarray(initial_joints, dtype=np.float64).copy()
    for joints in next_joints:
        delta = np.clip(np.subtract(joints, target), -MAX_JOINT_DELTA, MAX_JOINT_DELTA)
        target += delta
        yield delta


def report_off_home_starts(initial_joints):
    off_home = sum(not np.allclose(q, HOME_Q, atol=HOME_TOLERANCE_RAD, rtol=0) for q in initial_joints)
    if off_home:
        warnings.warn(
            f"{off_home}/{len(initial_joints)} demonstration episodes start more than "
            f"{HOME_TOLERANCE_RAD:g} rad from simulator HOME_Q on at least one joint; "
            "retaining them with their measured starting poses",
            stacklevel=2,
        )
    return off_home


def dataset(root):
    """Join camera frames to actions by episode camera offset and frame index."""
    columns = ["episode_index", "frame_index", "observation.state", "action", "task_index"]
    records = {}
    for path in sorted(root.glob("data/**/*.parquet")):
        for row in pq.read_table(path, columns=columns).to_pylist():
            records.setdefault(row["episode_index"], []).append(row)
    camera = "observation.images.wrist"
    fps = json.loads((root / "meta/info.json").read_text())["fps"]
    frames = {}
    initial_joints = []
    xs, ys, episodes, tasks = [], [], [], []
    for path in sorted(root.glob("meta/episodes/**/*.parquet")):
        for episode in pq.read_table(path).to_pylist():
            base = f"videos/{camera}/"
            chunk, number = episode[base + "chunk_index"], episode[base + "file_index"]
            video = root / base / f"chunk-{chunk:03d}/file-{number:03d}.mp4"
            if video not in frames:
                raw = subprocess.check_output(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-i",
                        str(video),
                        "-vf",
                        f"scale={GRID[0]}:{GRID[1]}:flags=area",
                        "-fps_mode",
                        "passthrough",
                        "-pix_fmt",
                        "rgb24",
                        "-f",
                        "rawvideo",
                        "-",
                    ]
                )
                frames[video] = np.frombuffer(raw, np.uint8).reshape(-1, GRID[1], GRID[0], 3)
            offset = round(episode[base + "from_timestamp"] * fps)
            eid = episode["episode_index"]
            ordered = sorted(records[eid], key=lambda row: row["frame_index"])
            if [row["frame_index"] for row in ordered] != list(range(episode["length"])):
                raise ValueError(f"Incomplete action sequence in episode {eid}")
            start = ordered[0]["observation.state"][:6]
            initial_joints.append(start)
            deltas = command_deltas(start, (row["action"][:6] for row in ordered))
            for row, delta in zip(ordered, deltas):
                step = row["frame_index"]
                q = row["observation.state"]
                task = row["task_index"]
                xs.append(features(frames[video][offset + step], q[:6], q[6], step, task != 0))
                ys.append(np.r_[delta / MAX_JOINT_DELTA, np.clip(row["action"][6], 0, 1)])
                episodes.append(eid)
                tasks.append(task)
    off_home = report_off_home_starts(initial_joints)
    return np.stack(xs), np.asarray(ys, np.float32), np.array(episodes), np.array(tasks), off_home


def errors(x, y, weight, bias):
    pred = x @ weight.T + bias
    arm = (np.clip(pred[:, :6], -1, 1) - y[:, :6]) * MAX_JOINT_DELTA
    gripper = np.clip(pred[:, 6], 0, 1) - y[:, 6]
    return {
        "joint_mae_rad": float(np.abs(arm).mean()),
        "gripper_mae": float(np.abs(gripper).mean()),
    }


def train(data, output, seed):
    started = time.monotonic()
    x, y, episode, task, off_home = dataset(data)
    rng = np.random.default_rng(seed)
    held = []
    for key in np.unique(task):
        ids = np.unique(episode[task == key])
        held.extend(rng.permutation(ids)[: max(1, round(len(ids) * 0.2))].tolist())
    test = np.isin(episode, held)
    mean = x[~test].mean(0)
    scale = x[~test].std(0).clip(min=0.03)
    x = np.clip((x - mean) / scale, -5, 5)
    xtrain, ytrain = x[~test], y[~test]
    weight = np.zeros((7, WIDTH), dtype=np.float32)
    bias = np.zeros(7, dtype=np.float32)
    baseline = errors(x[test], y[test], weight, bias)
    moments = [np.zeros((7, WIDTH + 1), dtype=np.float32) for _ in range(2)]
    updates, draws, sigma = 0, 16, 0.08
    # Dust direct_errors + linear reassembly. The clean-vs-jittered loss
    # supplies all credit; no action-loss derivative or autograd is used.
    for epoch in range(8):
        order = rng.permutation(len(xtrain))
        for start in range(0, len(order), 256):
            batch = order[start : start + 256]
            inputs, targets = xtrain[batch], ytrain[batch]
            clean = inputs @ weight.T + bias
            direction = rng.standard_normal((draws, *clean.shape), dtype=np.float32)
            clean_loss = np.square(clean - targets).mean(-1)
            probe_loss = np.square(clean[None] + sigma * direction - targets).mean(-1)
            reward = clean_loss[None] - probe_loss
            reward -= reward.mean(0, keepdims=True)
            error = -np.einsum("db,dbk->bk", reward, direction) / (draws * sigma)
            grad = np.column_stack((error.T @ inputs / len(batch), error.mean(0)))
            updates += 1
            m, v = moments
            m *= 0.9
            m += 0.1 * grad
            v *= 0.999
            v += 0.001 * grad**2
            change = 0.003 * (m / (1 - 0.9**updates)) / (np.sqrt(v / (1 - 0.999**updates)) + 1e-8)
            weight -= change[:, :-1]
            bias -= change[:, -1]
    result = {
        "source": UPSTREAM,
        "method": "Dust direct output perturbation, linear reassembly and Adam",
        "arm_labels": "bounded deltas from the accumulated command, initialized to demonstration start",
        "home_start_tolerance_rad": HOME_TOLERANCE_RAD,
        "off_home_start_episodes": off_home,
        "seed": seed,
        "updates": updates,
        "draws": draws,
        "sigma": sigma,
        "epochs": 8,
        "training_episodes": int(len(np.unique(episode[~test]))),
        "heldout_episodes": sorted(held),
        "training_transitions": int((~test).sum()),
        "heldout_transitions": int(test.sum()),
        "baseline": baseline,
        "trained": errors(x[test], y[test], weight, bias),
    }
    output.mkdir(parents=True, exist_ok=False)
    path = output / "noise.safetensors"
    save_file(dict(weight=weight, bias=bias, mean=mean, scale=scale), str(path))
    result.update(
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(), seconds=time.monotonic() - started
    )
    (output / "training.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=STATE / "data/real-demos")
    parser.add_argument("--output", type=Path, default=STATE / "weights/noise")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    train(args.data, args.output, args.seed)
