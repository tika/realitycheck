import sys, rollout, numpy as np
from multiprocessing import Pool
from fixture_expert import INIT, FixtureExpert
from rc_engine.schema import JointDelta
def run(seed):
    env=rollout.get_env("bolt_and_nut_to_fixture"); env.reset(seed); x=FixtureExpert(env, INIT); st={}
    pos,rot=env.part_pose("small_bolt"); npos,nrot=env.part_pose("nut")
    for t in range(1200):
        st.setdefault(x.stage,t); dq,g=x.act(); r=env.step(JointDelta(values=tuple(float(v) for v in dq),gripper=float(g)))
        if r.done: break
    ev=env.evaluate(); b=env.bolt_points("small_bolt")
    gm=[env.goal_measures(gg) for gg in env.task.goals]
    fmt=lambda ms: None if ms is None else [(m.what if hasattr(m,'what') else '', round(m.err,4), round(m.tol,4)) for m in ms]
    return f"s{seed} score {r.score:.1f} succ {r.success} t{t} boltpose {'lean' if abs(rot[2,0])>0.3 else 'lie'} nutpose {'edge' if abs(nrot[2,2])<0.5 else 'flat'} stages {st} bolt_c {b['centre'].round(3)} ax_z {b['axis'][2]:.2f} nut {env.part_pose('nut')[0].round(3)} | bolt {fmt(gm[0])} | nut {fmt(gm[1])}"
seeds=[int(s) for s in sys.argv[1:]] or range(8)
with Pool(4) as p:
    for line in p.map(run, seeds): print(line)
