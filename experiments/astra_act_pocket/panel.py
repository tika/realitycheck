"""Compare one packaged policy with the frozen team base on the same six task families."""

import argparse
import json
from pathlib import Path

from experiments.astra_act_pocket.lean_stack import LeanStackPolicy
from experiments.astra_act_pocket.small_nut import SmallNutPolicy
from experiments.astra_act_pocket.stand_pose import StandPosePolicy
from policy.rc_v1.policy import NataliePolicyV1
from rc_engine.schema import _jpeg_b64, encode_proprio, parse_action
from rc_engine.tasks.tabletop import TabletopEnv, load_task_file

from experiments.astra_act_pocket.combined import CombinedPolicy
from experiments.astra_act_pocket.entry import (
    GentlePublicFixturePolicy,
    PocketPolicy,
    PublicFixturePolicy,
)
from experiments.astra_act_pocket.goal_stack_policy import GoalStackPolicy
from experiments.astra_act_pocket.stackmotion import StackPolicy

POLICIES = {
    "team": NataliePolicyV1,
    "combined": CombinedPolicy,
    "stack": StackPolicy,
    "goal-stack": GoalStackPolicy,
    "lean-stack": LeanStackPolicy,
    "stand-pose": StandPosePolicy,
    "small-nut": SmallNutPolicy,
    "specialist": PocketPolicy,
    "public-m30": PublicFixturePolicy,
    "public-m30-gentle": GentlePublicFixturePolicy,
}
PRACTICE = Path.home() / ".local/share/realitycheck/synthetic-data/tasks"

TASKS = (
    "bolt_and_nut_to_fixture",
    "pair_24_36_any",
    "ring_24",
    "bolt_to_tray",
    "stand_24",
    "stack_24",
)


class Views:
    def __init__(self, env):
        self.env = env

    def __getitem__(self, camera):
        rgb = self.env._grab(self.env.data, camera, (640, 360))
        return _jpeg_b64(rgb, 90)

    def items(self):
        return ((key, self[key]) for key in ("left", "right", "wrist"))


def run(args):
    policy = POLICIES[args.policy]()
    policy.load()
    for task in args.tasks:
        spec = task
        if task not in ("bolt_and_nut_to_fixture", "bolt_to_tray"):
            spec = load_task_file(
                args.practice / f"{task}.json", default_visibility="hidden"
            )
        env = TabletopEnv(spec)
        env.render = False
        try:
            for seed in range(args.first, args.first + args.count):
                obs = env.reset(seed)
                goal = env.spec.episode_goal.jpeg(90)
                episode = f"{task}-{seed}"
                instruction = env.spec.sentence()
                if args.unsized_stack and task in ("stack_24", "stack_30"):
                    instruction = "Centre the washer over the matching bore, then insert the matching bolt through it."
                pending = []
                calls = 0
                for step in range(env.spec.episode_length):
                    if not pending:
                        packet = {
                            "images": Views(env),
                            "goal": goal,
                            "instruction": instruction,
                            "task_id": env.spec.policy_task_id(),
                            "step": step,
                            "episode_id": episode,
                            "proprio": encode_proprio(obs),
                        }
                        action = policy.act(packet)
                        if step == 0:
                            assert action == policy.act(packet), (
                                "step-zero retry changed the command"
                            )
                        pending = list(parse_action(action))
                        calls += 1
                    result = env.step(pending.pop(0))
                    obs = result.obs
                    if result.done:
                        break
                print(
                    json.dumps(
                        {
                            "policy": args.policy,
                            "task": task,
                            "seed": seed,
                            "score": result.score,
                            "success": result.success,
                            "stop": env.protective_stop,
                            "calls": calls,
                            "steps": step + 1,
                            "notes": getattr(policy.episodes.get(episode), "notes", []),
                        }
                    ),
                    flush=True,
                )
        finally:
            env.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("policy", choices=sorted(POLICIES))
    p.add_argument(
        "--unsized-stack",
        action="store_true",
        help="Omit the size from stack instructions and retain the episode goal images.",
    )
    p.add_argument("first", type=int)
    p.add_argument("count", type=int)
    p.add_argument("--tasks", nargs="+", default=TASKS)
    p.add_argument(
        "--practice",
        type=Path,
        default=PRACTICE,
    )
    run(p.parse_args())
