"""Train and check a two-view bore classifier on independently split simulator seeds."""

import argparse
from pathlib import Path

import cv2
import numpy as np

from .stack_goal import fixture_patch


def dataset(directory, start, count):
    rows, labels = [], []
    for seed in range(start, start + count):
        for size in (24, 30):
            patches = []
            for camera in ("left", "right"):
                image = cv2.imread(str(directory / f"stack_{size}-{seed}-{camera}.jpg"))
                if image is None:
                    raise FileNotFoundError(
                        f"Missing {camera} view for M{size} seed {seed}"
                    )
                patches.append(fixture_patch(image))
            if all(p is not None for p in patches):
                rows.append(np.r_[1.0, *patches])
                labels.append(1.0 if size == 30 else -1.0)
    return np.stack(rows), np.asarray(labels)


def train(directory, output, first, count, validation_count):
    x, y = dataset(directory, first, count)
    gram = x @ x.T + np.eye(len(x)) * 0.4
    coef = x.T @ np.linalg.solve(gram, y)
    np.savez_compressed(output, coef=coef)
    v, truth = dataset(directory, first + count, validation_count)
    margin = v @ coef
    covered = np.abs(margin) >= 0.25
    print(
        "Validation total, classified, correct:",
        2 * validation_count,
        covered.sum(),
        ((np.sign(margin) == truth) & covered).sum(),
    )
    print("Minimum signed validation margin:", np.min(truth * margin))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("first", type=int)
    p.add_argument("count", type=int)
    p.add_argument("validation_count", type=int)
    train(**vars(p.parse_args()))
