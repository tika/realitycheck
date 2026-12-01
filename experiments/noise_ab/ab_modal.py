"""Fair A/B of the Noise/Dust output-perturbation estimator against exact gradients.

Same data, same features, same held-out episodes, same model (a 7 x 51 linear readout), same optimiser
settings and number of updates as experiments/noise/train.py on jooncodex/astra-grasp-demo (9bffbcf).
Only the way the gradient is obtained changes:

    dust-16      his loop unchanged: 16 output perturbations per batch, no derivative of the loss
    dust-64/256  the same with more perturbations
    exact        the analytic gradient of the same loss (what backprop would give)
    ridge        the closed-form least-squares solution (the best a linear readout can do on this loss)
    zero         predict no motion (his "baseline")

Five seeds each. A seed fixes the batch order, which is the same for every arm; perturbations come from
a separate stream. The held-out split is fixed to seed 0, his default, so every arm is scored on the
same episodes. Scores are also given on moving frames only, and against simple baselines (no motion,
hold the current gripper opening), so that a dataset full of still frames cannot hide or fake a gain.

    modal run ab_modal.py
"""

from __future__ import annotations

import json
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
DATASET = "w3joe/reality-check-dataset"
REVISION = "39a058fa0a71ab0ae60dbdc14a83bab9e4964551"

app = modal.App("rc-noise-ab")
volume = modal.Volume.from_name("rc-noise-ab", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg")
    .pip_install("numpy", "pyarrow", "safetensors", "pillow", "huggingface_hub")
    .add_local_dir(str(HERE / "repo"), "/root/repo")
)


@app.function(image=image, volumes={"/vol": volume}, cpu=8, memory=32768, timeout=3600)
def compare(seeds: int = 5) -> dict:
    import sys
    import time

    if seeds < 1:
        raise ValueError("seeds must be at least 1")

    import numpy as np
    from huggingface_hub import snapshot_download

    root = Path(snapshot_download(DATASET, repo_type="dataset", revision=REVISION, local_dir="/vol/real-demos",
                                  allow_patterns=["data/**", "meta/**", "videos/observation.images.wrist/**"]))
    volume.commit()
    sys.path[:0] = ["/root/repo", "/root/repo/rc_sdk", "/root/repo/experiments/noise"]
    import train as his   # Joon's script, unchanged
    from policy.noise import WIDTH

    x, y, episode, task = his.dataset(root)

    # His split, drawn exactly as train() draws it with seed 0.
    rng = np.random.default_rng(0)
    held = []
    for key in np.unique(task):
        ids = np.unique(episode[task == key])
        held.extend(rng.permutation(ids)[: max(1, round(len(ids) * 0.2))].tolist())
    test = np.isin(episode, held)
    mean = x[~test].mean(0)
    scale = x[~test].std(0).clip(min=0.03)
    opening_now = x[:, 48].copy()          # feature 48 is the current gripper opening, before scaling
    x = np.clip((x - mean) / scale, -5, 5)
    xtrain, ytrain, xtest, ytest = x[~test], y[~test], x[test], y[test]
    # A held-out frame is "moving" when the demonstrated arm step is over 5% of the largest allowed step.
    moving = np.abs(ytest[:, :6]).max(axis=1) > 0.05

    def score(weight: np.ndarray, bias: np.ndarray) -> dict:
        from rc_sdk.contract import MAX_JOINT_DELTA
        pred = xtest @ weight.T + bias
        arm = np.abs(np.clip(pred[:, :6], -1, 1) - ytest[:, :6]) * MAX_JOINT_DELTA
        return {**his.errors(xtest, ytest, weight, bias),
                "joint_mae_rad_moving": float(arm[moving].mean()), "joint_mae_rad_still": float(arm[~moving].mean())}

    def fit(method: str, seed: int, draws: int = 16, sigma: float = 0.08) -> tuple[dict, float]:
        order_rng = np.random.default_rng(1000 + seed)     # batch order: identical for every arm
        rng = np.random.default_rng(2000 + seed)           # perturbations only
        weight = np.zeros((7, WIDTH), dtype=np.float32)
        bias = np.zeros(7, dtype=np.float32)
        moments = [np.zeros((7, WIDTH + 1), dtype=np.float32) for _ in range(2)]
        updates = 0
        started = time.perf_counter()
        for _ in range(8):
            order = order_rng.permutation(len(xtrain))
            for start in range(0, len(order), 256):
                batch = order[start:start + 256]
                inputs, targets = xtrain[batch], ytrain[batch]
                clean = inputs @ weight.T + bias
                if method == "dust":
                    # The lines below are his, unchanged.
                    direction = rng.standard_normal((draws, *clean.shape), dtype=np.float32)
                    clean_loss = np.square(clean - targets).mean(-1)
                    probe_loss = np.square(clean[None] + sigma * direction - targets).mean(-1)
                    reward = clean_loss[None] - probe_loss
                    reward -= reward.mean(0, keepdims=True)
                    error = -np.einsum("db,dbk->bk", reward, direction) / (draws * sigma)
                else:
                    # d/d(output) of the same per-sample loss, mean over the 7 outputs of the squared error.
                    error = 2.0 * (clean - targets) / clean.shape[-1]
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
        seconds = time.perf_counter() - started
        return {**score(weight, bias), "updates": updates,
                "train_mse": float(np.square(xtrain @ weight.T + bias - ytrain).mean())}, seconds

    arms = {"dust-16": ("dust", 16), "dust-64": ("dust", 64), "dust-256": ("dust", 256), "exact": ("exact", 0)}
    report = {"dataset": DATASET, "revision": REVISION, "his_commit": "9bffbcf",
              "train_transitions": int((~test).sum()), "heldout_transitions": int(test.sum()),
              "heldout_episodes": sorted(int(e) for e in held), "seeds": seeds, "arms": {}}
    for name, (method, draws) in arms.items():
        runs = [fit(method, seed, draws) for seed in range(seeds)]
        joint = [r["joint_mae_rad"] for r, _ in runs]
        moved = [r["joint_mae_rad_moving"] for r, _ in runs]
        grip = [r["gripper_mae"] for r, _ in runs]
        report["arms"][name] = {
            "joint_mae_rad": {"mean": float(np.mean(joint)), "min": float(np.min(joint)), "max": float(np.max(joint))},
            "gripper_mae": {"mean": float(np.mean(grip)), "min": float(np.min(grip)), "max": float(np.max(grip))},
            "joint_mae_rad_moving": {"mean": float(np.mean(moved)), "min": float(np.min(moved)), "max": float(np.max(moved))},
            "joint_mae_rad_still": float(np.mean([r["joint_mae_rad_still"] for r, _ in runs])),
            "train_mse_mean": float(np.mean([r["train_mse"] for r, _ in runs])),
            "seconds_mean": float(np.mean([s for _, s in runs])), "updates": runs[0][0]["updates"],
        }
        print(name, json.dumps(report["arms"][name]), flush=True)

    # Closed form: least squares with a small ridge, bias column appended.
    started = time.perf_counter()
    design = np.column_stack((xtrain, np.ones(len(xtrain), dtype=np.float32))).astype(np.float64)
    solution = np.linalg.solve(design.T @ design + 1e-3 * np.eye(design.shape[1]), design.T @ ytrain.astype(np.float64))
    weight, bias = solution[:-1].T.astype(np.float32), solution[-1].astype(np.float32)
    ridge_seconds = time.perf_counter() - started
    report["arms"]["ridge"] = {**score(weight, bias),
                               "train_mse_mean": float(np.square(xtrain @ weight.T + bias - ytrain).mean()),
                               "seconds_mean": ridge_seconds, "updates": 1}
    zero = score(np.zeros((7, WIDTH), np.float32), np.zeros(7, np.float32))
    report["moving_heldout_frames"] = int(moving.sum())
    report["gripper_mae_hold_current_opening"] = float(np.abs(np.clip(opening_now[test], 0, 1) - ytest[:, 6]).mean())
    report["arms"]["zero"] = {**zero, "train_mse_mean": float(np.square(ytrain).mean()), "seconds_mean": 0.0, "updates": 0}
    # How good is the estimate itself? Cosine between the Dust estimate and the exact gradient at the start.
    rng = np.random.default_rng(7)
    batch = rng.permutation(len(xtrain))[:256]
    inputs, targets = xtrain[batch], ytrain[batch]
    clean = np.zeros_like(targets)
    exact = 2.0 * (clean - targets) / 7
    cosines = {}
    for draws in (16, 64, 256):
        values = []
        for _ in range(50):
            direction = rng.standard_normal((draws, *clean.shape), dtype=np.float32)
            reward = np.square(clean - targets).mean(-1)[None] - np.square(clean[None] + 0.08 * direction - targets).mean(-1)
            reward -= reward.mean(0, keepdims=True)
            estimate = -np.einsum("db,dbk->bk", reward, direction) / (draws * 0.08)
            values.append(float((estimate * exact).sum() / (np.linalg.norm(estimate) * np.linalg.norm(exact))))
        cosines[f"draws-{draws}"] = float(np.mean(values))
    report["output_gradient_cosine_to_exact"] = cosines
    report["model"] = f"linear readout 7 x {WIDTH}"
    Path("/vol/report.json").write_text(json.dumps(report, indent=2) + "\n")
    volume.commit()
    return report


@app.local_entrypoint()
def main(seeds: int = 5) -> None:
    report = compare.remote(seeds=seeds)
    print(json.dumps(report, indent=1))
