"""Study configuration and Reality Check simulated manipulation tasks."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_TASKS: list[dict[str, Any]] = [
    {
        "id": "bolt_to_tray",
        "title": "Bolt to Tray (Public Task 1)",
        "instruction": "Pick up the M24 bolt from the table and place it into the blue fixture tray.",
        "parts": [
            {"id": "bolt_m24", "kind": "bolt", "size": "M24", "pos": [0.16, -0.09, 0.0], "target_seat": "tray"},
        ],
        "max_steps": 400,
    },
    {
        "id": "bolt_and_nut_to_fixture",
        "title": "Bolt & Nut to Fixture (Public Task 2)",
        "instruction": "Insert the M24 bolt into the center bolt hole and place the M30 nut into the center hex pocket.",
        "parts": [
            {"id": "bolt_m24", "kind": "bolt", "size": "M24", "pos": [-0.16, -0.08, 0.0], "target_seat": "hole_m24"},
            {"id": "nut_m30", "kind": "nut", "size": "M30", "pos": [0.17, 0.09, 0.0], "target_seat": "hex_m30"},
        ],
        "max_steps": 600,
    },
    {
        "id": "m30_bolt_with_clutter",
        "title": "M30 Bolt to Hole (with Decoy Clutter)",
        "instruction": "Pick up only the large M30 bolt (ignore the small M16 decoy) and insert it into the large bolt hole.",
        "parts": [
            {"id": "bolt_m30", "kind": "bolt", "size": "M30", "pos": [-0.17, 0.07, 0.0], "target_seat": "hole_m30"},
            {"id": "bolt_m16_decoy", "kind": "bolt", "size": "M16", "pos": [0.16, -0.10, 0.0], "target_seat": None},
        ],
        "max_steps": 500,
    },
    {
        "id": "nut_to_tray",
        "title": "Hex Nut to Tray",
        "instruction": "Pick up the M36 hex nut from the table and place it cleanly into the cyan fixture tray.",
        "parts": [
            {"id": "nut_m36", "kind": "nut", "size": "M36", "pos": [-0.15, -0.10, 0.0], "target_seat": "tray"},
        ],
        "max_steps": 400,
    },
]


def _validate_sim_tasks(data: Any, source: Path) -> list[dict[str, Any]]:
    if not isinstance(data, list) or not data:
        raise ValueError(f"RC_TASKS_FILE ({source}) must be a non-empty JSON list of simulation tasks")
    for idx, task in enumerate(data):
        if not isinstance(task, dict):
            raise ValueError(f"RC_TASKS_FILE ({source}) task[{idx}] must be a JSON object")
        task_label = task.get("id") or f"index {idx}"
        missing = [k for k in ("id", "title", "instruction", "parts") if not task.get(k)]
        if missing:
            raise ValueError(
                f"RC_TASKS_FILE ({source}) task '{task_label}' is missing required simulation fields: "
                f"{', '.join(missing)}. Expected fields: id, title, instruction, parts (list of {{id, kind, size, pos}})."
            )
        parts = task["parts"]
        if not isinstance(parts, list) or not parts:
            raise ValueError(
                f"RC_TASKS_FILE ({source}) task '{task_label}' must define a non-empty 'parts' list"
            )
        for pidx, part in enumerate(parts):
            if not isinstance(part, dict) or not all(k in part for k in ("id", "kind", "size", "pos")):
                raise ValueError(
                    f"RC_TASKS_FILE ({source}) task '{task_label}' part[{pidx}] must contain id, kind, size, pos"
                )
            if not isinstance(part["pos"], list) or len(part["pos"]) != 3:
                raise ValueError(
                    f"RC_TASKS_FILE ({source}) task '{task_label}' part[{pidx}].pos must be a 3-element [x, y, z] list"
                )
    return data


def load_tasks() -> list[dict[str, Any]]:
    """Load tasks from RC_TASKS_FILE if configured, otherwise return DEFAULT_TASKS."""
    custom_path = os.environ.get("RC_TASKS_FILE")
    if custom_path:
        path = Path(custom_path)
        if not path.is_file():
            raise ValueError(f"RC_TASKS_FILE does not exist: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        return _validate_sim_tasks(data, path)
    return DEFAULT_TASKS


def get_task_by_id(task_id: str) -> dict[str, Any]:
    tasks = load_tasks()
    for task in tasks:
        if task["id"] == task_id:
            return task
    return tasks[0]


def get_public_study_config(*, backend_name: str, backend_label: str) -> dict[str, Any]:
    """Return public study configuration (never includes the Prolific completion code)."""
    tasks = load_tasks()
    default_target = min(3, len(tasks))
    raw_target = os.environ.get("RC_TARGET_EPISODES", os.environ.get("RC_TARGET_CLIPS", str(default_target)))
    try:
        target_episodes = max(1, int(raw_target))
    except ValueError:
        target_episodes = default_target

    return {
        "study_title": os.environ.get("RC_STUDY_TITLE", "Reality Check — 3-Camera Robot Teleop"),
        "target_episodes": target_episodes,
        "sim_backend": backend_name,
        "sim_backend_label": backend_label,
        "tasks": tasks,
    }


def get_completion_details() -> dict[str, str]:
    """Return Prolific completion code and redirect URL (only sent after target episodes are submitted)."""
    code = os.environ.get("PROLIFIC_COMPLETION_CODE", "RC-SIM-2026").strip() or "RC-SIM-2026"
    return {
        "completion_code": code,
        "prolific_redirect_url": f"https://app.prolific.com/submissions/complete?cc={code}",
    }
