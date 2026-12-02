"""Geometry tests for bolt_strategies: no simulator, no rc_v1 package. Numpy and pytest only.

    uv run --quiet --no-project --python 3.12 --with numpy --with pytest pytest -q experiments/strategies/test_bolt_strategies.py

`FakeKin` stands in for policy/rc_v1/kinematics.Kinematics (the planners only ask it for the tool
frame and the pads' half height) and `PlaneCamera` for geometry.Camera (they only call `to_plane`).
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bolt_strategies as bs  # noqa: E402

M30 = bs.DRAWINGS["bolt_m30x100"]
FIXTURE = (0.594, 0.009, -math.pi / 2)            # the pack's nominal fixture pose: block face at y = -0.116
TRAY = np.array([0.594, 0.0825, 0.004])
EYE = np.array([1.1212, -0.1976, 0.5601])
ROT = np.array([[0.432788910628404, -0.5961487790664806, 0.676239892386292],
                [0.9007377327559063, 0.3167038762562185, -0.29727124239326486],
                [-0.03694990699350614, 0.7377704846236601, 0.6740396252382652]])
FOCAL = 346.5147506987566


class PlaneCamera:
    """The nominal right camera with geometry.Camera's interface: project() and to_plane()."""

    def project(self, point) -> np.ndarray:
        rel = ROT.T @ (np.asarray(point, float) - EYE)
        return np.array([319.5 + FOCAL * rel[0] / -rel[2], 179.5 - FOCAL * rel[1] / -rel[2]])

    def to_plane(self, uv, z: float):
        ray = ROT @ np.array([(uv[0] - 319.5) / FOCAL, (179.5 - uv[1]) / FOCAL, -1.0])
        return None if ray[2] > -1e-6 else EYE + ray * ((z - EYE[2]) / ray[2])


class FakeKin:
    """Tool pointing straight down with the fingers closing along world y, pads 65 mm tall."""

    def set_joints(self, q) -> None:
        self.q = q

    def rotation(self) -> np.ndarray:
        return np.array([[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, -1.0]])

    def pad_half_height(self) -> float:
        return 0.0325


@dataclass
class Part:
    part_id: str
    xy: np.ndarray
    pose: str | None = None
    head_xyz: np.ndarray | None = None
    tip_xyz: np.ndarray | None = None


def standing_points(xy) -> tuple[np.ndarray, np.ndarray]:
    return np.array([*xy, M30.head_z(0.0)]), np.array([*xy, M30.tip_z(0.0)])


def leaning_points(x: float, tilt: float) -> tuple[np.ndarray, np.ndarray]:
    face_y = FIXTURE[1] - bs.FIXTURE_LEAN_FACE_X
    tip_y = face_y - 0.5 * M30.diameter * math.cos(tilt)
    return (np.array([x, tip_y - M30.head_to_tip * math.sin(tilt), M30.head_z(tilt)]), np.array([x, tip_y, M30.tip_z(tilt)]))


def resolved(stage, log=()):
    """A stage's target and rotation, calling them like the rc_v1 runner does when they are lazy."""
    target = stage.target(None, None, list(log)) if callable(stage.target) else stage.target
    rotation = stage.rotation(None, None, list(log)) if callable(stage.rotation) else stage.rotation
    return np.asarray(target, float), np.asarray(rotation, float)


def test_lean_face_follows_the_fixture_pose() -> None:
    face = bs.lean_face_of(FIXTURE)
    assert np.allclose(face.point, (0.594, -0.116), atol=1e-9)
    assert np.allclose(face.inward, (0.0, 1.0), atol=1e-9)
    turned = bs.lean_face_of((0.6, 0.0, 0.0))
    assert np.allclose(turned.point, (0.725, 0.0)) and np.allclose(turned.inward, (-1.0, 0.0))


@pytest.mark.parametrize("xy", [(0.60, -0.31), (0.66, -0.36), (0.71, -0.42)])
def test_classify_standing_from_a_geometry_camera(xy) -> None:
    camera = PlaneCamera()
    head, tip = standing_points(xy)
    pose = bs.classify_bolt_pose(camera, camera.project(head), camera.project(tip), "bolt_m30x100", FIXTURE)
    assert pose.pose == bs.STANDING
    assert np.allclose(pose.head, head, atol=1e-6) and np.allclose(pose.tip, tip, atol=1e-6)


@pytest.mark.parametrize("tilt_deg", [29.5, 32.0, 34.5])
def test_classify_leaning_recovers_head_tip_and_tilt(tilt_deg: float) -> None:
    camera = PlaneCamera()
    head, tip = leaning_points(0.62, math.radians(tilt_deg))
    pose = bs.classify_bolt_pose(camera, camera.project(head), camera.project(tip), "bolt_m30x100", FIXTURE)
    assert pose.pose == bs.LEANING
    assert math.degrees(pose.tilt) == pytest.approx(tilt_deg, abs=0.01)
    assert np.allclose(pose.head, head, atol=1e-5) and np.allclose(pose.tip, tip, atol=1e-5)


def test_classify_lying_and_refuse_unknown_parts() -> None:
    camera = PlaneCamera()
    head_z, tip_z = M30.lying_heights
    run = math.sqrt(M30.head_to_tip ** 2 - (head_z - tip_z) ** 2)
    head, tip = np.array([0.62, -0.30, head_z]), np.array([0.62 + run, -0.30, tip_z])
    assert bs.classify_bolt_pose(camera, camera.project(head), camera.project(tip), "bolt_m30x100", FIXTURE).pose == bs.LYING
    with pytest.raises(ValueError, match="no bolt drawing"):
        bs.classify_bolt_pose(camera, (10, 10), (50, 50), "washer_m33", FIXTURE)


def test_with_pose_copies_the_estimate_and_fills_the_fields() -> None:
    camera = PlaneCamera()
    head, tip = standing_points((0.63, -0.34))
    pose = bs.classify_bolt_pose(camera, camera.project(head), camera.project(tip), "bolt_m30x100", FIXTURE)
    part = Part("bolt_m30x100", np.array([0.0, 0.0]))
    filled = bs.with_pose(part, pose)
    assert part.pose is None and filled.pose == bs.STANDING
    assert np.allclose(filled.head_xyz, head, atol=1e-6) and np.allclose(filled.tip_xyz, tip, atol=1e-6)


def test_holding_reads_the_closed_gripper() -> None:
    assert bs.holding(0.26) and bs.holding(0.40)
    assert not bs.holding(0.07) and not bs.holding(0.99)


def test_standing_grasp_is_tipped_and_closes_along_the_line_of_sight() -> None:
    grasp = bs.standing_grasp(FakeKin(), np.zeros(6), Part("bolt_m30x100", np.array([0.65, -0.36])))
    rotation = grasp["rotation"]
    assert np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-9) and np.linalg.det(rotation) == pytest.approx(1.0)
    assert np.allclose(grasp["point"], [0.65, -0.36, 0.085], atol=2e-4)                    # M30x100: pads' top just under the tip
    line_of_sight = np.array([0.65, -0.36]) - np.asarray(bs.RIGHT_CAMERA_XY)
    line_of_sight /= np.linalg.norm(line_of_sight)
    assert abs(float(rotation[:2, 1] @ line_of_sight)) == pytest.approx(1.0, abs=1e-9)   # closing axis, horizontal
    assert rotation[2, 1] == pytest.approx(0.0, abs=1e-12)
    assert math.degrees(math.acos(-rotation[2, 2])) == pytest.approx(55.0, abs=1e-6)       # approach axis 55 deg off straight down
    wrist = grasp["point"] - 0.2 * rotation[:, 2]
    assert np.linalg.norm(wrist[:2]) < np.linalg.norm(grasp["point"][:2])                 # the wrist is on the base's side
    assert np.allclose(rotation @ grasp["axis_tool"], [0.0, 0.0, 1.0], atol=1e-9)          # the bolt is upright in the hand
    assert np.allclose(grasp["point"] + rotation @ grasp["head_tool"], [0.65, -0.36, M30.head_z(0.0)], atol=1e-9)


def test_standing_pick_tips_in_place_then_descends_and_lifts_clear_of_the_block() -> None:
    grasp = bs.standing_grasp(FakeKin(), np.zeros(6), Part("bolt_m30x100", np.array([0.65, -0.36])))
    stages = bs.pick_stages(grasp)
    names = [stage.name for stage in stages]
    tips = [f"tip-{i + 1}" for i in range(bs.TIP_STEPS)]
    assert names == ["approach", *tips, "descend", "close", "lift"]
    assert all(stage.ends_on in ("reached", "still", "count") for stage in stages)
    above = stages[0].target
    assert above[2] >= M30.tip_z(0.0) + bs.OVER_PART                                       # pads clear the top of the bolt
    assert np.allclose(stages[0].rotation[:, 2], [0.0, 0.0, -1.0])                         # approach pointing straight down
    tipping = stages[1:1 + bs.TIP_STEPS]
    for stage in tipping:
        assert np.allclose(stage.target, above)                                            # tipping happens in place
    turns = [math.degrees(math.acos(-stage.rotation[2, 2])) for stage in tipping]
    assert turns == pytest.approx([55.0 * (i + 1) / bs.TIP_STEPS for i in range(bs.TIP_STEPS)], abs=1e-6)   # equal small turns
    assert np.allclose(tipping[-1].rotation, grasp["rotation"], atol=1e-9)
    close, lift = stages[-2], stages[-1]
    assert close.gripper == 0.0 and close.ends_on == "still"
    assert lift.name == bs.GRASP_CHECK_AFTER
    assert lift.target[2] - grasp["point"][2] >= bs.BLOCK_TOP_Z + bs.CARRY_CLEARANCE - 1e-9   # the hanging head clears the block


def test_leaning_grasp_closes_along_the_block_and_pinches_mid_shank() -> None:
    head, tip = leaning_points(0.60, math.radians(32.0))
    grasp = bs.leaning_grasp(FakeKin(), np.zeros(6), Part("bolt_m30x100", head[:2], bs.LEANING, head, tip))
    rotation = grasp["rotation"]
    assert np.allclose(rotation[:, 2], [0.0, 0.0, -1.0])                                   # straight down
    assert abs(rotation[0, 1]) == pytest.approx(1.0, abs=1e-9)                             # closing along the face (world x)
    middle = head + 0.5 * (tip - head)
    assert np.allclose(grasp["point"], middle - [0.0, bs.LEAN_BACK_OFF, 0.0], atol=1e-9)
    assert np.allclose(bs.pick_stages(grasp)[0].rotation, rotation)
    assert [stage.name for stage in bs.pick_stages(grasp)] == ["approach", "descend", "close", "lift"]
    axis = rotation @ grasp["axis_tool"]
    assert math.degrees(math.acos(axis[2])) == pytest.approx(32.0, abs=1e-6)               # the bolt hangs as it leaned


def test_a_leaning_plan_without_3d_points_is_refused() -> None:
    with pytest.raises(ValueError, match="head_xyz and tip_xyz"):
        bs.plan_leaning_bolt(FakeKin(), np.zeros(6), Part("bolt_m30x100", np.array([0.6, -0.2])), TRAY, FIXTURE)


@pytest.mark.parametrize("kind", [bs.STANDING, bs.LEANING])
def test_release_tilts_the_bolt_along_the_tray_and_centres_where_it_will_fall(kind: str) -> None:
    if kind == bs.STANDING:
        grasp = bs.standing_grasp(FakeKin(), np.zeros(6), Part("bolt_m30x100", np.array([0.65, -0.36])))
    else:
        head, tip = leaning_points(0.60, math.radians(32.0))
        grasp = bs.leaning_grasp(FakeKin(), np.zeros(6), Part("bolt_m30x100", head[:2], bs.LEANING, head, tip))
    tray_axis = bs.tray_axis_of(FIXTURE)
    assert np.allclose(tray_axis, [1.0, 0.0], atol=1e-9)                                   # nominal: the tray runs along world x
    top, rotation, release = bs.tilted_release(grasp, TRAY, tray_axis)
    assert np.allclose(top[:, 2], [0.0, 0.0, -1.0]) and abs(top[1, 1]) == pytest.approx(1.0)   # closing across the tray
    axis = rotation @ grasp["axis_tool"]
    assert math.degrees(math.acos(axis[2])) == pytest.approx(55.0, abs=1e-6)               # past the 26 degree tip-over angle
    assert abs(axis[1]) < 1e-9                                                             # leaning along the tray, not across it
    head_at_release = release + rotation @ grasp["head_tool"]
    fall = axis[:2] / np.linalg.norm(axis[:2])
    middle_when_flat = head_at_release[:2] + (0.5 * M30.head_to_tip + bs.FALL_SLIDE) * fall   # it slides on as it lands
    assert np.allclose(middle_when_flat, TRAY[:2], atol=1e-9)
    assert head_at_release[2] == pytest.approx(bs.TRAY_FLOOR_Z + bs.RELEASE_GAP + M30.head_z(math.radians(55.0)), abs=1e-9)


def test_place_without_feeling_goes_straight_to_the_release() -> None:
    grasp = bs.standing_grasp(FakeKin(), np.zeros(6), Part("bolt_m30x100", np.array([0.65, -0.36])))
    stages = bs.place_stages(grasp, TRAY, bs.tray_axis_of(FIXTURE), feel=False)
    n = bs.TIP_STEPS
    assert [stage.name for stage in stages] == [*(f"turn-{i + 1}" for i in range(n)), "carry", "lower", "release", "retreat", "wait"]
    _top, rotation, release = bs.tilted_release(grasp, TRAY, bs.tray_axis_of(FIXTURE))
    lower_target, lower_rotation = resolved(stages[n + 1])
    assert np.allclose(lower_target, release) and np.allclose(lower_rotation, rotation)
    assert stages[n + 2].gripper == bs.RELEASE_OPENING and stages[n + 2].ends_on == "count"
    for stage in stages[:n]:
        assert np.allclose(stage.target, [0.65, -0.36, grasp["carry_z"]])                  # the tool turns in place, over the pick


def test_feeling_for_the_block_recentres_the_release_across_the_tray() -> None:
    grasp = bs.standing_grasp(FakeKin(), np.zeros(6), Part("bolt_m30x100", np.array([0.65, -0.36])))
    tray_axis = bs.tray_axis_of(FIXTURE)
    stages = bs.place_stages(grasp, TRAY, tray_axis, feel=True)
    names = [stage.name for stage in stages]
    n = bs.TIP_STEPS
    assert names[n:n + 2] == ["carry", "drop"] and names[n + 2] == "probe-1" and names[-5:] == ["centre", "lower", "release", "retreat", "wait"]
    probes = [stage for stage in stages if stage.name.startswith("probe-")]
    assert len(probes) == bs.PROBE_STAGES and all(stage.limit == 2 and stage.ends_on == "count" for stage in probes)
    _top, _rotation, release = bs.tilted_release(grasp, TRAY, tray_axis)
    drop, _ = resolved(stages[n + 1])
    assert np.allclose(drop, [release[0], release[1] + bs.PROBE_STANDOFF, bs.PROBE_Z])     # beside the middle, away from the block
    # each probing stage aims PROBE_STEP nearer the block (world -y here) than where the last one ended
    target, _ = resolved(probes[0], [{"stage": "drop", "grip_point": drop.tolist()}])
    assert np.allclose(target, drop - [0.0, bs.PROBE_STEP, 0.0])
    # the real block face is 20 mm further from the camera's estimate: the pad stops there
    true_face_y = (TRAY[1] - bs.TRAY_HALF_WIDTH) + 0.020
    stop_y = true_face_y + 0.5 * M30.diameter + bs.PAD_PAST_SHANK

    def ended(name: str, y: float) -> dict:
        return {"stage": name, "grip_point": [release[0], y, bs.PROBE_Z]}

    moving = [ended("drop", drop[1]), ended("probe-1", drop[1] - 0.001), ended("probe-2", drop[1] - 0.007)]
    assert np.allclose(resolved(probes[2], moving)[0], [release[0], drop[1] - 0.007 - bs.PROBE_STEP, bs.PROBE_Z])   # one slow stage is only the start
    slowed = moving + [ended("probe-3", stop_y + 0.0005), ended("probe-4", stop_y + 0.0002)]
    assert resolved(probes[4], slowed)[0][1] == pytest.approx(stop_y + 0.0002 - bs.PROBE_STEP)   # one stage without gain: not yet sure
    met = slowed + [ended("probe-5", stop_y)]
    middle = true_face_y + bs.TRAY_HALF_WIDTH
    assert np.allclose(resolved(probes[5], met)[0], [release[0], middle, bs.PROBE_Z])      # two in a row: no further push, off to the middle
    later = met + [ended("probe-6", stop_y + 0.004), ended("probe-7", stop_y + 0.008)]     # the leftover stages moving away change nothing
    lower, _ = resolved(stages[-4], later)
    assert lower[1] == pytest.approx(middle, abs=1e-9)                                     # the tray's true middle line
    assert lower[0] == pytest.approx(release[0]) and lower[2] == pytest.approx(release[2])
    # a probe that never stopped leaves the estimate alone
    free = [ended("drop", 0.2)] + [ended(f"probe-{i}", 0.2 - 0.006 * i) for i in range(1, 6)]
    assert np.allclose(resolved(stages[-4], free)[0], release)
    # and so does a touch implausibly far from where the block was expected
    far = [ended("drop", stop_y + 0.2), ended("probe-1", stop_y + 0.2), ended("probe-2", stop_y + 0.2)]
    assert np.allclose(resolved(stages[-4], far)[0], release)


def test_standing_grasp_height_follows_the_drawing() -> None:
    half = 0.0325
    reach = half * math.cos(bs.STANDING_GRASP_TILT) + 0.5 * bs.PAD_WIDTH * math.sin(bs.STANDING_GRASP_TILT)
    assert bs.standing_grasp_z(M30, half) == pytest.approx(0.085, abs=2e-4)
    m24 = bs.DRAWINGS["bolt_m24x70"]
    z24 = bs.standing_grasp_z(m24, half)
    assert z24 + reach == pytest.approx(0.085 - bs.PAD_BELOW_TIP)                          # pads' top just under the 85 mm tip
    assert z24 - reach > m24.head_height                                                   # and wholly on the shank
    m16 = bs.DRAWINGS["bolt_m16x50"]
    z16 = bs.standing_grasp_z(m16, half)
    assert z16 - reach == pytest.approx(bs.TABLE_CLEARANCE)                                # short bolt: pads kept off the table
    assert m16.head_height < z16 < m16.length + m16.head_height                            # their middle still on the shank
    stub = bs.BoltDrawing(length=0.02, head_height=0.008, across_flats=0.02, diameter=0.012)
    with pytest.raises(ValueError, match="too short for the tipped pinch"):
        bs.standing_grasp_z(stub, half)


def test_plans_have_the_interface_signature_and_only_runner_stage_kinds() -> None:
    head, tip = leaning_points(0.60, math.radians(32.0))
    plans = [bs.plan_standing_bolt(FakeKin(), np.zeros(6), Part("bolt_m30x100", np.array([0.65, -0.36])), TRAY, FIXTURE),
             bs.plan_leaning_bolt(FakeKin(), np.zeros(6), Part("bolt_m30x100", head[:2], bs.LEANING, head, tip), TRAY, FIXTURE)]
    for stages in plans:
        assert stages[-1].name == "wait" and stages[-1].gripper == 1.0
        assert sum(stage.name == bs.GRASP_CHECK_AFTER for stage in stages) == 1
        for stage in stages:
            assert stage.ends_on in ("reached", "still", "count") and 0.0 <= stage.gripper <= 1.0 and stage.limit > 0


def displaced_tip_pixels(camera: PlaneCamera, xy, offset: float) -> tuple[np.ndarray, np.ndarray]:
    """Head and tip pixels of an M30 standing at `xy`, the tip pixel moved `offset` metres sideways (across
    the line of sight, so the standing misfit is exactly `offset`) as a coarse mask pixel would be."""
    head, tip = standing_points(xy)
    sight = np.array([xy[0], xy[1]]) - EYE[:2]
    across = np.array([-sight[1], sight[0]]) / np.linalg.norm(sight)
    return camera.project(head), camera.project(tip + np.array([*(offset * across), 0.0]))


def test_a_standing_bolt_with_coarse_pixels_is_still_standing_and_lying_is_the_alternative() -> None:
    camera = PlaneCamera()
    head_px, tip_px = displaced_tip_pixels(camera, (0.65, -0.36), 0.016)    # 16 mm off straight: 1.6 times STANDING_FIT
    pose = bs.classify_bolt_pose(camera, head_px, tip_px, "bolt_m30x100", FIXTURE)
    assert pose.fits[bs.STANDING] == pytest.approx(0.016, abs=1e-4)
    assert pose.fits[bs.STANDING] > bs.STANDING_FIT and pose.fits[bs.LYING] > bs.LYING_FIT   # nothing fits exactly
    assert pose.pose == bs.STANDING and pose.alternatives == (bs.LYING,)
    assert pose.tilt == 0.0 and pose.head[2] == pytest.approx(M30.head_z(0.0)) and pose.tip[2] == pytest.approx(M30.tip_z(0.0))


def test_an_exactly_lying_bolt_stays_lying_with_no_alternative() -> None:
    camera = PlaneCamera()
    head_z, tip_z = M30.lying_heights
    run = math.sqrt(M30.head_to_tip ** 2 - (head_z - tip_z) ** 2)
    head, tip = np.array([0.62, -0.30, head_z]), np.array([0.62 + run, -0.30, tip_z])
    pose = bs.classify_bolt_pose(camera, camera.project(head), camera.project(tip), "bolt_m30x100", FIXTURE)
    assert pose.pose == bs.LYING and pose.alternatives == ()
    assert pose.fits[bs.LYING] == pytest.approx(0.0, abs=1e-6) and pose.fits[bs.STANDING] > bs.LOOSE_FIT * bs.STANDING_FIT


def test_pixels_far_from_every_pose_are_refused() -> None:
    camera = PlaneCamera()
    # tip 0.30 m to the side of the head: standing misfit 0.30 m, and the cut points are far further than a bolt apart
    head_px, tip_px = displaced_tip_pixels(camera, (0.65, -0.36), 0.30)
    with pytest.raises(ValueError, match="fit no resting pose"):
        bs.classify_bolt_pose(camera, head_px, tip_px, "bolt_m30x100", FIXTURE)
    near_miss = displaced_tip_pixels(camera, (0.65, -0.36), 2.0 * bs.LOOSE_FIT * bs.STANDING_FIT)
    with pytest.raises(ValueError, match="fit no resting pose"):    # twice the loose limit: still refused
        bs.classify_bolt_pose(camera, *near_miss, "bolt_m30x100", FIXTURE)


# Real lying M30 bolts from experiments/strategies/tune (practice tasks stand_30 and bore_30, public tasks): the
# head and tip pixels the rc_v1 part detector gave on the right camera's start frame, the fixture the policy used,
# and the misfits those pixels give (metres). Each sits outside LYING_FIT; the first also outside 2.5 times it.
RECORDED_LYING = [
    # (name, fixture, head_px, tip_px, lying misfit, standing misfit)
    ("stand_30 seed 9", (0.5843007289601428, -0.014175366092584107, -1.6039457895566294),
     (52.656614514167906, 303.1810871593466), (36.55046090771668, 257.3586146856405), 0.03037, 0.03145),
    ("bore_30 seed 11", (0.6091716648565774, 0.044463513459481394, -1.6905879728035729),
     (64.69034268489115, 298.87073141429664), (48.28990030583006, 256.5045313408097), 0.02195, 0.02903),
]


@pytest.mark.parametrize("name,fixture,head_px,tip_px,lying,standing", RECORDED_LYING, ids=[row[0] for row in RECORDED_LYING])
def test_recorded_lying_bolts_near_the_boundary_stay_lying(name, fixture, head_px, tip_px, lying, standing) -> None:
    pose = bs.classify_bolt_pose(PlaneCamera(), head_px, tip_px, "bolt_m30x100", fixture)
    assert pose.fits[bs.LYING] == pytest.approx(lying, abs=2e-4) and pose.fits[bs.STANDING] == pytest.approx(standing, abs=2e-4)
    assert pose.pose == bs.LYING and pose.alternatives == (bs.STANDING,)
    assert pose.fits[bs.LYING] > bs.LYING_FIT                      # outside the exact tolerance: only the loose one takes it


def test_the_stand_30_seed_9_lying_bolt_needs_a_loose_fit_above_2_5(monkeypatch) -> None:
    name, fixture, head_px, tip_px, lying, _standing = RECORDED_LYING[0]
    assert lying / bs.LYING_FIT > 2.5
    monkeypatch.setattr(bs, "LOOSE_FIT", 2.5)
    with pytest.raises(ValueError, match="fit no resting pose"):
        bs.classify_bolt_pose(PlaneCamera(), head_px, tip_px, "bolt_m30x100", fixture)
