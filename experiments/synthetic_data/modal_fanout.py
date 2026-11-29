"""Run start-state shard generation on Modal CPU workers with software rendering."""
import os
from pathlib import Path
import sys
import tempfile

import modal

HERE = Path(__file__).resolve().parent
app = modal.App("joon-synthetic-starts")
volume = modal.Volume.from_name("joon-synthetic-starts", create_if_missing=True)
image = (modal.Image.debian_slim(python_version="3.11")
         .apt_install("libegl1", "libgl1", "libglx-mesa0", "libgl1-mesa-dri", "libosmesa6")
         .pip_install("mujoco==4.0.1", "numpy==2.4.6", "pillow==13.0.0", "pyopengl==3.1.10")
         .env({"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa", "RC_ENGINE_DIR": "/pack/engine",
               "RC_SAFETY_STOP": "enforce", "OPENBLAS_NUM_THREADS": "1", "LP_NUM_THREADS": "2",
               "RC_KEYPOINT_SOURCE": "/keypoints/gen.py"}))

if modal.is_local():
    engine = Path(os.environ["RC_ENGINE_DIR"]).resolve()
    keypoints = Path(os.environ["RC_KEYPOINT_SOURCE"]).resolve()
    image = (image.add_local_dir(engine / "rc_engine", "/pack/engine/rc_engine", ignore=["**/__pycache__/**", "**/.DS_Store"])
             .add_local_file(engine.parent / "PUBLISHED_FROM", "/pack/PUBLISHED_FROM")
             .add_local_file(keypoints, "/keypoints/gen.py"))
    for name in ("matrix", "generate", "start_shards", "audit_shards"):
        image = image.add_local_file(HERE / f"{name}.py", f"/code/synthetic_data/{name}.py")
    for source in sorted((HERE.parent / "es").glob("*.py")):
        image = image.add_local_file(source, "/code/es/" + source.name)


@app.function(image=image, cpu=2, memory=3072, max_containers=24, timeout=10800, retries=2,
              volumes={"/data": volume})
def shard(split, start, count):
    from shutil import copyfile
    sys.path.insert(0, "/code/synthetic_data")
    from audit_shards import audit
    from start_shards import shard_config, write_shard
    _, name = shard_config(split, start, count)
    volume.reload()
    dest = Path("/data") / name
    if dest.is_file():
        return dest.name, dest.stat().st_size
    # Build on local disk; only publish complete archives to the shared volume.
    with tempfile.TemporaryDirectory() as tmp:
        path = write_shard(split, start, count, tmp)
        audit([path])
        with tempfile.NamedTemporaryFile(dir="/data", delete=False, prefix=".upload-") as staging:
            pending = Path(staging.name)
        try:
            copyfile(path, pending)
            pending.replace(dest)
            volume.commit()
        finally:
            pending.unlink(missing_ok=True)
    return dest.name, dest.stat().st_size


@app.local_entrypoint()
def main(split: str = "train", start: int = 0, count: int = 50, shard_size: int = 128):
    if split not in ("train", "heldout-public", "heldout-wide") or start < 0 or count < 1 or start + count > 1_000_000 or shard_size < 1:
        raise ValueError("invalid split or range")
    requests = [(split, first, min(shard_size, start + count - first))
                for first in range(start, start + count, shard_size)]
    for name, size in shard.starmap(requests, order_outputs=False):
        print(f"{name}: {size:,} bytes", flush=True)
