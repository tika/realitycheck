import json, csv, statistics, sys
from pathlib import Path
root=Path(__file__).parent
rows=[json.loads(line) for line in (root/'http-fresh/results.jsonl').read_text().splitlines() if line]
errors=[r for r in rows if 'error' in r]
data={(r['arm'],r['task'],r['seed']):r for r in rows if 'score' in r}
print(f'{len(data)}/64 rows, {len(errors)} errors')
if errors: print(errors[:2])
if len(data)!=64: sys.exit(0)
assert len(rows)==64
tasks=['stack_30','stack_30_leaning','stack_30_lying','stack_30_standing']
keys=[(t,s) for t in tasks for s in range(8,16)]
def peak(r): return r['safety_peaks']['tcp_force_n']
def stats(rs):
    mean=statistics.mean
    return {'completed':sum(r['success'] for r in rs),'score':round(mean(r['score'] for r in rs),3),'Q':round(mean(r['quality'] for r in rs),4),'steps':round(mean(r['steps'] for r in rs),2),'stops':sum(bool(r['protective_stop']) for r in rs),'above150':sum(peak(r)>150 for r in rs)}
a,b=({k:data[arm,*k] for k in keys} for arm in ['posefit_v2','candidate'])
s={f:[stats([r for k,r in arm.items() if f=='all' or k[0]==f]) for arm in (a,b)] for f in ['all',*tasks]}
s.update({'lost':[k for k in keys if a[k]['success'] and not b[k]['success']], 'won':[k for k in keys if b[k]['success'] and not a[k]['success']], 'new_force':[k for k in keys if peak(b[k])>150>=peak(a[k])], 'new_stop':[k for k in keys if b[k]['protective_stop'] and not a[k]['protective_stop']]})
(root/'summary.json').write_text(json.dumps(s,indent=2)+'\n')
with (root/'paired.csv').open('w') as h:
    w=csv.writer(h);w.writerow(['task','seed','baseline_success','candidate_success','baseline_score','candidate_score','baseline_Q','candidate_Q','baseline_steps','candidate_steps','baseline_stop','candidate_stop','baseline_force','candidate_force'])
    for k in keys:
        w.writerow([*k,*[r[m] for m in ('success','score','quality','steps','protective_stop') for r in (a[k],b[k])],peak(a[k]),peak(b[k])])
print(json.dumps(s))
