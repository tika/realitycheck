"""Offline keypoint chooser that turns a side-camera frame into pixel_pick's decision.json.

Replaces the hosted vision model at inference time by running the local KeypointNet,
decoding heatmap peaks into 640x360 pixels, and applying deterministic part-selection
and grasp-point rules for bolts, nuts, washers, and fixture bores.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image
from safetensors.torch import load_file

_DIR = str(Path(__file__).resolve().parent)
if not sys.path or sys.path[0] != _DIR:
    sys.path.insert(0, _DIR)

from model import HEIGHT, KeypointNet, WIDTH, decode  # noqa: E402

# Must match gen.CHANNELS in name and order (copied here so chooser.py does not import gen.py).
PART_KEYPOINTS: dict[str, tuple[str, ...]] = {
    "bolt_m16x50": ("head", "tip"),
    "bolt_m24x70": ("head", "tip"),
    "bolt_m30x100": ("head", "tip"),
    "nut_m24": ("centre",),
    "nut_m30": ("centre",),
    "nut_m36": ("centre",),
    "washer_m33": ("centre",),
}
SEATS: tuple[str, ...] = (
    "bore_m16",
    "bore_m24",
    "bore_m30",
    "hex_m24",
    "hex_m30",
    "hex_m36",
    "tray",
)
CHANNELS: tuple[str, ...] = (
    tuple(f"{part}.{point}" for part, points in PART_KEYPOINTS.items() for point in points)
    + tuple(f"fixture.{seat}" for seat in SEATS)
)

BOLTS: tuple[str, ...] = tuple(part for part in PART_KEYPOINTS if part.startswith("bolt_"))
NUTS: tuple[str, ...] = tuple(part for part in PART_KEYPOINTS if part.startswith("nut_"))
MODEL_NAME = "keypoint model (offline)"
SHANK_PINCH_FRACTION = 0.45
SYMMETRIC_AXIS_HALF_SPAN_PX = 10.0


def load(weights_path: str | Path, device: str | torch.device = "cpu") -> KeypointNet:
    """Load a KeypointNet from safetensors weights onto device in evaluation mode.

    Uses strict state-dict loading so channel mismatches or incomplete checkpoints fail
    immediately rather than silently producing bad coordinates.
    """
    net = KeypointNet(len(CHANNELS), pretrained=False)
    state = load_file(str(weights_path))
    net.load_state_dict(state, strict=True)
    net.to(device)
    net.eval()
    return net


def predict(net: KeypointNet, frame: Image.Image | bytes) -> dict[str, dict[str, Any]]:
    """Run keypoint inference on one 640x360 RGB camera frame and decode all channels.

    Accepts either a PIL Image or encoded JPEG bytes so callers can pass frames straight
    from the simulator or disk without writing intermediate files.
    """
    if isinstance(frame, (bytes, bytearray, memoryview)):
        with Image.open(io.BytesIO(frame)) as opened:
            image = opened.convert("RGB")
    elif isinstance(frame, Image.Image):
        image = frame.convert("RGB")
    else:
        raise TypeError(f"Expected a PIL Image or JPEG bytes, got {type(frame).__name__}.")

    if image.size != (WIDTH, HEIGHT):
        raise ValueError(
            f"Expected a {WIDTH}x{HEIGHT} camera frame, got {image.size[0]}x{image.size[1]}."
        )

    pixels_hwc = np.asarray(image, dtype=np.float32) / 255.0
    tensor = torch.from_numpy(pixels_hwc).permute(2, 0, 1).unsqueeze(0).contiguous()

    param = next(net.parameters(), None)
    device = param.device if param is not None else torch.device("cpu")

    with torch.no_grad():
        logits = net(tensor.to(device))
        uvs, scores = decode(logits)

    uv_list = uvs[0].detach().cpu().tolist()
    score_list = scores[0].detach().cpu().tolist()
    return {
        channel: {"uv": [float(uv[0]), float(uv[1])], "score": float(score)}
        for channel, uv, score in zip(CHANNELS, uv_list, score_list)
    }


def _require(
    keypoints: dict[str, dict[str, Any]],
    channel: str,
    min_score: float,
) -> tuple[list[float], float]:
    """Return ([u, v], score) for channel, raising ValueError if missing or low-scoring.

    Centralising validation guarantees every failure message names the exact channel
    that blocked the pick.
    """
    entry = keypoints.get(channel)
    if entry is None:
        raise ValueError(f"Missing required keypoint channel '{channel}'.")
    score = float(entry["score"])
    if score < min_score:
        raise ValueError(
            f"Keypoint channel '{channel}' scored {score:.3f}, below min_score {min_score:.3f}."
        )
    uv = entry.get("uv")
    if uv is None or len(uv) != 2:
        raise ValueError(f"Keypoint channel '{channel}' has invalid uv coordinates: {uv!r}.")
    return [float(uv[0]), float(uv[1])], score


def _round_uv(uv: list[float]) -> list[float]:
    """Round a [u, v] pixel coordinate to one decimal place for compact JSON output."""
    return [round(float(uv[0]), 1), round(float(uv[1]), 1)]


def _select_bolt(
    keypoints: dict[str, dict[str, Any]],
    text: str,
    min_score: float,
) -> str:
    """Choose which bolt to grasp based on the instruction and keypoint scores.

    Instructions asking for a smaller or shorter bolt pin the choice to bolt_m16x50, and one
    that names a size pins it to that bolt; otherwise the visible bolt with the highest
    combined head and tip confidence wins.
    """
    if "smaller" in text or "shorter" in text:
        return "bolt_m16x50"
    # An instruction that names a size ("the bolt m24x70", "the M24 bolt") means that bolt, whatever else is in view.
    named = [bolt for bolt in BOLTS if bolt.split("_")[1] in text]
    if not named and "nut" not in text:
        named = [bolt for bolt in BOLTS if bolt.split("_")[1].split("x")[0] in text.replace("-", " ").split()]
    if len(named) == 1:
        return named[0]

    best_bolt: str | None = None
    best_combined = -1.0
    for bolt in BOLTS:
        head_ch = f"{bolt}.head"
        tip_ch = f"{bolt}.tip"
        if head_ch not in keypoints or tip_ch not in keypoints:
            continue
        head_score = float(keypoints[head_ch]["score"])
        tip_score = float(keypoints[tip_ch]["score"])
        if head_score >= min_score and tip_score >= min_score:
            combined = head_score + tip_score
            if combined > best_combined:
                best_combined = combined
                best_bolt = bolt

    if best_bolt is None:
        failing: list[str] = []
        for bolt in BOLTS:
            for point in ("head", "tip"):
                ch = f"{bolt}.{point}"
                score = float(keypoints[ch]["score"]) if ch in keypoints else 0.0
                if score < min_score:
                    failing.append(f"{ch}={score:.3f}")
        raise ValueError(
            f"No bolt has both head and tip scoring at least {min_score:.3f} "
            f"(failing channels: {', '.join(failing)})."
        )
    return best_bolt


def decision(
    keypoints: dict[str, dict[str, Any]],
    instruction: str,
    min_score: float = 0.3,
) -> dict[str, Any]:
    """Build a pixel_pick decision.json dict from decoded keypoints and an instruction.

    Bore keypoints anchor the fixture pose in pixel_pick, while the instruction chooses
    which part to grasp and converts its keypoints into a pinch pixel and part axis.

    `part` names the chosen kit part so the executor can look up its drawing. A bolt also
    gets its `head` and `tip` pixels unchanged: with the drawn length they tell the executor
    whether the bolt lies, stands on its head or leans (the pinch and axis pixels assume it lies).
    """
    bore_far_uv, _ = _require(keypoints, "fixture.bore_m30", min_score)
    bore_near_uv, _ = _require(keypoints, "fixture.bore_m24", min_score)

    text = instruction.lower()
    extra: dict[str, Any] = {}
    if "washer" in text:
        target = "washer_m33"
        centre_uv, score = _require(keypoints, f"{target}.centre", min_score)
        pinch = centre_uv
        axis = [
            [centre_uv[0] - SYMMETRIC_AXIS_HALF_SPAN_PX, centre_uv[1]],
            [centre_uv[0] + SYMMETRIC_AXIS_HALF_SPAN_PX, centre_uv[1]],
        ]
        rationale = f"Selected {target} (centre score {score:.2f})."
    elif "nut" in text and "bolt" not in text:
        candidates = [
            (nut, f"{nut}.centre", float(keypoints[f"{nut}.centre"]["score"]))
            for nut in NUTS
            if f"{nut}.centre" in keypoints
        ]
        if not candidates:
            missing = ", ".join(f"{nut}.centre" for nut in NUTS)
            raise ValueError(f"Missing required nut keypoint channels ({missing}).")
        target, channel, _ = max(candidates, key=lambda item: item[2])
        centre_uv, score = _require(keypoints, channel, min_score)
        pinch = centre_uv
        axis = [
            [centre_uv[0] - SYMMETRIC_AXIS_HALF_SPAN_PX, centre_uv[1]],
            [centre_uv[0] + SYMMETRIC_AXIS_HALF_SPAN_PX, centre_uv[1]],
        ]
        rationale = f"Selected {target} (centre score {score:.2f})."
    else:
        target = _select_bolt(keypoints, text, min_score)
        head_uv, head_score = _require(keypoints, f"{target}.head", min_score)
        tip_uv, tip_score = _require(keypoints, f"{target}.tip", min_score)
        axis = [head_uv, tip_uv]
        extra = {"head": _round_uv(head_uv), "tip": _round_uv(tip_uv)}
        # Head keypoint is at the head's centre, so 0.45 from tip to head lands mid-shank.
        pinch = [
            tip_uv[0] + SHANK_PINCH_FRACTION * (head_uv[0] - tip_uv[0]),
            tip_uv[1] + SHANK_PINCH_FRACTION * (head_uv[1] - tip_uv[1]),
        ]
        rationale = f"Selected {target} (head score {head_score:.2f}, tip score {tip_score:.2f})."

    return {
        "model": MODEL_NAME,
        "pinch": _round_uv(pinch),
        "axis": [_round_uv(axis[0]), _round_uv(axis[1])],
        "bore_far": _round_uv(bore_far_uv),
        "bore_near": _round_uv(bore_near_uv),
        "part": target,
        **extra,
        "rationale": rationale,
    }


def main() -> None:
    """CLI entry point: run offline keypoint inference on one frame and save decision.json."""
    parser = argparse.ArgumentParser(
        description="Choose grasp and fixture pixels offline using the local keypoint model."
    )
    parser.add_argument("--weights", required=True, help="Path to safetensors model weights.")
    parser.add_argument("--frame", required=True, help="Path to a 640x360 RGB camera frame.")
    parser.add_argument("--instruction", required=True, help="Task instruction text.")
    parser.add_argument("--out", required=True, help="Output path for decision.json.")
    parser.add_argument("--device", default="cpu", help="Torch device for inference.")
    parser.add_argument(
        "--min-score",
        type=float,
        default=0.3,
        help="Minimum keypoint confidence required.",
    )
    args = parser.parse_args()

    net = load(args.weights, device=args.device)
    keypoints = predict(net, Path(args.frame).read_bytes())
    result = decision(keypoints, args.instruction, min_score=args.min_score)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["rationale"])


if __name__ == "__main__":
    main()
