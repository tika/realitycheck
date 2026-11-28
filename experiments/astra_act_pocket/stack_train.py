"""Fit wrist registration from labelled stack scenes and report held-out position error."""

import argparse
from pathlib import Path

import cv2
import numpy as np

from .stackvision import StackVision
from .vision import fixture_features


def scenes(directory):
    for file in sorted(directory.glob("*.npz")):
        with np.load(file) as stored:
            data = dict(stored)
        image = cv2.imread(str(file.with_suffix(".jpg")))
        size = int(file.name.split("-")[0].split("_")[1])
        yield image, data, size


def train(directory, output):
    features, targets, patches = [], [], []
    for image, labels, _ in scenes(directory):
        center, silhouette = fixture_features(image)
        features.append(silhouette)
        targets.append((labels["px"][1:] - center).ravel())
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        washer = tuple(labels["px"][0].astype(np.float32))
        patches.append(cv2.getRectSubPix(gray, (41, 41), washer))

    x = np.stack(features)
    mean = x.mean(axis=0)
    design = np.c_[np.ones(len(x)), x - mean]
    ridge = 0.025 * np.eye(design.shape[1])
    coef = np.linalg.solve(design.T @ design + ridge, design.T @ targets)
    retained = np.linspace(0, len(x) - 1, 20, dtype=int)
    np.savez_compressed(
        output, templates=np.stack(patches)[retained], mean=mean, coef=coef
    )


def validate(directory, output):
    model = StackVision(output)
    errors = []
    for image, labels, size in scenes(directory):
        washer, bore = model.predict(image, labels["q"], size)
        errors.append(
            [
                np.linalg.norm(washer - labels["pos"][:2]),
                np.linalg.norm(bore - labels["seat"][(24, 30).index(size)]),
            ]
        )
    print("Validation scenes", len(errors))
    print("Median, 90th percentile and maximum error in mm (washer, bore)")
    print(1000 * np.quantile(errors, [0.5, 0.9, 1.0], axis=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("training", type=Path)
    parser.add_argument("validation", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    train(args.training, args.output)
    validate(args.validation, args.output)
