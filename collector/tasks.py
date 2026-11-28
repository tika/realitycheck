"""Study configuration and default pickup task prompts."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_TASKS: list[dict[str, Any]] = [
    {
        "id": "pickup_cup",
        "title": "Pick up a cup or mug",
        "prompt": "Place a cup or mug on the table, reach in with one hand, pick it up cleanly, and set it down slightly to the right.",
        "suggested_objects": ["mug", "cup", "glass"],
        "min_duration_s": 2,
        "max_duration_s": 20,
    },
    {
        "id": "pickup_small_item",
        "title": "Pick up a small object",
        "prompt": "Place a small everyday item (pen, keys, charger, or bolt) on the table, grasp it, lift it clearly above the surface, and place it down.",
        "suggested_objects": ["pen", "keys", "bolt", "eraser", "coin"],
        "min_duration_s": 2,
        "max_duration_s": 20,
    },
    {
        "id": "pickup_bottle",
        "title": "Pick up a bottle or can",
        "prompt": "Place a water bottle or can in view, reach in, pick it up, move it across the table, and release it.",
        "suggested_objects": ["water bottle", "soda can", "thermos"],
        "min_duration_s": 2,
        "max_duration_s": 20,
    },
    {
        "id": "pickup_box_or_container",
        "title": "Pick up a small box or container",
        "prompt": "Place a small box, bowl, or container on the table, pick it up, and set it down in a new spot.",
        "suggested_objects": ["bowl", "box", "case", "container"],
        "min_duration_s": 2,
        "max_duration_s": 20,
    },
    {
        "id": "pickup_free_choice",
        "title": "Pick up any object of your choice",
        "prompt": "Choose any safe household object on your desk, pick it up naturally, and place it back down.",
        "suggested_objects": ["phone", "mouse", "apple", "headphones", "tape"],
        "min_duration_s": 2,
        "max_duration_s": 20,
    },
]


def load_tasks() -> list[dict[str, Any]]:
    """Load tasks from RC_TASKS_FILE if configured, otherwise return DEFAULT_TASKS."""
    custom_path = os.environ.get("RC_TASKS_FILE")
    if custom_path:
        path = Path(custom_path)
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
    return DEFAULT_TASKS


def get_study_config() -> dict[str, Any]:
    tasks = load_tasks()
    default_target = min(3, len(tasks))
    raw_target = os.environ.get("RC_TARGET_CLIPS", str(default_target))
    try:
        target_clips = max(1, int(raw_target))
    except ValueError:
        target_clips = default_target

    completion_code = os.environ.get("PROLIFIC_COMPLETION_CODE", "RC-PICKUP-2026").strip() or "RC-PICKUP-2026"
    return {
        "study_title": os.environ.get("RC_STUDY_TITLE", "Reality Check — Object Pickup Data Collection"),
        "target_clips": target_clips,
        "completion_code": completion_code,
        "prolific_redirect_url": f"https://app.prolific.com/submissions/complete?cc={completion_code}",
        "max_upload_mb": int(os.environ.get("RC_MAX_UPLOAD_MB", "150")),
        "tasks": tasks,
    }
