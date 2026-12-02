"""Step 1 (engine venv): true bolt poses and start images for many scenes, one TabletopEnv at a time.

    MUJOCO_GL=cgl <engine>/.venv/bin/python collect.py --task stand_30 --seeds 0 20 --out data

Writes data/<task>-<seed>-right.jpg (and -wrist.jpg) and data/truth-<task>.json (merged per task).
"""
import argparse, json, math, sys
from pathlib import Path

ENGINE = "/Users/keanu/hackathons/aienginerobot/pack-new/reality-check-practice/engine"
PRACTICE = "/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad/practice-tasks"
sys.path.insert(0, ENGINE)
import numpy as np
from PIL import Image
from rc_engine.tasks import tabletop as tb

ap = argparse.ArgumentParser()
ap.add_argument("--task", required=True)
ap.add_argument("--seeds", type=int, nargs=2, required=True)
ap.add_argument("--out", required=True)
args = ap.parse_args()
out = Path(args.out); out.mkdir(parents=True, exist_ok=True)

if args.task in tb.TASKS:
    task = args.task
else:
    doc = json.loads((Path(PRACTICE) / f"{args.task}.json").read_text())
    task = tb.TableTask.from_pack(doc, Path(PRACTICE))
env = tb.TabletopEnv(task)
rows = []
try:
    for seed in range(*args.seeds):
        obs = env.reset(seed)
        for cam in ("right", "wrist"):
            if cam in obs.images:
                Image.fromarray(obs.images[cam]).save(out / f"{args.task}-{seed}-{cam}.jpg", quality=90)
        m, d = env.model, env.data
        cid = m.camera("right").id
        bolts = []
        for name, holder in env._parts.items():
            part = holder.part
            if part.shape != "bolt":
                continue
            pts = env.bolt_points(name)
            head, tip = pts["head"], pts["tip"]
            span = tip - head
            elev = math.degrees(math.asin(max(-1, min(1, abs(span[2]) / np.linalg.norm(span)))))
            bolts.append({"name": name, "part_id": part.part_id, "head": head.tolist(), "tip": tip.tolist(),
                          "dz": float(span[2]), "elev_deg": elev})
        fp = env.fixture_pose
        rows.append({"task": args.task, "seed": seed, "bolts": bolts, "fixture": [fp.x, fp.y, fp.yaw],
                     "joint_pos": obs.joint_pos.tolist(), "images": list(obs.images),
                     "right_cam": {"pos": d.cam_xpos[cid].tolist(), "rot": d.cam_xmat[cid].reshape(3, 3).tolist(),
                                   "fovy": float(m.cam_fovy[cid])}})
        print(args.task, seed, [(b["part_id"], round(b["elev_deg"], 1)) for b in bolts], flush=True)
finally:
    env.close()
(out / f"truth-{args.task}-{args.seeds[0]}.json").write_text(json.dumps(rows))
