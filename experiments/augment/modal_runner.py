"""Optional CPU fan-out; importing and planning do not invoke Modal."""

import argparse
from dataclasses import asdict
import os
from pathlib import Path

import modal

HERE = Path(__file__).absolute().parent.resolve()
BUILD_FILES = ("modal_runner.py", "pipeline.py", "requirements.txt", "source_sha256.json")
RUNTIME_FILES = {name: (HERE / name).resolve(strict=True) for name in BUILD_FILES}
if any(not path.is_file() or not path.is_relative_to(HERE) for path in RUNTIME_FILES.values()):
    raise ValueError("Modal runtime files must resolve inside the augmentation directory")

if __package__:
    from .pipeline import PRESETS, Job, augment, child_path, jobs
else:
    from pipeline import PRESETS, Job, augment, child_path, jobs


MOUNT = Path("/data")
app = modal.App("realitycheck-demo-image-aug")
volume = modal.Volume.from_name("realitycheck-demo-image-aug")
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg")
    .pip_install_from_requirements(str(RUNTIME_FILES["requirements.txt"]))
    .env({"PYTHONPATH": "/root/augment"})
)
for name, path in RUNTIME_FILES.items():
    image = image.add_local_file(path, f"/root/augment/{name}")


def plan(episodes, variants, seed, preset=None, shake=False):
    return jobs([int(episode) for episode in episodes.split(",")], variants, seed, preset, shake)


def output_destination(mount, output_dir):
    root = (mount / "outputs").resolve()
    return child_path(root, output_dir)


@app.function(image=image, cpu=2, memory=2048, timeout=900, volumes={str(MOUNT): volume}, include_source=False)
def run_job(spec):
    job, output_dir = spec
    destination = output_destination(MOUNT, output_dir)
    path = augment(MOUNT / "source", destination, Job(**job))
    volume.commit()
    return path, os.environ["MODAL_TASK_ID"]


@app.local_entrypoint()
def main(episodes: str, output_dir: str, variants: int | None = None, seed: int = 0, preset: str = "", shake: bool = False):
    planned = plan(episodes, variants, seed, preset or None, shake)
    workers = set()
    for path, worker in run_job.map((asdict(job), output_dir) for job in planned):
        workers.add(worker)
        print(path)
    print(f"{len(planned)} variants completed on {len(workers)} worker containers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", required=True)
    parser.add_argument("--variants", type=int, help="Variants per episode (default: 3, or 1 with a preset)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--preset", choices=PRESETS)
    parser.add_argument("--shake", action="store_true")
    args = parser.parse_args()
    for job in plan(args.episodes, args.variants, args.seed, args.preset, args.shake):
        print(job)
