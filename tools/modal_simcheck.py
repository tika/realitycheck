"""Fidelity of policy/rc_v1/sim_check.py against the organisers' engine, on Modal.

Each container runs the engine in-process (rc_engine EpisodeManager, the same code the HTTP server calls;
protective stop enforced) and the team policy (policy.router:RouterPolicy) over its share of the starts.
Every plan rc_v1 loads into its Mover while the gripper is open (a pick from the table) is recorded with:
the policy's perceived target and fixture, the engine's TRUE part and fixture poses, the joints, and the
engine's part pose after each stage and at the plan's end (the real outcome). After the episode the same
plan is run in the internal sim twice: from the TRUE poses (physics-only fidelity) and from the perceived
poses (end-to-end fidelity). Optional env RC_SIM_CHOOSE=1 is passed to the policy (chooser on).

Usage (worktree root, Modal CLI logged in):
  RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-2148 RC_EVAL_GPU=L40S ~/Desktop/hackathons/rc-venv/bin/modal run \
      tools/modal_simcheck.py --tasks stand_16,bore_16 --seeds 0:8 --profile eval --name fid_a
Results: ~/Desktop/hackathons/rc-data/simcheck/<name>/results.json
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import modal

REPO = Path(__file__).resolve().parents[1]
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
WEIGHTS = Path(os.path.expanduser(os.environ.get("RC_WEIGHTS_DIR", "~/Desktop/hackathons/rc-weights-2148")))
PROFILE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/wide_profile"))
PRACTICE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"))
EVAL_GPU = os.environ.get("RC_EVAL_GPU", "L40S")
GL = {"MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "NVIDIA_DRIVER_CAPABILITIES": "all"} if EVAL_GPU else \
     {"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa"}
PASS_ENV = {k: os.environ[k] for k in ("RC_SIM_CHOOSE", "RC_SIM_K", "RC_SIM_FAMILIES", "RC_SIM_HELD", "RC_SIM_CALL_S", "RC_SIM_POSES") if k in os.environ}

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libglvnd0")
    .pip_install("torch==2.14.1", "torchvision==0.29.1",
                 **({} if EVAL_GPU else {"index_url": "https://download.pytorch.org/whl/cpu"}))
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .env({**GL, "YOLO_OFFLINE": "1", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2",
          "RC_WEIGHTS_DIR": "/weights", "RC_SAFETY_STOP": "enforce", **PASS_ENV})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(str(WEIGHTS), "/weights")
    .add_local_dir(str(PROFILE), "/profile")
    .add_local_dir(str(PRACTICE), "/practice")
)
app = modal.App("rc-simcheck", image=image)


def _plan_kind(goal: dict, part_id: str, names=()) -> tuple[str, str | None]:
    from policy.rc_v1.policy import goal_seat
    if not any("release" in n or "insert" in n or n == "drop" for n in names):
        return "grasp", None
    if goal.get("pose") == "standing":
        return "stand", None
    if goal.get("seat") == "tray":
        return "tray", None
    if goal.get("seat") == "hole":
        return "bore", goal_seat(goal, part_id)
    if goal.get("seat") == "pocket":
        return "pocket", goal_seat(goal, part_id)
    return "grasp", None


def run_jobs(jobs: list, profile: str, max_steps: int = 1200, replay: bool = True) -> list[dict]:
    import copy
    import time
    import numpy as np
    sys.path.insert(0, "/repo")
    sys.path.insert(0, "/engine")
    os.makedirs("/tmp/pack", exist_ok=True)
    import shutil
    for t in {j[0] for j in jobs}:
        if os.path.exists(f"/practice/{t}.json"):
            shutil.copy(f"/practice/{t}.json", f"/tmp/pack/{t}.json")
    from rc_engine.episode import EpisodeManager
    from rc_engine.packs import load_packs
    from rc_engine.tasks import builtin_catalog
    if os.path.isdir("/profile/profiles") and not os.path.exists("/tmp/pack/profiles"):
        shutil.copytree("/profile/profiles", "/tmp/pack/profiles")   # the eval profile must sit in the packs dir
    catalog = builtin_catalog()
    load_packs("/tmp/pack", catalog)
    envs = {t: catalog.make(t) for t in {j[0] for j in jobs}}
    mgr = EpisodeManager(envs, 90)

    import policy.rc_v1.policy as v1
    import policy.rc_v1.strategy as strat
    from policy.rc_v1 import bolt_strategies as bs
    from policy.rc_v1.kinematics import Kinematics
    from policy.rc_v1.sim_check import Scene, SimCheck, predicted_ok
    from policy.router import RouterPolicy

    rec = {"plans": [], "q": None, "opening": None, "q_cmd": None, "env": None, "depth": 0}

    def gt_parts(env):
        out = {}
        for name in env.part_body:
            if name not in env._parts:
                continue
            pos, rot = env.part_pose(name)
            out[name] = {"part_id": env._parts[name].part.part_id, "pos": pos.tolist(), "rot": rot.tolist()}
        return out

    orig_load = strat.Mover.load

    def consume(p, env, opening=None):
        for e in p["mover"].log[p["seen"]:]:
            p["gt_stage"].append({"stage": e["stage"], "end": e.get("end"), "step": env.step_count,
                                  "parts": gt_parts(env), "opening": opening})
        p["seen"] = len(p["mover"].log)

    def load(self, stages):
        orig_load(self, stages)
        env = rec["env"]
        if env is None:
            return
        for old in rec["plans"]:
            if old["mover"] is self and not old["closed"]:
                consume(old, env, rec["opening"])   # its last stage ended in this call
                old["closed"] = True
        rec["plans"].append({"mover": self, "closed": False, "seen": len(self.log),
                             "stages_copy": copy.deepcopy(list(stages)), "names": [s.name for s in stages],
                             "q": None if rec["q"] is None else rec["q"].copy(), "opening": rec["opening"],
                             "q_cmd": None if rec["q_cmd"] is None else np.asarray(rec["q_cmd"]).copy(),
                             "gt_start": gt_parts(env), "gt_stage": [], "log0": len(self.log),
                             "fixture_true": [env.fixture_pose.x, env.fixture_pose.y, env.fixture_pose.yaw],
                             "step0": env.step_count, "st": None, "after_lift": self.after_lift})

    strat.Mover.load = load
    orig_act = v1.NataliePolicyV1._act

    def _act(self, st, obs):
        rec["depth"] += 1
        n0 = len(rec["plans"])
        try:
            return orig_act(self, st, obs)
        finally:
            rec["depth"] -= 1
            for p in rec["plans"][n0:]:
                if p["st"] is None:
                    p["st"] = st
                    p["target"] = copy.deepcopy(st.target)
                    if p["target"] is not None:
                        p["target"].mask = None
                        p["target"].camera = None
                    p["fixture_est"] = None if st.fixture is None else [float(v) for v in st.fixture]
                    p["goal"] = dict(st.goals[st.gi]) if st.goals and st.gi < len(st.goals) else {}

    v1.NataliePolicyV1._act = _act

    policy = RouterPolicy()
    policy.load()
    sim = SimCheck()
    rows = []
    for task, seed in jobs:
        rec["plans"] = []
        body = {"task_id": task, "seed": seed}
        if profile:
            body["options"] = {"profile": profile}
        t0 = time.time()
        r = json.loads(json.dumps(mgr.reset(body)))
        env = mgr.env
        rec["env"] = env
        ep, obs = r["episode_id"], r["observation"]
        act_s, act_max, last, n, held = 0.0, 0.0, {}, 0, 0
        for _ in range(max_steps):
            envl = {**obs, "episode_id": ep, "step": obs.get("step", n), "task_id": obs.get("task_id", task)}
            prop = obs["proprio"]
            rec["q"], rec["opening"] = np.asarray(prop["joint_pos"], float), float(prop["gripper"])
            rec["q_cmd"] = env.target.copy()
            n_plans = len(rec["plans"])
            t = time.time()
            action = policy.act(envl)
            dt = time.time() - t
            act_s += dt
            act_max = max(act_max, dt)
            s = json.loads(json.dumps(mgr.step({"episode_id": ep, "step": envl["step"], "action": action})))
            n += 1
            # stage ends of the plans that were running: the engine's part poses right after each stage
            for p in rec["plans"]:
                if not p["closed"] and len(p["mover"].log) > p["seen"]:
                    consume(p, env, float(s["observation"]["proprio"]["gripper"]) if "observation" in s else None)
            for p in rec["plans"][n_plans:]:
                p["gt_after_first"] = gt_parts(env)
            last = s
            if s.get("done"):
                break
            obs = s["observation"]
            st_now = None
            try:
                st_now = policy.rc.episodes.get(str(ep))
            except Exception:
                pass
            held = held + 1 if getattr(st_now, "phase", None) == "hold" else 0
            if held >= 60:
                break
        info = last.get("info") or {}
        goals_ok = {g.part: bool(env._goal_ok(g)) for g in env.task.goals}
        row = {"task": task, "seed": seed, "success": bool(last.get("success")), "score": round(float(last.get("score") or 0), 1),
               "steps": n, "act_s": round(act_s, 2), "act_max_s": round(act_max, 2), "wall_s": round(time.time() - t0, 1),
               "protective_stop": info.get("protective_stop"), "peaks": info.get("safety_peaks"), "goals_ok": goals_ok,
               "notes": None, "plans": []}
        try:
            row["notes"] = policy.rc.episodes.get(str(ep)).notes
        except Exception:
            pass
        # ---- replay every table pick in the internal sim
        for i, p in enumerate(rec["plans"] if replay else []):
            if p.get("target") is None or p["opening"] is None or p["opening"] < 0.9 or p["q"] is None:
                continue
            if not any(nm in ("close", "standing-close", "nut-pusher-close", "lift") or "close" in nm for nm in p["names"]):
                continue
            tgt = p["target"]
            pid = tgt.part_id
            gs = p["gt_start"]
            cands = [k for k, v in gs.items() if v["part_id"] == pid]
            if not cands:
                continue
            name = min(cands, key=lambda k: np.linalg.norm(np.asarray(gs[k]["pos"][:2]) - np.asarray(tgt.xy)))
            kind, seat = _plan_kind(p["goal"], pid, p["names"])
            pr = {"i": i, "names": p["names"], "part": name, "part_id": pid, "pose_est": getattr(tgt, "pose", None),
                  "kind": kind, "seat": seat, "xy_est": [float(v) for v in tgt.xy],
                  "pos_true": gs[name]["pos"], "rot_true": gs[name]["rot"],
                  "fixture_est": p.get("fixture_est"), "fixture_true": p["fixture_true"],
                  "head_xyz": None if getattr(tgt, "head_xyz", None) is None else [float(v) for v in tgt.head_xyz],
                  "tip_xyz": None if getattr(tgt, "tip_xyz", None) is None else [float(v) for v in tgt.tip_xyz],
                  "axis_xy": [float(v) for v in tgt.axis_xy], "flat_yaw": getattr(tgt, "flat_yaw", None),
                  "q": p["q"].tolist(), "q_cmd": p["q_cmd"].tolist(), "opening": p["opening"],
                  "real_stages": [{"stage": g["stage"], "end": g["end"], "step": g["step"], "opening": g["opening"],
                                   "pos": g["parts"][name]["pos"], "axis_z": g["parts"][name]["rot"][2][0]}
                                  for g in p["gt_stage"]]}
            # the real outcome: held after the lift stage, and the plan's final pose (last stage end)
            lift = next((g for g in pr["real_stages"] if g["stage"] == "lift"), None)
            z0 = gs[name]["pos"][2]
            pr["real_lifted"] = None if lift is None else bool(lift["pos"][2] > z0 + 0.03)
            pr["real_final"] = pr["real_stages"][-1] if pr["real_stages"] else None
            pr["real_goal_ok"] = goals_ok.get(name)
            pr["real_ok"] = pr["real_lifted"] if kind == "grasp" else pr["real_goal_ok"]
            # sim from the TRUE poses, then from the perceived ones
            for label, scene in (("true", Scene(pid, np.asarray(gs[name]["pos"]), np.asarray(gs[name]["rot"]),
                                                tuple(p["fixture_true"]), pr["pose_est"] or "?")),
                                 ("est", sim.scene(tgt, p.get("fixture_est") or p["fixture_true"]))):
                try:
                    out = sim.simulate(scene, p["stages_copy"], p["q"], p["opening"], q_cmd=p["q_cmd"], settle_s=0.0 if label == "true" else 0.15,
                                       max_steps=900, wall_budget_s=20.0, after_lift=p["after_lift"])
                    out["ok"] = predicted_ok(out, kind, scene.fixture, seat)
                    pr[f"sim_{label}"] = out
                except Exception as exc:
                    pr[f"sim_{label}"] = {"error": f"{type(exc).__name__}: {exc}"}
            row["plans"].append(pr)
        rows.append(row)
        print(json.dumps({k: row[k] for k in ("task", "seed", "success", "score", "steps", "act_s")}
                         | {"plans": [(q["names"][:3], q.get("real_lifted"), q.get("sim_true", {}).get("lifted_after_lift"),
                                       q.get("sim_est", {}).get("lifted_after_lift")) for q in row["plans"]]}), flush=True)
    return rows


@app.function(cpu=4, memory=8192, timeout=3600, gpu=EVAL_GPU or None)
def run(jobs: list, profile: str, replay: bool = True) -> list[dict]:
    return run_jobs([tuple(j) for j in jobs], profile, replay=replay)


@app.local_entrypoint()
def main(tasks: str = "stand_16", seeds: str = "0:8", profile: str = "eval", per_container: int = 4, name: str = "run",
         replay: bool = True):
    lo, hi = (int(v) for v in seeds.split(":")[:2])
    chunks = [[(t, s) for s in range(lo, hi)[i:i + per_container]] for t in tasks.split(",")
              for i in range(0, hi - lo, per_container)]
    rows = []
    for res in run.map(chunks, kwargs={"profile": profile, "replay": replay}, return_exceptions=True):
        if isinstance(res, Exception):
            print("container failed:", repr(res)[:400])
            continue
        rows += res
    rows.sort(key=lambda r: (r["task"], r["seed"]))
    out = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/simcheck")) / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(rows, indent=1, default=str))
    ok = sum(r["success"] for r in rows)
    print(json.dumps({"starts": len(rows), "success": ok, "points": round(sum(r["score"] for r in rows) / max(1, len(rows)), 1),
                      "stops": sum(1 for r in rows if r.get("protective_stop")), "out": str(out)}))
