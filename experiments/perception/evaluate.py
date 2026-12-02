"""Score the keypoint model on labelled shards it never trained on.

    python evaluate.py --weights keypoints.safetensors --shards test/tray.npz test/fixture.npz

Reports, per keypoint: how often it is found within 5 px when it is in view, the median and 95th
percentile pixel error, and how often the model fires when the part is absent or hidden. Then the
numbers agreed with Natalie for comparing detectors on seeds 900 to 999: pinch point error, bolt axis
angle error, and error on the two outer holes (bore_m30, bore_m24).

Needs torch, torchvision, safetensors, numpy and pillow; no simulator.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chooser  # noqa: E402  (local module, after the path is set up)

CAMERA = "right"
FOUND = 0.3
CLOSE_PX = 5.0
BOLTS = ("bolt_m16x50", "bolt_m24x70", "bolt_m30x100")


def frames(path: Path):
    """Yield (jpeg bytes, labels dict) for every sample in a shard."""
    with np.load(path, allow_pickle=False) as data:   # shards hold plain arrays only (see gen.pack)
        blob, offsets = data[f"jpeg_{CAMERA}_bytes"], data[f"jpeg_{CAMERA}_offsets"]
        for index, text in enumerate(data["labels"]):
            yield blob[offsets[index]:offsets[index + 1]].tobytes(), json.loads(str(text))


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.floor(len(ordered) * fraction))]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--weights", required=True)
    parser.add_argument("--shards", nargs="+", required=True)
    parser.add_argument("--out", default="", help="write the full report here as JSON")
    args = parser.parse_args()

    net = chooser.load(args.weights)
    stats = {name: {"present": 0, "found": 0, "right": 0, "errors": [], "absent": 0, "false_alarm": 0}
             for name in chooser.CHANNELS}
    pinch_errors, axis_errors, samples = [], [], 0
    for shard in args.shards:
        for jpeg, labels in frames(Path(shard)):
            samples += 1
            predicted = chooser.predict(net, jpeg)
            truth = {name: mark[CAMERA] for name, mark in labels["keypoints"].items()}
            for name in chooser.CHANNELS:
                mark, guess, row = truth.get(name), predicted[name], stats[name]
                fired = guess["score"] > FOUND
                if mark and mark["visible"]:
                    error = math.dist(guess["uv"], mark["uv"])
                    row["present"] += 1
                    row["found"] += fired
                    row["right"] += fired and error < CLOSE_PX
                    if fired:
                        row["errors"].append(error)
                else:
                    row["absent"] += 1
                    row["false_alarm"] += fired
            for bolt in BOLTS:
                head, tip = truth.get(f"{bolt}.head"), truth.get(f"{bolt}.tip")
                if not (head and tip and head["visible"] and tip["visible"]):
                    continue
                guess_head, guess_tip = predicted[f"{bolt}.head"], predicted[f"{bolt}.tip"]
                if min(guess_head["score"], guess_tip["score"]) <= FOUND:
                    continue
                pinch = lambda h, t: np.add(t, chooser.SHANK_PINCH_FRACTION * np.subtract(h, t))  # noqa: E731
                pinch_errors.append(float(np.linalg.norm(pinch(guess_head["uv"], guess_tip["uv"]) - pinch(head["uv"], tip["uv"]))))
                angle = lambda h, t: math.atan2(h[1] - t[1], h[0] - t[0])  # noqa: E731
                difference = angle(guess_head["uv"], guess_tip["uv"]) - angle(head["uv"], tip["uv"])
                axis_errors.append(abs(math.degrees(math.atan2(math.sin(difference), math.cos(difference)))))

    report = {"weights": args.weights, "shards": args.shards, "samples": samples, "camera": CAMERA, "per_channel": {}}
    print(f"{samples} frames, camera {CAMERA}")
    for name, row in stats.items():
        entry = {
            "present": row["present"],
            "right_within_5px": round(row["right"] / row["present"], 4) if row["present"] else None,
            "median_error_px": round(percentile(row["errors"], 0.5), 2) if row["errors"] else None,
            "p95_error_px": round(percentile(row["errors"], 0.95), 2) if row["errors"] else None,
            "false_alarm": round(row["false_alarm"] / row["absent"], 4) if row["absent"] else None,
        }
        report["per_channel"][name] = entry
        print(f"{name:22s} in view {entry['present']:4d}  right<5px {entry['right_within_5px']}  "
              f"median {entry['median_error_px']} px  p95 {entry['p95_error_px']} px  false alarm {entry['false_alarm']}")
    report["shared_test"] = {
        "pinch_error_px": {"n": len(pinch_errors), "median": percentile(pinch_errors, 0.5), "p95": percentile(pinch_errors, 0.95)},
        "axis_error_deg": {"n": len(axis_errors), "median": percentile(axis_errors, 0.5), "p95": percentile(axis_errors, 0.95)},
        "bore_m30_error_px": {"median": report["per_channel"]["fixture.bore_m30"]["median_error_px"],
                              "p95": report["per_channel"]["fixture.bore_m30"]["p95_error_px"]},
        "bore_m24_error_px": {"median": report["per_channel"]["fixture.bore_m24"]["median_error_px"],
                              "p95": report["per_channel"]["fixture.bore_m24"]["p95_error_px"]},
    }
    for key, value in report["shared_test"].items():
        print(f"{key:20s} " + "  ".join(f"{k} {round(v, 2) if isinstance(v, float) else v}" for k, v in value.items()))
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
