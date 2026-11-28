"""Optional CPU fan-out; importing and planning do not invoke Modal."""

import argparse
from pathlib import Path

import modal

if __package__:
    from .pipeline import Job, augment, jobs
else:
    from pipeline import Job, augment, jobs


HERE = Path(__file__).resolve().parent
BUILD_FILES = {"modal_runner.py", "pipeline.py", "requirements.txt"}
MOUNT = Path("/data")
app = modal.App("realitycheck-demo-image-aug")
volume = modal.Volume.from_name("realitycheck-demo-image-aug")
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg")
    .pip_install_from_requirements(str(HERE / "requirements.txt"))
    .env({"PYTHONPATH": "/root/augment"})
    .add_local_dir(HERE, "/root/augment", ignore=lambda path: path.name not in BUILD_FILES)
)


def plan(episodes, variants, seed):
    return jobs([int(episode) for episode in episodes.split(",")], variants, seed)


@app.function(image=image, cpu=2, memory=2048, timeout=900, volumes={str(MOUNT): volume}, include_source=False)
def run_job(spec):
    episode, variant, seed, output_dir = spec
    destination = (MOUNT / "outputs" / output_dir).resolve()
    if not destination.is_relative_to(MOUNT / "outputs") or destination == MOUNT / "outputs":
        raise ValueError("Output must be a directory under /data/outputs")
    path = augment(MOUNT / "source", destination, Job(episode, variant, seed))
    volume.commit()
    return path


@app.local_entrypoint()
def main(episodes: str, output_dir: str, variants: int = 3, seed: int = 0):
    planned = plan(episodes, variants, seed)
    for path in run_job.map((job.episode, job.variant, job.seed, output_dir) for job in planned):
        print(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", required=True)
    parser.add_argument("--variants", type=int, default=3)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    for job in plan(args.episodes, args.variants, args.seed):
        print(job)
