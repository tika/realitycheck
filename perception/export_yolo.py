"""Export gen_data.py output as an Ultralytics YOLO segmentation dataset.

One class per kit part type plus the fixture. Images are symlinked, not copied. Polygons come from
the exact instance masks (largest contour per instance; tiny slivers are skipped).

Usage:
  ~/Desktop/hackathons/rc-venv/bin/python perception/export_yolo.py --out ~/Desktop/hackathons/rc-data/yolo_v1
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import CAMERAS, DEFAULT_ROOT, frames, load_labels  # noqa: E402

# The whole parts package (contestants/RULES.md), so hidden-task parts have a class even before
# we have rendered data for them (nut_m36 never appears in the public tasks).
CLASSES = ["fixture",
           "bolt_m16x50", "bolt_m24x70", "bolt_m30x100",
           "nut_m12", "nut_m16", "nut_m20", "nut_m24", "nut_m30", "nut_m36",
           "washer_m12", "washer_m16", "washer_m20", "washer_m33"]


def polygons(mask: np.ndarray, inst: int, min_px: int):
    m = (mask == inst).astype(np.uint8)
    if int(m.sum()) < min_px:
        return None
    contours, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    c = max(contours, key=cv2.contourArea).reshape(-1, 2)
    return c if len(c) >= 3 else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DEFAULT_ROOT))
    ap.add_argument("--out", required=True)
    ap.add_argument("--all-train", action="store_true",
                    help="extra data rendered for training only: every 10th start to val, the rest to train")
    ap.add_argument("--min-px", type=int, default=15)
    a = ap.parse_args()
    root, out = Path(os.path.expanduser(a.data)), Path(os.path.expanduser(a.out))
    cls = {n: i for i, n in enumerate(CLASSES)}
    counts = {}
    every = load_labels(root)
    for split in ("train", "val", "test"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)
        n = 0
        rows = ([r for r in every if (r["seed"] % 10 == 0) == (split == "val")] if split != "test" else []) \
            if a.all_train else load_labels(root, split)
        for f in frames(rows, CAMERAS, root):
            stem = f"{f.label['id']}__{f.camera}"
            src = root / "images" / f"{stem}.jpg"
            dst = out / "images" / split / f"{stem}.jpg"
            if not dst.exists():
                dst.symlink_to(src)
            mask = f.mask
            h, w = mask.shape
            lines = []
            targets = [(1, "fixture")] + [(i + 2, p["part_id"]) for i, p in enumerate(f.label["parts"])]
            for inst, name in targets:
                poly = polygons(mask, inst, a.min_px)
                if poly is None:
                    continue
                xy = (poly / np.array([w, h])).clip(0, 1).reshape(-1)
                lines.append(f"{cls[name]} " + " ".join(f"{v:.5f}" for v in xy))
            (out / "labels" / split / f"{stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
            n += 1
        counts[split] = n
    (out / "data.yaml").write_text(
        f"path: {out}\ntrain: images/train\nval: images/val\ntest: images/test\n"
        f"names:\n" + "".join(f"  {i}: {n}\n" for i, n in enumerate(CLASSES)))
    print("images per split:", counts, "->", out / "data.yaml")


if __name__ == "__main__":
    main()
