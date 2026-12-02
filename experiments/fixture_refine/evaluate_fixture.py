"""Replay RC v1's first look on recorded JPEGs. See FIXTURE_POSE.md for usage."""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "ref"
sys.path.insert(0, str(REF / "policy_repo"))
os.environ.setdefault("RC_WEIGHTS_DIR", str(REF / "weights"))
os.environ.setdefault("YOLO_OFFLINE", "1")
os.environ.setdefault("YOLO_CONFIG_DIR", str(HERE / ".yolo"))

from policy.rc_v1.geometry import ASSETS, BASE_Z, CELL, NOMINAL, SEAT_KEYS, Camera, keypoints_world
from policy.rc_v1.geometry import fixture_to_world, keypoint_local3
from policy.rc_v1.perception import Perception, decode_jpeg, nominal_cameras
from policy.rc_v1.policy import weights_dir


def xml_vector(node, name, default):
    return np.fromstring(node.get(name, default), sep=" ")


def quat_matrix(quat):
    real = quat[0]
    vector = quat[1:]
    norm = np.linalg.norm(vector)
    if norm == 0:
        return np.eye(3)
    angle = 2 * np.arctan2(norm, real)
    return cv2.Rodrigues(angle * vector / norm)[0]


class WristFK:
    """Replay the exported XML's rigid wrist chain using only recorded joints."""

    def __init__(self):
        root = ET.parse(ASSETS / "robot.xml").getroot()
        camera = root.find(f".//camera[@name='{CELL['wrist_camera']}']")
        parents = {child: parent for parent in root.iter() for child in parent}
        chain = [camera]
        while parents[chain[-1]].tag != "worldbody":
            chain.append(parents[chain[-1]])
        self.chain = []
        for node in reversed(chain):
            position = xml_vector(node, "pos", "0 0 0")
            rotation = quat_matrix(xml_vector(node, "quat", "1 0 0 0"))
            joint = node.find("joint")
            hinge = None
            if joint is not None:
                if joint.get("type", "hinge") != "hinge":
                    raise ValueError("Expected a hinge joint in the wrist chain")
                anchor = xml_vector(joint, "pos", "0 0 0")
                axis = xml_vector(joint, "axis", "0 0 1")
                hinge = (anchor, axis / np.linalg.norm(axis), float(joint.get("ref", "0")))
            self.chain.append((position, rotation, hinge))
        self.fovy = float(camera.get("fovy"))

    def camera(self, q):
        joints = iter(q)
        position, rotation = np.array([0.0, 0.0, BASE_Z]), np.eye(3)
        for offset, fixed_rotation, hinge in self.chain:
            position += rotation @ offset
            rotation = rotation @ fixed_rotation
            if hinge is not None:
                anchor, axis, ref = hinge
                moving = cv2.Rodrigues(axis * (next(joints) - ref))[0]
                position += rotation @ (anchor - moving @ anchor)
                rotation = rotation @ moving
        if next(joints, None) is not None:
            raise ValueError("Unused joint positions")
        return Camera(position, rotation, self.fovy)


def read_views(root, scene):
    prefix = f"{scene['task']}-{scene['seed']}"
    paths = {name: root / f"{prefix}-{name}.jpg" for name in scene["images"]}
    return {name: decode_jpeg(base64.b64encode(path.read_bytes()))
            for name, path in paths.items() if path.is_file()}


def keypoint_arrays(encoded):
    return {name: None if kp is None else np.asarray(kp, dtype=np.float32)
            for name, kp in encoded.items()}


def angular_error(angle):
    return np.rad2deg((angle + np.pi) % (2 * np.pi) - np.pi)


def compare_fixture(pose, truth, local):
    if pose is None:
        return None
    delta = np.asarray(pose) - truth
    shift = 1000 * delta[:2]
    expected = fixture_to_world(local, *truth)
    observed = fixture_to_world(local, *pose)
    target = 1000 * np.linalg.norm((observed - expected)[:, :2], axis=1)
    return {"signed": [*shift, angular_error(delta[2])], "origin": np.linalg.norm(shift),
            "seats": target.tolist()}


def reprojection(camera, heads, pixels):
    return np.linalg.norm(camera.project(heads) - pixels, axis=1).tolist()


def evaluate(args):
    scenes = [scene for file in sorted(args.scenes.glob("truth-*.json"))
              for scene in json.loads(file.read_text())]
    if args.seeds:
        first, stop = args.seeds
        scenes = [scene for scene in scenes if first <= scene["seed"] < stop]
    ids = [f"{scene['task']}-{scene['seed']}" for scene in scenes]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Expected a nonempty set of unique task/seed scenes")
    cache = json.loads(args.keypoints.read_text()) if args.keypoints and args.keypoints.is_file() else {}
    weights = weights_dir() / "rc_v1"
    perception = Perception(str(weights / "part_seg.pt"), str(weights / "fixture_pose.pt"))
    if any(scene_id not in cache for scene_id in ids):
        dummy = np.zeros((360, 640, 3), np.uint8)
        perception.detect_parts(dummy, "wrist")
        perception.detect_seats(dummy)
    if not args.baseline:
        from fixture_refine import FixtureRefiner
        refiner = FixtureRefiner(CELL)
    local = np.array([keypoint_local3(name) for name in SEAT_KEYS])
    fk = WristFK()
    rows = []
    cache_changed = False
    for scene_id, scene in zip(ids, scenes):
        views = read_views(args.scenes, scene)
        if scene_id not in cache:
            cache_changed = True
            detected = {name: perception.detect_seats(rgb) for name, rgb in views.items()}
            cache[scene_id] = {name: None if kp is None else kp.tolist() for name, kp in detected.items()}
        kps = keypoint_arrays(cache[scene_id])
        if set(views) != set(kps):
            raise ValueError(f"Different view sets in the keypoint cache for {scene_id}")
        nominal = nominal_cameras(fk.camera(scene["joint_pos"]))
        pose = perception.fixture_pose(views, nominal, keypoints=kps)
        cams = perception.calibrate_sides(kps, pose, nominal)
        truth = np.asarray(scene["fixture"])
        true_cam = Camera(**scene["right_cam"])
        heads = np.array([bolt["head"] for bolt in scene["bolts"]]).reshape(-1, 3)
        true_pixels = true_cam.project(heads)
        oracle = perception.calibrate_sides(kps, truth, nominal)
        right_kps = kps.get("right")
        right_errors = []
        if right_kps is not None:
            confident = right_kps[:, 2] >= 0.5
            reference_pixels = true_cam.project(keypoints_world(*truth))[confident]
            right_errors = np.linalg.norm(right_kps[confident, :2] - reference_pixels, axis=1).tolist()
        row = {
            "task": scene["task"], "seed": scene["seed"], "truth": truth.tolist(), "pose": pose,
            "views": list(views),
            "keypoints": {name: int(np.count_nonzero(kp[:, 2] >= 0.5)) if kp is not None else 0
                          for name, kp in kps.items()},
            "before": compare_fixture(pose, truth, local),
            "right_keypoint_px": right_errors,
            "head_before": reprojection(cams["right"], heads, true_pixels),
            "head_nominal": reprojection(nominal["right"], heads, true_pixels),
            "head_oracle_fixture": reprojection(oracle["right"], heads, true_pixels),
            "pnp_before": cams["right"] is not nominal["right"],
            "nominal_right_mm": float(1000 * np.linalg.norm(true_cam.pos - nominal["right"].pos)),
        }
        if not args.baseline:
            start = time.perf_counter()
            refined = refiner.fit_pose(views.get("wrist"), nominal["wrist"], pose)
            row["refine_ms"] = 1000 * (time.perf_counter() - start)
            cams = perception.calibrate_sides(kps, refined, nominal)
            row["head_wrist_only"] = reprojection(cams["right"], heads, true_pixels)
            row["pnp_after"] = cams["right"] is not nominal["right"]
            start = time.perf_counter()
            fitted_right = refiner.calibrate_right(views.get("right"), nominal["right"], refined, cams["right"])
            row["right_refine_ms"] = 1000 * (time.perf_counter() - start)
            row.update(refined=refined, after=compare_fixture(refined, truth, local),
                       head_after=reprojection(fitted_right, heads, true_pixels),
                       right_refined=fitted_right is not cams["right"],
                       right_camera_pos_error_mm=1000 * np.linalg.norm(fitted_right.pos - true_cam.pos))
        rows.append(row)
        if len(rows) % 20 == 0 or len(rows) == len(scenes):
            print(f"Replayed {len(rows)}/{len(scenes)} scenes", file=sys.stderr, flush=True)
            if args.keypoints and cache_changed:
                args.keypoints.write_text(json.dumps(cache, allow_nan=False))
                cache_changed = False
    return rows


def stats(values):
    values = np.asarray(values)
    if not values.size:
        return "n/a"
    return " / ".join(f"{number:.2f}" for number in np.percentile(values, (50, 90, 100)))


def table(headers, data):
    return [
        "| " + " | ".join(headers) + " |",
        "|---|" + "---:|" * (len(headers) - 1),
        *("| " + " | ".join(map(str, row)) + " |" for row in data),
    ]


def pose_values(rows, variant, get):
    return [value for row in rows if row[variant] is not None for value in get(row[variant])]


def head_values(rows, variant):
    return [err for row in rows for err in row[f"head_{variant}"]]


def grouped_columns(rows, variants, get):
    return " → ".join(stats(get(rows, variant)) for variant in variants)


def summary(rows):
    n = len(rows)
    variants = ["before", "after"] if "after" in rows[0] else ["before"]
    has_refinement = "after" in variants
    names = [variant.title() for variant in variants]
    pose_extractors = [
        ("Absolute x (mm)", lambda m: [abs(m["signed"][0])]),
        ("Absolute y (mm)", lambda m: [abs(m["signed"][1])]),
        ("Absolute yaw (deg)", lambda m: [abs(m["signed"][2])]),
        ("Origin XY (mm)", lambda m: [m["origin"]]),
        ("Pooled bore mouths (mm)", lambda m: m["seats"][:3]),
        ("Pooled hex pocket centres (mm)", lambda m: m["seats"][3:6]),
        *((name, lambda m, i=i: [m["seats"][i]]) for i, name in enumerate(SEAT_KEYS)),
    ]
    lines = [f"{n} starts at {len({tuple(row['truth']) for row in rows})} distinct fixture poses. "
             "Error entries give median / p90 / max.", "", "### Fixture and target errors", ""]
    lines += table(["Metric", *names],
                   [[name, *(stats(pose_values(rows, v, get)) for v in variants)]
                    for name, get in pose_extractors])
    lines += ["", "Median signed x / y / yaw errors in mm / mm / deg", ""]
    for variant in variants:
        biases = [np.median(pose_values(rows, variant, lambda m, i=i: [m["signed"][i]]))
                  for i in range(3)]
        lines.append(f"- {variant.title()} " + " / ".join(f"{bias:+.2f}" for bias in biases))

    labels = [("before", "Existing policy"),
              ("nominal", "Nominal right extrinsics"),
              ("oracle_fixture", "Existing PnP with true fixture pose")]
    if has_refinement:
        labels += [("wrist_only", "Refined fixture with existing PnP"),
                   ("after", "Refined fixture and right silhouette")]
    lines += ["", "### Right-camera reprojection", ""]
    lines += table(["Right camera", "Bolt heads", "Error (px)"],
                   [[label, len(head_values(rows, v)), stats(head_values(rows, v))]
                    for v, label in labels])
    kp_errors = [err for row in rows for err in row["right_keypoint_px"]]
    lines += ["", f"Confident right keypoints ({len(kp_errors)}) differ from their true projections "
              f"by {stats(kp_errors)} px.", "", "### Coverage and tail counts", ""]
    seats = CELL["seats_nominal_world"]
    clearances = np.array([500 * (seats[seat]["diameter"] -
                                  CELL["parts"]["bolt_" + seats[seat]["intended_part"].lower()]["diameter"])
                           for seat in SEAT_KEYS[:3]])
    counts = [
        ("Fixture poses returned", lambda row, v: row[v] is not None),
        ("Existing right PnP passed its gate", lambda row, v: row[f"pnp_{v}"]),
        ("Right silhouette selected", lambda row, v: v == "after" and row["right_refined"]),
        ("Any bore >1.5 mm", lambda row, v: row[v] is not None and max(row[v]["seats"][:3]) > 1.5),
        ("Any bore >4 mm", lambda row, v: row[v] is not None and max(row[v]["seats"][:3]) > 4),
        ("Any bore past nominal radial clearance",
         lambda row, v: row[v] is not None and np.any(row[v]["seats"][:3] > clearances)),
    ]
    if has_refinement:
        counts.append(("Wrist silhouette changed fixture pose",
                       lambda row, v: v == "after" and row["refined"] != row["pose"]))
    lines += table(["Scenes", *names],
                   [[name, *(sum(check(row, variant) for row in rows) for variant in variants)]
                    for name, check in counts])
    views = ", ".join(f"{view} {sum(view in row['views'] for row in rows)}/{n}"
                      for view in ("wrist", "right", "left"))
    lines += ["", f"Recorded views ({views}).",
              f"Wrist had at least four keypoints at confidence 0.5 or higher in "
              f"{sum(row['keypoints'].get('wrist', 0) >= 4 for row in rows)}/{n} scenes.",
              f"Nominal-to-true right camera translation was "
              f"{stats([row['nominal_right_mm'] for row in rows])} mm."]
    if has_refinement:
        lines += ["", "Refinement runtime in ms on this host", ""]
        lines += table(["Fit", "Median / p90 / max (ms)"], [
            ["Wrist", stats([row["refine_ms"] for row in rows])],
            ["Right", stats([row["right_refine_ms"] for row in rows])],
        ])

    lines += ["", "### Fixture position and yaw", "",
              "Strata use true pose offsets from the cell nominal."]
    if has_refinement:
        lines[-1] += " Arrows read from before to after."
    lines.append("")
    spines = (("x", NOMINAL["x"], 1000, 12, "mm"),
              ("y", NOMINAL["y"], 1000, 12, "mm"),
              ("Yaw", NOMINAL["yaw"], 180 / np.pi, 5, "deg"))
    strata = []
    for axis, (name, centre, scale, boundary, unit) in enumerate(spines):
        def level(row):
            offset = (row["truth"][axis] - centre) * scale
            return int(offset >= -boundary) + int(offset >= boundary)

        labels = [f"< -{boundary}", f"[-{boundary}, +{boundary})", f"≥ +{boundary}"]
        for i, label in enumerate(labels):
            group = [row for row in rows if level(row) == i]
            cols = [
                grouped_columns(group, variants, lambda rs, v, get=get: pose_values(rs, v, get))
                for _, get in [*pose_extractors[:3], *pose_extractors[4:6]]
            ]
            strata.append([f"{name} {label} {unit}", len(group), *cols,
                           grouped_columns(group, variants, head_values)])
    lines += table(["True pose offset", "Starts", "Abs x mm", "Abs y mm", "Abs yaw deg",
                    "Bores mm", "Pockets mm", "Right heads px"], strata)

    lines += ["", "### Tasks", ""]
    tasks = []
    for task in sorted({row["task"] for row in rows}):
        group = [row for row in rows if row["task"] == task]
        bores = grouped_columns(group, variants, lambda rs, v: pose_values(rs, v, lambda m: m["seats"][:3]))
        pockets = grouped_columns(group, variants, lambda rs, v: pose_values(rs, v, lambda m: m["seats"][3:6]))
        tasks.append([f"`{task}`", len(group), bores, pockets, grouped_columns(group, variants, head_values)])
    lines += table(["Task", "Starts", "Bores mm", "Pockets mm", "Right heads px"], tasks)

    lines += ["", "### Largest baseline bore errors", ""]
    extremes = sorted((row for row in rows if row["before"] is not None),
                      key=lambda row: max(row["before"]["seats"][:3]), reverse=True)[:5]
    lines += table(["Task", "Seed", "Bore", *names], [
        [f"`{row['task']}`", row["seed"], SEAT_KEYS[i],
         *(f"{row[v]['seats'][i]:.2f} mm" if row[v] is not None else "n/a" for v in variants)]
        for row in extremes for i in [int(np.argmax(row["before"]["seats"][:3]))]
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenes", type=Path, default=REF / "scenes")
    parser.add_argument("--seeds", nargs=2, type=int, help="Optional half-open seed interval")
    parser.add_argument("--baseline", action="store_true", help="Replay the unmodified policy only")
    parser.add_argument("--keypoints", type=Path, help="Optional explicit JSON keypoint cache")
    parser.add_argument("--rows", type=Path, help="Optional JSON output with per-scene data")
    args = parser.parse_args()
    rows = evaluate(args)
    if args.rows:
        args.rows.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")
    print(summary(rows))


if __name__ == "__main__":
    main()
