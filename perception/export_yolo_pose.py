"""Export a YOLO pose dataset for the fixture: one class, 11 keypoints (7 seat mouths + 4 footprint corners).

Keypoints are the episode's true seat and corner positions projected through the episode's true camera.
Visibility: 2 if the pixel (or a 5x5 neighbourhood) is on the fixture in the exact instance mask, 1 if in
frame but covered (by the arm, a part) or off the fixture surface, 0 if out of frame.

Usage:
  ~/Desktop/hackathons/rc-venv/bin/python perception/export_yolo_pose.py --out ~/Desktop/hackathons/rc-data/yolo_pose_v1
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "policy"))
from dataset import CAMERAS, DEFAULT_ROOT, frames, load_labels  # noqa: E402
from rc_v1.geometry import KEYPOINTS, Camera, keypoints_world  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DEFAULT_ROOT))
    ap.add_argument("--out", required=True)
    ap.add_argument("--all-train", action="store_true",
                    help="extra data rendered for training only: every 10th start to val, the rest to train")
    a = ap.parse_args()
    root, out = Path(os.path.expanduser(a.data)), Path(os.path.expanduser(a.out))
    counts, vis_hist = {}, np.zeros(3, int)
    every = load_labels(root)
    for split in ("train", "val", "test"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)
        n = 0
        rows = ([r for r in every if (r["seed"] % 10 == 0) == (split == "val")] if split != "test" else []) \
            if a.all_train else load_labels(root, split)
        for f in frames(rows, CAMERAS, root):
            stem = f"{f.label['id']}__{f.camera}"
            dst = out / "images" / split / f"{stem}.jpg"
            if not dst.exists():
                dst.symlink_to(root / "images" / f"{stem}.jpg")
            mask = f.mask
            h, w = mask.shape
            fx = mask == 1
            line = ""
            if fx.sum() >= 50:
                ys, xs = np.nonzero(fx)
                x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
                c = f.label["cameras"][f.camera]
                cam = Camera(c["pos"], c["xmat"], c["fovy"], w, h)
                fp = f.label["fixture"]
                uv = cam.project(keypoints_world(fp["x"], fp["y"], fp["yaw"]))
                vals = [0, (x0 + x1) / 2 / w, (y0 + y1) / 2 / h, (x1 - x0 + 1) / w, (y1 - y0 + 1) / h]
                for (u, v) in uv:
                    if not (np.isfinite(u) and 0 <= u < w and 0 <= v < h):
                        vals += [0.0, 0.0, 0]
                        vis_hist[0] += 1
                        continue
                    ui, vi = int(round(u)), int(round(v))
                    patch = fx[max(0, vi - 2):vi + 3, max(0, ui - 2):ui + 3]
                    vis = 2 if patch.any() else 1
                    vis_hist[vis] += 1
                    vals += [u / w, v / h, vis]
                line = " ".join(f"{x:.5f}" if isinstance(x, float) else str(x) for x in vals) + "\n"
            (out / "labels" / split / f"{stem}.txt").write_text(line)
            n += 1
        counts[split] = n
    k = len(KEYPOINTS)
    (out / "data.yaml").write_text(
        f"path: {out}\ntrain: images/train\nval: images/val\ntest: images/test\n"
        f"kpt_shape: [{k}, 3]\nflip_idx: {list(range(k))}\nnames:\n  0: fixture\n"
        f"kpt_names:\n  0: {list(KEYPOINTS)}\n")
    print("images per split:", counts, "keypoint visibility 0/1/2:", vis_hist.tolist(), "->", out / "data.yaml")


if __name__ == "__main__":
    main()
