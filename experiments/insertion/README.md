# M16 bolt insertion

[insert_camera.py](insert_camera.py) inserts the lying M16×50 `small_bolt` into `bore_m16` on the public `bolt_and_nut_to_fixture` task using camera frames and proprioception. [insert.py](insert.py) is the pose-assisted baseline. Both send joint deltas and gripper setpoints to the practice engine over HTTP.

## Run the benchmark

From the repository root, set `RC_ENGINE_DIR` to the new pack's `engine` directory. Use that engine's Python and an already running practice engine.

```sh
export RC_ENGINE_DIR=/Users/keanu/hackathons/aienginerobot/pack-new/reality-check-practice/engine
PYTHONDONTWRITEBYTECODE=1 "$RC_ENGINE_DIR/.venv/bin/python" experiments/insertion/insert.py --port 8094
PYTHONDONTWRITEBYTECODE=1 "$RC_ENGINE_DIR/.venv/bin/python" experiments/insertion/insert_camera.py --port 8094
```

The default run tests seeds 0 through 19. Use `--seeds 0 2` to rerun specific starts and `--verbose` to show stage progress. The camera benchmark defaults to `weights/keypoints.safetensors` and starts a persistent Python 3.12 inference worker through `uv`. Pass `--keypoint-python /path/to/python` to use an existing environment with Torch, Torchvision, Safetensors, Pillow and NumPy. Pass `--capture /path/to/directory` to save frames and held-pose diagnostics at stage boundaries.

The local MuJoCo models provide kinematics and goal evaluation. The HTTP engine owns the live episode and renders its observations. The measurement code restores the replay state in a separate model and calls the engine's bolt goal test, which requires the seated pose, release, rest, and clearance from other seats. It also measures perception error and M24 decoy contact. Whole-task success requires seating the nut as well.

## Camera-only controller

1. At reset, detect the M16 head and tip and the six fixture seats in the right JPEG. Back-project the seats to the top plane and register their known layout to initialize the fixture's position and yaw.
2. Align the static fixture mesh silhouette with the cyan outline in the wrist JPEG. Wrist extrinsics from joint kinematics anchor the fixture pose in robot coordinates. Use that pose to fit the right camera's translation and rotation against the six seat pixels and its fixture outline. Read the M16 bore from the registered drawing.
3. Reconstruct the bolt with [bolt_pose.py](../pixel_pick/bolt_pose.py) using the calibrated right camera and the fixture's lean face. Skip leaning starts. If a view fits both standing and lying, use the lying solution because the public task's starts are lying or leaning.
4. Reuse the approach, close, lift and safe wrist turn from the pose-assisted recipe. Propagate the bolt-to-gripper transform estimated at closure using joint positions and gripper opening. The last target puts the estimated tip 6 mm below the mouth with a 1.5 mm Cartesian tolerance so the chamfer can guide the released bolt.

## Camera-only results

With safety stops enabled on port 8094, the engine's bolt goal passed on **12 of 13 lying starts**. The controller skipped all seven leaning starts at reset. The engine recorded zero protective stops and zero M24 decoy contacts.

The grasp error is the 3D distance from the estimated point on the shank axis to the corresponding true point 14 mm toward the tip from the bearing face. The bore error is the distance between mouth centres at the known top plane.

| Seed | Bolt goal | Steps | Protective stop | Grasp error (mm) | Bore error (mm) |
| ---: | --- | ---: | --- | ---: | ---: |
| 0 | Seated | 449 | None | 1.40 | 0.38 |
| 1 | Skipped | 0 | None | 0.82 | 0.21 |
| 2 | Seated | 408 | None | 2.02 | 0.25 |
| 3 | Skipped | 0 | None | 0.98 | 0.34 |
| 4 | Seated | 380 | None | 2.34 | 0.87 |
| 5 | Seated | 525 | None | 2.66 | 0.91 |
| 6 | Skipped | 0 | None | 1.34 | 0.21 |
| 7 | Seated | 479 | None | 0.77 | 0.35 |
| 8 | Skipped | 0 | None | 0.68 | 0.56 |
| 9 | Seated | 465 | None | 0.98 | 0.80 |
| 10 | Seated | 384 | None | 1.10 | 0.14 |
| 11 | Seated | 419 | None | 2.82 | 0.98 |
| 12 | Seated | 406 | None | 0.80 | 0.23 |
| 13 | Skipped | 0 | None | 1.26 | 0.23 |
| 14 | Seated | 366 | None | 1.31 | 0.05 |
| 15 | Skipped | 0 | None | 1.63 | 0.05 |
| 16 | Seated | 403 | None | 3.05 | 1.05 |
| 17 | Seated | 499 | None | 3.90 | 0.93 |
| 18 | Skipped | 0 | None | 1.34 | 1.25 |
| 19 | Unseated, insert stalled | 460 | None | 0.79 | 0.34 |

### Accuracy at grasp and release

On the same reset frames, nominal right-camera projection gave median errors of 17.92 mm for the lying grasp reconstruction and 20.51 mm for the bore keypoint across all starts. Calibration reduced these to **1.40 mm for grasp** (0.77–3.90 mm) and **0.35 mm for bore** (0.05–1.25 mm). All 13 lying bolts made it through the lift and turn, including the 3.90 mm grasp miss on seed 17.

Successful releases had **2.03–2.20 mm lateral tip error**, **8.69–13.19 mm actual tip depth**, and **0.71–3.67° of tilt**. The straight section has 2 mm nominal radial clearance, and the final engine test allows 3 mm radial error at both the tip and bearing face. The maximum settled radial error was 1.79 mm. Seed 5 stalled in an earlier trial with a 1.0 mm insertion tolerance and seated with the 1.5 mm tolerance.

The held-tip prediction after turning had 6.48–11.11 mm of 3D error. Seed 19 had a 0.79 mm initial grasp error and a 0.34 mm bore error, then reached 2.60 mm lateral tip error at 8.08 mm depth and stalled before release. The most direct improvement is to estimate the held tip and shaft from the calibrated wrist image after turning, before lowering into the bore.

## Pose-assisted baseline

In the earlier pose-assisted run, the bolt goal passed on **all 13 lying starts** in seeds 0 through 19. The controller skipped seven leaning starts. No episode triggered a protective stop, and the engine's contact test recorded no M24 contact. All seated runs returned 0.5 doneness and 7.5 points.

| Seed | Bolt goal | Steps | Protective stop | Failure stage |
| ---: | --- | ---: | --- | --- |
| 0 | Seated | 396 | None | None |
| 1 | Skipped, leaning | 0 | None | None |
| 2 | Seated | 373 | None | None |
| 3 | Skipped, leaning | 0 | None | None |
| 4 | Seated | 367 | None | None |
| 5 | Seated | 460 | None | None |
| 6 | Skipped, leaning | 0 | None | None |
| 7 | Seated | 459 | None | None |
| 8 | Skipped, leaning | 0 | None | None |
| 9 | Seated | 462 | None | None |
| 10 | Seated | 374 | None | None |
| 11 | Seated | 374 | None | None |
| 12 | Seated | 392 | None | None |
| 13 | Skipped, leaning | 0 | None | None |
| 14 | Seated | 374 | None | None |
| 15 | Skipped, leaning | 0 | None | None |
| 16 | Seated | 401 | None | None |
| 17 | Seated | 470 | None | None |
| 18 | Skipped, leaning | 0 | None | None |
| 19 | Seated | 449 | None | None |

Seeds 5 and 19 used the elevated transfer waypoint. At release, tip depth was 15.04–15.20 mm, lateral tip-to-bore error was 0.02–0.17 mm, and shaft tilt from vertical was 0.49–5.09°. The largest final radial error was 1.99 mm, the largest bearing-face height error was 0.14 mm, and the largest final tilt was 1.79°. The highest sampled flange speed was 0.2983 m/s.

The current shared turn planner discards IK candidates that hit the safety-box guard and continues its search. A pose-assisted smoke test on the current engine seated seed 0 in 387 steps and skipped seed 1.

## Pose-assisted motion recipe

Use world heights above the tabletop. The bore mouth is 115 mm above the tabletop.

1. **Grasp across the shank.** Identify the small bolt and its head direction. Point the tool down and choose the closer of the two jaw orientations perpendicular to the projected shank. Put the pad midpoint **14 mm toward the tip from the bearing face**, or 19 mm from the head center. Approach at 137 mm, then descend to a pad midpoint of **37 mm** at a 0.20 m/s target-lag ceiling. Close for 25 steps while the controller compensates for the pads' forward travel.
2. **Lift before turning.** Raise the pad midpoint to **250 mm**. Estimate the held bolt's axis and tip relative to the hand. Turn the bolt roughly **90°** to point the shank down, with the tool approach nearly horizontal. Solve for both jaw directions and several headings around the bore. Screen the interpolated joint path for the safety box, joint range, wrist self-contact, and tabletop clearance. If the direct turn has no viable path, keep the tool down and first move at 250 mm to 40 mm in world +x and 120 mm in world -y from the bore. Use a 0.27 m/s ceiling on that transfer.
3. **Guide the tip into the bore.** Refresh the tip position before each target. Center it 30 mm above the mouth, then 4 mm above, then **16 mm below**. Use flange target-lag speed ceilings of 0.20, 0.10, and 0.08 m/s for those stages. The bore has an 8 mm lead-in, so this depth puts the tip into the straight section before release.
4. **Release and retreat.** Hold the wrist pose and command gripper opening 0.35 for 18 steps. Let the bore guide the bolt down to its bearing face. Retreat 95 mm straight up at a 0.18 m/s target-lag ceiling and give the bolt 12 more steps to settle.

The controller starts the accumulated target `q_cmd` at `HOME_Q` and updates it with every accepted delta. It caps the estimated flange speed `norm(J_tool0(q_measured) @ (q_cmd + dq - q_measured)) / 0.05 s` at **0.35 m/s** and limits each joint increment to 0.04 rad. The turn uses a 0.30 m/s ceiling. Engine protective-stop checks run at physics-substep rate. The reported sampled flange speed comes from the step-boundary joint velocities and flange Jacobian.

## Failure modes seen during tuning

- A single Cartesian IK command that tried to turn and translate together veered from the target on seed 0 and timed out. A joint-space path to a solved elevated wrist pose resolved it.
- Early joint-space turns stalled on seeds 2 and 4. In the model, the folded wrist contacted the forearm at seed 2's stalled configuration. The planner screens arm self-contact and tries other headings.
- An early direct turn search found no safe path on the far spawn in seed 5. The elevated, tool-down transfer gives the turn room before approaching the bore.
- The first diagnostic run aborted while printing a goal measurement because it used the wrong field name. The script uses the engine's `Measure.label` field.
