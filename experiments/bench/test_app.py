"""Unit tests for the pure parts of the bench app: request validation, scoring, paths, byte ranges.

    uv run --with modal --with pytest pytest /Users/keanu/hackathons/aienginerobot/experiments/bench/test_app.py
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import app as bench  # noqa: E402

GOOD = {"repo_url": "https://github.com/snowcodeer/realitycheck-policy", "ref": "2fcc0893164f693313305f42f430bf84da1f877b",
        "weights_repo": "https://huggingface.co/nfc22/realitycheck-policy", "suite": "public"}


def rows_for(task: str, scores: list[float]) -> list[dict]:
    return [{"task": task, "seed": 900 + index, "score": score, "success": score >= 70} for index, score in enumerate(scores)]


def test_a_good_request_is_normalised() -> None:
    request = bench.validate_request(GOOD)
    assert request["weights_repo"] == "nfc22/realitycheck-policy"
    assert request["weights_revision"] == "main"
    assert request["seeds"] == [900, 901, 902, 903]
    assert request["tasks"] == ["bolt_to_tray", "bolt_and_nut_to_fixture"]


def test_the_full_suite_has_eighteen_tasks_that_all_exist() -> None:
    request = bench.validate_request({**GOOD, "suite": "full", "seeds": 20})
    assert len(request["tasks"]) == 18 and len(request["seeds"]) == 20
    missing = [task for task in bench.STAND_INS if not (bench.TASKS_SRC / f"{task}.json").is_file()]
    assert missing == []


@pytest.mark.parametrize("change", [
    {"repo_url": "https://gitlab.com/a/b"}, {"repo_url": "https://github.com/a/b/c"}, {"repo_url": "https://github.com/a/b\n"},
    {"repo_url": "https://github.com/a/.."}, {"repo_url": "http://github.com/a/b"}, {"repo_url": None},
    {"ref": "--upload-pack=x"}, {"ref": "a..b"}, {"ref": "a b"}, {"ref": ""}, {"ref": "x" * 101}, {"ref": 7},
    {"weights_repo": "https://example.com/a/b"}, {"weights_repo": "a"}, {"weights_repo": "a/b/c"},
    {"weights_revision": "-x"}, {"suite": "hidden"}, {"suite": ["public"]},
    {"seeds": 0}, {"seeds": 21}, {"seeds": True}, {"seeds": "4"}, {"seeds": 2.5},
    {"submitted_by": "x" * 41}, {"submitted_by": "a\nb"}, {"extra": 1},
])
def test_bad_requests_are_refused(change: dict) -> None:
    with pytest.raises(ValueError):
        bench.validate_request({**GOOD, **change})


@pytest.mark.parametrize("body", [None, [], "text", 3])
def test_a_body_that_is_not_an_object_is_refused(body: object) -> None:
    with pytest.raises(ValueError):
        bench.validate_request(body)


def test_round_half_up() -> None:
    assert bench.round2(83.785) == 83.79
    assert bench.round2(0.445) == 0.45


def test_public_suite_reports_public_only_and_no_total() -> None:
    rows = rows_for("bolt_to_tray", [100, 98, 99, 99.84]) + rows_for("bolt_and_nut_to_fixture", [0.45, 0.45, 0.45, 0.45])
    summary = bench.summarise(list(bench.PUBLIC), rows)
    assert summary["tray"] == 99.21 and summary["fixture"] == 0.45
    assert summary["total"] is None and summary["hidden_run"] is False
    assert summary["public_only"] == bench.round2((99.21 + 0.45) / 8)
    assert all(family["state"] == "not run" for family in summary["families"].values())


def test_full_suite_total_uses_the_organisers_weights() -> None:
    suite = list(bench.SUITES["full"])
    rows = rows_for("bolt_to_tray", [80, 80]) + rows_for("bolt_and_nut_to_fixture", [40, 40])
    rows += rows_for("stack_24", [100]) + rows_for("stack_30", [50]) + rows_for("ring_24", [60]) + rows_for("ring_30", [60])
    rows += rows_for("pair_16_30_any", [30]) + rows_for("bore_16", [100])
    summary = bench.summarise(suite, rows)
    assert summary["families"]["stack"]["score"] == 75.0
    assert summary["families"]["ring"]["score"] == 60.0
    assert summary["families"]["stand"]["score"] == 0.0 and summary["families"]["stand"]["state"] == "run"
    assert summary["families"]["pair"]["score"] == 10.0      # one of three pair tasks played: the other two count 0
    assert summary["total"] == bench.round2((80 + 40 + 1.5 * (75 + 60 + 0 + 10)) / 8)
    assert summary["extras"]["bore"]["score"] == bench.round2(100 / 3)      # shown, not in the total


def test_an_empty_run_scores_zero() -> None:
    summary = bench.summarise(list(bench.SUITES["full"]), [])
    assert summary["total"] == 0.0 and summary["public_only"] == 0.0 and summary["tasks"] == {}


@pytest.mark.parametrize("segment", ["..", ".", "a/b", "", "a b", "x" * 81, "a\n"])
def test_unsafe_path_segments_are_refused(segment: str) -> None:
    with pytest.raises(ValueError):
        bench.safe_segment(segment)


def test_media_outside_the_runs_folder_or_of_another_type_is_not_served() -> None:
    assert bench.media_bytes("..", "..", "passwd") is None
    assert bench.media_bytes("r-1", "bolt_to_tray-900", "run.json") is None
    assert bench.media_bytes("r-1", "bolt_to_tray-900", "missing.mp4") is None


def test_byte_ranges() -> None:
    assert bench.byte_range(None, 100) is None
    assert bench.byte_range("bytes=0-", 100) == (0, 99)
    assert bench.byte_range("bytes=10-19", 100) == (10, 19)
    assert bench.byte_range("bytes=90-500", 100) == (90, 99)
    assert bench.byte_range("bytes=-10", 100) == (90, 99)
    assert bench.byte_range("bytes=200-", 100) is None
    assert bench.byte_range("items=0-1", 100) is None


def test_missing_episodes_become_failed_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    run = {"id": "r-1", "tasks": ["bolt_to_tray", "bolt_and_nut_to_fixture"], "seeds": [900, 901]}
    monkeypatch.setattr(bench, "run_rows", lambda run_id: rows_for("bolt_to_tray", [100.0]))
    rows = bench.complete_rows(run, [{"task": "bolt_to_tray"}, RuntimeError("out of memory")])
    assert [(row["task"], row["seed"]) for row in rows] == [("bolt_to_tray", 900), ("bolt_to_tray", 901),
                                                           ("bolt_and_nut_to_fixture", 900), ("bolt_and_nut_to_fixture", 901)]
    assert rows[1]["success"] is False and "no result" in rows[1]["message"]
    assert "out of memory" in rows[2]["message"]


def test_list_entry_and_stalled_state() -> None:
    run = {"id": "r-1", "state": "running", "submitted": 1.0, "expected": 8, "tasks": list(bench.PUBLIC), "seeds": [900],
           "repo_url": "https://github.com/a/b", "commit": "2fcc0893164f", "weights_repo": "a/b", "suite": "public"}
    entry = bench.list_entry(run, rows_for("bolt_to_tray", [100.0]))
    assert entry["state"] == "stalled" and entry["repo"] == "a/b" and entry["commit"] == "2fcc089"
    assert entry["done"] == 1 and entry["total"] is None and entry["tray"] == 100.0 and entry["fixture"] is None
