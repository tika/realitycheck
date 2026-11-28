"""Detection coverage audit: where natalie's part detector misses parts on hidden-type practice tasks.

  run:    MUJOCO_GL=cgl VENV/bin/python audit.py run --engine PACK/engine --policy POLICY_ROOT \
              --weights SNAPSHOT --matrix matrix.py --seeds 0:10 --out OUT [--shard 0/2] [--device cpu]
  report: VENV/bin/python audit.py report OUT

`run` resets the organisers' engine in-process (public variation profile) for both public tasks and every
task of the PR #20 practice matrix, one task loaded at a time. Per scene it encodes the three policy
cameras exactly as the engine does for /act (rc_engine.schema.encode_policy_images, JPEG q90), decodes
them with the policy's decode_jpeg and runs the policy's Perception.detect_parts (imgsz 640, conf 0.25)
on each. Ground truth: every part on the table (task parts including decoys, and the active clutter) with
its kit id, resting pose and an exact per-camera instance mask from MuJoCo segmentation rendering.

A detection belongs to the part it overlaps most, if that overlap is at least MIN_OVERLAP of the
detection's pixels or of the part's visible pixels. In each camera where a part shows at least
MIN_VISIBLE_PX pixels it is a hit if one of its detections has its class, confused if all of them have
other classes, and missed if it has none. The scene's first look is also replayed with the policy's own
code (parse_goals, detect_seats, fixture_pose, calibrate_sides, _choose) on the same detections, to see
whether it picks the goal's part. Goals the policy does not support yet (stand, ring) are looked up anyway
and marked unsupported, so the table shows whether perception would find their part.

Scenes with a missed or confused part are also written in natalie's perception/gen_data.py format
(missed/images, missed/masks, missed/labels-*.jsonl) so her training scripts can take them as they are.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import importlib.util
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

PUBLIC = ("bolt_to_tray", "bolt_and_nut_to_fixture")
FAMILIES = ("tray", "bore", "pocket", "pair", "stand", "ring", "stack")
CAMERAS = ("wrist", "left", "right")
JPEG_QUALITY = 90       # the engine's default for policy frames
MIN_VISIBLE_PX = 40     # a part with fewer true pixels in a camera does not count as visible there
MIN_OVERLAP = 0.3       # share of a detection's (or the part's visible) pixels that ties them together

PART_FIELDS = (["task", "family", "seed", "name", "role", "goal_part", "part_id", "shape", "pose", "head_down",
                "x", "y", "z"]
               + [f"{c}_{k}" for c in CAMERAS for k in ("px", "outcome", "conf", "pred")]
               + ["right_region", "any_outcome"])
CLASSICAL_FIELDS = ([f"cl_{c}_{k}" for c in CAMERAS for k in ("outcome", "pred", "conf", "xy_err_mm")]
                    + ["cl_right_head_err_px", "cl_right_tip_err_px"])
LOOK_FIELDS = ["task", "family", "seed", "instruction", "goal", "supported", "outcome", "fixture_ok",
               "chosen_part_id", "chosen_is", "chosen_dist_m", "truth_part_id", "candidates_seen", "detector"]
DUPLICATE_SCENES = ("_bn", "_nb")  # pair order variants: the same scene as pair_*_any, another instruction


def family(task: str) -> str:
    return "public" if task in PUBLIC else task.split("_")[0]


def load_matrix(path: str) -> dict:
    spec = importlib.util.spec_from_file_location("pr20_matrix", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.matrix()


def task_order(matrix_tasks: dict) -> list[str]:
    """Public tasks, then the practice families round robin; the pair order variants (same parts) last."""
    first = {f: [k for k in matrix_tasks if k.startswith(f + "_") and (f != "pair" or k.endswith("_any"))]
             for f in FAMILIES}
    order = list(PUBLIC)
    while any(first.values()):
        order += [first[f].pop(0) for f in FAMILIES if first[f]]
    return order + [k for k in matrix_tasks if k.startswith("pair_") and not k.endswith("_any")]


def resting_pose(env, name: str, part, rot) -> tuple[str, bool | None]:
    """The PR #20 shard labels' rule (start_shards/generate.labels), plus head-down for standing bolts."""
    if part.shape == "bolt":
        c = abs(rot[2, 0])
        if c > np.cos(np.deg2rad(10)):
            pts = env.bolt_points(name)
            return "standing", bool(pts["head"][2] < pts["tip"][2])
        return ("lying" if c < np.sin(np.deg2rad(15)) else "leaning"), None
    return ("on_edge" if abs(rot[2, 2]) < 0.5 else "lying"), None


def project(env, camera: str, point) -> tuple[float, float]:
    """Pixel of a world point in this episode's camera (Keanu's experiments/perception/gen.py)."""
    m, d = env.model, env.data
    cam = m.camera(camera).id
    h, w = 360, 640
    rel = d.cam_xmat[cam].reshape(3, 3).T @ (np.asarray(point, float) - d.cam_xpos[cam])
    focal = (h / 2) / np.tan(np.radians(m.cam_fovy[cam]) / 2)
    if -rel[2] <= 1e-6:
        return float("nan"), float("nan")
    return float((w - 1) / 2 + focal * rel[0] / -rel[2]), float((h - 1) / 2 - focal * rel[1] / -rel[2])


def region(u: float, v: float, w: int = 640, h: int = 360) -> str:
    """3x3 grid cell of the right camera image: r0 is the top row, c0 the left column."""
    return f"r{min(2, int(3 * v / h))}c{min(2, int(3 * u / w))}"


class Auditor:
    def __init__(self, a):
        os.environ.setdefault("MUJOCO_GL", "cgl" if sys.platform == "darwin" else "egl")
        os.environ.setdefault("YOLO_OFFLINE", "1")
        os.environ["RC_WEIGHTS_DIR"] = str(Path(a.weights).resolve())
        sys.path[:0] = [str(Path(a.engine).resolve()), str(Path(a.policy).resolve())]
        import mujoco
        from PIL import Image
        from rc_engine import cell
        from rc_engine.schema import encode_policy_images
        from rc_engine.tasks import tabletop
        from policy.rc_v1 import policy as pol
        from policy.rc_v1.perception import decode_jpeg, nominal_cameras
        self.mujoco, self.Image, self.cell, self.tabletop = mujoco, Image, cell, tabletop
        self.encode, self.decode, self.nominal_cameras, self.pol = encode_policy_images, decode_jpeg, nominal_cameras, pol
        for flag in ("CLASSICAL_FALLBACK", "CLASSICAL_VETO"):  # Keanu's fallback patch (keanu/perception 3b95917)
            if hasattr(pol, flag) and a.classical_flags != "keep":
                setattr(pol, flag, a.classical_flags == "on")
        self.classical = None
        if a.classical:
            try:  # the patched policy's own copy (byte-identical to keanu/perception's file) when it has one
                from policy.rc_v1 import fallback_detect as fd
                self.classical = fd
            except ImportError:
                spec = importlib.util.spec_from_file_location("fallback_detect", a.classical)
                self.classical = sys.modules["fallback_detect"] = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(self.classical)
        self.policy = pol.NataliePolicyV1()
        self.policy.load()
        self.perc = self.policy.perc
        self.perc.device = a.device
        self.out = Path(a.out)

    # ------------------------------------------------------------------ one scene
    def segment(self, env, camera: str, w: int, h: int) -> np.ndarray:
        """Per-pixel MuJoCo geom id (-1 where no geom), as natalie's gen_data._segment."""
        r = env._renderer(w, h)  # noqa: SLF001
        r.update_scene(env.data, camera=camera)
        r.enable_segmentation_rendering()
        try:
            seg = r.render().copy()
        finally:
            r.disable_segmentation_rendering()
        return np.where(seg[..., 1] == self.mujoco.mjtObj.mjOBJ_GEOM, seg[..., 0], -1)

    def scene(self, env, task: str, seed: int):
        obs = env.reset(seed)
        m = env.model  # after the reset: a task with per-seed variants swaps in that seed's scene
        entries = [(tp.name, tp.part, "task") for tp in env.task.parts]
        entries += [(n, env._parts[n].part, "clutter") for n in env.active_clutter]  # noqa: SLF001
        body_inst = {m.body("fixture").id: 1}
        for i, (name, _, _) in enumerate(entries):
            body_inst[env.part_body[name]] = i + 2

        def inst_of_body(b: int) -> int:
            while b > 0:
                if b in body_inst:
                    return body_inst[b]
                b = int(m.body_parentid[b])
            return 0

        geom_inst = np.array([inst_of_body(int(m.geom_bodyid[g])) for g in range(m.ngeom)] + [0], dtype=np.int32)
        b64 = self.encode(obs.images, JPEG_QUALITY)
        views = {c: self.decode(b64[c]) for c in CAMERAS}
        masks = {}
        for c in CAMERAS:
            h, w = views[c].shape[:2]
            seg = self.segment(env, c, w, h)
            masks[c] = geom_inst[np.where(seg >= 0, seg, m.ngeom)]

        # The policy calls detect_parts once per (camera, candidate part); serve all of them, and this
        # audit's own matching, from one detection pass per camera.
        raw, cache = self.perc.detect_parts, {}

        def cached(img, camera, conf=0.25):
            key = (id(img), camera, conf)
            if key not in cache:
                cache[key] = raw(img, camera, conf)
            return [copy.copy(i) for i in cache[key]]  # fresh raw labels each call, as a real re-detect

        self.perc.detect_parts = cached
        fd = sys.modules.get("policy.rc_v1.fallback_detect")
        raw_fd, fd_cache = (fd.find_parts if fd else None), {}
        try:
            fixture, cams = self.look_context(obs, views)
            if fd is not None:
                # One classical pass per camera and scene serves the policy's veto / fallback calls, the
                # identity lookup and the standalone score (kit_only=True is the same list without decoys).
                def find_parts(image_bgr, camera=None, fixture=None, kit_only=False):
                    name = next((c for c in CAMERAS if cams.get(c) is camera), None)
                    if name is None:
                        return raw_fd(image_bgr, camera, fixture, kit_only)
                    if name not in fd_cache:
                        fd_cache[name] = raw_fd(image_bgr, camera, fixture, False)
                    return [q for q in fd_cache[name] if q.in_kit or not kit_only]

                fd.find_parts = find_parts
            dets = {c: cached(views[c], c) for c in CAMERAS}
            if getattr(self.perc, "size_check", False) and hasattr(self.perc, "checked"):
                for c in CAMERAS:  # the metric size relabel (policy-v1 a71ddfd+), with the look's cameras
                    self.perc.checked(dets[c], cams[c])
            parts, fps, det_part = self.match(env, entries, masks, dets)
            look = self.first_look(env, views, entries, dets, det_part, fixture, cams, masks)
            if self.classical is not None:
                fps["classical"] = self.match_classical(env, entries, views, masks, parts, fixture, cams)
        finally:
            self.perc.detect_parts = raw
            if fd is not None:
                fd.find_parts = raw_fd
        return obs, entries, views, masks, parts, fps, look

    def match_classical(self, env, entries, views, masks, parts, fixture, cams) -> dict:
        """Standalone score of the classical detector (fallback_detect.find_parts, kit_only=False) per camera,
        with the look's calibrated cameras and fixture, as the policy patch calls it."""
        m = env.model

        def root(b: int) -> int:
            while int(m.body_parentid[b]) != 0:
                b = int(m.body_parentid[b])
            return b

        fixture_root = root(m.body("fixture").id)
        part_roots = {root(env.part_body[n]) for n, _, _ in entries}
        out = {}
        for c in CAMERAS:
            bgr = np.ascontiguousarray(views[c][..., ::-1])
            t0 = time.perf_counter()
            try:
                found, err = self.classical.find_parts(bgr, cams[c], fixture, kit_only=False), None
            except Exception as exc:  # noqa: BLE001 - record what happens on cameras it was not built for
                found, err = [], f"{type(exc).__name__}: {exc}"
            ms = (time.perf_counter() - t0) * 1000
            h, w = masks[c].shape
            seg = self.segment(env, c, w, h)
            mask = masks[c]
            px = {p["inst"]: int((mask == p["inst"]).sum()) for p in parts}
            assigned, fp = defaultdict(list), []
            for det in found:
                dm = np.asarray(det.mask, bool)
                ids, counts = np.unique(mask[dm], return_counts=True)
                best = None
                for inst, n in zip(ids.tolist(), counts.tolist()):
                    if inst >= 2 and max(n / max(int(dm.sum()), 1), n / max(px[inst], 1)) >= MIN_OVERLAP \
                            and (best is None or n > best[1]):
                        best = (inst, n)
                if best is not None:
                    assigned[best[0]].append(det)
                    continue
                under = seg[dm]
                under = under[under >= 0]
                bodies = [root(int(m.geom_bodyid[g])) for g in under.tolist()]
                kinds = Counter("fixture" if b == fixture_root else "part" if b in part_roots else
                                "scene" if b == 0 else "arm" for b in bodies)
                fp.append({"pred": det.part_id, "in_kit": bool(det.in_kit), "conf": round(float(det.conf), 3),
                           "px": int(dm.sum()), "on": kinds.most_common(1)[0][0] if kinds else "background",
                           "uv": [round(float(v), 1) for v in det.centre_px]})
            for p in parts:
                got = assigned.get(p["inst"], [])
                right = [g for g in got if g.part_id == p["part_id"]]
                n = px[p["inst"]]
                outcome = ("hit" if right else "confused" if got else "miss") if n >= MIN_VISIBLE_PX else \
                    ("not_visible" if n == 0 else "barely_visible") + ("_detected" if right else "")
                cl = {"outcome": outcome, "pred": sorted({g.part_id for g in got if g.part_id != p["part_id"]}),
                      "conf": round(float(max(g.conf for g in right)), 3) if right else None,
                      "on_clutter_as_kit": sorted({g.part_id for g in got if g.in_kit}) if p["role"] == "clutter" else []}
                if right and getattr(right[0], "xy", None) is not None:
                    com = env.data.xipos[env.part_body[p["name"]]]
                    cl["xy_err_mm"] = round(1000 * float(np.linalg.norm(np.asarray(right[0].xy)[:2] - com[:2])), 1)
                if c == "right" and p["shape"] == "bolt" and right and right[0].head_px is not None:
                    pts = env.bolt_points(p["name"])
                    true = {k: np.array(project(env, c, pts[k])) for k in ("head", "tip")}
                    cl["head_err_px"] = round(float(np.linalg.norm(np.asarray(right[0].head_px) - true["head"])), 2)
                    cl["tip_err_px"] = round(float(np.linalg.norm(np.asarray(right[0].tip_px) - true["tip"])), 2)
                p.setdefault("classical", {})[c] = cl
            out[c] = {"false_positives": fp, "ms": round(ms, 1), "error": err, "n": len(found)}
        return out

    def match(self, env, entries, masks, dets):
        """Ground-truth parts with per-camera outcomes, detections on no part, and detection -> part name."""
        goal_parts = {g.part for g in env.task.goals}
        parts, fps, det_part = [], {}, {}
        for i, (name, part, role) in enumerate(entries):
            pos, rot = env.part_pose(name)
            pose, head_down = resting_pose(env, name, part, rot)
            parts.append({"inst": i + 2, "name": name, "role": role, "goal_part": name in goal_parts,
                          "part_id": part.part_id, "shape": part.shape, "pose": pose, "head_down": head_down,
                          "pos": [round(float(v), 4) for v in pos], "cams": {}})
        for c in CAMERAS:
            mask = masks[c]
            px = {p["inst"]: int((mask == p["inst"]).sum()) for p in parts}
            assigned, fps[c] = defaultdict(list), []
            for det in dets[c]:
                ids, counts = np.unique(mask[det.mask], return_counts=True)
                best = None
                for inst, n in zip(ids.tolist(), counts.tolist()):
                    if inst >= 2 and max(n / det.px, n / max(px[inst], 1)) >= MIN_OVERLAP and (best is None or n > best[1]):
                        best = (inst, n)
                det_part[(c, id(det))] = entries[best[0] - 2][0] if best else None
                if best is None:
                    fps[c].append({"pred": det.part_id, "conf": round(det.conf, 3),
                                   "uv": [round(float(x), 1) for x in det.centroid],
                                   "on": "fixture" if (mask[det.mask] == 1).mean() >= MIN_OVERLAP else "background"})
                else:
                    assigned[best[0]].append(det)
            for p in parts:
                got = assigned.get(p["inst"], [])
                right = [g for g in got if g.part_id == p["part_id"]]
                n = px[p["inst"]]
                if n >= MIN_VISIBLE_PX:
                    outcome = "hit" if right else "confused" if got else "miss"
                else:
                    outcome = ("not_visible" if n == 0 else "barely_visible") + ("_detected" if right else "")
                p["cams"][c] = {"px": n, "outcome": outcome,
                                "conf": round(max(g.conf for g in right), 3) if right else None,
                                "pred": sorted({g.part_id for g in got if g.part_id != p["part_id"]}),
                                "relabels": [[g.relabelled_from, g.part_id] for g in got
                                             if getattr(g, "relabelled_from", None)]}
        for p in parts:
            ys, xs = np.nonzero(masks["right"] == p["inst"])
            p["right_uv"] = [round(float(xs.mean()), 1), round(float(ys.mean()), 1)] if len(xs) else None
            if len(xs):
                p["right_region"] = region(xs.mean(), ys.mean())
            else:
                u, v = project(env, "right", p["pos"])
                p["right_region"] = "hidden" if np.isfinite(u) and 0 <= u < 640 and 0 <= v < 360 else "out_of_frame"
            outs = [p["cams"][c]["outcome"] for c in CAMERAS]
            if any(o == "hit" or o.endswith("_detected") for o in outs):
                p["any_outcome"] = "hit"
            elif "confused" in outs:
                p["any_outcome"] = "confused"
            elif "miss" in outs:
                p["any_outcome"] = "miss"
            else:
                p["any_outcome"] = "not_visible"
        return parts, fps, det_part

    def look_context(self, obs, views):
        """Fixture pose and calibrated cameras exactly as the policy's look computes them."""
        perc = self.perc
        nominal = self.nominal_cameras(self.policy.kin.wrist_camera(np.asarray(obs.joint_pos, float)))
        kps = {c: perc.detect_seats(img) for c, img in views.items()}
        fixture = perc.fixture_pose(views, nominal, keypoints=kps)
        return fixture, perc.calibrate_sides(kps, fixture, nominal)

    def first_look(self, env, views, entries, dets, det_part, fixture, cams, masks) -> dict:
        """The policy's look for its first goal, on the start frames (policy.py _act, phase 'look')."""
        pol = self.pol
        instruction = env.spec.instruction
        parsed = pol.parse_goals(instruction)
        goals = [g for g in parsed if pol.supported(g)]
        goal = goals[0] if goals else (parsed[0] if parsed and parsed[0].get("shape") else None)
        row = {"instruction": instruction, "goal": None, "supported": bool(goals), "outcome": "no_goal", "detector": None,
               "fixture_ok": None, "chosen_part_id": None, "chosen_is": None, "chosen_dist_m": None,
               "truth_part_id": None, "candidates_seen": None}
        if goal is None:
            return row
        row["goal"] = {k: goal.get(k) for k in ("shape", "size", "size_mm", "near", "seat", "pose", "on")}
        target = self.policy._choose(goal, views, cams, fixture)  # noqa: SLF001
        row["fixture_ok"] = fixture is not None
        pids = pol.KIT_TARGETS[goal["shape"]]
        if goal.get("size_mm"):
            pids = tuple(p for p in pids if f"_m{goal['size_mm']}" in p) or pids
        row["candidates_seen"] = sorted({d.part_id for c in CAMERAS for d in dets[c] if d.part_id in pids})
        truth = next((g.part for g in env.task.goals
                      if env._parts[g.part].part.shape == goal["shape"]), None)  # noqa: SLF001
        if truth is not None:
            row["truth_part_id"] = env._parts[truth].part.part_id  # noqa: SLF001
        if fixture is None:
            row["outcome"] = "look_failed_fixture"
        elif target is None:
            row["outcome"] = "look_failed_nothing_seen" if not row["candidates_seen"] else "look_failed_refused"
        else:
            # The estimate came from one detection (camera, class, confidence): the part under its mask.
            src = [d for d in dets[target.source] if d.part_id == target.part_id and abs(d.conf - target.conf) < 1e-6]
            chosen = det_part.get((target.source, id(src[0]))) if src else None
            row["detector"] = getattr(target, "detector", "network")
            if row["detector"] == "classical":
                # A fallback estimate comes from one classical Part (same id and confidence) in the right frame,
                # found again with the policy's own copy of the detector: the true part under its mask.
                fd = sys.modules["policy.rc_v1.fallback_detect"]
                bgr = np.ascontiguousarray(views[target.source][..., ::-1])
                src = [q for q in fd.find_parts(bgr, cams[target.source], fixture, kit_only=True)
                       if q.part_id == target.part_id and abs(float(q.conf) - target.conf) < 1e-6]
                if src:
                    under = masks[target.source][np.asarray(src[0].mask, bool)]
                    under = under[under >= 2]
                    if len(under):
                        chosen = entries[int(np.bincount(under).argmax()) - 2][0]
            kind = {n: (r, pt.part_id) for n, pt, r in entries}
            row["chosen_part_id"] = target.part_id
            row["chosen_is"] = f"{chosen}:{kind[chosen][1]}:{kind[chosen][0]}" if chosen else "no_part"
            if truth is not None:  # to the goal part's true centre of mass
                com = env.data.xipos[env.part_body[truth]]
                row["chosen_dist_m"] = round(float(np.linalg.norm(com[:2] - target.xy)), 4)
            row["outcome"] = "right_part" if chosen is not None and chosen == truth else "wrong_part"
        if not row["supported"]:
            row["outcome"] = "unsupported_goal:" + row["outcome"]
        return row

    def natalie_row(self, env, task, seed, obs, entries, masks, folder: Path) -> dict:
        """Write the scene exactly as natalie's perception/gen_data.py _sample does (images, masks, row)."""
        m, d, Image = env.model, env.data, self.Image
        stem = f"{task}__{seed:05d}"
        cams, vis = {}, {}
        for cam in CAMERAS:
            img = obs.images[cam]
            h, w = img.shape[:2]
            Image.fromarray(img).save(folder / "images" / f"{stem}__{cam}.jpg", quality=90)
            mask = masks[cam].astype(np.uint8)
            Image.fromarray(mask).save(folder / "masks" / f"{stem}__{cam}.png")
            cid = m.camera(cam).id
            cams[cam] = {"pos": d.cam_xpos[cid].round(6).tolist(), "xmat": d.cam_xmat[cid].round(6).tolist(),
                         "fovy": float(m.cam_fovy[cid]), "width": w, "height": h}
            for inst in range(1, len(entries) + 2):
                ys, xs = np.nonzero(mask == inst)
                vis.setdefault(inst, {})[cam] = (
                    {"px": int(len(xs)), "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]}
                    if len(xs) else {"px": 0, "bbox": None})
        parts = []
        for i, (name, part, role) in enumerate(entries):
            pos, rot = env.part_pose(name)
            q = np.zeros(4)
            self.mujoco.mju_mat2Quat(q, np.asarray(rot, dtype=float).reshape(9))
            parts.append({"name": name, "role": role, "part_id": part.part_id, "shape": part.shape,
                          "pos": np.asarray(pos).round(6).tolist(), "quat": q.round(6).tolist(),
                          "rot": np.asarray(rot).round(6).reshape(9).tolist(), "views": vis[i + 2]})
        fp = env.fixture_pose
        return {"id": stem, "task": task, "seed": seed, "instruction": env.spec.instruction,
                "base_z": float(self.cell.BASE_Z),
                "fixture": {"x": float(fp.x), "y": float(fp.y), "yaw": float(fp.yaw), "views": vis[1]},
                "parts": parts, "cameras": cams,
                "proprio": {"joint_pos": obs.joint_pos.round(6).tolist(), "gripper": float(obs.gripper),
                            "ee_pos": obs.ee_pos.round(6).tolist(), "ee_quat": obs.ee_quat.round(6).tolist()}}

    # ------------------------------------------------------------------ the loop
    def run(self, tasks: list[str], matrix_tasks: dict, seeds: range, shard: str) -> None:
        out, missed = self.out, self.out / "missed"
        (missed / "images").mkdir(parents=True, exist_ok=True)
        (missed / "masks").mkdir(parents=True, exist_ok=True)
        scenes_path = out / f"scenes-{shard}.jsonl"
        done = set()
        if scenes_path.exists():
            done = {(r["task"], r["seed"]) for r in map(json.loads, scenes_path.read_text().splitlines())}
        parts_path, looks_path = out / f"parts-{shard}.csv", out / f"looks-{shard}.csv"
        new_parts, new_looks = not parts_path.exists(), not looks_path.exists()
        with open(scenes_path, "a") as sf, open(parts_path, "a", newline="") as pf, \
                open(looks_path, "a", newline="") as lf, open(missed / f"labels-{shard}.jsonl", "a") as mf:
            pw = csv.DictWriter(pf, PART_FIELDS + (CLASSICAL_FIELDS if self.classical is not None else []))
            lw = csv.DictWriter(lf, LOOK_FIELDS)
            if new_parts:
                pw.writeheader()
            if new_looks:
                lw.writeheader()
            for task in tasks:
                todo = [s for s in seeds if (task, s) not in done]
                if not todo:
                    continue
                t0 = time.time()
                env = (self.tabletop.TabletopEnv(task) if task in PUBLIC else
                       self.tabletop.TabletopEnv(self.tabletop.TableTask.from_json(matrix_tasks[task],
                                                                                    default_visibility="public")))
                try:
                    for seed in todo:
                        obs, entries, views, masks, parts, fps, look = self.scene(env, task, seed)
                        bad = not task.endswith(DUPLICATE_SCENES) and any(
                            p["role"] == "task" and p["cams"][c]["outcome"] in ("miss", "confused")
                            for p in parts for c in CAMERAS)
                        if bad:
                            mf.write(json.dumps(self.natalie_row(env, task, seed, obs, entries, masks, missed)) + "\n")
                        for p in parts:
                            row = {"task": task, "family": family(task), "seed": seed, "x": p["pos"][0],
                                   "y": p["pos"][1], "z": p["pos"][2], "right_region": p["right_region"],
                                   "any_outcome": p["any_outcome"],
                                   **{k: p[k] for k in ("name", "role", "goal_part", "part_id", "shape", "pose",
                                                        "head_down")}}
                            for c in CAMERAS:
                                cc = p["cams"][c]
                                row.update({f"{c}_px": cc["px"], f"{c}_outcome": cc["outcome"], f"{c}_conf": cc["conf"],
                                            f"{c}_pred": "|".join(cc["pred"])})
                                if "classical" in p:
                                    cl = p["classical"][c]
                                    row.update({f"cl_{c}_outcome": cl["outcome"], f"cl_{c}_pred": "|".join(cl["pred"]),
                                                f"cl_{c}_conf": cl["conf"], f"cl_{c}_xy_err_mm": cl.get("xy_err_mm")})
                            if "classical" in p:
                                row.update({"cl_right_head_err_px": p["classical"]["right"].get("head_err_px"),
                                            "cl_right_tip_err_px": p["classical"]["right"].get("tip_err_px")})
                            pw.writerow(row)
                        lw.writerow({"task": task, "family": family(task), "seed": seed,
                                     **{k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in look.items()}})
                        sf.write(json.dumps({"task": task, "family": family(task), "seed": seed, "missed_written": bad,
                                             "instruction": env.spec.instruction, "parts": parts,
                                             "false_positives": fps, "first_look": look}) + "\n")
                        for f in (sf, pf, lf, mf):
                            f.flush()
                finally:
                    env.close()
                print(f"{task}: {len(todo)} scenes in {time.time() - t0:.1f} s", flush=True)


# ---------------------------------------------------------------------- report
def rate(rows, key="right_outcome", bad=("miss",)):
    n = len(rows)
    return (sum(r[key] in bad for r in rows) / n if n else float("nan")), n


def report(out: Path) -> str:
    looks = [r for p in sorted(out.glob("looks-*.csv")) for r in csv.DictReader(open(p))]
    # pair_*_bn / pair_*_nb reset to exactly the same scene as pair_*_any (only the instruction differs), so
    # they count once in the detection tables; the first-look table keeps them (the first goal differs).
    parts = [r for p in sorted(out.glob("parts-*.csv")) for r in csv.DictReader(open(p))
             if not (r["family"] == "pair" and not r["task"].endswith("_any"))]
    scenes = len({(r["task"], r["seed"]) for r in parts})
    vis = [r for r in parts if r["right_outcome"] in ("hit", "miss", "confused")]
    task_vis = [r for r in vis if r["role"] == "task"]
    lines = [f"# Detection coverage audit: {scenes} distinct scenes ({len(looks)} with the pair order variants), "
             f"{len({r['task'] for r in looks})} tasks", ""]

    def pct(x):
        return "n/a" if x != x else f"{100 * x:.0f}%"

    def table(title, rows, header, key, cols):
        lines.extend([f"## {title}", "", "| " + " | ".join([header] + [c[0] for c in cols]) + " |",
                      "|" + "---|" * (len(cols) + 1)])
        groups = defaultdict(list)
        for r in rows:
            groups[key(r)].append(r)
        for k in sorted(groups):
            lines.append("| " + " | ".join([str(k)] + [f(groups[k]) for _, f in cols]) + " |")
        lines.append("")

    def right_cols():
        return [("n visible (right)", lambda g: str(len(g))),
                ("missed", lambda g: pct(rate(g)[0])),
                ("confused", lambda g: pct(rate(g, bad=("confused",))[0]))]

    any_rows = [r for r in parts if r["any_outcome"] != "not_visible"]
    lines += ["Right camera, parts with at least %d true pixels in it. `missed`: no detection on the part; "
              "`confused`: only wrong-class detections on it. Task parts include decoys; clutter is the "
              "random washer_m12 / nut_m16 / washer_m20 pool." % MIN_VISIBLE_PX, ""]
    for label, rows in (("task parts", task_vis), ("clutter", [r for r in vis if r["role"] == "clutter"])):
        mr, n = rate(rows)
        cr, _ = rate(rows, bad=("confused",))
        lines.append(f"- {label}: {n} visible in the right camera, missed {pct(mr)}, confused {pct(cr)}")
    for label, rows in (("task parts", [r for r in any_rows if r["role"] == "task"]),
                        ("goal parts only", [r for r in any_rows if r["goal_part"] == "True"])):
        lines.append(f"- {label}, ANY camera (what the policy's look needs): {len(rows)} visible somewhere, "
                     f"missed everywhere {pct(rate(rows, 'any_outcome')[0])}, only confused "
                     f"{pct(rate(rows, 'any_outcome', ('confused',))[0])}")
    lines.append("")
    any_missed = ("any-camera missed (n)", lambda g: "%s (%d)" % (
        pct(rate([r for r in g if r["any_outcome"] != "not_visible"], "any_outcome")[0]),
        len([r for r in g if r["any_outcome"] != "not_visible"])))
    task_rows = [r for r in parts if r["role"] == "task"]
    table("By part and resting pose (task parts)", task_rows, "part, pose", lambda r: f"{r['part_id']} {r['pose']}",
          [("n visible (right)", lambda g: str(sum(r["right_outcome"] in ("hit", "miss", "confused") for r in g))),
           ("right missed", lambda g: pct(rate([r for r in g if r["right_outcome"] in ("hit", "miss", "confused")])[0])),
           ("right confused", lambda g: pct(rate([r for r in g if r["right_outcome"] in ("hit", "miss", "confused")],
                                                  bad=("confused",))[0])),
           any_missed])
    table("By family (task parts)", task_rows, "family", lambda r: r["family"],
          [("n visible (right)", lambda g: str(sum(r["right_outcome"] in ("hit", "miss", "confused") for r in g))),
           ("right missed", lambda g: pct(rate([r for r in g if r["right_outcome"] in ("hit", "miss", "confused")])[0])),
           any_missed])
    goal_rows = [r for r in parts if r["goal_part"] == "True" and r["any_outcome"] != "not_visible"]
    table("Goal parts (the part the first instruction names), any camera", goal_rows, "family", lambda r: r["family"],
          [("n", lambda g: str(len(g))), ("missed everywhere", lambda g: pct(rate(g, "any_outcome")[0])),
           ("only wrong class", lambda g: pct(rate(g, "any_outcome", ("confused",))[0]))])
    def size_bucket(r):
        px = int(r["right_px"])
        return "1000+ px" if px >= 1000 else f"{200 * (px // 200):04d}-{200 * (px // 200) + 199:04d} px"

    table("Right camera by the part's visible size (task parts)", task_vis, "true pixels in the right image",
          size_bucket, right_cols())
    table("Right camera by 3x3 image region (task parts; r0 = top row, c0 = left column)", task_vis, "region",
          lambda r: r["right_region"], right_cols())
    table("Right camera by part, clutter", [r for r in vis if r["role"] == "clutter"], "part", lambda r: r["part_id"],
          right_cols())
    conf = Counter()
    for r in parts:
        for c in CAMERAS:
            for p in filter(None, r[f"{c}_pred"].split("|")):
                conf[(c, r["part_id"], p)] += 1
    lines += ["## Wrong-class detections on a part (all roles; camera, true -> predicted, count)", ""]
    lines += [f"- {c}: {t} -> {p}: {n}" for (c, t, p), n in sorted(conf.items(), key=lambda kv: -kv[1])] or ["- none"]
    lines.append("")
    lines += ["## First look, replayed with the policy's own code on the start frames", "",
              "`look_failed_nothing_seen`: no candidate part detected in any camera; `look_failed_refused`: "
              "candidates seen but _choose returned none (for 'small'/'large', only one size in view); "
              "`unsupported_goal:`: the policy skips this goal today (stand / ring), looked up anyway.", ""]
    by = defaultdict(Counter)
    for r in looks:
        if r["task"].endswith("_bn"):
            continue  # same scene and same first goal (the bolt) as pair_*_any
        fam = r["family"] + (" (nut first)" if r["task"].endswith("_nb") else " (bolt first)" if r["family"] == "pair" else "")
        by[fam][r["outcome"]] += 1
    for f in sorted(by):
        lines.append(f"- {f}: " + ", ".join(f"{k} {v}" for k, v in by[f].most_common()))
    lines.append("")
    relabels = Counter()
    for f in sorted(out.glob("scenes-*.jsonl")):
        for sc in map(json.loads, open(f)):
            if sc["family"] == "pair" and not sc["task"].endswith("_any"):
                continue
            for p in sc["parts"]:
                for c in CAMERAS:
                    for before, after in p["cams"][c].get("relabels", []):
                        relabels["fixed" if after == p["part_id"] else "broke" if before == p["part_id"]
                                 else "wrong to wrong"] += 1
    if relabels:
        lines += ["Metric size relabels on detections of a part (all cameras): "
                  + ", ".join(f"{k} {v}" for k, v in relabels.most_common()), ""]
    kept = [r for r in looks if not r["task"].endswith("_bn") and r["truth_part_id"]]
    share = lambda g, end: pct(sum(r["outcome"].endswith(end) for r in g) / len(g))  # noqa: E731
    table("First look by the goal's part (all families; unsupported goals included)", kept, "goal part",
          lambda r: r["truth_part_id"],
          [("n", lambda g: str(len(g))), ("right part", lambda g: share(g, "right_part")),
           ("nothing seen", lambda g: share(g, "nothing_seen")), ("wrong part", lambda g: share(g, "wrong_part")),
           ("refused", lambda g: share(g, "refused"))])
    wrong = Counter((r["truth_part_id"], r["chosen_is"].split(":", 1)[1]) for r in kept if r["outcome"].endswith("wrong_part"))
    lines += ["Wrong picks (goal part -> the part actually chosen, kit id and role): "
              + (", ".join(f"{t} -> {c} x{n}" for (t, c), n in wrong.most_common()) or "none"), ""]
    return "\n".join(lines)


def report_classical(out: Path, baseline: Path | None) -> str:
    """Standalone tables for the classical detector (cl_* columns) and, with a baseline run of the same
    network without the fallback, the first look with and without it."""
    seen, parts = set(), []
    for f in sorted(out.glob("parts-*.csv")):
        for r in csv.DictReader(open(f)):
            k = (r["task"], r["seed"], r["name"])
            if k not in seen and not (r["family"] == "pair" and not r["task"].endswith("_any")):
                seen.add(k)
                parts.append(r)
    scenes = [json.loads(line) for f in sorted(out.glob("scenes-*.jsonl")) for line in open(f)]
    scenes = list({(sc["task"], sc["seed"]): sc for sc in scenes
                   if not (sc["family"] == "pair" and not sc["task"].endswith("_any"))}.values())
    lines = [f"# Classical fallback detector: {len(scenes)} distinct scenes", ""]

    def pct(x, n):
        return f"{100 * x / n:.0f}%" if n else "n/a"

    def q(vals, f):
        vals = sorted(vals)
        return f"{vals[min(len(vals) - 1, int(f * len(vals)))]:.1f}" if vals else "n/a"

    standalone = bool(parts) and "cl_right_outcome" in parts[0]
    if not standalone:
        lines += ["(No standalone columns in this run: it was made without --classical.)", ""]
    lines += [] if not standalone else ["## Per part and resting pose, task parts (goal parts and decoys)", "",
              "`found`: a classical detection on the part; `right size`: one with its part id. Network = "
              "the run's part detector on the same camera.", "",
              "| part, pose | right n | right: found | right: right size | network right size | left n | left right size "
              "| wrist n | wrist right size |", "|---|---|---|---|---|---|---|---|---|"]
    if standalone:
        groups = defaultdict(list)
        for r in parts:
            if r["role"] == "task":
                groups[f"{r['part_id']} {r['pose']}"].append(r)
        vis = ("hit", "miss", "confused")
        for k in sorted(groups):
            g = groups[k]
            cells = [k]
            for c in ("right", "left", "wrist"):
                v = [r for r in g if r[f"cl_{c}_outcome"] in vis]
                hits = sum(r[f"cl_{c}_outcome"] == "hit" for r in v)
                if c == "right":
                    cells += [str(len(v)), pct(sum(r["cl_right_outcome"] in ("hit", "confused") for r in v), len(v)),
                              pct(hits, len(v)), pct(sum(r["right_outcome"] == "hit" for r in v), len(v))]
                else:
                    cells += [str(len(v)), pct(hits, len(v))]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
        for c in ("right", "left", "wrist"):
            v = [r for r in parts if r["role"] == "task" and r[f"cl_{c}_outcome"] in vis]
            nv = [r for r in parts if r["role"] == "task" and r[f"{c}_outcome"] in vis]
            lines.append(f"- {c} camera, task parts visible: classical right size {pct(sum(r[f'cl_{c}_outcome'] == 'hit' for r in v), len(v))}, "
                         f"found {pct(sum(r[f'cl_{c}_outcome'] in ('hit', 'confused') for r in v), len(v))} (n={len(v)}); "
                         f"network right size {pct(sum(r[f'{c}_outcome'] == 'hit' for r in nv), len(nv))}")
        if "cl_right_xy_err_mm" in parts[0]:
            lines += ["", "World position of right-size classical parts, right camera, vs the true centre of mass "
                      "(the camera is the look's calibrated one):", ""]
            for k in sorted(groups):
                errs = [float(r["cl_right_xy_err_mm"]) for r in groups[k] if r.get("cl_right_xy_err_mm")]
                if errs:
                    lines.append(f"- {k}: median {q(errs, .5)} mm, p90 {q(errs, .9)} mm (n={len(errs)})")
        head = [float(r["cl_right_head_err_px"]) for r in parts if r.get("cl_right_head_err_px")]
        tip = [float(r["cl_right_tip_err_px"]) for r in parts if r.get("cl_right_tip_err_px")]
        lines += ["", f"- bolt keypoints, right camera, right-size bolts (n={len(head)}): head error median {q(head, .5)} px, "
                  f"p90 {q(head, .9)} px; tip median {q(tip, .5)} px, p90 {q(tip, .9)} px", ""]
        lines += ["## False positives (classical detections on no part), per camera", ""]
        for c in CAMERAS:
            fps = [fp for sc in scenes for fp in sc["false_positives"]["classical"][c]["false_positives"]]
            errs = Counter(sc["false_positives"]["classical"][c]["error"] for sc in scenes
                           if sc["false_positives"]["classical"][c]["error"])
            ms = [sc["false_positives"]["classical"][c]["ms"] for sc in scenes]
            kit = [fp for fp in fps if fp["in_kit"]]
            lines.append(f"- {c}: {len(fps)} in {len(scenes)} images ({len(kit)} labelled as kit parts); on "
                         + ", ".join(f"{k} {v}" for k, v in Counter(fp["on"] for fp in fps).most_common())
                         + "; kit labels " + ", ".join(f"{k} {v}" for k, v in Counter(fp["pred"] for fp in kit).most_common())
                         + f"; runtime median {q(ms, .5)} ms, p90 {q(ms, .9)} ms"
                         + (f"; exceptions: {dict(errs)}" if errs else ""))
            clut = Counter(lbl for sc in scenes for pp in sc["parts"] if pp["role"] == "clutter"
                           for lbl in pp["classical"][c]["on_clutter_as_kit"])
            lines.append(f"  - clutter parts read as kit parts: " + (", ".join(f"{k} {v}" for k, v in clut.most_common()) or "none"))
        lines.append("")

    def looks_of(path):
        rows = [r for f in sorted(path.glob("looks-*.csv")) for r in csv.DictReader(open(f))]
        return {(r["task"], r["seed"]): r for r in rows if not r["task"].endswith(("_bn", "_nb")) and r["truth_part_id"]}

    now = looks_of(out)
    lines += ["## First look by the goal's part", "",
              "| goal part | n | with fallback: right part | of which classical | wrong part | nothing | baseline network alone |",
              "|---|---|---|---|---|---|---|"]
    base = looks_of(baseline) if baseline else {}
    by = defaultdict(list)
    for k, r in now.items():
        by[r["truth_part_id"]].append((r, base.get(k)))
    for pid in sorted(by):
        g = by[pid]
        n = len(g)
        right = [r for r, _ in g if r["outcome"].endswith("right_part")]
        lines.append(f"| {pid} | {n} | {pct(len(right), n)} | {sum(r['detector'] == 'classical' for r in right)} | "
                     f"{pct(sum(r['outcome'].endswith('wrong_part') for r, _ in g), n)} | "
                     f"{pct(sum('look_failed' in r['outcome'] for r, _ in g), n)} | "
                     + (pct(sum(b['outcome'].endswith('right_part') for _, b in g if b), sum(1 for _, b in g if b)) if base else "n/a")
                     + " |")
    wrong = Counter((r["truth_part_id"], r["chosen_is"].split(":", 1)[-1], r["detector"])
                    for r in now.values() if r["outcome"].endswith("wrong_part"))
    dist = [float(r["chosen_dist_m"]) * 1000 for r in now.values()
            if r["detector"] == "classical" and r["outcome"].endswith("right_part") and r["chosen_dist_m"]]
    lines += ["", "Wrong picks (goal part -> chosen part, detector): "
              + (", ".join(f"{t} -> {c} ({d}) x{n}" for (t, c, d), n in wrong.most_common()) or "none"),
              f"Position error of classical picks of the right part (estimate xy vs true centre, n={len(dist)}): "
              f"median {q(dist, .5)} mm, p90 {q(dist, .9)} mm", ""]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--engine", required=True)
    r.add_argument("--policy", required=True, help="folder holding policy/rc_v1 (natalie's commit)")
    r.add_argument("--weights", required=True, help="Hugging Face snapshot holding rc_v1/part_seg.pt")
    r.add_argument("--matrix", required=True, help="experiments/synthetic_data/matrix.py from PR #20")
    r.add_argument("--seeds", default="0:10")
    r.add_argument("--out", required=True)
    r.add_argument("--shard", default="0/1", help="k/n: this process takes every n-th task from k")
    r.add_argument("--tasks", default="", help="comma list to restrict to")
    r.add_argument("--device", default="cpu")
    r.add_argument("--note", default="", help="free text kept in run.json (policy commit, weights revision)")
    r.add_argument("--classical", default="", help="fallback_detect.py to score standalone on every camera")
    r.add_argument("--classical-flags", choices=("on", "off", "keep"), default="keep",
                   help="set the policy's CLASSICAL_FALLBACK / CLASSICAL_VETO flags (Keanu's patch)")
    p = sub.add_parser("report")
    p.add_argument("out")
    p.add_argument("--classical", action="store_true", help="the classical detector's tables")
    p.add_argument("--baseline", default="", help="a run of the same network without the fallback")
    a = ap.parse_args()
    if a.cmd == "report" and a.classical:
        text = report_classical(Path(a.out), Path(a.baseline) if a.baseline else None)
        (Path(a.out) / "classical.md").write_text(text + "\n")
        print(text)
        return
    if a.cmd == "report":
        text = report(Path(a.out))
        (Path(a.out) / "summary.md").write_text(text + "\n")
        print(text)
        return
    matrix_tasks = load_matrix(a.matrix)
    order = task_order(matrix_tasks)
    if a.tasks:
        order = [t for t in order if t in set(a.tasks.split(","))]
    k, n = map(int, a.shard.split("/"))
    first, last = map(int, a.seeds.split(":"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "run.json").write_text(json.dumps({
        "engine_published_from": (Path(a.engine).parent / "PUBLISHED_FROM").read_text().strip(),
        "matrix_sha256": hashlib.sha256(Path(a.matrix).read_bytes()).hexdigest(),
        "part_seg_sha256": hashlib.sha256((Path(a.weights) / "rc_v1" / "part_seg.pt").read_bytes()).hexdigest(),
        "seeds": [first, last], "tasks": order, "device": a.device, "note": a.note,
        "RC_SIZE_CHECK": os.environ.get("RC_SIZE_CHECK")}, indent=1))
    Auditor(a).run(order[k::n], matrix_tasks, range(first, last), f"{k}of{n}")


if __name__ == "__main__":
    main()
