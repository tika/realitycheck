"""Fixture registration at lean_stack's wrist survey, for fixture poses outside its training range.

lean_stack reads the two bores off the survey JPEG with a linear model of the cyan blob's shape (stack_pose.npz),
fitted on public-profile scenes (fixture within +-4 cm / +-15 deg of nominal). Past that it saturates: on the
eval profile (+-6 cm / +-35 deg) it under-reads the yaw by 7-22 deg, the bore it gives is 8-43 mm off and the
washer is put down outside the engine's 5 mm centring tolerance (tools/stack_diag.py, natalie/stack-eval).

This module registers the fixture geometrically instead. The survey's wrist camera is exact (joints) and the whole
fixture is in its view at every pose the engine can draw; only the open gripper's left finger hides part of it, at
fixed pixels (the fingers ride with the camera). The drawing's two boxes (block and tray, rc_v1's FixtureRefiner
model) are projected and matched to the cyan silhouette, with the finger's pixels left out of the comparison: a
coarse grid over x, y, yaw (IoU on a 1x raster), then the same IoU on a 3x raster plus the bores' dark-ring
contrast (rc_v1's FixtureRefiner score), walked on shrinking steps.
"""
from __future__ import annotations

import math
import time

import cv2
import numpy as np

from ..rc_v1.fixture_refine import (_CLOSE, _CYAN_HIGH, _CYAN_LOW, _RASTER_SCALE, _RASTER_SHIFT, FixtureRefiner,
                                    _project, _Silhouette)
from ..rc_v1.geometry import CELL, fixture_to_world, keypoint_local3

NOMINAL = CELL["fixture_nominal"]
_COARSE_YAW = np.arange(-40.0, 40.1, 4.0)          # degrees off nominal
_COARSE_XY = np.arange(-0.075, 0.0751, 0.015)      # metres off nominal
# Walk after the coarse grid: (xy step m, yaw step deg); each stage moves to its best neighbour until none is better.
_STAGES = ((.008, 2.0), (.004, 1.0), (.002, .5), (.001, .25), (.0005, .12), (.00025, .06))
_NEIGHBOURS = np.array([o for o in np.ndindex(3, 3, 3) if o != (1, 1, 1)], float) - 1.0
MIN_IOU = 0.88
# The open gripper in the survey view (640 x 360; gripper open, as lean_stack's survey commands): pixels where the
# true fixture's projection was not cyan in 32 survey views (16 public + 16 eval scenes, engine ground truth),
# plus the dark finger links, dilated 2 px. Both fingers; only the left one ever overlaps the fixture.
FINGERS = (
    ((476, 245), (477, 253), (486, 264), (490, 265), (490, 269), (497, 279), (489, 305), (491, 315), (475, 354),
     (475, 359), (523, 359), (529, 335), (539, 338), (543, 359), (614, 359), (595, 310), (586, 296), (568, 288),
     (557, 288), (552, 293), (538, 290), (531, 283), (517, 278), (500, 261), (500, 258), (496, 257), (493, 250),
     (485, 245)),
    ((245, 212), (230, 213), (212, 247), (200, 247), (193, 253), (185, 266), (175, 266), (161, 273), (159, 283),
     (161, 284), (162, 292), (150, 294), (145, 289), (132, 289), (127, 293), (121, 294), (115, 300), (106, 359),
     (160, 359), (160, 339), (169, 336), (173, 337), (183, 359), (243, 359), (242, 354), (220, 321), (224, 315),
     (248, 249)),
)


def finger_mask(h: int = 360, w: int = 640) -> np.ndarray:
    mask = np.zeros((h, w), np.uint8)
    for poly in FINGERS:
        cv2.fillPoly(mask, [np.array(poly, np.int32)], 1)
    return mask


def _silhouette(rgb, occluded):
    """The fixture's cyan, as rc_v1's _observe finds it, but every sizeable cyan piece near the largest one is kept
    (the finger can cut the fixture in two). Returns (_Silhouette over a crop, visible-pixel mask of that crop)."""
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    cyan = cv2.morphologyEx(cv2.inRange(hsv, _CYAN_LOW, _CYAN_HIGH), cv2.MORPH_CLOSE, _CLOSE)
    contours, _ = cv2.findContours(cyan, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = [c for c in contours if cv2.contourArea(c) >= 150]
    if not contours:
        return None, None
    main = max(contours, key=cv2.contourArea)
    if cv2.contourArea(main) < 500:
        return None, None
    mx, my, mw, mh = cv2.boundingRect(main)
    keep = []
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if x < mx + mw + 60 and mx < x + w + 60 and y < my + mh + 60 and my < y + h + 60:
            keep.append(c)
    pts = np.concatenate(keep).reshape(-1, 2)
    H, W = cyan.shape
    x0, y0 = np.maximum(pts.min(axis=0) - 45, 0)
    x1, y1 = np.minimum(pts.max(axis=0) + 46, [W, H])
    mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.drawContours(mask, [c - [x0, y0] for c in keep], -1, 1, cv2.FILLED)
    mask[occluded[y0:y1, x0:x1] > 0] = 0
    return _Silhouette(rgb[y0:y1, x0:x1], mask, np.array([x0, y0])), (1 - occluded[y0:y1, x0:x1]).astype(np.uint8)


class SurveyRegistration:
    def __init__(self, kin, refiner: FixtureRefiner | None = None):
        self.kin = kin
        self.refiner = refiner or FixtureRefiner(CELL)
        self.occluded = finger_mask()
        self.last: dict = {}

    def fixture(self, image_bgr: np.ndarray, q):
        """(x, y, yaw) of the fixture from the survey wrist image, or None when the silhouette does not fit."""
        t0 = time.monotonic()
        self.last = {}
        cam = self.kin.wrist_camera(np.asarray(q, float))
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        if rgb.shape != (cam.h, cam.w, 3) or self.occluded.shape != rgb.shape[:2]:
            self.last = {"why": "image size"}
            return None
        sil, visible = _silhouette(rgb, self.occluded)
        if sil is None:
            self.last = {"why": "no cyan silhouette"}
            return None
        boxes, rings = self.refiner.boxes, self.refiner.rings
        mask1 = sil.mask
        area1 = int(mask1.sum())
        canvas1 = np.zeros_like(mask1)

        def coarse_iou(pose):
            uv = _project(boxes, cam, pose)
            if not np.isfinite(uv).all():
                return 0.0
            canvas1.fill(0)
            for corners in uv - sil.origin:
                cv2.fillConvexPoly(canvas1, cv2.convexHull(np.rint(corners).astype(np.int32)), 1)
            inter = int(np.count_nonzero(canvas1 & mask1))
            return inter / max(1, int(np.count_nonzero(canvas1 & visible)) + area1 - inter)

        best, best_iou = None, -1.0
        for dyaw in _COARSE_YAW:
            yaw = NOMINAL["yaw"] + math.radians(dyaw)
            for dx in _COARSE_XY:
                for dy in _COARSE_XY:
                    pose = (NOMINAL["x"] + dx, NOMINAL["y"] + dy, yaw)
                    s = coarse_iou(pose)
                    if s > best_iou:
                        best, best_iou = np.array(pose), s
        if best is None or best_iou < 0.5:
            self.last = {"why": "coarse fit", "coarse_iou": round(best_iou, 3)}
            return None

        # 3x raster, as _Silhouette.iou, with the finger's pixels out of the union.
        visible3 = cv2.resize(visible, (sil.raster.shape[1], sil.raster.shape[0]), interpolation=cv2.INTER_NEAREST)
        canvas3 = sil.canvas

        def fine_iou(uv):
            canvas3.fill(0)
            coords = np.rint(((uv - sil.origin + 0.5) * _RASTER_SCALE - 0.5) * (1 << _RASTER_SHIFT)).astype(np.int32)
            for corners in coords:
                cv2.fillConvexPoly(canvas3, cv2.convexHull(corners), 1, cv2.LINE_8, _RASTER_SHIFT)
            inter = cv2.countNonZero(cv2.bitwise_and(canvas3, sil.raster))
            union = cv2.countNonZero(cv2.bitwise_and(canvas3, visible3)) + sil.area - inter
            return inter / max(union, 1)

        def score(pose):
            uv = _project(boxes, cam, pose)
            if not np.isfinite(uv).all():
                return -1.0, 0.0
            iou = fine_iou(uv)
            return iou + .008 * sil.bore_contrast(_project(rings, cam, pose)), iou

        best_score, iou = score(best)
        evals = 0
        for xy_step, yaw_step in _STAGES:
            step = np.array([xy_step, xy_step, math.radians(yaw_step)])
            for _ in range(12):
                cands = best + _NEIGHBOURS * step
                scored = [score(c) for c in cands]
                evals += len(cands)
                k = int(np.argmax([s for s, _ in scored]))
                if scored[k][0] <= best_score:
                    break
                best, (best_score, iou) = cands[k], scored[k]
        self.last = {"coarse_iou": round(best_iou, 3), "iou": round(iou, 4), "evals": evals,
                     "ms": round(1000 * (time.monotonic() - t0))}
        if iou < MIN_IOU:
            self.last["why"] = "low iou"
            return None
        return tuple(float(v) for v in best)


def bores(pose) -> np.ndarray:
    """World xy of the M24 and M30 bore mouths, in lean_stack's (24, 30) order."""
    return np.stack([fixture_to_world(keypoint_local3(f"bore_m{n}"), *pose)[:2] for n in (24, 30)])
