# Camera-only bolt insertion

[`insert_camera.py`](insert_camera.py) targets the matching fixture bore for M16×50, M24×70, or M30×100. It selects the bolt from the episode instruction and camera detections. The engine's part and fixture drawings supply the dimensions. The controller uses HTTP camera frames and joint feedback. [`insert.py`](insert.py) is the pose-assisted M16 baseline.

## Run the benchmark

Set `RC_ENGINE_DIR` to the pack's engine directory and `PRACTICE_TASK_DIR` to the directory containing the local practice task JSON files. Start the HTTP engine separately. Reserve its port for the sweep because a reset replaces the live episode.

Run from the repository root. The command tests seeds 0 through 19 for each task and writes one JSON record per completed seed.

```sh
PYTHONDONTWRITEBYTECODE=1 "$RC_ENGINE_DIR/.venv/bin/python" \
  experiments/insertion/insert_camera.py --port 8095 \
  --task bore_16 bore_24 bore_30 --task-dir "$PRACTICE_TASK_DIR"
```

Use `--seeds 0 2` to test specific starts, `--verbose` to show motion stages, and `--capture PATH` to save selected frames and tool-frame diagnostics. The default inference worker loads `weights/keypoints.safetensors` through `uv`. Pass `--keypoint-python PATH` to use a Python environment that already contains Torch, Torchvision, Safetensors, Pillow, and NumPy.

To run the public insertion task, pass `--port 8094 --task bolt_and_nut_to_fixture`. The built-in task definition supplies the measurement model. For local tasks, `--task-dir` supplies the measurement model. It uses `render_pose` for pose errors and the replay state for the engine's bolt goal and decoy contact tests. The controller receives camera and joint observations through the same HTTP endpoints regardless of which measurement model is available.

## Controller

1. Register the fixture with the calibrated wrist view and six right-camera seat channels. Reject low-confidence and non-finite landmarks in both side-camera fits. Read the matching bore from the registered fixture.
2. Reconstruct the bolt from its head and tip channels. If those points cannot resolve the pose, fit the drawing to the wrist silhouette and check the candidate against the side image. For a standing start, tip the bolt onto the tabletop with the closed fingertips and acquire fresh frames.
3. Grasp the shank, lift, and turn the bolt tip-down. Use a downward approach for lying starts and an angled approach for leaning starts. Check joint range, table clearance, and wrist self-contact on the planned turn.
4. Refine the held tip and axis from the wrist image and the right image when the side silhouette is visible. Move above the bore and lower at 0.08 m/s. If the insert stalls, raise the tip and retry up to 3 mm fore and aft along the horizontal tool approach.
5. Hold the fingertip midpoint over the bore as the jaws open. Back away along the tool approach before lifting the gripper clear.

These are target values for a lying pickup. Depth is below the bore mouth and may be reduced for fingertip clearance or weak image support. Gripper opening is on the engine's 0-to-1 scale.

| Bolt | Shank grasp offset from bearing face | Pad midpoint above table | Maximum release depth | Insert tolerance | Release opening |
| --- | ---: | ---: | ---: | ---: | ---: |
| M16×50 | 14 mm | 37 mm | 10 mm | 1.5 mm | 0.55 |
| M24×70 | 21 mm | 40 mm | 18 mm | 2.5 mm | 0.65 |
| M30×100 | 30 mm | 43 mm | 20 mm | 2.5 mm | 0.72 |

The arm controller caps estimated flange speed at 0.35 m/s and joint increments at 0.04 rad. It checks the engine's reported force, momentum, and power peaks after each step and stops sending commands if a limit is exceeded. The JSON records distinguish a client abort from an engine protective stop.

## Initial practice benchmark

Port 8095 served the three tasks for seeds 0 through 19 on November 28, 2026. This sweep used the generalized lying-start recipe before wrist fallback, standing recovery, and release compensation. Median steps include every non-skipped seed, including failures before the first motion command.

| Task | Seated / attempted / skipped | Median steps | Engine protective stops | Dominant failure |
| --- | --- | ---: | ---: | --- |
| `bore_16` | 2 / 13 / 7 | 0 | 0 | Low-confidence endpoints on 10 seeds |
| `bore_24` | 0 / 20 / 0 | 0 | 0 | Low-confidence endpoints on 17 seeds |
| `bore_30` | 0 / 7 / 13 | 100 | 0 | Approach and insertion stalls, three each |

Port 8095 reported `build.safety_stop: measure`. The engine enforced its safety box and logged force, momentum, and power. The initial sweep predates the client telemetry cutoff.

## Follow-up checks

The tuned detector classified the resting pose correctly on all 60 recorded practice resets. The tuned controller seated `bore_24` seed 0, a leaning start, in 329 steps. Its held-tip error fell from 7.76 mm before refinement to 1.98 mm after refinement. The engine reported no protective stop, and the client reported no safety abort.

The standing recovery probe tipped the public task's M30 bolt onto its side in 295 steps on seed 6. The probe ended after the camera reacquisition move.

On the public task, commit `d011c60` seated 12 of 13 lying M16 starts and skipped seven leaning starts. The pose-assisted baseline seated all 13 lying starts.
