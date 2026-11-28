"""Unit tests for the offline perception model and chooser.

Runs entirely on CPU with no simulator and no trained weights so regressions in
coordinate transforms, heatmap decoding, network shapes, or decision logic are caught
quickly before training or evaluation.
"""

from __future__ import annotations

import io
import math
import sys
from pathlib import Path
from typing import Any

import pytest
import torch
from PIL import Image

_DIR = str(Path(__file__).resolve().parent)
if not sys.path or sys.path[0] != _DIR:
    sys.path.insert(0, _DIR)

import chooser  # noqa: E402
import model  # noqa: E402

DEFAULT_BORES: dict[str, tuple[float, float, float]] = {
    "fixture.bore_m30": (420.0, 140.0, 0.96),
    "fixture.bore_m24": (460.0, 210.0, 0.94),
}


def _make_keypoints(
    overrides: dict[str, tuple[float, float, float]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Build a full 17-channel keypoint dict defaulting to score 0.0 with chosen overrides."""
    kps: dict[str, dict[str, Any]] = {
        channel: {"uv": [0.0, 0.0], "score": 0.0} for channel in chooser.CHANNELS
    }
    if overrides:
        for channel, (u, v, score) in overrides.items():
            assert channel in kps, f"Unknown channel in test fixture: {channel}"
            kps[channel] = {"uv": [u, v], "score": score}
    return kps


class _ConstantNet(torch.nn.Module):
    """Lightweight module returning fixed logits to test chooser.predict without weights."""

    def __init__(self, logits: torch.Tensor) -> None:
        super().__init__()
        self.dummy = torch.nn.Parameter(torch.zeros(1))
        self._logits = logits

    def forward(self, frames: torch.Tensor) -> torch.Tensor:
        assert frames.shape == (1, 3, model.HEIGHT, model.WIDTH)
        return self._logits.to(frames.device) + 0.0 * self.dummy


def test_cell_to_pixel_and_pixel_to_cell_are_inverses() -> None:
    """Coordinate transforms round-trip accurately across the full 640x360 frame."""
    cells = torch.stack(
        (
            torch.linspace(0.0, 239.0, 25),
            torch.linspace(0.0, 134.0, 25),
        ),
        dim=-1,
    )
    pixels = torch.stack(
        (
            torch.linspace(0.0, float(model.WIDTH - 1), 25),
            torch.linspace(0.0, float(model.HEIGHT - 1), 25),
        ),
        dim=-1,
    )

    assert torch.allclose(model.pixel_to_cell(model.cell_to_pixel(cells)), cells, atol=1e-4)
    assert torch.allclose(model.cell_to_pixel(model.pixel_to_cell(pixels)), pixels, atol=1e-4)


def test_decode_recovers_subcell_gaussian_peaks() -> None:
    """decode() localises sub-cell Gaussian peaks accurately and suppresses empty channels."""
    height, width = 135, 240
    logits = torch.full((1, 17, height, width), -8.0, dtype=torch.float32)
    ys = torch.arange(height, dtype=torch.float32).view(height, 1)
    xs = torch.arange(width, dtype=torch.float32).view(1, width)
    sigma = 1.6

    targets = {
        2: (83.3, 47.7),
        11: (172.6, 91.2),
    }
    for channel_idx, (cx, cy) in targets.items():
        bump = 14.0 * torch.exp(-((xs - cx) ** 2 + (ys - cy) ** 2) / (2.0 * sigma**2))
        logits[0, channel_idx] += bump

    decoded_uv, decoded_scores = model.decode(logits)
    assert decoded_uv.shape == (1, 17, 2)
    assert decoded_scores.shape == (1, 17)

    for channel_idx, (cx, cy) in targets.items():
        expected_uv = model.cell_to_pixel(torch.tensor([cx, cy], dtype=torch.float32))
        error_px = float(torch.linalg.norm(decoded_uv[0, channel_idx] - expected_uv))
        assert error_px < 0.6
        assert float(decoded_scores[0, channel_idx]) > 0.9

    for channel_idx in range(17):
        if channel_idx not in targets:
            assert float(decoded_scores[0, channel_idx]) < 0.01


def test_keypoint_net_forward_shape() -> None:
    """KeypointNet maps a batch of 640x360 RGB frames to 135x240 heatmaps per channel."""
    net = model.KeypointNet(17, pretrained=False).eval()
    with torch.no_grad():
        logits = net(torch.zeros(2, 3, model.HEIGHT, model.WIDTH))
    assert logits.shape == (2, 17, 135, 240)


def test_decision_picks_bolt_m30x100_and_computes_shank_pinch() -> None:
    """General bolt instruction picks the highest-scoring bolt and pinches mid-shank."""
    kps = _make_keypoints(
        {
            **DEFAULT_BORES,
            "bolt_m30x100.head": (300.0, 180.0, 0.95),
            "bolt_m30x100.tip": (200.0, 100.0, 0.91),
            "bolt_m24x70.head": (150.0, 220.0, 0.70),
            "bolt_m24x70.tip": (110.0, 220.0, 0.68),
        }
    )

    result = chooser.decision(kps, "Place the bolt in the tray.")
    assert "bolt_m30x100" in result["rationale"]
    assert result["model"] == "keypoint model (offline)"
    assert result["axis"] == [[300.0, 180.0], [200.0, 100.0]]
    assert result["pinch"] == [245.0, 136.0]
    assert result["bore_far"] == [420.0, 140.0]
    assert result["bore_near"] == [460.0, 210.0]


def test_decision_picks_washer_m33() -> None:
    """Washer instruction selects washer_m33 with a horizontal 20 px fallback axis."""
    kps = _make_keypoints(
        {
            **DEFAULT_BORES,
            "washer_m33.centre": (250.4, 190.6, 0.88),
            "bolt_m30x100.head": (300.0, 180.0, 0.99),
            "bolt_m30x100.tip": (200.0, 100.0, 0.99),
        }
    )

    result = chooser.decision(kps, "Put the washer in the tray.")
    assert "washer_m33" in result["rationale"]
    assert result["pinch"] == [250.4, 190.6]
    assert result["axis"] == [[240.4, 190.6], [260.4, 190.6]]


def test_decision_names_the_part_and_gives_head_and_tip_only_for_bolts() -> None:
    """A washer decision names its part and carries no head or tip; a bolt decision carries both."""
    washer = chooser.decision(
        _make_keypoints({**DEFAULT_BORES, "washer_m33.centre": (300.0, 200.0, 0.9)}),
        "Put the washer in the tray.",
    )
    assert washer["part"] == "washer_m33"
    assert "head" not in washer and "tip" not in washer

    small = chooser.decision(
        _make_keypoints(
            {
                **DEFAULT_BORES,
                "bolt_m16x50.head": (200.0, 150.0, 0.8),
                "bolt_m16x50.tip": (230.0, 170.0, 0.8),
            }
        ),
        "Insert the smaller bolt into the hole.",
    )
    assert small["part"] == "bolt_m16x50"
    assert small["head"] == [200.0, 150.0] and small["tip"] == [230.0, 170.0]


def test_decision_picks_the_bolt_size_the_instruction_names() -> None:
    """With two bolts in view, the named size wins over the higher-scoring one."""
    kps = _make_keypoints(
        {
            **DEFAULT_BORES,
            "bolt_m16x50.head": (200.0, 150.0, 0.99),
            "bolt_m16x50.tip": (230.0, 170.0, 0.99),
            "bolt_m24x70.head": (300.0, 250.0, 0.60),
            "bolt_m24x70.tip": (340.0, 270.0, 0.60),
        }
    )
    assert chooser.decision(kps, "Place the bolt m24x70 in the tray.")["part"] == "bolt_m24x70"
    assert chooser.decision(kps, "Put the M24 bolt in the tray.")["part"] == "bolt_m24x70"
    assert chooser.decision(kps, "Put the bolt in the tray.")["part"] == "bolt_m16x50"


def test_decision_picks_smaller_bolt_over_higher_scoring_bolt() -> None:
    """Instruction mentioning a smaller bolt selects bolt_m16x50 even if m24x70 scores higher."""
    kps = _make_keypoints(
        {
            **DEFAULT_BORES,
            "bolt_m16x50.head": (180.0, 260.0, 0.75),
            "bolt_m16x50.tip": (140.0, 240.0, 0.72),
            "bolt_m24x70.head": (340.0, 180.0, 0.97),
            "bolt_m24x70.tip": (270.0, 150.0, 0.96),
        }
    )

    result = chooser.decision(kps, "Insert the smaller bolt into the hole.")
    assert "bolt_m16x50" in result["rationale"]
    assert result["axis"] == [[180.0, 260.0], [140.0, 240.0]]
    assert result["pinch"] == [158.0, 249.0]


def test_decision_picks_highest_scoring_nut() -> None:
    """Nut-only instruction selects the highest-scoring nut channel."""
    kps = _make_keypoints(
        {
            **DEFAULT_BORES,
            "nut_m24.centre": (210.0, 220.0, 0.65),
            "nut_m36.centre": (310.5, 250.2, 0.92),
        }
    )

    result = chooser.decision(kps, "Place the nut into the hex pocket.")
    assert "nut_m36" in result["rationale"]
    assert result["pinch"] == [310.5, 250.2]
    assert result["axis"] == [[300.5, 250.2], [320.5, 250.2]]


def test_decision_raises_when_target_below_min_score() -> None:
    """Low-confidence target keypoints raise ValueError naming the failing channel."""
    washer_low = _make_keypoints({**DEFAULT_BORES, "washer_m33.centre": (200.0, 200.0, 0.20)})
    with pytest.raises(ValueError, match="washer_m33.centre"):
        chooser.decision(washer_low, "Put the washer in the tray.", min_score=0.3)

    small_bolt_low = _make_keypoints(
        {
            **DEFAULT_BORES,
            "bolt_m16x50.head": (180.0, 260.0, 0.90),
            "bolt_m16x50.tip": (140.0, 240.0, 0.15),
        }
    )
    with pytest.raises(ValueError, match="bolt_m16x50.tip"):
        chooser.decision(small_bolt_low, "Place the smaller bolt.", min_score=0.3)

    general_bolt_low = _make_keypoints(
        {
            **DEFAULT_BORES,
            "bolt_m30x100.head": (300.0, 180.0, 0.90),
            "bolt_m30x100.tip": (200.0, 100.0, 0.10),
        }
    )
    with pytest.raises(ValueError, match="bolt_m30x100.tip"):
        chooser.decision(general_bolt_low, "Place the bolt in the tray.", min_score=0.3)


def test_decision_raises_when_bore_missing() -> None:
    """Missing or low-scoring fixture bore raises ValueError naming the bore channel."""
    no_far_bore = _make_keypoints(
        {
            "fixture.bore_m24": (460.0, 210.0, 0.94),
            "bolt_m30x100.head": (300.0, 180.0, 0.95),
            "bolt_m30x100.tip": (200.0, 100.0, 0.91),
        }
    )
    with pytest.raises(ValueError, match="fixture.bore_m30"):
        chooser.decision(no_far_bore, "Place the bolt in the tray.")

    no_near_bore = _make_keypoints(
        {
            "fixture.bore_m30": (420.0, 140.0, 0.96),
            "bolt_m30x100.head": (300.0, 180.0, 0.95),
            "bolt_m30x100.tip": (200.0, 100.0, 0.91),
        }
    )
    del no_near_bore["fixture.bore_m24"]
    with pytest.raises(ValueError, match="fixture.bore_m24"):
        chooser.decision(no_near_bore, "Place the bolt in the tray.")


def test_bolt_decision_matches_pixel_pick_contract() -> None:
    """Bolt decision exposes the exact pixel_pick keys, in-frame pixels, and valid axis."""
    kps = _make_keypoints(
        {
            **DEFAULT_BORES,
            "bolt_m30x100.head": (320.24, 175.67, 0.93),
            "bolt_m30x100.tip": (240.81, 130.12, 0.89),
        }
    )

    result = chooser.decision(kps, "Place the bolt in the tray.")
    assert set(result.keys()) == {
        "model",
        "pinch",
        "axis",
        "bore_far",
        "bore_near",
        "part",
        "head",
        "tip",
        "rationale",
    }
    # The executor rebuilds the bolt's 3D pose from the head and tip pixels and the named part's drawing.
    assert result["part"] == "bolt_m30x100"
    assert result["head"] == [320.2, 175.7]
    assert result["tip"] == [240.8, 130.1]
    assert result["axis"] == [result["head"], result["tip"]]

    points = [result["pinch"], result["bore_far"], result["bore_near"], *result["axis"]]
    assert len(result["axis"]) == 2
    for u, v in points:
        assert 0.0 <= u < model.WIDTH
        assert 0.0 <= v < model.HEIGHT

    p0, p1 = result["axis"]
    assert math.hypot(p0[0] - p1[0], p0[1] - p1[1]) >= 5.0


def test_predict_accepts_pil_and_jpeg_and_rejects_bad_size() -> None:
    """predict() decodes 640x360 PIL images and JPEG bytes and rejects wrong dimensions."""
    logits = torch.full((1, len(chooser.CHANNELS), 135, 240), -6.0, dtype=torch.float32)
    net = _ConstantNet(logits).eval()

    img = Image.new("RGB", (model.WIDTH, model.HEIGHT), color=(128, 128, 128))
    out_pil = chooser.predict(net, img)
    assert tuple(out_pil.keys()) == chooser.CHANNELS

    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    out_jpg = chooser.predict(net, buf.getvalue())
    assert tuple(out_jpg.keys()) == chooser.CHANNELS

    bad_img = Image.new("RGB", (320, 180))
    with pytest.raises(ValueError, match="640x360"):
        chooser.predict(net, bad_img)
