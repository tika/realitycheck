# Keypoint model: the offline eyes for pixel pick

A ResNet-34 that looks at one right-camera frame and points at 17 things: the head and tip of each bolt
size, the centre of each nut size and of the washer, the top centre of each hole and hex pocket on the
fixture, and the tray. It replaces the hosted model that chose pixels in `experiments/pixel_pick`, so the
whole pick and place runs with no network. It needs only torch and torchvision, both in the judged image.

## Result on the shared test (28 Nov)

200 frames, right camera, seeds 900 to 999 of both public tasks, none trained on
(`evaluate.py`, weights `v2`):

| Measure | Median | 95th percentile |
|---|---|---|
| Pinch point error (248 bolts) | 0.28 px | 0.54 px |
| Bolt axis error | 0.48 degrees | 1.84 degrees |
| bore_m30 error | 0.50 px | 0.84 px |
| bore_m24 error | 0.41 px | 0.82 px |

Every channel that was in view was found within 5 px in 99 to 100% of frames. False alarms were 0 for the
parts and 1.6% for the tray centre.

Known gaps: `nut_m36` never appears in the public tasks, so that channel has no training data. Only the
right camera is trained. The labels and the test come from the same generator, so an independent check
against Natalie's labels on the same seeds is still owed.

## Files

| File | What it does | Needs |
|---|---|---|
| `gen.py` | Renders episode starts in the organisers' engine and writes the frames with exact pixel labels (true poses projected through that episode's cameras, with an occlusion test) | the pack's engine Python |
| `model.py` | The network, and `decode()` from heatmaps to sub-cell pixel positions | torch, torchvision |
| `train_modal.py` | Trains on a Modal GPU from a volume of shards; keeps the best epoch | modal |
| `chooser.py` | Loads the weights, reads a frame, and turns the instruction plus keypoints into the decision the executor takes (written by Gemini 4 Neon to a spec, reviewed and tested here) | torch, safetensors |
| `evaluate.py` | Scores a set of weights on shards it never saw | torch |
| `test_perception.py` | 11 tests for decoding and the chooser's rules; no GPU, simulator or weights needed | pytest, torch |

## Reproduce

```sh
PY=pack/reality-check-practice/engine/.venv/bin/python
MUJOCO_GL=cgl $PY experiments/perception/gen.py --task bolt_to_tray --seeds 1000 1500 --out runs/perception-data/bolt_to_tray-1000.npz
modal volume put rc-perception runs/perception-data /data
modal run experiments/perception/train_modal.py --epochs 12 --run v2
modal volume get rc-perception /out/v2 runs/perception-out
```

Training used seeds 1000 to 6999 of both public tasks (12,000 starts, 12 epochs, about 13 minutes on one
L40S). Nothing in the code stops a test shard overlapping a training one: keep seeds below 1000 for testing.

Run v1 (learning rate 3e-4, no gradient clipping) reached 98% at epoch 2 and then lost the washer channel
for good. v2 uses 1e-4 with clipping and keeps the best epoch.

## Not done

- The weights are not in git (they go to the Hugging Face repo when a policy uses them).
- No policy class yet: this is the model and the chooser, not a submission.
- Left and wrist cameras, `nut_m36`, and starts wider than the public ranges.
