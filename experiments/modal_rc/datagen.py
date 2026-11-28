from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

import modal

from modal_rc.common import (
    CLASS_TO_ID,
    HF_SECRET,
    PART_CLASSES,
    WORKSPACE_DIR,
    app,
    image,
    volume,
)

DATASET_DIR = Path(WORKSPACE_DIR) / "datasets" / "rc_parts_seg"

# Synthetic tasks covering all 13 kit parts (including hidden-task parts like M36 nut, M24 nut, M24 bolt, etc.)
SYNTHETIC_TASK_SPECS: list[dict[str, Any]] = [
    {
        "task_id": "synth_all_bolts",
        "kind": "tabletop",
        "visibility": "public",
        "instruction": "Synthetic multi-bolt scene.",
        "parts": [
            {
                "id": "b16",
                "part": "bolt_m16x50",
                "spawn": {"xy": [0.55, -0.15], "jitter": [0.025, 0.020], "yaw_deg": 0, "yaw_jitter_deg": 180,
                          "pose": {"lying": 2, "leaning": 1, "standing": 1}},
            },
            {
                "id": "b24",
                "part": "bolt_m24x70",
                "spawn": {"xy": [0.80, -0.15], "jitter": [0.025, 0.020], "yaw_deg": 0, "yaw_jitter_deg": 180,
                          "pose": {"lying": 2, "leaning": 1, "standing": 1}},
            },
            {
                "id": "b30",
                "part": "bolt_m30x100",
                "spawn": {"xy": [0.68, -0.36], "jitter": [0.025, 0.020], "yaw_deg": 0, "yaw_jitter_deg": 180,
                          "pose": {"lying": 2, "standing": 1}},
            },
        ],
        "goals": [{"part": "b16", "seat": "tray"}],
        "clutter": [{"part": "washer_m12"}, {"part": "washer_m16"}, {"part": "washer_m20"}],
    },
    {
        "task_id": "synth_all_nuts_washer",
        "kind": "tabletop",
        "visibility": "public",
        "instruction": "Synthetic multi-nut and washer scene.",
        "parts": [
            {
                "id": "n24",
                "part": "nut_m24",
                "spawn": {"xy": [0.55, -0.15], "jitter": [0.025, 0.020], "yaw_deg": 0, "yaw_jitter_deg": 60,
                          "pose": {"lying": 2, "on_edge": 1}},
            },
            {
                "id": "n30",
                "part": "nut_m30",
                "spawn": {"xy": [0.82, -0.15], "jitter": [0.025, 0.020], "yaw_deg": 0, "yaw_jitter_deg": 60,
                          "pose": {"lying": 2, "on_edge": 1}},
            },
            {
                "id": "n36",
                "part": "nut_m36",
                "spawn": {"xy": [0.55, -0.35], "jitter": [0.025, 0.020], "yaw_deg": 0, "yaw_jitter_deg": 60,
                          "pose": {"lying": 2, "on_edge": 1}},
            },
            {
                "id": "w33",
                "part": "washer_m33",
                "spawn": {"xy": [0.82, -0.35], "jitter": [0.025, 0.020], "yaw_deg": 0, "yaw_jitter_deg": 30},
            },
        ],
        "goals": [{"part": "n30", "seat": "tray"}],
        "clutter": [{"part": "nut_m12"}, {"part": "nut_m16"}, {"part": "nut_m20"}],
    },
]


def _mask_to_yolo_polygons(mask_u8, min_area: float = 25.0) -> list[list[float]]:
    import cv2

    h, w = mask_u8.shape
    contours, _ = cv2.findContours(mask_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    polys: list[list[float]] = []
    for cnt in contours:
        if cv2.contourArea(cnt) < min_area or len(cnt) < 3:
            continue
        eps = 0.004 * cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, eps, True)
        if len(approx) < 3:
            approx = cnt
        pts = approx.reshape(-1, 2)
        norm: list[float] = []
        for x, y in pts:
            norm.append(max(0.0, min(1.0, float(x) / w)))
            norm.append(max(0.0, min(1.0, float(y) / h)))
        if len(norm) >= 6:
            polys.append(norm)
    return polys


@app.function(image=image, gpu="L4", volumes={WORKSPACE_DIR: volume}, timeout=900)
def generate_sim_shard(
    shard_id: int,
    seed_start: int,
    seed_count: int,
    val_mod: int = 10,
    extra_arm_poses: int = 1,
) -> dict[str, Any]:
    import cv2
    import mujoco
    import numpy as np
    from rc_engine.embodiment import HOME_Q
    from rc_engine.tasks.fixture import FIXTURE_BODY
    from rc_engine.tasks.tabletop import PUBLIC_IDS, TableTask, TabletopEnv

    for split in ("train", "val"):
        (DATASET_DIR / "images" / split).mkdir(parents=True, exist_ok=True)
        (DATASET_DIR / "labels" / split).mkdir(parents=True, exist_ok=True)
    meta_dir = DATASET_DIR / "meta"
    meta_dir.mkdir(parents=True, exist_ok=True)

    envs: list[tuple[str, TabletopEnv]] = []
    for tid in PUBLIC_IDS:
        envs.append((tid, TabletopEnv(tid)))
    for spec in SYNTHETIC_TASK_SPECS:
        envs.append((spec["task_id"], TabletopEnv(TableTask.from_json(spec))))

    rng = np.random.default_rng(10000 + shard_id)
    meta_path = meta_dir / f"shard_{shard_id:03d}.jsonl"
    saved = {"train": 0, "val": 0}
    class_counts: dict[str, int] = {c: 0 for c in PART_CLASSES}

    with meta_path.open("w") as meta_f:
        for task_name, env in envs:
            renderer = None
            last_model = None
            try:
                for seed in range(seed_start, seed_start + seed_count):
                    env.reset(seed)
                    if renderer is None or env.model is not last_model:
                        if renderer is not None:
                            renderer.close()
                        renderer = mujoco.Renderer(env.model, height=360, width=640)
                        last_model = env.model

                    # Map body_id -> class_name for fixture + active parts + active clutter
                    body_to_class: dict[int, str] = {
                        int(env.model.body(FIXTURE_BODY).id): "fixture"
                    }
                    for part_name, body_id in env.part_body.items():
                        # Skip inactive clutter parked off-table (z < -0.5)
                        if float(env.data.xpos[body_id][2]) < -0.5:
                            continue
                        kit_id = env._parts[part_name].part.part_id
                        if kit_id in CLASS_TO_ID:
                            body_to_class[int(body_id)] = kit_id

                    split = "val" if (seed % val_mod == 0) else "train"

                    # Capture HOME pose + optional perturbed wrist poses so wrist camera sees close-ups
                    arm_poses = [np.array(HOME_Q, dtype=float)]
                    for _ in range(extra_arm_poses):
                        q = np.array(HOME_Q, dtype=float)
                        q += rng.uniform(
                            [-0.25, -0.25, -0.25, -0.20, -0.20, -0.45],
                            [0.25, 0.25, 0.25, 0.20, 0.20, 0.45],
                        )
                        arm_poses.append(q)

                    saved_qpos = env.data.qpos.copy()
                    for pose_idx, q in enumerate(arm_poses):
                        env.data.qpos[:] = saved_qpos
                        env.data.qpos[:6] = q
                        mujoco.mj_forward(env.model, env.data)

                        # On extra poses, only wrist view changes significantly
                        views = ("wrist", "left", "right") if pose_idx == 0 else ("wrist",)
                        for cam in views:
                            renderer.disable_segmentation_rendering()
                            renderer.update_scene(env.data, camera=cam)
                            rgb = renderer.render()

                            renderer.enable_segmentation_rendering()
                            renderer.update_scene(env.data, camera=cam)
                            seg = renderer.render()

                            geom_ids = seg[:, :, 0]
                            obj_types = seg[:, :, 1]
                            valid_geom = (obj_types == int(mujoco.mjtObj.mjOBJ_GEOM)) & (geom_ids >= 0)

                            lines: list[str] = []
                            instances: list[dict[str, Any]] = []
                            for body_id, cls_name in body_to_class.items():
                                body_geoms = np.where(env.model.geom_bodyid == body_id)[0]
                                if body_geoms.size == 0:
                                    continue
                                mask = valid_geom & np.isin(geom_ids, body_geoms)
                                px = int(mask.sum())
                                if px < 25:
                                    continue
                                polys = _mask_to_yolo_polygons(mask.astype(np.uint8) * 255)
                                if not polys:
                                    continue
                                cid = CLASS_TO_ID[cls_name]
                                # Keep largest contour per instance for clean single-instance YOLO-seg
                                best_poly = max(polys, key=len)
                                coords = " ".join(f"{v:.5f}" for v in best_poly)
                                lines.append(f"{cid} {coords}")
                                class_counts[cls_name] += 1
                                instances.append(
                                    {
                                        "class": cls_name,
                                        "pixels": px,
                                        "pos": [round(float(x), 5) for x in env.data.xpos[body_id]],
                                        "quat": [round(float(x), 5) for x in env.data.xquat[body_id]],
                                    }
                                )

                            if not lines:
                                continue

                            stem = f"{task_name}_s{seed:04d}_p{pose_idx}_{cam}"
                            img_path = DATASET_DIR / "images" / split / f"{stem}.jpg"
                            lbl_path = DATASET_DIR / "labels" / split / f"{stem}.txt"
                            cv2.imwrite(
                                str(img_path),
                                cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR),
                                [int(cv2.IMWRITE_JPEG_QUALITY), 92],
                            )
                            lbl_path.write_text("\n".join(lines) + "\n")
                            saved[split] += 1

                            cam_id = env.model.camera(cam).id
                            meta_f.write(
                                json.dumps(
                                    {
                                        "stem": stem,
                                        "split": split,
                                        "task": task_name,
                                        "seed": seed,
                                        "camera": cam,
                                        "cam_pos": [round(float(x), 5) for x in env.data.cam_xpos[cam_id]],
                                        "cam_xmat": [round(float(x), 5) for x in env.data.cam_xmat[cam_id]],
                                        "fovy": float(env.model.cam_fovy[cam_id]),
                                        "instances": instances,
                                    }
                                )
                                + "\n"
                            )
            finally:
                if renderer is not None:
                    renderer.close()
                env.close()
            print(f"[shard {shard_id}] finished {task_name}: saved={saved}", flush=True)

    volume.commit()
    return {"shard_id": shard_id, "saved": saved, "class_counts": class_counts}


@app.function(
    image=image,
    gpu="L4",
    volumes={WORKSPACE_DIR: volume},
    secrets=[HF_SECRET],
    timeout=1200,
)
def label_real_with_sam(
    max_frames: int = 120,
    sam_model_id: str = "facebook/sam2.1-hiera-small",
) -> dict[str, Any]:
    """Run SAM2 on sampled real UR12e frames (w3joe/reality-check-dataset) to extract
    cyan-fixture + tabletop-object masks for sim-to-real fine-tuning / domain adaptation.
    Saves masks + visualizations to /workspace/datasets/real_sam_masks/.
    """
    import cv2
    import numpy as np
    import torch
    from lerobot.datasets.lerobot_dataset import LeRobotDataset
    from transformers import pipeline

    out_dir = Path(WORKSPACE_DIR) / "datasets" / "real_sam_masks"
    (out_dir / "images").mkdir(parents=True, exist_ok=True)
    (out_dir / "masks").mkdir(parents=True, exist_ok=True)

    ds = LeRobotDataset("w3joe/reality-check-dataset", revision="v3.0")
    total = len(ds)
    stride = max(1, total // max_frames)
    indices = list(range(0, total, stride))[:max_frames]

    mask_gen = pipeline(
        "mask-generation",
        model=sam_model_id,
        device=0 if torch.cuda.is_available() else -1,
        dtype=torch.float32,
    )

    processed = 0
    for idx in indices:
        sample = ds[idx]
        for key in sample:
            if not key.startswith("observation.images."):
                continue
            cam = key.split(".")[-1]
            img_t = sample[key]
            arr = img_t.permute(1, 2, 0).cpu().numpy()
            if arr.max() <= 1.5:
                arr = (arr * 255.0).clip(0, 255).astype(np.uint8)
            else:
                arr = arr.astype(np.uint8)

            from PIL import Image

            pil_img = Image.fromarray(arr)
            outputs = mask_gen(pil_img, points_per_batch=64)
            masks = outputs["masks"]

            # Save image + stacked binary masks (uint8 npz) for fast downstream filtering/distillation
            stem = f"real_{idx:06d}_{cam}"
            cv2.imwrite(str(out_dir / "images" / f"{stem}.jpg"), cv2.cvtColor(arr, cv2.COLOR_RGB2BGR))
            if masks:
                stacked = np.stack([np.asarray(m, dtype=np.uint8) for m in masks], axis=0)
            else:
                stacked = np.zeros((0, arr.shape[0], arr.shape[1]), dtype=np.uint8)
            np.savez_compressed(str(out_dir / "masks" / f"{stem}.npz"), masks=stacked)
            processed += 1

    volume.commit()
    return {"dataset_len": total, "frames_labeled": processed, "out_dir": str(out_dir)}


@app.function(image=image, volumes={WORKSPACE_DIR: volume}, timeout=120)
def write_data_yaml() -> str:
    yaml_path = DATASET_DIR / "data.yaml"
    lines = [
        f"path: {DATASET_DIR}",
        "train: images/train",
        "val: images/val",
        f"nc: {len(PART_CLASSES)}",
        "names:",
    ]
    for i, name in enumerate(PART_CLASSES):
        lines.append(f"  {i}: {name}")
    yaml_path.write_text("\n".join(lines) + "\n")
    volume.commit()
    return str(yaml_path)


@app.local_entrypoint()
def datagen_main(
    seeds: int = 80,
    shards: int = 4,
    extra_arm_poses: int = 1,
    run_sam_real: bool = False,
) -> None:
    per_shard = math.ceil(seeds / shards)
    args = [(i, i * per_shard, min(per_shard, max(0, seeds - i * per_shard)), 10, extra_arm_poses) for i in range(shards)]
    args = [a for a in args if a[2] > 0]
    print(f"Generating {seeds} seeds x 4 scenes across {len(args)} Modal L4 workers...")
    results = list(generate_sim_shard.starmap(args))
    total_train = sum(r["saved"]["train"] for r in results)
    total_val = sum(r["saved"]["val"] for r in results)
    totals = {c: sum(r["class_counts"][c] for r in results) for c in PART_CLASSES}
    yaml_path = write_data_yaml.remote()
    print(f"Done! train={total_train}, val={total_val}, yaml={yaml_path}")
    print("Instance counts:", json.dumps(totals, indent=2))
    if run_sam_real:
        print("Running SAM2 auto-labeling on real UR12e frames...")
        sam_res = label_real_with_sam.remote()
        print("SAM real result:", sam_res)
