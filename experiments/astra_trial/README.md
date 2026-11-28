# Astra picks up a loose screw

Astra chose a grasp on a simulated M8×32 screw from one unannotated right-camera image. The UR12e closed its gripper once and lifted the screw **89.1 mm**. The screw stayed at least 20 mm above the table with both pads touching for **5.785 consecutive seconds**, passing the two-second hold requirement.

[![Astra selects a grasp point, then the simulated arm closes on the screw and lifts it](../astra_replays/astra-direct-preview.gif)](../astra_replays/astra-direct-grasp.mp4)

[Watch the 15-second replay at normal speed](../astra_replays/astra-direct-grasp.mp4). The preview plays at twice the recorded speed.

## What Astra did

Before the rollout, Astra inspected the camera image and a magnified crop. It chose pixel (161, 275) on the shaft, just beyond the wider head, and two points along the shaft to set the jaw angle. A calibrated controller converted those pixels to a target, used the simulated arm's kinematics to move the gripper, then closed, lifted and held. MuJoCo simulated the screw as a free body. The hold measurement uses both pad contacts and the screw’s lowest point at every 5 ms physics step. [Camera input](direct/direct-input.png) · [Astra’s selection](direct/selection.json) · [Measured result](direct/result.json) · [Physics trace](direct/trace.json)

## What the runs show

| How the grasp was chosen | Peak clearance | Continuous hold | Replay |
| --- | ---: | ---: | --- |
| Astra visually chose the point and axis on a fresh start | 89.1 mm | 5.785 s | [Direct pick](../astra_replays/astra-direct-grasp.mp4) |
| An image-processing routine estimated the grasp on the original start | 90.9 mm | 5.790 s | [Original start](../astra_replays/camera-original.mp4) |
| The same routine estimated the grasp after a 35 mm × 25 mm shift and 32° rotation | 87.2 mm | 5.785 s | [Changed start](../astra_replays/camera-rotated.mp4) |
| The controller received the exact head position and known shaft direction | 89.2 mm | 5.785 s | [Mechanical reference](../astra_replays/exact-pose.mp4) |

Only the first row measures a grasp chosen directly by Astra. The image-processing runs used a fixed camera, calibration and an empty-table reference. All four runs end at pickup and hold. Repeated direct picks on unseen starts, full tray placement and real-arm performance remain open questions.

## Reproduce the direct pick

From the repository root, use the participant event pack at `~/.local/share/realitycheck/event-pack` with its engine Python environment. These commands replay Astra’s saved decision on the original simulated start. They write to a fresh run directory.

```sh
engine_python="$HOME/.local/share/realitycheck/event-pack/engine/.venv/bin/python"
run_dir="$(mktemp -d)"
"$engine_python" experiments/astra_trial/trial.py "$run_dir" --blind --pixels 161 275 157 270 166 282
cat "$run_dir/result.json"
```

To render the camera views and encode the MP4, run the following in the same shell with native MuJoCo rendering and FFmpeg available.

```sh
"$engine_python" experiments/astra_trial/trial.py "$run_dir" --render
"$engine_python" experiments/astra_replays/encode.py "$run_dir" "$run_dir/replay.mp4" \
  'Astra   /   Grasp selected from a camera image' \
  --rgb experiments/astra_trial/direct/direct-input.png --pixels 161 275 157 270 166 282
```
