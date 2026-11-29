from pathlib import Path
import json,statistics as st
from collections import Counter
def load(folder,arm):
 path=Path(folder)/'results.jsonl'
 if not path.exists():return {}
 rows=[json.loads(l) for l in path.read_text().splitlines() if l]
 rows=[r for r in rows if r['arm']==arm]
 assert all('error' not in r for r in rows)
 m={(r['task'],r['seed']):r for r in rows};assert len(m)==len(rows)
 return m
def brief(rows):
 if not rows:return {}
 return dict(n=len(rows),completed=sum(q['success'] for q in rows),score=round(st.mean(q['score'] for q in rows),2),stops=sum(bool(q['protective_stop']) for q in rows),over150=sum(q['safety_peaks']['tcp_force_n']>150 for q in rows))
base=load('http-scored','posefit_v2')
for name,folder in [('v1','http-scored'),('teacher','http-teacher'),('v2','http-v2')]:
 arm=load(folder,'candidate')
 keys=sorted(arm.keys() & base.keys()); print(name,brief([base[k] for k in keys]),brief([arm[k] for k in keys]))
 for k in keys:
  b,a=base[k],arm[k]
  print(*k,b['score'],a['score'],str(a.get('protective_stop')),a['safety_peaks']['tcp_force_n'])
