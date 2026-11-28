"""Camera-only GR00T N1.7-3B policy fine-tuned on tikadevin's expert demonstrations (natalie's side).

Every EXEC steps the model sees the three cameras, the measured joints + gripper and the instruction, and
returns 16 targets (joints relative to the measured state, absolute gripper). Each step plays the next
target as a joint_delta against the commanded target the engine is tracking (HOME + every delta sent),
through policy-v1's safety filter (0.45 m/s flange lead cap, J1/J3 margins, safety-box check), so a
model mistake cannot trigger the judged protective stop.

Weights: RC_WEIGHTS_DIR (judged: /weights)/groot_v1/ holding GR00T-N1.7-3B/ (NVIDIA Open Model License),
cosmos_proc/ (the backbone's processor files), finetune.safetensors and groot_v1.json. For Modal
evaluation RC_GROOT_CKPT / RC_GROOT_BASE point at a checkpoint and base folder on the volume instead.
Built on NVIDIA Cosmos. Licensed by NVIDIA Corporation under the NVIDIA Open Model License.
"""
from __future__ import annotations

import base64
import io
import os
import time
from pathlib import Path
from typing import Any

import numpy as np

try:
    from rc_sdk.policy import Policy
except ImportError:  # local tools without rc_sdk on the path
    Policy = object

EXEC = int(os.environ.get("RC_GROOT_EXEC", "8"))   # targets played per model call (of the 16 predicted)


def _weights() -> tuple[Path, Path]:
    root = Path(os.environ.get("RC_WEIGHTS_DIR") or "/weights") / "groot_v1"
    ckpt = Path(os.environ.get("RC_GROOT_CKPT") or root)
    base = Path(os.environ.get("RC_GROOT_BASE") or root)
    return ckpt, base


def _decode(b64: str) -> np.ndarray:
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB"))


class _Episode:
    def __init__(self, q0: np.ndarray):
        self.q_cmd = np.asarray(q0, float).copy()
        self.plan: np.ndarray | None = None
        self.i = 0
        self.cache: dict[int, dict] = {}
        self.phase = "run"
        self.notes: list[str] = []
        self.calls = 0


class GrootPolicyV1(Policy):
    """manifest entry_point: "policy.groot_v1.policy:GrootPolicyV1"."""

    def load(self) -> None:
        t = time.time()
        scratch = Path("/scratch") if Path("/scratch").is_dir() else Path(os.environ.get("TMPDIR", "/tmp"))
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        os.environ.setdefault("HF_HOME", str(scratch / "hf"))
        import torch

        from policy.rc_v1.kinematics import Kinematics
        from policy.rc_v1.strategy import Mover

        from .model import VIEWS, frame_tensor, load_finetuned
        self._torch, self._views, self._frame = torch, VIEWS, frame_tensor
        ckpt, base = _weights()
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model, self.pre, self.post, self.meta = load_finetuned(ckpt, base, self.device)
        self.kin = Kinematics()
        self.safety = Mover(self.kin)
        self.episodes: dict[str, _Episode] = {}
        dummy = {f"observation.images.{v}": torch.zeros(3, 180, 320) for v in VIEWS}
        dummy["observation.state"] = torch.zeros(7)
        dummy["task"] = "Put the bolt in the tray."
        self._predict(dummy)
        print(f"[groot_v1] loaded in {time.time() - t:.1f}s from {ckpt} (step {self.meta.get('step')})", flush=True)

    def _predict(self, sample: dict) -> np.ndarray:
        torch = self._torch
        with torch.inference_mode():
            batch = self.pre(sample)
            chunk = self.model.predict_action_chunk(batch)
            out = self.post(chunk)
        a = out.detach().float().cpu().numpy() if hasattr(out, "detach") else np.asarray(out, np.float32)
        return a.reshape(-1, a.shape[-1])[:, :7]

    def act(self, obs: dict[str, Any]) -> dict[str, Any]:
        ep_id, step = str(obs.get("episode_id")), int(obs.get("step", 0))
        prop = obs["proprio"]
        q = np.asarray(prop["joint_pos"], float)
        st = self.episodes.get(ep_id)
        if st is None:
            st = self.episodes[ep_id] = _Episode(q)
            if len(self.episodes) > 8:
                self.episodes.pop(next(iter(self.episodes)))
        if step in st.cache:
            return st.cache[step]
        try:
            if st.plan is None or st.i >= min(EXEC, len(st.plan)):
                sample = {f"observation.images.{v}": self._frame(_decode(obs["images"][v])) for v in self._views}
                sample["observation.state"] = self._torch.tensor(list(q) + [float(prop["gripper"])],
                                                                 dtype=self._torch.float32)
                sample["task"] = obs.get("instruction") or ""
                rel = self._predict(sample)
                plan = rel.copy()
                plan[:, :6] += q                       # joints were predicted relative to this state
                st.plan, st.i = plan, 0
                st.calls += 1
            target = st.plan[st.i]
            st.i += 1
            dq = self.safety._safe(q, target[:6] - st.q_cmd, st.q_cmd)
            g = float(np.clip(target[6], 0.0, 1.0))
        except Exception as exc:  # never crash the episode: hold still and log why
            st.notes.append(f"step {step}: {type(exc).__name__}: {exc}")
            print(f"[groot_v1] {st.notes[-1]}", flush=True)
            dq, g = np.zeros(6), 1.0
        st.q_cmd = st.q_cmd + np.clip(dq, -0.05, 0.05)
        action = {"type": "joint_delta", "values": [round(float(v), 6) for v in dq], "gripper": g}
        st.cache[step] = action
        if len(st.cache) > 64:
            st.cache.pop(min(st.cache))
        return action
