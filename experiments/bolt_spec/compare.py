"""Offline comparison on held-out survey views: the bolt specialist vs the current wrist estimators.

  P1         keanu's classical silhouette fit (perception.classical_parts on the wrist view): size, pose, 3D head/tip
  net+rule   the part network's wrist detection (perception.find_all, all three bolt ids) + the pixel rule
             (bolt_strategies.classify_bolt_pose from its head / tip pixels)
  spec       policy/rc_v1/bolt_specialist.BoltSpecialist

Each picks the bolt nearest the aim point within 6 cm (the survey gate). Rows without a target bolt test abstention.

  python -m experiments.bolt_spec.compare DATA_DIR [DATA_DIR ...] --weights W.pt --part-weights DIR --out out.json
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

GATE = 0.06


def run(dirs, weights, part_dir, out, limit=0, every=1, baseline=None, shard=(0, 1)):
    from PIL import Image

    from policy.rc_v1 import bolt_strategies as bs
    from policy.rc_v1.bolt_specialist import SIZES, BoltSpecialist
    from policy.rc_v1.geometry import Camera
    from policy.rc_v1.perception import Perception
    spec = BoltSpecialist(weights, threads=4)
    old = {}
    if baseline and Path(baseline).exists():   # reuse the (slow) P1 and net+rule results by stem
        old = {r["stem"]: r for r in json.loads(Path(baseline).read_text())["rows"]}
    perc = None if old else Perception(str(Path(part_dir) / "part_seg.pt"), None)
    rows = []
    for d in dirs:
        d = Path(d)
        for f in sorted(d.glob("labels-*.jsonl")):
            rows += [(d, json.loads(line)) for line in f.read_text().splitlines()]
    rows = rows[::every]
    rows = rows[shard[0]::shard[1]]
    if limit:
        rows = rows[:limit]
    res = []
    for n, (d, r) in enumerate(rows):
        img = np.asarray(Image.open(d / f"{r['stem']}.jpg").convert("RGB"))
        cam = Camera(np.array(r["cam_pos"]), np.array(r["cam_rot"]), r["fovy"])
        aim = np.array(r["aim"])
        fixture = tuple(r["fixture"])
        gt = None
        if r.get("target") is not None:
            gt = {"size": r["size"], "pose": r["pose"], "head": np.array(r["head"]), "tip": np.array(r["tip"])}
            inside = all(0 <= p[0] < 640 and 0 <= p[1] < 360 for p in (r["head_px"], r["tip_px"]))
            if not inside:
                gt = None
        row = {"stem": r["stem"], "task": r["stem"].rsplit("-", 2)[0], "room": r.get("room"),
               "gt": None if gt is None else {"size": gt["size"], "pose": gt["pose"]}}

        def score(name, size, pose, head, tip, ms):
            e = {"ms": ms, "found": size is not None}
            if size is not None:
                e.update(size=size, pose=pose)
                if gt is not None and head is not None and tip is not None:
                    e.update(head_mm=float(np.linalg.norm(head - gt["head"]) * 1000),
                             tip_mm=float(np.linalg.norm(tip - gt["tip"]) * 1000),
                             mid_xy_mm=float(np.linalg.norm(((head + tip) / 2 - (gt["head"] + gt["tip"]) / 2)[:2]) * 1000))
            row[name] = e

        # spec
        t0 = time.perf_counter()
        e = spec.estimate(img, cam, aim, None)
        ms = 1000 * (time.perf_counter() - t0)
        if e is None or e["valid"] < 0.6:
            score("spec", None, None, None, None, ms)
        else:
            score("spec", e["size"], e["rest_pose"], e["head_xyz"], e["tip_xyz"], ms)
        if r["stem"] in old:
            row["p1"], row["net"] = old[r["stem"]]["p1"], old[r["stem"]]["net"]
            res.append(row)
            continue
        if perc is None:
            continue
        # P1 classical
        t0 = time.perf_counter()
        try:
            cl = [c for c in perc.classical_parts({"wrist": img}, {"wrist": cam}, fixture, order=("wrist",),
                                                  deadline=time.monotonic() + 2.0)
                  if c.part_id.startswith("bolt") and not c.truncated]
        except Exception:
            cl = []
        cl = [c for c in cl if np.linalg.norm(np.asarray(c.xy) - aim[:2]) <= GATE]
        ms = 1000 * (time.perf_counter() - t0)
        if cl:
            c = min(cl, key=lambda c: np.linalg.norm(np.asarray(c.xy) - aim[:2]))
            score("p1", c.part_id, c.pose, None if c.head_xyz is None else np.asarray(c.head_xyz),
                  None if c.tip_xyz is None else np.asarray(c.tip_xyz), ms)
        else:
            score("p1", None, None, None, None, ms)
        # network + pixel rule
        t0 = time.perf_counter()
        nets = []
        try:   # perception.find_all for every bolt id, from one network pass
            from policy.rc_v1.perception import PartEstimate
            for inst in perc.checked(perc.detect_parts(img, "wrist"), cam):
                if inst.part_id not in SIZES:
                    continue
                loc = perc.locate(inst, cam)
                if loc is not None:
                    x = perc.orient(inst, cam, PartEstimate(inst.part_id, loc[0], loc[1], "wrist", inst.conf))
                    if np.linalg.norm(x.xy - aim[:2]) <= GATE:
                        nets.append(x)
        except Exception:
            pass
        if nets:
            x = min(nets, key=lambda x: np.linalg.norm(x.xy - aim[:2]))
            try:
                bp = bs.classify_bolt_pose(cam, x.head_px, x.tip_px, x.part_id, fixture)
                head, tip, pose = np.asarray(bp.head), np.asarray(bp.tip), bp.pose
            except Exception:
                head = tip = pose = None
            score("net", x.part_id, pose, head, tip, 1000 * (time.perf_counter() - t0))
        else:
            score("net", None, None, None, None, 1000 * (time.perf_counter() - t0))
        res.append(row)
        if n % 50 == 0:
            print(n, len(rows), flush=True)
    if out is None:
        return res
    summary = summarize(res)
    Path(out).write_text(json.dumps({"summary": summary, "rows": res}, indent=1))
    print(json.dumps(summary, indent=1))
    return res


def summarize(res, keys=("p1", "net", "spec")):
    def block(rs):
        pos = [r for r in rs if r["gt"] is not None]
        neg = [r for r in rs if r["gt"] is None]
        out = {"n_pos": len(pos), "n_neg": len(neg)}
        for k in keys:
            found = [r for r in pos if r[k]["found"]]
            e = {"found": len(found) / max(len(pos), 1),
                 "size_acc": float(np.mean([r[k]["size"] == r["gt"]["size"] for r in found])) if found else None,
                 "pose_acc": float(np.mean([r[k]["pose"] == r["gt"]["pose"] for r in found])) if found else None,
                 # over all positives (a miss counts wrong): what the policy actually gets
                 "pose_right_all": float(np.mean([r[k]["found"] and r[k]["pose"] == r["gt"]["pose"] for r in pos])) if pos else None,
                 "size_right_all": float(np.mean([r[k]["found"] and r[k]["size"] == r["gt"]["size"] for r in pos])) if pos else None,
                 "ms_median": float(np.median([r[k]["ms"] for r in rs])) if rs else None}
            for m in ("head_mm", "tip_mm", "mid_xy_mm"):
                a = [r[k][m] for r in found if r[k].get(m) is not None]
                e[m] = {"median": float(np.median(a)), "p90": float(np.percentile(a, 90))} if a else None
            if neg:
                e["false_on_neg"] = float(np.mean([r[k]["found"] for r in neg]))
            out[k] = e
        per_pose = {}
        for p in ("lying", "standing", "leaning"):
            pp = [r for r in pos if r["gt"]["pose"] == p]
            per_pose[p] = {"n": len(pp), **{k: float(np.mean([r[k]["found"] and r[k]["pose"] == p for r in pp])) if pp else None
                                            for k in keys}}
        out["pose_right_by_true_pose"] = per_pose
        return out
    s = {"all": block(res)}
    s["per_task"] = {t: block([r for r in res if r["task"] == t]) for t in sorted({r["task"] for r in res})}
    s["per_room"] = {t: block([r for r in res if r["room"] == t]) for t in sorted({str(r["room"]) for r in res})}
    return s


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dirs", nargs="+")
    p.add_argument("--weights", required=True)
    p.add_argument("--part-weights", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--every", type=int, default=1)
    p.add_argument("--baseline", default=None)
    a = p.parse_args()
    run(a.dirs, a.weights, a.part_weights, a.out, a.limit, a.every, a.baseline)
