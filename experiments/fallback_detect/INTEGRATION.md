# Classical fallback part detector: how the policy uses it

Measured 28 Nov 2026 against policy copy `1268acd`. No simulator was run: every number below is perception on
recorded frames. Whether the arm then completes a task with these targets is NOT measured.

## What it is

`fallback_detect.py` (numpy + OpenCV, no network, no weights). One entry point:

```python
parts = find_parts(image_bgr, camera=None, fixture=None, kit_only=False)   # -> list[Part], best first
```

Each `Part` has `kind` (bolt, nut, washer), `size` (m16, m24, m30, m36, m33), `part_id` (the cell.json id),
`conf` (0 to 1), `mask` and `contour`, `centre_px`, `xy` (world), `pose` (a hint), `truncated`, and for bolts
`head_px` (head centre) and `tip_px` (shank end), the same two keypoints as the engine's `bolt_points`.

How: bright unsaturated pixels grown from very bright seeds (thresholds follow the table's tone per scene),
spread a few pixels into pixels colder than the table (a bolt head's unlit faces), blobs kept if they lie in
the workspace rectangle on the table plane and are not on the cyan block. Each blob is then compared (IoU)
with the rendered silhouette of every catalogue part in every resting pose at that spot, using the real
camera. The size class is therefore metric: 60 / 85 / 119 mm bolts cannot be confused by appearance.

cv2: `perception.py` does not import cv2 at module level today, but already imports it lazily inside
`Perception.orient` (nut branch), and `geometry.calibrate_camera` does the same. The patch keeps that style
(`from . import fallback_detect` inside the method). No new dependency.

## The patch

`perception_fallback.diff` (unified, `-p1`, against the `policy-1268acd` copy). Three files:

| file | change |
|---|---|
| `policy/rc_v1/fallback_detect.py` | new, byte-identical to the file in this folder |
| `policy/rc_v1/perception.py` | `Perception.classical_parts(views, cams, fixture)`, `_classical_estimate`, `classical_veto`; two fields on `PartEstimate` (`detector`, `truncated`); three constants |
| `policy/rc_v1/policy.py` | `NataliePolicyV1._choose`: veto, then fallback; flags `CLASSICAL_FALLBACK`, `CLASSICAL_VETO` |

Apply: `patch -p1 -d <policy repo root> < perception_fallback.diff` (or `git apply`). Checked: applies to a
fresh copy of `policy-1268acd`, result identical to the copy that was tested, all three files compile, and
`policy.rc_v1.policy` imports.

Where it hooks in: `_choose` is the only place a target is picked (it is what returns None before the
"look failed (fixture=True, target=False)" note).

1. The network runs exactly as before over wrist, right, left.
2. Veto (`CLASSICAL_VETO`): if the network returned estimates, the classical detector runs on the right
   frame; a network estimate is dropped when a classical part of the same shape lies within 3 cm, has another
   size, confidence at least 0.60, is not cut by the image border, and no classical part there agrees.
3. Fallback (`CLASSICAL_FALLBACK`): if no estimate is left, the classical parts with the wanted ids become
   the candidates. The rest of `_choose` (size rules, near rules, confidence) is unchanged.

`classical_parts` turns each `Part` into the same `PartEstimate` the network path makes: an `Instance` is
built from the classical mask and passed through the existing `locate` and `orient` (so nuts still get
`flat_yaw`), then bolts get `head_px` / `tip_px` / `axis_xy` from the fitted model. For bolts the pixel cast
to the table as `xy` is the centre of mass interpolated between tip and head, because `fixture.bolt_pinch`
treats `xy` as the centre of mass: 2.8 mm median (4.9 p90) from the true one on the 194 lying bolts, the
same as the mask centroid the network path uses (2.8 / 6.1), where the fitted model's middle was 10.7 mm off. Frames in the policy are
RGB; the method converts to BGR. It uses `cams["right"]`, which is the calibrated camera after
`calibrate_sides`. Right view only (`order=("right",)`): left and wrist are untested.

To switch it off without reverting: set both flags to False in `policy.py`.

## Measured: 160 labelled right-camera scenes, 290 bolts (`evaluate.py`)

Found = a bolt detection within 40 px of the true midpoint. Right = one with the true part id (the rule of
`tune/measure.py`). YOLO numbers are read from `tune/results.json`.

| pose | n | classical found / right | YOLO found / right | union right |
|---|---|---|---|---|
| lying | 194 | 194 / 194 | 116 / 84 | 194 |
| leaning | 51 | 51 / 51 | 30 / 22 | 51 |
| standing | 45 | 45 / 45 | 41 / 25 | 45 |
| all | 290 | 290 / 290 | 187 / 131 | 290 |

Per part id (right): M16 140/140 (YOLO 49), M24 100/100 (YOLO 35), M30 50/50 (YOLO 47).

| pixel error, median / p90 | classical | YOLO (its 131 detections) |
|---|---|---|
| head | 0.8 / 1.9 px | 3.4 / 5.2 px |
| tip | 0.8 / 2.7 px | 2.5 / 4.0 px |

- False bolt detections: 0 in 160 images.
- `camera=None` (nominal right camera): also 290 / 290, head 0.7 / 2.0 px, tip 1.0 / 2.9 px. What gets
  worse is the world position: bolt middle 2.0 mm median (3.7 p90) for lying bolts with the true camera,
  20.9 mm median with the nominal one. So None is fine for "which part, what size", not for where to grasp.
- Runtime per 640x360 frame on this Mac: median 25.5 ms, worst 59.6 ms when idle (median 49 ms, worst
  129 ms while a YOLO job ran beside it).
- The policy's own `classify_bolt_pose` fed with the classical pixels: lying 186/194 (8 called standing),
  leaning 45/51 (6 called lying), standing 45/45. With YOLO pixels it was 127 right of the 131 it detected.
- The detector's own `pose` hint is weak for upright bolts (leaning called lying 36 of 51, standing called
  lying 6 of 45). Do not use it; the patch does not.

These 160 scenes are the ones the thresholds were tuned on (and only 100 of the frames are distinct), so
290 / 290 is an in-sample number. Along the way it was 259, then 287, then 290.

## Held-out and unlabelled frames (no truth, checked against the instruction)

- `runs/candidate-85c3dbc-public`, seeds 900 to 919, 40 start frames never used for tuning, nominal camera:
  all 20 `bolt_and_nut_to_fixture` frames show one M16 bolt, one M24 bolt and one M30 nut; the 20
  `bolt_to_tray` frames show exactly one M30 bolt (10) or one M33 washer (10), and that is the part the
  instruction names in 20 of 20. Some frames also show a kit-size nut (M24) that no instruction mentions;
  whether those are real M24 nuts or smaller decoys read large is unknown. Agreement with the task, not a
  labelled score.
- `runs/head-1268acd-hidden`, 96 start frames (12 tasks x 8 seeds), nominal camera: the instructed bolt
  is found with the instructed size in 96 of 96. The M33 washer in 28 of 32 (ring and stack tasks). The
  instructed nut in 32 of 40 (M24 14/16, M30 6/8, M36 12/16 counting each pair task). The misses I looked at
  are parts cut by the bottom image border, read one size small or as the other round part.

## Does a "look failed" frame now get a target?

`scratchpad/fallback/check_integration.py` loads the patched copy with the real weights
(`weights-85c3dbc`, the ones `tune/measure.py` used) and calls `NataliePolicyV1._choose` for every supported
goal of the 96 hidden episodes, right frame only, flags off and then on:

- 152 goals. No target with the flags off: 113. Of those, a target with the flags on: 101.
- Goals that logged "look failed" in the real run: 95. With a target after the patch: 88.
- Every target named by size in the instruction has that size (126 of 126).
- The veto changed 0 choices on these frames (it is unexercised here, see doubts).
- Still no target: 12 (4 washers, 8 nuts). Ten are cut by the bottom image border and read as another
  size or as the other round part. Two (the M36 nut of seed 5, standing on edge) are sized M36 with the
  nominal camera but not through the policy path; I did not find out why.
- 36 of the new targets are flagged `truncated`: right kind and size, position less sure.

Limits of this check: right frame only (the judged look also has wrist and left, not stored with poses), the
fixture pose came from the right frame alone (found in 114 of 152 goal rows; without it the camera stays
nominal), and nothing moved.

## Second patch, against 956857e: `perception_fallback_956857e.diff` (use this one)

Why: the first patch only fired when the network returned no part at all. In the first simulated run
(public tasks, 20 starts each: tray 18/20, fixture 8/20, no stops) five fixture starts still logged
"look failed (fixture=True, target=False)" for the goal ('bolt', 'small', None, 'hole'): the network saw
only one of the two bolts, and the size-rule guard refuses a comparison with fewer than two sizes.

What changed in `_choose` (new helper `NataliePolicyV1._with_classical`, and `Perception.classical_merge`
in place of `classical_veto`):

1. The network runs as before. Then the classical detector is asked when
   (a) the network has no part of the wanted kind,
   (b) the goal has a size rule ("smaller", "larger") and the network offers fewer than two different sizes,
   (c) `CLASSICAL_VETO` is on and the network has parts (to check their size labels).
2. Merge into one candidate set. Same shape within 3 cm is one physical part. The network estimate stays,
   unless (c) applies and a classical part there, seen whole with confidence at least 0.60, measures another
   size and no classical part there agrees: then the classical estimate takes its place (its size and its
   own head and tip pixels), or the part is dropped if that size is not wanted. In cases (a) and (b) the
   wanted classical parts the network did not see are added. For a size rule, parts cut by the image border
   are never added (a cut part reads small).
3. The policy's own rules (size, near, confidence) then pick, unchanged.
4. Every change is logged in the episode notes, next to "goals: ..." and "goal N: ...":
   `goal N: classical detector supplied <part_id>`, `goal N: classical detector resized <a> to <b>`,
   `goal N: classical detector rejected <a> (it measures <b>)`. Count runs with a search for
   "classical detector".

Flags in `policy.py`: `CLASSICAL_FALLBACK` (cases a and b), `CLASSICAL_VETO` (case c). Both on. Both off
gives exactly the 956857e behaviour.

Checked offline (`scratchpad/fallback/check2.py`: the patched 956857e copy, real weights `weights-85c3dbc`,
`_choose` per goal with flags off then on, start-right and start-wrist frames, wrist camera at the home
pose, no left frame):

- Applies to a clean `git archive 956857e policy` (`git apply --check` and `patch -p1`), compiles, imports.
- `runs/fallback-956857e-public`, 60 goals. The five seeds, goal "smaller bolt": 904, 906 and 911 had no
  target with flags off and now get `bolt_m16x50` (classical supplied it). 903 and 916 resolve to
  `bolt_m16x50` too, but they already did with flags off in this offline replay (network, wrist), so the
  replay does not reproduce their failure: in the real run that goal's look came with a left frame, and
  for 916 after the nut had been moved. Their fix is not verified.
- Other 15 fixture seeds: the bolt choice is unchanged (M16 in all). Nut goals: 3 that had no target now
  get `nut_m30` (900, 904, 916); 903 changes from the network's `nut_m24` to `nut_m30`, the size seen in
  the 19 other seeds. Tray task: 15 of 20 unchanged; 4 that had no target in this replay now get one
  (`washer_m33`, the instructed part, seeds 903, 905, 909, 911); 910 changes label from `bolt_m24x70` to `bolt_m30x100`
  (same physical bolt; that task only has M30 bolts). No truth for these frames: "better" is my reading,
  not a score.
- All 60 goals have a target with flags on (50 with flags off). Notes: 10 supplied, 3 resized.
- `runs/head-1268acd-hidden`, 152 goals: no target with flags off 86, of those a target with flags on
  75; of the 95 goals that logged "look failed" in the 1268acd run, 89 now have a target; no existing
  target changed; every size named in an instruction is matched (127 of 127); 37 targets are parts cut by
  the image border; 11 goals still have none (washers and nuts at the bottom edge).

Not verified: anything in motion; the left camera; looks later in an episode; the veto beyond the 3
relabels above.

## Third patch, against 956857e: `perception_fallback_956857e_v3.diff` (world pose; use this one)

Why: an independent audit on 400 unseen scenes confirmed detection and size (right camera: found 100 percent,
right size 95) but measured the world position handed to the plans at a median 31 mm from the true part.
The cause was in the patch, not in the fit: `xy` was a blob pixel cast onto the table at the LYING height,
which is wrong for anything with height (a standing bolt's blob centre is its mid-height), and the pose
hint was weak.

What changed:

- Detector. The best-matching silhouette is now refined by a local search over its world pose (x, y, yaw,
  and tilt for leaning; steps 4, 2, 1 mm and 6, 3, 1.5 degrees) and that pose IS the result. `Part` gains
  `head_xyz`, `tip_xyz`, `origin_xyz` (body origin), `yaw`, `alternatives`; `xy` is the part's centre at
  its true height (bolts: centre of mass, which is what `fixture.bolt_pinch` assumes); `head_px` and
  `tip_px` are the projections of the fitted model.
- Pose choice (bolts). Overlap alone cannot always separate poses, so two physical rules settle close
  calls: next to the block a bolt leans unless lying overlaps 0.03 better, or lying would put an end inside
  the block's footprint (needs the fixture pose); a bolt that fits standing within 0.06 of lying is standing.
- Leaning tilt. The silhouette barely changes with tilt, so with the fixture pose the tilt is taken from
  contact: the shank end's rim rests on the block's side face, so the tip centre is radius x sin(tilt)
  from the footprint (true to 0.1 mm on all 28 distinct leaning bolts in the truth).
- Nut size. The size of a nut is now chosen after refining every nut size whose coarse overlap came within
  0.15 (`NUT_SIZE_BY_REFINED_FIT`). Evidence is thin: instructed nut present on the hidden start frames 35
  of 40 (was 32), public frames 20 of 20 unchanged. No nut truth here; the audit should re-measure it.
- The fixture outline in the image comes from the cyan colour first, from the pose only when no cyan is
  found (a pose outline through an uncalibrated camera cut three leaning bolts).
- Policy. `_classical_estimate` passes `xy`, `pose`, `head_xyz`, `tip_xyz`, `alternatives` from the fit.
  New `bolt_posed(part, fixture)` replaces the three `bs.with_pose(bs.classify_bolt_pose(...))` calls in
  `_act`: a classical bolt keeps its fitted pose (`CLASSICAL_POSE = True`), a network bolt goes through
  `classify_bolt_pose` as before. A standing bolt has `head_known = False`. The hidden_ring branch that
  rebuilds its bolt as standing from the pixels is untouched.
- `CLASSICAL_VETO` is now False by default (in simulation it dropped a correct M16 on two starts). The
  veto still pairs parts by world distance; pairing by mask overlap is NOT done.

World error through the policy path (`scratchpad/fallback/policy_path.py`: `classical_parts` then the pose
the plans receive), 290 labelled bolts, TRUE camera and fixture, millimetres, median / p90. `xy` is
measured to the true centre of mass.

| pose | n | xy before | xy after | head before | head after | tip before | tip after | pose right before | after |
|---|---|---|---|---|---|---|---|---|---|
| lying | 194 | 2.8 / 4.9 | 1.9 / 3.9 | 1.7 / 4.9 | 2.3 / 4.1 | 1.5 / 4.8 | 3.0 / 4.7 | 186 | 192 |
| leaning | 51 | 28.4 / 43.4 | 2.4 / 4.9 | 4.1 / 7.5 | 3.8 / 8.8 | 9.1 / 60.9 | 5.4 / 16.4 | 45 | 50 |
| standing | 45 | 24.7 / 39.5 | 1.1 / 2.1 | 1.2 / 2.4 | 1.1 / 2.1 | 1.2 / 2.5 | 1.1 / 2.1 | 45 | 45 |

Targets (under 5 mm median lying and standing, under 8 leaning) are met with the true camera. "Before" head
and tip were already the policy's own reconstruction from accurate pixels, so they barely move; what was
wrong was `xy` (standing and leaning) and 14 poses. For lying bolts the policy's reconstruction is slightly
better than the fitted model (1.7 against 2.3 mm head). In-sample numbers: the pose margins were set on
these scenes.

The limit I cannot fix here: with the NOMINAL right camera the same fit is 21 to 29 mm off for every pose
(`evaluate.py --camera nominal --fixture`: head 22.2 / 38.4, tip 21.9 / 38.9), because the camera itself is
about 2 cm off. If the audit's 31 mm was measured with an uncalibrated or poorly calibrated side camera,
this patch removes the pose part of the error (up to 70 mm on standing bolts) but not the camera part.
`calibrate_sides` falls back to nominal when fewer than 6 keypoints are confident; that needs its own check.

Other numbers for v3: size 290 / 290 unchanged, head 0.6 / 1.4 px, tip 0.7 / 1.6 px, no false bolts, runtime
median 50 ms, worst 122 ms per frame when idle (the refinement costs about 25 ms).

Choice regression with the final v3 patch (`check2.py`, right and wrist start frames, flags off then on,
veto off as shipped): public run 60 goals, the 10 without a target all get one, no existing target changes,
the five "smaller bolt" seeds resolve to `bolt_m16x50` (904, 906, 911 classical; 903, 916 network, which
this replay cannot reproduce failing). Hidden frames 152 goals: 80 of the 86 without a target get one (75
before the nut change), 94 of the 95 that logged "look failed", every named size matched (132 of 132), no
existing target changed, 6 still none (the washer of seed 6 and two nuts, all cut by the bottom border).

Doubts specific to v3: no labelled scene has a LYING bolt next to the block, so the "leans unless lying is
clearly better" rule is untested against its obvious failure (13 of the 21 classical bolt targets on the
hidden frames come out leaning, which may be right or may be this rule); nut and washer world positions have
no truth here; the contact rule assumes the bolt leans on a side face of the block, tip up, head on the table.

## Known failure modes

- A part cut by the image border: size from the visible arc only. Washers and nuts near the camera sit at
  the bottom edge in about half the hidden seeds. Confidence is multiplied by 0.7 and `truncated` is set.
- A bolt overlapping the cyan block in the image (the leaning M16 case): JPEG chroma bleeds cyan into the
  shank. It cost 3 bolts in an earlier version; the current one reads them right.
- Parts already on the block (tray, bores) are ignored on purpose (blobs mostly inside the fixture outline),
  so this cannot verify a placement.
- Two parts touching make one blob and are read as one wrong part or rejected.
- A table that is grey rather than warm brown, or lit so that it is brighter than about V 100 with low
  saturation, would break the segmentation. Seen once in the data (seed 3), handled; not guaranteed.
- Leaning bolts are only modelled head-down, 40 to 70 degrees, near the block (all 51 in the data are).
- Nuts standing on an edge are detected and sized (`pose="on_edge"`), but the policy's nut grasp assumes a
  flat nut; the patch passes them through like the network path does.
- Workspace rectangle (x 0.30 to 1.02, y -0.82 to 0.68 m) is my estimate from the frames, not from the cell
  drawing. Parts outside it are ignored.

## Files

- `fallback_detect.py` detector
- `evaluate.py` the tables above (`--camera nominal`, `--overlays <dir>`)
- `test_fallback_detect.py` 56 tests: 6 recorded frames in `tests/data/` and synthetic scenes
- `perception_fallback.diff` the first patch (against 1268acd, fallback only when the network sees nothing)
- `perception_fallback_956857e.diff` the second patch (candidate merge, notes), built on the v2 detector
- `perception_fallback_956857e_v3.diff` the current patch (against clean 956857e): world pose from the fit
- `test_integration_956857e.py` 9 tests: the v3 patch applies to 956857e, merge rules, fitted pose reaches the plans
