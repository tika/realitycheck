"""Offline pre-check of the pose fix: pose label per true bolt, before (mask rule) and after (silhouette fit).
usage: precheck.py <tree> <out.json> [max scenes per task] [task filter]"""
import json, os, sys, time
from pathlib import Path
SCRATCH = Path("/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad")
os.environ.setdefault("YOLO_OFFLINE", "1")
os.environ.setdefault("YOLO_CONFIG_DIR", str(SCRATCH / "ultralytics-cfg"))
sys.path.insert(0, sys.argv[1])
import numpy as np
from PIL import Image
from policy.rc_v1 import bolt_strategies as bs
from policy.rc_v1.fixture_refine import FixtureRefiner
from policy.rc_v1.geometry import CELL
from policy.rc_v1.geometry import side_camera
from policy.rc_v1.perception import Perception, PartEstimate

DATA = Path("/Users/keanu/hackathons/aienginerobot/experiments/strategies/tune/data")
W = SCRATCH / "auto" / "weights-0967484152" / "rc_v1"
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 999
only = sys.argv[4] if len(sys.argv) > 4 else ""
perc = Perception(str(W / "part_seg.pt"), str(W / "fixture_pose.pt"))
refiner = FixtureRefiner(CELL)   # right view only: the wrist camera needs the kinematics model (mujoco), not run here


def truth_class(elev):
    return "lying" if elev < 12 else ("standing" if elev > 78 else "leaning")


def mask_rule(e, fixture):
    """Today's path: no head pixel or no fit means the policy assumes lying."""
    if e.head_px is None:
        return "lying", "no head pixel"
    try:
        return bs.classify_bolt_pose(e.camera, e.head_px, e.tip_px, e.part_id, fixture).pose, "classified"
    except ValueError:
        return "lying", "assumed lying"


rows, t0 = [], time.time()
for truth_file in sorted(DATA.glob("truth-*.json")):
    if only and only not in truth_file.name:
        continue
    for scene in json.loads(truth_file.read_text())[:limit]:
        task, seed = scene["task"], scene["seed"]
        views = {c: np.asarray(Image.open(DATA / f"{task}-{seed}-{c}.jpg").convert("RGB")) for c in ("right",)
                 if (DATA / f"{task}-{seed}-{c}.jpg").exists()}
        nominal = {"right": side_camera("right")}
        kps = {c: perc.detect_seats(img) for c, img in views.items()}
        fixture = tuple(scene["fixture"])   # the simulator's fixture pose stands in for the wrist-measured one
        cams = perc.calibrate_sides(kps, fixture, nominal)
        if fixture is not None:
            cams["right"] = refiner.calibrate_right(views.get("right"), nominal["right"], fixture, cams["right"])
        ests = []
        for cam_name in ("wrist", "right"):
            if cam_name not in views:
                continue
            for inst in perc.checked(perc.detect_parts(views[cam_name], cam_name), cams[cam_name]):
                if not inst.part_id.startswith("bolt"):
                    continue
                loc = perc.locate(inst, cams[cam_name])
                if loc is not None:
                    ests.append(perc.orient(inst, cams[cam_name], PartEstimate(inst.part_id, loc[0], loc[1], cam_name, inst.conf)))
        t = time.time()
        fits, notes = perc.silhouette_fits(views, cams, fixture)
        fit_s = time.time() - t
        for b in scene["bolts"]:
            mid = 0.5 * (np.asarray(b["head"], float) + np.asarray(b["tip"], float))
            for cam_name in ("wrist", "right"):
                best, gap = None, 8.0
                for e in (e for e in ests if e.source == cam_name):
                    uv = np.asarray(e.camera.project(mid), float)
                    ys, xs = np.nonzero(e.mask)
                    g = float(np.sqrt(((xs - uv[0]) ** 2 + (ys - uv[1]) ** 2).min()))
                    if g < gap:
                        best, gap = e, g
                row = {"task": task, "seed": seed, "name": b["name"], "true_id": b["part_id"], "truth": truth_class(b["elev_deg"]),
                       "elev": b["elev_deg"], "view": cam_name, "detected": best is not None, "fit_s": round(fit_s, 2), "notes": notes}
                if best is not None:
                    before, how = mask_rule(best, fixture)
                    posed, note = perc.silhouette_pose(best, fits, fixture)
                    after = posed.pose if note else before
                    per_view = {}
                    for name, cam, p in fits:
                        if perc._fit_gap_px(best, p) <= 12:
                            per_view[name] = [p.pose, round(float(p.conf), 2), p.part_id]
                    row.update(net_id=best.part_id, before=before, how=how, after=after, note=note, fits=per_view)
                    if note and posed.head_xyz is not None:
                        row["head_err_mm"] = round(1000 * float(np.linalg.norm(posed.head_xyz - np.asarray(b["head"]))), 1)
                        row["tip_err_mm"] = round(1000 * float(np.linalg.norm(posed.tip_xyz - np.asarray(b["tip"]))), 1)
                rows.append(row)
        print(task, seed, f"{time.time() - t0:.0f}s fit {fit_s:.2f}s", flush=True)
    Path(sys.argv[2]).write_text(json.dumps(rows))
Path(sys.argv[2]).write_text(json.dumps(rows))
for view in ("wrist", "right"):
    for cls in ("lying", "leaning", "standing"):
        r = [x for x in rows if x["view"] == view and x["truth"] == cls]
        d = [x for x in r if x["detected"]]
        print(f"{view:5s} {cls:8s} bolts {len(r):3d} detected {len(d):3d} before {sum(x['before'] == cls for x in d):3d} "
              f"after {sum(x['after'] == cls for x in d):3d} fit used {sum(bool(x['note']) for x in d):3d}")
