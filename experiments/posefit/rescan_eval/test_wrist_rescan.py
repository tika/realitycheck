"""Unit tests for policy/posefit/wrist_rescan.py (offline, zero rc_engine dependency)."""
from __future__ import annotations

import numpy as np

from policy.posefit.offline_env import DiscoveredPart
from policy.posefit.wrist_rescan import inventory_mismatches


def _dp(pcls: str, state: str = "lying", xy=(0.6, -0.2), cost: float = 0.05) -> DiscoveredPart:
    rot = np.eye(3)
    if state == "standing":
        # bolt axis (col 0) along +Z
        rot = np.array([[0.0, 0.0, 1.0], [0.0, 1.0, 0.0], [-1.0, 0.0, 0.0]])
    elif state == "leaning":
        c, s = np.cos(0.9), np.sin(0.9)
        rot = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])
    return DiscoveredPart(
        name=f"{pcls}_0",
        part_class=pcls,
        state=state,
        pos=np.array([xy[0], xy[1], 0.02], dtype=float),
        rot=rot,
        cost=cost,
        views_used=["home", "fwd_right"],
        conf=0.9,
    )


def test_healthy_episodes_zero_false_positives() -> None:
    # P1 tray
    assert inventory_mismatches("Place the M16 bolt in the tray.", [_dp("bolt_m16x50")]) == []
    # P2 fixture
    assert inventory_mismatches(
        "Insert the smaller bolt into its matching hole, then seat the nut in its hex pocket.",
        [_dp("bolt_m16x50"), _dp("bolt_m24x70"), _dp("nut_m30", "flat")],
    ) == []
    # H2 stand in tray (bolt starts lying — MUST NOT trigger missing_standing_bolt!)
    assert inventory_mismatches(
        "Stand the M24 bolt on its head in the tray.",
        [_dp("bolt_m24x70", "lying")],
    ) == []
    # H3 ring with standing bolt already found
    assert inventory_mismatches(
        "Fit the washer onto the standing M24x70 bolt.",
        [_dp("washer_m33", "flat"), _dp("bolt_m24x70", "standing"), _dp("bolt_m30x100", "lying")],
    ) == []
    # H1 stack with "over the matching bolt hole" (MUST NOT trigger missing_standing_bolt!)
    assert inventory_mismatches(
        "Seat the washer over the matching bolt hole, then drop the bolt through the washer.",
        [_dp("bolt_m30x100", "lying"), _dp("washer_m33", "flat")],
    ) == []
    # RT10 / RT12 washer over middle hole (middle refers to hole, NOT washer!)
    assert inventory_mismatches(
        "Place the washer flat over the middle-sized hole on the fixture.",
        [_dp("washer_m33", "flat")],
    ) == []
    assert inventory_mismatches(
        "First center the spacer on the middle hole, then thread the M24 bolt through it.",
        [_dp("washer_m33", "flat"), _dp("bolt_m24x70", "lying")],
    ) == []
    # RT14 plain adjective "short bolt" when M16 is already found (MUST NOT trigger comparative!)
    assert inventory_mismatches(
        "Set the short bolt vertically on its hex head in the tray.",
        [_dp("bolt_m16x50", "lying")],
    ) == []


def test_detects_missing_parts_and_mismatches() -> None:
    # jp_pair_11: comparative "smaller bolt" with only 1 bolt found
    m = inventory_mismatches(
        "Put the smaller bolt in its matching hole and the larger nut in its matching hex pocket.",
        [_dp("bolt_m30x100", "lying"), _dp("nut_m36", "flat"), _dp("nut_m30", "flat")],
    )
    assert "comparative_small:bolt" in m

    # jp_stack_10: missing bolt completely
    m = inventory_mismatches(
        "First place the washer flat over the bolt's matching hole, then insert the bolt through the washer into that hole.",
        [_dp("washer_m33", "flat")],
    )
    assert "missing_shape:bolt" in m

    # cal_ring_028 / jl_ring_15: ring task with only a lying decoy bolt
    m = inventory_mismatches(
        "Fit the washer onto the standing M24x70 bolt.",
        [_dp("washer_m33", "flat"), _dp("bolt_m30x100", "lying"), _dp("nut_m24", "flat")],
    )
    assert "missing_standing_bolt" in m
    assert "missing_standing_bolt:m24" in m

    # synth_blind_right / cal_pair_019: M30 nut misread as M36
    m = inventory_mismatches(
        "Insert the M16 bolt into its hole and seat the M30 nut in its hex pocket.",
        [_dp("bolt_m16x50", "lying"), _dp("nut_m36", "flat")],
    )
    assert "missing_size:nut_m30" in m

    # explicit leaning bolt missing
    m = inventory_mismatches(
        "Insert the leaning bolt into its matching hole and seat the M36 nut in its hex pocket.",
        [_dp("bolt_m24x70", "lying"), _dp("nut_m36", "flat")],
    )
    assert "missing_leaning_bolt" in m


if __name__ == "__main__":
    test_healthy_episodes_zero_false_positives()
    test_detects_missing_parts_and_mismatches()
    print("ALL WRIST_RESCAN UNIT TESTS PASS")
