"""Run FixtureExpert on bolt_and_nut_to_fixture seeds: PYTHONPATH=. python fixture_eval.py 100 101 ..."""
import sys
from multiprocessing import Pool

import rollout
from fixture_expert import INIT, FixtureExpert
from rc_engine.schema import JointDelta

TASK = "bolt_and_nut_to_fixture"


def run(seed, theta=INIT):
    env = rollout.get_env(TASK)
    env.reset(seed)
    _, rot = env.part_pose("small_bolt")
    _, nrot = env.part_pose("nut")
    x = FixtureExpert(env, theta)
    stages, r = {}, None
    for t in range(1200):
        stages.setdefault(x.stage, t)
        dq, g = x.act()
        r = env.step(JointDelta(values=tuple(float(v) for v in dq), gripper=float(g)))
        if r.done:
            break
    met = [gs.met for gs in env.evaluate().goals]
    return {"seed": seed, "score": round(float(r.score), 1), "success": bool(r.success), "steps": t + 1,
            "bolt": "lean" if abs(rot[2, 0]) > 0.3 else "lie", "nut": "edge" if abs(nrot[2, 2]) < 0.5 else "flat",
            "goals_met": met, "final_stage": x.stage, "timeouts": x.failures, "stages": stages}


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1:]] or list(range(8))
    with Pool(6) as pool:
        rows = pool.map(run, seeds)
    for row in rows:
        print(row)
    print(f"success {sum(r['success'] for r in rows)}/{len(rows)}  mean {sum(r['score'] for r in rows) / len(rows):.1f}")
