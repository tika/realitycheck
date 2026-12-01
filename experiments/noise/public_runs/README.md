# Trained Noise/Dust on the public challenges

The frozen Noise/Dust policy completed **0 of 8** public starts. It issued a fresh joint and gripper command from each observation for **9,600 control steps**. The previous Astra-assisted system completed 8 of 8 on the same starts using a privileged scripted controller. The comparison measures whole-system performance.

This is the existing 51-input, seven-output linear policy trained on 72 demonstration episodes. It uses a 4×3 wrist-image grid, joint angles, gripper opening, step and task flag. Every rollout used the original checkpoint verified against its training report. There was no retraining or seed-specific adjustment. [Training report](training.json) · [Scores and contact diagnostics](scores.csv) · [16 interface checks](selftest.txt) · [Astra comparison](../../astra_public/README.md)

## Paired results

| Task | Seed | Noise score | Astra score | Noise goals seated at finish | Noise replay |
| --- | ---: | ---: | ---: | ---: | --- |
| Tray | 0 | 0.000 | 111.742 | 0/1 | [Video](bolt_to_tray-0/replay.mp4) · [Result](bolt_to_tray-0/result.json) |
| Tray | 1 | 0.000 | 110.423 | 0/1 | [Video](bolt_to_tray-1/replay.mp4) · [Result](bolt_to_tray-1/result.json) |
| Tray | 2 | 0.000 | 110.564 | 0/1 | [Video](bolt_to_tray-2/replay.mp4) · [Result](bolt_to_tray-2/result.json) |
| Tray | 3 | 0.000 | 111.289 | 0/1 | [Video](bolt_to_tray-3/replay.mp4) · [Result](bolt_to_tray-3/result.json) |
| Fixture | 0 | 0.000 | 75.110 | 0/2 | [Video](bolt_and_nut_to_fixture-0/replay.mp4) · [Result](bolt_and_nut_to_fixture-0/result.json) |
| Fixture | 1 | 0.000 | 75.101 | 0/2 | [Video](bolt_and_nut_to_fixture-1/replay.mp4) · [Result](bolt_and_nut_to_fixture-1/result.json) |
| Fixture | 2 | 0.000 | 76.060 | 0/2 | [Video](bolt_and_nut_to_fixture-2/replay.mp4) · [Result](bolt_and_nut_to_fixture-2/result.json) |
| Fixture | 3 | 0.000 | 74.260 | 0/2 | [Video](bolt_and_nut_to_fixture-3/replay.mp4) · [Result](bolt_and_nut_to_fixture-3/result.json) |

![Four tray starts](bolt_to_tray-overview.gif)

![Four fixture starts](bolt_and_nut_to_fixture-overview.gif)

At the 20 Hz control samples, a requested part touched the robot in **0/8** starts and a goal satisfied the seat, release and rest checks at least once in **0/8**. The largest joint excursion was approximately **6.90 rad** in each episode. Each overview shows the complete 60-second interval at accelerated speed. Individual videos run at simulation speed.

## Reproduce the evaluation

Use the event pack and setup from the [public challenge experiment](../../astra_public/README.md). The evaluation interpreter also needs safetensors. The original training checkpoint SHA-256 is `f32c2e436ca13ece2142b9900b856ee7b18d3789224ea862a5ee084a1c2a7c4a`. The local snapshot includes `noise.safetensors` and `training.json`. The [trainer](../train.py) generates a snapshot from the [pinned public demonstrations](https://huggingface.co/datasets/w3joe/reality-check-dataset/tree/39a058fa0a71ab0ae60dbdc14a83bab9e4964551). To train a separate copy using the local dataset and training environment, run the following with a new output path.

```sh
state="$HOME/.local/share/realitycheck"
"$state/policy-venv/bin/python" experiments/noise/train.py --data "$state/data/real-demos" --output "$state/experiments/noise-retrained" --seed 0
```

To replay the frozen checkpoint on all eight starts, run

```sh
state="$HOME/.local/share/realitycheck"
export RC_ENGINE_SRC="$state/event-pack/engine"
py="$RC_ENGINE_SRC/.venv/bin/python"
out="$(mktemp -d)"
uv pip install --python "$py" --target "$out/deps" 'safetensors==0.8.0'
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
for task in bolt_to_tray bolt_and_nut_to_fixture; do
  "$py" experiments/noise/public_eval.py "$task" 0 1 2 3 --weights "$state/weights/noise" --out "$out/runs"
done
"$py" experiments/astra_public/verify.py "$out"/runs/*
"$py" experiments/astra_public/render.py "$out"/runs/*
```

The runner sends the native engine’s three JPEG camera images, goals and robot state through the Noise policy’s normal `act` method, validates its joint command, and advances one engine step. The saved traces support verification from a fresh reset and include every command and joint configuration. Policy latency measures `act` locally and excludes simulation, observation encoding and transport.
