"""Record labelled wrist survey views of bolts (all three sizes, lying / standing / leaning).

Same idea as jooncodex's experiments/astra_act_pocket/scenes.py: reset the organisers' engine at a seed, copy
the episode (parts, fixture mocap) into a scratch MjData, put the arm at the survey pose the policy would use,
render the wrist camera and save the JPEG with the engine's true part poses as labels.

The survey pose is the survey layer's (policy/rc_v1/survey.survey_pose: close oblique look, ~0.42 m and ~35 deg
off vertical, reachability simulated with the Mover's IK) aimed at a rough target = the true bolt centre plus a
side-camera-like error. One view per bolt in the scene (targets and distractor bolts alike) plus a few views
aimed at nuts / washers / empty table (the abstain class when no bolt is near the aim point).

Each job is one synthetic task JSON (random spawn anchors, poses, distractors, clutter) run for many seeds with the
public or the wide eval profile (lighting, rooms, fixture pose, clutter).

  python -m experiments.bolt_spec.scenes OUT_DIR --job-seed 0 --jobs 2 --seeds 20
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

SIZES = ("bolt_m16x50", "bolt_m24x70", "bolt_m30x100")
POSES = ("lying", "standing", "leaning")
OTHERS = ("nut_m24", "nut_m30", "nut_m36", "washer_m33")
CLUTTER = ("washer_m12", "nut_m16", "washer_m20")
GATE = 0.06
ROOMS = ("real_cell", "industrial_bay", "workshop", "office")
ROOM_W = (0.4, 0.25, 0.25, 0.1)


def _valid(task: dict) -> bool:
    from rc_engine.tasks.tabletop import load_task_file
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "t.json"
        path.write_text(json.dumps(task))
        try:
            load_task_file(path, default_visibility="hidden")
            return True
        except ValueError:
            return False


def make_task(rng: np.random.Generator, name: str) -> dict:
    """A synthetic bolt task: one target bolt (any size, any pose), 0-2 other bolts, maybe a nut or washer.
    Parts are added one by one, each anchor redrawn until the engine accepts the layout (in reach, off the
    fixture footprint, not touching)."""
    size = SIZES[rng.integers(3)]
    pose_w = {"lying": 1, "standing": 1, "leaning": 1.3}

    # practice anchors are (0.69, -0.17) and (0.67, -0.36); spread wider, incl. table edges, the far / far-right
    # zone the side cameras barely see and the +y side beyond the tray (JSON coordinates, before the layout shift)
    def anchor():
        return [float(rng.uniform(0.40, 0.95)), float(rng.uniform(-0.46, 0.40))]

    base = {"task_id": name, "kind": "tabletop", "visibility": "public",
            "instruction": f"Place the bolt {size.split('_')[1]} in the tray.",
            "parts": [], "goals": [{"part": "target", "seat": "tray"}], "ordered": False,
            "clutter": [{"part": c} for c in CLUTTER], "spawn_swap": False}
    wanted = [("target", size, pose_w)]
    for i in range(int(rng.integers(0, 3))):
        wanted.append((f"other{i}", SIZES[rng.integers(3)],
                       {"lying": 2, "standing": 1, "leaning": 1} if i == 0 else "lying"))
    if rng.random() < 0.6:
        o = OTHERS[rng.integers(len(OTHERS))]
        wanted.append(("extra", o, {"lying": 1, "on_edge": 1} if o.startswith("nut") else "lying"))
    for pid, part, pose in wanted:
        jit = float(rng.choice([0.02, 0.04, 0.06]))
        for _ in range(60):
            cand = {"id": pid, "part": part, "spawn": {"xy": anchor(), "jitter": [jit, jit],
                                                        "yaw_jitter_deg": 180, "pose": pose}}
            trial = {**base, "parts": base["parts"] + [cand]}
            if _valid(trial):
                base = trial
                break
        else:
            if pid == "target":
                raise RuntimeError("no target layout")
    if len(base["parts"]) >= 2 and rng.random() < 0.5:
        base["spawn_swap"] = True
    return base


def rest_pose(head, tip) -> str:
    axis = np.asarray(head, float) - np.asarray(tip, float)
    tilt = math.degrees(math.acos(abs(axis[2]) / np.linalg.norm(axis)))  # 0: vertical
    if tilt < 10 and head[2] < tip[2]:
        return "standing"
    if tilt > 65:
        return "lying"
    return "leaning"


def record(out: Path, job_seed: int, jobs: int, seeds: int, profile_dir: str | None, quality=(80, 95),
           practice: str | None = None, practice_dir: str | None = None):
    import mujoco
    from PIL import Image
    from rc_engine.tasks import variation
    from rc_engine.tasks.tabletop import TabletopEnv, load_task_file

    from policy.rc_v1 import survey as sv
    from policy.rc_v1.geometry import CELL
    from policy.rc_v1.kinematics import Kinematics

    if profile_dir:
        variation.load_eval_profile(profile_dir)
    kin = Kinematics()
    home = np.asarray(CELL["home_q"], float)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for j in range(job_seed, job_seed + jobs):
        rng = np.random.default_rng(1000 + j)
        name = f"bspec_{j}"
        task = make_task(rng, name)
        if practice:   # a practice task as is (held-out check on the end-to-end task family), seeds j*1000+k
            name = practice
            task = json.loads((Path(practice_dir) / f"{practice}.json").read_text())
        env = None
        for _try in range(30):   # the engine refuses spawn regions over the fixture: draw again
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / f"{name}.json"
                    path.write_text(json.dumps(task))
                    env = TabletopEnv(load_task_file(path, default_visibility="hidden"))
                break
            except ValueError as exc:
                if practice:
                    raise
                print("task refused:", exc, file=sys.stderr)
                task = make_task(rng, name)
        if env is None:
            continue
        env.render = False
        try:
            for k in range(seeds):
                seed = j * 1000 + k
                # rooms matter most for perception (domain sweep: real_cell 14/83 vs office 44/112): the eval
                # profile draws them uniformly; the public resets pick one, weighted to real_cell and the weak ones
                prof = "eval" if (profile_dir and rng.random() < 0.45) else "public"
                opts = {"profile": prof}
                if prof == "public":
                    opts["room"] = str(rng.choice(ROOMS, p=ROOM_W))
                try:
                    env.reset(seed, opts)
                except Exception as exc:
                    print("reset failed", name, seed, exc, file=sys.stderr)
                    continue
                names = [n for n in env.part_body if n in {tp.name for tp in env.task.parts} or n in env.active_clutter]
                info = {}
                for n in names:
                    tp = env._parts[n]
                    pid = tp.part.part_id
                    pos, _ = env.part_pose(n)
                    entry = {"kit": pid, "shape": tp.part.shape, "pos": pos.tolist()}
                    if tp.part.shape == "bolt":
                        pts = env.bolt_points(n)
                        entry.update(head=pts["head"].tolist(), tip=pts["tip"].tolist())
                        entry["pose"] = rest_pose(pts["head"], pts["tip"])
                    info[n] = entry
                bolt_names = [n for n, e in info.items() if e["shape"] == "bolt" and e["kit"] in SIZES
                              and e["pos"][2] > -0.05 and abs(e["pos"][0]) < 1.5]
                aims = [(n, "bolt") for n in bolt_names]
                others = [n for n, e in info.items() if e["shape"] != "bolt" and e["pos"][2] > -0.05]
                if others and rng.random() < 0.5:
                    aims.append((others[rng.integers(len(others))], "other"))
                if rng.random() < 0.15:
                    aims.append((None, "table"))
                fp = env.episode.fixture
                fixture = [float(fp.x), float(fp.y), float(fp.yaw)]
                room = env.episode.room
                for vi, (n, kind) in enumerate(aims):
                    if n is None:
                        aim = np.array([rng.uniform(0.45, 0.85), rng.uniform(-0.45, -0.05), 0.0])
                    else:
                        e = info[n]
                        centre = (np.asarray(e["head"]) + np.asarray(e["tip"])) / 2 if kind == "bolt" else np.asarray(e["pos"])
                        err = rng.normal(0, 0.012, 2)
                        if np.linalg.norm(err) > 0.04:
                            err *= 0.04 / np.linalg.norm(err)
                        aim = np.r_[centre[:2] + err, 0.0]
                    pid = info[n]["kit"] if (n and kind == "bolt") else "bolt_m24x70"
                    from policy.rc_v1.perception import part_rest_height
                    aim[2] = part_rest_height(pid)
                    tilt = math.radians(float(rng.choice([12.0, 12.0, 24.0]) + rng.uniform(-3, 3)))
                    dist = float(rng.uniform(0.38, 0.46))
                    pose = sv.survey_pose(kin, home, aim, 1.0, distance=dist, tilt=tilt)
                    if pose is None:
                        continue
                    grip, rot, _ = pose
                    ok, _, q = sv.simulate(kin, home, grip, rot, 1.0)
                    q = q + rng.normal(0, 0.004, 6)
                    cam = kin.wrist_camera(q)
                    scratch = mujoco.MjData(env.model)
                    scratch.qpos[:] = env.data.qpos
                    scratch.mocap_pos[:] = env.data.mocap_pos
                    scratch.mocap_quat[:] = env.data.mocap_quat
                    scratch.qpos[:6] = q
                    mujoco.mj_forward(env.model, scratch)
                    img = env._grab(scratch, "wrist", (640, 360))
                    stem = f"{name}-{seed}-{vi}"
                    Image.fromarray(img).save(out / f"{stem}.jpg", quality=int(rng.integers(*quality)), subsampling=0)
                    # the target: the bolt nearest the aim point within the gate
                    best, bd = None, GATE
                    for bn in bolt_names:
                        e = info[bn]
                        c = (np.asarray(e["head"]) + np.asarray(e["tip"])) / 2
                        d = float(np.linalg.norm(c[:2] - aim[:2]))
                        if d < bd:
                            best, bd = bn, d
                    row = {"stem": stem, "task": name, "seed": seed, "profile": prof, "room": room, "aim_kind": kind,
                           "aim": aim.tolist(), "q": q.tolist(), "cam_pos": cam.pos.tolist(),
                           "cam_rot": cam.rot.tolist(), "fovy": float(kin.model.cam_fovy[kin.camera]),
                           "target": best, "parts": info, "fixture": fixture, "ok": bool(ok)}
                    if best is not None:
                        e = info[best]
                        row.update(size=e["kit"], pose=e["pose"], head=e["head"], tip=e["tip"],
                                   head_px=cam.project(np.asarray(e["head"])).tolist(),
                                   tip_px=cam.project(np.asarray(e["tip"])).tolist())
                    rows.append(row)
        finally:
            env.close()
        print(f"job {j}: {len(rows)} views so far", flush=True)
    with open(out / f"labels-{practice or 'bspec'}-{job_seed}.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return len(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--job-seed", type=int, default=0)
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--seeds", type=int, default=10)
    p.add_argument("--profile-dir", default=os.path.expanduser("~/Desktop/hackathons/rc-data/wide_profile"))
    p.add_argument("--practice", default=None)
    p.add_argument("--practice-dir", default=os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"))
    a = p.parse_args()
    print(record(a.out, a.job_seed, a.jobs, a.seeds, a.profile_dir, practice=a.practice, practice_dir=a.practice_dir))
