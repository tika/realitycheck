"""Run the normal team or specialist SDK entry point against identical practice starts."""

import argparse
import json

from policy.rc_v1.policy import NataliePolicyV1
from rc_engine.schema import _jpeg_b64, encode_proprio, parse_action
from rc_engine.tasks.tabletop import TabletopEnv

from experiments.astra_act_ring.scenes import env_for

from .entry import GentlePublicFixturePolicy, PocketPolicy, PublicFixturePolicy


class WristAndSideViews:
    def __init__(self, env):
        self.env = env

    def __getitem__(self, camera):
        image = self.env._grab(self.env.data, camera, (640, 360))
        return _jpeg_b64(image, 90)

    def items(self):
        return ((view, self[view]) for view in ("left", "right", "wrist"))


def compare(args):
    policy = {
        "team": NataliePolicyV1,
        "specialist": PocketPolicy,
        "public-m30": PublicFixturePolicy,
        "public-m30-gentle": GentlePublicFixturePolicy,
    }[args.policy]()
    policy.load()
    env = (
        TabletopEnv(args.task)
        if args.task == "bolt_and_nut_to_fixture"
        else env_for(args.task)
    )
    env.render = False
    try:
        for seed in range(args.first, args.first + args.count):
            obs = env.reset(seed)
            goal = env.spec.episode_goal.jpeg(90)
            pending = []
            for step in range(env.spec.episode_length):
                if not pending:
                    packet = {
                        "images": WristAndSideViews(env),
                        "goal": goal,
                        "instruction": env.spec.sentence(),
                        "task_id": env.spec.policy_task_id(),
                        "step": step,
                        "episode_id": str(seed),
                        "proprio": encode_proprio(obs),
                    }
                    pending = list(parse_action(policy.act(packet)))
                result = env.step(pending.pop(0))
                obs = result.obs
                if result.done:
                    break
            print(
                json.dumps(
                    {
                        "seed": seed,
                        "score": result.score,
                        "success": result.success,
                        "stop": env.protective_stop,
                        "steps": step + 1,
                        "notes": policy.episodes[str(seed)].notes,
                    }
                ),
                flush=True,
            )
    finally:
        env.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "policy", choices=["specialist", "team", "public-m30", "public-m30-gentle"]
    )
    p.add_argument("task")
    p.add_argument("first", type=int)
    p.add_argument("count", type=int)
    compare(p.parse_args())
