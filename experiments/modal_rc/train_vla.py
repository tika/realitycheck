"""Modal H100 fine-tuning pipeline for Point-VLA + pi0.7 (pi0.5_base & SmolVLA fallback).

Runs inside the exact judged container image
(``ghcr.io/lucasucal/rc-policy@sha256:2f1c2229eb45fd94bba7bdaf0bee623246d96f2664f24396ff41adc872842f99``
with ``lerobot 0.7.0`` + ``transformers 5.22.2`` + ``torch 2.14.1``).

Features:
- Configurable ``--gpu H100:1`` or ``--gpu H100:8`` (automatic DDP via ``torch.multiprocessing``).
- ``--backbone pi05`` (``lerobot/pi05_base``) or ``--backbone smolvla`` (``lerobot/smolvla_base``, Apache-2.0).
- ``bf16`` training, ``attn_implementation="sdpa"``, ``chunk_size=50``.
- 3 live views (``wrist``, ``left``, ``right`` with Point-VLA red/green overlays + ±4px/±10% jitter)
  + 2 goal views (``goal_left``, ``goal_right`` with 50% dropout).
- pi0.7 prompt dropout: subtask 30%, metadata 15%, goal views 50%, overlays 10%.
- Co-training 15% of every batch on the 93 real episodes (``w3joe/reality-check-dataset``, v3.0),
  auto-split into subtasks at gripper open/close transitions and labeled Quality 5.
- Saves policy, pre/post-processors, local PaliGemma/VLM tokenizer, and metadata to
  ``/workspace/models/pi05_rc/``.
"""
from __future__ import annotations

import json
import math
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import modal
import numpy as np

from modal_rc.common import HF_SECRET, ROOT, WORKSPACE_DIR, app, volume
from modal_rc.point_vla import (
    GOAL_VIEWS,
    LIVE_VIEWS,
    PromptDropoutConfig,
    apply_point_vla_and_prompt,
)

JUDGED_IMAGE_REF = (
    "ghcr.io/lucasucal/rc-policy@sha256:"
    "2f1c2229eb45fd94bba7bdaf0bee623246d96f2664f24396ff41adc872842f99"
)

# Exact judged image with root user & empty entrypoint so Modal can run Python functions directly
vla_image = (
    modal.Image.from_registry(JUDGED_IMAGE_REF)
    .dockerfile_commands("USER root")
    .entrypoint([])
    .env(
        {
            "HF_HUB_OFFLINE": "0",
            "TRANSFORMERS_OFFLINE": "0",
            "HF_HOME": f"{WORKSPACE_DIR}/hf-cache",
            "TMPDIR": "/tmp",
            "PYTHONPATH": "/opt/rc:/root",
            "PYTHONUNBUFFERED": "1",
            "TOKENIZERS_PARALLELISM": "false",
        }
    )
    .add_local_dir(str(ROOT / "modal_rc"), remote_path="/opt/rc/modal_rc")
    .add_local_dir(str(ROOT / "starter" / "rc_sdk" / "rc_sdk"), remote_path="/opt/rc/rc_sdk")
)

DEFAULT_DEMO_DIR = f"{WORKSPACE_DIR}/demos/pi07_v1"
DEFAULT_OUT_DIR = f"{WORKSPACE_DIR}/models/pi05_rc"
AUG_DEMOS_DIR = "/aug_demos"
aug_volume = modal.Volume.from_name("realitycheck-demo-image-aug", create_if_missing=False)
REAL_DATASET_REPO = "w3joe/reality-check-dataset"
REAL_DATASET_REV = "v3.0"

VLA_IMAGE_KEYS: tuple[str, ...] = (
    "observation.images.wrist",
    "observation.images.left",
    "observation.images.right",
    "observation.images.goal_left",
    "observation.images.goal_right",
)

BACKBONE_MODELS: dict[str, str] = {
    "pi05": "lerobot/pi05_base",
    "smolvla": "lerobot/smolvla_base",
}

BACKBONE_TOKENIZERS: dict[str, str] = {
    "pi05": "google/paligemma-3b-pt-224",
    "smolvla": "HuggingFaceTB/SmolVLM2-500M-Video-Instruct",
}


@dataclass
class TrainConfig:
    backbone: str = "pi05"
    demo_dir: str = DEFAULT_DEMO_DIR
    out_dir: str = DEFAULT_OUT_DIR
    chunk_size: int = 50
    n_action_steps: int = 16
    batch_size: int = 16  # per-GPU batch size
    grad_accum: int = 1
    max_steps: int = 8000
    lr: float = 2.5e-5
    weight_decay: float = 1e-2
    warmup_steps: int = 400
    real_ratio: float = 0.15
    num_workers: int = 4
    save_every: int = 2000
    log_every: int = 10
    seed: int = 42
    max_grad_norm: float = 1.0
    subtask_dropout: float = 0.30
    metadata_dropout: float = 0.15
    goal_dropout: float = 0.50
    overlay_dropout: float = 0.10
    # "relative": joint targets are predicted as offsets from the current joint state
    action_mode: str = "absolute"


# ---------------------------------------------------------------------------
# Video & Parquet Loading Helpers
# ---------------------------------------------------------------------------


def _decode_mp4_frames(video_path: Path) -> list[np.ndarray]:
    import av

    frames: list[np.ndarray] = []
    container = av.open(str(video_path))
    try:
        for frame in container.decode(video=0):
            frames.append(frame.to_ndarray(format="rgb24"))
    finally:
        container.close()
    return frames


def _read_rgb_jpg(path: Path) -> np.ndarray:
    import cv2

    bgr = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if bgr is None:
        return np.zeros((360, 640, 3), dtype=np.uint8)
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def _hwc_u8_to_chw_f32(img: np.ndarray) -> np.ndarray:
    arr = np.asarray(img, dtype=np.float32) / 255.0
    return np.ascontiguousarray(arr.transpose(2, 0, 1))


def _segment_real_subtasks(gripper_seq: np.ndarray) -> list[str]:
    """Split a real episode into pick / place / retract subtasks at gripper open/close edges."""
    n = len(gripper_seq)
    if n == 0:
        return []
    subtasks: list[str] = []
    closed = False
    cycle = 0
    dwell = 0
    for i in range(n):
        g = float(gripper_seq[i])
        if not closed and g < 0.45:
            dwell += 1
            if dwell >= 4:
                closed = True
                dwell = 0
        elif closed and g > 0.65:
            dwell += 1
            if dwell >= 4:
                closed = False
                cycle += 1
                dwell = 0
        else:
            dwell = 0

        if closed:
            subtasks.append("place the part in its seat" if cycle == 0 else "place the next part in its seat")
        elif cycle == 0:
            subtasks.append("pick up the target part")
        else:
            subtasks.append("release and retract")
    return subtasks


# ---------------------------------------------------------------------------
# PyTorch Datasets (Sim Shards + Real Co-Training)
# ---------------------------------------------------------------------------


def _build_datasets(cfg: TrainConfig):
    """Build SimDemoDataset + RealCotrainDataset + combined state/action stats."""
    import pyarrow.parquet as pq
    import torch
    from torch.utils.data import Dataset

    dropout_cfg = PromptDropoutConfig(
        subtask_dropout=cfg.subtask_dropout,
        metadata_dropout=cfg.metadata_dropout,
        goal_dropout=cfg.goal_dropout,
        overlay_dropout=cfg.overlay_dropout,
        box_jitter_px=4.0,
        box_jitter_scale=0.10,
        apply_jitter=True,
    )

    class SimDemoDataset(Dataset):
        """Loads recorded pi0.7 parquet + MP4 shards with on-the-fly Point-VLA overlays & dropout."""

        def __init__(self, demo_root: Path, chunk_size: int) -> None:
            self.root = demo_root
            self.chunk_size = chunk_size
            manifest_path = demo_root / "manifest.json"
            if not manifest_path.is_file():
                raise FileNotFoundError(
                    f"Demo manifest not found at {manifest_path}. Run modal_rc/record_demos.py first."
                )
            manifest = json.loads(manifest_path.read_text())
            self.episodes: list[dict[str, Any]] = manifest.get("episodes", [])
            if not self.episodes:
                raise RuntimeError(f"Manifest {manifest_path} has 0 episodes.")

            self.tables: list[dict[str, Any]] = []
            self.index: list[tuple[int, int]] = []
            self.ep_ranges: list[tuple[int, int]] = []
            for ep_i, ep in enumerate(self.episodes):
                pq_path = demo_root / ep["parquet_path"]
                tbl = pq.read_table(str(pq_path)).to_pydict()
                n_frames = len(tbl["frame_index"])
                self.tables.append(tbl)
                start_i = len(self.index)
                for f_i in range(n_frames):
                    self.index.append((ep_i, f_i))
                if n_frames > 0:
                    self.ep_ranges.append((start_i, len(self.index)))

            # Simple per-worker LRU cache of decoded episode videos (keeps memory bounded)
            self._vid_cache: dict[int, dict[str, list[np.ndarray]]] = {}
            self._goal_cache: dict[int, dict[str, np.ndarray]] = {}
            self._cache_order: list[int] = []
            self._max_cached_eps = 16

        def _get_episode_media(self, ep_i: int) -> tuple[dict[str, list[np.ndarray]], dict[str, np.ndarray]]:
            if ep_i not in self._vid_cache:
                ep = self.episodes[ep_i]
                vids = {
                    v: _decode_mp4_frames(self.root / ep["video_paths"][v])
                    for v in LIVE_VIEWS
                }
                goals = {
                    v: _read_rgb_jpg(self.root / ep["goal_paths"][v])
                    for v in GOAL_VIEWS
                }
                self._vid_cache[ep_i] = vids
                self._goal_cache[ep_i] = goals
                self._cache_order.append(ep_i)
                while len(self._cache_order) > self._max_cached_eps:
                    evict = self._cache_order.pop(0)
                    self._vid_cache.pop(evict, None)
                    self._goal_cache.pop(evict, None)
            return self._vid_cache[ep_i], self._goal_cache[ep_i]

        def __len__(self) -> int:
            return len(self.index)

        def __getitem__(self, idx: int) -> dict[str, Any]:
            ep_i, f_i = self.index[idx]
            tbl = self.tables[ep_i]
            n_frames = len(tbl["frame_index"])
            vids, goals = self._get_episode_media(ep_i)

            live_rgb = {
                v: vids[v][min(f_i, len(vids[v]) - 1)]
                for v in LIVE_VIEWS
            }
            red_boxes = {
                "wrist": tbl["red_box_wrist"][f_i],
                "left": tbl["red_box_left"][f_i],
                "right": tbl["red_box_right"][f_i],
            }
            green_boxes = {
                "wrist": tbl["green_box_wrist"][f_i],
                "left": tbl["green_box_left"][f_i],
                "right": tbl["green_box_right"][f_i],
            }

            rng = np.random.default_rng()
            aug = apply_point_vla_and_prompt(
                live_frames=live_rgb,
                goal_frames=goals,
                red_boxes=red_boxes,
                green_boxes=green_boxes,
                instruction=tbl["instruction"][f_i],
                subtask=tbl["subtask"][f_i],
                quality_bin=int(tbl["quality_bin"][f_i]),
                mistake=bool(tbl["mistake"][f_i]),
                speed_bin=str(tbl["speed_bin"][f_i]),
                dropout=dropout_cfg,
                rng=rng,
            )

            state = np.asarray(tbl["observation.state"][f_i], dtype=np.float32)
            # Build chunk_size future absolute actions with padding at episode end
            act_chunk = np.zeros((self.chunk_size, 7), dtype=np.float32)
            act_pad = np.zeros((self.chunk_size,), dtype=np.bool_)
            for k in range(self.chunk_size):
                t = f_i + k
                if t < n_frames:
                    act_chunk[k] = np.asarray(tbl["action"][t], dtype=np.float32)
                else:
                    act_chunk[k] = np.asarray(tbl["action"][n_frames - 1], dtype=np.float32)
                    act_pad[k] = True
            if cfg.action_mode == "relative":
                act_chunk[:, :6] -= state[:6]

            return {
                "observation.images.wrist": torch.from_numpy(_hwc_u8_to_chw_f32(aug["live_frames"]["wrist"])),
                "observation.images.left": torch.from_numpy(_hwc_u8_to_chw_f32(aug["live_frames"]["left"])),
                "observation.images.right": torch.from_numpy(_hwc_u8_to_chw_f32(aug["live_frames"]["right"])),
                "observation.images.goal_left": torch.from_numpy(_hwc_u8_to_chw_f32(aug["goal_frames"]["left"])),
                "observation.images.goal_right": torch.from_numpy(_hwc_u8_to_chw_f32(aug["goal_frames"]["right"])),
                "observation.state": torch.from_numpy(state),
                "action": torch.from_numpy(act_chunk),
                "action_is_pad": torch.from_numpy(act_pad),
                "task": aug["prompt"],
            }

    class RealCotrainDataset(Dataset):
        """Wraps w3joe/reality-check-dataset (93 real episodes) with gripper-edge subtasks & Quality 5."""

        def __init__(self, chunk_size: int) -> None:
            from lerobot.datasets.lerobot_dataset import LeRobotDataset

            self.chunk_size = chunk_size
            self.ds = LeRobotDataset(REAL_DATASET_REPO, revision=REAL_DATASET_REV)

            # Map episode_index -> (start_idx, end_idx_exclusive) and segment subtasks
            ep_col = np.asarray(self.ds.hf_dataset["episode_index"], dtype=np.int64)
            state_col = np.asarray(self.ds.hf_dataset["observation.state"], dtype=np.float32)
            self.action_col = np.asarray(self.ds.hf_dataset["action"], dtype=np.float32)
            self.state_col = state_col

            self.ep_bounds: dict[int, tuple[int, int]] = {}
            self.subtasks: list[str] = [""] * len(ep_col)
            self.speed_bins: dict[int, str] = {}

            unique_eps = np.unique(ep_col)
            for ep_id in unique_eps:
                idxs = np.where(ep_col == ep_id)[0]
                start, end = int(idxs[0]), int(idxs[-1]) + 1
                self.ep_bounds[int(ep_id)] = (start, end)
                ep_len = end - start
                self.speed_bins[int(ep_id)] = "fast" if ep_len <= 350 else "medium"
                grip_seq = state_col[start:end, 6] if state_col.shape[1] >= 7 else np.ones(ep_len)
                segs = _segment_real_subtasks(grip_seq)
                for offset, st in enumerate(segs):
                    self.subtasks[start + offset] = st

            self.ep_col = ep_col
            self._goal_cache: dict[int, dict[str, np.ndarray]] = {}

        def _extract_rgb(self, sample: dict[str, Any], view: str) -> np.ndarray:
            for key in (f"observation.images.{view}", f"observation.images.{view}_cam"):
                if key in sample:
                    t = sample[key]
                    arr = t.permute(1, 2, 0).detach().cpu().numpy()
                    if arr.max() <= 1.5:
                        arr = (arr * 255.0).clip(0, 255).astype(np.uint8)
                    else:
                        arr = arr.clip(0, 255).astype(np.uint8)
                    return np.ascontiguousarray(arr)
            return np.zeros((360, 640, 3), dtype=np.uint8)

        def _get_goal_views(self, ep_id: int) -> dict[str, np.ndarray]:
            if ep_id not in self._goal_cache:
                _, end = self.ep_bounds[ep_id]
                last_sample = self.ds[end - 1]
                self._goal_cache[ep_id] = {
                    v: self._extract_rgb(last_sample, v) for v in GOAL_VIEWS
                }
            return self._goal_cache[ep_id]

        def __len__(self) -> int:
            return len(self.ds)

        def __getitem__(self, idx: int) -> dict[str, Any]:
            sample = self.ds[idx]
            ep_id = int(self.ep_col[idx])
            _, end = self.ep_bounds[ep_id]

            live_rgb = {v: self._extract_rgb(sample, v) for v in LIVE_VIEWS}
            goals = self._get_goal_views(ep_id)
            instruction = str(sample.get("task", "Complete the fastener assembly task."))

            rng = np.random.default_rng()
            aug = apply_point_vla_and_prompt(
                live_frames=live_rgb,
                goal_frames=goals,
                red_boxes=None,
                green_boxes=None,
                instruction=instruction,
                subtask=self.subtasks[idx],
                quality_bin=5,
                mistake=False,
                speed_bin=self.speed_bins.get(ep_id, "medium"),
                dropout=dropout_cfg,
                rng=rng,
            )

            state = self.state_col[idx].astype(np.float32)
            act_chunk = np.zeros((self.chunk_size, 7), dtype=np.float32)
            act_pad = np.zeros((self.chunk_size,), dtype=np.bool_)
            for k in range(self.chunk_size):
                t = idx + k
                if t < end:
                    act_chunk[k] = self.action_col[t]
                else:
                    act_chunk[k] = self.action_col[end - 1]
                    act_pad[k] = True
            if cfg.action_mode == "relative":
                act_chunk[:, :6] -= state[:6]

            return {
                "observation.images.wrist": torch.from_numpy(_hwc_u8_to_chw_f32(aug["live_frames"]["wrist"])),
                "observation.images.left": torch.from_numpy(_hwc_u8_to_chw_f32(aug["live_frames"]["left"])),
                "observation.images.right": torch.from_numpy(_hwc_u8_to_chw_f32(aug["live_frames"]["right"])),
                "observation.images.goal_left": torch.from_numpy(_hwc_u8_to_chw_f32(aug["goal_frames"]["left"])),
                "observation.images.goal_right": torch.from_numpy(_hwc_u8_to_chw_f32(aug["goal_frames"]["right"])),
                "observation.state": torch.from_numpy(state),
                "action": torch.from_numpy(act_chunk),
                "action_is_pad": torch.from_numpy(act_pad),
                "task": aug["prompt"],
            }

    sim_ds = SimDemoDataset(Path(cfg.demo_dir), cfg.chunk_size)
    real_ds = RealCotrainDataset(cfg.chunk_size) if cfg.real_ratio > 0.0 else None

    # Compute normalization statistics over sim + real state & action vectors
    all_states: list[np.ndarray] = []
    all_actions: list[np.ndarray] = []
    for tbl in sim_ds.tables:
        all_states.append(np.asarray(tbl["observation.state"], dtype=np.float32))
        all_actions.append(np.asarray(tbl["action"], dtype=np.float32))
    if real_ds is not None:
        all_states.append(real_ds.state_col)
        all_actions.append(real_ds.action_col)

    states_cat = np.concatenate(all_states, axis=0)
    if cfg.action_mode == "relative":
        rel: list[np.ndarray] = []
        for st, ac in zip(all_states, all_actions):
            n = len(ac)
            for k in range(cfg.chunk_size):
                r = ac[np.minimum(np.arange(n) + k, n - 1)].copy()
                r[:, :6] -= st[:, :6]
                rel.append(r)
        actions_cat = np.concatenate(rel, axis=0)
    else:
        actions_cat = np.concatenate(all_actions, axis=0)

    def _stats_for(arr: np.ndarray) -> dict[str, np.ndarray]:
        return {
            "mean": arr.mean(axis=0).astype(np.float32),
            "std": np.maximum(arr.std(axis=0), 1e-4).astype(np.float32),
            "min": arr.min(axis=0).astype(np.float32),
            "max": arr.max(axis=0).astype(np.float32),
            "q01": np.quantile(arr, 0.01, axis=0).astype(np.float32),
            "q99": np.quantile(arr, 0.99, axis=0).astype(np.float32),
        }

    dataset_stats = {
        "observation.state": _stats_for(states_cat),
        "action": _stats_for(actions_cat),
    }
    return sim_ds, real_ds, dataset_stats


class _MixedSimRealDataset:
    """Combines sim and real datasets so a custom batch sampler hits exact 15% real per batch."""

    def __init__(self, sim_ds: Any, real_ds: Any | None) -> None:
        self.sim_ds = sim_ds
        self.real_ds = real_ds
        self.n_sim = len(sim_ds)
        self.n_real = len(real_ds) if real_ds is not None else 0

    def __len__(self) -> int:
        return self.n_sim + self.n_real

    def __getitem__(self, idx: int) -> dict[str, Any]:
        if idx < self.n_sim:
            return self.sim_ds[idx]
        return self.real_ds[idx - self.n_sim]


class _MixedRatioBatchSampler:
    """Yields batches with exact ``real_ratio`` (default 15%) real episodes per batch,
    using a rolling episode window so the per-rank MP4 LRU cache gets ~99% hit rate."""

    def __init__(
        self,
        n_sim: int,
        n_real: int,
        batch_size: int,
        real_ratio: float,
        num_batches: int,
        seed: int = 42,
        rank: int = 0,
        sim_ep_ranges: list[tuple[int, int]] | None = None,
    ) -> None:
        self.n_sim = n_sim
        self.n_real = n_real
        self.batch_size = batch_size
        self.n_real_per_batch = (
            max(1, int(round(batch_size * real_ratio))) if (n_real > 0 and real_ratio > 0.0) else 0
        )
        self.n_sim_per_batch = batch_size - self.n_real_per_batch
        self.num_batches = num_batches
        self.seed = seed + 1009 * rank
        self.sim_ep_ranges = sim_ep_ranges or []

    def __len__(self) -> int:
        return self.num_batches

    def __iter__(self):
        rng = np.random.default_rng(self.seed)
        n_eps = len(self.sim_ep_ranges)
        pool_size = min(12, n_eps)
        ep_order = rng.permutation(n_eps).tolist() if n_eps > 0 else []
        cursor = pool_size
        pool = ep_order[:pool_size]

        for b_idx in range(self.num_batches):
            if n_eps > 0:
                if b_idx > 0 and b_idx % 8 == 0 and n_eps > pool_size:
                    if cursor >= n_eps:
                        ep_order = rng.permutation(n_eps).tolist()
                        cursor = 0
                    pool[int(rng.integers(0, pool_size))] = ep_order[cursor]
                    cursor += 1
                chosen_eps = rng.choice(pool, size=self.n_sim_per_batch, replace=True)
                sim_idxs = [
                    int(rng.integers(self.sim_ep_ranges[int(e)][0], self.sim_ep_ranges[int(e)][1]))
                    for e in chosen_eps
                ]
            else:
                sim_idxs = rng.integers(0, self.n_sim, size=self.n_sim_per_batch).tolist()
            if self.n_real_per_batch > 0:
                real_idxs = (self.n_sim + rng.integers(0, self.n_real, size=self.n_real_per_batch)).tolist()
                batch = sim_idxs + real_idxs
            else:
                batch = sim_idxs
            rng.shuffle(batch)
            yield batch


# ---------------------------------------------------------------------------
# Policy Construction (pi0.5_base or SmolVLA fallback)
# ---------------------------------------------------------------------------


def _build_policy_and_processors(
    cfg: TrainConfig,
    dataset_stats: dict[str, dict[str, np.ndarray]],
    device: str,
):
    import torch
    from lerobot.configs.policies import PreTrainedConfig
    from lerobot.configs.types import FeatureType, PolicyFeature
    from lerobot.policies.factory import make_pre_post_processors

    if cfg.backbone not in BACKBONE_MODELS:
        raise ValueError(f"Unsupported backbone={cfg.backbone!r}; choose from {list(BACKBONE_MODELS)}")

    model_id = BACKBONE_MODELS[cfg.backbone]
    policy_cfg = PreTrainedConfig.from_pretrained(model_id)
    policy_cfg.device = device
    policy_cfg.chunk_size = cfg.chunk_size
    policy_cfg.n_action_steps = cfg.n_action_steps

    # Enforce SDPA (KSI-003: FlashAttention is not installed in the judged image)
    for attr in ("attn_implementation", "attention_implementation"):
        if hasattr(policy_cfg, attr):
            setattr(policy_cfg, attr, "sdpa")

    # Configure our 5 camera inputs (3 live + 2 goal), 7-D state, and 7-D action
    policy_cfg.input_features = {
        **{
            k: PolicyFeature(type=FeatureType.VISUAL, shape=(3, 360, 640))
            for k in VLA_IMAGE_KEYS
        },
        "observation.state": PolicyFeature(type=FeatureType.STATE, shape=(7,)),
    }
    policy_cfg.output_features = {
        "action": PolicyFeature(type=FeatureType.ACTION, shape=(7,)),
    }

    if cfg.backbone == "pi05":
        from lerobot.policies.pi05.modeling_pi05 import PI05Policy

        policy = PI05Policy.from_pretrained(model_id, config=policy_cfg, strict=False)
    else:
        from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

        policy = SmolVLAPolicy.from_pretrained(model_id, config=policy_cfg, strict=False)

    policy.to(device=device, dtype=torch.bfloat16)

    # Ensure every inner HF transformer module uses SDPA
    for mod in policy.modules():
        if hasattr(mod, "config") and hasattr(mod.config, "_attn_implementation"):
            mod.config._attn_implementation = "sdpa"

    preprocess, postprocess = make_pre_post_processors(
        policy_cfg,
        dataset_stats=dataset_stats,
        preprocessor_overrides={"device_processor": {"device": device}},
    )
    return policy, preprocess, postprocess, model_id


def _save_local_tokenizer(backbone: str, out_dir: Path) -> str:
    """Save a local copy of the VLM tokenizer into ``out_dir/paligemma_tokenizer`` for offline use."""
    from transformers import AutoTokenizer

    tok_id = BACKBONE_TOKENIZERS[backbone]
    tok_dir = out_dir / "paligemma_tokenizer"
    tok_dir.mkdir(parents=True, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(tok_id)
    tok.save_pretrained(str(tok_dir))
    return str(tok_dir)


# ---------------------------------------------------------------------------
# Distributed / Single-GPU Training Worker
# ---------------------------------------------------------------------------


def _train_worker(rank: int, world_size: int, cfg_dict: dict[str, Any]) -> None:
    import torch
    import torch.distributed as dist
    from torch.nn.parallel import DistributedDataParallel as DDP
    from torch.utils.data import DataLoader

    cfg = TrainConfig(**cfg_dict)
    is_dist = world_size > 1
    if is_dist:
        os.environ.setdefault("MASTER_ADDR", "127.0.0.1")
        os.environ.setdefault("MASTER_PORT", "29501")
        dist.init_process_group(backend="nccl", rank=rank, world_size=world_size)
        torch.cuda.set_device(rank)
        device = f"cuda:{rank}"
    else:
        device = "cuda:0" if torch.cuda.is_available() else "cpu"

    is_main = rank == 0
    torch.manual_seed(cfg.seed + rank)
    np.random.seed(cfg.seed + rank)

    if is_main:
        print(
            f"[train_vla] Starting backbone={cfg.backbone} world_size={world_size} "
            f"chunk_size={cfg.chunk_size} batch_per_gpu={cfg.batch_size} "
            f"real_ratio={cfg.real_ratio:.2f} max_steps={cfg.max_steps}",
            flush=True,
        )

    sim_ds, real_ds, dataset_stats = _build_datasets(cfg)
    mixed_ds = _MixedSimRealDataset(sim_ds, real_ds)

    total_batches = cfg.max_steps * cfg.grad_accum
    batch_sampler = _MixedRatioBatchSampler(
        n_sim=mixed_ds.n_sim,
        n_real=mixed_ds.n_real,
        batch_size=cfg.batch_size,
        real_ratio=cfg.real_ratio,
        num_batches=total_batches,
        seed=cfg.seed,
        rank=rank,
        sim_ep_ranges=getattr(sim_ds, "ep_ranges", None),
    )

    loader = DataLoader(
        mixed_ds,
        batch_sampler=batch_sampler,
        num_workers=0,
        pin_memory=True,
    )

    policy, preprocess, postprocess, base_model_id = _build_policy_and_processors(
        cfg, dataset_stats, device
    )
    policy.train()

    model_for_opt = (
        DDP(policy, device_ids=[rank], find_unused_parameters=False) if is_dist else policy
    )

    optimizer = torch.optim.AdamW(
        [p for p in model_for_opt.parameters() if p.requires_grad],
        lr=cfg.lr,
        weight_decay=cfg.weight_decay,
        betas=(0.9, 0.95),
    )

    def _lr_lambda(step: int) -> float:
        if step < cfg.warmup_steps:
            return float(step + 1) / float(max(1, cfg.warmup_steps))
        prog = float(step - cfg.warmup_steps) / float(max(1, cfg.max_steps - cfg.warmup_steps))
        return 0.1 + 0.9 * 0.5 * (1.0 + math.cos(math.pi * min(1.0, prog)))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, _lr_lambda)

    out_dir = Path(cfg.out_dir)
    if is_main:
        out_dir.mkdir(parents=True, exist_ok=True)
        tok_path = _save_local_tokenizer(cfg.backbone, out_dir)
        print(f"[train_vla] Saved local tokenizer -> {tok_path}", flush=True)

    t0 = time.perf_counter()
    running_loss = 0.0
    opt_step = 0
    optimizer.zero_grad(set_to_none=True)

    for micro_idx, raw_batch in enumerate(loader):
        batch = preprocess(raw_batch)
        with torch.amp.autocast(device_type="cuda", dtype=torch.bfloat16):
            loss_out = model_for_opt(batch)
            loss = loss_out[0] if isinstance(loss_out, tuple) else loss_out
            loss = loss / float(cfg.grad_accum)

        loss.backward()
        running_loss += float(loss.detach().item()) * float(cfg.grad_accum)

        if (micro_idx + 1) % cfg.grad_accum == 0:
            torch.nn.utils.clip_grad_norm_(model_for_opt.parameters(), cfg.max_grad_norm)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad(set_to_none=True)
            opt_step += 1

            if is_main and (opt_step % cfg.log_every == 0 or opt_step == 1):
                avg_loss = running_loss / float(cfg.log_every if opt_step > 1 else 1)
                running_loss = 0.0
                elapsed = time.perf_counter() - t0
                lr_now = scheduler.get_last_lr()[0]
                print(
                    f"[train_vla] step {opt_step:5d}/{cfg.max_steps} | "
                    f"loss={avg_loss:.4f} | lr={lr_now:.2e} | elapsed={elapsed:.1f}s",
                    flush=True,
                )

            if is_main and cfg.save_every > 0 and opt_step % cfg.save_every == 0 and opt_step < cfg.max_steps:
                ckpt_dir = out_dir / f"step_{opt_step:06d}"
                ckpt_dir.mkdir(parents=True, exist_ok=True)
                raw_mod = model_for_opt.module if is_dist else model_for_opt
                raw_mod.save_pretrained(str(ckpt_dir))
                preprocess.save_pretrained(str(ckpt_dir))
                postprocess.save_pretrained(str(ckpt_dir))
                (ckpt_dir / "action_mode.json").write_text(json.dumps({"action_mode": cfg.action_mode}))
                volume.commit()
                print(f"[train_vla] Saved checkpoint -> {ckpt_dir}", flush=True)

            if opt_step >= cfg.max_steps:
                break

    if is_main:
        raw_mod = model_for_opt.module if is_dist else model_for_opt
        raw_mod.save_pretrained(str(out_dir))
        preprocess.save_pretrained(str(out_dir))
        postprocess.save_pretrained(str(out_dir))
        meta = {
            "backbone": cfg.backbone,
            "base_model_id": base_model_id,
            "image_keys": list(VLA_IMAGE_KEYS),
            "chunk_size": cfg.chunk_size,
            "n_action_steps": cfg.n_action_steps,
            "sim_frames": mixed_ds.n_sim,
            "real_frames": mixed_ds.n_real,
            "real_ratio": cfg.real_ratio,
            "world_size": world_size,
            "steps_trained": opt_step,
            "tokenizer_subdir": "paligemma_tokenizer",
            "config": asdict(cfg),
        }
        (out_dir / "training_meta.json").write_text(json.dumps(meta, indent=2))
        (out_dir / "action_mode.json").write_text(json.dumps({"action_mode": cfg.action_mode}))
        volume.commit()
        print(f"[train_vla] Done! Final checkpoint saved to {out_dir}", flush=True)

    if is_dist:
        dist.destroy_process_group()


def _launch_training(cfg_dict: dict[str, Any]) -> dict[str, Any]:
    import torch
    import torch.multiprocessing as mp

    n_gpus = torch.cuda.device_count()
    t0 = time.perf_counter()
    if n_gpus > 1:
        mp.spawn(_train_worker, args=(n_gpus, cfg_dict), nprocs=n_gpus, join=True)
    else:
        _train_worker(0, 1, cfg_dict)
    return {
        "out_dir": cfg_dict["out_dir"],
        "backbone": cfg_dict["backbone"],
        "gpus": n_gpus,
        "elapsed_s": round(time.perf_counter() - t0, 1),
    }


@app.function(
    image=vla_image,
    gpu="H100:8",
    volumes={WORKSPACE_DIR: volume, AUG_DEMOS_DIR: aug_volume},
    secrets=[HF_SECRET],
    timeout=14400,
)
def train_vla_8xh100(cfg_dict: dict[str, Any]) -> dict[str, Any]:
    return _launch_training(cfg_dict)


@app.function(
    image=vla_image,
    gpu="H100:1",
    volumes={WORKSPACE_DIR: volume, AUG_DEMOS_DIR: aug_volume},
    secrets=[HF_SECRET],
    timeout=14400,
)
def train_vla_1xh100(cfg_dict: dict[str, Any]) -> dict[str, Any]:
    return _launch_training(cfg_dict)


@app.local_entrypoint()
def train_vla_main(
    backbone: str = "pi05",
    gpu: str = "H100:8",
    demo_dir: str = DEFAULT_DEMO_DIR,
    out_dir: str = DEFAULT_OUT_DIR,
    chunk_size: int = 50,
    n_action_steps: int = 16,
    batch_size: int = 16,
    grad_accum: int = 1,
    max_steps: int = 8000,
    lr: float = 2.5e-5,
    real_ratio: float = 0.15,
    save_every: int = 2000,
    action_mode: str = "absolute",
) -> None:
    if backbone == "smolvla" and out_dir == DEFAULT_OUT_DIR:
        out_dir = f"{WORKSPACE_DIR}/models/smolvla_rc"

    cfg = TrainConfig(
        backbone=backbone,
        demo_dir=demo_dir,
        out_dir=out_dir,
        chunk_size=chunk_size,
        n_action_steps=n_action_steps,
        batch_size=batch_size,
        grad_accum=grad_accum,
        max_steps=max_steps,
        lr=lr,
        real_ratio=real_ratio,
        save_every=save_every,
        action_mode=action_mode,
    )
    cfg_dict = asdict(cfg)
    gpu_norm = gpu.strip().upper()
    print(f"Launching VLA training on Modal ({gpu_norm}) with backbone={backbone} -> {out_dir}")
    if gpu_norm in ("H100:1", "H100"):
        res = train_vla_1xh100.remote(cfg_dict)
    elif gpu_norm == "H100:8":
        res = train_vla_8xh100.remote(cfg_dict)
    else:
        raise ValueError(f"Unsupported --gpu={gpu!r}; use 'H100:1' or 'H100:8'")
    print("Training finished:", json.dumps(res, indent=2))
