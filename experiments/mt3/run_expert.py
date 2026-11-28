"""Run Tika's PrivilegedExpert in-process on matrix tasks; report success and optionally record demos."""
import json, sys, time, pathlib, pickle
import numpy as np
S = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path.home() / ".local/share/realitycheck/pack-60b22acaa2de/engine"))
sys.path.insert(0, str(S / "tk/experiments"))
from rc_engine.tasks.tabletop import TableTask, TabletopEnv
from modal_rc.expert import PrivilegedExpert

def episode(env, expert, seed, record):
    raw = env.reset(seed)
    expert.reset(env)
    traj, start = [], None
    if record:
        start = {name: (env.data.xpos[env.part_body[name]].copy(), env.data.xquat[env.part_body[name]].copy())
                 for name in env.part_body}
        start["_fixture"] = getattr(env, "fixture_pose", None)
    res = None
    for _ in range(1200):
        a = expert.act(env, raw)
        if record:
            traj.append(dict(q=env.data.qpos[:6].copy(), dq=np.array(a.values), g=float(a.gripper),
                             sub=expert.current_subtask))
        res = env.step(a)
        raw = res.obs
        if res.done:
            break
    return dict(success=bool(res.success), score=float(res.score), steps=env.step_count,
                stop=getattr(env, "protective_stop", None)), dict(start=start, traj=traj)

if __name__ == "__main__":
    tasks = sys.argv[1].split(","); seeds = [int(x) for x in sys.argv[2].split(",")]
    out = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
    for t in tasks:
        task = TableTask.from_json(json.loads((S / "tasks" / f"{t}.json").read_text()))
        env = TabletopEnv(task); env.render = False
        expert = PrivilegedExpert()
        for s in seeds:
            t0 = time.time()
            try:
                r, demo = episode(env, expert, s, out is not None)
            except Exception as e:
                print(t, s, "ERROR", repr(e)[:200], flush=True); continue
            print(t, s, r, f"{time.time()-t0:.0f}s", flush=True)
            if out is not None and r["success"]:
                out.mkdir(parents=True, exist_ok=True)
                pickle.dump(dict(task=t, seed=s, **r, **demo), open(out / f"{t}-{s}.pkl", "wb"))
        env.close()
