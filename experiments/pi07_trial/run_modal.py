"""Run the public low-level reproduction and matched engine episodes on Modal."""

import json
import os
from pathlib import Path

import modal

folder = Path(__file__).resolve().parent
engine = (
    Path(
        os.environ.get(
            "RC_ENGINE_SRC", Path.home() / ".local/share/realitycheck/event-pack/engine"
        )
    )
    / "rc_engine"
)
app = modal.App("joon-pi07-realitycheck")
vol = modal.Volume.from_name("joon-pi07-rc")
renderer = os.environ.get("RC_RENDERER", "egl")
image = (
    modal.Image.from_registry("pytorch/pytorch:2.11.0-cuda12.8-cudnn9-runtime")
    .apt_install(
        "libegl1",
        "libgl1",
        "libglx-mesa0",
        "libgl1-mesa-dri",
        "libosmesa6",
        "libglib2.0-0",
        "curl",
    )
    .run_commands(
        "python -m pip install --break-system-packages transformers==5.5.4 sentencepiece mujoco==4.0.1 numpy==2.4.6 pillow==13.0.0 opencv-python-headless==4.13.0.92 draccus==0.10.0 gymnasium einops termcolor accelerate num2words",
        "curl -fsSL https://codeload.github.com/wensi-ai/lerobot/tar.gz/436812bd8ee39b768c645c248c91f1330834e687 | tar xz -C /opt",
    )
    .env({"PYTHONPATH": "/opt/lerobot-436812bd8ee39b768c645c248c91f1330834e687/src"})
    .env(
        {
            "MUJOCO_GL": renderer,
            "PYOPENGL_PLATFORM": renderer,
            "NVIDIA_DRIVER_CAPABILITIES": "all",
        }
    )
    .add_local_dir(
        engine, "/root/rc_engine", ignore=["**/__pycache__/**", "**/.DS_Store"]
    )
    .add_local_file(folder / "benchmark.py", "/root/benchmark.py")
)


@app.function(
    image=image, gpu="H100", volumes={"/cache": vol}, timeout=1800, cpu=4, memory=32768
)
def run(tasks):
    from benchmark import run_episodes

    return run_episodes(tasks)


@app.local_entrypoint()
def main(seeds: str = "0,1,2,3", output: str = "results.json"):
    tasks = [
        (task, int(seed))
        for task in ("bolt_to_tray", "bolt_and_nut_to_fixture")
        for seed in seeds.split(",")
    ]
    results = run.remote(tasks)
    (folder / output).write_text(json.dumps(results, indent=2) + "\n")
