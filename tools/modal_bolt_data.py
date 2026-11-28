"""Render the bolt specialist's wrist survey dataset on Modal CPU containers (experiments/bolt_spec/scenes.py).

  ~/Desktop/hackathons/rc-venv/bin/modal run tools/modal_bolt_data.py --first 0 --jobs 240 --per 4 --seeds 30 \
      --out ~/Desktop/hackathons/rc-data/bolt_spec/train
  (--practice stand_24 renders that practice task as is, for held-out checks)
"""
from __future__ import annotations

import io
import os
import tarfile
from pathlib import Path

import modal

REPO = Path(__file__).resolve().parents[1]
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
PROFILE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/wide_profile"))
PRACTICE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"))

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libglvnd0")
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "scipy==1.18.1",
                 "opencv-python-headless==4.13.0.92")
    .env({"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa", "OMP_NUM_THREADS": "1"})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "policy" / "rc_v1"), "/repo/policy/rc_v1", ignore=["__pycache__"])
    .add_local_file(str(REPO / "policy" / "__init__.py"), "/repo/policy/__init__.py")
    .add_local_dir(str(REPO / "experiments" / "bolt_spec"), "/repo/experiments/bolt_spec", ignore=["__pycache__"])
    .add_local_dir(str(PROFILE), "/profile")
    .add_local_dir(str(PRACTICE), "/practice")
)
app = modal.App("rc-bolt-spec-data", image=image)
vol = modal.Volume.from_name("rc-bolt-spec", create_if_missing=True)


@app.function(cpu=2, memory=6144, timeout=1800, volumes={"/vol": vol})
def render(first: int, jobs: int, seeds: int, practice: str = "", split: str = "train", back: bool = False) -> bytes:
    import shutil
    import sys
    sys.path[:0] = ["/repo", "/engine"]
    from experiments.bolt_spec.scenes import record
    import tempfile
    out = Path(tempfile.mkdtemp())   # a fresh directory per call: Modal reuses containers across inputs
    record(out, first, jobs, seeds, "/profile", practice=practice or None, practice_dir="/practice")
    dest = Path("/vol") / split
    dest.mkdir(parents=True, exist_ok=True)
    for f in out.iterdir():
        shutil.copy(f, dest / f.name)
    vol.commit()
    if not back:
        return b""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for f in sorted(out.iterdir()):
            tar.add(str(f), arcname=f.name)
    return buf.getvalue()


@app.local_entrypoint()
def main(first: int = 0, jobs: int = 8, per: int = 2, seeds: int = 20, out: str = "", practice: str = "",
         split: str = "train"):
    dest = Path(os.path.expanduser(out)) if out else None
    starts = list(range(first, first + jobs, per))
    n = 0
    for res in render.starmap([(s, min(per, first + jobs - s), seeds, practice, split, dest is not None)
                               for s in starts], return_exceptions=True):
        if isinstance(res, Exception):
            print("container failed:", repr(res)[:300])
            continue
        n += 1
        if dest is None:
            continue
        dest.mkdir(parents=True, exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(res)) as tar:
            tar.extractall(dest)
    print(f"{n}/{len(starts)} containers -> {dest}")
