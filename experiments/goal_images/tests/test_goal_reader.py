"""Tests on recorded scenes: the current and goal pictures of one episode each, with the fixture pose and
cameras the policy computed at its first look (calib.json) and the task file's goals (truth.json).

    uv run --quiet --no-project --python 3.12 --with numpy --with opencv-python-headless --with pytest pytest -q
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import goal_reader as gr  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"
VIEWS = ("wrist", "left", "right")
SCENES = sorted(p.name for p in DATA.iterdir() if (p / "truth.json").is_file())
PARSER_KEYS = {"shape", "size", "near", "seat", "size_mm", "seat_mm", "pose", "on", "on_mm", "ordered"}


def load(name: str) -> dict:
    folder = DATA / name
    calib = json.loads((folder / "calib.json").read_text())
    cams = {}
    for view, c in calib["cameras"].items():
        fovy = math.degrees(2 * math.atan((c["h"] / 2) / c["f"]))
        cams[view] = gr.fd.SimpleCamera(c["pos"], np.asarray(c["rot"]).reshape(3, 3), fovy, c["w"], c["h"])
    return {"now": {v: cv2.imread(str(folder / f"now-{v}.jpg")) for v in VIEWS},
            "goal": {v: cv2.imread(str(folder / f"goal-{v}.jpg")) for v in VIEWS},
            "cameras": cams, "fixture": calib["fixture"], **json.loads((folder / "truth.json").read_text())}


def read(scene: dict, **kwargs) -> list:
    return gr.read_goals(scene["now"], scene["goal"], scene["cameras"], scene["fixture"], **kwargs)


@pytest.fixture(scope="module")
def scenes() -> dict:
    return {name: load(name) for name in SCENES}


@pytest.mark.parametrize("name", SCENES)
def test_reads_the_task_files_goals(scenes, name):
    scene = scenes[name]
    found = sorted(g.key() for g in read(scene))
    assert found == sorted(tuple(g) for g in scene["goals"])


@pytest.mark.parametrize("name", SCENES)
def test_every_goal_says_where_the_part_is_now_and_where_it_goes(scenes, name):
    for g in read(scenes[name]):
        assert g.now_px, "the part's current pixel in at least one view"
        assert g.now_xy is not None and 0.2 < g.now_xy[0] < 1.1 and -0.9 < g.now_xy[1] < 0.8
        assert g.dest_xyz is not None and 0.0 <= g.dest_xyz[2] < 0.2
        assert g.pose in ("lying", "standing", "head_up", "flat")


def test_same_pictures_mean_no_goal(scenes):
    scene = scenes["pair_16_36_nb-3"]
    assert gr.read_goals(scene["now"], scene["now"], scene["cameras"], scene["fixture"]) == []


def test_nothing_is_read_without_a_fixture_pose_or_pictures(scenes):
    scene = scenes["bore_24-1"]
    assert gr.read_goals(scene["now"], scene["goal"], scene["cameras"], None) == []
    assert gr.read_goals({}, {}, scene["cameras"], scene["fixture"]) == []


def test_the_wrist_view_alone_is_enough_for_a_bore(scenes):
    scene = scenes["bore_24-1"]
    goals = gr.read_goals({"wrist": scene["now"]["wrist"]}, {"wrist": scene["goal"]["wrist"]},
                          {"wrist": scene["cameras"]["wrist"]}, scene["fixture"])
    assert [g.key() for g in goals] == [("bolt_m24x70", "bore_m24", "", "")]


def test_washer_goes_over_the_bore_before_the_bolt_whatever_the_hint_says(scenes):
    scene = scenes["stack_24-4"]
    hint = [{"shape": "bolt", "size_mm": 24}, {"shape": "washer", "size_mm": None}]
    kinds = [g.seat_class for g in read(scene, order_hint=hint)]
    assert kinds == ["washer_over_bore", "bolt_through_washer"]


def test_the_instructions_order_is_kept_where_physics_allows(scenes):
    scene = scenes["pair_16_36_nb-3"]
    nut_first = [g.kind for g in read(scene, order_hint=[{"shape": "nut"}, {"shape": "bolt"}])]
    bolt_first = [g.kind for g in read(scene, order_hint=[{"shape": "bolt"}, {"shape": "nut"}])]
    assert nut_first == ["nut", "bolt"] and bolt_first == ["bolt", "nut"]


@pytest.mark.parametrize("name", SCENES)
def test_parser_format_uses_the_parsers_vocabulary(scenes, name):
    for g in read(scenes[name]):
        d = g.as_parser_goal()
        assert set(d) == PARSER_KEYS
        assert d["shape"] in ("bolt", "nut", "washer") and d["seat"] in ("tray", "hole", "pocket", None)
        assert d["pose"] in (None, "standing") and d["on"] in (None, "washer", "bolt")
        assert isinstance(d["size_mm"], int) and d["size"] is None and d["near"] is None
        assert (d["seat"] is None) == (d["on"] == "bolt")


def test_parser_format_of_each_goal_shape(scenes):
    stack = [g.as_parser_goal(True) for g in read(scenes["stack_24-4"])]
    assert (stack[0]["shape"], stack[0]["seat"], stack[0]["seat_mm"], stack[0]["on"]) == ("washer", "hole", 24, None)
    assert (stack[1]["shape"], stack[1]["seat"], stack[1]["seat_mm"], stack[1]["on"], stack[1]["ordered"]) == ("bolt", "hole", 24, "washer", True)
    ring = read(scenes["ring_30-5"])[0].as_parser_goal()
    assert (ring["shape"], ring["seat"], ring["on"], ring["on_mm"]) == ("washer", None, "bolt", 30)
    stand = read(scenes["stand_16-7"])[0].as_parser_goal()
    assert (stand["shape"], stand["size_mm"], stand["seat"], stand["pose"]) == ("bolt", 16, "tray", "standing")


def test_registration_corrects_a_fixture_pose_fitted_from_a_cut_off_view(scenes):
    scene = scenes["bore_24-6"]          # the block is cut by the wrist picture's edge: the given pose is about 1 cm off
    pose, before, after = gr.register_fixture(scene["now"]["wrist"], scene["cameras"]["wrist"], scene["fixture"])
    assert after > before + 0.05 and after > 0.95
    assert 0.005 < math.dist(pose[:2], scene["fixture"][:2]) < 0.05
    good = scenes["bore_24-1"]
    _pose, before, after = gr.register_fixture(good["now"]["wrist"], good["cameras"]["wrist"], good["fixture"])
    assert before > 0.9 and after >= before


def test_recheck_reports_open_seats_until_the_scene_matches_the_goal(scenes):
    scene = scenes["pair_16_36_nb-3"]
    goals = read(scene)
    still = gr.still_open(goals, scene["now"], scene["goal"], scene["cameras"], scene["fixture"])
    assert sorted(g.key() for g in still) == sorted(g.key() for g in goals)
    assert gr.still_open(goals, scene["goal"], scene["goal"], scene["cameras"], scene["fixture"]) == []


def test_change_masks_separate_arriving_metal_from_leaving_metal():
    table = np.full((120, 160, 3), (40, 50, 60), np.uint8)
    now, goal = table.copy(), table.copy()
    cv2.circle(now, (40, 60), 12, (200, 200, 200), -1)      # a part that leaves
    cv2.circle(goal, (120, 60), 12, (200, 200, 200), -1)    # and where it arrives
    changed, appeared = gr.change_masks(now, goal)
    assert changed[60, 40] and changed[60, 120] and not changed[10, 10]
    assert appeared[60, 120] and not appeared[60, 40]


def test_rays_from_two_views_meet_at_the_part(scenes):
    cams = scenes["bore_24-1"]["cameras"]
    point = np.array([0.7, -0.2, 0.01])
    gap, mid = gr.rays_meet(cams["wrist"], cams["wrist"].project(point), cams["right"], cams["right"].project(point))
    assert gap < 1e-3 and np.allclose(mid, point, atol=2e-3)


def test_describe_is_one_line(scenes):
    text = gr.describe(read(scenes["stack_24-4"]))
    assert text == "washer_m33 -> bore_m24; bolt_m24x70 -> bore_m24 on washer_m33"
    assert gr.describe([]) == "none"


def test_a_part_whose_start_was_not_seen_is_still_read_from_its_outline_in_the_tray(scenes):
    scene, debug = scenes["tray_n24_on_edge-8"], {}
    read(scene, debug=debug)
    views = [v for v in gr.VIEW_ORDER if v in debug["poses"]]
    goals = gr._table_goals([], debug["parts"], debug["appeared"], scene["cameras"], debug["poses"], views, debug["tray"])
    assert [(g.kind, g.size, g.seat, g.now_xy) for g in goals] == [("nut", "m24", "tray", None)]


def test_a_lone_washer_rim_needs_strong_evidence():
    seats = {name: {"head": 0.0, "rim": 0.0, "nut": 0.0, "view": "wrist", "xy": np.zeros(2)} for name in {**gr.BORES, **gr.POCKETS}}
    seats["bore_m30"] = {**seats["bore_m30"], "head": 1.0, "rim": 0.6}
    assert [g.seat_class for g in gr._fixture_goals([], seats)] == ["bore"]
    seats["bore_m30"]["rim"] = 0.9
    assert [g.seat_class for g in gr._fixture_goals([], seats)] == ["washer_over_bore", "bolt_through_washer"]


def test_a_tray_the_block_hides_from_one_side_camera_is_read_from_the_other(scenes):
    scene, debug = scenes["tray_16_lying-17"], {}       # the wrist camera does not see the tray in this episode
    goals = read(scene, debug=debug)
    assert [g.key() for g in goals] == [("bolt_m16x50", "tray", "", "")]
    assert debug["tray"]["view"] != "wrist" and debug["tray"]["blob"] is None     # no outline is measured from the side
