"""Offline RGB perception for Reality Check tabletop tasks.

Takes a 640x360 RGB image (wrist or side camera) and outputs:
  - fixture_mask: bool (360, 640) mask of the cyan fixture block
  - parts: list of PartDetection with per-part instance mask, predicted part class
    (bolt_m16x50, bolt_m24x70, bolt_m30x100, nut_m24, nut_m30, nut_m36, washer_m33, clutter),
    and resting state (lying, leaning, standing, flat, edge).

Uses only packages available in the offline judged runtime (numpy, cv2, torch, ultralytics).
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

W, H = 640, 360

PART_CLASSES: tuple[str, ...] = (
    "bolt_m16x50",
    "bolt_m24x70",
    "bolt_m30x100",
    "nut_m24",
    "nut_m30",
    "nut_m36",
    "washer_m33",
    "clutter",
)
KIT_PARTS: frozenset[str] = frozenset(PART_CLASSES[:-1])

RESTING_STATES: tuple[str, ...] = (
    "lying",
    "leaning",
    "standing",
    "flat",
    "edge",
)

# Joint (part_class, resting_state) taxonomy for single-pass YOLO-seg inference.
YOLO_CLASSES: tuple[str, ...] = (
    "fixture",                  # 0
    "bolt_m16x50__lying",       # 1
    "bolt_m16x50__leaning",     # 2
    "bolt_m16x50__standing",    # 3
    "bolt_m24x70__lying",       # 4
    "bolt_m24x70__leaning",     # 5
    "bolt_m24x70__standing",    # 6
    "bolt_m30x100__lying",      # 7
    "bolt_m30x100__leaning",    # 8
    "bolt_m30x100__standing",   # 9
    "nut_m24__flat",            # 10
    "nut_m24__edge",            # 11
    "nut_m30__flat",            # 12
    "nut_m30__edge",            # 13
    "nut_m36__flat",            # 14
    "nut_m36__edge",            # 15
    "washer_m33__flat",         # 16
    "clutter__flat",            # 17
    "clutter__edge",            # 18
)
YOLO_CLASS_TO_ID: dict[str, int] = {name: i for i, name in enumerate(YOLO_CLASSES)}

DEFAULT_WEIGHTS = Path(__file__).resolve().parent / "weights" / "rgb_seg_best.pt"


def canonical_part_class(part_id: str) -> str:
    """Map an engine part_id to one of the 8 PART_CLASSES."""
    return part_id if part_id in KIT_PARTS else "clutter"


def resting_state_from_pose(shape: str, rot: np.ndarray) -> str:
    """Ground-truth resting state from part shape and 3x3 world rotation matrix."""
    if shape == "bolt":
        ax_z = abs(float(rot[2, 0]))
        if ax_z < 0.30:
            return "lying"
        if ax_z > 0.90:
            return "standing"
        return "leaning"
    # Nut or washer: body +Z is bore axis.
    return "flat" if abs(float(rot[2, 2])) > 0.70 else "edge"


def joint_class_name(part_id: str, shape: str, rot: np.ndarray) -> str:
    cls = canonical_part_class(part_id)
    state = resting_state_from_pose(shape, rot)
    if cls == "washer_m33":
        state = "flat"
    elif cls == "clutter" and state not in ("flat", "edge"):
        state = "flat"
    return f"{cls}__{state}"


def parse_joint_class(name: str) -> tuple[str, str]:
    """Split 'bolt_m16x50__lying' -> ('bolt_m16x50', 'lying')."""
    cls, state = name.split("__", 1)
    return cls, state


@dataclass
class PartDetection:
    mask: np.ndarray            # bool (H, W)
    part_class: str             # one of PART_CLASSES
    resting_state: str          # one of RESTING_STATES
    conf: float
    bbox_xyxy: tuple[float, float, float, float]
    area_px: int


@dataclass
class PerceptionResult:
    fixture_mask: np.ndarray    # bool (H, W)
    parts: list[PartDetection] = field(default_factory=list)
    latency_ms: float = 0.0
    fixture_conf: float = 0.0

    def care_mask_for(self, target_idx: int) -> np.ndarray:
        """Return a bool (H, W) 'care' mask for real_fit.fit_part: False on fixture and other parts."""
        occluders = self.fixture_mask.copy()
        for i, p in enumerate(self.parts):
            if i != target_idx:
                occluders |= p.mask
        return ~occluders


def detect_fixture_hsv(rgb: np.ndarray) -> np.ndarray:
    """Fast cyan-HSV detector for the fixture block (bool HxW).

    The fixture is saturated cyan (OpenCV H in [80, 108], S >= 75, V >= 60).
    Keeps the largest connected component and closes small interior holes/text.
    """
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    raw = ((h >= 80) & (h <= 108) & (s >= 75) & (v >= 60)).astype(np.uint8)
    k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    k_close = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    cleaned = cv2.morphologyEx(raw, cv2.MORPH_OPEN, k_open)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, k_close)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(cleaned, connectivity=8)
    if num <= 1:
        return np.zeros(rgb.shape[:2], dtype=bool)
    areas = stats[1:, cv2.CC_STAT_AREA]
    best = 1 + int(np.argmax(areas))
    if stats[best, cv2.CC_STAT_AREA] < 200:
        return np.zeros(rgb.shape[:2], dtype=bool)
    mask = (labels == best).astype(np.uint8)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    out = np.zeros_like(mask)
    cv2.drawContours(out, contours, -1, 1, -1)
    return out.astype(bool)


class RGBPerception:
    """Offline single-frame RGB instance segmenter + part/resting-state classifier."""

    def __init__(
        self,
        weights: str | os.PathLike | None = None,
        device: str = "cpu",
        imgsz: int = 960,
        conf: float = 0.25,
        iou: float = 0.55,
        fixture_mode: str = "hsv",
        min_part_px: int = 15,
    ) -> None:
        from ultralytics import YOLO

        wpath = Path(weights) if weights is not None else DEFAULT_WEIGHTS
        if not wpath.exists():
            raise FileNotFoundError(f"RGBPerception weights not found: {wpath}")
        self.weights_path = wpath
        self.device = device
        self.imgsz = imgsz
        self.conf = conf
        self.iou = iou
        self.fixture_mode = fixture_mode
        self.min_part_px = min_part_px
        self.model = YOLO(str(wpath))
        self._names = self.model.names

    def warmup(self) -> None:
        dummy = np.zeros((H, W, 3), dtype=np.uint8)
        self.predict(dummy)

    def predict(self, rgb: np.ndarray) -> PerceptionResult:
        """Run perception on a (360, 640, 3) uint8 RGB image."""
        t0 = time.perf_counter()
        h, w = rgb.shape[:2]
        # Ultralytics expects BGR numpy arrays (matching cv2.imread convention).
        bgr = np.ascontiguousarray(rgb[..., ::-1])
        res = self.model.predict(
            bgr,
            imgsz=self.imgsz,
            conf=self.conf,
            iou=self.iou,
            retina_masks=True,
            device=self.device,
            verbose=False,
        )[0]

        learned_fixture = np.zeros((h, w), dtype=bool)
        fixture_conf = 0.0
        parts: list[PartDetection] = []

        if res.masks is not None and res.boxes is not None and len(res.boxes) > 0:
            masks_np = res.masks.data.cpu().numpy()
            cls_ids = res.boxes.cls.cpu().numpy().astype(int)
            confs = res.boxes.conf.cpu().numpy().astype(float)
            boxes = res.boxes.xyxy.cpu().numpy().astype(float)

            for m_arr, cid, c_score, box in zip(masks_np, cls_ids, confs, boxes):
                name = self._names[int(cid)]
                if m_arr.shape != (h, w):
                    m_bool = cv2.resize(m_arr, (w, h), interpolation=cv2.INTER_LINEAR) > 0.5
                else:
                    m_bool = m_arr > 0.5
                area = int(m_bool.sum())
                if name == "fixture":
                    if c_score > fixture_conf and area >= 100:
                        learned_fixture = m_bool
                        fixture_conf = c_score
                    continue
                if area < self.min_part_px or "__" not in name:
                    continue
                part_cls, state = parse_joint_class(name)
                parts.append(
                    PartDetection(
                        mask=m_bool,
                        part_class=part_cls,
                        resting_state=state,
                        conf=c_score,
                        bbox_xyxy=(float(box[0]), float(box[1]), float(box[2]), float(box[3])),
                        area_px=area,
                    )
                )

        if self.fixture_mode == "hsv":
            hsv_mask = detect_fixture_hsv(rgb)
            fixture_mask = hsv_mask if hsv_mask.any() else learned_fixture
        elif self.fixture_mode == "hybrid":
            hsv_mask = detect_fixture_hsv(rgb)
            fixture_mask = learned_fixture if fixture_conf >= 0.35 else hsv_mask
            if fixture_conf >= 0.35 and hsv_mask.any():
                # Fill any cyan pixels missed at boundary while staying near learned mask
                dil = cv2.dilate(learned_fixture.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
                fixture_mask = learned_fixture | (hsv_mask & dil)
        else:
            fixture_mask = learned_fixture if learned_fixture.any() else detect_fixture_hsv(rgb)

        # Deduplicate overlapping part detections (same physical object predicted as two classes)
        parts.sort(key=lambda p: p.conf, reverse=True)
        kept: list[PartDetection] = []
        for cand in parts:
            dup = False
            for prev in kept:
                inter = int((cand.mask & prev.mask).sum())
                union = int((cand.mask | prev.mask).sum())
                if union > 0 and inter / union > 0.60:
                    dup = True
                    break
            if not dup:
                kept.append(cand)

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return PerceptionResult(
            fixture_mask=fixture_mask,
            parts=kept,
            latency_ms=latency_ms,
            fixture_conf=fixture_conf,
        )
