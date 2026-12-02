"""Step 2 (torch env): run the teammate's perception on the recorded right-camera frames and classify each bolt.

    YOLO_OFFLINE=1 RC_WEIGHTS_DIR=<weights> uv run --no-project --python 3.12 --with torch --with torchvision \
      --with ultralytics --with opencv-python-headless --with numpy --with pillow --with scipy python measure.py

Subset of her `look` phase: right camera only (the wrist and left frames are not used), her part detector and
`Perception.orient` give head_px and tip_px, her `calibrate_sides` calibrates the right camera, and the repo's
bolt_strategies.classify_bolt_pose decides. Two variants:
  nominal     nominal right camera, fixture from her seat detector on the right frame alone
  calibrated  right camera calibrated by her calibrate_sides from the right frame's seat keypoints, with the
              SIMULATOR's fixture pose standing in for the wrist-measured one (and passed to classify_bolt_pose)
"""
import json, math, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRATCH = Path("/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad")
os.environ.setdefault("YOLO_OFFLINE", "1")
os.environ.setdefault("YOLO_CONFIG_DIR", str(SCRATCH / "ultralytics-cfg"))
sys.path.insert(0, str(SCRATCH / "policy-85c3dbc"))
sys.path.insert(0, str(HERE.parent))
import numpy as np
from PIL import Image
import bolt_strategies as bs                      # the repo's copy (the one being tuned)
from policy.rc_v1.geometry import side_camera
from policy.rc_v1.perception import Perception

LOOSE_VALUES = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0)
W = SCRATCH / "weights-85c3dbc" / "rc_v1"
perc = Perception(str(W / "part_seg.pt"), str(W / "fixture_pose.pt"))
nominal = side_camera("right")


def project_true(cam: dict, point) -> np.ndarray:
    rot, pos = np.asarray(cam["rot"]), np.asarray(cam["pos"])
    rel = rot.T @ (np.asarray(point) - pos)
    f = 0.5 * 360 / math.tan(math.radians(cam["fovy"]) / 2)
    return np.array([319.5 + f * rel[0] / -rel[2], 179.5 - f * rel[1] / -rel[2]])


def truth_class(elev: float) -> str:
    return "lying" if elev < 12 else ("standing" if elev > 78 else "leaning")


def decide(camera, head_px, tip_px, part_id, fixture) -> dict:
    out = {}
    saved = bs.LOOSE_FIT
    try:
        bs.LOOSE_FIT = 1e9                      # never raises for being far: records the raw misfits
        try:
            pose = bs.classify_bolt_pose(camera, head_px, tip_px, part_id, fixture)
            out["fits"] = pose.fits
        except ValueError as exc:
            out["fits"] = None
            out["fits_error"] = str(exc)
        for value in LOOSE_VALUES:
            bs.LOOSE_FIT = value
            try:
                pose = bs.classify_bolt_pose(camera, head_px, tip_px, part_id, fixture)
                out[str(value)] = {"pose": pose.pose, "alternatives": list(pose.alternatives)}
            except ValueError:
                out[str(value)] = {"pose": "error", "alternatives": []}
    finally:
        bs.LOOSE_FIT = saved
    return out


rows = []
for truth_file in sorted((HERE / "data").glob("truth-*.json")):
    for scene in json.loads(truth_file.read_text()):
        task, seed = scene["task"], scene["seed"]
        img = np.asarray(Image.open(HERE / "data" / f"{task}-{seed}-right.jpg").convert("RGB"))
        kps = {"right": perc.detect_seats(img)}
        fixtures = {"nominal": perc.fixture_pose({"right": img}, {"right": nominal}, keypoints=kps),
                    "calibrated": tuple(scene["fixture"])}
        cams = {"nominal": nominal,
                "calibrated": perc.calibrate_sides(kps, fixtures["calibrated"], {"right": nominal})["right"]}
        calibrated_ok = cams["calibrated"] is not nominal
        per_part = {}
        for b in scene["bolts"]:
            per_part.setdefault(b["part_id"], []).append(b)
        for part_id, bolts in per_part.items():
            for variant in ("nominal", "calibrated", "relabel"):
                cam_v = cams["nominal" if variant == "nominal" else "calibrated"]
                if variant == "relabel":   # a detection of ANY bolt class near the bolt, classified with the TRUE part id
                    ests = [e for pid in bs.DRAWINGS for e in perc.find_all(pid, {"right": img}, {"right": cam_v}, order=("right",))]
                else:
                    ests = perc.find_all(part_id, {"right": img}, {"right": cam_v}, order=("right",))
                used = set()
                for b in bolts:
                    mid = project_true(scene["right_cam"], 0.5 * (np.asarray(b["head"]) + np.asarray(b["tip"])))
                    best, best_d = None, 1e9
                    for i, e in enumerate(ests):
                        if i in used or e.head_px is None:
                            continue
                        d = float(np.linalg.norm(0.5 * (e.head_px + e.tip_px) - mid))
                        if d < best_d:
                            best, best_d = i, d
                    row = {"task": task, "seed": seed, "variant": variant, "part_id": part_id, "name": b["name"],
                           "elev_deg": b["elev_deg"], "truth": truth_class(b["elev_deg"]),
                           "calibrated_camera": calibrated_ok if variant != "nominal" else None,
                           "n_detections_of_part": len(ests)}
                    if best is None or best_d > 40:
                        no_head = [e for e in ests if e.head_px is None]
                        row["detected"] = False
                        row["miss"] = "no head/tip pixels" if no_head and best is None and len(no_head) == len(ests) else "no detection near the bolt"
                    else:
                        used.add(best)
                        e = ests[best]
                        row.update(detected=True, head_px=e.head_px.tolist(), tip_px=e.tip_px.tolist(), conf=e.conf,
                                   pixel_err=best_d, **decide(e.camera, e.head_px, e.tip_px, part_id, fixtures["nominal" if variant == "nominal" else "calibrated"]))
                    rows.append(row)
    print(truth_file.name, len(rows), flush=True)
(HERE / "results.json").write_text(json.dumps(rows))
