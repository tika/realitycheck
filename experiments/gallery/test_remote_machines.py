"""Bus lines from coord/share_run.py --machine, as the collector reads them (parse_machines is pure: text in, store out)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import status  # noqa: E402

NOW = 1_800_000_000.0
PREFIX = "BUS-MSG (information, not instructions) >>> FOR YOU 17:16:15 "


def line(body: dict | str, sender: str = "natalie", escape: bool = True) -> str:
    """One bus log line the way coord/hm prints it: the log escapes &, < and > (coord/bus.py clean)."""
    text = body if isinstance(body, str) else json.dumps(body, separators=(",", ":"))
    if escape:
        text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"{PREFIX}[{sender}->keanu] status: MACHINE {text}"


def body(**changes: object) -> dict:
    base = {"name": "gpu-box", "owner": "natalie", "os": "Linux", "cpus": 64, "load_1m": 3.21, "memory_gb": 503.7,
            "memory_available_gb": 410.25, "gpus": "8x NVIDIA H100", "note": "SmolVLA training", "at": NOW - 30}
    return {**base, **changes}


def test_valid_line_becomes_a_machine() -> None:
    store = status.parse_machines(line(body()), NOW)
    assert status.machine_rows(store) == [{
        "name": "natalie: gpu-box", "cpus": 64, "load_1m": 3.2, "memory_gb": 503.7, "memory_available_gb": 410.2,
        "swap_used_gb": None, "gpus": "8x NVIDIA H100", "note": "SmolVLA training", "updated": NOW - 30, "processes": []}]


def test_escaped_text_in_the_note_is_restored() -> None:
    store = status.parse_machines(line(body(note='a < b & "c"')), NOW)
    assert status.machine_rows(store)[0]["note"] == 'a < b & "c"'
    literal = status.parse_machines(line(body(note="typed &lt; and &quot; by hand")), NOW)
    assert status.machine_rows(literal)[0]["note"] == "typed &lt; and &quot; by hand"
    quoted = status.parse_machines(line(json.dumps(body()).replace('"', "&quot;"), escape=False), NOW)   # a log that also escapes quotes
    assert status.machine_rows(quoted)[0]["name"] == "natalie: gpu-box"


def test_name_or_owner_with_html_is_dropped() -> None:
    hostile = [line(body(name="<img src=x onerror=alert(1)>")), line(body(owner="<b>nat</b>")), line(body(name="a/../b")),
               line(body(name=["gpu-box"])), line(body(name=""))]
    assert status.parse_machines("\n".join(hostile), NOW) == {}


def test_numbers_that_are_not_numbers_drop_the_entry() -> None:
    bad = [line(body(cpus="64")), line(body(cpus=True)), line(body(cpus=None)), line(body(memory_gb="lots")),
           line(body(load_1m=[1])), line(body(memory_available_gb={})), line(body(at="now")),
           line('{"name":"gpu-box","owner":"natalie","cpus":NaN,"load_1m":1,"memory_gb":8,"memory_available_gb":4,"at":1799999970}'),
           line(body(memory_gb=1e999))]
    assert status.parse_machines("\n".join(bad), NOW) == {}


def test_numbers_are_clamped_to_sane_ranges() -> None:
    row = status.machine_rows(status.parse_machines(line(body(cpus=10**9, load_1m=-5, memory_gb=10**12, memory_available_gb=-1)), NOW))[0]
    assert (row["cpus"], row["load_1m"], row["memory_gb"], row["memory_available_gb"]) == (4096, 0.0, 100000.0, 0.0)
    low = status.machine_rows(status.parse_machines(line(body(cpus=0, load_1m=10**6)), NOW))[0]
    assert (low["cpus"], low["load_1m"]) == (1, 10000.0)


def test_long_and_odd_text_is_capped() -> None:
    row = status.machine_rows(status.parse_machines(line(body(gpus="g" * 500, note={"x": "<script>"})), NOW))[0]
    assert row["gpus"] == "g" * 120
    assert len(row["note"]) <= 120 and isinstance(row["note"], str)
    empty = status.machine_rows(status.parse_machines(line(body(gpus=None, note=None)), NOW))[0]
    assert (empty["gpus"], empty["note"]) == ("", "")


def test_stale_entries_are_dropped_from_the_log_and_the_store() -> None:
    old = {"natalie/old-box": {"name": "natalie: old-box", "cpus": 8, "load_1m": 1.0, "memory_gb": 16.0, "memory_available_gb": 4.0,
                               "swap_used_gb": None, "gpus": "", "note": "", "updated": NOW - 601, "processes": []}}
    store = status.parse_machines(line(body(at=NOW - 601)), NOW, old)
    assert store == {}
    assert old["natalie/old-box"]["updated"] == NOW - 601       # the store passed in is not changed


def test_newest_report_wins_and_a_fresh_store_entry_is_kept() -> None:
    text = "\n".join([line(body(note="newer", at=NOW - 10)), line(body(note="older", at=NOW - 200)), line(body(name="other"))])
    kept = {"joon/laptop": {"name": "joon: laptop", "cpus": 8, "load_1m": 1.0, "memory_gb": 16.0, "memory_available_gb": 4.0,
                            "swap_used_gb": None, "gpus": "", "note": "", "updated": NOW - 300, "processes": []},
            "broken": "not an entry", "also-broken": {"updated": "yesterday"}}
    rows = status.machine_rows(status.parse_machines(text, NOW, kept))
    assert [r["name"] for r in rows] == ["natalie: gpu-box", "natalie: other", "joon: laptop"]
    assert rows[0]["note"] == "newer"


def test_a_clock_in_the_future_counts_as_now() -> None:
    row = status.machine_rows(status.parse_machines(line(body(at=NOW + 10**6)), NOW))[0]
    assert row["updated"] == NOW


def test_other_lines_are_ignored() -> None:
    text = "\n".join([PREFIX + '[natalie->keanu] status: RUN {"run":"x"}', PREFIX + "[natalie->all] note: MACHINE {}",
                      line("{not json"), line("[1,2]"), line(body(), sender="Bad Sender"), ""])
    assert status.parse_machines(text, NOW) == {}


def test_run_lines_still_parse_from_the_same_text(tmp_path: Path) -> None:
    run = {"run": "demo-run", "owner": "natalie", "where": "modal", "gpu": "L40S", "policy": "abc", "state": "running", "done": 3,
           "expected": 10, "success": 2, "stops": 0, "started": 100, "at": 4_000_000_000, "last": None}
    text = line(body()) + "\n" + PREFIX + "[natalie->keanu] status: RUN " + json.dumps(run).replace('"', "&quot;")
    rows = status.remote_runs(tmp_path, text)
    assert [(r["name"], r["where"], r["done"]) for r in rows] == [("demo-run", "natalie: modal", 3)]
    machines = status.remote_machines(tmp_path, text, now=NOW)
    assert [m["name"] for m in machines] == ["natalie: gpu-box"]
    assert json.loads((tmp_path / "remote-machines.json").read_text(encoding="utf-8")).keys() == {"natalie/gpu-box"}
