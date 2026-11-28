"""Score SAM 3 text-prompted segmentation against exact simulator masks.

For each test frame and prompt (bolt / hex nut / washer) every predicted instance is matched to the
ground-truth part with the highest mask IoU. A prediction is:
  tp        IoU >= --iou with a part of the prompted shape
  confused  IoU >= --iou with a part of another shape (a nut called a bolt)
  fp_fixture  unmatched and mostly on the fixture (hex pockets, holes)
  fp_other    unmatched elsewhere (gripper, robot, room)
Recall counts visible parts (>= 30 px) of the prompted shape that some tp covers, split into task
parts and clutter. The image is encoded once per frame and reused for the three prompts.

Usage:
  ~/Desktop/hackathons/rc-venv/bin/python perception/bench_sam3.py --model ~/Desktop/hackathons/rc-models/sam3 \
      --per-task 20 --out ~/Desktop/hackathons/rc-data/bench/sam3.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import CAMERAS, DEFAULT_ROOT, frames, load_labels  # noqa: E402

PROMPTS = {"bolt": "bolt", "nut": "hex nut", "washer": "washer"}


def match(pred_masks: np.ndarray, gt: np.ndarray, insts: list[dict], category: str, iou_min: float):
    """Classify each predicted mask; return (kinds, covered GT inst ids)."""
    kinds, covered = [], set()
    fixture = gt == 1
    for pm in pred_masks:
        area = int(pm.sum())
        if area == 0:
            continue
        best, best_iou = None, 0.0
        for g in insts:
            gm = gt == g["inst"]
            inter = int(np.logical_and(pm, gm).sum())
            if inter:
                iou = inter / float(area + g["px"] - inter)
                if iou > best_iou:
                    best, best_iou = g, iou
        if best is not None and best_iou >= iou_min:
            if best["category"] == category:
                kinds.append("tp")
                covered.add(best["inst"])
            else:
                kinds.append("confused")
        elif np.logical_and(pm, fixture).sum() >= 0.5 * area:
            kinds.append("fp_fixture")
        else:
            kinds.append("fp_other")
    return kinds, covered


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.path.expanduser("~/Desktop/hackathons/rc-models/sam3"))
    ap.add_argument("--data", default=str(DEFAULT_ROOT))
    ap.add_argument("--per-task", type=int, default=20)
    ap.add_argument("--cameras", default=",".join(CAMERAS))
    ap.add_argument("--threshold", type=float, default=0.4)
    ap.add_argument("--iou", type=float, default=0.4)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--dtype", default="float32", choices=("float32", "bfloat16", "float16"))
    ap.add_argument("--int8", action="store_true", help="bitsandbytes 8-bit weights (CUDA only)")
    ap.add_argument("--overlays", type=int, default=6, help="save this many overlay images")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    import torch
    from PIL import Image, ImageDraw
    from transformers import Sam3Model, Sam3Processor

    root = Path(os.path.expanduser(a.data))
    out = Path(os.path.expanduser(a.out))
    out.parent.mkdir(parents=True, exist_ok=True)
    ov_dir = out.with_suffix("")
    ov_dir.mkdir(exist_ok=True)

    rows = []
    for task in ("bolt_to_tray", "bolt_and_nut_to_fixture"):
        rows += load_labels(root, "test", (task,))[: a.per_task]
    fr = frames(rows, tuple(a.cameras.split(",")), root)

    dev = torch.device(a.device if (a.device != "mps" or torch.backends.mps.is_available()) else "cpu")
    t0 = time.time()
    proc = Sam3Processor.from_pretrained(a.model)
    dtype = getattr(torch, a.dtype)
    if a.int8:  # bitsandbytes 8-bit linear layers (CUDA only); non-linear layers stay in `dtype`
        from transformers import BitsAndBytesConfig
        model = Sam3Model.from_pretrained(a.model, use_safetensors=True, dtype=dtype, device_map={"": 0},
                                          quantization_config=BitsAndBytesConfig(load_in_8bit=True)).eval()
    else:
        model = Sam3Model.from_pretrained(a.model, use_safetensors=True, dtype=dtype).to(dev).eval()
    if dev.type == "cuda":
        torch.cuda.synchronize()
    gpu_mem_gb = round(torch.cuda.memory_allocated() / 1e9, 2) if dev.type == "cuda" else None
    load_s = time.time() - t0
    print(f"loaded on {dev} in {load_s:.1f}s; {len(fr)} frames", flush=True)

    text = {}
    with torch.no_grad():
        for cat, prompt in PROMPTS.items():
            ti = proc(text=prompt, return_tensors="pt").to(dev)
            text[cat] = (ti["input_ids"], ti["attention_mask"])

    tally = defaultdict(Counter)  # key -> counts
    times, per_frame = [], []
    for k, f in enumerate(fr):
        img = f.image
        gt = f.mask
        insts = f.instances()
        t = time.time()
        with torch.no_grad():
            inp = proc(images=Image.fromarray(img), return_tensors="pt").to(dev)
            inp["pixel_values"] = inp["pixel_values"].to(dtype)
            vis = model.get_vision_features(pixel_values=inp["pixel_values"])
            preds = {}
            for cat, (ids, att) in text.items():
                o = model(vision_embeds=vis, input_ids=ids, attention_mask=att)
                r = proc.post_process_instance_segmentation(
                    o, threshold=a.threshold, mask_threshold=0.5, target_sizes=inp["original_sizes"].tolist())[0]
                preds[cat] = (r["masks"].cpu().numpy().astype(bool), r["scores"].float().cpu().numpy())
        if dev.type == "mps":
            torch.mps.synchronize()
        elif dev.type == "cuda":
            torch.cuda.synchronize()
        dt = time.time() - t
        times.append(dt)

        rec = {"id": f.label["id"], "camera": f.camera, "seconds": round(dt, 2), "prompts": {}}
        for cat, (pm, sc) in preds.items():
            kinds, covered = match(pm, gt, insts, cat, a.iou)
            for key in ("all", f"cam:{f.camera}", f"task:{f.label['task']}"):
                tally[(key, cat)].update(kinds)
                for g in insts:
                    if g["category"] == cat:
                        tally[(key, cat)][f"gt_{g['role']}"] += 1
                        tally[(key, cat)][f"hit_{g['role']}"] += g["inst"] in covered
            rec["prompts"][cat] = {"kinds": kinds, "scores": [round(float(s), 3) for s in sc]}
        per_frame.append(rec)

        if k < a.overlays:
            im = Image.fromarray(img)
            over = np.asarray(im).copy()
            colours = {"bolt": (255, 0, 0), "nut": (0, 255, 0), "washer": (255, 255, 0)}
            for cat, (pm, sc) in preds.items():
                for m_ in pm:
                    over[m_] = (0.45 * over[m_] + 0.55 * np.array(colours[cat])).astype(np.uint8)
            im2 = Image.fromarray(over)
            d = ImageDraw.Draw(im2)
            for cat, info in rec["prompts"].items():
                d.text((5, 5 + 12 * list(PROMPTS).index(cat)), f"{cat}: {info['kinds']}", fill=colours[cat])
            im2.save(ov_dir / f"{f.label['id']}__{f.camera}.jpg", quality=90)
        if (k + 1) % 10 == 0:
            print(f"{k + 1}/{len(fr)} frames, {np.mean(times):.2f}s/frame (3 prompts)", flush=True)

    summary = {}
    for (key, cat), c in sorted(tally.items()):
        preds_n = c["tp"] + c["confused"] + c["fp_fixture"] + c["fp_other"]
        summary.setdefault(key, {})[cat] = {
            "precision": round(c["tp"] / preds_n, 3) if preds_n else None,
            "precision_fixture_masked": (round(c["tp"] / (preds_n - c["fp_fixture"]), 3)
                                         if preds_n - c["fp_fixture"] else None),
            "recall_task": round(c["hit_task"] / c["gt_task"], 3) if c["gt_task"] else None,
            "recall_clutter": round(c["hit_clutter"] / c["gt_clutter"], 3) if c["gt_clutter"] else None,
            **{k_: c[k_] for k_ in ("tp", "confused", "fp_fixture", "fp_other", "gt_task", "gt_clutter")}}
    result = {"model": a.model, "device": str(dev), "dtype": a.dtype, "int8": a.int8, "gpu_mem_gb": gpu_mem_gb,
              "gpu": torch.cuda.get_device_name(0) if dev.type == "cuda" else None, "load_seconds": round(load_s, 1), "frames": len(fr),
              "seconds_per_frame_median": round(float(np.median(times[1:] or times)), 3), "threshold": a.threshold,
              "iou": a.iou, "summary": summary, "per_frame": per_frame}
    out.write_text(json.dumps(result, indent=1))
    print(json.dumps({k: v for k, v in result.items() if k != "per_frame"}, indent=1))


if __name__ == "__main__":
    main()
