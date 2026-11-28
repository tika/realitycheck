"""Score each full public episode using the pinned team expert and an optional image-selected pick."""
import argparse
import json
import os
from pathlib import Path
import sys

import numpy as np

from observe import ROOT, TASKS
from rc_engine.schema import JointDelta
from rc_engine.tasks.tabletop import TabletopEnv

sys.path.insert(0, os.environ["RC_EXPERT_SRC"])
import controller
import fixture_expert


def pixel_xy(env, pick, height):
    camera = env.model.camera(pick["camera"]).id
    u, v = pick["uv"]
    f = 180 / np.tan(np.deg2rad(env.model.cam_fovy[camera] / 2))
    ray = env.data.cam_xmat[camera].reshape(3, 3) @ np.array([(u-319.5)/f, (179.5-v)/f, -1])
    eye = env.data.cam_xpos[camera]
    return (eye + ray * ((height-eye[2])/ray[2]))[:2]


class InitialPick:
    """Override only the expert's first grasp lookup per part. Later feedback uses engine state."""
    def __init__(self, env, picks):
        self.env = env
        self.picks = dict(picks)
        self.used = {}

    def __getattr__(self, key):
        return getattr(self.env, key)

    def choose(self, key, pos):
        point = pos.copy()
        point[:2] = pixel_xy(self.env, self.picks.pop(key), pos[2])
        self.used[key] = point.tolist()
        return point

    def bolt_points(self, name, *args):
        points = self.env.bolt_points(name, *args)
        if name == "small_bolt" and name in self.picks:
            points = {**points, "centre": self.choose(name, points["centre"])}
        return points

    def part_pose(self, name, *args):
        pos, rot = self.env.part_pose(name, *args)
        if name in self.picks:
            pos = self.choose(name, pos)
        return pos, rot


def episode(task, seed, out, picks, mode):
    env = TabletopEnv(task)
    env.render = False
    env.reset(seed)
    supplied = picks[f"{task}-{seed}"] if mode != "reference" else {}
    observed = InitialPick(env, supplied)
    if task == TASKS[0]:
        policy = controller.ScriptedController(observed, controller.INIT)
    elif mode == "repaired":
        from fixture_repair import FixtureRepair
        policy = FixtureRepair(observed, fixture_expert.INIT)
    else:
        policy = fixture_expert.FixtureExpert(observed, fixture_expert.INIT)
    states = [env.data.qpos.copy()]
    timeline = []
    actions = []
    for _ in range(env.spec.episode_length):
        dq, grip = policy.act()
        action = JointDelta(values=tuple(float(a) for a in dq), gripper=float(grip))
        res = env.step(action)
        actions.append([*action.values, action.gripper])
        states.append(env.data.qpos.copy())
        evaluation = env.last_eval or env.evaluate()
        timeline.append([getattr(policy, "stage", getattr(policy, "phase", "")), evaluation.counted, float(res.score)])
        if res.done:
            break
    assert res.done, "Engine did not reach a terminal result"
    result = dict(task=task, seed=seed, mode=mode, steps=env.step_count, seconds=env.step_count/20,
                  success=bool(res.success), score=float(res.score), quality=float(res.quality),
                  goals={g.goal.part: dict(seat=g.goal.seat, met=bool(g.met), pose_ok=bool(g.pose_ok),
                        released=bool(g.released), at_rest=bool(g.at_rest), wrong_seat=g.wrong_seat)
                        for g in evaluation.goals}, violations=evaluation.violations,
                  pixels=supplied, selected_world=observed.used)
    if observed.picks:
        assert not res.success, f"Successful run omitted selections: {observed.picks}"
        result["unreached_picks"] = sorted(observed.picks)
    folder = out/mode/f"{task}-{seed}"
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    (folder/"timeline.json").write_text(json.dumps(timeline))
    np.savez_compressed(folder/"trajectory.npz", qpos=states, actions=actions)
    print(task, seed, mode, result["score"],result["success"],result["goals"],flush=True)
    env.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode",choices=["reference","astra","repaired"])
    parser.add_argument("task",choices=TASKS)
    parser.add_argument("seeds",nargs="+", type=int)
    parser.add_argument("--out",type=Path,default=ROOT/"runs")
    args=parser.parse_args()
    picks=json.loads((ROOT/"choices.json").read_text()) if args.mode!="reference" else {}
    for seed in args.seeds:
        episode(args.task,seed,args.out,picks,args.mode)
