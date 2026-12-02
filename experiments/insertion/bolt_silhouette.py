"""Fit the kit bolt drawings to the calibrated wrist camera."""

from __future__ import annotations

import io
import math
from itertools import product

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from camera_geometry import hull, project
from insert import UP, fx, orientation, tb
from pixel_pick import bp

HEAD_ANGLES = np.linspace(0, 2 * np.pi, 6, endpoint=False)
SHAFT_ANGLES = np.linspace(0, 2 * np.pi, 14, endpoint=False)


def components(mask):
    """Return the (x, y) pixels of each eight-connected foreground component."""
    runs, parents, previous = [], [], []

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for y, row in enumerate(mask):
        edges = np.flatnonzero(np.diff(row, prepend=False, append=False))
        current = []
        first = 0
        for lo, hi in zip(edges[::2], edges[1::2]):
            index = len(runs)
            runs.append((y, lo, hi))
            parents.append(index)
            current.append((lo, hi, index))
            while first < len(previous) and previous[first][1] < lo:
                first += 1
            for other_lo, _, other_index in previous[first:]:
                if other_lo > hi:
                    break
                parents[root(other_index)] = root(index)
        previous = current

    groups = {}
    for i, run in enumerate(runs):
        groups.setdefault(root(i), []).append(run)
    for group in groups.values():
        if sum(hi - lo for _, lo, hi in group) >= 80:
            yield np.concatenate([
                np.column_stack((np.arange(lo, hi), np.full(hi - lo, y))) for y, lo, hi in group
            ])


def foreground(jpeg):
    """Soft foreground score for neutral grey PLA against the textured table."""
    with Image.open(io.BytesIO(jpeg)) as image:
        rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
    low, high = rgb.min(2), rgb.max(2)
    return np.clip((.5 * (low + high) - 86) / 38, 0, 1) * (high - low < 35)


def shapes(camera, drawing, head, axis, roll=0.):
    """Project the outlines of the hex head and cylindrical shank."""
    across = np.cross(axis, UP)
    length = np.linalg.norm(across)
    across = across / length if length > .01 else np.array([1., 0., 0.])
    other = np.cross(axis, across)

    def ring(angles, radius):
        return radius * (np.cos(angles)[:, None] * across + np.sin(angles)[:, None] * other)

    head_ring = ring(HEAD_ANGLES + roll, drawing.across_flats / np.sqrt(3))
    shaft_ring = ring(SHAFT_ANGLES, .5 * drawing.diameter)
    half_head = .5 * drawing.head_height * axis
    bearing, back = head + half_head, head - half_head
    tip = head + drawing.head_to_tip * axis
    head_shape = np.vstack((back + head_ring, bearing + head_ring))
    shaft_shape = np.vstack((bearing + shaft_ring, tip + shaft_ring))
    pixels = project(camera, np.vstack((head_shape, shaft_shape)))
    return [hull(polygon) for polygon in np.split(pixels, [len(head_shape)])]


def rasterize(polygons, origin, shape):
    mask = Image.new("1", (shape[1], shape[0]))
    draw = ImageDraw.Draw(mask)
    for polygon in polygons:
        draw.polygon(np.rint(polygon - origin).astype(int).ravel().tolist(), fill=1)
    return np.asarray(mask)


def climb(score, start, steps):
    params = start
    merit = score(params)
    for scale in (1., .5, .25, .125):
        for direction in np.diag(steps * scale):
            for candidate in (params + direction, params - direction):
                trial = score(candidate)
                if trial > merit:
                    params, merit = candidate, trial
    return merit, params


class WristBolts:
    def __init__(self, jpeg, camera, fixture):
        self.camera, self.fixture = camera, fixture
        self.fg = foreground(jpeg)
        # The fixed bracket puts the gripper and the robot beneath this band.
        self.fg[205:] = 0
        self.groups = []
        for threshold in (.38, .67):
            mask = Image.fromarray(np.uint8(self.fg > threshold) * 255)
            mask = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
            for pixels in sorted(components(np.asarray(mask) > 0), key=len, reverse=True)[:14]:
                if len(pixels) > 3800:
                    continue
                centre = pixels.mean(0)
                if any(np.linalg.norm(centre - group.mean(0)) < 8 for group in self.groups):
                    continue
                x, y, _ = camera.at_height(centre, .020)
                if tb.SPAWN_X[0] < x < tb.SPAWN_X[1] and tb.SPAWN_Y[0] < y < tb.SPAWN_Y[1]:
                    self.groups.append(pixels)

    def fit(self, part, drawing, side, side_jpeg, hints, other_bolts):
        side_fg = foreground(side_jpeg)
        pixels = np.array([hint["uv"] for hint in hints])
        confidence = np.array([hint["score"] for hint in hints])
        valid = np.isfinite(pixels).all(axis=1) & (confidence >= .2)
        confidence = np.where(valid, np.sqrt(confidence), 0.)
        pixels = np.nan_to_num(pixels)

        def preference(head, axis, roll):
            points = project(side, np.vstack((head, head + drawing.head_to_tip * axis)))
            distances = np.linalg.norm(points - pixels, axis=1)
            agreement = np.sum(confidence * np.exp(-.5 * (distances / 11.) ** 2))
            for pair in other_bolts:
                if np.linalg.norm(points.mean(0) - pair.mean(0)) < 12.:
                    return -.25
            outlines = shapes(side, drawing, head, axis, roll)
            pixels_all = np.vstack(outlines)
            origin = np.maximum(np.floor(pixels_all.min(0)).astype(int) - 5, 0)
            end = np.ceil(pixels_all.max(0)).astype(int) + 6
            crop = side_fg[origin[1]:end[1], origin[0]:end[0]]
            if not crop.size:
                return 0.
            mask = rasterize(outlines, origin, crop.shape)
            nearby = np.asarray(Image.fromarray(mask).convert("L").filter(ImageFilter.MaxFilter(7))) > 0
            ring = nearby & ~mask
            contrast = crop[mask].mean() - crop[ring].mean() if mask.any() and ring.any() else 0.
            return .10 * agreement + .33 * contrast

        fits = [self.fit_kind(part, drawing, kind, preference) for kind in (bp.LYING, bp.STANDING, bp.LEANING)]
        score, pose = max(fits, key=lambda pair: pair[0])
        if pose is None:
            raise ValueError(f"wrist silhouette has weak support ({score:.2f}) for {part.part_id}")
        return pose, score

    def fit_kind(self, part, drawing, kind, preference):
        camera = self.camera
        head_z, tip_z = drawing.lying_heights
        mid_z = .5 * (head_z + tip_z)
        dip = drawing.lying_tilt - np.pi / 2
        face, _, span = fx.lean_face(fx.FIXTURE_SPEC, self.fixture)
        along = (fx.lean_face(fx.FIXTURE_SPEC, self.fixture, .01)[0] - face) / .01

        def lying(params):
            x, y, yaw, roll = params
            axis = np.array([math.cos(yaw) * math.cos(dip), math.sin(yaw) * math.cos(dip), -math.sin(dip)])
            head = np.array([x, y, head_z])
            head[:2] -= .42 * drawing.head_to_tip * axis[:2]
            return head, axis, roll

        def standing(params):
            x, y, roll = params
            return np.array([x, y, .5 * drawing.head_height]), UP, roll

        def leaning(params):
            u, tilt = params
            body, quat = tb.lean_pose(part, self.fixture, fx.FIXTURE_SPEC, u, tilt)
            axis = -orientation(quat)[:, 0]
            return body - axis * part.head_local_x, axis, 0.

        pose, steps = {
            bp.LYING: (lying, np.array([.008, .008, .24, .20])),
            bp.STANDING: (standing, np.array([.008, .008, .30])),
            bp.LEANING: (leaning, np.array([.009, .055])),
        }[kind]
        merit, best, silhouette = -1., None, 0.
        for pixels in self.groups:
            origin = np.maximum(pixels.min(0) - 38, 0)
            end = pixels.max(0) + 39
            crop = self.fg[origin[1]:end[1], origin[0]:end[0]]
            component = np.zeros(crop.shape, dtype=bool)
            x, y = (pixels - origin).T
            component[y, x] = True
            centre = pixels.mean(0)

            def score(params):
                if kind == bp.LEANING and not span[0] <= params[0] <= span[1]:
                    return -1.
                head, axis, roll = pose(params)
                mask = rasterize(shapes(camera, drawing, head, axis, roll + np.pi / 6), origin, crop.shape)
                if mask.sum() < 45:
                    return -1.
                recall = np.count_nonzero(mask & component) / len(pixels)
                return .60 * crop[mask].mean() + .40 * recall

            if kind == bp.LYING:
                _, vectors = np.linalg.eigh(np.cov(pixels.T))
                xy = camera.at_height(centre, mid_z)[:2]
                direction = camera.at_height(centre + 15 * vectors[:, -1], mid_z)[:2] - xy
                yaw = math.atan2(direction[1], direction[0])
                direction /= np.linalg.norm(direction)
                starts = [np.r_[xy + delta * direction, angle, 0.]
                          for angle, delta in product((yaw, yaw + np.pi), (-.011, 0., .011))]
            elif kind == bp.STANDING:
                xy = camera.at_height(centre, .5 * (drawing.length + drawing.head_height))[:2]
                starts = [np.r_[xy, 0.]]
            else:
                guess = camera.at_height(centre, .035)[:2]
                starts = [np.array([(guess - face) @ along, tb.tip_over_angle(part) + math.radians(5)])]

            for start in starts:
                trial, params = climb(score, start, steps)
                if trial < .68:
                    continue
                head, axis, roll = pose(params)
                ranked = trial + preference(head, axis, roll + np.pi / 6)
                if ranked > merit:
                    merit, best, silhouette = ranked, params, trial

        if best is None:
            return merit, None
        head, axis, _ = pose(best)
        tip = head + drawing.head_to_tip * axis
        tilt = math.acos(np.clip(axis[2], -1, 1))
        return merit, bp.BoltPose(kind, head, tip, tilt, 1. - silhouette, {})


def fit_held(views, drawing, grip, rotation, pad_gap, pad_size, tip, axis):
    """Refine a held bolt from its wrist silhouette and, when visible, its side silhouette."""
    head = tip + drawing.head_to_tip * axis
    pad_corners = np.array(list(product((-1., 1.), repeat=3))) * pad_size
    supports = []
    for camera, jpeg, dilation in views:
        endpoints = project(camera, grip + np.vstack((head, tip)) @ rotation.T)
        origin = np.maximum(np.floor(endpoints.min(0)).astype(int) - [57, 39], 0)
        end = np.ceil(endpoints.max(0)).astype(int) + [57, 40]
        fg = foreground(jpeg)[origin[1]:end[1], origin[0]:end[0]]
        if not fg.size:
            break
        pads = [hull(project(camera, grip + (pad_corners + [0, sign * pad_gap, 0]) @ rotation.T))
                for sign in (-1., 1.)]
        pads = rasterize(pads, origin, fg.shape)
        pads = np.asarray(Image.fromarray(pads).convert("L").filter(ImageFilter.MaxFilter(5))) > 0
        prior = rasterize(shapes(camera, drawing, grip + rotation @ head, -rotation @ axis), origin, fg.shape)
        roi = np.asarray(Image.fromarray(prior).convert("L").filter(ImageFilter.MaxFilter(dilation))) > 0
        region = roi & ~pads
        fg *= region
        if fg.sum() < 40:
            break
        supports.append((camera, origin, region, fg, fg.sum()))

    if not supports:
        return None
    minor = np.eye(3)[np.argsort(np.abs(axis))[:2]]
    basis = rotation.T @ np.asarray(views[0][0].rot)[:, [1, 0, 2]]

    def estimate(params):
        end = tip + basis @ (params[:3] * [.005, .002, .004])
        direction = axis + (.045 * params[3:5]) @ minor
        direction /= np.linalg.norm(direction)
        return end, direction, .34 * params[5]

    def agreement(support, head_world, axis_world, roll):
        camera, origin, region, fg, total = support
        mask = rasterize(shapes(camera, drawing, head_world, axis_world, roll), origin, fg.shape) & region
        return 2 * fg[mask].sum() / (mask.sum() + total)

    def score(params):
        end, direction, roll = estimate(params)
        if np.linalg.norm(end - tip) > .012 or np.linalg.norm(direction - axis) > .17:
            return -1.
        head_world = grip + rotation @ (end + drawing.head_to_tip * direction)
        axis_world = -rotation @ direction
        wrist = agreement(supports[0], head_world, axis_world, roll)
        if len(supports) == 2:
            side = agreement(supports[1], head_world, axis_world, roll)
            merit = .65 * wrist + .35 * side
        else:
            merit = wrist
        # The shank should pass between the jaws even if its tip projects outside their gap.
        centre_y = end[1]
        if abs(direction[0]) > .5:
            centre_y -= end[0] * direction[1] / direction[0]
        return merit - .012 * np.linalg.norm(params[:3]) - .006 * np.linalg.norm(params[3:5]) - (
            .006 * (centre_y / .003) ** 2
        )

    before = score(np.zeros(6))
    trials = (climb(score, np.array([x, 0., z, 0., 0., 0.]), np.ones(6))
              for x, z in product((-.75, 0., .75), repeat=2))
    after, params = max(trials, key=lambda pair: pair[0])
    if after < .72:
        return None
    if after - before < .010:
        return tip, axis, before, before
    end, direction, _ = estimate(params)
    return end, direction, before, after
