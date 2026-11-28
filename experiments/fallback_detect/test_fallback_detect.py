"""Regression and sanity tests for the classical fallback detector.

    uv run --quiet --no-project --python 3.12 --with numpy --with opencv-python-headless --with pytest \
        pytest -q test_fallback_detect.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fallback_detect as fd  # noqa: E402

DATA = HERE / "tests" / "data"
CASES = json.loads((DATA / "cases.json").read_text())
LABELLED = [c for c in CASES if c["camera"]]
UNLABELLED = [c for c in CASES if not c["camera"]]
TABLE_BGR = (45, 62, 80)      # dark warm brown, like the cell's table
METAL_BGR = (205, 200, 198)   # light bluish grey
MATCH_PX = 40.0


def _nearest_bolt(parts, mid):
    bolts = [p for p in parts if p.kind == "bolt"]
    if not bolts:
        return None
    return min(bolts, key=lambda p: np.linalg.norm(0.5 * (p.head_px + p.tip_px) - mid))


# ------------------------------------------------------------------ recorded frames
@pytest.mark.parametrize("case", LABELLED, ids=[c["image"] for c in LABELLED])
@pytest.mark.parametrize("camera_mode", ["true", "nominal"])
def test_recorded_bolts_found_with_right_size(case, camera_mode):
    img = cv2.imread(str(DATA / case["image"]))
    true_cam = fd.SimpleCamera(case["camera"]["pos"], case["camera"]["rot"], case["camera"]["fovy"])
    parts = fd.find_parts(img, true_cam if camera_mode == "true" else None)
    for b in case["bolts"]:
        head, tip = true_cam.project(np.asarray(b["head"])), true_cam.project(np.asarray(b["tip"]))
        p = _nearest_bolt(parts, 0.5 * (head + tip))
        assert p is not None, f"no bolt found in {case['image']}"
        assert np.linalg.norm(0.5 * (p.head_px + p.tip_px) - 0.5 * (head + tip)) <= MATCH_PX
        assert p.part_id == b["part_id"], f"{case['why']}: {b['part_id']} seen as {p.part_id}"
        assert np.linalg.norm(p.head_px - head) < 8.0 and np.linalg.norm(p.tip_px - tip) < 8.0


@pytest.mark.parametrize("case", LABELLED, ids=[c["image"] for c in LABELLED])
def test_recorded_frames_have_no_extra_bolts(case):
    img = cv2.imread(str(DATA / case["image"]))
    cam = fd.SimpleCamera(case["camera"]["pos"], case["camera"]["rot"], case["camera"]["fovy"])
    bolts = [p for p in fd.find_parts(img, cam) if p.kind == "bolt"]
    assert len(bolts) == len(case["bolts"])


@pytest.mark.parametrize("case", UNLABELLED, ids=[c["image"] for c in UNLABELLED])
def test_hidden_start_frames_show_the_instructed_parts(case):
    img = cv2.imread(str(DATA / case["image"]))
    ids = [p.part_id for p in fd.find_parts(img, None, kit_only=True)]
    for wanted in case["expect_ids"]:
        assert wanted in ids, f"{case['why']}: {wanted} missing from {ids}"


def test_washer_cut_by_the_border_is_flagged_and_less_confident():
    case = next(c for c in UNLABELLED if c["image"].startswith("ring_30-0"))
    parts = fd.find_parts(cv2.imread(str(DATA / case["image"])), None)
    washer = next(p for p in parts if p.part_id == "washer_m33")
    assert washer.truncated and washer.conf < 0.75
    assert washer.head_px is None and washer.tip_px is None


# ------------------------------------------------------------------ synthetic scenes
def _table() -> np.ndarray:
    img = np.empty((360, 640, 3), np.uint8)
    img[:] = TABLE_BGR
    return img


def _paint(img, cam, solids, at_xy, colour=METAL_BGR) -> None:
    move = np.array([at_xy[0], at_xy[1], 0.0])
    for s in solids:
        hull = cv2.convexHull(cam.project(s + move).astype(np.float32)).reshape(-1, 2)
        cv2.fillConvexPoly(img, np.round(hull).astype(np.int32), colour)


def _lying_axis(size: str, yaw: float) -> np.ndarray:
    _, d, under, hh, af = fd.BOLTS[size]
    tilt = math.atan2(0.5 * (af - d), under + 0.5 * hh)
    return np.array([math.cos(yaw) * math.cos(tilt), math.sin(yaw) * math.cos(tilt), math.sin(tilt)])


@pytest.mark.parametrize("size", ["m16", "m24", "m30"])
@pytest.mark.parametrize("yaw_deg", [0, 50, 100, 150, 220, 300])
def test_synthetic_lying_bolt_size_and_head_end(size, yaw_deg):
    cam = fd.nominal_right_camera()
    img = _table()
    solids, head, tip = fd.bolt_model(size, _lying_axis(size, math.radians(yaw_deg)))
    at = (0.62, -0.30)
    _paint(img, cam, solids, at)
    parts = fd.find_parts(img, cam)
    assert len(parts) == 1
    p = parts[0]
    assert (p.kind, p.size) == ("bolt", size)
    move = np.array([at[0], at[1], 0.0])
    assert np.linalg.norm(p.head_px - cam.project(head + move)) < 4.0   # the head is the wider end
    assert np.linalg.norm(p.tip_px - cam.project(tip + move)) < 4.0
    from_tip, com = fd.BOLT_FRAME[size]                                 # xy is the centre of mass, as the policy assumes
    centre = tip + move + (from_tip + com) * (head - tip) / np.linalg.norm(head - tip)
    assert p.xy is not None and np.linalg.norm(p.xy - centre[:2]) < 0.006


@pytest.mark.parametrize("size", ["m16", "m24", "m30"])
def test_synthetic_standing_bolt(size):
    cam = fd.nominal_right_camera()
    img = _table()
    solids, _, _ = fd.bolt_model(size, np.array([0.0, 0.0, -1.0]))   # tip up, standing on its head
    _paint(img, cam, solids, (0.60, -0.35))
    parts = fd.find_parts(img, cam)
    assert [(p.kind, p.size, p.pose) for p in parts] == [("bolt", size, "standing")]
    assert parts[0].head_px[1] > parts[0].tip_px[1]                  # head lower in the image


@pytest.mark.parametrize("size", ["m24", "m30", "m36"])
def test_synthetic_flat_nut(size):
    cam = fd.nominal_right_camera()
    img = _table()
    _, af, thick = fd.NUTS[size]
    _paint(img, cam, fd.disc_model(0.54 * af, thick), (0.60, -0.30))
    parts = fd.find_parts(img, cam)
    assert [(p.kind, p.size) for p in parts] == [("nut", size)]


def test_synthetic_washer_is_a_ring():
    cam = fd.nominal_right_camera()
    img = _table()
    _paint(img, cam, fd.disc_model(0.030, 0.005), (0.60, -0.30))
    _paint(img, cam, fd.disc_model(0.017, 0.005), (0.60, -0.30), TABLE_BGR)   # the hole shows the table
    parts = fd.find_parts(img, cam)
    assert [(p.kind, p.size) for p in parts] == [("washer", "m33")]


def test_empty_table_and_out_of_workspace_blob_give_nothing():
    cam = fd.nominal_right_camera()
    assert fd.find_parts(_table(), cam) == []
    img = _table()
    cv2.rectangle(img, (20, 10), (70, 30), METAL_BGR, -1)            # bright grey, but up in the room
    assert fd.find_parts(img, cam) == []


def test_white_print_on_the_cyan_fixture_is_not_a_part():
    cam = fd.nominal_right_camera()
    img = _table()
    cv2.rectangle(img, (250, 140), (390, 240), (230, 200, 60), -1)   # cyan block (BGR)
    cv2.putText(img, "REALITY", (270, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2)
    assert fd.find_parts(img, cam) == []


def test_kit_only_drops_decoys():
    cam = fd.nominal_right_camera()
    img = _table()
    _, af, thick = fd.NUTS["m12"]
    _paint(img, cam, fd.disc_model(0.54 * af, thick), (0.60, -0.30))
    assert [p.part_id for p in fd.find_parts(img, cam)] == ["nut_m12"]
    assert fd.find_parts(img, cam, kit_only=True) == []


def test_axis_candidates_project_along_the_blob_axis():
    cam = fd.nominal_right_camera()
    centre, axis = np.array([200.0, 250.0]), np.array([0.8, 0.6])
    base = cam.to_plane(centre, 0.01)
    for elevation in (0.08, -math.radians(50)):
        for a in fd.axis_candidates(cam, centre, axis, elevation):
            assert abs(np.linalg.norm(a) - 1.0) < 1e-9 and abs(a[2] - math.sin(elevation)) < 1e-9
            d = cam.project(base + 0.02 * a) - cam.project(base)
            assert abs(d[0] * axis[1] - d[1] * axis[0]) / np.linalg.norm(d) < 0.03   # parallel to the axis


# ------------------------------------------------------------------ world pose of the fitted model (v3)
@pytest.mark.parametrize("case", LABELLED, ids=[c["image"] for c in LABELLED])
def test_recorded_bolts_world_head_and_tip(case):
    """The fitted pose is the answer: head and tip in the world, and the centre the policy grasps at."""
    img = cv2.imread(str(DATA / case["image"]))
    cam = fd.SimpleCamera(case["camera"]["pos"], case["camera"]["rot"], case["camera"]["fovy"])
    parts = fd.find_parts(img, cam, tuple(case["fixture"]))
    for b in case["bolts"]:
        head, tip = np.asarray(b["head"]), np.asarray(b["tip"])
        p = _nearest_bolt(parts, 0.5 * (cam.project(head) + cam.project(tip)))
        truth = "lying" if b["elev_deg"] < 12 else ("standing" if b["elev_deg"] > 78 else "leaning")
        assert p.pose == truth, f"{case['why']}: {truth} seen as {p.pose}"
        limit = 0.020 if truth == "leaning" else 0.008
        assert np.linalg.norm(p.head_xyz - head) < limit and np.linalg.norm(p.tip_xyz - tip) < limit
        axis = (head - tip) / np.linalg.norm(head - tip)
        from_tip, com = fd.BOLT_FRAME[p.size]
        assert np.linalg.norm(p.xy - (tip + (from_tip + com) * axis)[:2]) < 0.008


@pytest.mark.parametrize("size", ["m16", "m24", "m30"])
def test_synthetic_standing_bolt_stands_where_it_was_drawn(size):
    cam = fd.nominal_right_camera()
    img = _table()
    solids, head, tip = fd.bolt_model(size, np.array([0.0, 0.0, -1.0]))
    at = np.array([0.60, -0.35, 0.0])
    _paint(img, cam, solids, at)
    p = fd.find_parts(img, cam)[0]
    assert p.pose == "standing" and p.yaw is None
    assert np.linalg.norm(p.xy - at[:2]) < 0.004                      # its foot, not its mid-height cast on the table
    assert np.linalg.norm(p.head_xyz - (head + at)) < 0.004 and np.linalg.norm(p.tip_xyz - (tip + at)) < 0.004


@pytest.mark.parametrize("yaw_deg", [20, 110, 250])
def test_synthetic_lying_bolt_world_pose(yaw_deg):
    cam = fd.nominal_right_camera()
    img = _table()
    solids, head, tip = fd.bolt_model("m24", _lying_axis("m24", math.radians(yaw_deg)))
    at = np.array([0.62, -0.30, 0.0])
    _paint(img, cam, solids, at)
    p = fd.find_parts(img, cam)[0]
    assert p.pose == "lying"
    assert np.linalg.norm(p.head_xyz - (head + at)) < 0.004 and np.linalg.norm(p.tip_xyz - (tip + at)) < 0.004
    turn = math.atan2(math.sin(p.yaw - math.radians(yaw_deg)), math.cos(p.yaw - math.radians(yaw_deg)))
    assert abs(math.degrees(turn)) < 4.0
    assert np.linalg.norm(p.origin_xyz - (tip + at + fd.BOLT_FRAME["m24"][0] * (head - tip) / np.linalg.norm(head - tip))) < 0.004


def test_synthetic_nut_and_washer_centres():
    cam = fd.nominal_right_camera()
    for at, radius, thick, want in (((0.60, -0.30), 0.54 * 0.046, 0.0256, "nut_m30"), ((0.70, -0.20), 0.030, 0.005, "washer_m33")):
        img = _table()
        _paint(img, cam, fd.disc_model(radius, thick), at)
        if want.startswith("washer"):
            _paint(img, cam, fd.disc_model(0.017, 0.005), at, TABLE_BGR)
        p = fd.find_parts(img, cam)[0]
        assert p.part_id == want and np.linalg.norm(p.xy - np.asarray(at)) < 0.003


def test_lying_bolt_inside_the_block_is_impossible():
    fixture = (0.594, 0.009, -math.pi / 2)
    assert fd.in_block(fixture, (0.594, 0.009)) and not fd.in_block(fixture, (0.594, 0.20))
    assert fd.block_distance(fixture, (0.594, 0.009)) < 0 < fd.block_distance(fixture, (0.594 + 0.115 + 0.01, 0.009))
    assert abs(fd.block_distance(fixture, (0.594 + 0.115 + 0.01, 0.009)) - 0.01) < 1e-9
