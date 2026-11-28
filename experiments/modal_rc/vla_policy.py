"""Offline schema v3 Point-VLA + pi0.7 Policy with GoalGraph & IK fallback.

Implements ``rc_sdk.policy.Policy`` as ``VLAPolicy``:
- ``load()``: strictly offline from ``$RC_WEIGHTS_DIR`` (default ``/weights``):
  - YOLO11-seg from ``$RC_WEIGHTS_DIR/yolo/best.pt`` (or ``$RC_WEIGHTS_DIR/best.pt``)
  - pi0.5 (or SmolVLA) from ``$RC_WEIGHTS_DIR/pi05/`` (or ``$RC_WEIGHTS_DIR/smolvla/``)
  - PaliGemma / VLM tokenizer from ``$RC_WEIGHTS_DIR/paligemma_tokenizer/``
  - ``attn_implementation="sdpa"``, ``torch.bfloat16``, warmup forward pass.
- ``act(obs)``:
  - Runs ``modal_rc.goal_graph.build_goal_graph`` once at step 0.
  - Draws crisp red (target part) and green (target seat / base bolt) Point-VLA
    overlays from live YOLO detections on ``wrist`` / ``left`` / ``right``.
  - Prompts with ``Quality: 5. Mistake: false. Speed: fast``.
  - Emits 16-step ``action_chunk`` converting predicted absolute joint targets to
    clamped ``joint_delta`` against tracked ``self.q_target``, enforcing
    ``±0.048 rad/step``, ``tool0`` flange speed ``< 0.45 m/s``, and ``J1/J3``
    safety bounds from ``a4979fcf``.
  - Monitors subtask completion every ~10 steps via YOLO 3D check; if stalled
    ``> 150`` steps on a subtask, falls back to the IK primitive for that subtask.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import torch
from rc_sdk.policy import Policy

from modal_rc.goal_graph import GoalGraph, GoalNode, build_goal_graph
from modal_rc.point_vla import (
    GOAL_VIEWS,
    LIVE_VIEWS,
    build_pi07_prompt,
    overlay_multiview_frames,
    project_3d_box_to_2d,
)
from modal_rc.vision_ik_policy import (
    FIXTURE_SEATS_LOCAL,
    HOME_Q,
    IMG_H,
    IMG_W,
    MAX_CHUNK_LEN,
    TABLE_Z,
    ArmKinematics,
    FixturePose2D,
    GoalItem,
    MaskDet,
    Part3D,
    VisionIKPolicy,
    VisionPerception,
    decode_b64_rgb,
)

SUBTASK_CHECK_INTERVAL = 10
STALL_FALLBACK_STEPS = 150
SEAT_COMPLETE_TOL_XY = 0.045
TRAY_COMPLETE_MARGIN = 0.015


def _hwc_u8_to_chw_f32(img: np.ndarray) -> torch.Tensor:
    arr = np.asarray(img, dtype=np.float32) / 255.0
    return torch.from_numpy(np.ascontiguousarray(arr.transpose(2, 0, 1)))


def _mask_to_xyxy(mask: np.ndarray) -> tuple[float, float, float, float] | None:
    ys, xs = np.nonzero(mask)
    if xs.size == 0:
        return None
    return (float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max()))


def _seat_half_extents(seat_id: str) -> tuple[float, float, float]:
    seat = FIXTURE_SEATS_LOCAL.get(seat_id)
    if seat is None:
        return (0.030, 0.030, 0.015)
    kind = seat.get("kind", "")
    if kind == "tray":
        hx, hy = seat["half"]
        return (float(hx), float(hy), 0.015)
    if kind == "hole_vertical":
        r = 0.5 * float(seat.get("diameter", 0.030)) + 0.008
        return (r, r, 0.018)
    if kind == "hex_pocket":
        r = 0.5 * float(seat.get("across_flats", 0.050)) + 0.008
        return (r, r, 0.015)
    return (0.030, 0.030, 0.015)


def _seat_world_center(seat_id: str, fixture_pose: FixturePose2D) -> np.ndarray | None:
    seat = FIXTURE_SEATS_LOCAL.get(seat_id)
    if seat is None:
        return None
    xy = fixture_pose.to_world(seat["xy"])
    z = TABLE_Z + float(seat.get("top_z", 0.022))
    return np.array([float(xy[0]), float(xy[1]), z], dtype=np.float64)


class VLAPolicy(Policy):
    USE_OVERLAYS = True
    """Offline schema v3 Point-VLA + pi0.7 policy with GoalGraph and IK stall fallback."""

    def __init__(self) -> None:
        self.device: str = "cuda" if torch.cuda.is_available() else "cpu"
        self.kin: ArmKinematics | None = None
        self.vision: VisionPerception | None = None
        self.vla: Any = None
        self.preprocess: Any = None
        self.postprocess: Any = None
        self.tokenizer: Any = None
        self.backbone: str = "pi05"
        self.chunk_len: int = MAX_CHUNK_LEN

        # Shared-weight IK fallback instance (no duplicate YOLO load)
        self._ik_fallback: VisionIKPolicy | None = None

        # Per-episode state
        self._episode_id: str | None = None
        self._last_step_key: tuple[str, int] | None = None
        self._last_action: dict[str, Any] | None = None
        self.q_target: np.ndarray = HOME_Q.copy()
        self.fixture_pose: FixturePose2D = FixturePose2D()
        self.goal_graph: GoalGraph = GoalGraph()
        self.goal_rgb: dict[str, np.ndarray] = {}
        self.goal_dets: dict[str, list[MaskDet]] | None = None
        self.subtask_idx: int = 0
        self.subtask_start_step: int = 0
        self.last_check_step: int = -SUBTASK_CHECK_INTERVAL
        self.in_ik_fallback: bool = False

    # ------------------------------------------------------------------
    # Offline Weight Resolution & Loading
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_weights_paths() -> tuple[Path, Path, Path, str]:
        """Resolve (yolo_pt, vla_dir, tokenizer_dir, backbone) strictly under $RC_WEIGHTS_DIR."""
        weights_root = Path(os.environ.get("RC_WEIGHTS_DIR") or "/weights")
        if not weights_root.is_dir():
            raise RuntimeError(f"RC_WEIGHTS_DIR does not exist: {weights_root}")

        # 1. YOLO weights
        yolo_candidates = [
            weights_root / "yolo" / "best.pt",
            weights_root / "best.pt",
        ]
        yolo_path = next((p for p in yolo_candidates if p.is_file()), None)
        if yolo_path is None:
            raise RuntimeError(
                f"YOLO weights not found in {[str(p) for p in yolo_candidates]}"
            )

        # 2. VLA checkpoint (pi0.5 preferred, SmolVLA fallback)
        vla_dir: Path | None = None
        backbone = "pi05"
        for candidate, bb in (
            (weights_root / "pi05", "pi05"),
            (weights_root / "smolvla", "smolvla"),
            (weights_root, "pi05"),
        ):
            if (candidate / "config.json").is_file():
                vla_dir = candidate
                backbone = bb
                break
        if vla_dir is None:
            raise RuntimeError(f"VLA checkpoint (config.json) not found under {weights_root}")

        # Auto-detect backbone from training_meta.json or config.json
        meta_path = vla_dir / "training_meta.json"
        if meta_path.is_file():
            meta = json.loads(meta_path.read_text())
            backbone = str(meta.get("backbone", backbone))
        else:
            cfg_json = json.loads((vla_dir / "config.json").read_text())
            cfg_type = str(cfg_json.get("type", "")).lower()
            if "smolvla" in cfg_type:
                backbone = "smolvla"
            elif "pi05" in cfg_type or "pi0" in cfg_type:
                backbone = "pi05"

        # 3. Local tokenizer directory
        tok_candidates = [
            weights_root / "paligemma_tokenizer",
            vla_dir / "paligemma_tokenizer",
            weights_root / "tokenizer",
            vla_dir,
        ]
        tok_dir = next(
            (
                p
                for p in tok_candidates
                if p.is_dir()
                and any(
                    (p / fname).is_file()
                    for fname in ("tokenizer.json", "tokenizer.model", "tokenizer_config.json")
                )
            ),
            weights_root / "paligemma_tokenizer",
        )
        return yolo_path, vla_dir, tok_dir, backbone

    def load(self) -> None:
        from lerobot.configs.policies import PreTrainedConfig
        from lerobot.policies.factory import make_pre_post_processors
        from transformers import AutoTokenizer

        # Force offline mode for HF / transformers
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

        yolo_path, vla_dir, tok_dir, backbone = self._resolve_weights_paths()
        mode_path = vla_dir / "action_mode.json"
        self.action_mode = (
            str(json.loads(mode_path.read_text()).get("action_mode", "absolute")) if mode_path.is_file() else "absolute"
        )
        self.backbone = backbone
        print(
            f"[vla_policy] Loading offline: backbone={backbone} vla={vla_dir} "
            f"yolo={yolo_path} tok={tok_dir} device={self.device}",
            flush=True,
        )

        # 1. Kinematics + YOLO11-seg (includes YOLO GPU warmup)
        self.kin = ArmKinematics()
        self.vision = VisionPerception(yolo_path, self.kin)

        # 2. Local tokenizer
        if tok_dir.is_dir():
            self.tokenizer = AutoTokenizer.from_pretrained(str(tok_dir), local_files_only=True)

        # 3. VLA policy in bf16 with SDPA (KSI-003: no FlashAttention)
        policy_cfg = PreTrainedConfig.from_pretrained(str(vla_dir), local_files_only=True)
        policy_cfg.device = self.device
        for attr in ("attn_implementation", "attention_implementation"):
            if hasattr(policy_cfg, attr):
                setattr(policy_cfg, attr, "sdpa")
        if hasattr(policy_cfg, "tokenizer_name_or_path") and tok_dir.is_dir():
            policy_cfg.tokenizer_name_or_path = str(tok_dir)

        if backbone == "pi05":
            from lerobot.policies.pi05.modeling_pi05 import PI05Policy

            self.vla = PI05Policy.from_pretrained(
                str(vla_dir), config=policy_cfg, local_files_only=True
            )
        else:
            from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

            self.vla = SmolVLAPolicy.from_pretrained(
                str(vla_dir), config=policy_cfg, local_files_only=True
            )

        dtype = torch.bfloat16 if self.device == "cuda" else torch.float32
        self.vla.to(device=self.device, dtype=dtype)
        self.vla.eval()

        for mod in self.vla.modules():
            if hasattr(mod, "config") and hasattr(mod.config, "_attn_implementation"):
                mod.config._attn_implementation = "sdpa"

        # 4. Pre/post processors (pointing tokenizer processor to local tok_dir if supported)
        pre_overrides: dict[str, Any] = {"device_processor": {"device": self.device}}
        if tok_dir.is_dir():
            pre_overrides["tokenizer_processor"] = {"tokenizer_name": str(tok_dir)}
        try:
            self.preprocess, self.postprocess = make_pre_post_processors(
                self.vla.config,
                pretrained_path=str(vla_dir),
                preprocessor_overrides=pre_overrides,
            )
        except Exception:
            self.preprocess, self.postprocess = make_pre_post_processors(
                self.vla.config,
                pretrained_path=str(vla_dir),
                preprocessor_overrides={"device_processor": {"device": self.device}},
            )

        self.vla.reset()

        # 5. Prepare shared-weight IK fallback (no second YOLO model load)
        self._ik_fallback = VisionIKPolicy()
        self._ik_fallback.kin = self.kin
        self._ik_fallback.vision = self.vision

        # 6. Warmup dummy forward pass so CUDA kernels compile before /readyz
        self._warmup_vla()
        print("[vla_policy] Warmup complete; ready.", flush=True)

    def _warmup_vla(self) -> None:
        dummy_img = torch.zeros((3, IMG_H, IMG_W), dtype=torch.float32)
        dummy_frame: dict[str, Any] = {
            "observation.images.wrist": dummy_img,
            "observation.images.left": dummy_img,
            "observation.images.right": dummy_img,
            "observation.images.goal_left": dummy_img,
            "observation.images.goal_right": dummy_img,
            "observation.state": torch.tensor(list(HOME_Q) + [1.0], dtype=torch.float32),
            "task": build_pi07_prompt(
                "Pick up the bolt and place it in the tray.",
                subtask="pick bolt_m16x50",
                quality_bin=5,
                mistake=False,
                speed_bin="fast",
            ),
        }
        batch = self.preprocess(dummy_frame)
        with torch.inference_mode():
            if self.device == "cuda":
                with torch.amp.autocast(device_type="cuda", dtype=torch.bfloat16):
                    _ = self._predict_action_chunk(batch)
            else:
                _ = self._predict_action_chunk(batch)
        self.vla.reset()

    def _predict_action_chunk(self, batch: dict[str, Any]) -> np.ndarray:
        """Run VLA inference and return an (N, 7) float64 numpy array of absolute targets."""
        if hasattr(self.vla, "predict_action_chunk"):
            raw = self.vla.predict_action_chunk(batch)
            if isinstance(raw, dict):
                raw = raw["action"]
            # Postprocess per-step or whole chunk
            out = self.postprocess(raw)
            if isinstance(out, dict):
                out = out["action"]
            arr = out.detach().to(dtype=torch.float32, device="cpu").numpy()
            if arr.ndim == 3:
                arr = arr[0]
            elif arr.ndim == 1:
                arr = arr[None, :]
            return arr.astype(np.float64)

        # Fallback: pop up to MAX_CHUNK_LEN actions via select_action
        rows: list[np.ndarray] = []
        self.vla.reset()
        for _ in range(self.chunk_len):
            act = self.vla.select_action(batch)
            act = self.postprocess(act)
            if isinstance(act, dict):
                act = act["action"]
            v = act.detach().to(dtype=torch.float32, device="cpu").reshape(-1).numpy()
            rows.append(v)
        return np.stack(rows, axis=0).astype(np.float64)

    # ------------------------------------------------------------------
    # Episode Reset, GoalGraph, Point-VLA Boxes & Subtask Monitoring
    # ------------------------------------------------------------------

    def _reset_episode(self, ep_id: str) -> None:
        self._episode_id = ep_id
        self._last_step_key = None
        self._last_action = None
        self.q_target = HOME_Q.copy()
        self.fixture_pose = FixturePose2D()
        self.goal_graph = GoalGraph()
        self.goal_rgb = {}
        self.goal_dets = None
        self.subtask_idx = 0
        self.subtask_start_step = 0
        self.last_check_step = -SUBTASK_CHECK_INTERVAL
        self.in_ik_fallback = False
        if self.vla is not None:
            self.vla.reset()

    def _init_episode_goals(
        self,
        obs: dict[str, Any],
        q_meas: np.ndarray,
        live_dets: dict[str, list[MaskDet]],
    ) -> None:
        assert self.vision is not None
        goal_b64: dict[str, str] = obs.get("goal", {})
        instruction = str(obs.get("instruction", ""))

        for view in GOAL_VIEWS:
            if view in goal_b64:
                self.goal_rgb[view] = decode_b64_rgb(goal_b64[view])
            else:
                self.goal_rgb[view] = np.zeros((IMG_H, IMG_W, 3), dtype=np.uint8)

        self.goal_dets = self.vision.detect_views(goal_b64, conf=0.22) if goal_b64 else {}
        self.fixture_pose = self.vision.estimate_fixture_pose(live_dets, q_meas)
        cur_parts = self.vision.estimate_parts_3d(live_dets, q_meas, self.fixture_pose)
        goal_parts = (
            self.vision.estimate_parts_3d(self.goal_dets, HOME_Q, self.fixture_pose)
            if self.goal_dets
            else []
        )
        self.goal_graph = build_goal_graph(
            instruction=instruction,
            cur_parts=cur_parts,
            goal_parts=goal_parts,
            fixture_pose=self.fixture_pose,
            goal_dets=self.goal_dets,
        )
        print(
            f"[vla_policy] ep={self._episode_id} goal_graph={len(self.goal_graph)} nodes: "
            + ", ".join(f"{n.part_cls}->{n.seat_id or n.on_part_cls}" for n in self.goal_graph),
            flush=True,
        )

    def _active_node(self) -> GoalNode | None:
        if 0 <= self.subtask_idx < len(self.goal_graph):
            return self.goal_graph[self.subtask_idx]
        return None

    def _extract_red_green_boxes(
        self,
        live_dets: dict[str, list[MaskDet]],
        q_meas: np.ndarray,
        node: GoalNode | None,
    ) -> tuple[dict[str, tuple[float, float, float, float] | None], dict[str, tuple[float, float, float, float] | None]]:
        assert self.kin is not None and self.vision is not None
        red_boxes: dict[str, tuple[float, float, float, float] | None] = {v: None for v in LIVE_VIEWS}
        green_boxes: dict[str, tuple[float, float, float, float] | None] = {v: None for v in LIVE_VIEWS}
        if node is None:
            return red_boxes, green_boxes

        # Red box: YOLO mask bbox of target part_cls
        for view in LIVE_VIEWS:
            cands = [d for d in live_dets.get(view, []) if d.cls_name == node.part_cls]
            if cands:
                best = max(cands, key=lambda d: d.conf)
                red_boxes[view] = _mask_to_xyxy(best.mask)

        # Green box: YOLO mask bbox of base bolt (on_part_cls) OR projected fixture seat
        if node.on_part_cls:
            for view in LIVE_VIEWS:
                cands = [d for d in live_dets.get(view, []) if d.cls_name == node.on_part_cls]
                if cands:
                    best = max(cands, key=lambda d: d.conf)
                    green_boxes[view] = _mask_to_xyxy(best.mask)
        elif node.seat_id:
            seat_xyz = _seat_world_center(node.seat_id, self.fixture_pose)
            if seat_xyz is not None:
                half_ext = _seat_half_extents(node.seat_id)
                cams = {
                    "wrist": self.kin.wrist_camera(q_meas),
                    "left": self.vision.side_cams["left"],
                    "right": self.vision.side_cams["right"],
                }
                for view in LIVE_VIEWS:
                    green_boxes[view] = project_3d_box_to_2d(seat_xyz, half_ext, cams[view])

        return red_boxes, green_boxes

    def _is_subtask_complete(
        self,
        node: GoalNode,
        parts_3d: list[Part3D],
        gripper_meas: float,
    ) -> bool:
        """Check via YOLO 3D estimates whether ``node`` is already placed and released."""
        # Must have released the gripper
        if gripper_meas < 0.55:
            return False

        matching = [p for p in parts_3d if p.cls_name == node.part_cls]
        if not matching:
            return False

        if node.seat_id == "tray":
            tray = FIXTURE_SEATS_LOCAL["tray"]
            hx, hy = tray["half"]
            cx, cy = tray["xy"]
            for p in matching:
                lx, ly = self.fixture_pose.to_local(p.pos[:2])
                if abs(lx - cx) <= hx + TRAY_COMPLETE_MARGIN and abs(ly - cy) <= hy + TRAY_COMPLETE_MARGIN:
                    return True
            return False

        if node.seat_id and node.seat_id in FIXTURE_SEATS_LOCAL:
            seat_xy = self.fixture_pose.to_world(FIXTURE_SEATS_LOCAL[node.seat_id]["xy"])
            for p in matching:
                if float(np.linalg.norm(p.pos[:2] - seat_xy)) <= SEAT_COMPLETE_TOL_XY:
                    return True
            return False

        if node.on_part_cls:
            bases = [p for p in parts_3d if p.cls_name == node.on_part_cls]
            for p in matching:
                for b in bases:
                    if float(np.linalg.norm(p.pos[:2] - b.pos[:2])) <= SEAT_COMPLETE_TOL_XY:
                        return True
        return False

    # ------------------------------------------------------------------
    # IK Fallback Handoff (on >150-step subtask stall)
    # ------------------------------------------------------------------

    def _start_ik_fallback_for_node(self, node: GoalNode, obs: dict[str, Any]) -> None:
        assert self._ik_fallback is not None and self.kin is not None
        fb = self._ik_fallback
        fb._reset_episode_state()
        fb._episode_id = self._episode_id
        fb.q_target = self.q_target.copy()
        fb.fixture_pose = FixturePose2D(
            x=self.fixture_pose.x, y=self.fixture_pose.y, yaw=self.fixture_pose.yaw
        )
        fb.goal_dets = self.goal_dets
        fb.plan = [
            GoalItem(
                part_cls=node.part_cls,
                seat_id=node.seat_id or "tray",
                part_hint_xy=node.part_hint_xy,
            )
        ]
        fb.plan_idx = 0
        fb._set_state("SCAN_PERCEIVE")
        self.in_ik_fallback = True
        print(
            f"[vla_policy] Subtask {self.subtask_idx} ({node.part_cls}->{node.seat_id or node.on_part_cls}) "
            f"stalled > {STALL_FALLBACK_STEPS} steps -> engaging IK fallback.",
            flush=True,
        )

    def _step_ik_fallback(self, obs: dict[str, Any], q_meas: np.ndarray, gripper_meas: float) -> dict[str, Any]:
        assert self._ik_fallback is not None
        fb = self._ik_fallback
        fb.q_target = self.q_target.copy()
        action = fb._step_fsm(
            q_meas=q_meas,
            gripper_meas=gripper_meas,
            images_b64=obs.get("images", {}),
            task_id=str(obs.get("task_id", "")),
            instruction=str(obs.get("instruction", "")),
        )
        # Keep q_target synced with what IK fallback emitted
        self.q_target = fb.q_target.copy()
        if fb.state in ("HOLD", "DONE"):
            self.in_ik_fallback = False
            self.subtask_idx += 1
            self.subtask_start_step = int(obs.get("step", 0))
            if self.vla is not None:
                self.vla.reset()
        return action

    # ------------------------------------------------------------------
    # Main Control Entry Point (Schema v3)
    # ------------------------------------------------------------------

    def act(self, obs: dict[str, Any]) -> dict[str, Any]:
        assert self.kin is not None and self.vision is not None and self.vla is not None

        ep_id = str(obs.get("episode_id", ""))
        step = int(obs.get("step", 0))

        # Idempotent memo for repeated (episode_id, step)
        key = (ep_id, step)
        if self._last_step_key == key and self._last_action is not None:
            return self._last_action

        if ep_id != self._episode_id or step == 0:
            self._reset_episode(ep_id)

        proprio = obs.get("proprio", {})
        q_meas = np.asarray(proprio.get("joint_pos", HOME_Q), dtype=np.float64)
        gripper_meas = float(proprio.get("gripper", 1.0))
        images_b64: dict[str, str] = obs.get("images", {})
        instruction = str(obs.get("instruction", ""))

        # Decode live RGB frames and run YOLO once per /act call
        live_rgb = {
            v: decode_b64_rgb(images_b64[v]) if v in images_b64 else np.zeros((IMG_H, IMG_W, 3), dtype=np.uint8)
            for v in LIVE_VIEWS
        }
        live_dets = self.vision.detect_views(images_b64, conf=0.22)

        # Step 0: build GoalGraph once from live + goal views
        if step == 0:
            self._init_episode_goals(obs, q_meas, live_dets)

        # Periodic (~every 10 steps) YOLO 3D subtask completion monitor
        node = self._active_node()
        if (
            node is not None
            and not self.in_ik_fallback
            and (step - self.last_check_step) >= SUBTASK_CHECK_INTERVAL
        ):
            self.last_check_step = step
            parts_3d = self.vision.estimate_parts_3d(live_dets, q_meas, self.fixture_pose)
            if self._is_subtask_complete(node, parts_3d, gripper_meas):
                print(
                    f"[vla_policy] Subtask {self.subtask_idx} completed at step {step}; advancing.",
                    flush=True,
                )
                self.subtask_idx += 1
                self.subtask_start_step = step
                self.vla.reset()
                node = self._active_node()

        # Check stall (> 400 steps on same subtask, unless disabled via RC_DISABLE_IK_FALLBACK=1)
        if (
            os.environ.get("RC_DISABLE_IK_FALLBACK") != "1"
            and node is not None
            and not self.in_ik_fallback
            and (step - self.subtask_start_step) > max(STALL_FALLBACK_STEPS, 400)
        ):
            self._start_ik_fallback_for_node(node, obs)

        if self.in_ik_fallback:
            action = self._step_ik_fallback(obs, q_meas, gripper_meas)
            self._last_step_key = key
            self._last_action = action
            return action

        # All subtasks complete -> hold gently with open gripper
        if node is None and len(self.goal_graph) > 0:
            hold = {
                "type": "action_chunk",
                "chunk_len": 8,
                "actions": [
                    {"type": "joint_delta", "values": [0.0] * 6, "gripper": 1.0}
                    for _ in range(8)
                ],
            }
            self._last_step_key = key
            self._last_action = hold
            return hold

        # Draw Point-VLA red/green boxes on live views
        red_boxes, green_boxes = self._extract_red_green_boxes(live_dets, q_meas, node)
        overlaid_live = overlay_multiview_frames(
            live_rgb,
            red_boxes=red_boxes,
            green_boxes=green_boxes,
            jitter=False,
            drop_overlay=not self.USE_OVERLAYS,
        )

        # Build optimal-conditioning pi0.7 prompt
        if node is not None:
            subtask_text = node.subtask_place if gripper_meas < 0.65 else node.subtask_pick
        else:
            subtask_text = None
        prompt = build_pi07_prompt(
            instruction=instruction,
            subtask=subtask_text,
            quality_bin=5,
            mistake=False,
            speed_bin="fast",
            drop_subtask=False,
            drop_metadata=False,
        )

        # Assemble VLA input batch
        frame: dict[str, Any] = {
            "observation.images.wrist": _hwc_u8_to_chw_f32(overlaid_live["wrist"]),
            "observation.images.left": _hwc_u8_to_chw_f32(overlaid_live["left"]),
            "observation.images.right": _hwc_u8_to_chw_f32(overlaid_live["right"]),
            "observation.images.goal_left": _hwc_u8_to_chw_f32(
                self.goal_rgb.get("left", np.zeros((IMG_H, IMG_W, 3), dtype=np.uint8))
            ),
            "observation.images.goal_right": _hwc_u8_to_chw_f32(
                self.goal_rgb.get("right", np.zeros((IMG_H, IMG_W, 3), dtype=np.uint8))
            ),
            "observation.state": torch.tensor(
                list(q_meas.tolist()) + [gripper_meas], dtype=torch.float32
            ),
            "task": prompt,
        }

        batch = self.preprocess(frame)
        with torch.inference_mode():
            if self.device == "cuda":
                with torch.amp.autocast(device_type="cuda", dtype=torch.bfloat16):
                    pred_chunk = self._predict_action_chunk(batch)
            else:
                pred_chunk = self._predict_action_chunk(batch)

        # Convert predicted absolute joint targets -> safety-clamped 16-step joint_delta chunk
        n_steps = min(MAX_CHUNK_LEN, len(pred_chunk))
        actions: list[dict[str, Any]] = []
        for i in range(n_steps):
            row = pred_chunk[i]
            if row.size < 6 or not np.isfinite(row).all():
                dq = np.zeros(6, dtype=np.float64)
                grip = gripper_meas
            else:
                q_pred = row[:6].astype(np.float64)
                if self.action_mode == "relative":
                    q_pred = q_pred + q_meas
                # Enforces ±0.048 rad/step, J1/J3 a4979fcf bounds, tool0 flange < 0.45 m/s, TCP/elbow < 1.42 m/s
                dq = self.kin.clamp_and_scale_step(self.q_target, q_pred - self.q_target)
                self.q_target = self.q_target + dq
                grip = float(np.clip(row[6], 0.0, 1.0)) if row.size >= 7 else gripper_meas

            actions.append(
                {
                    "type": "joint_delta",
                    "values": [round(float(v), 6) for v in dq],
                    "gripper": round(float(grip), 4),
                }
            )

        if not actions:
            actions = [{"type": "joint_delta", "values": [0.0] * 6, "gripper": round(gripper_meas, 4)}]

        out = {
            "type": "action_chunk",
            "chunk_len": len(actions),
            "actions": actions,
        }
        self._last_step_key = key
        self._last_action = out
        return out


class VLAPolicyNoOverlay(VLAPolicy):
    """Ablation: same policy without Point-VLA red/green boxes on the live views."""

    USE_OVERLAYS = False
