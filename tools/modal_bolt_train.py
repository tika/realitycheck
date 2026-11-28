"""Train the bolt specialist on Modal (L4) from the rc-bolt-spec volume (tools/modal_bolt_data.py).

  ~/Desktop/hackathons/rc-venv/bin/modal run tools/modal_bolt_train.py --epochs 14 --name v1
Writes ~/Desktop/hackathons/rc-weights-bolt/bolt_spec/bolt_spec.pt and ~/Desktop/hackathons/rc-data/bolt_spec/<name>-val.json
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import modal

REPO = Path(__file__).resolve().parents[1]
GPU = os.environ.get("RC_TRAIN_GPU", "L40S,L4,A10G,A100-40GB").split(",")   # first free of these
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", "numpy==2.2.6", "pillow==13.0.0")
    .add_local_dir(str(REPO / "policy" / "rc_v1"), "/repo/policy/rc_v1", ignore=["__pycache__"])
    .add_local_file(str(REPO / "policy" / "__init__.py"), "/repo/policy/__init__.py")
    .add_local_dir(str(REPO / "experiments" / "bolt_spec"), "/repo/experiments/bolt_spec", ignore=["__pycache__"])
)
cpu_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libgl1", "libglib2.0-0")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .env({"YOLO_OFFLINE": "1", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2"})
    .add_local_dir(str(Path(os.path.expanduser("~/Desktop/hackathons/rc-weights-2148/rc_v1"))), "/weights/rc_v1")
    .add_local_dir(str(REPO / "policy" / "rc_v1"), "/repo/policy/rc_v1", ignore=["__pycache__"])
    .add_local_file(str(REPO / "policy" / "__init__.py"), "/repo/policy/__init__.py")
    .add_local_dir(str(REPO / "experiments" / "bolt_spec"), "/repo/experiments/bolt_spec", ignore=["__pycache__"])
)
ENGINE = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
data_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libglvnd0")
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "scipy==1.18.1",
                 "opencv-python-headless==4.13.0.92")
    .env({"MUJOCO_GL": "osmesa", "PYOPENGL_PLATFORM": "osmesa", "OMP_NUM_THREADS": "1"})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "policy" / "rc_v1"), "/repo/policy/rc_v1", ignore=["__pycache__"])
    .add_local_file(str(REPO / "policy" / "__init__.py"), "/repo/policy/__init__.py")
    .add_local_dir(str(REPO / "experiments" / "bolt_spec"), "/repo/experiments/bolt_spec", ignore=["__pycache__"])
    .add_local_dir(os.path.expanduser("~/Desktop/hackathons/rc-data/wide_profile"), "/profile")
    .add_local_dir(os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"), "/practice")
)
app = modal.App("rc-bolt-spec-train", image=image)
vol = modal.Volume.from_name("rc-bolt-spec", create_if_missing=True)


@app.function(image=data_image, cpu=2, memory=6144, timeout=1800)
def render_tar(first: int, jobs: int, seeds: int, practice: str = "") -> bytes:
    """scenes.record into the container's disk, returned as one tar (a volume serves 25k small files slowly)."""
    import io
    import sys
    import tarfile
    sys.path[:0] = ["/repo", "/engine"]
    from experiments.bolt_spec.scenes import record
    import tempfile
    out = Path(tempfile.mkdtemp())   # a fresh directory per call: Modal reuses containers across inputs
    record(out, first, jobs, seeds, "/profile", practice=practice or None, practice_dir="/practice")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for f in sorted(out.iterdir()):
            tar.add(str(f), arcname=f.name)
    return buf.getvalue()


def _fetch(dest: Path, args: list) -> None:
    import io
    import tarfile
    dest.mkdir(parents=True, exist_ok=True)
    for res in render_tar.starmap(args, return_exceptions=True):
        if isinstance(res, Exception):
            print("render failed:", repr(res)[:200], flush=True)
            continue
        with tarfile.open(fileobj=io.BytesIO(res)) as tar:
            tar.extractall(dest)


PRACTICE_SETS = ("stand_16", "stand_24", "stand_30", "bore_24", "bore_30", "pair_16_30_any", "pair_24_36_any",
                 "tray_30_leaning")


@app.function(gpu=GPU, cpu=4, memory=16384, timeout=3600, volumes={"/vol": vol})
def train(epochs: int, name: str, extra_val: str = "practice"):
    import sys
    sys.path[:0] = ["/repo"]
    import torch
    from experiments.bolt_spec import train as T
    import time
    t0 = time.time()
    # the same views as tools/modal_bolt_data.py rendered (same job seeds), straight to this container's disk
    _fetch(Path("/tmp/train"), [(s, 3, 30, "") for s in range(0, 360, 3)])
    _fetch(Path("/tmp/val"), [(s, 1, 30, "") for s in range(10000, 10032)])
    _fetch(Path("/tmp/practice"), [(60, 1, 40, t) for t in PRACTICE_SETS])
    print(f"rendered in {time.time() - t0:.0f}s", flush=True)
    out = Path(f"/vol/models/{name}.pt")
    out.parent.mkdir(parents=True, exist_ok=True)
    summ, res = T.main(Path("/tmp/train"), Path("/tmp/val"), out, epochs, workers=5)
    extra = {}
    if extra_val:
        net = T.B.build_net(False).cuda()
        net.load_state_dict(torch.load(out, weights_only=True)["model"])
        rows = T.load_rows(Path("/tmp/practice"))
        res2 = T.evaluate(net, rows, Path("/tmp/practice"), "cuda", torch)
        extra = {"summary": T.summarize(res2), "rows": res2}
        for task in sorted({r["stem"].rsplit("-", 2)[0] for r in res2}):
            extra.setdefault("per_task", {})[task] = T.summarize([r for r in res2 if r["stem"].startswith(task + "-")])
    vol.commit()
    return out.read_bytes(), summ, res, extra


@app.function(image=cpu_image, cpu=16, memory=32768, timeout=5400, volumes={"/vol": vol})
def train_cpu(epochs: int, name: str, extra_val: str = "practice"):
    """The same training on CPU (the workspace's GPUs were all taken by evaluations)."""
    import sys
    sys.path[:0] = ["/repo"]
    import torch
    torch.set_num_threads(12)
    from experiments.bolt_spec import train as T
    out = Path(f"/vol/models/{name}.pt")
    out.parent.mkdir(parents=True, exist_ok=True)
    summ, res = T.main(Path("/vol/train"), Path("/vol/val"), out, epochs, batch=64, device="cpu", workers=6)
    vol.commit()
    return out.read_bytes(), summ, res, {}


@app.local_entrypoint()
def main_cpu(epochs: int = 5, name: str = "v1cpu"):
    w, summ, res, extra = train_cpu.remote(epochs, name)
    wd = Path(os.path.expanduser("~/Desktop/hackathons/rc-weights-bolt/bolt_spec"))
    wd.mkdir(parents=True, exist_ok=True)
    (wd / f"{name}.pt").write_bytes(w)
    od = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/bolt_spec"))
    (od / f"{name}-val.json").write_text(json.dumps({"summary": summ, "rows": res}, indent=1))
    print(json.dumps(summ, indent=1))


@app.function(image=cpu_image, cpu=2, memory=6144, timeout=3600, volumes={"/vol": vol})
def compare_shard(split: str, model: str, shard: int, shards: int, every: int = 1) -> list:
    """P1, net+rule and the specialist on one shard of a held-out split (experiments/bolt_spec/compare.py)."""
    import sys
    sys.path[:0] = ["/repo"]
    import torch
    torch.set_num_threads(2)
    from experiments.bolt_spec import compare as C
    return C.run([f"/vol/{split}"], f"/vol/models/{model}.pt", "/weights/rc_v1", None, every=every,
                 shard=(shard, shards))


@app.local_entrypoint()
def compare(split: str = "practice", model: str = "v1", shards: int = 40, every: int = 1):
    import sys
    sys.path[:0] = [str(REPO)]
    from experiments.bolt_spec.compare import summarize
    rows = []
    for res in compare_shard.starmap([(split, model, i, shards, every) for i in range(shards)], return_exceptions=True):
        if isinstance(res, Exception):
            print("shard failed:", repr(res)[:300])
            continue
        rows += res
    s = summarize(rows)
    od = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/bolt_spec"))
    (od / f"cmp_{split}_{model}.json").write_text(json.dumps({"summary": s, "rows": rows}, indent=1))
    print(json.dumps(s["all"], indent=1))


@app.local_entrypoint()
def main(epochs: int = 14, name: str = "v1"):
    w, summ, res, extra = train.remote(epochs, name)
    wd = Path(os.path.expanduser("~/Desktop/hackathons/rc-weights-bolt/bolt_spec"))
    wd.mkdir(parents=True, exist_ok=True)
    (wd / "bolt_spec.pt").write_bytes(w)
    od = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/bolt_spec"))
    (od / f"{name}-val.json").write_text(json.dumps({"summary": summ, "rows": res}, indent=1))
    (od / f"{name}-practice.json").write_text(json.dumps(extra, indent=1))
    print(json.dumps(summ, indent=1))
    print(json.dumps(extra.get("summary"), indent=1))
    print(json.dumps({k: {kk: v.get(kk) for kk in ("n_valid", "size_acc", "pose_acc", "head_mm", "mid_xy_mm")}
                      for k, v in extra.get("per_task", {}).items()}, indent=1))
