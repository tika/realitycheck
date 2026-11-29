"""Re-run the internal sim offline on plans recorded by tools/modal_simcheck.py (no engine needed).

Each recorded plan is rebuilt from what rc_v1 knew when it loaded it (its target estimate, fixture estimate
and joints; the planners are deterministic) and checked against the recorded stage names, then simulated
from the engine's TRUE poses (physics-only) and from the perceived ones (end-to-end), with today's sim_check.
The engine's outcome is the recorded one. Prints the same agreement table as simcheck_report.py.

  ~/Desktop/hackathons/rc-venv/bin/python tools/simcheck_replay.py ~/Desktop/hackathons/rc-data/simcheck/fidA/results.json [...]
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from policy.rc_v1 import bolt_strategies as bs  # noqa: E402
from policy.rc_v1 import hidden_stand as hs  # noqa: E402
from policy.rc_v1 import insert_plan as ip  # noqa: E402
from policy.rc_v1 import sim_check as sc  # noqa: E402
from policy.rc_v1.fixture import nut_pick_stages  # noqa: E402
from policy.rc_v1.geometry import fixture_to_world, keypoint_local3  # noqa: E402
from policy.rc_v1.kinematics import Kinematics  # noqa: E402
from policy.rc_v1.perception import PartEstimate  # noqa: E402
from tools.simcheck_report import prf  # noqa: E402


def rebuild(kin, p):
    tgt = PartEstimate(p["part_id"], np.array(p["xy_est"]), np.array(p["axis_xy"]), "x", 1.0, head_known=True,
                       pose=p["pose_est"], flat_yaw=p.get("flat_yaw"))
    if p.get("head_xyz"):
        tgt.head_xyz, tgt.tip_xyz = np.array(p["head_xyz"]), np.array(p["tip_xyz"])
    fx = tuple(p["fixture_est"])
    q = np.array(p["q"])
    names = p["names"]
    if p["kind"] == "bore":
        return tgt, ip.plan_insert_bolt(kin, q, tgt, fixture_to_world(keypoint_local3(p["seat"]), *fx), fx)
    tray = fixture_to_world(keypoint_local3("tray"), *fx)
    if p["kind"] == "stand":
        return tgt, hs.plan_stand_in_tray(kin, q, tgt, tray, fx)
    if p["kind"] == "tray" and p["pose_est"] in (bs.STANDING, bs.LEANING):
        plan = bs.plan_standing_bolt if p["pose_est"] == bs.STANDING else bs.plan_leaning_bolt
        return tgt, plan(kin, q, tgt, tray, fx, feel=False)
    if p["kind"] == "grasp" and names[:2] == ["descend", "nut-pinch-height"]:
        return tgt, nut_pick_stages(kin, q, tgt)
    return tgt, None


def main(paths):
    kin = Kinematics()
    sim = sc.SimCheck()
    pairs = defaultdict(list)
    skipped = 0
    for path in paths:
        for r in json.load(open(os.path.expanduser(path))):
            for p in r["plans"]:
                real = p.get("real_ok")
                if real is None:
                    continue
                try:
                    tgt, stages = rebuild(kin, p)
                except (ValueError, KeyError, TypeError) as exc:
                    print("  rebuild failed", r["task"], r["seed"], p["names"][:2], exc)
                    skipped += 1
                    continue
                if stages is None or [s.name for s in stages] != p["names"]:
                    skipped += 1
                    continue
                fam = f"{p['kind']}:{p.get('pose_est')}"
                res = {}
                for label in ("true", "est"):
                    scene = (sc.Scene(p["part_id"], np.array(p["pos_true"]), np.array(p["rot_true"]), tuple(p["fixture_true"]),
                                      p.get("pose_est") or "?") if label == "true" else sim.scene(tgt, p["fixture_est"]))
                    out = sim.simulate(scene, stages, p["q"], p["opening"], q_cmd=np.array(p["q_cmd"]),
                                       settle_s=0.0 if label == "true" else 0.15, max_steps=900, wall_budget_s=30,
                                       after_lift=bs.holding)
                    ok = sc.predicted_ok(out, p["kind"], scene.fixture, p.get("seat"))
                    res[label] = (ok, out)
                    pairs[(label, "all")].append((ok, bool(real)))
                    pairs[(label, fam)].append((ok, bool(real)))
                (okt, ot), (oke, oe) = res["true"], res["est"]
                flag = "" if okt == real and oke == real else "  <-- disagree"
                print(f"{r['task']} {r['seed']} {fam:16s} real {int(bool(real))} sim_true {int(okt)} sim_est {int(oke)} "
                      f"| true final {ot['final_pos']} {ot['final_axis_z']} stop {ot['protective_stop']} peakF {ot['peak_tcp_force_n']} "
                      f"wall {ot['wall_s']}s | real stop {bool(r.get('protective_stop'))}{flag}")
    print(f"\nskipped {skipped} plans (no rebuild for this plan kind, or stage names differ)")
    for key in sorted(pairs, key=lambda k: (k[0], k[1] != "all", k[1])):
        print(key[0], key[1], json.dumps(prf(pairs[key])))


if __name__ == "__main__":
    main(sys.argv[1:])
