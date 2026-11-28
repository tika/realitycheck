"""Score a public fixture policy and replay the original terminal hold from the same state."""

import argparse
import json

from policy.router import RouterPolicy
from rc_engine.schema import JointDelta, _jpeg_b64, encode_proprio, parse_action
from rc_engine.tasks.tabletop import TabletopEnv


class CameraViews:
    def __init__(self, env):
        self.env = env

    def __getitem__(self, camera):
        rgb = self.env._grab(self.env.data, camera, (640, 360))
        return _jpeg_b64(rgb, 90)

    def items(self):
        return ((camera, self[camera]) for camera in ("left", "right", "wrist"))


def score_terminal_hold(env, seed, prefix, expected_hash):
    env.reset(seed)
    for command in prefix:
        result = env.step(command)
    if env.state_hash() != expected_hash:
        raise RuntimeError(f"Simulator states differ after replay on practice seed {seed}")
    hold = JointDelta((0.0,) * 6, 1.0)
    for _ in range(len(prefix), env.spec.episode_length):
        if result.done:
            break
        result = env.step(hold)
    return dict(score=result.score, success=result.success, stop=env.protective_stop,
                prefix_steps=len(prefix), prefix_hash=expected_hash)


def evaluate(policy, env, seed):
    obs = env.reset(seed)
    episode = f"bolt_and_nut_to_fixture-{seed}"
    goal = env.spec.episode_goal.jpeg(90)
    instruction = env.spec.sentence()
    pending = []
    trajectory = []
    prefix_hash = None
    prefix_length = 0
    for step in range(env.spec.episode_length):
        if not pending:
            packet = dict(images=CameraViews(env), goal=goal, instruction=instruction,
                          task_id=env.spec.policy_task_id(), step=step, episode_id=episode,
                          proprio=encode_proprio(obs))
            action = policy.act(packet)
            if step == 0 and action != policy.act(packet):
                raise RuntimeError("Repeated first observation produced a different action")
            pending = list(parse_action(action))
        command = pending.pop(0)
        trajectory.append(command)
        result = env.step(command)
        state = policy.rc.episodes.get(episode)
        if prefix_hash is None and state is not None and state.phase == "fixture_settle":
            prefix_length = len(trajectory)
            prefix_hash = env.state_hash()
        obs = result.obs
        if result.done:
            break
    row = dict(seed=seed, score=result.score, success=result.success, stop=env.protective_stop,
               steps=len(trajectory), notes=list(policy.episodes[episode].notes))
    if prefix_hash is not None:
        row["terminal_hold"] = score_terminal_hold(env, seed, trajectory[:prefix_length], prefix_hash)
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=int, help="First public practice seed")
    parser.add_argument("count", type=int)
    args = parser.parse_args()
    policy = RouterPolicy()
    policy.load()
    env = TabletopEnv("bolt_and_nut_to_fixture")
    env.render = False
    try:
        for seed in range(args.first, args.first + args.count):
            print(json.dumps(evaluate(policy, env, seed)), flush=True)
    finally:
        env.close()
