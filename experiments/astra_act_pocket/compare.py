"""Run the normal team or specialist SDK entry point against identical practice starts."""

import argparse
import json

from policy.rc_v1.policy import NataliePolicyV1
from rc_engine.schema import _jpeg_b64, encode_proprio, parse_action

from experiments.astra_act_ring.scenes import env_for

from .entry import PocketPolicy


class WristAndSideViews:
    def __init__(self, env):
        self.env = env

    def __getitem__(self, camera):
        image = self.env._grab(self.env.data, camera, (640, 360))
        return _jpeg_b64(image, 90)

    def items(self):
        return ((view, self[view]) for view in ("left", "right", "wrist"))


def compare(args):
    policy = PocketPolicy() if args.policy == "specialist" else NataliePolicyV1()
    policy.load()
    env = env_for(args.task)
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
                        "task_id": args.task,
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
    p.add_argument("policy", choices=["specialist", "team"])
    p.add_argument("task")
    p.add_argument("first", type=int)
    p.add_argument("count", type=int)
    compare(p.parse_args())
