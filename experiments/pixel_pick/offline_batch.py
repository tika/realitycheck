"""Run the tray task on many starts with no hosted model: keypoint model picks the pixels, IK executes.

    python offline_batch.py --seeds 0 30 --port 8090 --weights runs/perception-out/v2/keypoints.safetensors --out runs/offline-a

For each start: `pixel_pick.py observe`, then `perception/chooser.py` writes decision.json from the
right-camera frame and the instruction, then `pixel_pick.py pick` and `place`. One line per start is
appended to <out>/results.jsonl, including the stage that failed and why, so a failed start still
tells us something. Standard library only; it launches the other scripts with the interpreters
they need (the pack's engine Python for the executor, a uv environment with torch for the chooser).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ENGINE_PYTHON = REPO / "pack" / "reality-check-practice" / "engine" / ".venv" / "bin" / "python"
EXECUTOR = Path(__file__).resolve().parent / "pixel_pick.py"
CHOOSER = REPO / "experiments" / "perception" / "chooser.py"
TORCH_ENV = ["uv", "run", "--quiet", "--no-project", "--python", "3.12", "--with", "torch", "--with", "torchvision",
             "--with", "safetensors", "--with", "pillow", "--with", "numpy", "python"]
STAGE_TIMEOUT = 300


def run(command: list[str]) -> tuple[bool, str]:
    """(succeeded, last line of output)."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=STAGE_TIMEOUT,
                              env={**__import__("os").environ, "MUJOCO_GL": "cgl"})
    except subprocess.TimeoutExpired:
        return False, f"timed out after {STAGE_TIMEOUT} s"
    lines = [line for line in (done.stdout + done.stderr).strip().splitlines() if line.strip()]
    return done.returncode == 0, lines[-1][:300] if lines else ""


def one_start(task: str, seed: int, port: int, weights: Path, out: Path) -> dict:
    folder = out / f"{task}-{seed}"
    executor = [str(ENGINE_PYTHON), str(EXECUTOR)]
    row = {"task": task, "seed": seed, "failed_stage": None, "message": ""}
    ok, message = run([*executor, "observe", "--task", task, "--seed", str(seed), "--port", str(port), "--out", str(folder)])
    if not ok:
        return {**row, "failed_stage": "observe", "message": message}
    episode = json.loads((folder / "episode.json").read_text(encoding="utf-8"))
    row["instruction"] = episode["instruction"]
    ok, message = run([*TORCH_ENV, str(CHOOSER), "--weights", str(weights), "--frame", str(folder / "start-right.jpg"),
                       "--instruction", episode["instruction"], "--out", str(folder / "decision.json")])
    if not ok:
        return {**row, "failed_stage": "choose", "message": message}
    row["choice"] = message
    for stage in ("pick", "place"):
        ok, message = run([*executor, stage, "--port", str(port), "--out", str(folder)])
        if not ok:
            return {**row, "failed_stage": stage, "message": message}
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    return {**row, **{key: result.get(key) for key in ("success", "score", "steps", "quality", "episode_finished")},
            "message": message}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--task", default="bolt_to_tray")
    parser.add_argument("--seeds", type=int, nargs=2, required=True, metavar=("FIRST", "LAST"), help="LAST is excluded")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--weights", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    weights = Path(args.weights).resolve()
    if not weights.is_file() or not ENGINE_PYTHON.exists():
        sys.exit("need the weights file and the pack's engine environment (uv sync in pack/.../engine)")
    started, wins = time.monotonic(), 0
    with (out / "results.jsonl").open("a", encoding="utf-8") as log:
        for seed in range(*args.seeds):
            row = one_start(args.task, seed, args.port, weights, out)
            wins += bool(row.get("success"))
            log.write(json.dumps(row) + "\n")
            log.flush()
            outcome = f"success {row.get('score'):.1f}" if row.get("success") else f"no ({row['failed_stage'] or 'ran to the end'}: {row['message'][:90]})"
            print(f"seed {seed:3d}  {outcome}", flush=True)
    count = args.seeds[1] - args.seeds[0]
    print(f"{wins}/{count} completed in {time.monotonic() - started:.0f} s")


if __name__ == "__main__":
    main()
