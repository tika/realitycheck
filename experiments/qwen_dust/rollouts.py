"""Execute Qwen's committed pixel choices through the same controller as the Astra comparison."""

import argparse
import json
from pathlib import Path
import sys

PUBLIC = Path(__file__).resolve().parents[1] / "astra_public"
sys.path.insert(0, str(PUBLIC))
from run import TASKS, episode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("fit", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("variant", choices=["base", "dust"])
    parser.add_argument("task", choices=TASKS)
    args = parser.parse_args()
    picks = json.loads((args.fit / args.variant / "choices.json").read_text())
    for seed in range(4):
        mode = "repaired" if args.task == TASKS[1] else "astra"
        episode(args.task, seed, args.out / args.variant, picks, mode)
        result = args.out / args.variant / mode / f"{args.task}-{seed}" / "result.json"
        row = json.loads(result.read_text())
        row["controller_mode"] = row.pop("mode")
        row["mode"] = "qwen_" + args.variant
        row["selector"] = (
            "Qwen3-VL 2B" if args.variant == "base" else "Qwen3-VL 2B + Dust"
        )
        result.write_text(json.dumps(row, indent=2) + "\n")
