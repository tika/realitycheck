"""Tests for the judged-run prediction helpers in shared.py (pytest)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared  # noqa: E402
from shared import calibration, commit_of, commit_predictions, part_named, pool_points, predict_judged, rank_at  # noqa: E402

DRAWS = 4000
SIX = ("bolt_to_tray", "bolt_and_nut_to_fixture", "stack_16", "ring_24", "stand_30", "pair_16_24_nb")


def test_every_episode_100_on_all_six_gives_exactly_100() -> None:
    result = predict_judged({task: [100.0] * 7 for task in SIX}, best=50.0, draws=DRAWS)
    assert result is not None
    assert result["total"] == {"median": 100.0, "p10": 100.0, "p90": 100.0, "mean": 100.0}
    assert result["partial"] is False and result["missing"] == []
    assert all(task["median"] == 100.0 and task["run"] for task in result["tasks"])
    assert result["p_beat"] == 1.0


def test_only_tray_episodes_total_is_tray_over_eight_and_partial() -> None:
    scores = [0.0, 0.0, 3.5, 72.0, 88.0, 95.5, 101.0, 104.0]
    result = predict_judged({"bolt_to_tray": scores}, draws=DRAWS)
    assert result is not None
    tray = result["tasks"][0]
    for key in ("median", "p10", "p90"):
        assert result["total"][key] == pytest.approx(tray[key] / 8, abs=0.006)
    assert result["total"]["mean"] == pytest.approx(sum(scores) / len(scores) / 8, abs=0.006)
    assert result["partial"] is True
    assert result["missing"] == ["Fixture", "Stack", "Ring", "Stand", "Pair"]
    assert [task["run"] for task in result["tasks"]] == [True, False, False, False, False, False]
    assert all(task["median"] is None and task["n"] == 0 for task in result["tasks"][1:])
    assert result["p_beat"] is None


def test_percentiles_are_ordered_for_every_task_and_the_total() -> None:
    points = {task: [0.0, 2.0, 75.0, 90.0, 104.0][: 2 + index % 4] for index, task in enumerate(SIX)}
    result = predict_judged(points, best=20.0, draws=DRAWS)
    assert result is not None
    for block in [*result["tasks"], result["total"], result["hidden_mean"]]:
        assert block["p10"] <= block["median"] <= block["p90"]
    assert 0.0 <= result["p_beat"] <= 1.0


def test_same_seed_same_answer_and_row_order_does_not_matter() -> None:
    points = {"bolt_to_tray": [0.0, 99.0, 104.0, 12.0], "bolt_and_nut_to_fixture": [0.0, 80.0], "stack_16": [70.0, 0.0]}
    shuffled = {task: list(reversed(values)) for task, values in reversed(list(points.items()))}
    first = predict_judged(points, best=10.0, draws=DRAWS, seed=7)
    assert first == predict_judged(points, best=10.0, draws=DRAWS, seed=7)
    assert first == predict_judged(shuffled, best=10.0, draws=DRAWS, seed=7)
    assert first != predict_judged(points, best=10.0, draws=DRAWS, seed=8)


def test_bootstrap_matches_the_exact_distribution_of_four_repetitions() -> None:
    # half the episodes score 100, half 0: the mean of 4 is 0, 25, 50, 75, 100 with chance 1, 4, 6, 4, 1 in 16
    result = predict_judged({"bolt_to_tray": [0.0, 100.0]}, best=(75.0 - 0.01) / 8, draws=20_000)
    assert result is not None
    tray = result["tasks"][0]
    assert (tray["p10"], tray["median"], tray["p90"]) == (25.0, 50.0, 75.0)
    assert result["p_beat"] == pytest.approx(5 / 16, abs=0.015)
    assert result["total"]["mean"] == 6.25


def test_family_picks_one_task_uniformly_then_four_of_its_episodes() -> None:
    # one stand-in task always 100, the other always 0: a judged hidden task is all or nothing, never 50
    result = predict_judged({"stack_a": [100.0] * 4, "stack_b": [0.0] * 4}, best=0.0, draws=20_000)
    assert result is not None
    stack = result["tasks"][2]
    assert (stack["p10"], stack["p90"], stack["tasks"], stack["n"]) == (0.0, 100.0, 2, 8)
    assert stack["mean"] == 50.0
    assert result["p_beat"] == pytest.approx(0.5, abs=0.015)


def test_large_task_fallback_agrees_with_pair_table(monkeypatch: pytest.MonkeyPatch) -> None:
    points = {"bolt_to_tray": [0.0, 0.0, 100.0, 104.0, 90.0]}
    table = predict_judged(points, draws=20_000)
    monkeypatch.setattr(shared, "PAIR_TABLE_LIMIT", 0)
    direct = predict_judged(points, draws=20_000)
    assert table is not None and direct is not None
    assert direct["tasks"][0]["median"] == pytest.approx(table["tasks"][0]["median"], abs=2.0)
    assert direct["total"]["mean"] == table["total"]["mean"]


def test_no_relevant_tasks_gives_none() -> None:
    assert predict_judged({"tray_16_lying": [100.0]}) is None
    assert predict_judged({}) is None


def test_commit_of_reads_policy_then_folder_name_and_keeps_variants_apart() -> None:
    assert commit_of("85c3dbc", "anything") == "85c3dbc"
    assert commit_of("155205bd01a72e0c6a42caff791629fd55b39324") == "155205b"
    assert commit_of("52b774f+loosefit", "candidate-52b774f-fix-tray") == "52b774f+loosefit"
    assert commit_of("", "modal-policy-v1-fc8b449") == "fc8b449"
    assert commit_of(None, "offline-tray-a") is None
    assert commit_of(None, "defaced-run") is None


def test_pool_keeps_one_score_per_task_and_seed_newest_wins() -> None:
    old = {"bolt_to_tray": {900: 0.0, 901: 50.0}}
    new = {"bolt_to_tray": {901: 100.0, 902: 70.0}, "ring_24": {0: 5.0}}
    assert pool_points([old, new]) == {"bolt_to_tray": [0.0, 100.0, 70.0], "ring_24": [5.0]}


def test_commit_predictions_pool_same_commit_runs_newest_first() -> None:
    runs = [
        {"name": "a-public", "commit": "aaaaaa1", "at": 10, "seed_points": {"bolt_to_tray": {0: 100.0}, "bolt_and_nut_to_fixture": {0: 100.0}}},
        {"name": "a-hidden", "commit": "aaaaaa1", "at": 20, "seed_points": {f"{f}_x": {0: 100.0} for f in ("stack", "ring", "stand", "pair")}},
        {"name": "b", "commit": "bbbbbb2", "at": 30, "seed_points": {"bolt_to_tray": {0: 80.0}}},
        {"name": "no-commit", "commit": None, "at": 40, "seed_points": {"bolt_to_tray": {0: 80.0}}},
    ]
    groups = commit_predictions(runs, best=13.0, draws=DRAWS)
    assert [g["commit"] for g in groups] == ["bbbbbb2", "aaaaaa1"]
    pooled = groups[1]
    assert pooled["runs"] == ["a-hidden", "a-public"] and pooled["newest"] == "a-hidden"
    assert pooled["prediction"]["total"]["median"] == 100.0 and pooled["prediction"]["partial"] is False
    assert groups[0]["prediction"]["partial"] is True


def test_calibration_counts_inside_and_outside_and_skips_tasks_not_run() -> None:
    runs = [{"name": "p", "commit": "abc1234", "at": 1, "seed_points": {
        "bolt_to_tray": {i: (100.0 if i % 2 else 0.0) for i in range(10)},
        "bolt_and_nut_to_fixture": {i: 0.0 for i in range(10)},
    }}]
    groups = commit_predictions(runs, best=None, draws=DRAWS)
    judged = [
        {"id": 5, "state": "scored", "score_total": 13.0, "resolved_commit_sha": "abc1234" + "0" * 33,
         "public_task_scores": {"bolt_to_tray": 104.75, "bolt_and_nut_to_fixture": 0.0},
         "hidden_task_scores": {"1": 0.0, "2": 0.0, "3": 0.0, "4": 0.0}},
        {"id": 6, "state": "scored", "score_total": 1.0, "resolved_commit_sha": "fff0000" + "0" * 33},
        {"id": 7, "state": "running", "score_total": None, "resolved_commit_sha": "abc1234" + "0" * 33},
    ]
    result = calibration(judged, groups)
    assert (result["matched"], result["scored"], result["inside"], result["counted"]) == (1, 2, 1, 2)
    cells = {cell["label"]: cell for cell in result["rows"][0]["cells"]}
    assert cells["Tray"]["inside"] is False and cells["Fixture"]["inside"] is True
    assert cells["Hidden 1 to 4, mean"]["run"] is False and cells["Hidden 1 to 4, mean"]["inside"] is None
    assert cells["Total"]["counted"] is False and cells["Total"]["run"] is False
    assert result["sentence"].startswith("So far 1 of 2 judged task scores")
    assert "Largest miss: run #5 Tray, judged 104.75" in result["sentence"]


def test_calibration_with_no_matches_says_so() -> None:
    result = calibration([{"id": 1, "state": "scored", "score_total": 2.0, "resolved_commit_sha": "1234567"}], [])
    assert result["rows"] == [] and result["counted"] == 0
    assert result["sentence"].startswith("None of our 1 scored judged runs shares a commit")


def test_rank_at_ignores_our_own_row() -> None:
    rows = [{"team": "a", "score": 90.0}, {"team": shared.TEAM, "score": 13.0}, {"team": "b", "score": 40.0}]
    assert rank_at(95.0, rows) == 1
    assert rank_at(50.0, rows) == 2
    assert rank_at(5.0, rows) == 3
    assert rank_at(5.0, []) is None


def test_part_named_reads_instruction_then_logged_goals() -> None:
    assert part_named("Put the bolt in the tray.") == "bolt"
    assert part_named("Pick up the washer and put it in the tray.") == "washer"
    assert part_named("", "goals: [('nut', None, None, 'tray')]") == "nut"
    assert part_named("Put the bolt and the nut in the fixture.") is None
    assert part_named("", "refined pinch by 13 mm") is None
