from pathlib import Path
import json, csv, subprocess, sys, statistics as st, collections, re
root=Path(__file__).parent
def load(files, arm):
    rows=[json.loads(line) for file in files for line in file.read_text().splitlines() if line.strip()]
    rows=[r for r in rows if r["arm"]==arm]
    errors=[r for r in rows if r.get("error")]
    keys=lambda r:(r["task"],r["seed"],r["slice_profile"])
    good={keys(r):r for r in rows if "score" in r}
    assert len(good)==sum("score" in r for r in rows), "duplicate scored starts"
    return good,errors
base,_=load(list(root.glob("http-recovery3*/results.jsonl")),"posefit_v2")
cand,errors=load(sorted(root.glob("http-settled*/results.jsonl")),"candidate")
expected={(j["task"],j["seed"],j["profile"]) for j in json.loads((root/"jobs.json").read_text())}
common=base.keys()&cand.keys()
print("Matched",len(common),"/",len(expected),"errors",[(r["task"],r["seed"],r["error"]) for r in errors])
if not cand: sys.exit(0)
over=lambda r:"tcp_force_n" in r["over_real_arm_limit"]
force=[k for k in common if over(cand[k]) and not over(base[k])]
lost=[k for k in common if base[k]['success'] and not cand[k]['success']]
gained=[k for k in common if not base[k]['success'] and cand[k]['success']]
slow=max((r["max_act_s"],k) for k,r in cand.items())
stops=[(k,r["protective_stop"]) for k,r in cand.items() if r["protective_stop"]]
print("new force",force,"lost",lost,"gained",gained,"max_act",slow,"stops",stops)
if set(base)!=expected or set(cand)!=expected: sys.exit(0)
out=root/"release-settled"
out.mkdir(exist_ok=True)
raw={}; pred={};stats={}
for label,rs in [('baseline',base),('candidate',cand)]:
    folder=out/label; folder.mkdir(exist_ok=True)
    for name,allrows in [('all.jsonl',True),('results.jsonl',False)]:
        (folder/name).write_text(''.join(json.dumps(rs[k])+'\n' for k in sorted(rs) if allrows or rs[k]['family']!='pr20_stand_j3'))
    txt=subprocess.check_output([sys.executable,str(root.parent.parent/'calibrated_eval/calib.py'),'predict',str(folder)],text=True)
    (folder/'predict.txt').write_text(txt);pred[label]={n:float(v) for n,v in re.findall(r'^(\w+)\s+predicted judged\s+([\d.]+)',txt,re.M)}
    stats[label]=dict(success=sum(r['success'] for r in rs.values()),over_150=sum(over(r) for r in rs.values()),max_act=max(r['max_act_s'] for r in rs.values()),stops=sum(bool(r['protective_stop']) for r in rs.values()))
    raw[label]={}
    for f in ['tray','fixture','stack','stand','ring','pair','pr20_stand_j3']:
        a=[r for r in rs.values() if r['family']==f];ok=[k for k in common if rs[k]['family']==f and base[k]['success'] and cand[k]['success']]
        raw[label][f]=dict(n=len(a),success=sum(r['success'] for r in a),score=round(st.mean(r['score'] for r in a),3),mean_paired_steps=round(st.mean(rs[k]['steps'] for k in ok),2),over_150=sum(over(r) for r in a))
gate=not errors and not force and not stops and slow[0]<2 and pred['candidate']['TOTAL']>pred['baseline']['TOTAL'] and all(raw['candidate'][f]['score']-base_f['score']>=-1 for f,base_f in raw['baseline'].items()) and all(pred['candidate'][f]-pred['baseline'][f]>=-1 for f in pred['baseline'])
summary=dict(gate=gate,stats=stats,raw=raw,predicted=pred,gained=gained,lost=lost,new_force=force)
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print("GATE",gate,stats,pred)
for f in raw['baseline']:print(f,*[raw[label][f] for label in raw])
with (out/'paired.csv').open('w') as fh:
    w=csv.writer(fh); w.writerow(['family','task','seed','profile']+[a+'_'+m for m in ('score','steps','success','protective_stop','tcp_force_n','max_act_s') for a in ('baseline','candidate')])
    for k in sorted(base):
        vals=[base[k]['family'],*k]
        for metric in ('score','steps','success','protective_stop','tcp_force_n','max_act_s'):
            for r in (base[k],cand[k]):
                vals.append(r['safety_peaks']['tcp_force_n'] if metric=='tcp_force_n' else r[metric])
        w.writerow(vals)
