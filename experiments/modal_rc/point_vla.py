"""Point-VLA visual overlay helper and pi0.7 prompt / metadata utilities.

Shared by:
- ``modal_rc/record_demos.py`` (episode quality/speed/mistake labeling)
- ``modal_rc/train_vla.py`` (training-time red/green box overlays with jitter + pi0.7 prompt dropout)
- ``modal_rc/vla_policy.py`` (runtime Point-VLA overlays + optimal-conditioning prompt)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

import numpy as np

LIVE_VIEWS: tuple[str, ...] = ("wrist", "left", "right")
GOAL_VIEWS: tuple[str, ...] = ("left", "right")

# Crisp RGB colors for Point-VLA overlays
RED_RGB: tuple[int, int, int] = (255, 0, 0)    # target part to pick / manipulate
GREEN_RGB: tuple[int, int, int] = (0, 255, 0)  # target seat / base bolt

NO_BOX: tuple[float, float, float, float] = (-1.0, -1.0, -1.0, -1.0)


@dataclass(frozen=True)
class PromptDropoutConfig:
    """Dropout & jitter probabilities for Point-VLA + pi0.7 conditioning."""

    subtask_dropout: float = 0.30
    metadata_dropout: float = 0.15
    goal_dropout: float = 0.50
    overlay_dropout: float = 0.10
    box_jitter_px: float = 4.0
    box_jitter_scale: float = 0.10
    apply_jitter: bool = True

    @classmethod
    def training(cls) -> PromptDropoutConfig:
        return cls()

    @classmethod
    def inference(cls) -> PromptDropoutConfig:
        return cls(
            subtask_dropout=0.0,
            metadata_dropout=0.0,
            goal_dropout=0.0,
            overlay_dropout=0.0,
            box_jitter_px=0.0,
            box_jitter_scale=0.0,
            apply_jitter=False,
        )


def is_valid_box(box: Sequence[float] | np.ndarray | None) -> bool:
    """Return True if ``box`` is a valid finite ``(x1, y1, x2, y2)`` bbox."""
    if box is None or len(box) != 4:
        return False
    x1, y1, x2, y2 = float(box[0]), float(box[1]), float(box[2]), float(box[3])
    if not (np.isfinite(x1) and np.isfinite(y1) and np.isfinite(x2) and np.isfinite(y2)):
        return False
    return x2 > x1 + 1.0 and y2 > y1 + 1.0 and x2 > 0.0 and y2 > 0.0


def jitter_box(
    box: Sequence[float] | np.ndarray | None,
    width: int,
    height: int,
    *,
    max_px: float = 4.0,
    max_scale: float = 0.10,
    rng: np.random.Generator | None = None,
) -> tuple[int, int, int, int] | None:
    """Apply ±``max_px`` translation jitter and ±``max_scale`` width/height scale jitter."""
    if not is_valid_box(box):
        return None
    x1, y1, x2, y2 = float(box[0]), float(box[1]), float(box[2]), float(box[3])
    cx = 0.5 * (x1 + x2)
    cy = 0.5 * (y1 + y2)
    bw = max(2.0, x2 - x1)
    bh = max(2.0, y2 - y1)

    if rng is None:
        rng = np.random.default_rng()

    if max_px > 0.0:
        cx += float(rng.uniform(-max_px, max_px))
        cy += float(rng.uniform(-max_px, max_px))
    if max_scale > 0.0:
        bw *= float(rng.uniform(1.0 - max_scale, 1.0 + max_scale))
        bh *= float(rng.uniform(1.0 - max_scale, 1.0 + max_scale))

    nx1 = int(round(max(0.0, min(float(width - 2), cx - 0.5 * bw))))
    ny1 = int(round(max(0.0, min(float(height - 2), cy - 0.5 * bh))))
    nx2 = int(round(max(float(nx1 + 1), min(float(width - 1), cx + 0.5 * bw))))
    ny2 = int(round(max(float(ny1 + 1), min(float(height - 1), cy + 0.5 * bh))))
    return (nx1, ny1, nx2, ny2)


def _clamp_box_int(
    box: Sequence[float] | np.ndarray | None,
    width: int,
    height: int,
) -> tuple[int, int, int, int] | None:
    if not is_valid_box(box):
        return None
    x1 = int(round(max(0.0, min(float(width - 2), float(box[0])))))
    y1 = int(round(max(0.0, min(float(height - 2), float(box[1])))))
    x2 = int(round(max(float(x1 + 1), min(float(width - 1), float(box[2])))))
    y2 = int(round(max(float(y1 + 1), min(float(height - 1), float(box[3])))))
    return (x1, y1, x2, y2)


def draw_point_vla_boxes(
    rgb: np.ndarray,
    red_box: Sequence[float] | np.ndarray | None = None,
    green_box: Sequence[float] | np.ndarray | None = None,
    *,
    thickness: int = 2,
    jitter: bool = False,
    jitter_px: float = 4.0,
    jitter_scale: float = 0.10,
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """Draw crisp green (target seat / base bolt) and red (target part) boxes on an RGB frame.

    Always returns a copy; never mutates ``rgb`` in place.
    """
    out = np.ascontiguousarray(rgb, dtype=np.uint8).copy()
    import cv2
    h, w = out.shape[:2]

    if jitter and rng is None:
        rng = np.random.default_rng()

    # Draw green target seat / base bolt first, red target part on top for clarity
    if is_valid_box(green_box):
        gb = (
            jitter_box(green_box, w, h, max_px=jitter_px, max_scale=jitter_scale, rng=rng)
            if jitter
            else _clamp_box_int(green_box, w, h)
        )
        if gb is not None:
            cv2.rectangle(out, (gb[0], gb[1]), (gb[2], gb[3]), GREEN_RGB, thickness, cv2.LINE_8)

    if is_valid_box(red_box):
        rb = (
            jitter_box(red_box, w, h, max_px=jitter_px, max_scale=jitter_scale, rng=rng)
            if jitter
            else _clamp_box_int(red_box, w, h)
        )
        if rb is not None:
            cv2.rectangle(out, (rb[0], rb[1]), (rb[2], rb[3]), RED_RGB, thickness, cv2.LINE_8)

    return out


def overlay_multiview_frames(
    frames: Mapping[str, np.ndarray],
    red_boxes: Mapping[str, Sequence[float] | np.ndarray | None] | None = None,
    green_boxes: Mapping[str, Sequence[float] | np.ndarray | None] | None = None,
    *,
    thickness: int = 2,
    jitter: bool = False,
    jitter_px: float = 4.0,
    jitter_scale: float = 0.10,
    drop_overlay: bool = False,
    rng: np.random.Generator | None = None,
) -> dict[str, np.ndarray]:
    """Apply Point-VLA overlays to ``wrist``, ``left``, and ``right`` RGB frames."""
    red_boxes = red_boxes or {}
    green_boxes = green_boxes or {}
    result: dict[str, np.ndarray] = {}
    for view, img in frames.items():
        if drop_overlay:
            result[view] = np.ascontiguousarray(img, dtype=np.uint8).copy()
        else:
            result[view] = draw_point_vla_boxes(
                img,
                red_box=red_boxes.get(view),
                green_box=green_boxes.get(view),
                thickness=thickness,
                jitter=jitter,
                jitter_px=jitter_px,
                jitter_scale=jitter_scale,
                rng=rng,
            )
    return result


def project_3d_box_to_2d(
    center_xyz: Sequence[float] | np.ndarray,
    half_extents: tuple[float, float, float],
    cam: Any,
    *,
    min_box_px: float = 10.0,
) -> tuple[float, float, float, float] | None:
    """Project a 3D AABB around ``center_xyz`` through ``CameraModel.project`` -> 2D bbox.

    Useful for projecting a target fixture seat (bore, hex pocket, tray) into each view
    using YOLO-estimated fixture pose.
    """
    c = np.asarray(center_xyz, dtype=np.float64).reshape(3)
    hx, hy, hz = float(half_extents[0]), float(half_extents[1]), float(half_extents[2])
    corners = np.array(
        [
            [c[0] + sx * hx, c[1] + sy * hy, c[2] + sz * hz]
            for sx in (-1.0, 1.0)
            for sy in (-1.0, 1.0)
            for sz in (-1.0, 1.0)
        ],
        dtype=np.float64,
    )
    uv, valid = cam.project(corners)
    if not np.any(valid):
        return None
    pts = uv[valid]
    x1 = float(np.min(pts[:, 0]))
    y1 = float(np.min(pts[:, 1]))
    x2 = float(np.max(pts[:, 0]))
    y2 = float(np.max(pts[:, 1]))

    w, h = float(cam.width), float(cam.height)
    # Reject if entirely outside image
    if x2 < 0.0 or y2 < 0.0 or x1 >= w or y1 >= h:
        return None

    x1 = max(0.0, min(w - 1.0, x1))
    y1 = max(0.0, min(h - 1.0, y1))
    x2 = max(0.0, min(w - 1.0, x2))
    y2 = max(0.0, min(h - 1.0, y2))

    # Enforce minimum readable box size around center if foreshortened
    if (x2 - x1) < min_box_px:
        mid = 0.5 * (x1 + x2)
        x1 = max(0.0, mid - 0.5 * min_box_px)
        x2 = min(w - 1.0, mid + 0.5 * min_box_px)
    if (y2 - y1) < min_box_px:
        mid = 0.5 * (y1 + y2)
        y1 = max(0.0, mid - 0.5 * min_box_px)
        y2 = min(h - 1.0, mid + 0.5 * min_box_px)

    if x2 <= x1 + 1.0 or y2 <= y1 + 1.0:
        return None
    return (x1, y1, x2, y2)


def compute_pi07_metadata(
    *,
    success: bool,
    quality: float | None,
    steps: int,
    had_retry: bool = False,
    goals_met: int = 0,
    fast_steps: int = 350,
    medium_steps: int = 650,
) -> dict[str, Any]:
    """Compute honest pi0.7 episode metadata (Quality 1-5, Mistake bool, Speed bin)."""
    if success:
        q = float(quality) if quality is not None else 0.5
        if q >= 0.85:
            quality_bin = 5
        elif q >= 0.65:
            quality_bin = 4
        elif q >= 0.40:
            quality_bin = 3
        elif q >= 0.20:
            quality_bin = 2
        else:
            quality_bin = 1
    else:
        quality_bin = 2 if goals_met > 0 else 1

    if steps <= fast_steps:
        speed_bin = "fast"
    elif steps <= medium_steps:
        speed_bin = "medium"
    else:
        speed_bin = "slow"

    mistake = bool(had_retry or (not success))
    return {
        "quality_bin": int(quality_bin),
        "mistake": mistake,
        "speed_bin": speed_bin,
    }


def build_pi07_prompt(
    instruction: str,
    subtask: str | None = None,
    quality_bin: int = 5,
    mistake: bool | str = False,
    speed_bin: str = "fast",
    *,
    drop_subtask: bool = False,
    drop_metadata: bool = False,
) -> str:
    """Build the pi0.7 conditioning prompt with optional subtask / metadata dropout.

    Full canonical format:
        ``Task: {instruction} Subtask: {subtask} Quality: {quality_bin}. Mistake: {mistake}. Speed: {speed_bin}``
    """
    instr = " ".join(str(instruction or "").strip().split())
    parts: list[str] = [f"Task: {instr}"]

    sub = " ".join(str(subtask or "").strip().split())
    if sub and not drop_subtask:
        parts.append(f"Subtask: {sub}")

    if not drop_metadata:
        q_clamped = max(1, min(5, int(quality_bin)))
        if isinstance(mistake, bool):
            mistake_str = "true" if mistake else "false"
        else:
            mistake_str = str(mistake).strip().lower()
            if mistake_str not in ("true", "false"):
                mistake_str = "false"
        spd = str(speed_bin or "fast").strip().lower()
        if spd not in ("fast", "medium", "slow"):
            spd = "medium"
        parts.append(f"Quality: {q_clamped}. Mistake: {mistake_str}. Speed: {spd}")

    return " ".join(parts)


def apply_point_vla_and_prompt(
    live_frames: Mapping[str, np.ndarray],
    goal_frames: Mapping[str, np.ndarray] | None,
    red_boxes: Mapping[str, Sequence[float] | np.ndarray | None] | None,
    green_boxes: Mapping[str, Sequence[float] | np.ndarray | None] | None,
    instruction: str,
    subtask: str | None,
    quality_bin: int = 5,
    mistake: bool | str = False,
    speed_bin: str = "fast",
    *,
    dropout: PromptDropoutConfig | None = None,
    rng: np.random.Generator | None = None,
    thickness: int = 2,
) -> dict[str, Any]:
    """Apply Point-VLA overlays, goal-view dropout, and pi0.7 prompt dropout in one call."""
    cfg = dropout if dropout is not None else PromptDropoutConfig.inference()
    if rng is None:
        rng = np.random.default_rng()

    drop_subtask = bool(cfg.subtask_dropout > 0.0 and rng.random() < cfg.subtask_dropout)
    drop_metadata = bool(cfg.metadata_dropout > 0.0 and rng.random() < cfg.metadata_dropout)
    drop_goal = bool(cfg.goal_dropout > 0.0 and rng.random() < cfg.goal_dropout)
    drop_overlay = bool(cfg.overlay_dropout > 0.0 and rng.random() < cfg.overlay_dropout)

    overlaid_live = overlay_multiview_frames(
        live_frames,
        red_boxes=red_boxes,
        green_boxes=green_boxes,
        thickness=thickness,
        jitter=cfg.apply_jitter,
        jitter_px=cfg.box_jitter_px,
        jitter_scale=cfg.box_jitter_scale,
        drop_overlay=drop_overlay,
        rng=rng,
    )

    out_goals: dict[str, np.ndarray] = {}
    if goal_frames is not None:
        for view in GOAL_VIEWS:
            if view in goal_frames:
                g = np.ascontiguousarray(goal_frames[view], dtype=np.uint8)
                out_goals[view] = np.zeros_like(g) if drop_goal else g.copy()

    prompt = build_pi07_prompt(
        instruction=instruction,
        subtask=subtask,
        quality_bin=quality_bin,
        mistake=mistake,
        speed_bin=speed_bin,
        drop_subtask=drop_subtask,
        drop_metadata=drop_metadata,
    )

    return {
        "live_frames": overlaid_live,
        "goal_frames": out_goals,
        "prompt": prompt,
        "dropped": {
            "subtask": drop_subtask,
            "metadata": drop_metadata,
            "goal": drop_goal,
            "overlay": drop_overlay,
        },
    }
