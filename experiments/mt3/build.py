"""Record teacher demos (Tika's PrivilegedExpert, true poses) and evaluate MT3 replay through natalie's Mover.

  build.py record TASKS SEEDS LIB      -> append successful demos to LIB (pickle)
  build.py eval   TASKS SEEDS LIB      -> replay retrieved demos (true poses as the 'perception')
"""
import json, math, pathlib, pickle, sys, time
import numpy as np

S = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path.home() / ".local/share/realitycheck/pack-60b22acaa2de/engine"))
sys.path.insert(0, str(S / "tk/experiments"))
sys.path.insert(0, str(S / "mp"))
sys.path.insert(0, str(S / "mt3"))
from rc_engine.schema import JointDelta
from rc_engine.tasks.tabletop import TableTask, TabletopEnv
from policy.rc_v1.kinematics import Kinematics
from policy.rc_v1.strategy import Stage, Mover
import mt3
import os
ALIGN = os.environ.get('MT3_ALIGN', '0') == '1'
NOISE_MM = float(os.environ.get('MT3_NOISE_MM', '0'))
NOISE_DEG = float(os.environ.get('MT3_NOISE_DEG', '0'))


def truth(env, spec):
    start = {}
    for p in spec["parts"]:
        b = env.part_body[p["id"]]
        start[p["id"]] = (env.data.xpos[b].copy(), env.data.xmat[b].reshape(3, 3).copy())
    fx = env.fixture_pose
    seats = {k: (float(v.xy[0]), float(v.xy[1])) for k, v in env.seats.items()}
    return start, (fx.x, fx.y, fx.yaw), seats


def record(tasks, seeds, lib_path):
    from modal_rc.expert import PrivilegedExpert
    kin = Kinematics()
    lib = pickle.loads(pathlib.Path(lib_path).read_bytes()) if pathlib.Path(lib_path).exists() else []
    for t in tasks:
        spec = json.loads((S / "tasks" / f"{t}.json").read_text())
        env = TabletopEnv(TableTask.from_json(spec)); env.render = False
        ex = PrivilegedExpert()
        ok = 0
        for s in seeds:
            raw = env.reset(s); ex.reset(env)
            start, fixture, seats = truth(env, spec)
            traj, pxy, hand, res = [], [], [], None
            for _ in range(1200):
                a = ex.act(env, raw)
                pxy.append({p['id']: env.data.xpos[env.part_body[p['id']]].copy() for p in spec['parts']})
                hand.append(ex.target_part_name)
                kin.set_joints(np.asarray(raw.joint_pos))
                traj.append((kin.grip_point(float(raw.gripper)), kin.rotation(), float(a.gripper)))
                res = env.step(a); raw = res.obs
                if res.done:
                    break
            if not res.success:
                continue
            cyc = mt3.segment(spec, start, fixture, seats, traj, part_xy=pxy, handled=hand)
            if len({c.part for c in cyc}) != len(spec["goals"]):
                continue
            lib.append(mt3.Demo(t, mt3.family_of(t), s, float(res.score), cyc)); ok += 1
        env.close()
        print(f"record {t}: {ok}/{len(seeds)} demos", flush=True)
    pathlib.Path(lib_path).write_bytes(pickle.dumps(lib))
    print("library size", len(lib))


def frames_for(spec, start, fixture, seats):
    """Per goal: part frame and target frame, plus retrieval keys, from (here: true) poses."""
    pfs, tfs, keys, rels = [], [], [], []
    for g in spec["goals"]:
        drawing = next(p["part"] for p in spec["parts"] if p["id"] == g["part"])
        kind = drawing.split("_")[0]
        p0, R0 = start[g["part"]]
        pf = mt3.Frame(p0[0], p0[1], mt3.yaw_of(R0, kind))
        if g.get("seat"):
            s = seats[g["seat"]]; tf = mt3.Frame(s[0], s[1], fixture[2])
        else:
            q0, Q0 = start[g["on"]]
            ok = next(p["part"] for p in spec["parts"] if p["id"] == g["on"]).split("_")[0]
            tf = mt3.Frame(q0[0], q0[1], mt3.yaw_of(Q0, ok))
        rp, _ = tf.to_local([pf.x, pf.y, 0.0], np.eye(3))
        pfs.append(pf); tfs.append(tf); keys.append((drawing, mt3.pose_class(R0, kind)))
        rels.append(np.array([rp[0], rp[1], mt3.wrap(pf.yaw - tf.yaw)]))
    return pfs, tfs, keys, rels


def evaluate(tasks, seeds, lib_path, exclude_same_task=False):
    lib = mt3.Library.load(lib_path)
    kin = Kinematics()
    rows = []
    for t in tasks:
        spec = json.loads((S / "tasks" / f"{t}.json").read_text())
        env = TabletopEnv(TableTask.from_json(spec)); env.render = False
        for s in seeds:
            raw = env.reset(s)
            start, fixture, seats = truth(env, spec)
            pfs, tfs, keys, rels = frames_for(spec, start, fixture, seats)
            if NOISE_MM > 0:   # stand-in for camera estimates: xy noise (mm) and yaw noise (deg)
                rng = np.random.default_rng(s)
                jit = lambda f: mt3.Frame(f.x + rng.normal(0, NOISE_MM / 1000), f.y + rng.normal(0, NOISE_MM / 1000),
                                          f.yaw + math.radians(rng.normal(0, NOISE_DEG)))
                pfs = [jit(f) for f in pfs]; tfs = [jit(f) for f in tfs]
            pool = mt3.Library([d for d in lib.demos if not (exclude_same_task and d.task == t)])
            demo = pool.retrieve(mt3.family_of(t), keys, rels)
            if demo is None:
                rows.append((t, s, False, 0.0, 0, "no demo for key %s" % keys)); print(rows[-1], flush=True); continue
            mover = Mover(kin)
            goal_parts = [g["part"] for g in spec["goals"]]

            def held_offset(k, env=env):   # true-pose stand-in for a wrist-camera measurement
                return env.data.xpos[env.part_body[goal_parts[k]]][:2] - kin.grip_point(float(env_obs[0].gripper))[:2]
            env_obs = [raw]
            gids = [g["part"] for g in spec["goals"]]
            mover.load(mt3.plan_from_demo(demo, dict(zip(gids, pfs)), dict(zip(gids, tfs)), Stage,
                                          locate=lambda pid: env.data.xpos[env.part_body[pid]][:2].copy()))
            q_cmd = np.asarray(raw.joint_pos, float).copy()
            res = None; after = 0
            for _ in range(1200):
                a = mover.action(np.asarray(raw.joint_pos), float(raw.gripper), q_cmd)
                if a is None:
                    dq, g = np.zeros(6), (mover.stages[-1].gripper if mover.stages else 1.0)
                else:
                    dq, g = a
                q_cmd = q_cmd + np.clip(dq, -0.05, 0.05)
                res = env.step(JointDelta(values=tuple(float(v) for v in np.clip(dq, -0.05, 0.05)), gripper=float(g)))
                raw = res.obs; env_obs[0] = raw
                after = after + 1 if a is None else 0
                if res.done or after > 60:
                    break
            why = (getattr(env, "protective_stop", None) or {}).get("limit") or (
                mover.log[-1]["end"] if mover.log else "-")
            rows.append((t, s, bool(res.success), round(float(res.score), 1), env.step_count,
                         f"demo {demo.task}/{demo.seed} {[c.pose for c in demo.cycles]}; key {keys}; last {why}; end " +
                         str({g["part"]: (mt3.pose_class(env.data.xmat[env.part_body[g["part"]]].reshape(3, 3), g["part"].split("_")[-1] if False else next(p["part"] for p in spec["parts"] if p["id"] == g["part"]).split("_")[0]),
                                          [round(float(v), 3) for v in env.data.xpos[env.part_body[g["part"]]]]) for g in spec["goals"]})))
            print(rows[-1], flush=True)
        env.close()
    return rows


_still_n = [0]


def _still(env):
    # stop a finished replay once the scene has settled for 20 steps (the engine scores the held state)
    _still_n[0] += 1
    return _still_n[0] > 60


if __name__ == "__main__":
    mode, tasks, seeds, lib = sys.argv[1], sys.argv[2].split(","), sys.argv[3], sys.argv[4]
    lo, hi = (int(v) for v in seeds.split(":"))
    if mode == "record":
        record(tasks, range(lo, hi), lib)
    else:
        rows = evaluate(tasks, range(lo, hi), lib, exclude_same_task=(mode == "eval-x"))
        import collections
        fam = collections.defaultdict(list)
        for r in rows:
            fam[r[0]].append(r)
        print("\nSUMMARY")
        for k, v in fam.items():
            print(f"  {k:10s} {sum(r[2] for r in v)}/{len(v)}  mean {sum(r[3] for r in v)/len(v):.1f}")
