"""Tests for bolt_pose: a bolt's 3D pose from its head and tip pixels. Pure geometry: numpy and pytest only.

    uv run --quiet --no-project --python 3.12 --with numpy --with pytest pytest -q experiments/pixel_pick/test_bolt_pose.py

The camera below is the pack's nominal right camera, written out so no simulator is needed. Each
test builds a bolt in a known pose, projects its two keypoints, and asks for the pose back.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bolt_pose as bp  # noqa: E402

CAMERA = bp.Camera(
    eye=(1.1212, -0.1976, 0.5601),
    rot=((0.432788910628404, -0.5961487790664806, 0.676239892386292),
         (0.9007377327559063, 0.3167038762562185, -0.29727124239326486),
         (-0.03694990699350614, 0.7377704846236601, 0.6740396252382652)),
    focal=346.5147506987566,
)
M30 = bp.DRAWINGS["bolt_m30x100"]
# The block face a bolt leans on, about where the pack's fixture puts it: the plane y = -0.116, block on the +y side.
FACE = bp.LeanFace(point=(0.60, -0.116), inward=(0.0, 1.0))


def lying(head_xy: tuple[float, float], yaw: float, drawing: bp.BoltDrawing = M30) -> tuple[np.ndarray, np.ndarray]:
    head_z, tip_z = drawing.lying_heights
    run = math.sqrt(drawing.head_to_tip ** 2 - (head_z - tip_z) ** 2)
    head = np.array([*head_xy, head_z])
    return head, np.array([head[0] + run * math.cos(yaw), head[1] + run * math.sin(yaw), tip_z])


def standing(xy: tuple[float, float], drawing: bp.BoltDrawing = M30) -> tuple[np.ndarray, np.ndarray]:
    return np.array([*xy, drawing.head_z(0.0)]), np.array([*xy, drawing.tip_z(0.0)])


def leaning(x: float, tilt: float, drawing: bp.BoltDrawing = M30) -> tuple[np.ndarray, np.ndarray]:
    """Head on the table, tip's rim on FACE: the tip's centre is the shank radius times cos(tilt) off the face."""
    tip_y = FACE.point[1] - 0.5 * drawing.diameter * math.cos(tilt)
    tip = np.array([x, tip_y, drawing.tip_z(tilt)])
    return np.array([x, tip_y - drawing.head_to_tip * math.sin(tilt), drawing.head_z(tilt)]), tip


def pixels(head: np.ndarray, tip: np.ndarray, camera: bp.Camera = CAMERA) -> tuple[np.ndarray, np.ndarray]:
    return camera.project(head), camera.project(tip)


def test_camera_projects_and_cuts_back_to_the_same_point() -> None:
    point = np.array([0.65, -0.33, 0.07])
    back = CAMERA.at_height(CAMERA.project(point), point[2])
    assert np.allclose(back, point, atol=1e-9)


def test_camera_refuses_a_pixel_that_looks_above_the_horizon() -> None:
    with pytest.raises(ValueError, match="does not look down"):
        CAMERA.at_height((320.0, -4000.0), 0.0)


def test_drawing_heights_match_the_part() -> None:
    assert M30.head_to_tip == pytest.approx(0.10935)
    assert M30.head_z(0.0) == pytest.approx(0.00935)           # standing: half the head height
    assert M30.tip_z(0.0) == pytest.approx(0.1187)             # standing: the whole bolt
    head_z, tip_z = M30.lying_heights
    assert tip_z == pytest.approx(0.015, abs=2e-4)             # lying: the shank's radius
    assert head_z == pytest.approx(0.0237, abs=3e-4)           # lying: the head's half width, tipped a little
    assert math.degrees(M30.lying_tilt) == pytest.approx(94.57, abs=0.05)


@pytest.mark.parametrize("yaw_deg", [0, 45, 90, 135, 200, 290])
def test_a_lying_bolt_is_recovered(yaw_deg: int) -> None:
    head, tip = lying((0.62, -0.30), math.radians(yaw_deg))
    pose = bp.reconstruct(CAMERA, *pixels(head, tip), M30, lean_face=FACE)
    assert pose.pose == bp.LYING
    assert np.allclose(pose.head, head, atol=1e-6) and np.allclose(pose.tip, tip, atol=1e-6)
    assert pose.fit < 1e-6


@pytest.mark.parametrize("xy", [(0.60, -0.31), (0.66, -0.36), (0.71, -0.42)])
def test_a_standing_bolt_is_recovered(xy: tuple[float, float]) -> None:
    head, tip = standing(xy)
    pose = bp.reconstruct(CAMERA, *pixels(head, tip), M30, lean_face=FACE)
    assert pose.pose == bp.STANDING
    assert pose.tilt == 0.0
    assert np.allclose(pose.head, head, atol=1e-6) and np.allclose(pose.tip, tip, atol=1e-6)
    assert np.allclose(pose.axis, [0.0, 0.0, 1.0])


@pytest.mark.parametrize("tilt_deg", [29.5, 32.0, 34.5])
@pytest.mark.parametrize("x", [0.53, 0.62, 0.70])
def test_a_leaning_bolt_is_recovered_with_its_tilt(x: float, tilt_deg: float) -> None:
    head, tip = leaning(x, math.radians(tilt_deg))
    pose = bp.reconstruct(CAMERA, *pixels(head, tip), M30, lean_face=FACE)
    assert pose.pose == bp.LEANING
    assert math.degrees(pose.tilt) == pytest.approx(tilt_deg, abs=0.01)
    assert np.allclose(pose.head, head, atol=1e-5) and np.allclose(pose.tip, tip, atol=1e-5)
    assert np.linalg.norm(np.subtract(pose.tip, pose.head)) == pytest.approx(M30.head_to_tip, abs=1e-6)


def test_a_leaning_bolt_is_recovered_without_the_face_when_nothing_else_fits() -> None:
    head, tip = leaning(0.62, math.radians(32.0))
    pose = bp.reconstruct(CAMERA, *pixels(head, tip), M30)
    assert pose.pose == bp.LEANING
    assert math.degrees(pose.tilt) == pytest.approx(32.0, abs=0.01)


def test_a_lean_away_from_the_face_is_not_taken_for_a_leaning_bolt() -> None:
    """The same two pixels, but the block is somewhere else: the solved lean does not rest on it."""
    head, tip = leaning(0.62, math.radians(32.0))
    elsewhere = bp.LeanFace(point=(0.60, 0.20), inward=(0.0, 1.0))
    with pytest.raises(ValueError, match="fit no resting pose"):
        bp.reconstruct(CAMERA, *pixels(head, tip), M30, lean_face=elsewhere)
    sideways = bp.LeanFace(point=(0.62 + 0.0128, -0.2), inward=(1.0, 0.0))
    with pytest.raises(ValueError, match="fit no resting pose"):
        bp.reconstruct(CAMERA, *pixels(head, tip), M30, lean_face=sideways)


def test_lean_accepted_checks_tilt_direction_and_distance() -> None:
    head, tip = leaning(0.62, math.radians(32.0))
    assert bp.lean_accepted(head, tip, math.radians(32.0), FACE)
    assert not bp.lean_accepted(head, tip, math.radians(50.0), FACE)           # too far over to be resting on the block
    assert not bp.lean_accepted(head, tip, math.radians(32.0), bp.LeanFace(FACE.point, (0.0, -1.0)))   # leans the other way
    far = bp.LeanFace((0.60, -0.05), (0.0, 1.0))
    assert not bp.lean_accepted(head, tip, math.radians(32.0), far)            # tip 5 cm short of the face


def test_a_standing_bolt_that_also_looks_like_a_lying_one_lists_lying_as_the_alternative() -> None:
    """Where the camera's line of sight is about 47 degrees down, a standing bolt and a lying one pointing
    away from the lens put their two keypoints on nearly the same pixels. Standing is returned first."""
    found = None
    for x in np.linspace(0.60, 0.74, 57):
        head, tip = standing((float(x), -0.36))
        pose = bp.reconstruct(CAMERA, *pixels(head, tip), M30, lean_face=FACE)
        assert pose.pose == bp.STANDING
        if pose.alternatives:
            found = pose
    assert found is not None, "no standing position in the spawn area also fitted lying"
    assert found.alternatives == (bp.LYING,)
    assert found.fits[bp.LYING] <= bp.LYING_FIT


def test_pixel_noise_of_half_a_pixel_does_not_change_the_pose() -> None:
    rng = np.random.default_rng(7)
    cases = [(bp.LYING, lying((0.62, -0.30), 1.0)), (bp.STANDING, standing((0.63, -0.34))),
             (bp.LEANING, leaning(0.60, math.radians(31.0)))]
    for name, (head, tip) in cases:
        for _ in range(50):
            head_px, tip_px = (pixel + rng.normal(0.0, 0.5, 2) for pixel in pixels(head, tip))
            pose = bp.reconstruct(CAMERA, head_px, tip_px, M30, lean_face=FACE)
            assert pose.pose == name
            assert np.linalg.norm(np.subtract(pose.head, head)) < 0.006


def test_a_camera_moved_like_an_episodes_still_gives_the_right_pose() -> None:
    """The pixels come from a camera 15 mm and 1.5 degrees off; the reconstruction uses the nominal one."""
    angle = math.radians(1.5)
    yaw = np.array([[math.cos(angle), -math.sin(angle), 0.0], [math.sin(angle), math.cos(angle), 0.0], [0.0, 0.0, 1.0]])
    moved = bp.Camera(eye=(CAMERA.eye[0] + 0.015, CAMERA.eye[1] - 0.015, CAMERA.eye[2] + 0.015),
                      rot=tuple(tuple(row) for row in yaw @ np.asarray(CAMERA.rot)), focal=CAMERA.focal)
    for name, (head, tip) in ((bp.LYING, lying((0.62, -0.30), 2.0)), (bp.STANDING, standing((0.61, -0.33))),
                              (bp.LEANING, leaning(0.60, math.radians(31.0)))):
        # The fixture is seen through the same moved camera, so the face is found where the camera puts it.
        seen = [CAMERA.at_height(moved.project([x, FACE.point[1], 0.115]), 0.115)[:2] for x in (0.5, 0.7)]
        along = (seen[1] - seen[0]) / np.linalg.norm(seen[1] - seen[0])
        face = bp.LeanFace(tuple(seen[0]), (-along[1], along[0]))
        pose = bp.reconstruct(CAMERA, *pixels(head, tip, moved), M30, lean_face=face)
        assert pose.pose == name
        assert np.linalg.norm(np.subtract(pose.head, head)) < 0.06     # centimetres off, as measured in the simulator


def test_pixels_that_are_no_resting_bolt_are_refused() -> None:
    head, tip = lying((0.62, -0.30), 1.0)
    half_length = head + 0.5 * (tip - head)
    with pytest.raises(ValueError, match="fit no resting pose"):
        bp.reconstruct(CAMERA, *pixels(head, half_length), M30, lean_face=FACE)


def test_the_smaller_bolts_are_recovered_from_their_own_drawings() -> None:
    for name in ("bolt_m16x50", "bolt_m24x70"):
        drawing = bp.DRAWINGS[name]
        head, tip = standing((0.64, -0.35), drawing)
        assert bp.reconstruct(CAMERA, *pixels(head, tip), drawing, lean_face=FACE).pose == bp.STANDING
        head, tip = lying((0.64, -0.35), 2.5, drawing)
        assert bp.reconstruct(CAMERA, *pixels(head, tip), drawing, lean_face=FACE).pose == bp.LYING


def test_along_walks_the_axis_from_the_head() -> None:
    head, tip = standing((0.63, -0.34))
    pose = bp.reconstruct(CAMERA, *pixels(head, tip), M30)
    assert np.allclose(pose.along(0.05), head + [0.0, 0.0, 0.05], atol=1e-6)
