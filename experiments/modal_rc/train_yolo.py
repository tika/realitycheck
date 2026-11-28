from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from modal_rc.common import WORKSPACE_DIR, app, image, volume

DATASET_YAML = Path(WORKSPACE_DIR) / "datasets" / "rc_parts_seg" / "data.yaml"
MODEL_OUT_DIR = Path(WORKSPACE_DIR) / "models" / "rc_yolo_seg"


@app.function(image=image, gpu="L40S", volumes={WORKSPACE_DIR: volume}, timeout=3600)
def train_yolo_seg(
    base_model: str = "yolo11s-seg.pt",
    epochs: int = 40,
    imgsz: int = 640,
    batch: int = 32,
    run_name: str = "rc_yolo11s_seg",
) -> dict[str, Any]:
    import torch
    from ultralytics import YOLO

    if not DATASET_YAML.is_file():
        raise FileNotFoundError(
            f"{DATASET_YAML} not found. Run `modal run modal_rc/datagen.py` first."
        )

    MODEL_OUT_DIR.mkdir(parents=True, exist_ok=True)
    model = YOLO(base_model)
    results = model.train(
        data=str(DATASET_YAML),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device=0 if torch.cuda.is_available() else "cpu",
        workers=4,
        project=str(MODEL_OUT_DIR),
        name=run_name,
        exist_ok=True,
        # Color/brightness jitter helps sim-to-real transfer onto real UR12e cell
        hsv_h=0.015,
        hsv_s=0.4,
        hsv_v=0.4,
        degrees=10.0,
        translate=0.1,
        scale=0.3,
        fliplr=0.0,  # preserve left/right fixture geometry
        mosaic=0.5,
        close_mosaic=10,
        patience=15,
        amp=True,
    )

    best_pt = MODEL_OUT_DIR / run_name / "weights" / "best.pt"
    # Quick latency benchmark on 640x360 frame
    bench_model = YOLO(str(best_pt))
    import numpy as np

    dummy = np.zeros((360, 640, 3), dtype=np.uint8)
    for _ in range(5):
        bench_model.predict(dummy, imgsz=imgsz, verbose=False)
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    iters = 50
    for _ in range(iters):
        bench_model.predict(dummy, imgsz=imgsz, verbose=False)
    torch.cuda.synchronize()
    ms_per_frame = (time.perf_counter() - t0) * 1000.0 / iters

    volume.commit()
    return {
        "best_pt": str(best_pt),
        "ms_per_frame": round(ms_per_frame, 2),
        "metrics": {k: float(v) for k, v in (results.results_dict or {}).items()},
    }


@app.local_entrypoint()
def train_yolo_main(
    base_model: str = "yolo11s-seg.pt",
    epochs: int = 40,
    batch: int = 32,
    run_name: str = "rc_yolo11s_seg",
) -> None:
    res = train_yolo_seg.remote(
        base_model=base_model,
        epochs=epochs,
        batch=batch,
        run_name=run_name,
    )
    print("Training complete:")
    for k, v in res.items():
        print(f"  {k}: {v}")
