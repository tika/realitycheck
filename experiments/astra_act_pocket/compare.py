"""Run a single team or specialist policy against one practice task."""

import argparse

from .panel import POLICIES, PRACTICE, run


def compare(args):
    args.tasks = [args.task]
    args.practice = PRACTICE
    run(args)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("policy", choices=POLICIES)
    p.add_argument("task")
    p.add_argument("first", type=int)
    p.add_argument("count", type=int)
    compare(p.parse_args())
