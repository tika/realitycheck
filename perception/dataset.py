"""Load frames and ground truth written by gen_data.py.

Splits by seed so every method is tested on the same untouched starts:
  train: seed < 800   val: 800 <= seed < 900   test: seed >= 900
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

DEFAULT_ROOT = Path(os.path.expanduser(os.environ.get("RC_DATA", "~/Desktop/hackathons/rc-data/v1")))
CAMERAS = ("wrist", "left", "right")
CATEGORIES = ("bolt", "nut", "washer")  # every kit part is one of these shapes


def split_of(seed: int) -> str:
    return "train" if seed < 800 else "val" if seed < 900 else "test"


@dataclass
class Frame:
    label: dict
    camera: str
    root: Path

    @property
    def image(self) -> np.ndarray:
        return np.asarray(Image.open(self.root / "images" / f"{self.label['id']}__{self.camera}.jpg").convert("RGB"))

    @property
    def mask(self) -> np.ndarray:
        """0 background, 1 fixture, 2+i is label['parts'][i]."""
        return np.asarray(Image.open(self.root / "masks" / f"{self.label['id']}__{self.camera}.png"))

    def instances(self, min_px: int = 30) -> list[dict]:
        """Visible parts in this camera: {inst, name, role, part_id, category, px}."""
        out = []
        for i, p in enumerate(self.label["parts"]):
            px = p["views"][self.camera]["px"]
            if px >= min_px:
                out.append({"inst": i + 2, "name": p["name"], "role": p["role"], "part_id": p["part_id"],
                            "category": p["shape"], "px": px})
        return out


def load_labels(root: Path = DEFAULT_ROOT, split: str | None = None, tasks: tuple[str, ...] | None = None) -> list[dict]:
    rows = []
    with open(root / "labels.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if "error" in r:
                continue
            if split and split_of(r["seed"]) != split:
                continue
            if tasks and r["task"] not in tasks:
                continue
            rows.append(r)
    rows.sort(key=lambda r: r["id"])
    return rows


def frames(rows: list[dict], cameras=CAMERAS, root: Path = DEFAULT_ROOT) -> list[Frame]:
    return [Frame(r, c, root) for r in rows for c in cameras]
