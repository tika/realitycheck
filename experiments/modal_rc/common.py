from __future__ import annotations

from pathlib import Path
import modal

ROOT = Path(__file__).resolve().parent.parent

app = modal.App("rc-distill")

volume = modal.Volume.from_name("rc-workspace", create_if_missing=True)
WORKSPACE_DIR = "/workspace"

# Lean, fast-booting image matching rc-policy-v13's exact versions for the packages we use
# (boots in ~3s instead of ~2-3 min for the 15 GB full rc-policy:v13 image).
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install(
        "libegl1",
        "libgl1",
        "libglx-mesa0",
        "libgl1-mesa-dri",
        "libglib2.0-0",
        "libgomp1",
    )
    .uv_pip_install(
        "mujoco==4.0.1",
        "mink==1.4.0",
        "qpsolvers[daqp]",
        "ultralytics>=8.3.0",
        "opencv-python-headless",
        "pillow==13.0.0",
        "scipy",
        "av",
        "pyarrow",
    )
    .env(
        {
            "MUJOCO_GL": "egl",
            "NVIDIA_DRIVER_CAPABILITIES": "all",
            "HF_HOME": f"{WORKSPACE_DIR}/hf-cache",
            "YOLO_CONFIG_DIR": "/tmp/ultralytics",
            "MPLCONFIGDIR": "/tmp/matplotlib",
            "PYTHONPATH": "/opt/rc:/root",
            "PYTHONUNBUFFERED": "1",
        }
    )
    .add_local_dir(str(ROOT / "engine" / "rc_engine"), remote_path="/opt/rc/rc_engine")
    .add_local_dir(str(ROOT / "starter" / "rc_sdk" / "rc_sdk"), remote_path="/opt/rc/rc_sdk")
    .add_local_dir(str(ROOT / "modal_rc"), remote_path="/opt/rc/modal_rc")
)

HF_SECRET = modal.Secret.from_name("huggingface")

# Unified class taxonomy covering the fixture + all 13 kit parts (public & hidden tasks).
PART_CLASSES: tuple[str, ...] = (
    "fixture",
    "bolt_m16x50",
    "bolt_m24x70",
    "bolt_m30x100",
    "nut_m24",
    "nut_m30",
    "nut_m36",
    "washer_m33",
    "nut_m12",
    "nut_m16",
    "nut_m20",
    "washer_m12",
    "washer_m16",
    "washer_m20",
)
CLASS_TO_ID: dict[str, int] = {name: idx for idx, name in enumerate(PART_CLASSES)}
