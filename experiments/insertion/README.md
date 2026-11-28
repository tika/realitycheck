# M16 bolt insertion

[insert.py](insert.py) inserts the lying M16×50 `small_bolt` into `bore_m16` on the public `bolt_and_nut_to_fixture` task. The experiment uses joint deltas and gripper setpoints against the running HTTP engine. It uses the public task's privileged poses for development.

## Run the benchmark

From the repository root, set `RC_ENGINE_DIR` to the new pack's `engine` directory. Use that engine's Python and an already running practice engine.

```sh
export RC_ENGINE_DIR=/Users/keanu/hackathons/aienginerobot/pack-new/reality-check-practice/engine
PYTHONDONTWRITEBYTECODE=1 "$RC_ENGINE_DIR/.venv/bin/python" experiments/insertion/insert.py --port 8094
```

The default run tests seeds 0 through 19. Use `--seeds 0 2` to rerun specific starts and `--verbose` to show stage progress. The local MuJoCo models provide kinematics and goal evaluation. The HTTP engine owns the live episode and renders its observations.

Each result reports the bolt goal, control steps, protective stop, failure stage, and contact with the M24 decoy. The evaluator restores the engine's replay state in the matching local model and calls its own goal evaluator. The bolt goal requires the seated pose, release, rest, and clearance from other seats. The whole-task success flag also requires the nut. The benchmark records doneness and score from the HTTP response.

## Results

The bolt goal passed on **all 13 lying starts** in seeds 0 through 19. The controller skipped seven leaning starts. No episode triggered a protective stop, and the engine's contact test recorded no M24 contact. All seated runs returned 0.5 doneness and 7.5 points.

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

## Motion recipe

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

## Perception needed for a camera-only version

- Identify the M16 bolt independently of its spawn region. Estimate the bearing-face center and the shank tip, with the head and tip correctly distinguished. Estimate the tabletop plane and classify lying versus leaning. Aim for a few millimeters of grasp-point accuracy so the pads straddle the shank just below the head.
- Find the 3D bore center and its mouth plane. Use multiple fixture landmarks to register the drawing to the scene. Calibrate the side views or refine their poses against those landmarks before using them for metric estimates.
- Re-estimate the held tip and shaft axis after turning and above the bore. Grasp slip changes the bolt-to-hand transform. Fuse side and wrist views where the fingers obscure the bearing face. Infer the bearing-face center from the tip and the known 50 mm shank if only the shaft is visible.
- Aim for **1 mm combined lateral tip-to-bore error**, **2° of axis tilt**, and **2 mm of relative depth error** at insertion. These are design targets, not measured camera performance. The 20 mm bore around a 16 mm shank gives 2 mm radial clearance in the straight section. The 50 mm shank moves about 1.7 mm between its ends at 2° of tilt. The engine's final test requires both the tip and bearing face within 3 mm of the bore axis and the bearing face within 3 mm vertically of its seated height.
