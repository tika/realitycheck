import sys, rollout, numpy as np
from multiprocessing import Pool
import fixture_expert as fe
from rc_engine.schema import JointDelta
SEEDS=[1,3,6,13,15,8]
def run(args):
    val,seed=args
    th=np.array(fe.INIT,dtype=float).copy(); th[list(fe.PARAMS).index("lean_along")]=val
    env=rollout.get_env("bolt_and_nut_to_fixture"); env.reset(seed); x=fe.FixtureExpert(env, th)
    for t in range(1200):
        dq,g=x.act(); r=env.step(JointDelta(values=tuple(float(v) for v in dq),gripper=float(g)))
        if r.done or x.stage in ("nut_grasp","done"): break
    m=env.goal_measures(env.task.goals[0])
    return val,seed,m[1].err<0.003,x.stage
with Pool(8) as p:
    res=p.map(run,[(v,s) for v in (-0.015,0.012,0.022) for s in SEEDS])
for v in (-0.015,0.012,0.022): print(v,[ (s,ok) for vv,s,ok,st in res if vv==v])
