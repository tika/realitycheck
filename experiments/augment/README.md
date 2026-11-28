# Train-only image overlays for the real screw demos

Pilot for [the pinned 90-episode LeRobot v3 dataset](https://huggingface.co/datasets/w3joe/reality-check-dataset/tree/39a058fa0a71ab0ae60dbdc14a83bab9e4964551), not synthetic simulation data. We reproduce the Noise/Dust seed-0, task-stratified 20% split and check it against the source task metadata. The 18 [held-out IDs](https://github.com/tika/realitycheck/blob/113ce2c/experiments/noise/public_runs/training.json#L9-L29) are rejected before dispatch. Source data, metadata and MP4 shards must match `source_sha256.json` (Hugging Face LFS hashes or SHA-256 of the exact pinned non-LFS bytes). Do not trim or re-encode the source shards.

Each (episode, variant, camera) has an independent seed. Except for smooth shake, parameters are constant over the episode:

| Effect | Range |
| --- | --- |
| Wobble | Side cameras only: constant ±22 px/axis and ±2° per episode. Optional `--shake` adds a ±1.5 px/axis, ±0.45°, 0.25–0.75 Hz sine. Reflected edges at 640×360; no flips. The hand-mounted wrist view gets no geometric warp. |
| Lighting | Brightness ×0.87–1.13, gamma 0.88–1.12, gentle gradient up to ±7% per axis and up to 10% radial vignette |
| Colour | Hue ±6°, saturation ×0.85–1.15, RGB white balance gains ×0.92–1.08 |
| Blur/compression | Gaussian σ 0–0.65 px (skipped below 0.2 px), JPEG quality 83–95, then H.264 MP4 |

The side-camera mapping approximates the simulator’s public ±15 mm and ±1.5° tripod jitter. At about 0.6–0.8 m depth and 500 px focal length, 15 mm gives roughly 9–13 px of translation and 1.5° of camera rotation about 13 px of image motion near the center. The wider 22 px/2° range is an approximation, not a 3D re-render or a model of parallax.

Each output folder is an **episode overlay**, not a standalone LeRobot dataset. It contains unchanged source Parquet rows and one 20 Hz, 640×360 H.264 MP4 per camera. The manifest maps pinned source shard offsets to local videos and records parameters and output checksums. Each source frame timestamp is checked against the corresponding row. Join on original episode ID and row frame index; keep originals for validation and treat variants as alternative views rather than independent trajectories. Repeating the same command checks and reuses finished overlays, fills missing variants, and rejects a mismatched existing copy.

For targeted visual comparisons use `--preset light_dark` or `light_bright` (±1 EV in linear light), or `--preset fixture_tint` (constant slight hue and saturation change on a cyan hue mask grown into adjacent shadowed faces). Fixed presets default to one variant per episode and reject more; use separate output directories. Each manifest records the frame total and empty fixture-mask count per camera (`null` when the mask wasn't used); the runner warns about any empty masks. The mask is a colour heuristic, not ground-truth segmentation; inspect other clips before using it.

## Local, from the repository root

Requires Python (3.11 recommended), FFmpeg 5.1 or newer with libx264 and `-fps_mode` support, and FFprobe. Put the pinned dataset's `data/`, `meta/` and requested `videos/` shards in a local directory.

```sh
python -m pip install -r experiments/augment/requirements.txt
python experiments/augment/pipeline.py --source /path/to/source --output /path/to/pilot \
  --episodes 0 3 5 6 --variants 3 --seed 42 --workers 4
python experiments/augment/verify_pilot.py --source /path/to/source --output /path/to/pilot \
  --episode 0 --frame 40 --grid /path/to/grid.png
python experiments/augment/preview_presets.py --source /path/to/source \
  --episode 3 --frame 40 --output /path/to/preset-grid.png
python -m unittest discover -s experiments/augment -v
```

## Modal, opt-in

With an authorized workspace and a pre-staged `realitycheck-demo-image-aug` Volume (`source/` contains the full pinned `meta/info.json`, `meta/tasks.parquet` and episode metadata, plus the unmodified data and video shards referenced by requested episodes), the same jobs run on CPU workers and write to `outputs/pilot/`. Do not stage the repo or local credentials to the Volume. Four runtime files under `experiments/augment/` are mounted individually; Modal implicit source inclusion is disabled.

```sh
python -m pip install -r experiments/augment/requirements.txt "modal>=1.0,<2"
# Local-only plan: no Modal run, credentials, upload or billing.
python experiments/augment/modal_runner.py --episodes 0,3,5,6 --variants 3 --seed 42
# Cloud command, only after workspace/Volume authorization:
modal run experiments/augment/modal_runner.py --episodes 0,3,5,6 --variants 3 --seed 42 --output-dir pilot
```
