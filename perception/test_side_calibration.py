"""Does per-episode side-camera calibration from fixture keypoints fix the judged-camera problem?

For every start in a labelled set (true jittered camera poses known) and each side camera:
  * the fixture pose the policy would have: truth + wrist-measurement error (sigma --fx-mm, --fx-deg)
  * keypoint pixels the seat detector would give: truth projected through the TRUE camera + --px noise
  * calibrate from the nominal pose with PnP (policy/rc_v1/geometry.calibrate_camera)
Reports camera position/rotation error, and the xy error of casting a table point (the part's pixel) onto
its plane with the nominal vs the calibrated camera: the error a placement or grasp would inherit.

Usage:
  ~/Desktop/hackathons/rc-venv/bin/python perception/test_side_calibration.py --data ~/Desktop/hackathons/rc-data/wide_v1
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "policy"))
from dataset import load_labels  # noqa: E402
from rc_v1.geometry import Camera, calibrate_camera, keypoints_world, side_camera  # noqa: E402


def rot_err_deg(a: np.ndarray, b: np.ndarray) -> float:
    c = (np.trace(a.T @ b) - 1) / 2
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--px", type=float, default=1.5, help="keypoint pixel noise sigma")
    ap.add_argument("--fx-mm", type=float, default=2.0)
    ap.add_argument("--fx-deg", type=float, default=0.5)
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    rows = load_labels(Path(os.path.expanduser(a.data)))
    res = {"nominal_pos_mm": [], "calib_pos_mm": [], "nominal_rot_deg": [], "calib_rot_deg": [],
           "nominal_table_mm": [], "calib_table_mm": [], "reproj_px": [], "n_points": []}
    for r in rows:
        fp = r["fixture"]
        truth = keypoints_world(fp["x"], fp["y"], fp["yaw"])
        est = keypoints_world(fp["x"] + rng.normal(0, a.fx_mm / 1000), fp["y"] + rng.normal(0, a.fx_mm / 1000),
                              fp["yaw"] + math.radians(rng.normal(0, a.fx_deg)))
        for name in ("left", "right"):
            c = r["cameras"][name]
            true_cam = Camera(c["pos"], c["xmat"], c["fovy"])
            nominal = side_camera(name)
            uv = true_cam.project(truth)
            ok = np.isfinite(uv).all(1) & (uv[:, 0] >= 0) & (uv[:, 0] < 640) & (uv[:, 1] >= 0) & (uv[:, 1] < 360)
            uv_obs = uv + rng.normal(0, a.px, uv.shape)
            out = calibrate_camera(est[ok], uv_obs[ok], nominal)
            if out is None:
                continue
            cal, rep = out
            res["n_points"].append(int(ok.sum()))
            res["reproj_px"].append(rep)
            res["nominal_pos_mm"].append(1000 * np.linalg.norm(nominal.pos - true_cam.pos))
            res["calib_pos_mm"].append(1000 * np.linalg.norm(cal.pos - true_cam.pos))
            res["nominal_rot_deg"].append(rot_err_deg(nominal.rot, true_cam.rot))
            res["calib_rot_deg"].append(rot_err_deg(cal.rot, true_cam.rot))
            # The error a part's pixel inherits: cast the true part position's pixel with each camera.
            part = np.asarray(r["parts"][0]["pos"], float)
            px = true_cam.project(part)
            for key, cam in (("nominal_table_mm", nominal), ("calib_table_mm", cal)):
                p = cam.to_plane(px, float(part[2]))
                res[key].append(1000 * np.linalg.norm(p[:2] - part[:2]) if p is not None else np.nan)
    print(f"{a.data}: {len(res['calib_pos_mm'])} camera-episodes, keypoints per view median "
          f"{np.median(res['n_points']):.0f}, pixel noise {a.px}, fixture error {a.fx_mm} mm / {a.fx_deg} deg")
    for k, v in res.items():
        if k == "n_points":
            continue
        v = np.asarray(v, float)
        print(f"  {k:18s} median {np.nanmedian(v):7.2f}   p90 {np.nanpercentile(v, 90):7.2f}   max {np.nanmax(v):7.2f}")


if __name__ == "__main__":
    main()
