from pathlib import Path
import json
p=Path.cwd()
pack=p/'pack';pack.mkdir(exist_ok=True)
cases=json.loads((p/'cases.json').read_text())
jobs=[]
for c in cases:
 if c['group']!='compound' or not any(g[1].startswith('bore_') for g in c['expected']): continue
 task=f'compound_{c["n"]:02d}'
 parts=[dict(id=r['id'].lower(),part=r['type'],spawn=dict(xy=r['xy'],jitter=[.017,.017],yaw_jitter_deg=90,pose=r['pose'])) for r in c['inventory']]
 goals=[{k:v.lower() for k,v in zip(('part','seat','on','pose'),g) if v} for g in c['expected']]
 spec=dict(task_id=task,kind='tabletop',visibility='public',instruction=c['text'],parts=parts,goals=goals,ordered=True)
 (pack/(task+'.json')).write_text(json.dumps(spec,indent=2))
 jobs.extend(dict(task=task,seed=s,family='compound',profile='practice_pr20') for s in (21,43))
(p/'jobs.json').write_text(json.dumps(jobs))
s=(p.parent/'m30-fresh-joon/runner.py').read_text()
s=s.replace(str(p.parent/'m30-fresh-joon/candidate/policy'),str(p/'patched/policy')).replace(str(p.parent/'m30-fresh-joon/pack'),str(pack)).replace('jooncodex-m30-fresh','jooncodex-compound-heldout').replace('os.environ["RC_STACK_GUARD_TASKS"]="*"','os.environ["RC_ROUTER_RING2_TASKS"]="*"')
(p/'runner.py').write_text(s)
