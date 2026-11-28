"""Which order of survey estimators to run (compare.py output): spec alone, p1 alone, spec then p1, p1 then spec.

  python -m experiments.bolt_spec.chain cmp_practice_v1.json
"""
from __future__ import annotations

import json
import sys

import numpy as np


def pick(row, order):
    for k in order:
        if row[k]["found"]:
            return row[k]
    return None


def table(rows, orders=(("p1",), ("spec",), ("spec", "p1"), ("p1", "spec"))):
    pos = [r for r in rows if r["gt"] is not None]
    neg = [r for r in rows if r["gt"] is None]
    out = {}
    for order in orders:
        got = [pick(r, order) for r in pos]
        ok_pose = [g is not None and g["pose"] == r["gt"]["pose"] for g, r in zip(got, pos)]
        ok_size = [g is not None and g["size"] == r["gt"]["size"] for g, r in zip(got, pos)]
        heads = [g["head_mm"] for g in got if g is not None and g.get("head_mm") is not None]
        mids = [g["mid_xy_mm"] for g in got if g is not None and g.get("mid_xy_mm") is not None]
        bad = [g is not None and g.get("mid_xy_mm") is not None and g["mid_xy_mm"] > 10 for g in got]
        out["+".join(order)] = {
            "answered": float(np.mean([g is not None for g in got])),
            "pose_right": float(np.mean(ok_pose)), "size_right": float(np.mean(ok_size)),
            "head_mm_median": float(np.median(heads)) if heads else None,
            "mid_xy_mm_median": float(np.median(mids)) if mids else None,
            "mid_xy_mm_p90": float(np.percentile(mids, 90)) if mids else None,
            "off_by_10mm": float(np.mean(bad)),
            "false_on_neg": float(np.mean([pick(r, order) is not None for r in neg])) if neg else None,
            "pose_right_by_true_pose": {p: float(np.mean([ok for ok, r in zip(ok_pose, pos) if r["gt"]["pose"] == p]))
                                        for p in ("lying", "standing", "leaning")},
        }
    return out


if __name__ == "__main__":
    d = json.load(open(sys.argv[1]))
    rows = d["rows"]
    print(json.dumps(table(rows), indent=1))
    rooms = sorted({str(r["room"]) for r in rows})
    for room in rooms:
        t = table([r for r in rows if str(r["room"]) == room])
        print(room, {k: (round(v["pose_right"], 3), round(v["size_right"], 3)) for k, v in t.items()})
