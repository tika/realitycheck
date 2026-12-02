"""Calibrate the side camera from a fixture registered in the exact wrist view."""

from __future__ import annotations

import io
import math
from dataclasses import dataclass

import numpy as np
from PIL import Image

from insert import fx
from pixel_pick import bp, rotation_about

SEATS = fx.seats_for(fx.FIXTURE_SPEC, fx.FixturePose(0., 0., 0.))
LANDMARKS = tuple(name for name in SEATS if name != "tray")
SEAT_POINTS = np.array([(*SEATS[name].xy, SEATS[name].top_z) for name in LANDMARKS])
ANGLES = np.linspace(0, 2 * np.pi, 80, endpoint=False)
DIRECTIONS = np.column_stack((np.cos(ANGLES), np.sin(ANGLES)))


def project(camera, points):
    local = (points - camera.eye) @ camera.rot
    return np.array([(camera.width - 1) / 2, (camera.height - 1) / 2]) + (
        camera.focal * local[:, :2] / local[:, 2:3] * [-1, 1]
    )


def in_world(points, params):
    x, y, yaw = params
    c, s = math.cos(yaw), math.sin(yaw)
    return points @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + [x, y, 0]


def hull(points):
    """Counterclockwise convex boundary of a 2D point set."""
    ordered = sorted(map(tuple, points))

    def half(sequence):
        edge = []
        for p in sequence:
            while len(edge) >= 2:
                a, b = edge[-2:]
                if (b[0] - a[0]) * (p[1] - a[1]) > (b[1] - a[1]) * (p[0] - a[0]):
                    break
                edge.pop()
            edge.append(p)
        return edge

    return np.array(half(ordered)[:-1] + half(reversed(ordered))[:-1])


def clip_image(poly, width, height):
    """Crop a convex polygon so clipped fixture edges can still constrain the fit."""
    for axis, limit, sign in ((0, -.5, 1), (0, width - .5, -1),
                              (1, -.5, 1), (1, height - .5, -1)):
        if len(poly) == 0:
            return poly
        edge = []
        for a, b in zip(np.roll(poly, 1, axis=0), poly):
            inside_a, inside_b = (a[axis] - limit) * sign >= 0, (b[axis] - limit) * sign >= 0
            if inside_a != inside_b:
                edge.append(a + (b - a) * ((limit - a[axis]) / (b[axis] - a[axis])))
            if inside_b:
                edge.append(b)
        poly = np.asarray(edge)
    return poly


def fixture_vertices(arm):
    """Extract the static fixture mesh envelope in drawing coordinates."""
    model, data = arm.model, arm.data
    geom = model.geom("fixture_body_visual").id
    mesh = model.geom_dataid[geom]
    start = model.mesh_vertadr[mesh]
    points = model.mesh_vert[start:start + model.mesh_vertnum[mesh]]
    points = points @ data.geom_xmat[geom].reshape(3, 3).T + data.geom_xpos[geom]
    origin = fx.NOMINAL_POSE
    local = np.column_stack(([origin.to_local(p) for p in points], points[:, 2]))
    # Use only the perimeter of each horizontal mesh slice. Interior bore vertices cannot
    # contribute to the silhouette; quantization suppresses duplicate mesh vertices.
    local = np.unique(np.round(local, 5), axis=0)
    outer = []
    for z in np.unique(local[:, 2]):
        xy = local[local[:, 2] == z, :2]
        if len(xy) > 2:
            xy = hull(xy)
        outer.extend(np.column_stack((xy, np.full(len(xy), z))))
    return np.asarray(outer)


def observed_support(jpeg, nominal_pixels):
    """Return the cyan fixture silhouette's extents along a set of image directions."""
    with Image.open(io.BytesIO(jpeg)) as image:
        rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
    red, green, blue = rgb.transpose(2, 0, 1)
    cyan = (green - red > 40) & (blue - red > 50) & (blue > .9 * green)
    y, x = np.nonzero(cyan)
    points = np.column_stack((x, y))
    lo, hi = nominal_pixels.min(0) - 55, nominal_pixels.max(0) + 55
    points = points[np.all((points >= lo) & (points <= hi), axis=1)]
    if len(points) < 1000:
        raise ValueError("fixture silhouette is too small")
    # Keep only the extrema of each row before building the hull.
    _, first, count = np.unique(points[:, 1], return_index=True, return_counts=True)
    boundary = hull(points[np.r_[first, first + count - 1]])
    return (boundary @ DIRECTIONS.T).max(axis=0) + .25


def silhouette(camera, points):
    poly = clip_image(hull(project(camera, points)), camera.width, camera.height)
    return (poly @ DIRECTIONS.T).max(axis=0)


def least_squares(residual, size, iterations=18):
    """Small damped Gauss-Newton solve, with parameter scales chosen by the caller."""
    x = np.zeros(size)
    r = residual(x)
    for _ in range(iterations):
        jac = np.column_stack([(residual(x + v) - r) / .001 for v in np.eye(size) * .001])
        delta = np.linalg.solve(jac.T @ jac + .05 * np.eye(size), -jac.T @ r)
        for weight in (1., .5, .25, .125):
            proposal = x + delta * weight
            trial = residual(proposal)
            if trial @ trial < r @ r:
                x, r = proposal, trial
                break
        else:
            break
        if np.linalg.norm(delta) < .001:
            break
    return x


def moved_camera(camera, params):
    eye = np.asarray(camera.eye) + params[:3]
    angle = np.linalg.norm(params[3:])
    rotation = np.asarray(camera.rot)
    if angle:
        rotation = rotation_about(params[3:] / angle, angle) @ rotation
    return bp.Camera(eye, rotation, camera.focal, camera.width, camera.height)


@dataclass(frozen=True)
class Calibration:
    camera: bp.Camera
    fixture: fx.FixturePose
    wrist_residual_px: float
    right_keypoint_residual_px: float


class Calibrator:
    def __init__(self, arm):
        self.arm = arm
        self.vertices = fixture_vertices(arm)
        self.right = arm.pinhole()
        self.wrist_id = arm.model.camera("wrist").id
        self.wrist_focal = (self.right.height / 2) / math.tan(
            math.radians(arm.model.cam_fovy[self.wrist_id]) / 2
        )

    def wrist(self, joints):
        self.arm.set_joints(joints)
        return bp.Camera(self.arm.data.cam_xpos[self.wrist_id].copy(),
                         self.arm.data.cam_xmat[self.wrist_id].reshape(3, 3).copy(),
                         self.wrist_focal)

    def fit(self, wrist, wrist_jpeg, right_jpeg, keypoints):
        pixels = np.array([keypoints[f"fixture.{name}"]["uv"] for name in LANDMARKS])
        scores = np.array([keypoints[f"fixture.{name}"]["score"] for name in LANDMARKS])
        accepted = (scores > .30) & np.isfinite(scores) & np.isfinite(pixels).all(axis=1)
        if np.count_nonzero(accepted) < 4:
            raise ValueError("too few visible fixture seat keypoints")
        pixels, scores = pixels[accepted], scores[accepted]
        seat_points = SEAT_POINTS[accepted]

        # The rigid 2D fit initializes fixture yaw and position in the nominal side-camera frame.
        table = np.array([self.right.at_height(uv, fx.BLOCK_TOP_Z)[:2] for uv in pixels])
        local = seat_points[:, :2]
        cross = (local - local.mean(0)).T @ (table - table.mean(0))
        a, _, b = np.linalg.svd(cross)
        a[:, -1] *= np.linalg.det(a @ b)
        turn = a @ b
        centre = (table - local @ turn).mean(0)
        initial = np.r_[centre, math.atan2(turn[0, 1], turn[0, 0])]
        initial_vertices = in_world(self.vertices, initial)

        # With the wrist pose known, its silhouette breaks the common xy/yaw ambiguity.
        wrist_support = observed_support(wrist_jpeg, project(wrist, initial_vertices))

        def wrist_error(update):
            points = in_world(self.vertices, initial + update * [.01, .01, .05])
            return silhouette(wrist, points) - wrist_support

        update = least_squares(wrist_error, 3)
        fitted = initial + update * [.01, .01, .05]
        rms = float(np.sqrt(np.mean(wrist_error(update) ** 2)))
        if rms > 3.:
            raise ValueError(f"wrist fixture fit residual {rms:.1f} px")
        vertices, seats = (in_world(points, fitted) for points in (self.vertices, seat_points))
        right_support = observed_support(right_jpeg, project(self.right, vertices))

        def right_error(update):
            camera = moved_camera(self.right, update * .01)
            land = (project(camera, seats) - pixels) * np.sqrt(scores[:, None])
            edge = silhouette(camera, vertices) - right_support
            regularizer = .16 * update
            return np.r_[land.ravel(), .35 * edge, regularizer]

        camera = moved_camera(self.right, least_squares(right_error, 6) * .01)
        keypoint_rms = float(np.sqrt(np.mean((project(camera, seats) - pixels) ** 2)))
        return Calibration(camera, fx.FixturePose(*fitted), rms, keypoint_rms)
