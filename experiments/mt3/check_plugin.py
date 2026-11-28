import sys, json, math, types, pathlib, numpy as np
exec(open(pathlib.Path(__file__).with_name('build.py')).read().split("if __name__")[0])
from policy.rc_v1 import mt3_plan as mp_
mp_.load_library(S / 'mt3' / 'mt3_library.json')
def est(pid, drawing, p, R):
    kind = drawing.split('_')[0]
    x = R[:, 0]
    return types.SimpleNamespace(part_id=drawing, xy=p[:2], axis_xy=x[:2] / (np.linalg.norm(x[:2]) + 1e-9),
                                 pose=mt3.pose_class(R, kind) if kind == 'bolt' else None, flat_yaw=None)
for t in sys.argv[1].split(','):
    spec = json.loads((S / 'tasks' / f'{t}.json').read_text())
    env = TabletopEnv(TableTask.from_json(spec)); env.render = False; kin = Kinematics(); ok = 0; n = 0
    for s in range(*map(int, sys.argv[2].split(':'))):
        raw = env.reset(s); start, fx, seats = truth(env, spec)
        goals = []
        for g in spec['goals']:
            dr = lambda pid: next(p['part'] for p in spec['parts'] if p['id'] == pid)
            e = {'part': est(g['part'], dr(g['part']), *start[g['part']]), 'fixture_yaw': fx[2]}
            if g.get('seat'): e['seat_xyz'] = (*seats[g['seat']], 0.0)
            else: e['on'] = est(g['on'], dr(g['on']), *start[g['on']])
            goals.append(e)
        gids=[g['part'] for g in spec['goals']]; stages = mp_.plan_mt3(kin, np.asarray(raw.joint_pos), mt3.family_of(t), goals, locate=lambda i: env.data.xpos[env.part_body[gids[i]]][:2].copy())
        n += 1
        if stages is None: print(t, s, 'no plan'); continue
        m = Mover(kin); m.load(stages); q_cmd = np.asarray(raw.joint_pos, float).copy(); after = 0
        for _ in range(1200):
            a = m.action(np.asarray(raw.joint_pos), float(raw.gripper), q_cmd)
            dq, g = (np.zeros(6), 1.0) if a is None else a
            q_cmd = q_cmd + np.clip(dq, -.05, .05)
            res = env.step(JointDelta(values=tuple(float(v) for v in np.clip(dq, -.05, .05)), gripper=float(g))); raw = res.obs
            after = after + 1 if a is None else 0
            if res.done or after > 60: break
        ok += res.success; print(t, s, bool(res.success), round(float(res.score), 1), env.step_count)
    print(t, f'{ok}/{n}')
