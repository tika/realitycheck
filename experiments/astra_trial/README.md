# Astra picks up a loose screw

Astra chose a grasp on a simulated M8×32 screw from one unannotated right-camera image. The UR12e closed its gripper once and lifted the screw **89.1 mm**. The screw stayed at least 20 mm above the table with both pads touching for **5.785 consecutive seconds**, passing the two-second hold requirement.

## Pickup tests

The five recorded tests cover three distinct screw starts. One grasp was chosen directly by Astra. The other tests used image processing or the exact screw pose. Each video ends at pickup and hold. The animated previews play at twice the recorded speed.

### Direct pick by Astra

Astra picked the pinch point and shaft direction from one unannotated right-camera image and a zoomed crop. **89.1 mm** peak clearance · **5.785 s** continuous hold.

[![Direct pick by Astra animated preview](../astra_replays/astra-direct-preview.gif)](../astra_replays/astra-direct-grasp.mp4)

[Full-speed replay](../astra_replays/astra-direct-grasp.mp4) · [Result](direct/result.json) · [Physics trace](direct/trace.json)

### Camera-guided pickup

The controller located the screw by comparing the right-camera image with an empty-table image. **90.9 mm** peak clearance · **5.790 s** continuous hold.

[![Camera-guided pickup animated preview](../astra_replays/camera-original-preview.gif)](../astra_replays/camera-original.mp4)

[Full-speed replay](../astra_replays/camera-original.mp4) · [Result](run2/result.json) · [Physics trace](run2/trace.json)

### Shifted and rotated screw

The same controller handled a start shifted 35 mm along x and 25 mm along y, with the screw rotated 32°. **87.2 mm** peak clearance · **5.785 s** continuous hold.

[![Shifted and rotated screw animated preview](../astra_replays/camera-rotated-preview.gif)](../astra_replays/camera-rotated.mp4)

[Full-speed replay](../astra_replays/camera-rotated.mp4) · [Result](run3/result.json) · [Physics trace](run3/trace.json)

### Reused camera calibration

The controller repeated the shifted start using the saved empty-table image from the original start. The saved poses and contact trace matched the preceding run byte-for-byte. **87.2 mm** peak clearance · **5.785 s** continuous hold.

[![Reused camera calibration animated preview](../astra_replays/fixed-reference-preview.gif)](../astra_replays/fixed-reference.mp4)

[Full-speed replay](../astra_replays/fixed-reference.mp4) · [Result](fixed_reference/result.json) · [Physics trace](fixed_reference/trace.json)

### Exact-pose reference

The controller received the exact settled head position and known shaft direction. This tests whether the gripper can physically retain the screw. **89.2 mm** peak clearance · **5.785 s** continuous hold.

[![Exact-pose reference animated preview](../astra_replays/exact-pose-preview.gif)](../astra_replays/exact-pose.mp4)

[Full-speed replay](../astra_replays/exact-pose.mp4) · [Result](run1/result.json) · [Physics trace](run1/trace.json)

## What Astra did

Before the rollout, Astra inspected the camera image and a magnified crop. It chose pixel (161, 275) on the shaft, just beyond the wider head, and two points along the shaft to set the jaw angle. A calibrated controller converted those pixels to a target, used the simulated arm's kinematics to move the gripper, then closed, lifted and held. MuJoCo simulated the screw as a free body. The hold measurement uses both pad contacts and the screw’s lowest point at every 5 ms physics step. [Camera input](direct/direct-input.png) · [Astra’s selection](direct/selection.json) · [Measured result](direct/result.json) · [Physics trace](direct/trace.json)

The experiment uses a custom M8×32 steel screw, the simulator’s camera calibration and a local inverse-kinematics controller. Official tray placement, real-arm operation and repeated direct picks across unseen scenes remain untested here.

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

## Reproduce the comparison runs

From the repository root, create the original calibration before the repeat that reuses it. The shifted-start and calibration-repeat runs use exactly the same translation and angle.

```sh
engine_python="$HOME/.local/share/realitycheck/event-pack/engine/.venv/bin/python"
run_root="$(mktemp -d)"
trial=experiments/astra_trial/trial.py
"$engine_python" "$trial" "$run_root/oracle"
"$engine_python" "$trial" "$run_root/original" --visual
"$engine_python" "$trial" "$run_root/rotated" --visual --dx .035 --dy .025 --angle 32
"$engine_python" "$trial" "$run_root/reused" --visual --dx .035 --dy .025 --angle 32 --background "$run_root/original/right-background.png"
```
