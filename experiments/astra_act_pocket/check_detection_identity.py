import numpy as np
from types import SimpleNamespace
from policy.rc_v1.policy import NataliePolicyV1
from policy.rc_v1.perception import PartEstimate
part_id = 'nut_m24'
def estimate(x, confidence):
    return PartEstimate(part_id, np.array([x, 0.0]), np.array([1.0,0.0]), 'wrist', confidence)
parts = [estimate(0.1,0.3),estimate(0.3,0.5),estimate(0.302,0.9)]
model=NataliePolicyV1()
model.perc=SimpleNamespace(find_all=lambda pid,*a,**kw: parts if pid==part_id else [])
model._with_classical=lambda goal,pids,ests,*args:ests
result=model._choose({'shape':'nut','size_mm':24,'size':None}, {'wrist':None},None,None)
assert result is parts[-1]
print('PASS: _choose returned the highest-confidence duplicate with another physical part present')
