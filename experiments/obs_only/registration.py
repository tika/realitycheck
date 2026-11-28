"""Fit public fixture and nut drawings against edges in a metric wrist view."""

import cv2
import numpy as np
from motion import project, SPEC


def metric(img, eye, rot, z, center, width, height, scale):
    matrix = np.array(
        [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], np.float32
    )
    xyz = np.column_stack(
        (center + (matrix - [width / 2, height / 2]) * scale, np.full(4, z))
    )
    image = project(xyz, eye, rot, SPEC["focal"]).astype("float32")
    return cv2.warpPerspective(
        img, cv2.getPerspectiveTransform(image, matrix), (width, height)
    )


def rotate(points, angle):
    c, s = np.cos(angle), np.sin(angle)
    return points @ np.array([[c, s], [-s, c]])


def match(im, lines, angles, scale, limit, edge=False):
    grey = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(grey, (3, 3), 0), 25, 65)
    if edge:
        edges |= cv2.Canny(im[:, :, 2], 20, 60)
    closeness = np.maximum(
        0, 6 - cv2.distanceTransform(255 - edges, cv2.DIST_L2, 5)
    ).astype("float32")
    best = None
    h, w = grey.shape
    for angle in angles:
        pts = [
            np.rint(rotate(poly, angle) / scale + [w // 2, h // 2]).astype("int32")
            for poly in lines
        ]
        mask = np.zeros((h, w), np.uint8)
        cv2.polylines(mask, pts, True, 1, 1)
        x, y, bw, bh = cv2.boundingRect(mask)
        # Search for the model translation within the initial location uncertainty.
        dx = min(limit, x, w - x - bw)
        dy = min(limit, y, h - y - bh)
        if min(dx, dy) < 0:
            continue
        score = cv2.matchTemplate(
            closeness[y - dy : y + bh + dy, x - dx : x + bw + dx],
            mask[y : y + bh, x : x + bw].astype("float32"),
            cv2.TM_CCORR,
        ) / max(mask.sum(), 1)
        _, v, _, loc = cv2.minMaxLoc(score)
        if best is None or v > best[0]:
            best = v, (np.array(loc) - [dx, dy]) * scale, angle
    return best


def fixture(im, eye, rot):
    origin = np.array([0.594, 0.009])
    view = metric(im, eye, rot, 0.115, origin, 440, 410, 0.001)
    hsv = cv2.cvtColor(view, cv2.COLOR_BGR2HSV)
    if (
        np.count_nonzero(
            (hsv[:, :, 0] > 75) & (hsv[:, :, 0] < 115) & (hsv[:, :, 1] > 70)
        )
        < 1500
    ):
        return None
    block = np.array(
        [[-0.113, -0.123], [0.113, -0.123], [0.113, 0.024], [-0.113, 0.024]]
    )
    lines = [block]
    seats = SPEC["seats"]
    t = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    for name, rad in [("bore_m16", 0.0100), ("bore_m24", 0.0140), ("bore_m30", 0.0175)]:
        lines.append(
            np.array(seats[name]["xy"])
            - origin
            + rad * np.stack((np.cos(t), np.sin(t)), axis=1)
        )
    fit = match(view, lines, np.deg2rad(np.arange(-17, 17.1, 0.75)), 0.001, 50, True)
    quality, shift, yaw = fit
    if quality < 1.55:
        return None
    return {
        k: np.r_[origin + shift + rotate(np.array(v["xy"]) - origin, yaw), v["floor"]]
        for k, v in seats.items()
    }, yaw


def nut(im, eye, rot, pos):
    scale = 0.0006
    view = metric(im, eye, rot, 0.0255, pos[:2], 140, 140, scale)
    theta = np.arange(6) * np.pi / 3 + np.pi / 6
    shape = 0.046 / np.sqrt(3) * np.stack((np.cos(theta), np.sin(theta)), axis=1)
    qual, offset, angle = match(
        view, [shape], np.deg2rad(np.arange(0, 60, 1.5)), scale, 17
    )
    return pos[:2] + offset, angle


def bolt(im, eye, rot, coarse, name, fixture_yaw, near_wall):
    """Match the projected outlines of the bolt head and shaft in the wrist view."""
    small = name == "small_bolt"
    diameter, shaft, head, flats = (
        (0.016, 0.05, 0.010, 0.024) if small else (0.030, 0.10, 0.019, 0.046)
    )
    total = shaft + head
    f = SPEC["focal"]
    h, w = im.shape[:2]
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    edge = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 22, 65)
    dt = np.maximum(0, 4.0 - cv2.distanceTransform(255 - edge, cv2.DIST_L2, 5)).astype(
        "float32"
    )
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    bright = np.clip((gray.astype("float32") - 68) / 64, 0, 1) * np.clip(
        (90.0 - hsv[:, :, 1]) / 40, 0, 1
    )
    t = np.linspace(0, 2 * np.pi, 18, endpoint=False)
    best = None
    attitudes = [("flat", 0.08, 0.0103 if small else 0.0205, np.arange(0, 360, 8))]
    if near_wall:
        attitudes.append(
            (
                "lean",
                -0.84,
                total * 0.52,
                np.rad2deg(fixture_yaw - np.pi / 2) + np.arange(-8, 9, 4),
            )
        )
    if not small:
        attitudes.append(("standing", -1.0, total * 0.5, [0.0]))
    for kind, pitch, z, angles in attitudes:
        p = coarse.copy()
        p[2] = z
        uv = project(p, eye, rot, f)
        lim = 22
        for angle in angles:
            a = np.deg2rad(angle)
            unit = np.array([np.cos(a), np.sin(a), 0])
            axis = np.sqrt(1 - pitch**2) * unit + [0, 0, pitch]
            cross = np.array([-np.sin(a), np.cos(a), 0])
            up = np.cross(axis, cross)
            ring = cross * np.cos(t[:, None]) + up * np.sin(t[:, None])
            polygons = []
            for left, right, rad in [
                (-total / 2, total / 2 - head, diameter / 2),
                (total / 2 - head, total / 2, flats * 0.53),
            ]:
                xyz = np.vstack([p + axis * end + rad * ring for end in (left, right)])
                polygons.append(
                    cv2.convexHull(np.rint(project(xyz, eye, rot, f)).astype(np.int32))
                )
            x, y, bw, bh = cv2.boundingRect(np.vstack(polygons))
            sx = max(0, x - lim)
            sy = max(0, y - lim)
            ex = min(w, x + bw + lim)
            ey = min(h, y + bh + lim)
            if min(ex - sx - bw, ey - sy - bh) < 0:
                continue
            polygons = [c - [x, y] for c in polygons]
            solid = np.zeros((bh, bw), np.uint8)
            for c in polygons:
                cv2.fillPoly(solid, [c.astype("int32")], 1)
            outline = np.zeros_like(solid)
            contours = cv2.findContours(
                solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )[0]
            cv2.drawContours(outline, contours, -1, 1, 1)
            a1 = cv2.matchTemplate(
                dt[sy:ey, sx:ex], outline.astype("float32"), cv2.TM_CCORR
            ) / max(outline.sum(), 1)
            a2 = cv2.matchTemplate(
                bright[sy:ey, sx:ex].astype("float32"),
                solid.astype("float32"),
                cv2.TM_CCORR,
            ) / max(solid.sum(), 1)
            dy, dx = np.indices(a1.shape)
            score = a1 + 1.4 * a2 - 0.008 * np.hypot(dx + sx - x, dy + sy - y)
            _, quality, _, loc = cv2.minMaxLoc(score)
            if best is None or quality > best[0]:
                from motion import ray

                pos = ray(uv + np.array(loc) + [sx - x, sy - y], z, eye, rot, f)
                best = quality, pos, a, kind
    if best is None:
        return coarse, fixture_yaw, False
    _, pos, a, kind = best
    return pos, a, kind != "flat"


def held_tip(im):
    """Locate the exposed M16 shaft end in the wrist image after turning head-up."""
    from motion import OFFSET, MOUNT, ray

    z = 0.131
    tip = np.array([-0.038, 0, z])
    f = SPEC["focal"]
    pix = project(tip, OFFSET, MOUNT, f)
    # The shaft's cap is seen obliquely. Match its rim and the two long silhouette edges.
    t = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    ring = np.column_stack((np.zeros_like(t), 0.008 * np.cos(t), 0.008 * np.sin(t)))
    cap = project(tip + ring, OFFSET, MOUNT, f)
    cylinder = project(tip + ring + [0.022, 0, 0], OFFSET, MOUNT, f)
    pts = np.rint(np.vstack((cap, cylinder))).astype(np.int32)
    x, y, w, h = cv2.boundingRect(pts)
    mask = np.zeros((h, w), np.uint8)
    cv2.polylines(mask, [np.rint(cap - [x, y]).astype("int32")], True, 1, 1)
    for i in [int(np.argmin(cap[:, 0])), int(np.argmax(cap[:, 0]))]:
        cv2.line(
            mask,
            tuple(np.rint(cap[i] - [x, y]).astype(int)),
            tuple(np.rint(cylinder[i] - [x, y]).astype(int)),
            1,
            1,
        )
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 8, 24)
    close = np.maximum(
        0, 3 - cv2.distanceTransform(255 - edges, cv2.DIST_L2, 5)
    ).astype("float32")
    dx, dy = 10, 19
    res = (
        cv2.matchTemplate(
            close[y - dy : y + h + dy, x - dx : x + w + dx],
            mask.astype("float32"),
            cv2.TM_CCORR,
        )
        / mask.sum()
    )
    yy, xx = np.indices(res.shape)
    res -= 0.018 * np.abs(xx - dx) + 0.006 * np.abs(yy - dy)
    _, qual, _, hit = cv2.minMaxLoc(res)
    if qual > 1.15:
        tip = ray(pix + np.array(hit) - [dx, dy], z, OFFSET, MOUNT, f)
    return tip


def held_nut(im):
    from motion import OFFSET, MOUNT

    center = np.zeros(2)
    scale = 0.00055
    view = metric(im, OFFSET, MOUNT, 0.109, center, 142, 142, scale)
    t = np.arange(6) * np.pi / 3 + np.pi / 6
    shape = 0.046 / np.sqrt(3) * np.stack((np.cos(t), np.sin(t)), axis=1)
    t = np.linspace(0, 2 * np.pi, 50)
    hole = 0.014 * np.stack((np.cos(t), np.sin(t)), axis=1)
    quality, offset, angle = match(
        view, [shape, hole], np.deg2rad(np.arange(0, 60, 1.5)), scale, 12
    )
    return np.r_[offset, 0.122], angle
