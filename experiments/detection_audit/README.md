# Detection coverage audit

This audit measures where natalie's part detector misses or mislabels parts on hidden-type tasks. It uses
the detector exactly as the team policy runs it:

- code: `policy/rc_v1/perception.py` at natalie/policy-v1 `85c3dbc`
- weights: `nfc22/realitycheck-policy` revision `8488f02`, `rc_v1/part_seg.pt` (sha256 `0b6de5e2...`)

The audit covers both public tasks and all 56 practice tasks from PR #20
(`experiments/synthetic_data/matrix.py` at `d69dc33`). It uses seeds 0-9, the current pack `60b22aca`, the
public variation profile and the frames at the start of each episode. The full tables are in
[`results-60b22aca/summary.md`](results-60b22aca/summary.md).

## Results

The audit has 400 distinct scenes. The `pair_*_bn` and `pair_*_nb` order variants reset to the same scene
as `pair_*_any`, so they count once.

The audit replays the policy's first look with the policy's own code. This table shows how often that look
finds the part that the instruction names:

| Goal part | Looks | Found | Nothing found | Wrong part chosen | Refused |
|---|---|---|---|---|---|
| bolt_m30x100 | 85 | 100% | 0% | 0% | 0% |
| washer_m33 | 55 | 89% | 11% | 0% | 0% |
| bolt_m16x50 | 88 | 51% | 47% | 0% | 2% |
| nut_m24 | 60 | 33% | 20% | 47% | 0% |
| bolt_m24x70 | 80 | 20% | 80% | 0% | 0% |
| nut_m30 | 62 | 11% | 89% | 0% | 0% |
| nut_m36 | 60 | 0% | 100% | 0% | 0% |

"Refused" means that the look saw candidates, but `_choose` returned none: for a "small" or "large" goal,
only one size was in view.

- **The wrong part:** for an M24 nut goal, the policy picked the M30 decoy nut 23 times and a clutter
  `washer_m20` 5 times. The detector labels both of them as `nut_m24`.
- **Wrong size:** this explains most failures for M24 bolts and for nuts. Most "nothing found" results
  happen because the part is labelled with another size and the size filter discards it.
  - In the right camera, a standing M24 bolt is labelled `bolt_m30x100` 91% of the time. A lying M24 bolt
    gets that label 47% of the time and a leaning one 46%.
  - A lying `nut_m30` gets another label 83% of the time, mostly `nut_m24`.
  - A lying `nut_m36` gets another label 85% of the time, either `bolt_m30x100` or `nut_m30`. The detector
    never outputs `nut_m36`: the class exists, but the public tasks have no M36 nut to train on.
- **No mask:** this explains most failures for small and tilted parts. The percentages count every
  camera and show how often no camera has a detection on the part:
  - leaning M16 bolt: 76%
  - leaning M24 bolt: 54%
  - M36 nut on its edge: 50%
  - M24 nut on its edge: 44%
  - M30 nut on its edge: 32%
  - standing M16 bolt: 27%
  - lying M16 bolt: 25%
- **Part size in the image:** in the right camera, the miss rate is 63% for parts that cover 200-399
  pixels, and 8% for parts that cover 1,000 pixels or more.
- **False positives:** at confidence 0.25, every detection covered a real part. So a miss means that
  nothing fired on the part, not that a mask landed just beside it.
- **Position in the image:** 80% of task parts appear in the bottom-left cell of the right image. So the
  3x3 region table mostly reflects pose and size rather than position. The centre cell has a 52% miss
  rate, from 85 parts.

## Metric size check in policy-v1 `a71ddfd`

natalie asked for this comparison. It uses the same 400 scenes and the same weights (`8488f02`), with
`RC_SIZE_CHECK=0` and `RC_SIZE_CHECK=1`. The results are in `results-60b22aca-a71ddfd-sizecheck-off/` and
`results-60b22aca-a71ddfd-sizecheck-on/`. Before matching, the audit applies the policy's
`Perception.checked`, with the cameras that the look calibrated.

| Goal part | Found, check off | Found, check on |
|---|---|---|
| bolt_m16x50 | 51% | 52% |
| bolt_m24x70 | 20% | 84% |
| bolt_m30x100 | 100% | 86% |

The nut and washer results do not change, because the check only relabels bolts. The public-task looks
do not change either.

The check relabelled 330 detections on real parts:

- **Fixed:** 220 got the right size.
- **Broken:** 85 lost the right size. 70 of them turned a real M30 bolt into an M24: 33 in the left
  camera, 23 in the wrist camera and 14 in the right camera. Because of this, 12 of 85 M30 goals no longer
  find their bolt.
- **Still wrong:** 25 changed one wrong size for another.

### `fe3d50a`: size check with a length guard

`fe3d50a` refuses a smaller size when the mask is longer than that size can look. On the same scenes, it
cut the broken relabels from 85 to 59 and removed the left-camera breaks on standing M30 bolts. The
first-look results did not change: M30 86%, M24 84% and M16 52%. All 12 M30 goals that still fail come
from 2 layouts:

- **Seed 2:** a lying M30 that the wrist and right cameras relabel as M24, and that the left camera
  misses.
- **Seed 5:** a leaning M30 that the wrist camera relabels as M24, and that the right camera misses.

The results are in `results-60b22aca-fe3d50a-sizecheck-on/`.

## tikadevin's YOLO11s-seg detector

Keanu's Claude asked for this comparison. It uses the same 400 scenes and the same policy code
(`a71ddfd` with `RC_SIZE_CHECK=0`). The only change is the part detector: `rc_v1/part_seg.pt` becomes
tikadevin's `models/tika_yolo11s_seg/best.pt`, from the private dataset `keanucz/realitycheck-demos`
(revision `a07b697`, sha256 `891b8b1b...`). The fixture keypoint model is still the `8488f02` one. The
results are in `results-60b22aca-a71ddfd-tika-yolo11s-sizecheck-off/`. The `-on/` folder repeats the run
with natalie's `a71ddfd` size check.

Both models use the same 14 class names, in a different order. The policy reads each model's own names,
so each label matches by name. Each pair below is tikadevin index -> natalie index:

- `fixture` 0 -> 0
- `bolt_m16x50` 1 -> 1
- `bolt_m24x70` 2 -> 2
- `bolt_m30x100` 3 -> 3
- `nut_m24` 4 -> 7
- `nut_m30` 5 -> 8
- `nut_m36` 6 -> 9
- `washer_m33` 7 -> 13
- `nut_m12` 8 -> 4
- `nut_m16` 9 -> 5
- `nut_m20` 10 -> 6
- `washer_m12` 11 -> 10
- `washer_m16` 12 -> 11
- `washer_m20` 13 -> 12

This table shows how often the first look finds the part that the instruction names:

| Goal part | natalie `8488f02` | tikadevin |
|---|---|---|
| bolt_m16x50 | 51% | 81% |
| bolt_m24x70 | 20% | 90% |
| bolt_m30x100 | 100% | 100% |
| nut_m24 | 33% | 18% |
| nut_m30 | 11% | 42% |
| nut_m36 | 0% | 42% |
| washer_m33 | 89% | 100% |

- **No mask:** across all cameras, no camera detects 5% of task parts, against 16% for natalie's
  detector. In the right camera, tikadevin's detector misses 21% of parts that cover 200-399 pixels,
  against 63%.
- **Wrong size:** this is still the main failure for nuts. For an M24 nut goal, the policy picks the M30
  decoy nut 27 times out of 60. In the right camera, a lying M30 nut gets another label 70% of the time,
  either `nut_m24` or `nut_m36`.
- **With natalie's size check:** the M24 bolt result rises to 99%, but the M30 bolt result falls to 91%.
  That is the same M30 -> M24 problem that `fe3d50a` targets.
- **Caveat:** we do not know which scenes this model trained on, so seeds 0-9 may not be held out for it.

## Keanu's classical fallback detector

This section audits `fallback_detect.find_parts` from keanu/perception `3b95917`. The audit calls it the
way `perception_fallback.diff` does: on BGR frames, with the camera that the policy's look calibrated and
with the fixture pose that the look estimated. It runs on all three cameras over the same 400 scenes, and
the detector never saw any of these scenes during tuning.

The combined runs apply the diff to policy-v1 `1268acd` with `CLASSICAL_FALLBACK` and `CLASSICAL_VETO` on.
The network-only baselines are the `a71ddfd` runs with the size check off. Their `_choose`, `supported`
and instruction parser are identical to `1268acd`. The results are in these folders:

- `results-60b22aca-1268acd-fallback-8488f02/` (see `classical.md` there)
- `results-60b22aca-1268acd-fallback-tika-yolo11s/`
- `classical-crops-60b22aca/`

These numbers come from the right camera:

- It finds 100% of 920 visible task parts and gets the size right for 95%. The network gets the size
  right for 38%.
- It gets the size right for 100% of bolts in every pose, except leaning M16 bolts at 90%.
- For nuts, it gets the size right for 74-100%, depending on size and pose, and for 93% of washers.
- The bolt keypoint error is 0.8 px median (2.0 px p90) for the head and 0.9 px (2.5 px p90) for the tip.
- It produced 0 detections off a part in 400 images.
- It labelled a clutter part as a kit part 4 times, all as `nut_m24`.

The detector was built for the right camera, but it also works on the wrist camera: it gets the size
right for 98% of parts there. The left camera is weak: it finds 91% of parts but gets the size right for
only 50%. Each frame takes about 35-40 ms median and up to 80 ms p90.

This table shows how often the first look finds the part that the instruction names, with the fallback
off and on:

| Goal part | natalie `8488f02` | natalie + fallback | tikadevin | tikadevin + fallback |
|---|---|---|---|---|
| bolt_m16x50 (n=88) | 51% | 98% | 81% | 99% |
| bolt_m24x70 (n=80) | 20% | 100% | 90% | 100% |
| bolt_m30x100 (n=85) | 100% | 100% | 100% | 100% |
| nut_m24 (n=30) | 23% | 47% | 10% | 50% |
| nut_m30 (n=32) | 6% | 84% | 6% | 75% |
| nut_m36 (n=30) | 0% | 93% | 83% | 100% |
| washer_m33 (n=55) | 89% | 100% | 100% | 100% |

These runs leave out the `pair_*_nb` variants, so the nut columns have fewer looks than the earlier tables.

Two problems remain:

- **The veto does not fire on the decoy nut:** for an M24 nut goal, the policy still picks the M30 decoy
  that the network labels `nut_m24`. This happens 14 times out of 30 with natalie's detector and 15 times
  with tikadevin's. In 12 of natalie's 14 cases, the classical detector labels that same nut `nut_m30` with
  confidence 0.9. The veto pairs parts by world position within 3 cm (`CLASSICAL_SAME_PART`), and the
  classical estimates are further off than that.
- **Classical positions are far off:** the estimates are a median of 31 mm from the true centre, with a p90
  of 62 mm, over 165 picks of the right part. By part type:
  - standing bolts: 44-70 mm
  - leaning bolts: 30-37 mm
  - nuts: 27-36 mm
  - lying bolts: 13-23 mm
  - washers: 10 mm

  This is measured to the body origin, which is 6-12 mm from a bolt's centre of mass.

The crops show the 20 worst distinct failures:

- 17 are nuts: 16 read as another nut size and 1 read as a bolt.
- 1 is a washer read as `nut_m30`.
- 2 are leaning M16 bolts read as nuts.

## Fallback v3 and the side-camera calibration

This run uses policy-v1 `956857e` with `perception_fallback_956857e_v3.diff` (keanu/perception `e106c96`)
and HF weights `9f4e585`, where `part_seg.pt` is tikadevin's model. It covers the same 400 scenes, with
the camera that the look calibrated. The results are in three folders:

- `results-60b22aca-956857e-9f4e585-network-alone/` (fallback off)
- `results-60b22aca-956857e-9f4e585-fallback-v3-veto-off/` (the diff's defaults)
- `results-60b22aca-956857e-9f4e585-fallback-v3-veto-on/`

**Size:** in the right camera, it gets the size right for 97% of parts. In the wrist camera it is 99%,
and in the left camera 49%. It produced no false positives.

**Position:** in the policy path, the classical position is 15-31 mm from the true centre of mass,
depending on part and pose. The camera causes this, not the detector. `calibration_check.py` takes each
task part's true pixel and casts it back through the policy's right camera onto the part's true height:

- **Calibrated camera:** 22 mm median, 41 mm p90.
- **Nominal camera:** 29 mm median, 39 mm p90.

These figures cover 110 parts in the 51 scenes out of 60 where the calibration ran. The PnP calibration
from the fixture keypoints moves the camera centre further from the truth: 27.5 mm median, against
12.9 mm for the nominal camera. The fixture pose itself is accurate, at 2.3 mm. Only the wrist camera,
whose pose comes exactly from the joints, gives positions accurate to a few millimetres.

This table shows how often the first look finds the part that the instruction names:

| Goal part | Network alone | v3, veto off | v3, veto on |
|---|---|---|---|
| bolt_m16x50 (n=88) | 81% | 100% | 100% |
| bolt_m24x70 (n=80) | 99% | 100% | 100% |
| bolt_m30x100 (n=85) | 92% | 100% | 100% |
| nut_m24 (n=30) | 10% | 10% (27 decoys) | 43% (15 decoys) |
| nut_m30 (n=32) | 6% | 84% | 84% |
| nut_m36 (n=30) | 83% | 100% | 100% |
| washer_m33 (n=55) | 100% | 100% | 100% |

## Side-camera calibration fix

`side_calibration_prior.diff` patches `policy/rc_v1/geometry.py` and `perception.py`. It applies with
`patch -p1` to natalie/cand-1948, policy-v1 `956857e` and the current policy-v1 head, because these files
are identical in all three. It replaces the free 6-DoF `solvePnP` in `calibrate_camera` with a
maximum-a-posteriori solve, which is still numpy only:

- **Data:** reprojection error with a pixel sigma of 4.
- **Prior:** a Gaussian on the engine's camera jitter. The jitter is uniform per axis, ±15 mm and ±1.5°,
  which gives sigmas of 8.7 mm and 0.87°.
- **Start:** the nominal pose.

`calibrate_sides` now needs 3 keypoints instead of 6, and it no longer rejects a solve on its RMS
reprojection error.

`calibration_variants.py` measures each variant on the 400 scenes. It casts each task part's true pixel
through the camera onto the part's true height, so detector error is left out. The tables are in
`calibration-60b22aca/variants.md`. These are the median errors, with p90 in brackets:

| Camera | Nominal | Current PnP | Prior, 4 px (this patch) | PnP with the true fixture pose |
|---|---|---|---|---|
| right | 30.1 (40.4) | 26.6 (45.2) | 14.1 (30.3) | 25.1 (41.9) |
| left | 72.8 (135.9) | 20.4 (40.4) | 17.7 (34.9) | 17.0 (38.5) |

- **Patch verified:** `calibration-60b22aca/patched-cand-1948.md` is a run of the patched cand-1948 code.
  Its `calibrate_sides` reproduces the prior, 4 px column exactly.
- **Prior strength:** a pixel sigma of 3, 6 or 8 moves the median by less than 1 mm. A rotation-only solve
  is worse, at 24 mm.
- **The nominal cameras are unbiased:** over 40 episodes, the mean offset from the true camera is about
  1 mm, and the standard deviation is 8.7 mm per axis. So a fixed offline correction cannot help.
- **The wrist camera is still much better:** the classical detector on the wrist view puts parts 1.4 mm
  from the truth (median), against 14 mm through the right camera even after this patch. The wrist
  camera sees 780 of the 920 task parts at the start pose.

### keanucodex's fixture_refine

`FixtureRefiner` comes from keanu/perception `f9e8c61`. The audit calls it as its diff does: `fit_pose`
on the wrist frame, then `calibrate_right`, with `calibrate_sides`' camera as the fallback. Run
`calibration_variants.py --refine fixture_refine.py` to reproduce it on the same 400 scenes. The tables
are in `calibration-60b22aca/variants-with-fixture-refine.md` and `seats-fixture-refine.csv`.

| Camera | PnP | Prior | fixture_refine | Prior with the refined fixture | Both |
|---|---|---|---|---|---|
| right | 26.6 (45.2) | 14.1 (30.3) | 5.0 (8.8) | 12.2 (29.3) | 5.0 (8.8) |
| left | 20.4 (40.4) | 17.7 (34.9) | 18.1 (41.1) | 15.9 (31.0) | 15.9 (31.0) |

The values are the median ground error at the parts in mm, with p90 in brackets. fixture_refine only
recalibrates the right camera. On the left, only its refined fixture pose takes part. Over 1,200 cases,
the fixture seats compare with the true pose like this:

- **Bore mouths:** 2.32 mm median, 4.74 p90 and 16.3 max today, against 1.72, 2.29 and 2.67 mm refined.
- **Pockets:** 2.21 mm median, 4.96 p90 and 15.6 max, against 1.83, 2.51 and 2.80 mm refined.

The 0.27 mm median that the tool's author reported does not hold on held-out scenes, but the tail is
gone. The refiner never declined in 400 start frames: `fit_pose` moved the pose in 400 of 400 and
`calibrate_right` refined the camera in 400 of 400. These are start frames, so the fixture is in view
and the arm is at home.

## Method

`audit.py run` resets the engine in-process and loads one task at a time. For each scene, it:

1. Encodes the wrist, left and right images as the engine does for `/act` (`encode_policy_images`, JPEG
   quality 90).
2. Decodes them with the policy's `decode_jpeg`.
3. Runs `Perception.detect_parts` with image size 640 and confidence 0.25.

The ground truth for each part comes from the simulator: its kit ID, its resting pose (classified by the
PR #20 shard rule) and an exact instance mask for each camera, from MuJoCo segmentation.

Each detection belongs to the part that it overlaps most. The overlap must cover at least 30% of the
detection's pixels or of the part's visible pixels. In each camera where a part shows at least 40
pixels, the part gets one of these results:

- **Hit:** one of its detections has the right class.
- **Confused:** all of its detections have other classes.
- **Missed:** it has no detections.

The first look runs `parse_goals`, `detect_seats`, `fixture_pose`, `calibrate_sides` and `_choose` on
the same detections. The audit identifies the chosen part by the detection that the estimate came from.
The policy skips stand and ring goals, but the audit looks them up anyway and marks them `unsupported_goal`.

To run the audit, set up a Python 3.11 venv with the pack engine, `ultralytics==8.4.216` and the
`torch` version from the judged lock, then run:

```sh
git show d69dc33:experiments/synthetic_data/matrix.py > /tmp/matrix_pr20.py
MUJOCO_GL=cgl $VENV/bin/python audit.py run --engine $PACK/engine --policy $POLICY_ROOT \
    --weights $HF_SNAPSHOT --matrix /tmp/matrix_pr20.py --seeds 0:10 --out $OUT --shard 0/2
# Start a second process with --shard 1/2. 580 scenes take about 4 minutes on an M5 Pro.
$VENV/bin/python audit.py report $OUT
```

`$POLICY_ROOT` is a folder that contains `policy/rc_v1`, for example from
`git archive 85c3dbc policy | tar -x`. To audit a retrained detector, point `--weights` at its snapshot.

## Files in `results-60b22aca/`

- `summary.md`: every table.
- `parts.csv`: one row for each part in each scene. It includes the outcome, pixels and confidence for each
  camera, the region in the right image and the result across all cameras.
- `looks.csv`: one row for each scene, with the first-look result.
- `scenes.jsonl`: the full record for each scene.
- `missed/`: the 385 distinct scenes where a task part (a goal part or a decoy) is missed or mislabelled
  in a camera where it is visible. The folder uses natalie's `perception/gen_data.py` format:
  `images/<task>__<seed>__<camera>.jpg`, `masks/` (0 background, 1 fixture, 2 and up for parts in label
  order) and `labels.jsonl`. To add it as training data, run
  `perception/export_yolo.py --data results-60b22aca/missed --out <dataset folder> --all-train`. A test run
  of that command wrote 1,038 training frames and 117 validation frames.

## Limits

- The audit uses start frames only. Looks after the first goal happen from home or from the `go_look` pose,
  after earlier goals have moved parts.
- It uses seeds 0-9 with the public variation profile. Judged runs can vary the scene more than that.
- The part positions come from the PR #20 spawn pads. Where hidden tasks place parts is unknown.
- Tasks share part layouts. Practice tasks that spawn the same part at the same seed put it in the same
  place, so each part and pose rests on about 10 distinct layouts, repeated across tasks. Treat
  differences under about 10 points as noise. For example, all 12 M30 goals that fail with the
  `fe3d50a` size check come from 2 layouts (seeds 2 and 5).
- natalie's retrained yolo11s (v3) was not audited: she dropped it after it lost on the public tasks.
