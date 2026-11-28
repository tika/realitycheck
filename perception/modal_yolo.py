"""Train YOLO segmentation models on the labelled sim data on a Modal GPU, then score the sealed test split.

Expects /yolo_v1.tar in the Modal volume `rc-data` (tar -chf of export_yolo.py's output, symlinks
dereferenced). Trains each requested model in its own container and copies best.pt back.

Usage (from the repo root):
  ~/Desktop/hackathons/rc-venv/bin/modal run perception/modal_yolo.py --models yolo11n-seg,yolo11s-seg --epochs 40
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import modal

GPU = os.environ.get("RC_GPU", "RTX-PRO-6000")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libgl1", "libglib2.0-0")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", "ultralytics==8.4.216", "numpy==2.2.6")
)
data = modal.Volume.from_name("rc-data")
app = modal.App("rc-yolo-train", image=image)


@app.function(gpu=GPU, volumes={"/vol": data}, timeout=3600, cpu=8, memory=32768)
def train(model_name: str, epochs: int, imgsz: int, dataset: str = "yolo_v1") -> dict:
    import subprocess
    import time

    from ultralytics import YOLO

    work = Path("/tmp/work")
    work.mkdir(exist_ok=True)
    subprocess.run(["tar", "-xf", f"/vol/{dataset}.tar", "-C", str(work)], check=True)
    root = work / dataset
    for junk in root.rglob("._*"):  # macOS AppleDouble files from a tar made on a Mac
        junk.unlink()
    yaml = root / "data.yaml"
    yaml.write_text("\n".join(f"path: {root}" if l.startswith("path:") else l for l in yaml.read_text().splitlines()) + "\n")

    t0 = time.time()
    m = YOLO(f"{model_name}.pt")
    extra = {"fliplr": 0.0} if "pose" in model_name else {}  # mirrored images would swap keypoint identities
    m.train(data=str(yaml), epochs=epochs, imgsz=imgsz, batch=32, workers=8, device=0,
            project="/tmp/runs", name=model_name, exist_ok=True, plots=False, verbose=False, **extra)
    train_s = time.time() - t0
    best = Path(f"/tmp/runs/{model_name}/weights/best.pt")
    out = Path(f"/vol/models/{model_name}_{dataset}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "best.pt").write_bytes(best.read_bytes())
    data.commit()
    tm = YOLO(str(best))
    res = tm.val(data=str(yaml), split="test", imgsz=imgsz, batch=32, device=0, plots=False, verbose=False)
    names = res.names
    per_class = {}
    if "pose" in model_name:
        res.seg = res.pose  # report keypoint mAP in the same fields
    for i, c in enumerate(res.seg.ap_class_index):
        per_class[names[int(c)]] = {"mask_mAP50": round(float(res.seg.ap50[i]), 3),
                                    "mask_mAP50_95": round(float(res.seg.ap[i]), 3),
                                    "box_mAP50": round(float(res.box.ap50[i]), 3)}
    # Inference speed on the judged-class GPU, one 640x360 frame at a time.
    import numpy as np
    from PIL import Image
    imgs = sorted((root / "images" / "test").glob("*.jpg"))[:50]
    arrs = [np.asarray(Image.open(p).convert("RGB")) for p in imgs]
    tm.predict(arrs[0], imgsz=imgsz, device=0, verbose=False)
    t = time.time()
    for a in arrs:
        tm.predict(a, imgsz=imgsz, device=0, verbose=False)
    ms = (time.time() - t) / len(arrs) * 1000
    return {"model": model_name, "dataset": dataset, "epochs": epochs, "train_minutes": round(train_s / 60, 1),
            "test_mask_mAP50": round(float(res.seg.map50), 3), "test_mask_mAP50_95": round(float(res.seg.map), 3),
            "test_box_mAP50": round(float(res.box.map50), 3), "ms_per_frame": round(ms, 1),
            "weights_mb": round(best.stat().st_size / 1e6, 1), "per_class": per_class,
            "volume_path": str(out / "best.pt")}


@app.local_entrypoint()
def main(models: str = "yolo11n-seg,yolo11s-seg", epochs: int = 40, imgsz: int = 640, dataset: str = "yolo_v1"):
    names = models.split(",")
    dest = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/bench"))
    dest.mkdir(parents=True, exist_ok=True)
    for name, r in zip(names, train.map(names, kwargs={"epochs": epochs, "imgsz": imgsz, "dataset": dataset}, return_exceptions=True)):
        if isinstance(r, Exception):
            print(f"{name}: FAILED {r!r}")
            continue
        (dest / f"modal_{name}_{dataset}.json").write_text(json.dumps(r, indent=1))
        print(json.dumps({k: v for k, v in r.items() if k != "per_class"}))
        for c, v in r["per_class"].items():
            print(f"   {c:14} mask mAP50 {v['mask_mAP50']:.3f}  mAP50-95 {v['mask_mAP50_95']:.3f}")
