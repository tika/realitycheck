"""Build a sanitized snapshot from Joon's Modal inventory and experiment receipts."""

import argparse
import json
import math
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORE = Path.home() / ".local/share/realitycheck"
STATE = STORE / "modal-dashboard"
SNAPSHOT = STATE / "dashboard.json"
WORKSPACE = "likethemonth"
VOLUME = "joon-eval-dashboard-data"
MODAL = shutil.which("modal") or str(Path.home() / ".local/bin/modal")
WEIGHT = "ap-1zYLcj4K387Lg2bg2LXINz"
PI = {
    "ap-G3oqsypURHqH54JRWl2c2n": ("f864e36a", "results.json"),
    "ap-VCtACU6bzZXlSlkxkb9Z03": ("60b22aca", "results-60b22aca-osmesa.json"),
}
FIELDS = [
    "task",
    "seed",
    "success",
    "score",
    "steps",
    "protective_stop",
    "end_reason",
    "phase",
]
JUDGED = [
    {"id": 49, "commit": "34044c5", "tasks": [0, 0, 0, 0, 0, 0], "official": 0.00},
    {
        "id": 84,
        "commit": "155205b",
        "tasks": [104.75, 0, 0, 0, 0, 0],
        "official": 13.09,
    },
    {
        "id": 102,
        "commit": "2fcc089",
        "tasks": [99.21, 0.45, 0.17, 0, 0, 0],
        "official": 12.49,
    },
]


def cli(*args):
    return subprocess.check_output(
        [MODAL, *args, "--profile", WORKSPACE], text=True, timeout=90
    )


def read(path):
    return json.loads(path.read_text())


def clean(row):
    return {k: row[k] for k in FIELDS if k in row}


def collect(push):
    STATE.mkdir(parents=True, exist_ok=True)
    prior = read(SNAPSHOT) if SNAPSHOT.exists() else {}
    runs = {r["id"]: r for r in prior.get("runs", [])}
    inventory = json.loads(cli("app", "list", "--json"))
    visible = {item["app_id"] for item in inventory}
    for run in runs.values():
        if (
            run["id"] not in visible
            and not run.get("ended")
            and run["state"] != "stopped"
        ):
            run["state"] = "unlisted"
    for item in inventory:
        name = item["description"] or ""
        if not name.startswith("joon-") or name == "joon-eval-dashboard":
            continue
        aid = item["app_id"]
        r = runs.setdefault(aid, {"id": aid, "rows": []})
        r.update(
            app=name,
            state=item["state"],
            created=item["created_at"],
            ended=item["stopped_at"],
            hardware="—",
            name=name.removeprefix("joon-").replace("-", " "),
            kind="App activity",
        )
        if aid in PI:
            pack, filename = PI[aid]
            pi = read(ROOT / "receipts" / filename)
            r.update(
                name="π0.7 transfer",
                kind="Public evaluation",
                pack=pack,
                hardware="H100",
                rows=[clean(e) for e in pi["episodes"]],
                complete=True,
            )
        elif aid == WEIGHT:
            r.update(
                name="Tray weight search",
                kind="Policy optimization",
                hardware="CPU",
                pack="60b22aca",
                complete=True,
            )
        elif name == "joon-merged-hidden-eval":
            r.update(
                name="Merged policy · hidden stand-ins",
                kind="Practice evaluation",
                pack="60b22aca",
                hardware="CPU",
            )
        elif name == "joon-pi07-realitycheck":
            r.update(name="π0.7 app activity", kind="App activity")
        if name.endswith("-eval") and not r.get("logs_complete"):
            prev = {(e["task"], e["seed"]): e for e in r["rows"]}
            try:
                logs = cli("app", "logs", aid, "--tail", "10000")
            except (subprocess.SubprocessError, OSError):
                continue
            for line in logs.splitlines():
                if not line.startswith("{"):
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if (
                    isinstance(e, dict)
                    and isinstance(e.get("task"), str)
                    and type(e.get("seed")) is int
                    and type(e.get("success")) is bool
                    and type(e.get("score")) in (float, int)
                    and math.isfinite(e["score"])
                ):
                    prev[e["task"], e["seed"]] = clean(e)
            r["rows"] = sorted(prev.values(), key=lambda e: (e["task"], e["seed"]))
            r["logs_complete"] = bool(item["stopped_at"])
    # Preserve validated receipts beyond Modal's rolling recent-app list.
    weight = read(ROOT / "receipts" / "summary.json")
    history = read(ROOT / "receipts" / "history.json")
    loss = read(ROOT / "receipts" / "loss-history.json")
    for aid, (pack, file) in PI.items():
        if aid not in runs:
            pi = read(ROOT / "receipts" / file)
            runs[aid] = {
                "id": aid,
                "name": "π0.7 transfer",
                "app": "joon-pi07-realitycheck",
                "kind": "Public evaluation",
                "pack": pack,
                "hardware": "H100",
                "state": "stopped",
                "created": "",
                "ended": None,
                "rows": [clean(e) for e in pi["episodes"]],
                "complete": True,
            }
    if WEIGHT not in runs:
        runs[WEIGHT] = {
            "id": WEIGHT,
            "name": "Tray weight search",
            "app": "joon-weight-search",
            "kind": "Policy optimization",
            "state": "stopped",
            "created": "",
            "ended": None,
            "pack": "60b22aca",
            "hardware": "CPU",
            "rows": [],
            "complete": True,
        }
    payload = {
        "runs": sorted(runs.values(), key=lambda r: r["created"], reverse=True),
        "history": history,
        "fixture_run": read(ROOT / "receipts" / "fixture-held-out.json"),
        "weight": weight,
        "loss": loss,
        "judged": JUDGED,
        "judged_at": "2026-11-28T17:25:00Z",
        "weight_app": WEIGHT,
        "loss_outcome": read(ROOT / "receipts" / "loss-outcome.json"),
    }
    now = datetime.now(UTC).isoformat()
    payload["checked"] = now
    tmp = SNAPSHOT.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, allow_nan=False))
    os.replace(tmp, SNAPSHOT)
    if push:
        cli("volume", "put", "--force", VOLUME, str(SNAPSHOT), "dashboard.json")
    print(
        now,
        len(runs),
        "apps;",
        sum(len(r["rows"]) for r in runs.values()),
        "episode records",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--push", action="store_true")
    collect(parser.parse_args().push)
