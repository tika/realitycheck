import json,sys,collections
from pathlib import Path
root=Path(__file__).parent
cases=json.loads((root/'cases.json').read_text())
if sys.argv[1]=='claude':
    raw=json.loads((root/'answer.json').read_text())['result']
    outputs=json.loads(raw[raw.index('{'):raw.rindex('}')+1])
else:
    sys.path.insert(0,sys.argv[2])
    from test_router_stress import _make_parts,_NOMINAL_SEATS,route_task_detailed,_norm_goal
    outputs={}
    for case in cases:
        inv=case['inventory']
        parts=_make_parts([(p['id'],p['type'],p['xy']) for p in inv])
        for p,q in zip(parts,inv):p['pose']=q['pose']
        outputs[str(case['n'])]=[list(_norm_goal(g)) for g in route_task_detailed(case['text'],None,parts,_NOMINAL_SEATS)]
res=[]
for c in cases:
    actual=outputs[str(c['n'])]; expected=c['expected']
    ok=actual==expected if c['ordered'] else sorted(actual)==sorted(expected)
    res.append(dict(n=c['n'],group=c['group'],expected=expected,actual=actual,exact=ok))
(root/(sys.argv[1]+'.json')).write_text(json.dumps(res,indent=1))
print(sys.argv[1],{f:sum(r['exact'] for r in res if r['group']==f) for f in ('control','compound')})
