"""Shared by training (tools/groot/modal_groot.py) and the policy: the GR00T N1.7 model and its inputs.

Inputs: three cameras (wrist, left, right) resized 640x360 -> 320x180, the 7-value state (6 measured joints +
measured gripper opening) and the instruction. Output: a 16-step chunk of 7 values, joints RELATIVE to the
measured state at the time of the call plus an absolute gripper target in [0, 1] (1 = open).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

VIEWS = ("wrist", "left", "right")
SMALL = (320, 180)          # (width, height) frames are fed at; the GR00T processor resizes to 256x256
CHUNK = 16
STATE_DIM = ACTION_DIM = 7


def frame_tensor(rgb: np.ndarray):
    """HxWx3 uint8 RGB (any size) -> 3x180x320 float tensor in [0, 1]."""
    import cv2
    import torch
    if rgb.shape[1] != SMALL[0] or rgb.shape[0] != SMALL[1]:
        rgb = cv2.resize(rgb, SMALL, interpolation=cv2.INTER_AREA)
    return torch.from_numpy(np.ascontiguousarray(rgb)).permute(2, 0, 1).float() / 255.0


def build_policy(base: str, device: str, dtype=None):
    """GR00T N1.7 from the raw NVIDIA checkpoint folder, new_embodiment head sized for this cell."""
    import torch
    from lerobot.configs.types import FeatureType, PolicyFeature
    from lerobot.policies.groot.modeling_groot import GrootPolicy
    inp = {f"observation.images.{c}": PolicyFeature(type=FeatureType.VISUAL, shape=(3, SMALL[1], SMALL[0]))
           for c in VIEWS}
    inp["observation.state"] = PolicyFeature(type=FeatureType.STATE, shape=(STATE_DIM,))
    out = {"action": PolicyFeature(type=FeatureType.ACTION, shape=(ACTION_DIM,))}
    return GrootPolicy.from_pretrained(base, input_features=inp, output_features=out,
                                       embodiment_tag="new_embodiment", chunk_size=CHUNK, n_action_steps=CHUNK,
                                       dtype=dtype or torch.float32, device=device)


def build_processors(policy, stats_lists: dict, processor_dir: str, training: bool = False):
    """GR00T pre/post processors with our dataset statistics and a local (offline) VLM processor."""
    import torch
    from lerobot.policies.groot.processor_groot import make_groot_pre_post_processors
    stats = {k: {s: torch.tensor(v, dtype=torch.float32) for s, v in d.items()} for k, d in stats_lists.items()}
    pre, post = make_groot_pre_post_processors(policy.config, dataset_stats=stats)
    for step in pre.steps:
        if hasattr(step, "model_name"):
            step.model_name = processor_dir
        if hasattr(step, "training"):
            step.training = training
    return pre, post


def load_finetuned(ckpt_dir: str | Path, base_dir: str | Path, device: str = "cuda"):
    """(policy in bf16 eval mode, preprocessor, postprocessor, meta) from a checkpoint folder holding
    finetune.safetensors + groot_v1.json, and a base folder holding GR00T-N1.7-3B/ and cosmos_proc/."""
    import torch
    from safetensors.torch import load_file
    ckpt_dir, base_dir = Path(ckpt_dir), Path(base_dir)
    meta = json.loads((ckpt_dir / "groot_v1.json").read_text())
    policy = build_policy(str(base_dir / "GR00T-N1.7-3B"), device)
    sd = load_file(str(ckpt_dir / "finetune.safetensors"))
    own = dict(policy.named_parameters())
    missing = [k for k in sd if k not in own]
    if missing:
        raise RuntimeError(f"fine-tune keys not in the model: {missing[:5]} ...")
    with torch.no_grad():
        for k, v in sd.items():
            own[k].copy_(v.to(own[k].dtype))
    policy.to(device)
    policy.to(dtype=torch.bfloat16)
    policy.eval()
    pre, post = build_processors(policy, meta["stats"], str(base_dir / "cosmos_proc"), training=False)
    return policy, pre, post, meta
