"""How much does Tika's privileged fixture expert need privileged state? (experiments/es/fixture_expert.py)

The expert reads true part poses and seats from the sim, including the part's pose while it is in the
hand, every step of the insert. A camera-only policy cannot. This runs the same expert behind a proxy
that changes only what the expert sees (the engine still scores the true state):

  privileged   unchanged
  rigid        parts on the table are seen as they are; once a part is in the hand it is looked at once
               (right after the lift) and from then on assumed fixed in the gripper (no live updates)
  rigid_nX     rigid, plus per-episode perception error: part position sigma X mm and axis/yaw sigma
               (X/2+0.5) deg on every on-table look, and the fixture (all seats together) shifted by
               sigma X mm and rotated by sigma X/4 deg

Usage (repo root; engine venv; Tika's code on main under experiments/es):
  RC_ENGINE_DIR=~/Desktop/hackathons/rc-pack/reality-check-practice/engine MUJOCO_GL=cgl \
  ~/Desktop/hackathons/rc-pack/reality-check-practice/engine/.venv/bin/python perception/ablate_expert.py \
      --seeds 100:130 --modes privileged,rigid,rigid_n2,rigid_n5
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import math
import os
import sys
from multiprocessing import Pool
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "experiments" / "es"))
os.environ.setdefault("RC_ENGINE_SRC", os.environ.get("RC_ENGINE_DIR", ""))

import numpy as np  # noqa: E402

TASK = "bolt_and_nut_to_fixture"
IN_HAND = {"bolt_turn": "small_bolt", "bolt_insert": "small_bolt", "nut_place": "nut"}


def _rotz(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


class SeenEnv:
    """Forwards everything to the real env except what the expert perceives."""

    def __init__(self, env, mode: str, seed: int):
        self._env, self._mode = env, mode
        self.expert = None
        self._rel: dict[str, tuple] = {}
        sigma = float(mode.split("_n")[1]) if "_n" in mode else 0.0
        rng = np.random.default_rng(10_000 + seed)
        self._pos_sigma = sigma / 1000.0
        self._ang_sigma = math.radians(sigma / 2 + 0.5) if sigma else 0.0
        self._part_err = {n: (rng.normal(0, self._pos_sigma, 3) * [1, 1, 0.3], rng.normal(0, self._ang_sigma))
                          for n in ("small_bolt", "large_bolt", "nut")}
        fx_shift = rng.normal(0, self._pos_sigma, 2)
        fx_yaw = rng.normal(0, math.radians(sigma / 4)) if sigma else 0.0
        centre = np.array([env.fixture_pose.x, env.fixture_pose.y])
        seats = {}
        for k, st in env.seats.items():
            xy = centre + _rotz(fx_yaw)[:2, :2] @ (np.asarray(st.xy, float) - centre) + fx_shift
            changes = {"xy": tuple(float(v) for v in xy)}
            if hasattr(st, "flat_normal_yaw") and st.flat_normal_yaw is not None:
                changes["flat_normal_yaw"] = float(st.flat_normal_yaw) + fx_yaw
            try:
                seats[k] = dataclasses.replace(st, **changes)
            except (TypeError, ValueError):
                seats[k] = st
        self.seats = seats if sigma else env.seats

    def __getattr__(self, name):
        return getattr(self._env, name)

    # ---- what the expert sees
    def _holding(self, name: str) -> bool:
        return self._mode != "privileged" and self.expert is not None and IN_HAND.get(self.expert.stage) == name

    def _arm(self):
        return self.expert.arm.pos.copy(), self.expert.arm.rot.copy()

    def part_pose(self, name, data=None):
        pos, rot = self._env.part_pose(name, data)
        if self._mode == "privileged":
            return pos, rot
        if self._holding(name):
            apos, arot = self._arm()
            if name not in self._rel:  # one look at the part in the hand, right after the lift
                self._rel[name] = (arot.T @ (pos - apos), arot.T @ rot)
            rp, rr = self._rel[name]
            return apos + arot @ rp, arot @ rr
        self._rel.pop(name, None)  # back on the table (laid down for a regrasp): look again later
        dp, dyaw = self._part_err.get(name, (np.zeros(3), 0.0))
        return pos + dp, _rotz(dyaw) @ rot

    def bolt_points(self, name, data=None):
        pos, rot = self.part_pose(name, data)
        part = self._env._parts[name].part  # noqa: SLF001
        axis = rot[:, 0]
        return {"head": pos + axis * part.head_local_x, "under_head": pos + axis * part.under_head_x,
                "tip": pos + axis * part.tip_x, "axis": axis, "centre": pos}


def run(job):
    seed, mode = job
    import rollout
    from fixture_expert import INIT, FixtureExpert
    from rc_engine.schema import JointDelta
    env = rollout.get_env(TASK)
    env.reset(seed)
    _, rot = env.part_pose("small_bolt")
    _, nrot = env.part_pose("nut")
    seen = SeenEnv(env, mode, seed)
    x = FixtureExpert(seen, INIT)
    seen.expert = x
    r = None
    for t in range(1200):
        dq, g = x.act()
        r = env.step(JointDelta(values=tuple(float(v) for v in dq), gripper=float(g)))
        if r.done:
            break
    return {"seed": seed, "mode": mode, "success": bool(r.success), "score": round(float(r.score), 1),
            "steps": t + 1, "bolt": "lean" if abs(rot[2, 0]) > 0.3 else "lie",
            "nut": "edge" if abs(nrot[2, 2]) < 0.5 else "flat", "final_stage": x.stage,
            "goals_met": [gs.met for gs in env.evaluate().goals]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="100:130")
    ap.add_argument("--modes", default="privileged,rigid,rigid_n2,rigid_n5")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default=os.path.expanduser("~/Desktop/hackathons/rc-data/bench/ablate_expert.json"))
    a = ap.parse_args()
    lo, hi = (int(v) for v in a.seeds.split(":"))
    modes = a.modes.split(",")
    jobs = [(s, m) for m in modes for s in range(lo, hi)]
    with Pool(a.workers) as pool:
        rows = pool.map(run, jobs)
    summary = {}
    for m in modes:
        rs = [r for r in rows if r["mode"] == m]
        summary[m] = {"success": f"{sum(r['success'] for r in rs)}/{len(rs)}",
                      "mean_score": round(float(np.mean([r["score"] for r in rs])), 1),
                      "by_case": {f"{c[0]}+{c[1]}": f"{sum(r['success'] for r in rs if (r['bolt'], r['nut']) == c)}/"
                                     f"{sum(1 for r in rs if (r['bolt'], r['nut']) == c)}"
                                  for c in sorted({(r['bolt'], r['nut']) for r in rs})}}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, default=str))
    print(json.dumps(summary, indent=1, default=str))


if __name__ == "__main__":
    main()
