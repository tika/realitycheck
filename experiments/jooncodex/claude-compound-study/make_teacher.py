import json,shutil
from pathlib import Path
p=Path.cwd()
current={x['text']:x for x in json.load(open('cases.json'))}
old=json.load(open('first-pass/cases.json'))
responses={r['n']:r['actual'] for r in json.load(open('first-pass/claude.json'))}
plans={}
for c in old:
 if c['text'] not in current or current[c['text']]['inventory']!=c['inventory']:continue
 kinds={v['id']:v['type'] for v in c['inventory']}
 plans[c['text']]=[[kinds[obj],seat,kinds.get(base),pose] for obj,seat,base,pose in responses[c['n']]]
q=p/'teacher'/'policy'
shutil.copytree(p.parent/'m30-fresh-joon/base/policy',q,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
cell=q/'posefit/task_router.py'
cell.write_text(cell.read_text()+'''

# Offline diagnostic with cached teacher outputs for the synthetic test panel.
_original_route = route_task_detailed
def route_task_detailed(instruction, goal_images, detected_parts, fixture_seats, base_xy=(0.,0.)):
    import json
    from pathlib import Path
    plans = json.loads(Path(__file__).with_name("teacher_plans.json").read_text())
    if instruction not in plans:
        return _original_route(instruction, goal_images, detected_parts, fixture_seats, base_xy)
    parts = _normalise_parts(detected_parts)
    by_type = {}
    for part in parts:
        by_type.setdefault(part.get("part_type"), []).append(part)
    goals = []
    for kind, seat, base, pose in plans[instruction]:
        objects = by_type.get(kind, [])
        supports = by_type.get(base, [])
        if len(objects) != 1 or (base and len(supports) != 1):
            return _original_route(instruction, goal_images, detected_parts, fixture_seats, base_xy)
        goals.append(RoutedGoal(objects[0]["id"], seat, shape=objects[0]["shape"], pose=pose or None,
                                on=supports[0]["id"] if base else None, ordered=True))
    return goals
''')
(q/'posefit/teacher_plans.json').write_text(json.dumps(plans))
s=(p/'runner.py').read_text().replace(str(p/'patched/policy'),str(q)).replace('jooncodex-compound-heldout','jooncodex-teacher-diagnostic').replace('for arm in ("posefit_v2","candidate"):', 'for arm in ("candidate",):').replace('root/"jobs.json"','root/"teacher_jobs.json"')
(p/'teacher_runner.py').write_text(s)
jobs=[j for j in json.load(open('jobs.json')) if json.load(open('pack/'+j['task']+'.json'))['instruction'] in plans]
(p/'teacher_jobs.json').write_text(json.dumps(jobs))
print(len(plans),'unchanged planning prompts,',len(jobs),'eligible physical starts')
