# Train-only image overlays for the real screw demos

Pilot for [the pinned 90-episode LeRobot v3 dataset](https://huggingface.co/datasets/w3joe/reality-check-dataset/tree/39a058fa0a71ab0ae60dbdc14a83bab9e4964551), not synthetic simulation data. The 18 [Noise/Dust held-out IDs](https://github.com/tika/realitycheck/blob/113ce2c/experiments/noise/public_runs/training.json#L9-L29) are rejected before dispatch. Use only the remaining IDs for training. Do not change task labels, arm/gripper actions, proprioception, camera names, frame indices or timestamps.

Each (episode, variant, camera) has an independent seed. Except for smooth shake, parameters are constant over the episode:

| Effect | Range |
| --- | --- |
| Wobble | Anchor ±3 px/axis and ±1°; shake ±1.5 px/axis and ±0.45°, 0.25–0.75 Hz sine; reflected edges at 640×360; no flips |
| Lighting | Brightness ×0.87–1.13, gamma 0.88–1.12, gentle gradient up to ±7% per axis and up to 10% radial vignette |
| Colour | Hue ±6°, saturation ×0.85–1.15, RGB white balance gains ×0.92–1.08 |
| Blur/compression | Gaussian σ 0–0.65 px (skipped below 0.2 px), JPEG quality 83–95, then H.264 MP4 |

Each output folder is an **episode overlay**, not a separate dataset to open with stock LeRobot. It contains unchanged source Parquet rows and one 20 Hz, 640×360 H.264 MP4 per original camera name. The manifest maps source shard offsets to local videos, which start at frame zero. Join on the original episode ID and row frame index, not on a new dataset index; keep originals for validation and treat variants as alternative views of a training episode, not independent trajectories. Source MP4s and Parquet are never modified.

## Local, from the repository root

Requires Python 3.11 recommended, FFmpeg with libx264, and FFprobe. Put the pinned dataset's `data/`, `meta/` and requested `videos/` shards in a local directory.

```sh
python -m pip install -r experiments/augment/requirements.txt
python experiments/augment/pipeline.py --source /path/to/source --output /path/to/pilot \
  --episodes 0 3 5 6 --variants 3 --seed 42 --workers 4
python experiments/augment/verify_pilot.py --source /path/to/source --output /path/to/pilot \
  --episode 0 --frame 40 --grid /path/to/grid.png
python -m unittest discover -s experiments/augment -v
```

## Modal, opt-in

With an authorized workspace and a pre-staged `realitycheck-demo-image-aug` Volume (`source/` is the pinned LeRobot tree), the same jobs run one per CPU container and write to `outputs/pilot/` on that Volume. Do not stage the repo or local credentials to the Volume. Build inputs are explicitly limited to the two runtime Python files and their requirements under `experiments/augment/`; Modal implicit source inclusion is disabled.

```sh
python -m pip install "modal>=1.0,<2"
# Local-only plan: no Modal run, credentials, upload or billing.
python experiments/augment/modal_runner.py --episodes 0,3,5,6 --variants 3 --seed 42
# Cloud command, only after workspace/Volume authorization:
modal run experiments/augment/modal_runner.py --episodes 0,3,5,6 --variants 3 --seed 42 --output-dir pilot
```
