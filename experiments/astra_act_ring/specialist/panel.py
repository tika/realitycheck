"""Run one packaged router on specified ring layouts with public observations and force stops."""

import argparse
import json
import os
from pathlib import Path

if os.environ.get("RING_SPECIALIST") == "1":
    from policy.ring_specialist import RingSpecialistPolicy as RouterPolicy
else:
    from policy.router import RouterPolicy

from rc_engine.schema import _jpeg_b64, encode_proprio, parse_action
from rc_engine.tasks.tabletop import TabletopEnv, load_task_file

PRACTICE = Path(__file__).resolve().parent / "layouts"


class Views:
    def __init__(self, env):
        self.env = env

    def __contains__(self, camera):
        return camera in ("left", "right", "wrist")

    def get(self, camera, default=None):
        return self[camera] if camera in self else default

    def __getitem__(self, camera):
        rgb = self.env._grab(self.env.data, camera, (640, 360))
        return _jpeg_b64(rgb, 90)

    def items(self):
        return ((key, self[key]) for key in ("left", "right", "wrist"))


def run(args):
    profile = "public"
    if profile_dir := os.environ.get("RING_STRESS_PROFILE"):
        from rc_engine.tasks.variation import load_eval_profile
        if load_eval_profile(Path(profile_dir)) is None:
            raise ValueError(f"No stress profile in {profile_dir}")
        profile = "eval"
    policy = RouterPolicy()
    policy.load()
    for task_index, task in enumerate(args.tasks):
        spec = load_task_file(args.practice / f"{task}.json", default_visibility="public")
        env = TabletopEnv(spec)
        env.render = False
        try:
            for seed in range(args.first, args.first + args.count):
                rooms = ("real_cell", "industrial_bay", "office", "workshop")
                room = os.environ.get("RING_ROOM") or rooms[(seed + task_index) % 4]
                options = {"profile": profile}
                if profile == "public":
                    options["room"] = room
                else:
                    room = "sampled_by_profile"
                obs = env.reset(seed, options=options)
                goal = env.spec.episode_goal.jpeg(90)
                episode = f"{task}-{seed}"
                instruction = env.spec.sentence()
                if os.environ.get("RING_PARAPHRASE") == "1":
                    size = "24" if "_24" in task else "30"
                    instruction = (
                        f"Slip the M33 washer onto the standing M{size} bolt.",
                        f"Place the washer around the upright M{size} bolt.",
                        f"Slide the washer over the shank of the standing M{size} bolt.",
                        f"Put the M33 washer over the standing M{size} bolt.",
                    )[seed % 4]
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
                            "policy": "router",
                            "task": task,
                            "seed": seed,
                            "room": room,
                            "profile": profile,
                            "instruction": instruction,
                            "score": result.score,
                            "success": result.success,
                            "stop": env.protective_stop,
                            "calls": calls,
                            "peaks": env.safety_peaks,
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
    p.add_argument("first", type=int)
    p.add_argument("count", type=int)
    p.add_argument("--tasks", nargs="+", required=True)
    p.add_argument(
        "--practice",
        type=Path,
        default=PRACTICE,
    )
    run(p.parse_args())
