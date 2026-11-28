"""Fit ACT to successful teacher commands; validation splits by entire episode."""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from .model import ACT, CHUNK, clock_features
from .vision import visual_features


def data(directory, relative=False):
    rows = []
    seeds = []
    for f in sorted(directory.glob("[0-9]*.npz")):
        if f.name.endswith(".tmp.npz"):
            continue
        with np.load(f) as z:
            meta = json.loads(str(z["meta"]))
            if not meta["success"]:
                continue
            states, actions = z["states"], z["actions"]
            image = visual_features(z, meta["instruction"])
            # Joint labels are cumulative commands relative to home, recoverable from
            # policy outputs. The seventh component is the absolute gripper target.
            targets = actions.copy()
            targets[:, :6] = np.cumsum(actions[:, :6], axis=0)
            indices = np.arange(len(states))[:, None] + np.arange(CHUNK)
            labels = targets[indices.clip(max=len(states) - 1)]
            if relative:
                prior = np.vstack([np.zeros((1, 6), np.float32), targets[:-1, :6]])
                horizon = np.arange(1, CHUNK + 1, dtype=np.float32)[None, :, None]
                labels[:, :, :6] = (labels[:, :, :6] - prior[:, None, :]) / horizon
            seeds.append(meta["seed"])
            features = np.broadcast_to(image, (len(states), len(image)))
            valid = indices < len(states)
            keep = np.ones(len(states), dtype=bool)
            if "expert" in z:
                # Supervise only consecutive teacher controls from the sampled state.
                keep = z["expert"]
                valid &= np.logical_and.accumulate(
                    keep[indices.clip(max=len(states) - 1)], axis=1
                )
            rows.append((states[keep], features[keep], labels[keep], valid[keep]))
    return [torch.from_numpy(np.concatenate(col)) for col in zip(*rows)], seeds


def main(args):
    torch.manual_seed(41)
    torch.set_num_threads(3)
    train, seeds = data(args.root / "train", args.relative)
    if args.recovery:
        extra, extra_seeds = data(args.root / "recovery", args.relative)
        train = [
            torch.cat([direct, correction]) for direct, correction in zip(train, extra)
        ]
        seeds.extend(extra_seeds)
    n = len(seeds)
    dev, dev_seeds = data(args.root / "dev", args.relative)
    ndev = len(dev_seeds)
    if args.clock:
        for split in (train, dev):
            split[0] = clock_features(split[0])
    norm = [(a.mean(0), a.std(0).clamp_min(0.015)) for a in train[:2]]
    target_mean = train[2][:, 0, :6].mean(0)
    target_std = train[2][:, 0, :6].std(0).clamp_min(0.004 if args.relative else 0.04)
    for split in (train, dev):
        for i, (mean, std) in enumerate(norm):
            split[i] = ((split[i] - mean) / std).clamp(-8, 8)
        split[2][:, :, :6] = (split[2][:, :, :6] - target_mean) / target_std
        for i, item in enumerate(split):
            split[i] = item.to(args.device)
    net = ACT(train[0].shape[-1], train[1].shape[-1]).to(args.device)
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.001)
    rng = np.random.default_rng(41)
    val_indices = rng.choice(len(dev[0]), min(1000, len(dev[0])), replace=False)
    best = float("inf")
    for step in range(1, args.steps + 1):
        indices = rng.integers(len(train[0]), size=args.batch)
        state, vision, target, valid = [v[indices] for v in train]
        if args.relative:
            state = state + 0.025 * torch.randn_like(state)
        pred, kl = net(state, vision, target * valid[:, :, None])
        err = (pred[:, :, :6] - target[:, :, :6]).abs().mean(-1)
        grip = F.binary_cross_entropy_with_logits(
            pred[:, :, 6], target[:, :, 6], reduction="none"
        )
        loss = ((err + 0.12 * grip) * valid).sum() / valid.sum() + 0.02 * kl
        if args.recovery and not args.relative:
            # Preserve within-chunk velocity as well as absolute waypoint accuracy.
            adjacent = valid[:, 1:] & valid[:, :-1]
            velocity_error = (
                (
                    (pred[:, 1:, :6] - pred[:, :-1, :6])
                    - (target[:, 1:, :6] - target[:, :-1, :6])
                )
                .abs()
                .mean(-1)
            )
            loss = loss + 0.6 * (
                velocity_error * adjacent
            ).sum() / adjacent.sum().clamp_min(1)
        optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1)
        optimizer.step()
        if step == args.steps // 2:
            for group in optimizer.param_groups:
                group["lr"] *= 0.4
        if step % 100 and step != args.steps:
            continue
        net.eval()
        with torch.no_grad():
            absolute, correct, total = 0.0, 0.0, 0
            for ids in np.array_split(val_indices, 12):
                s, v, y, mask = [t[ids] for t in dev]
                p, _ = net(s, v)
                horizon = (
                    torch.arange(1, CHUNK + 1, device=args.device)[None, :, None]
                    if args.relative
                    else 1
                )
                absolute += (
                    (
                        (
                            (p[:, :, :6] - y[:, :, :6]).abs()
                            * target_std.to(args.device)
                            * horizon
                        ).mean(-1)
                        * mask
                    )
                    .sum()
                    .item()
                )
                correct += (
                    (((p[:, :, 6] >= 0) == (y[:, :, 6] > 0.5)) * mask).sum().item()
                )
                total += mask.sum().item()
        net.train()
        mae = absolute / total
        acc = correct / total
        print(
            json.dumps(
                {
                    "step": step,
                    "train_episodes": n,
                    "dev_episodes": ndev,
                    "dev_joint_target_mae": mae,
                    "dev_grip_acc": acc,
                }
            ),
            flush=True,
        )
        metric = mae + 0.12 * (1 - acc)
        if metric < best:
            best = metric
            torch.save(
                {
                    "weights": {
                        k: v.detach().cpu() for k, v in net.state_dict().items()
                    },
                    "norm": norm,
                    "target_mean": target_mean,
                    "target_std": target_std,
                    "step": step,
                    "train_episodes": n,
                    "dev_episodes": ndev,
                    "train_seeds": seeds,
                    "dev_seeds": dev_seeds,
                    "relative": args.relative,
                    "clock": args.clock,
                    "dev_joint_target_mae": mae,
                    "dev_grip_acc": acc,
                },
                args.output,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--steps", type=int, default=1200)
    parser.add_argument("--batch", type=int, default=48)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--relative", action="store_true")
    parser.add_argument("--recovery", action="store_true")
    parser.add_argument("--clock", action="store_true")
    main(parser.parse_args())
