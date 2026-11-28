"""Local smoke of the int-a router on the export's sample step-0 observation (no simulator): load, then
the normal route, a ring wording and a stack wording on a scene that is neither, and forced specialist failures."""
import copy, glob, json, os, sys
import numpy as np
tree, weights = sys.argv[1], sys.argv[2]
os.environ["RC_WEIGHTS_DIR"] = weights
sys.path.insert(0, tree); sys.path.insert(0, tree + "/rc_sdk")
from policy.router import RouterPolicy, HOME_Q, FilteredEpisode
import base64
d = tree + "/scripts/sample_obs/"
b64 = lambda f: base64.b64encode(open(d + f, "rb").read()).decode()
obs0 = {"instruction": "Pick up the bolt and place it in the tray.", "task_id": "bolt_to_tray",
        "images": {v: b64(v + ".jpg") for v in ("left", "right", "wrist")},
        "goal": {v: b64("goal-" + v + ".jpg") for v in ("left", "right", "wrist")},
        "proprio": {"joint_pos": [float(x) for x in HOME_Q], "joint_vel": [0.0] * 6, "gripper": 1.0}}
pol = RouterPolicy(); pol.load()

def run(tag, instruction, steps=1, mutate=None, q=None):
    out = None
    for k in range(steps):
        o = copy.deepcopy(obs0); o.update(episode_id=tag, step=k, instruction=instruction)
        if q is not None and k:      # a perfect servo: the arm is where the last command put it
            cur = pol.episodes.get(tag)
            o["proprio"]["joint_pos"] = [float(x) for x in getattr(cur, "q_cmd", HOME_Q)]
        if mutate: mutate(o, k)
        out = pol.act(o)
    st = pol.episodes.get(tag)
    print(f"[{tag}] {instruction!r} -> {type(st).__name__} phase={getattr(st, 'phase', None)} last={out.get('type')}")
    for n in list(getattr(st, "notes", []))[:6]: print("     ", str(n)[:230])
    return st

run("a", obs0.get("instruction", ""))
run("b", "Place the washer around the standing bolt.")
run("c", "Centre the washer over the M24 bore, then insert the M24 bolt through it.")
run("d", "Place the washer around the standing bolt.", mutate=lambda o, k: o.pop("goal", None))
# forced acceptance, then failures
real = pol._decline
pol._decline = lambda name, obs: (None, "forced accept (smoke)")
ring = pol.delegates["ring_act"].delegate
orig = ring.act
ring.act = lambda obs: (_ for _ in ()).throw(RuntimeError("boom at step 0"))
run("e", "Place the washer around the standing bolt.")
ring.act = lambda obs: None
run("f", "Place the washer around the standing bolt.")
calls = {"n": 0}
def late(obs):
    calls["n"] += 1
    if calls["n"] > 6: raise RuntimeError("boom after moving")
    return orig(obs)
ring.act = late
away = HOME_Q + np.array([0.2, -0.1, 0.1, 0.0, 0.0, 0.0])
st = run("g", "Place the washer around the standing bolt.", steps=140, q=away)
print("     g notes:", [str(n)[:160] for n in st.notes])
ring.act = orig; pol._decline = real
st = run("h", "Place the washer around the standing bolt.", steps=6)
print("SMOKE DONE")
