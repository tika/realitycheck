"""Dust on the final RMSNorm of a pretrained Qwen3-VL. All backbone forward calls use MLX."""

import argparse
import json
from pathlib import Path

import mlx.core as mx
import numpy as np
from PIL import Image

from qwen import FULL, LETTERS, REV, Qwen, contains, subcell


def load_json(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def features(model, data, split, out):
    path = out / (split + "-features.npz")
    if path.exists():
        with np.load(path) as f:
            return f["hidden"], f["logits"], f["targets"]
    folder = data / split
    labels = load_json(folder / "labels.json")
    hidden, logits, ys = [], [], []
    for k, row in enumerate(load_json(folder / "inputs.json")):
        with Image.open(folder / row["image"]) as im:
            box = FULL
            for _ in range(3):
                y = next(
                    i for i in range(16) if contains(subcell(box, i), labels[row["id"]])
                )
                base, h = model.forward(im, box, row["part"])
                hidden.append(h)
                logits.append(base)
                ys.append(y)
                box = subcell(box, y)
        if (k + 1) % 6 == 0:
            print(split, k + 1, "targets", flush=True)
    h, z, y = np.array(hidden), np.array(logits), np.array(ys)
    np.savez_compressed(path, hidden=h, logits=z, targets=y)
    return h, z, y


def loss(logits, targets):
    return (
        np.logaddexp.reduce(logits, axis=-1)
        - logits[..., np.arange(len(targets)), targets]
    )


def adapt(model, train, val):
    W = model.letter_weights
    H, Z, Y = train
    V, L, T = val
    delta = np.zeros(H.shape[1], np.float32)
    m = np.zeros_like(delta)
    v = np.zeros_like(delta)
    rng = np.random.default_rng(42)
    report = []
    tick = 0
    best = float("inf")
    for epoch in range(41):
        val_z = L + (V * delta) @ W.T
        ce = float(loss(val_z, T).mean())
        report.append(
            {
                "epoch": epoch,
                "validation_loss": ce,
                "validation_accuracy": float((val_z.argmax(1) == T).mean()),
            }
        )
        if ce < best:
            best = ce
            chosen = delta.copy()
            chosen_epoch = epoch
        if epoch == 40:
            break
        for ids in np.array_split(rng.permutation(len(Y)), 9):
            h = H[ids]
            y = Y[ids]
            z = Z[ids] + (h * delta) @ W.T
            noise = rng.standard_normal((64, *z.shape), dtype=np.float32)
            reward = loss(z, y)[None] - loss(z[None] + 0.10 * noise, y)
            reward -= reward.mean(0, keepdims=True)
            error = -np.einsum("db,dbc->bc", reward, noise) / (64 * 0.10)
            grad = ((error @ W) * h).mean(axis=0) + 0.01 * delta
            tick += 1
            m = 0.9 * m + 0.1 * grad
            v = 0.999 * v + 0.001 * grad * grad
            delta -= (
                0.012 * (m / (1 - 0.9**tick)) / (np.sqrt(v / (1 - 0.999**tick)) + 1e-8)
            )
            np.clip(delta, -0.8, 0.8, out=delta)
    return chosen, chosen_epoch, report


def select(model, folder, dest):
    dest.mkdir(exist_ok=True)
    decisions = {}
    paths = {}
    for row in load_json(folder / "inputs.json"):
        with Image.open(folder / row["image"]) as im:
            box = FULL
            path = []
            for _ in range(3):
                logits, _ = model.forward(im, box, row["part"])
                i = int(logits.argmax())
                path.append(
                    {"crop": box, "letter": LETTERS[i], "logits": logits.tolist()}
                )
                box = subcell(box, i)
            uv = [(box[0] + box[2]) // 2, (box[1] + box[3]) // 2]
            decisions.setdefault(row["episode"], {})[row["part"]] = {
                "camera": "right",
                "uv": uv,
            }
            paths[row["id"]] = path
    save(dest / "choices.json", decisions)
    save(dest / "decoding.json", paths)
    return decisions


def main(data, out):
    out.mkdir(parents=True, exist_ok=True)
    mx.set_cache_limit(256 * 1024**2)
    q = Qwen()
    train = features(q, data, "train", out)
    val = features(q, data, "validation", out)
    delta, epoch, curve = adapt(q, train, val)
    save(
        out / "training.json",
        {
            "model": "mlx-community/Qwen3-VL-2B-Instruct-4bit",
            "revision": REV,
            "site": "language_model.model.norm.weight",
            "updated_scalars": int(np.count_nonzero(delta)),
            "train_targets": len(train[2]) // 3,
            "validation_targets": len(val[2]) // 3,
            "draws": 64,
            "sigma": 0.10,
            "epochs": 40,
            "seed": 42,
            "selected_epoch": epoch,
            "validation_curve": curve,
        },
    )
    mx.savez(
        str(out / "rmsnorm.npz"),
        weight=(q.initial * (1 + mx.array(delta))).astype(q.initial.dtype),
    )
    print("validation selection", epoch, curve[0], curve[epoch], flush=True)
    baseline = select(q, data / "test", out / "base")
    q.scale(delta)
    tuned = select(q, data / "test", out / "dust")
    truth = load_json(data / "test/labels.json")
    result = {}
    for name, items in (("base", baseline), ("dust", tuned)):
        errors = {}
        for episode, parts in items.items():
            for part, pick in parts.items():
                key = episode + "/" + part
                errors[key] = float(np.linalg.norm(np.array(pick["uv"]) - truth[key]))
        result[name] = {
            "mean_px": float(np.mean(list(errors.values()))),
            "median_px": float(np.median(list(errors.values()))),
            "errors_px": errors,
        }
    save(out / "pointing.json", result)
    print("pointing", result, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    main(args.data, args.out)
