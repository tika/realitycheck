# RC v1 fixture pose replay

The median bore-mouth error fell from **2.37 mm to 0.27 mm** across the 160 recorded starts. The p90 fell from **4.62 mm to 0.63 mm** and the maximum from **14.19 mm to 0.92 mm**. Right-camera bolt-head reprojection fell from **10.83 / 19.03 / 30.80 px** to **0.86 / 2.00 / 3.14 px** (median / p90 / max). The baseline was measured at 18:47 GMT. No simulated episode ran on this machine.

The baseline error exceeded the nominal straight-bore radial clearance at one or more mouths in 128 starts. The drawing gives 2.0, 2.0 and 2.5 mm for M16, M24 and M30 respectively. This makes fixture error a plausible contributor to missed seating. Actual seating also depends on tip alignment, retained grasp, chamfers, contact and the insertion controller. Every recorded target and bolt-head reprojection improved, including the tray and all three pockets.

## Replay method

- The supplied directory contains 160 task/seed records, eight tasks at seeds 0–19. It has 100 distinct right/wrist JPEG pairs by byte identity, 20 distinct fixture poses and 20 distinct right-camera poses. The tables count every task start as requested. The 290 head observations include repeated frames. Ten `bolt_to_tray` starts have no bolt in their truth record and contribute only fixture measurements.
- Replayed the first `look` of RC v1 snapshot `e058d1d+pair`. The evaluator uses the policy JPEG decoder and RGB input, `RC_WEIGHTS_DIR/rc_v1/fixture_pose.pt`, the same YOLO inference and the same checked-in `Perception.fixture_pose` and `calibrate_sides`. The model chooses the highest-confidence fixture at detection threshold 0.25 and input size 640. The pose solver prefers wrist with at least four keypoints at confidence 0.50, casts rays to the known keypoint heights, fits weighted planar motion and runs up to two gross-outlier rejection passes. The first `look` has no subsequent wrist part re-look in this measurement. [Policy](../ref/policy_repo/policy/rc_v1/policy.py) · [Perception](../ref/policy_repo/policy/rc_v1/perception.py)
- All 160 starts took the wrist-only fixture branch. The capture lists a left view but saved wrist and right JPEGs only, so the pose and right-camera calibration branches replay fully for these inputs. The left-camera calibration could not be measured. Wrist extrinsics come from rigid forward kinematics on the six recorded joints, the exported XML chain including its fixed mount frame, and the same 187 mm vertical offset as the policy. This computes the camera frame without physics, rendering or a simulator import. [Collector](../ref/collect.py) · [Robot XML](../ref/policy_repo/policy/rc_v1/assets/robot.xml) · [Policy kinematics](../ref/policy_repo/policy/rc_v1/kinematics.py)
- Position and target errors use the common robot-base/world XY axes. Yaw error is wrapped to ±180°. Target error is Euclidean XY distance between the same drawing point transformed by estimated and true poses. Right-camera error is Euclidean image distance between the estimated and recorded true camera projections of the same true 3D bolt head. The right PnP uses at least six confident points, starts at the nominal right camera and falls back to nominal if its fixture RMS exceeds 6 px. The true-fixture control changes only its fixture input and retains that gate. Head error probes the view beyond the calibration points. [Geometry](../ref/policy_repo/policy/rc_v1/geometry.py) · [Earlier point replay](../ref/measure.py)

## Results

160 starts at 20 distinct fixture poses. Error entries give median / p90 / max.

### Fixture and target errors

| Metric | Before | After |
|---|---:|---:|
| Absolute x (mm) | 1.62 / 3.26 / 8.26 | 0.14 / 0.38 / 0.86 |
| Absolute y (mm) | 1.55 / 3.40 / 9.07 | 0.17 / 0.27 / 0.55 |
| Absolute yaw (deg) | 0.48 / 1.56 / 1.65 | 0.05 / 0.15 / 0.29 |
| Origin XY (mm) | 2.37 / 3.71 / 12.10 | 0.26 / 0.61 / 0.88 |
| Pooled bore mouths (mm) | 2.37 / 4.62 / 14.19 | 0.27 / 0.63 / 0.92 |
| Pooled hex pocket centres (mm) | 2.31 / 4.65 / 15.10 | 0.29 / 0.66 / 0.97 |
| bore_m16 | 2.34 / 3.69 / 12.11 | 0.26 / 0.61 / 0.89 |
| bore_m24 | 2.02 / 3.87 / 10.32 | 0.32 / 0.66 / 0.92 |
| bore_m30 | 2.96 / 4.80 / 14.19 | 0.23 / 0.63 / 0.86 |
| hex_m24 | 2.69 / 4.85 / 15.10 | 0.27 / 0.66 / 0.92 |
| hex_m30 | 1.77 / 3.52 / 11.61 | 0.35 / 0.68 / 0.97 |
| hex_m36 | 2.28 / 3.89 / 13.35 | 0.27 / 0.65 / 0.94 |
| tray | 3.26 / 4.41 / 11.28 | 0.22 / 0.59 / 0.91 |

Median signed x / y / yaw errors in mm / mm / deg

- Before +1.25 / +1.09 / -0.44
- After +0.09 / +0.14 / +0.03

### Right-camera reprojection

| Right camera | Bolt heads | Error (px) |
|---|---:|---:|
| Existing policy | 290 | 10.83 / 19.03 / 30.80 |
| Nominal right extrinsics | 290 | 9.89 / 18.13 / 23.16 |
| Existing PnP with true fixture pose | 290 | 10.40 / 19.41 / 29.81 |
| Refined fixture with existing PnP | 290 | 10.40 / 19.31 / 29.83 |
| Refined fixture and right silhouette | 290 | 0.86 / 2.00 / 3.14 |

Confident right keypoints (1056) differ from their true projections by 3.76 / 6.47 / 9.34 px.

### Coverage and tail counts

| Scenes | Before | After |
|---|---:|---:|
| Fixture poses returned | 160 | 160 |
| Existing right PnP passed its gate | 96 | 96 |
| Right silhouette selected | 0 | 160 |
| Any bore >1.5 mm | 144 | 0 |
| Any bore >4 mm | 33 | 0 |
| Any bore past nominal radial clearance | 128 | 0 |
| Wrist silhouette changed fixture pose | 0 | 160 |

Recorded views (wrist 160/160, right 160/160, left 0/160).
Wrist had at least four keypoints at confidence 0.5 or higher in 160/160 scenes.
Nominal-to-true right camera translation was 14.17 / 20.19 / 21.10 mm.

Refinement runtime in ms on this host

| Fit | Median / p90 / max (ms) |
|---|---:|
| Wrist | 21.01 / 23.72 / 29.13 |
| Right | 3.00 / 3.69 / 4.51 |

### Fixture position and yaw

Strata use true pose offsets from the cell nominal. Arrows read from before to after.

| True pose offset | Starts | Abs x mm | Abs y mm | Abs yaw deg | Bores mm | Pockets mm | Right heads px |
|---|---:|---:|---:|---:|---:|---:|---:|
| x < -12 mm | 48 | 1.47 / 2.03 / 2.25 → 0.14 / 0.23 / 0.25 | 1.51 / 2.98 / 3.08 → 0.17 / 0.38 / 0.55 | 0.94 / 1.63 / 1.65 → 0.04 / 0.19 / 0.29 | 2.05 / 3.73 / 4.15 → 0.26 / 0.46 / 0.67 | 1.74 / 3.54 / 4.15 → 0.26 / 0.43 / 0.65 | 13.57 / 20.05 / 26.15 → 0.79 / 1.79 / 2.10 |
| x [-12, +12) mm | 32 | 2.53 / 3.36 / 3.46 → 0.11 / 0.27 / 0.34 | 2.32 / 3.43 / 3.67 → 0.16 / 0.26 / 0.29 | 0.33 / 1.28 / 1.40 → 0.06 / 0.11 / 0.12 | 3.25 / 4.80 / 5.16 → 0.27 / 0.37 / 0.46 | 2.75 / 4.85 / 5.21 → 0.27 / 0.45 / 0.55 | 10.24 / 24.29 / 28.43 → 0.38 / 2.00 / 2.33 |
| x ≥ +12 mm | 80 | 1.37 / 2.78 / 8.26 → 0.16 / 0.65 / 0.86 | 1.09 / 3.88 / 9.07 → 0.15 / 0.25 / 0.30 | 0.37 / 0.62 / 1.56 → 0.06 / 0.15 / 0.23 | 2.22 / 4.74 / 14.19 → 0.27 / 0.70 / 0.92 | 2.18 / 5.02 / 15.10 → 0.33 / 0.71 / 0.97 | 9.35 / 15.97 / 30.80 → 0.92 / 2.19 / 3.14 |
| y < -12 mm | 48 | 1.77 / 3.23 / 3.46 → 0.20 / 0.64 / 0.86 | 2.75 / 3.43 / 3.67 → 0.22 / 0.38 / 0.55 | 0.63 / 1.27 / 1.40 → 0.04 / 0.11 / 0.12 | 3.23 / 4.74 / 5.16 → 0.34 / 0.69 / 0.92 | 3.31 / 4.81 / 5.21 → 0.39 / 0.74 / 0.97 | 8.96 / 18.38 / 28.43 → 0.86 / 2.23 / 2.50 |
| y [-12, +12) mm | 64 | 1.45 / 7.89 / 8.26 → 0.09 / 0.61 / 0.74 | 1.55 / 8.16 / 9.07 → 0.12 / 0.25 / 0.29 | 0.66 / 1.62 / 1.65 → 0.06 / 0.19 / 0.29 | 2.69 / 10.10 / 14.19 → 0.21 / 0.66 / 0.78 | 2.56 / 11.28 / 15.10 → 0.21 / 0.57 / 0.68 | 13.58 / 20.03 / 26.15 → 0.79 / 1.79 / 2.10 |
| y ≥ +12 mm | 48 | 1.51 / 2.13 / 2.21 → 0.16 / 0.35 / 0.36 | 0.70 / 2.10 / 2.26 → 0.11 / 0.23 / 0.30 | 0.30 / 0.48 / 0.55 → 0.06 / 0.22 / 0.23 | 1.93 / 2.45 / 2.98 → 0.25 / 0.41 / 0.63 | 1.49 / 2.42 / 2.74 → 0.31 / 0.65 / 0.80 | 9.30 / 18.92 / 30.80 → 0.90 / 2.19 / 3.14 |
| Yaw < -5 deg | 72 | 1.71 / 2.12 / 2.25 → 0.16 / 0.61 / 0.86 | 1.05 / 3.09 / 3.43 → 0.19 / 0.30 / 0.55 | 0.41 / 0.94 / 1.01 → 0.08 / 0.15 / 0.23 | 2.17 / 3.40 / 3.96 → 0.33 / 0.65 / 0.92 | 1.95 / 3.38 / 3.94 → 0.38 / 0.73 / 0.97 | 9.23 / 16.36 / 18.92 → 0.68 / 1.79 / 3.14 |
| Yaw [-5, +5) deg | 40 | 1.73 / 3.29 / 3.37 → 0.10 / 0.25 / 0.34 | 0.97 / 2.51 / 2.79 → 0.14 / 0.26 / 0.29 | 0.58 / 1.59 / 1.65 → 0.05 / 0.19 / 0.29 | 2.69 / 3.74 / 5.06 → 0.21 / 0.37 / 0.67 | 2.57 / 3.21 / 4.89 → 0.19 / 0.38 / 0.62 | 10.23 / 14.67 / 25.03 → 0.80 / 1.88 / 2.82 |
| Yaw ≥ +5 deg | 48 | 1.13 / 8.01 / 8.26 → 0.20 / 0.67 / 0.74 | 3.01 / 8.28 / 9.07 → 0.10 / 0.21 / 0.25 | 0.56 / 1.63 / 1.65 → 0.05 / 0.11 / 0.12 | 3.54 / 11.40 / 14.19 → 0.23 / 0.66 / 0.78 | 3.68 / 12.55 / 15.10 → 0.25 / 0.66 / 0.68 | 15.71 / 28.38 / 30.80 → 0.96 / 2.05 / 2.33 |

### Tasks

| Task | Starts | Bores mm | Pockets mm | Right heads px |
|---|---:|---:|---:|---:|
| `bolt_and_nut_to_fixture` | 20 | 2.44 / 4.95 / 14.19 → 0.29 / 0.50 / 0.85 | 2.28 / 4.90 / 15.10 → 0.33 / 0.57 / 0.93 | 11.01 / 20.24 / 29.24 → 0.78 / 1.55 / 2.82 |
| `bolt_to_tray` | 20 | 2.37 / 4.61 / 13.13 → 0.29 / 0.68 / 0.92 | 2.28 / 4.41 / 14.03 → 0.31 / 0.62 / 0.97 | 12.11 / 16.96 / 17.07 → 0.66 / 0.99 / 1.64 |
| `bore_16` | 20 | 2.34 / 4.64 / 13.24 → 0.25 / 0.60 / 0.74 | 2.29 / 4.50 / 14.09 → 0.30 / 0.68 / 0.77 | 10.93 / 19.03 / 30.80 → 0.85 / 1.99 / 3.14 |
| `bore_24` | 20 | 2.33 / 4.62 / 13.34 → 0.21 / 0.64 / 0.70 | 2.33 / 4.46 / 14.15 → 0.25 / 0.65 / 0.79 | 10.72 / 18.51 / 30.04 → 0.90 / 2.00 / 3.02 |
| `bore_30` | 20 | 2.41 / 4.58 / 13.47 → 0.27 / 0.63 / 0.78 | 2.35 / 4.44 / 14.26 → 0.29 / 0.68 / 0.88 | 10.41 / 18.42 / 30.07 → 0.93 / 2.05 / 2.94 |
| `stand_16` | 20 | 2.34 / 4.64 / 13.24 → 0.25 / 0.60 / 0.74 | 2.29 / 4.50 / 14.09 → 0.30 / 0.68 / 0.77 | 10.93 / 19.03 / 30.80 → 0.85 / 1.99 / 3.14 |
| `stand_24` | 20 | 2.33 / 4.62 / 13.34 → 0.21 / 0.64 / 0.70 | 2.33 / 4.46 / 14.15 → 0.25 / 0.65 / 0.79 | 10.72 / 18.51 / 30.04 → 0.90 / 2.00 / 3.02 |
| `stand_30` | 20 | 2.41 / 4.58 / 13.47 → 0.27 / 0.63 / 0.78 | 2.35 / 4.44 / 14.26 → 0.29 / 0.68 / 0.88 | 10.41 / 18.42 / 30.07 → 0.93 / 2.05 / 2.94 |

### Largest baseline bore errors

| Task | Seed | Bore | Before | After |
|---|---:|---:|---:|---:|
| `bolt_and_nut_to_fixture` | 6 | bore_m30 | 14.19 mm | 0.73 mm |
| `bore_30` | 6 | bore_m30 | 13.47 mm | 0.77 mm |
| `stand_30` | 6 | bore_m30 | 13.47 mm | 0.77 mm |
| `bore_24` | 6 | bore_m30 | 13.34 mm | 0.66 mm |
| `stand_24` | 6 | bore_m30 | 13.34 mm | 0.66 mm |

## Refinement and limits

1. **World fixture pose.** Segment cyan (OpenCV hue 80–114, saturation ≥75, value ≥40) within 42 px of the projected fixture bounds, with a 3×3 close and the largest local external contour. Render the raised block and lower tray as two projected convex solids using the cell dimensions and tray boundary. Use silhouette IoU on a 3× raster with a weak contrast term around the three projected bore mouths. Search around the network seed from 4 mm / 1.2° down to 0.25 mm / 0.1°. Keep the network pose if the silhouette fails its overlap or improvement gate. The wrist has the joint-derived extrinsics throughout the search. [Drawing](../ref/policy_repo/policy/rc_v1/assets/cell.json) · [Teammate's silhouette method](../ref/tika_vision/vision_ik_policy.py) · [Existing part rendering](../ref/fallback_detect.py)
2. **Right camera.** Fit the fixture-to-right-camera transform with the wrist-derived fixture pose fixed in the world. Initialise six right extrinsic parameters from the nominal cell camera and a silhouette bounding-box translation. Sample visible 3D outer edges, project to the image and iteratively minimise robust signed contour distance. Keep the original PnP or nominal fallback unless the candidate overlaps the cyan silhouette by at least 0.90 IoU, improves its IoU by at least 0.002 and stays within 60 mm and 8° of nominal. Cache the first accepted right camera for the episode. The original PnP still supplies the left camera from the refined fixture and supplies the right fallback. A free right-camera fit only identifies relative geometry. A common planar transform of the camera and fixture leaves the right pixels unchanged, so the wrist anchors the world pose.
3. **Raster and appearance shortcuts.** The two solids model the outer shape. The tray interior and walls are treated as one cyan silhouette. The bore term compares inner and outer rings, with a heuristic allowance for the chamfer. It does not reproduce lighting, occlusion by bore walls, exact chamfer profiles, branding or pocket edges. The 0.75 px inward contour correction compensates for the cyan transition spreading into the background in these JPEGs. I chose it from edge residuals on seeds 0–4. Earlier versions were replayed on the remaining seeds, so this is a separate inset check with shared dataset context. On seeds 5–19 the final bore error was 0.28 / 0.66 / 0.92 mm, and right-head reprojection was 0.90 / 2.04 / 3.14 px. The fitted steps and raster resolution do not specify physical accuracy.
4. **Coverage and generalisation.** The drawing projects at least one wrist fixture vertex beyond the frame in 88 starts. The wrist objective clips its raster to the actual image and the right fit requires a full cyan contour. A different appearance, fixture substantially outside the initial search neighbourhood, occlusion or hidden camera variation can cause fallback. An absent wrist observation leaves the network estimate as the world anchor, so a right-only relative fit can inherit its bias. The fixed lens model uses the policy intrinsics and no distortion. Only 20 fixture and camera settings and no left JPEGs are available. The measurements cover the recorded first look, with no estimate of later arm occlusion, abrupt fixture movement or closed-loop task outcomes.
5. **Calibration attribution.** Supplying the true fixture to the same PnP only moves the median right-head projection error from 10.83 to 10.40 px. On the same right observations, confident network keypoints were 3.76 px off at the median and sometimes over 9 px off. The right-camera correction is responsible for most of the reprojection gain here. The head comparison uses known world points, so its values isolate the camera from part detector errors. [Paired evaluation rationale](../ref/grasp-prediction-and-6d-pose.md#paired-evaluation-for-the-team)

## Reproduce and apply

Set `ROOT` to the absolute fixture workspace path. The evaluator prints the tables as Markdown and can optionally write per-start JSON. It needs neither a simulator nor the patch installed.

```sh
ROOT=/absolute/path/to/codex-fixture
UV_CACHE_DIR="$ROOT/work/.uv-cache" XDG_CACHE_HOME="$ROOT/work/.cache" \
  MPLCONFIGDIR="$ROOT/work/.mplconfig" PYTHONDONTWRITEBYTECODE=1 \
  YOLO_OFFLINE=1 YOLO_CONFIG_DIR="$ROOT/work/.yolo" RC_WEIGHTS_DIR="$ROOT/ref/weights" \
  OMP_NUM_THREADS=4 uv run --no-project --python 3.12 \
  --with torch --with torchvision --with ultralytics --with opencv-python-headless \
  --with numpy --with pillow --with scipy python "$ROOT/work/evaluate_fixture.py" \
  --rows "$ROOT/work/fixture_results.json" > "$ROOT/work/fixture_tables.md"
```

The measured environment used torch 2.15.0, OpenCV 5.1.0 and Ultralytics 8.4.220. Use `--baseline` to replay only the original policy and `--seeds 5 20` for the final inset check. An optional `--keypoints` path saves and reuses detections. Use a fresh cache when changing input images, weights or inference software.

The diff includes `policy/rc_v1/fixture_refine.py` and the policy wiring, with `FIXTURE_REFINE = True`. Apply it from the policy repository root using `patch -d "$POLICY_REPO" -p1 -i "$ROOT/work/fixture_refine.diff"`, where `POLICY_REPO` is that root's absolute path. The patch writes the XY correction to episode notes as `fixture refined by N mm`. I applied the diff to a workspace copy and replayed the patched policy's actual first-look branch for all 160 starts with both flag settings, using saved network keypoints and the rigid wrist calculation. Both modes matched the evaluator. The episode notes, accepted camera cache, and fallback on absent or blank images also passed. The full evaluator was rerun from the weights with no keypoint cache.

## Main-session confirmation

- **First paired run.** In the simulator session, use `bolt_and_nut_to_fixture`, `bore_16`, `bore_24` and `bore_30` with seeds **0, 1, 6, 8, 13**. Run a pair at each identical task/seed with `FIXTURE_REFINE=False` and `True`, using the same weights, controller, start state, camera jitter and step budget. Seed 6 is the largest baseline fixture error, 13 has the largest residual bore error, and 8 checks a start with small baseline error.
- **Complete the paired run.** Extend those four insertion tasks to seeds **0–19**. On `bolt_to_tray`, `stand_16`, `stand_24` and `stand_30` repeat seeds **0, 6, 13, 19** as regression checks. Compare per-bolt seating success and depth, nut seating, task score, grasp retention, protective stops, simulated steps and time. Record first-look bore and pocket XY errors, true-head right reprojection and the refinement notes per pair. Require more seated bolts with no new protective stops or overall score regression before using the enabled branch in a judged slot.
- **Diagnose remaining failures.** For failed starts in the first paired run, add a wrist-refined fixture with the original camera calibration by passing through the right-fit fallback. Compare it with the full flag-on run to isolate the camera effect. Then inject simulator fixture and target-part poses at the same planner entry point and run the same controller and safety constraints. If those oracle runs still miss seating, inspect grasp slip, approach and contact before tuning perception further. [Controller bound](../ref/grasp-prediction-and-6d-pose.md#paired-evaluation-for-the-team)
