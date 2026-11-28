"""Fit and validate a wrist-image scan for bolts leaning on the fixture wall."""

import argparse
from pathlib import Path

import cv2
import numpy as np
from policy.rc_v1.geometry import fit_fixture_pose, keypoint_local3

from .lean_scan import FaceScan
from .stackvision import StackVision


def examples(directory, vision):
    scan = FaceScan(vision.survey)
    local = np.stack([keypoint_local3(key)[:2] for key in ("bore_m24", "bore_m30")])
    for path in sorted(directory.glob("stack_*.npz")):
        size = int(path.stem.split("-")[0].split("_")[1])
        with np.load(path) as labels:
            q, head, tip = labels["q"], labels["bolt_head"], labels["bolt_tip"]
        direction = tip - head
        vertical = direction[2] / np.linalg.norm(direction)
        leaning = 0.35 < vertical <= 0.96
        frame = cv2.imread(str(path.with_suffix(".jpg")))
        fixture = fit_fixture_pose(local, vision.bore_positions(frame, q))
        x, heads, _, tangent = scan.candidates(frame, q, fixture, size)
        error = (heads[:, :2] - head[:2]) @ tangent
        yield size, x, leaning, error, heads, head


def fit(examples, size):
    rows, labels, weights = [], [], []
    for s, x, leaning, error, _, _ in examples:
        if s != size:
            continue
        target = np.exp(-0.5 * (error / 0.006) ** 2) if leaning else np.zeros(len(x))
        rows.append(x)
        labels.append(target)
        weights.append(1 + 15 * target)
    x, y, w = np.concatenate(rows), np.concatenate(labels), np.concatenate(weights)
    return np.linalg.solve(
        x.T @ (x * w[:, None]) + 2 * np.eye(x.shape[1]), x.T @ (y * w)
    )


def run(args):
    vision = StackVision(args.stack_pose)
    dataset = list(examples(args.train, vision))
    coef = np.stack([fit(dataset, s) for s in (24, 30)])
    np.savez_compressed(args.output, w=coef)
    positive = false_positive = missed = 0
    errors = []
    for size, x, leaning, _, heads, head in examples(args.validation, vision):
        scores = x @ coef[(24, 30).index(size)]
        index = int(np.argmax(scores))
        detected = scores[index] > 0.65
        positive += int(detected and leaning)
        false_positive += int(detected and not leaning)
        missed += int(not detected and leaning)
        if detected and leaning:
            errors.append(1000 * np.linalg.norm(heads[index] - head))
    print("True positives, false positives, misses", positive, false_positive, missed)
    if errors:
        print(
            "Median and 90th-percentile head error in mm",
            np.quantile(errors, [0.5, 0.9]),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("train", "validation", "stack_pose", "output"):
        p.add_argument(arg, type=Path)
    run(p.parse_args())
