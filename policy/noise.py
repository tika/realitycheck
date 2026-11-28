"""Offline visuomotor readout trained by forward output perturbations."""

import base64
import io
import os
from pathlib import Path

import numpy as np
from PIL import Image
from rc_sdk.contract import MAX_JOINT_DELTA
from rc_sdk.policy import Policy
from safetensors.numpy import load_file


GRID = (4, 3)
WIDTH = 36 + 6 + 6 + 1 + 1 + 1


def features(rgb_cells, joints, opening, step, fixture):
    joints = np.asarray(joints)
    return np.concatenate(
        (
            np.asarray(rgb_cells).reshape(-1) / 255,
            np.sin(joints),
            np.cos(joints),
            [opening, min(step / 250, 1), float(fixture)],
        )
    ).astype(np.float32)


class NoisePolicy(Policy):
    def load(self, directory=None):
        path = Path(directory or os.environ.get("RC_WEIGHTS_DIR", "/weights")) / "noise.safetensors"
        tensors = load_file(path)
        self.mean, self.scale = tensors["mean"], tensors["scale"]
        self.weight, self.bias = tensors["weight"], tensors["bias"]
        if (
            self.weight.shape != (7, WIDTH)
            or self.bias.shape != (7,)
            or self.mean.shape != (WIDTH,)
            or self.scale.shape != (WIDTH,)
            or np.any(self.scale <= 0)
            or not all(np.isfinite(t).all() for t in tensors.values())
        ):
            raise ValueError("Invalid Noise visuomotor checkpoint")

    def act(self, obs):
        with Image.open(io.BytesIO(base64.b64decode(obs["images"]["wrist"]))) as image:
            cells = image.convert("RGB").resize(GRID, Image.Resampling.BOX)
        state = obs["proprio"]
        x = features(
            cells,
            state["joint_pos"],
            state["gripper"],
            obs["step"],
            obs["task_id"] == "bolt_and_nut_to_fixture",
        )
        y = self.weight @ np.clip((x - self.mean) / self.scale, -5, 5) + self.bias
        # Clamp in float64 so the serialized boundary is exactly 0.05 radians.
        delta = (y[:6] * MAX_JOINT_DELTA).astype(np.float64)
        return {
            "type": "joint_delta",
            "values": np.clip(delta, -MAX_JOINT_DELTA, MAX_JOINT_DELTA).tolist(),
            "gripper": float(np.clip(y[6], 0, 1)),
        }
