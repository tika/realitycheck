"""MT3 plug-in for policy/rc_v1 (copy next to strategy.py). Numpy only.

    plan_mt3(kin, q, family, goals) -> list[Stage] | None

`goals` is one entry per goal of the instruction, in order:
    {"part": PartEstimate, "seat_xyz": world xyz or None, "on": PartEstimate or None}
`family` is the goal shape: "stand" (bolt upright in tray), "ring" (washer on a standing bolt),
"stack" (washer over a bore, then the bolt through it), or any family present in the library.
`fixture` yaw comes in as kin-independent `fixture_yaw` inside each goal dict ("fixture_yaw": radians).

The library (mt3_library.json, in the weights repo) holds teacher demos split into approach (part frame)
and interaction (target frame) segments; the nearest demo is re-expressed in the perceived frames.
Returns None when no demo matches, so the caller can fall back or skip the goal.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .strategy import Stage

NEAR_XY, NEAR_Z, TRANSIT_Z = 0.09, 0.22, 0.26
_LIB = None


def _rotz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def load_library(path) -> list:
    global _LIB
    _LIB = json.loads(Path(path).read_text())
    return _LIB


def _frame_of_part(est):
    if est.axis_xy is not None and (est.pose in (None, "lying", "leaning") or est.part_id.startswith("nut")):
        yaw = math.atan2(est.axis_xy[1], est.axis_xy[0])
        if est.part_id.startswith("nut") and est.flat_yaw is not None:
            yaw = est.flat_yaw
    else:
        yaw = 0.0                                   # round or upright parts: yaw does not matter
    return (float(est.xy[0]), float(est.xy[1]), yaw)


def _pose_class(est):
    if est.part_id.startswith("bolt"):
        return est.pose or "lying"
    return "lying"


def _retrieve(family, keys, rels):
    best, best_d = None, math.inf
    for d in _LIB or []:
        firsts = [c for c in d["cycles"] if c["pose"] != "regrasp"]
        if d["family"] != family or len(firsts) != len(keys):
            continue
        if any((c["drawing"].split("_")[0], c["pose"]) != (k[0].split("_")[0], k[1]) for c, k in zip(firsts, keys)):
            continue
        dist = sum((0.0 if c["drawing"] == k[0] else 0.05) + math.hypot(c["rel"][0] - r[0], c["rel"][1] - r[1])
                   + 0.05 * abs(_wrap(c["rel"][2] - r[2])) for c, k, r in zip(firsts, keys, rels))
        if dist < best_d:
            best, best_d = d, dist
    return best


def _to_world(fr, p, R):
    Rz = _rotz(fr[2])
    return Rz @ np.asarray(p) + [fr[0], fr[1], 0.0], Rz @ np.asarray(R)


def plan_mt3(kin, q, family, goals, locate=None) -> list | None:
    """goals: per instruction goal {"part": PartEstimate, "seat_xyz" | "on", "fixture_yaw"}.
    locate(goal_index) -> current world xy of that goal's part (a fresh camera look), used before re-picks
    in regrasp demos; without it the start position is reused."""
    pfs, tfs, keys, rels = [], [], [], []
    for g in goals:
        px, py, pyaw = _frame_of_part(g["part"])
        if g.get("seat_xyz") is not None:
            tf = (float(g["seat_xyz"][0]), float(g["seat_xyz"][1]), float(g.get("fixture_yaw", 0.0)))
        elif g.get("on") is not None:
            tf = _frame_of_part(g["on"])
        else:
            return None
        d = _rotz(-tf[2]) @ np.array([px - tf[0], py - tf[1], 0.0])
        pfs.append((px, py, pyaw)); tfs.append(tf)
        keys.append((g["part"].part_id, _pose_class(g["part"])))
        rels.append((d[0], d[1], _wrap(pyaw - tf[2])))
    demo = _retrieve(family, keys, rels)
    if demo is None:
        return None
    order = []                                    # demo part id -> goal index, by first appearance
    for c in demo["cycles"]:
        if c["part"] not in order:
            order.append(c["part"])
    stages = []
    for c in demo["cycles"]:
        gi = order.index(c["part"])
        pf0 = pfs[gi]
        if c.get("app_frame", "").startswith("relocate:"):
            cache = {}

            def app(gi=gi, pf0=pf0, cache=cache):
                if "f" not in cache:
                    xy = locate(gi) if locate else pf0[:2]
                    cache["f"] = (float(xy[0]), float(xy[1]), 0.0)
                return cache["f"]
        else:
            app = (lambda f=pf0: f)
        tgt = (lambda f=(pf0[0], pf0[1], 0.0): f) if c["target"].startswith("start0:") else (lambda f=tfs[gi]: f)
        for seg, ffn, tag in ((c["approach"], app, "app"), (c["interact"], tgt, "int")):
            near = [i for i, s_ in enumerate(seg) if math.hypot(s_[0][0], s_[0][1]) < NEAR_XY and s_[0][2] < NEAR_Z]
            if not near:
                continue
            seg = seg[near[0]:near[-1] + 1]

            def P(p, R, z=None, ffn=ffn):
                def f(kin, q, log):
                    w = _to_world(ffn(), p, R)[0]
                    return w if z is None else np.r_[w[:2], z]
                return f

            def Q(p, R, ffn=ffn):
                return lambda kin, q, log: _to_world(ffn(), p, R)[1]

            gc0 = 0.0 if seg[0][2] < 0.5 else 1.0
            stages.append(Stage(f"mt3-{tag}-transit", P(seg[0][0], seg[0][1], TRANSIT_Z), Q(seg[0][0], seg[0][1]),
                                gc0, 250, "reached"))
            last = None
            for j, (p, R, g) in enumerate(seg):
                gc = 0.0 if g < 0.5 else 1.0
                if last is not None and gc != last:
                    ahead = j
                    while ahead + 1 < len(seg) and (seg[ahead + 1][2] < 0.5) == (g < 0.5) and ahead - j < 4:
                        ahead += 1
                    stages.append(Stage(f"mt3-{tag}-grip{j}", P(seg[ahead][0], seg[ahead][1]), Q(p, R), gc, 30, "still"))
                else:
                    stages.append(Stage(f"mt3-{tag}-{j}", P(p, R), Q(p, R), gc, 60, "reached"))
                last = gc
            stages.append(Stage(f"mt3-{tag}-up", P(seg[-1][0], seg[-1][1], TRANSIT_Z), Q(seg[-1][0], seg[-1][1]),
                                0.0 if seg[-1][2] < 0.5 else 1.0, 120, "reached"))
    return stages
