"""Existing RGB proposal stage from the Qwen crop experiment."""

import cv2
import numpy as np


def candidates(current, goal):
    hsv = cv2.cvtColor(current, cv2.COLOR_BGR2HSV)
    delta = np.mean(current.astype(float) - goal.astype(float), axis=2)
    mask = np.uint8((delta > 18) & (hsv[:, :, 1] < 75))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    # The cyan fixture provides a visible work-surface landmark.
    cyan = (hsv[:, :, 0] > 80) & (hsv[:, :, 0] < 110) & (hsv[:, :, 1] > 85)
    _, _, regions, _ = cv2.connectedComponentsWithStats(
        np.uint8(cyan & (hsv[:, :, 2] > 90))
    )
    fixture = max(regions[1:], key=lambda r: r[4], default=None)
    top = fixture[1] if fixture is not None and fixture[4] > 300 else 0
    proposals = []
    for label, (x, y, w, h, area) in enumerate(stats[1:], 1):
        if (
            area < 90
            or area > 4500
            or w < 6
            or h < 6
            or max(w, h) > 105
            or y + h / 2 < top
        ):
            continue
        yy, xx = np.where(labels == label)
        if np.median(hsv[yy, xx, 2]) < 85:
            continue
        center = np.round([np.median(xx), np.median(yy)]).astype(int)
        proposals.append(
            {"box": [int(x), int(y), int(w), int(h)], "uv": center.tolist()}
        )
    return proposals
