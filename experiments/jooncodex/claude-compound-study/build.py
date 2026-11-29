import json,subprocess as sp,random
from pathlib import Path
repo='/Users/jooniverse/realitycheck'
ref='3a951ba6b11332da6fdc76b2643811e0d885d21b'
def git(*args):return sp.check_output(['git','-C',repo,*args],text=True)
names=git('ls-tree','-r','--name-only',ref,'tools/coverage/tasks').splitlines()
cases=[]; rng=random.Random(409)
def add(group,words,parts,goals,ordered,src):
 remap={p['id']:x for p,x in zip(parts,rng.sample(list('ABCDEFGH'),len(parts)))}
 inv=[{'id':remap[p['id']],'type':p['part'],'pose':p['spawn']['pose'],'xy':p['spawn']['xy']} for p in parts]
 rng.shuffle(inv)
 exp=[[remap[g['part']],g.get('seat',''),remap.get(g.get('on'),''),g.get('pose','')] for g in goals]
 cases.append(dict(group=group,text=words,inventory=inv,expected=exp,ordered=ordered,source=src))
for kind in ['stack','ring','pair','stand','bore','pocket']:
 ns=[n for n in names if Path(n).stem.startswith(kind+'_') and ('_size' in n or kind=='pair')]
 for n in rng.sample(ns,2):
  s=json.loads(git('show',ref+':'+n)); add('control',s['instructions'][0],s['parts'],s['goals'],s.get('ordered',False),n)
for i in range(12):
 base,other=[(24,16),(24,30),(30,16)][i%3]
 L={16:50,24:70,30:100}
 parts=[dict(id=k,part=t,spawn={'pose':p,'xy':xy}) for k,t,p,xy in [('x',f'bolt_m{base}x{L[base]}','standing',[.67,-.18]),('y',f'bolt_m{other}x{L[other]}','lying',[.68,-.36]),('w','washer_m33','lying',[.86,-.14])]]
 ring=dict(part='w',on='x')
 verb,second=(f'insert the M{other} bolt into the M{other} bore',dict(part='y',seat=f'bore_m{other}')) if i<6 else (f'stand the M{other} bolt upright in the tray',dict(part='y',seat='tray',pose='standing'))
 first=f'place the washer over the standing M{base} bolt'
 words=f'First {first}, then {verb}.' if i%2==0 else f'First {verb}, then {first}.'
 add('compound',words,parts,[ring,second] if i%2==0 else [second,ring],True,'independent synthetic counterfactual')
rng.shuffle(cases)
for i,r in enumerate(cases):r['n']=i+1
Path('cases.json').write_text(json.dumps(cases,indent=1))
prompt='Interpret the following independent tabletop commands using their nominal visible inventory. Return only a JSON object mapping case numbers to arrays of goals, each goal a four-string array [moved part ID, destination seat, supporting part ID, requested final pose]. Use empty string for absent fields. Seats are tray, bore_m16, bore_m24, bore_m30, hex_m24, hex_m30, hex_m36. A part placed onto a free-standing part uses an empty seat. A part inserted through a washer into a bore names both the bore and supporting washer. Pose is empty unless explicitly required for the moved part, e.g. standing. Preserve requested order. No commentary.\n'
Path('prompt.txt').write_text(prompt+'\n'.join(json.dumps({k:r[k] for k in ('n','text','inventory')}) for r in cases))
