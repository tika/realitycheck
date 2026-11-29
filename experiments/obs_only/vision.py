"""Measure the cyan fixture and loose parts in calibrated wrist photographs."""

import itertools
import cv2
import numpy as np
from motion import SPEC, project, ray

F = SPEC["focal"]
RIGHT = (np.array(SPEC["rightpos"]), np.array(SPEC["rightrot"]), SPEC["rightfocal"])


def seat_map(img, eye, rot):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    cyan = ((h > 75) & (h < 115) & (s > 65) & (v > 90)).astype("uint8")
    contours = cv2.findContours(cyan, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    if not contours:
        return None
    hull = cv2.convexHull(max(contours, key=cv2.contourArea))
    inside = np.zeros_like(cyan)
    cv2.fillPoly(inside, [hull], 1)
    inside = cv2.erode(inside, np.ones((5, 5), np.uint8))
    bulk = v[(cyan > 0) & (inside > 0)]
    if len(bulk) < 50:
        return None
    dark = np.uint8((v < np.percentile(bulk, 82) * 0.74) & (inside > 0))
    spots = []
    for c in cv2.findContours(dark, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(c)
        area = cv2.contourArea(c)
        if not (
            5 <= w <= 29 and 5 <= h <= 29 and 0.65 < w / h < 1.5 and area > 0.40 * w * h
        ):
            continue
        m = cv2.moments(c)
        uv = np.array([m["m10"], m["m01"]]) / m["m00"]
        spots.append(ray(uv, 0.115, eye, rot, F)[:2])
    refs = np.array(
        [SPEC["seats"][n]["xy"] for n in ("bore_m30", "bore_m16", "bore_m24")]
    )
    best = None
    for match in itertools.permutations(spots, 3):
        pts = np.array(match)
        d = pts[2] - pts[0]
        yaw = np.arctan2(d[1], d[0])
        if abs(yaw) > 0.5:
            continue
        c, s = np.cos(yaw), np.sin(yaw)
        R = np.array([[c, -s], [s, c]])
        offset = (pts - refs @ R.T).mean(0)
        err = np.linalg.norm(refs @ R.T + offset - pts, axis=1).max()
        if err < 0.009 and (best is None or err < best[0]):
            best = (err, R, offset, yaw)
    if best is None:
        return None
    _, R, off, yaw = best
    return {
        k: np.r_[R @ v["xy"] + off, v["floor"]] for k, v in SPEC["seats"].items()
    }, yaw


def components(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    # Locally bright grey parts on the work surface. Suppress low-contrast tabletop grain.
    background = cv2.medianBlur(v, 39)
    mask = np.uint8(
        (s < 72) & (v > 100) & ((v.astype(float) - background > 19) | (v > 190))
    )
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    found = []
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(c)
        a = cv2.contourArea(c)
        if a < 23 or max(w, h) > 110 or min(w, h) < 4 or a / (w * h) < 0.2:
            continue
        hull = cv2.convexHull(c).reshape(-1, 2)
        m = cv2.moments(c)
        uv = np.array([m["m10"], m["m01"]]) / m["m00"]
        found.append((uv, hull))
    return found


def detect(img, eye, rot, picks):
    blobs = components(img)
    out = {}
    for name, item in picks.items():
        z = {"bolt": 0.045, "washer": 0.004, "nut": 0.017, "small_bolt": 0.02}[name]
        if not blobs:
            continue

        def score(blob):
            uv, hull = blob
            # Match Qwen's right-camera selection across views.
            pos = ray(uv, z, eye, rot, F)
            delta = project(pos, *RIGHT) - np.array(item["uv"])
            return np.linalg.norm(delta)

        uv, hull = min(blobs, key=score)
        out[name] = (uv, hull, eye, rot)
    return out


def triangulate(first, second, z0):
    uv, hull, eye, rot = first
    pos = ray(uv, z0, eye, rot, F)
    if second is None:
        return pos
    u2, _, e2, r2 = second
    lines = np.array([pos - eye, ray(u2, z0, e2, r2, F) - e2])
    lines /= np.linalg.norm(lines, axis=1)[:, None]
    mat = np.eye(3) - lines[:, :, None] * lines[:, None, :]
    p = np.linalg.solve(
        mat.sum(0), (mat @ np.array([eye, e2])[:, :, None]).sum(0)[:, 0]
    )
    return (
        p
        if -0.01 < p[2] < 0.16 and np.linalg.norm(project(p, e2, r2, F) - u2) < 6
        else pos
    )


def measure(name, first, second):
    uv, hull, eye, rot = first
    z0 = {"bolt": 0.035, "small_bolt": 0.013, "washer": 0.003, "nut": 0.013}[name]
    p = triangulate(first, second, z0)
    dims = {"small_bolt": (0.060, 0.024), "bolt": (0.119, 0.046)}
    xy = np.array([ray(u, p[2], eye, rot, F)[:2] for u in hull])
    # Use all filled silhouette pixels so polygon sampling density cannot bias the axis.
    rect = cv2.minAreaRect(xy.astype("float32"))
    box = cv2.boxPoints(rect)
    sides = np.roll(box, -1, axis=0) - box
    length = np.linalg.norm(sides, axis=1)
    ax = sides[length.argmax()] / length.max()
    length_m = length.max()
    a = (xy - xy.mean(0)) @ ax
    perp = np.array([-ax[1], ax[0]])
    across = xy @ perp
    widths = [
        np.ptp(across[a < np.quantile(a, 0.4)]),
        np.ptp(across[a > np.quantile(a, 0.6)]),
    ]
    if widths[0] > widths[1]:
        ax = -ax
    theta = np.arctan2(ax[1], ax[0])
    tilted = False
    if name in dims:
        total, head = dims[name]
        tilted = length_m < 0.79 * total and p[2] > 0.022
        if tilted:
            z = total * 0.48
            foot = ray(uv, min(total, p[2]), eye, rot, F)
            p = foot
            p[2] = z
        else:
            z = head * 0.48
            # Surface projection on a lying part is above its centre.
            center = np.mean(box, axis=0)
            p = ray(
                project(np.r_[center, p[2]], eye, rot, F), z + head * 0.35, eye, rot, F
            )
            p[2] = z
    else:
        tilted = name == "nut" and min(length) / max(length) < 0.69
        z = 0.003 if name == "washer" else (0.025 if tilted else 0.012)
        p = ray(uv, 2 * z, eye, rot, F)
        p[2] = z
    return p, theta, tilted, length_m
