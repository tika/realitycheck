"""Run bench_sam3.py on a Modal NVIDIA GPU: fp32, bf16 and int8 (bitsandbytes) side by side.

Uses the same test frames as the local run (the first --per-task test seeds of each public task).
Weights come from the ungated SAM 3 mirror (safetensors only) into a Modal volume, once.

Usage (from the repo root, with the Modal CLI logged in):
  RC_GPU=RTX-PRO-6000 ~/Desktop/hackathons/rc-venv/bin/modal run perception/modal_sam3.py --per-task 20
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
GPU = os.environ.get("RC_GPU", "RTX-PRO-6000")
PER_TASK = int(os.environ.get("RC_PER_TASK", "20"))
SUBSET = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_subset"))
MIRROR = "jetjodh/sam3"

if modal.is_local():  # build the small test subset that gets shipped to the container
    sys.path.insert(0, str(HERE))
    from dataset import CAMERAS, DEFAULT_ROOT, load_labels

    if SUBSET.exists():
        shutil.rmtree(SUBSET)
    (SUBSET / "images").mkdir(parents=True)
    (SUBSET / "masks").mkdir(parents=True)
    rows = []
    for task in ("bolt_to_tray", "bolt_and_nut_to_fixture"):
        rows += load_labels(DEFAULT_ROOT, "test", (task,))[:PER_TASK]
    with open(SUBSET / "labels.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
            for cam in CAMERAS:
                shutil.copy(DEFAULT_ROOT / "images" / f"{r['id']}__{cam}.jpg", SUBSET / "images")
                shutil.copy(DEFAULT_ROOT / "masks" / f"{r['id']}__{cam}.png", SUBSET / "masks")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", "transformers==5.22.2", "bitsandbytes==0.50.2",
                 "accelerate==1.16.0", "safetensors==0.8.0", "huggingface-hub==1.33.0", "numpy==2.2.6",
                 "pillow==13.0.0")
    .add_local_dir(str(HERE), "/perception", ignore=["__pycache__"])
    .add_local_dir(str(SUBSET), "/data")
)
weights = modal.Volume.from_name("rc-sam3-weights", create_if_missing=True)
app = modal.App("rc-sam3-bench", image=image)


@app.function(volumes={"/weights": weights}, timeout=1800)
def fetch() -> str:
    from huggingface_hub import snapshot_download
    dst = Path("/weights/sam3")
    if not (dst / "model.safetensors").exists():
        snapshot_download(MIRROR, local_dir=str(dst),
                          allow_patterns=["*.json", "*.txt", "model.safetensors", "LICENSE", "README.md"])
        weights.commit()
    return f"{sum(p.stat().st_size for p in dst.rglob('*') if p.is_file()) / 1e9:.2f} GB"


@app.function(gpu=GPU, volumes={"/weights": weights}, timeout=1800)
def bench(variant: str, per_task: int) -> dict:
    import subprocess
    args = {"fp32": ["--dtype", "float32"], "bf16": ["--dtype", "bfloat16"],
            "int8": ["--dtype", "float16", "--int8"]}[variant]
    out = f"/tmp/{variant}.json"
    subprocess.run([sys.executable, "/perception/bench_sam3.py", "--model", "/weights/sam3", "--data", "/data",
                    "--per-task", str(per_task), "--device", "cuda", "--overlays", "0", "--out", out, *args],
                   check=True)
    return json.loads(Path(out).read_text())


@app.local_entrypoint()
def main(per_task: int = PER_TASK, variants: str = "fp32,bf16,int8"):
    print("weights:", fetch.remote())
    names = variants.split(",")
    dest = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/bench"))
    dest.mkdir(parents=True, exist_ok=True)
    print(f"{'variant':8} {'gpu':28} {'s/frame':>8} {'mem GB':>7} {'load s':>7}  precision (raw / fixture masked), task recall")
    for name, r in zip(names, bench.map(names, kwargs={"per_task": per_task}, return_exceptions=True)):
        if isinstance(r, Exception):
            print(f"{name:8} FAILED: {r!r}")
            continue
        (dest / f"modal_sam3_{name}.json").write_text(json.dumps(r, indent=1))
        s = r["summary"]["all"]
        cats = "  ".join(f"{c}: {v['precision']}/{v['precision_fixture_masked']} r={v['recall_task']}"
                         for c, v in s.items())
        print(f"{name:8} {r['gpu'] or '':28} {r['seconds_per_frame_median']:>8} {r['gpu_mem_gb'] or '':>7} "
              f"{r['load_seconds']:>7}  {cats}")
