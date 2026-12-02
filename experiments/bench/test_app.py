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


@pytest.mark.parametrize(("repo_url", "weights_repo"), [
    ("https://github.com/snowcodeer/realitycheck-policy", "https://huggingface.co/nfc22/realitycheck-policy"),
    ("https://github.com/SnowCodeer/realitycheck-policy", "NFC22/realitycheck-policy"),
    ("https://github.com/snowcodeer/realitycheck-policy.git", "nfc22/realitycheck-policy"),
    ("https://github.com/keanucz/x", "keanucz/x"), ("https://github.com/likethemonth/x", "7ika/x"),
    ("https://github.com/Tika/x", "LikeTheMonth/x"),
])
def test_team_owners_are_accepted(repo_url: str, weights_repo: str) -> None:
    bench.check_allowed(repo_url, weights_repo)
    assert bench.validate_request({**GOOD, "repo_url": repo_url, "weights_repo": weights_repo})["repo_url"] == repo_url


@pytest.mark.parametrize("change", [
    {"repo_url": "https://github.com/octocat/Hello-World"}, {"repo_url": "https://github.com/snowcodeer-evil/realitycheck-policy"},
    {"repo_url": "https://github.com/evil-snowcodeer/x"}, {"repo_url": "https://github.com/snowcodeer.git/x"},
    {"repo_url": "https://github.com/snowcodee/x"}, {"repo_url": "https://github.com/snowcodeer_/x"},
    {"repo_url": "https://github.com/octocat/snowcodeer"}, {"repo_url": "https://github.com/snowcodeer/x/../../octocat/y"},
    {"repo_url": "https://github.com/octocat/x/snowcodeer/y"}, {"repo_url": "https://github.com.evil.io/snowcodeer/x"},
    {"repo_url": "https://github.com/snowcodeer@evil.io/x"},
    {"weights_repo": "octocat/model"}, {"weights_repo": "nfc22-evil/model"}, {"weights_repo": "nfc2/model"},
    {"weights_repo": "https://huggingface.co/octocat/nfc22"}, {"weights_repo": "https://huggingface.co/nfc22/x/extra"},
    {"weights_repo": "https://huggingface.co.evil.io/nfc22/x"}, {"weights_repo": "7ika.evil/x"},
])
def test_other_owners_and_look_alikes_are_refused(change: dict) -> None:
    with pytest.raises(ValueError):
        bench.validate_request({**GOOD, **change})
    merged = {**GOOD, **change}
    with pytest.raises(ValueError):
        bench.check_allowed(merged["repo_url"], merged["weights_repo"])


def test_the_refusal_names_the_allowlist() -> None:
    with pytest.raises(ValueError, match="not on the team allowlist"):
        bench.validate_request({**GOOD, "repo_url": "https://github.com/octocat/Hello-World"})


def test_the_orchestrator_checks_the_allowlist_before_it_spawns_anything() -> None:
    source = Path(bench.__file__).read_text(encoding="utf-8")
    body = source[source.index("def orchestrate("):source.index("# ---------------------------------------------------------------- the web API")]
    assert 0 < body.index("check_allowed(") < body.index("ThreadPoolExecutor(max_workers")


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
    outcomes = [{"task": "bolt_to_tray", "error": "", "rejected": 1},
                {"task": "bolt_and_nut_to_fixture", "error": "container failed: out of memory", "rejected": 0}]
    rows = bench.complete_rows(run, outcomes)
    assert [(row["task"], row["seed"]) for row in rows] == [("bolt_to_tray", 900), ("bolt_to_tray", 901),
                                                           ("bolt_and_nut_to_fixture", 900), ("bolt_and_nut_to_fixture", 901)]
    assert rows[1]["success"] is False and "no valid result" in rows[1]["message"] and "1 rejected" in rows[1]["message"]
    assert "out of memory" in rows[2]["message"]


# ---- what a GPU container reports is untrusted: the orchestrator checks it before it touches the volume

REPORTED = {"task": "bolt_to_tray", "seed": 901, "success": True, "score": 98.654, "steps": 233, "done": True, "act_s": 0.31,
            "wall_s": 4.26, "protective_stop": None, "instruction": "Put the bolt in the tray.", "message": "success",
            "backend": "egl", "has_video": True}
MP4 = b"\x00\x00\x00\x20ftypisom" + b"\x00" * 32
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32


def test_a_good_report_is_rebuilt_field_by_field() -> None:
    row = bench.clean_row({**REPORTED, "extra": "x", "path": "../../etc"}, "bolt_to_tray", [900, 901])
    assert row == {"task": "bolt_to_tray", "seed": 901, "success": True, "score": 98.65, "steps": 233, "done": True, "act_s": 0.3,
                   "wall_s": 4.3, "protective_stop": None, "instruction": "Put the bolt in the tray.", "message": "success",
                   "backend": "egl"}


@pytest.mark.parametrize("change", [
    {"task": "bolt_and_nut_to_fixture"}, {"task": "../other-run"}, {"task": None},
    {"seed": 999}, {"seed": "901"}, {"seed": True}, {"seed": 901.0},
    {"score": float("nan")}, {"score": float("inf")}, {"score": -1}, {"score": 1e9}, {"score": "98"}, {"score": None},
    {"steps": -1}, {"steps": 1201}, {"steps": 3.5}, {"steps": True},
    {"act_s": float("inf")}, {"wall_s": -2}, {"wall_s": "4"},
])
def test_bad_reports_are_rejected(change: dict) -> None:
    with pytest.raises(ValueError):
        bench.clean_row({**REPORTED, **change}, "bolt_to_tray", [900, 901])


@pytest.mark.parametrize("payload", [None, [], "row", 3])
def test_a_report_that_is_not_an_object_is_rejected(payload: object) -> None:
    with pytest.raises(ValueError):
        bench.clean_row(payload, "bolt_to_tray", [900])


def test_strings_are_capped_and_loose_values_are_normalised() -> None:
    row = bench.clean_row({**REPORTED, "instruction": "i" * 5000, "message": 7, "backend": "/bin/sh", "success": "yes", "done": 1,
                           "protective_stop": {"limit": "joint:J3", "value": -160.002, "step": 163, "bad": float("nan"),
                                               "nested": {"a": 1}, "long": "x" * 999}}, "bolt_to_tray", [901])
    assert len(row["instruction"]) == bench.TEXT_CAP and row["message"] == "" and row["backend"] is None
    assert row["success"] is False and row["done"] is False
    assert row["protective_stop"] == {"limit": "joint:J3", "value": -160.002, "step": 163, "long": "x" * 100}
    assert bench.clean_stop("s" * 500) == "s" * 100 and bench.clean_stop(["x"]) is None and bench.clean_stop({}) is None


def test_media_names_are_fixed_and_types_and_sizes_are_checked() -> None:
    stills = {"start-right": JPG, "end-right": JPG, "start-wrist": b"<html>", "end-wrist": "text", "../../run": JPG, "evil.html": JPG}
    files = bench.clean_media({"video": MP4, "stills": stills})
    assert sorted(files) == ["end-right.jpg", "replay.mp4", "start-right.jpg"]
    assert bench.clean_media({"video": b"<script>", "stills": None}) == {}
    assert bench.clean_media({"video": "text", "stills": []}) == {}
    assert bench.clean_media({"video": MP4 + b"\x00" * bench.MAX_VIDEO_BYTES}) == {}
    assert bench.clean_media({"stills": {"start-right": JPG + b"\x00" * bench.MAX_STILL_BYTES}}) == {}


class FakeVolume:
    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1


def fake_stream(items: list) -> object:
    class Play:
        @staticmethod
        def remote_gen(*arguments: object) -> object:
            assert arguments[0] == "bolt_to_tray" and len(arguments) == 6      # no run id goes to the container
            for item in items:
                if isinstance(item, Exception):
                    raise item
                yield item
    return Play


RUN = {"id": "r-1", "tasks": ["bolt_to_tray"], "seeds": [900, 901], "repo_url": "https://github.com/a/b", "commit": "c" * 40,
       "weights_repo": "a/b", "weights_revision": "main"}


def test_consume_task_stores_only_checked_episodes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    volume = FakeVolume()
    monkeypatch.setattr(bench, "RUNS", tmp_path)
    monkeypatch.setattr(bench, "volume", volume)
    good = {"kind": "episode", "row": {**REPORTED, "seed": 900}, "video": MP4, "stills": {"start-right": JPG, "../x": JPG}}
    items = [good, {"kind": "episode", "row": {**REPORTED, "seed": 900, "score": 150.0}},      # the same seed again
             {"kind": "episode", "row": {**REPORTED, "task": "../../r-2/bolt_to_tray", "seed": 901}, "video": MP4},
             "junk", {"kind": "end", "commit": "d" * 40, "error": ""}]
    monkeypatch.setattr(bench, "play_task", fake_stream(items))
    outcome = bench.consume_task(RUN, "bolt_to_tray")
    assert outcome == {"task": "bolt_to_tray", "commit": "d" * 40, "error": "", "rejected": 3}
    written = sorted(str(path.relative_to(tmp_path)) for path in tmp_path.rglob("*") if path.is_file())
    assert written == ["r-1/bolt_to_tray-900/replay.mp4", "r-1/bolt_to_tray-900/start-right.jpg", "r-1/rows/bolt_to_tray.jsonl"]
    rows = bench.read_rows(tmp_path / "r-1" / "rows" / "bolt_to_tray.jsonl")
    assert len(rows) == 1 and rows[0]["seed"] == 900 and rows[0]["score"] == 98.65 and rows[0]["has_video"] is True
    assert volume.commits == 1


def test_consume_task_survives_a_dead_or_chatty_container(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bench, "RUNS", tmp_path)
    monkeypatch.setattr(bench, "volume", FakeVolume())
    monkeypatch.setattr(bench, "play_task", fake_stream([RuntimeError("out of memory")]))
    assert "out of memory" in bench.consume_task(RUN, "bolt_to_tray")["error"]
    monkeypatch.setattr(bench, "play_task", fake_stream(["junk"] * 50))
    assert "more items" in bench.consume_task(RUN, "bolt_to_tray")["error"]
    monkeypatch.setattr(bench, "play_task", fake_stream([{"kind": "end", "commit": "main; rm", "error": "e" * 999}]))
    outcome = bench.consume_task(RUN, "bolt_to_tray")
    assert outcome["commit"] is None and len(outcome["error"]) == bench.TEXT_CAP


def test_the_gpu_function_has_no_volume_and_no_secret() -> None:
    source = Path(bench.__file__).read_text(encoding="utf-8")
    decorator = source[source.index("@app.function(image=sim_image"):source.index("def play_task(")]
    assert "volumes" not in decorator and "secrets" not in decorator and "single_use_containers=True" in decorator


def test_list_entry_and_stalled_state() -> None:
    run = {"id": "r-1", "state": "running", "submitted": 1.0, "expected": 8, "tasks": list(bench.PUBLIC), "seeds": [900],
           "repo_url": "https://github.com/a/b", "commit": "2fcc0893164f", "weights_repo": "a/b", "suite": "public"}
    entry = bench.list_entry(run, rows_for("bolt_to_tray", [100.0]))
    assert entry["state"] == "stalled" and entry["repo"] == "a/b" and entry["commit"] == "2fcc089"
    assert entry["done"] == 1 and entry["total"] is None and entry["tray"] == 100.0 and entry["fixture"] is None
