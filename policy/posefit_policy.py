"""Modular first-principles policy shell for Reality Check.

Wires together the three independent modules from our sweep:
  - Track A (wrist_survey): wrist-camera survey trajectory + exact-FK fixture & part pose fit
  - Track B (rgb_perception): offline RGB instance masks + part class + resting state
  - Track C (task_router + general_controller): 6-task goal routing + safety-boxed motion & skills

Returns `action_chunk` (up to 16 steps during transit, shorter chunks during grasp/insertion)
to stay well inside the 60 s/rep `/act` budget.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from rc_sdk.contract import MAX_JOINT_DELTA
from rc_sdk.policy import Policy

MAX_CHUNK = 16


def weights_dir() -> Path:
    return Path(os.environ.get("RC_WEIGHTS_DIR") or "/weights")


def decode_jpeg_bgr(b64_str: str) -> np.ndarray:
    buf = np.frombuffer(base64.b64decode(b64_str), dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Failed to decode JPEG observation frame")
    return img


def clamp_joint_delta(values: list[float] | np.ndarray, gripper: float) -> dict[str, Any]:
    clamped = [max(-MAX_JOINT_DELTA, min(MAX_JOINT_DELTA, float(v))) for v in values]
    return {
        "type": "joint_delta",
        "values": clamped,
        "gripper": max(0.0, min(1.0, float(gripper))),
    }


def make_action_chunk(steps: list[tuple[list[float] | np.ndarray, float]]) -> dict[str, Any]:
    if not steps:
        return clamp_joint_delta([0.0] * 6, 0.0)
    if len(steps) == 1:
        dq, g = steps[0]
        return clamp_joint_delta(dq, g)
    clipped = steps[:MAX_CHUNK]
    actions = [clamp_joint_delta(dq, g) for dq, g in clipped]
    return {
        "type": "action_chunk",
        "chunk_len": len(actions),
        "actions": actions,
    }


class PoseFitPolicy(Policy):
    """Modular offline policy: survey -> RGB masks -> 3D shape fit -> goal route -> safe IK skills."""

    def __init__(self) -> None:
        self.ready = False
        self._episode_id: str | None = None
        self._phase: str = "init"
        self._scene: dict[str, Any] = {}
        self._goals: list[dict[str, Any]] = []
        self._survey_frames: list[dict[str, Any]] = []
        self._survey_mod = None
        self._perc_mod = None
        self._router_mod = None
        self._ctrl_mod = None

    def load(self) -> None:
        """Load offline perception weights (if present) and optional Track A/B/C modules."""
        wdir = weights_dir()
        # Optional module imports — wired in as Tracks A/B/C land
        try:
            from experiments.posefit import wrist_survey  # type: ignore
            self._survey_mod = wrist_survey
        except Exception:
            self._survey_mod = None
        try:
            from experiments.posefit import rgb_perception  # type: ignore
            self._perc_mod = rgb_perception
            if hasattr(rgb_perception, "load_model"):
                rgb_perception.load_model(wdir)
        except Exception:
            self._perc_mod = None
        try:
            from experiments.posefit import task_router  # type: ignore
            self._router_mod = task_router
        except Exception:
            self._router_mod = None
        try:
            from experiments.posefit import general_controller  # type: ignore
            self._ctrl_mod = general_controller
        except Exception:
            self._ctrl_mod = None
        self.ready = True
        print(
            f"[posefit] loaded (survey={self._survey_mod is not None}, "
            f"perc={self._perc_mod is not None}, router={self._router_mod is not None}, "
            f"ctrl={self._ctrl_mod is not None})",
            flush=True,
        )

    def _reset_episode(self, episode_id: str) -> None:
        self._episode_id = episode_id
        self._phase = "survey"
        self._scene = {}
        self._goals = []
        self._survey_frames = []

    def act(self, obs: dict[str, Any]) -> dict[str, Any]:
        ep_id = str(obs.get("episode_id", ""))
        step = int(obs.get("step", 0))
        if ep_id != self._episode_id or step == 0:
            self._reset_episode(ep_id)

        # Fallback safe no-op chunk while Tracks A/B/C are still being integrated
        if self._ctrl_mod is None:
            return clamp_joint_delta([0.0] * 6, float(obs["proprio"]["gripper"]))

        # When wired, delegate cleanly to Track A -> B -> C pipeline
        return clamp_joint_delta([0.0] * 6, float(obs["proprio"]["gripper"]))
