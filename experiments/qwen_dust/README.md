# Dust on Qwen3-VL for robot grasp selection

The original Qwen3-VL 2B finished **0/8** public practice starts. After Dust training it finished **1/8**. Both used the same three-stage RGB pointing prompt and the same placement controller. The held-out grasp error across 12 requested parts went from **74.8 to 48.2 pixels** on 640×360 images. The tuned model changed 10 of the 12 final pixel selections.

The single completion was the washer on tray seed 3. It was released and at rest in the tray after 4.8 simulated seconds. The original Qwen timed out at 60 seconds on that start.

![First 4.8 simulated seconds of tray seed 3 with each model](evidence/washer-comparison.gif)

## Public starts

| Public challenge | Seed | Original score | Dust score | Replays |
| --- | ---: | ---: | ---: | --- |
| Tray | 0 | 0.00 (timeout) | 0.00 (timeout) | [Original](runs/base/astra/bolt_to_tray-0/replay.mp4) · [Dust](runs/dust/astra/bolt_to_tray-0/replay.mp4) |
| Tray | 1 | 0.00 (timeout) | 0.36 (timeout) | [Original](runs/base/astra/bolt_to_tray-1/replay.mp4) · [Dust](runs/dust/astra/bolt_to_tray-1/replay.mp4) |
| Tray | 2 | 0.00 (timeout) | 0.00 (timeout) | [Original](runs/base/astra/bolt_to_tray-2/replay.mp4) · [Dust](runs/dust/astra/bolt_to_tray-2/replay.mp4) |
| Tray | 3 | 0.00 (timeout) | 111.44 (pass) | [Original](runs/base/astra/bolt_to_tray-3/replay.mp4) · [Dust](runs/dust/astra/bolt_to_tray-3/replay.mp4) |
| Fixture | 0 | 0.00 (timeout) | 0.00 (timeout) | [Original](runs/base/repaired/bolt_and_nut_to_fixture-0/replay.mp4) · [Dust](runs/dust/repaired/bolt_and_nut_to_fixture-0/replay.mp4) |
| Fixture | 1 | 3.60 (timeout) | 3.59 (timeout) | [Original](runs/base/repaired/bolt_and_nut_to_fixture-1/replay.mp4) · [Dust](runs/dust/repaired/bolt_and_nut_to_fixture-1/replay.mp4) |
| Fixture | 2 | 2.01 (timeout) | 2.01 (timeout) | [Original](runs/base/repaired/bolt_and_nut_to_fixture-2/replay.mp4) · [Dust](runs/dust/repaired/bolt_and_nut_to_fixture-2/replay.mp4) |
| Fixture | 3 | 1.64 (timeout) | 1.64 (timeout) | [Original](runs/base/repaired/bolt_and_nut_to_fixture-3/replay.mp4) · [Dust](runs/dust/repaired/bolt_and_nut_to_fixture-3/replay.mp4) |

[Per-start scores](scores.csv) · [Pixel errors](evidence/pointing.json) · [Original decisions](evidence/base/decoding.json) · [Dust decisions](evidence/dust/decoding.json) · [Checkpoint selection](evidence/training.json)

A fresh simulator reset reproduced all 18,096 saved actions, the joint positions after every action, and all 16 terminal scores. All 4,540 video frames decoded successfully. [Replay lengths and hashes](evidence/replay-checks.csv)

## Where it pointed

Dust moved closer to the part center on 8 targets, farther away on 2, and selected the same pixel on 2. Median error changed from 85.6 to 27.4 pixels. On every fixture start, when asked for the small bolt, the tuned model aimed within 19 pixels of the nut and at least 81 pixels away from the bolt.

![Original and trained model selections and projected part centers on every test target](evidence/pointing.jpg)

| Target | Count | Original mean error | Dust mean error |
| --- | ---: | ---: | ---: |
| Washer | 2 | 48.0 px | 14.0 px |
| Bolt | 2 | 69.5 px | 62.1 px |
| Nut | 4 | 69.5 px | 11.2 px |
| Small bolt | 4 | 96.0 px | 95.4 px |

## What changed inside Qwen

The local model is the 4-bit MLX checkpoint `mlx-community/Qwen3-VL-2B-Instruct-4bit` at revision `9c4f5209e57b31f4b9dfba735de3fb983739c9cc`. For each target, Qwen chooses one of sixteen lettered cells, zooms into that cell, and repeats twice. The center of its third cell becomes the grasp target. Original and trained variants both select the most likely letter from Qwen’s native logits. Side-camera calibration, grasp height, orientation, seating and recovery come from the existing privileged controller. After an initial failed grasp, its recovery can use true part poses, so the per-target pixel errors provide a separate measure of Qwen’s own contribution.

Seeds 100–119 of each public task supplied 60 training targets. Seeds 200–203 supplied 12 validation targets. The model saw RGB and the name of the target. During training the simulator provided the projected center and hence the correct next grid cell. Training and validation use the correct crop from the preceding round. Test decoding on public seeds 0–3 follows each model’s own choices from the first cell onward. The eight public starts have been used earlier to develop the robot controller.

The trainer jitters the 16 candidate logits 64 times with Gaussian noise (σ = 0.10), scores each draw by its change in cross-entropy, and uses centered rewards to estimate an output error. It maps that error back through the fixed letter embeddings and cached final activations to update the multiplicative gains on Qwen's final RMSNorm. Adam trains the gains for 40 epochs. The checkpoint with lowest validation cross-entropy was epoch **28**. Validation next-cell accuracy, with correct preceding crops supplied, changed from **19.4% to 33.3%**. For the test, Qwen runs each image again with the selected layer weights. This is a single-layer adaptation of the Noise/Dust perturbation method. [Upstream Dust code](https://github.com/qlabs-eng/noise/blob/fbd6ed5deac1ce7e88b709c3bd74cfc656cdef0c/train/val/dust.py)

For scale, always aiming at the median training location for each part type, with no image input, gives **38.4 px** mean error on these starts. The eight simulated scenes form a small test on this camera and public workcell.

A fresh Qwen process reloaded the saved tensor. **2,009 of 2,048** stored weights changed. The process reproduced all three selected cells on the first test target for each variant. [Checkpoint hash and reload check](evidence/checkpoint_check.json)

## Reproduce

Set `RC_EXPERT_SRC` to the pinned team expert directory as shown in the [public challenge runner](../astra_public/README.md), and use the same event pack. On Apple Silicon, the model script uses Python 3.11 with `mlx-vlm==0.8.1`. Set `QWEN_MODEL` to the downloaded checkpoint snapshot and `HF_HUB_OFFLINE=1` to keep inference local. Use fresh data and fit directories for each independent run. The fit directory contains the saved RMSNorm tensor, cached training features, validation history and decoded test decisions.

```sh
engine="$HOME/.local/share/realitycheck/event-pack/engine/.venv/bin/python"
qwen_python=/path/to/mlx-venv/bin/python
work="$(mktemp -d)"
"$engine" experiments/qwen_dust/scenes.py "$work/data"
HF_HUB_OFFLINE=1 "$qwen_python" experiments/qwen_dust/experiment.py "$work/data" "$work/fit"
HF_HUB_OFFLINE=1 "$qwen_python" experiments/qwen_dust/check_weights.py "$work/data" "$work/fit"
for variant in base dust; do
  for task in bolt_to_tray bolt_and_nut_to_fixture; do
    "$engine" experiments/qwen_dust/rollouts.py "$work/fit" "$work/runs" "$variant" "$task"
  done
done
"$engine" experiments/astra_public/verify.py "$work"/runs/*/*/*
"$engine" experiments/astra_public/render.py "$work"/runs/*/*/*
```
