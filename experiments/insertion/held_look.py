"""Measure a gripped bolt from its appearance in the policy's camera images."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

import cv2
import numpy as np

from .geometry import CELL
from .perception import decode_jpeg

_BOX = np.array(list(product((-1., 1.), repeat=3)))
_HEAD_ANGLES = np.arange(6) * (2 * np.pi / 6)
_SHAFT_ANGLES = np.arange(20) * (2 * np.pi / 20)
_ROI_PAD = 15


def _rings(angles, across, other):
    return np.cos(angles)[:, None] * across + np.sin(angles)[:, None] * other


def _bolt_vertices(drawing, tip, axis, roll, reference):
    # The axis points from the threaded tip to the centre of the hex head.
    across = np.cross(axis, reference)
    across /= np.linalg.norm(across)
    other = np.cross(axis, across)
    head = _rings(_HEAD_ANGLES + roll, across, other) * (drawing["across_flats"] / np.sqrt(3))
    shank = _rings(_SHAFT_ANGLES, across, other) * (.5 * drawing["diameter"])
    shoulder = tip + drawing["length"] * axis
    back = shoulder + drawing["head_height"] * axis
    # A small bevel approximates the thread run-out at the end of the shank.
    bevel = tip + .09 * drawing["diameter"] * axis
    return np.vstack((shoulder + head, back + head, tip + .87 * shank, bevel + shank, shoulder + shank))


def _outline(points):
    # Fixed-point coordinates keep subpixel shifts visible to the fit.
    return cv2.convexHull(np.rint(points * 16).astype(np.int32))


def _paint(mask, points):
    cv2.fillConvexPoly(mask, _outline(points), 1, shift=4)


@dataclass
class _View:
    camera: object
    name: str
    origin: np.ndarray
    region: np.ndarray
    foreground: np.ndarray
    weights: np.ndarray
    mass: float

    def match(self, vertices):
        pixels = self.camera.project(vertices) - self.origin
        mask = np.zeros(self.region.shape, np.uint8)
        _paint(mask, pixels[:12])
        _paint(mask, pixels[12:])
        selected = (mask != 0) & self.region
        return float(2. * self.foreground[selected].sum() / (self.weights[selected].sum() + self.mass))


def _prepare_view(camera, name, image, vertices, pads):
    pixels = camera.project(vertices)
    if not np.isfinite(pixels).all():
        return None
    # Crop around the rendered bolt, with room for the full search near the fingers.
    margin = 44 if name == "wrist" else 24
    origin = np.maximum(np.floor(pixels.min(0)).astype(int) - margin, 0)
    end = np.minimum(np.ceil(pixels.max(0)).astype(int) + margin + 1, [camera.w, camera.h])
    if np.any(end <= origin):
        return None
    crop = image[origin[1]:end[1], origin[0]:end[0]].astype(np.int16)
    low, high = crop.min(2), crop.max(2)
    foreground = np.clip((.5 * (high + low) - 86.) / 38., 0., 1.) * (high - low < 38)
    silhouette = np.zeros(crop.shape[:2], np.uint8)
    pixels -= origin
    _paint(silhouette, pixels[:12])
    _paint(silhouette, pixels[12:])
    radius = _ROI_PAD if name == "wrist" else 7
    roi = cv2.dilate(silhouette, np.ones((2 * radius + 1, 2 * radius + 1), np.uint8)) != 0

    # The bright inside of the jaws can otherwise look like the same grey bolt.
    occluders = np.zeros_like(silhouette)
    for pad in pads:
        if name != "wrist" and np.linalg.norm(pad.mean(0) - camera.pos) > np.linalg.norm(
            vertices.mean(0) - camera.pos
        ):
            continue
        points = camera.project(pad) - origin
        if np.isfinite(points).all():
            _paint(occluders, points)
    if name == "wrist":
        occluders = cv2.dilate(occluders, np.ones((5, 5), np.uint8))
    occluded = occluders != 0
    region = roi & ~occluded
    weights = np.ones(foreground.shape)
    if name == "wrist":
        # Priors put the head near the table edge or room background in some views.
        # Give the tip and exposed shank more say in the fit.
        first, last = pixels[:12].mean(0), pixels[12:32].mean(0)
        shaft = last - first
        if shaft @ shaft > 25.:
            y, x = np.ogrid[:crop.shape[0], :crop.shape[1]]
            fraction = ((x - first[0]) * shaft[0] + (y - first[1]) * shaft[1]) / (shaft @ shaft)
            weights = .35 + np.clip(fraction, 0., 1.)
    foreground *= region * weights
    mass = float(foreground.sum())
    if mass < (45 if name == "wrist" else 24):
        return None
    return _View(camera, name, origin, region, foreground, weights, mass)


def _search(score, starts, steps):
    """Run a bounded pattern search on the pixel overlap objective."""
    best = (-np.inf, None)
    for start in starts:
        position = start.copy()
        value = score(position)
        for scale in (1., .5, .25, .125):
            for step in np.diag(scale * steps):
                for sign in (1., -1.):
                    candidate = position + sign * step
                    trial = score(candidate)
                    if trial > value:
                        position, value = candidate, trial
        if value > best[0]:
            best = value, position
    return best


def fit_held_bolt(drawing, images, cameras, grip, rotation, pad_size, pad_gap, tip, axis):
    """Fit in tool coordinates and return ((head_xyz, tip_xyz), diagnostics) in world coordinates."""
    diagnostics = {"accepted": False, "used_views": [],
                   "prior_tip_xyz": (grip + rotation @ tip).tolist(),
                   "prior_axis_xyz": (rotation @ axis).tolist()}
    world_tip, world_axis = grip + rotation @ tip, rotation @ axis
    roll_reference = rotation[:, 1]
    vertices = _bolt_vertices(drawing, world_tip, world_axis, 0., roll_reference)
    pad_offsets = _BOX * pad_size
    pads = [grip + (pad_offsets + [0., sign * pad_gap, 0.]) @ rotation.T for sign in (-1., 1.)]
    views = {name: _prepare_view(camera, name, images[name], vertices, pads)
             for name, camera in cameras.items() if name in images}
    wrist = views.get("wrist")
    if wrist is None:
        diagnostics["reason"] = "no-wrist-silhouette"
        return None, diagnostics

    # Natural search directions are horizontal, vertical and depth in the exact wrist view.
    basis = rotation.T @ wrist.camera.rot
    tangent = np.eye(3)[np.argsort(np.abs(axis))[:2]]
    distance = drawing["length"] + .5 * drawing["head_height"]

    def estimate(params):
        end = tip + basis @ (params[:3] * [.004, .004, .006])
        direction = axis + (.06 * params[3:5]) @ tangent
        direction /= np.linalg.norm(direction)
        return end, direction

    def silhouette(params, end, direction):
        return _bolt_vertices(drawing, grip + rotation @ end, rotation @ direction,
                              .30 * params[5], roll_reference)

    def score(params, side_views):
        end, direction = estimate(params)
        if np.linalg.norm(end - tip) > .018 or np.linalg.norm(direction - axis) > .26:
            return -1.
        vertices = silhouette(params, end, direction)
        merit = wrist.match(vertices)
        if side_views:
            merit = .80 * merit + .20 * np.mean([view.match(vertices) for view in side_views])
        # The shank passes through the gripper's closing midplane near the pads.
        centre_y = end[1] - end[0] * direction[1] / direction[0] if abs(direction[0]) > .5 else end[1]
        depth_weight = .012 if side_views else .024
        return merit - .006 * np.linalg.norm(params[:2]) - depth_weight * abs(params[2]) - (
            .006 * np.linalg.norm(params[3:5]) + .015 * (centre_y / .003) ** 2
        )

    starts = [np.array([u, v, z, 0., 0., 0.])
              for u, v, z in product((-.9, 0., .9), (-.8, .8), (-.8, .8))]
    zero = np.zeros(6)
    _, best = _search(lambda params: score(params, ()), [zero, *starts], np.ones(6))
    wrist_end, wrist_axis = estimate(best)
    wrist_vertices = silhouette(best, wrist_end, wrist_axis)
    wrist_overlap = wrist.match(wrist_vertices)
    side_views = [view for name, view in views.items()
                  if name != "wrist" and view is not None and view.match(wrist_vertices) >= .47]
    if side_views:
        _, best = _search(lambda params: score(params, side_views), [best, zero], np.ones(6))

    end, direction = estimate(best)
    choice = silhouette(best, end, direction)
    before = score(zero, side_views)
    after = score(best, side_views)
    diagnostics.update({"used_views": ["wrist", *(view.name for view in side_views)],
                        "overlap": {view.name: round(view.match(choice), 4) for view in (wrist, *side_views)},
                        "before": round(before, 4), "after": round(after, 4)})
    if wrist.match(choice) < .66 or wrist_overlap - wrist.match(choice) > .055 or after - before < .010:
        diagnostics["reason"] = "weak-fit"
        return None, diagnostics
    tip_xyz = grip + rotation @ end
    head_xyz = tip_xyz + distance * (rotation @ direction)
    diagnostics.update({"accepted": True, "tip_xyz": tip_xyz.tolist(), "head_xyz": head_xyz.tolist()})
    return (head_xyz, tip_xyz), diagnostics


class HeldBoltLook:
    """Bridge the plan's two-argument measurement hook to the current observation."""

    def __init__(self, part_id, observation, sides):
        self.drawing = CELL["parts"][part_id]
        self.observation = observation
        self.sides = sides
        self.prior = None
        self.diagnostics = None

    def set_prior(self, tip, axis, opening):
        self.prior = (tip, axis, opening)

    def __call__(self, kin, q):
        obs = self.observation()
        if obs is None or self.prior is None:
            return None
        images = obs.get("images", {})
        opening = float(obs["proprio"]["gripper"])
        if "wrist" not in images or not .08 < opening < .48:
            self.diagnostics = {"accepted": False, "reason": "no-wrist-or-open-grasp"}
            return None
        tip, axis, nominal_opening = self.prior
        wrist = kin.wrist_camera(q)
        grip = kin.grip_point(nominal_opening)
        rotation = kin.rotation()
        actual_grip = kin.grip_point(opening)
        # The planner uses a size-specific opening as its tool origin. The projected pads
        # follow measured opening, so move into that origin for the fit and report world XYZ.
        tip = tip + rotation.T @ (grip - actual_grip)
        pad_size = kin.model.geom_size[kin.pads[0]][[0, 2, 1]]
        pad_gap = .5 * self.drawing["diameter"] + pad_size[1]
        cameras = {"wrist": wrist, **self.sides}
        views = {name: decode_jpeg(images[name]) for name in cameras if name in images}
        result, self.diagnostics = fit_held_bolt(self.drawing, views, cameras, actual_grip,
                                                 rotation, pad_size, pad_gap, tip, axis)
        return result
