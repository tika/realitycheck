"""Render labelled perception data from the organisers' engine, in-process.

For each (task, seed) it resets the engine with the public variation profile and saves, per policy
camera (wrist, left, right):
  - the RGB frame as JPEG (quality 90, like the engine's default wire encoding)
  - an instance mask PNG: 0 background, 1 fixture, 2.. the parts in labels["parts"] order
and one JSON line of ground truth: instruction, fixture pose, every part on the table (task parts and
active clutter) with its kit type and pose, per-camera pixel counts and boxes, and each camera's pose and
field of view (after the episode's camera jitter).

Frames: poses are in the MuJoCo world frame. The policy's proprio (ee_pos) is in the robot base frame,
which is the world shifted by `base_z` in z: base = world - [0, 0, base_z].

Usage (engine venv; the pack is not in this repo):
  RC_ENGINE_SRC=~/Desktop/hackathons/rc-pack/reality-check-practice/engine \
  $RC_ENGINE_SRC/.venv/bin/python perception/gen_data.py --out ~/Desktop/hackathons/rc-data/v1 \
      --tasks bolt_to_tray,bolt_and_nut_to_fixture --seeds 0:500 --workers 8
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path

CAMERAS = ("wrist", "left", "right")


def _engine_path() -> str:
    return os.path.expanduser(os.environ.get(
        "RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack/reality-check-practice/engine"))


def _setup():
    os.environ.setdefault("MUJOCO_GL", "cgl" if sys.platform == "darwin" else "egl")
    sys.path.insert(0, _engine_path())


def _mat2quat(mat):
    import mujoco
    import numpy as np
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, np.asarray(mat, dtype=float).reshape(9))
    return q  # wxyz


def _segment(env, camera: str, w: int, h: int):
    """Per-pixel MuJoCo geom ids for one camera (-1 where nothing is hit)."""
    r = env._renderer(w, h)
    r.update_scene(env.data, camera=camera)
    r.enable_segmentation_rendering()
    try:
        seg = r.render().copy()
    finally:
        r.disable_segmentation_rendering()
    return seg[..., 0]  # objid; objtype is seg[..., 1] (geoms only here)


def _sample(env, task: str, seed: int, out: Path, options: dict | None = None) -> dict:
    import mujoco
    import numpy as np
    from PIL import Image
    from rc_engine import cell

    obs = env.reset(seed, options) if options else env.reset(seed)
    m, d = env.model, env.data

    # Parts on the table: the task's parts plus whichever clutter this episode activated.
    entries = [(tp.name, tp.part, "task") for tp in env.task.parts]
    for name in env.active_clutter:  # env._parts: name -> TaskPart, task parts and clutter slots
        entries.append((name, env._parts[name].part, "clutter"))

    # Body id -> instance id (1 fixture, 2.. parts).
    body_to_inst = {m.body("fixture").id: 1}
    for i, (name, _, _) in enumerate(entries):
        body_to_inst[m.body(f"part_{name}").id] = i + 2

    def inst_of_body(b: int) -> int:
        # Walk up to a labelled ancestor (meshes may hang off child bodies).
        while b > 0:
            if b in body_to_inst:
                return body_to_inst[b]
            b = int(m.body_parentid[b])
        return 0

    geom_to_inst = np.array([inst_of_body(int(m.geom_bodyid[g])) for g in range(m.ngeom)] + [0], dtype=np.uint8)

    stem = f"{task}__{seed:05d}"
    cams, vis = {}, {}
    for cam in CAMERAS:
        img = obs.images[cam]
        h, w = img.shape[:2]
        Image.fromarray(img).save(out / "images" / f"{stem}__{cam}.jpg", quality=90)
        seg = _segment(env, cam, w, h)
        mask = geom_to_inst[np.where(seg >= 0, seg, m.ngeom)]
        Image.fromarray(mask).save(out / "masks" / f"{stem}__{cam}.png")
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
        parts.append({"name": name, "role": role, "part_id": part.part_id, "shape": part.shape,
                      "pos": np.asarray(pos).round(6).tolist(), "quat": _mat2quat(rot).round(6).tolist(),
                      "rot": np.asarray(rot).round(6).reshape(9).tolist(), "views": vis[i + 2]})
    fp = env.fixture_pose
    return {"id": stem, "task": task, "seed": seed, "instruction": env.spec.instruction,
            "base_z": float(cell.BASE_Z),
            "fixture": {"x": float(fp.x), "y": float(fp.y), "yaw": float(fp.yaw), "views": vis[1]},
            "parts": parts, "cameras": cams,
            "proprio": {"joint_pos": obs.joint_pos.round(6).tolist(), "gripper": float(obs.gripper),
                        "ee_pos": obs.ee_pos.round(6).tolist(), "ee_quat": obs.ee_quat.round(6).tolist()}}


def _worker(args):
    task, seeds, out, profile_dir, packs_dir = args
    _setup()
    from rc_engine.tasks.tabletop import TabletopEnv
    options = None
    if profile_dir:  # a directory holding profiles/eval.json, served as the "eval" profile
        from rc_engine.tasks import variation
        if variation.load_eval_profile(profile_dir) is None:
            raise SystemExit(f"no profiles/eval.json under {profile_dir}")
        options = {"profile": "eval"}
    out = Path(out)
    if packs_dir and (Path(packs_dir) / f"{task}.json").exists():
        # Practice tasks from a pack: load only this task's file (engines load packs eagerly, ~1.5 GB each).
        import shutil
        import tempfile
        from rc_engine.packs import load_packs
        from rc_engine.tasks import builtin_catalog
        one = Path(tempfile.mkdtemp(prefix="pack_"))
        shutil.copy(Path(packs_dir) / f"{task}.json", one / f"{task}.json")
        catalog = builtin_catalog()
        load_packs(str(one), catalog)
        env = catalog.make(task)
    else:
        env = TabletopEnv(task)
    rows = []
    for seed in seeds:
        try:
            rows.append(_sample(env, task, seed, out, options))
        except Exception as exc:  # keep going; report at the end
            rows.append({"id": f"{task}__{seed:05d}", "error": repr(exc)})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--tasks", default="bolt_to_tray,bolt_and_nut_to_fixture")
    ap.add_argument("--seeds", default="0:100", help="start:stop")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--chunk", type=int, default=25)
    ap.add_argument("--profile-dir", default="", help="directory with profiles/eval.json to render under (stress tests)")
    ap.add_argument("--task-packs", default="", help="directory of practice task JSONs; --tasks all = every task in it")
    a = ap.parse_args()

    out = Path(os.path.expanduser(a.out))
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "masks").mkdir(parents=True, exist_ok=True)
    lo, hi = (int(x) for x in a.seeds.split(":"))
    profile_dir = os.path.expanduser(a.profile_dir) if a.profile_dir else ""
    packs_dir = os.path.expanduser(a.task_packs) if a.task_packs else ""
    tasks = sorted(p.stem for p in Path(packs_dir).glob("*.json")) if a.tasks == "all" else a.tasks.split(",")
    jobs = [(t, list(range(s, min(s + a.chunk, hi))), str(out), profile_dir, packs_dir)
            for t in tasks for s in range(lo, hi, a.chunk)]
    t0, n, errors = time.time(), 0, 0
    with open(out / "labels.jsonl", "a") as f, mp.get_context("spawn").Pool(a.workers) as pool:
        for rows in pool.imap_unordered(_worker, jobs):
            for row in rows:
                f.write(json.dumps(row) + "\n")
                n += 1
                errors += "error" in row
            f.flush()
            print(f"{n} samples, {errors} errors, {n / (time.time() - t0):.1f}/s", flush=True)
    print(f"done: {n} samples ({errors} errors) in {time.time() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
