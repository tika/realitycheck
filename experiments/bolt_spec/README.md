# Bolt pose specialist (wrist survey view)

One small network (ResNet18, ImageNet init) reads the close oblique wrist survey view of a bolt and gives its
size class, rest pose (lying / standing on its head / leaning on the fixture), head-centre and shank-tip pixels
(heatmaps + soft-argmax), the heights of those points, and a `valid` score that lets it abstain. The wrist
camera's pose is exact from forward kinematics, so 3D comes from casting each pixel onto its height plane
(drawing heights for lying and standing, a solved tilt for leaning).

Same recipe as jooncodex's specialists (experiments/astra_act_pocket: scenes.py, vision.py): render labelled
wrist views from the organisers' engine at the pose the policy will look from, train a small model, call it
at that pose and hand the estimate to the team's scripted stages.

## Files

| File | What |
| --- | --- |
| `scenes.py` | renders survey views: synthetic bolt tasks (any size and pose, 0-2 distractor bolts, a nut or washer, clutter; spawn anchors over the whole table incl. the far / far-right zone and the +y side), public and wide eval profiles, all four rooms (public resets weighted to real_cell 0.4, industrial_bay 0.25, workshop 0.25, office 0.1), survey pose from `policy/rc_v1/survey.survey_pose` aimed at the bolt centre plus a side-camera-like error (sigma 12 mm, max 40 mm), tilt 12 or 24 deg, range 0.38-0.46 m, joint jitter; views aimed at nuts / washers / empty table for the abstain class |
| `train.py` | training and held-out evaluation (per size, pose, room; 3D errors with the exact camera) |
| `compare.py` | the specialist vs the current wrist estimators on the same views (P1 classical silhouette fit; part network + pixel rule) |
| `../../policy/rc_v1/bolt_specialist.py` | the network and the survey estimator `est(part_id, image, camera, joints, rough_target, fixture)` |
| `../../policy/rc_v1/survey.py` | the survey layer's hook (copied from natalie/survey-layer da2b6cf) |
| `../../tools/modal_bolt_data.py`, `../../tools/modal_bolt_train.py` | rendering, training and comparison on Modal |

## Data

25,130 training views (360 synthetic tasks x 30 seeds, about 70 views per task), all three sizes, all three rest
poses, 0-2 distractor bolts, nuts / washers, clutter, the public and the wide eval profile
(`~/Desktop/hackathons/rc-data/wide_profile/profiles/eval.json`: camera jitter 5 cm / 3 deg, fixture 6 cm / 35 deg,
clutter 3 touching), all four rooms. Held out: 2,256 views of 32 other synthetic tasks (jobs 10000-10031) and 747
views of the practice tasks stand_16/24/30, bore_24/30, pair_16_30_any, pair_24_36_any, tray_30_leaning (seeds
60000-60039, bore_16 renders the same scenes as stand_16). Training: 10 epochs, AdamW one-cycle 1e-3, batch 128,
colour / blur / noise jitter on the GPU, crop centre jitter 10 px; about 4 min on one A10G.

## Offline accuracy (held-out practice-task views, same views for every estimator)

The bolt nearest the aim point within the survey gate (6 cm); "right" counts a miss as wrong. 710 bolts, 127 views
with no bolt near the aim point (the specialist uses its own size reading here, not the true size).

| Estimator on the survey view | found | size right | pose right | head mm median / p90 | tip mm | centre xy mm | false on empty | ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| P1 classical silhouette fit | 89.3% | 88.5% | 87.7% | 1.7 / 3.1 | 2.4 / 5.5 | 1.4 / 3.4 | 0.8% | 380 |
| part network + pixel rule | 27.7% | 22.4% | 16.5% | 10.7 / 28.6 | 11.0 / 110 | 5.1 / 32 | 0% | 85 |
| **bolt specialist** | **100%** | **100%** | **100%** | **0.6 / 1.3** | **0.8 / 1.6** | **0.5 / 1.0** | **0%** | **26** (2 CPU threads) |

Pose right by true pose: lying 462 bolts P1 88.7% / net 17.7% / specialist 100%; standing 104: 82.7% / 6.7% / 100%;
leaning 144: 88.2% / 19.4% / 100%. By room (pose right, P1 vs specialist): real_cell 82% vs 100% (262 bolts),
office 84% vs 100%, industrial_bay 95% vs 100%, workshop 95% vs 100%; specialist head error median 0.6-0.7 mm in
every room.

Leaning bolts (practice views, 131): label 100%, head 0.66 / 1.19 mm, tip 0.80 / 1.86 mm, tilt error 0.36 / 1.26
deg (median / p90). Standing (91): label 100%, tilt error 0.6 / 1.2 deg. Lying (409): 100%.

Synthetic held-out tasks (1,791 bolts, 465 empty views): size 99.94%, pose 99.94% (one standing bolt read as lying),
head 0.67 / 1.5 mm, leaning tilt error 0.54 / 1.7 deg; abstains on 99.4% of empty views, answers on 99.7% of bolts.

The part network was trained on views from the look pose and rarely detects bolts from the close oblique survey
pose; P1 misses about one bolt in nine there (most often in real_cell).

## Using it from policy code

```python
from policy.rc_v1.bolt_specialist import BoltSpecialist
from policy.rc_v1.perception import decode_jpeg, part_rest_height
spec = BoltSpecialist(weights_dir() / "bolt_spec" / "bolt_spec.pt")    # once, in load(); ~26 ms per call on CPU
img = decode_jpeg(obs["images"]["wrist"])                               # taken at (or near) the survey pose
cam = self.kin.wrist_camera(q)                                          # exact wrist camera from the joints
aim = np.r_[rough.xy, part_rest_height(rough.part_id)]                  # where the bolt roughly is (world)
e = spec.estimate(img, cam, aim, part_id=rough.part_id, fixture=st.fixture)
if e and e["valid"] > 0.6 and e["pose_p"].max() > 0.6 and e["rest_pose"] == "leaning":
    head, tip = e["head_xyz"], e["tip_xyz"]       # world metres; head on the table, tip against the face
    axis, tilt = e["axis"], e["tilt_deg"]         # unit vector tip -> head (world), degrees from vertical
    lean_dir = -axis[:2] / np.linalg.norm(axis[:2])   # horizontal direction the shank leans towards
    on_fixture = e["leans_on"] == "fixture"       # "fixture" | "other" | None (no fixture given)
```

`estimate` also returns `xy` (centre of mass for lying bolts, else the head-tip midpoint), `yaw`, `size` and
`size_p`, `confidence` (valid x pose probability), `residual` (metres the head-tip distance is off the drawing),
`head_px`, `tip_px` and `ms`. The view should be the survey layer's oblique look (`survey.survey_pose`, tilt 12-24
deg, range 0.38-0.46 m): the network was trained on it. `__call__` is the survey-layer hook
`est(part_id, image, camera, joints, rough_target, fixture) -> SurveyEstimate | None` (abstains below valid 0.6 or
pose probability 0.6, or when the head-tip distance is off the drawing by more than 2 cm).

## In the policy

`RC_BOLT_SPECIALIST=1` (policy/rc_v1/policy.py): before any bolt goal, with at least 450 steps left and the arm at
the look pose, the wrist moves to `survey.survey_pose` over the target (about 50 steps), the estimators in
`RC_BOLT_SPEC_ORDER` (default `spec,p1`: the specialist, then the classical fit on the same view) replace the
target's position, rest pose and 3D head / tip when the answer is within 6 cm and of the same size class, and the
arm returns to the look pose (about 50 steps) before the usual plans. Weights: `RC_WEIGHTS_DIR/bolt_spec/bolt_spec.pt`.

## End to end (Modal L40S, judged safety stop, router entry `policy.router:RouterPolicy`)

Matched starts, weights rc-weights-2148 + `bolt_spec/` (commit dd20989, survey on every bolt goal). Base: the
same branch with `RC_BOLT_SPECIALIST=0` for bore and the public tasks; for stand and pair the `h2_fix_hidden` run
of natalie/hidden2-fix on the same starts. Mean counts failed episodes at their engine score.

| Task (seeds) | base done | specialist done | base mean | specialist mean | stops base / spec |
| --- | ---: | ---: | ---: | ---: | ---: |
| bore_16 (0:8) | 2/8 | 4/8 | 22.9 | 45.2 | 0 / 0 |
| bore_24 (0:8) | 6/8 | 7/8 | 62.9 | 72.0 | 0 / 0 |
| pair_16_24_bn (0:8) | 2/8 | 4/8 | 21.1 | 39.3 | 0 / 0 |
| pair_16_30_any (0:8) | 2/8 | 3/8 | 24.4 | 34.1 | 0 / 0 |
| pair_24_36_any (0:8) | 4/8 | 3/8 | 41.3 | 33.1 | 0 / 0 |
| stand_16 (0:8) | 5/8 | 5/8 | 61.2 | 57.9 | 0 / 0 |
| stand_24 (0:8) | 5/8 | 5/8 | 61.4 | 58.0 | 0 / 0 |
| stand_30 (0:8) | 5/8 | 5/8 | 61.7 | 58.2 | 0 / 0 |
| bolt_and_nut_to_fixture (900:920) | 14/20 | 17/20 | 56.9 | 66.9 | 0 / 0 |
| bolt_to_tray (900:920) | 19/20 | 18/20 | 92.3 | 85.1 | 0 / 0 |
| **all 104** | **64** | **71** | | | **0 / 0** |

Changed outcomes: 10 starts gained (bore_16 0, 7; bore_24 5; pair_16_24_bn 0, 7; pair_16_30_any 7; pair_24_36_any 5;
bolt_and_nut_to_fixture 904, 916, 918) and 3 lost: pair_24_36_any 3 and 6 lost the later M36 nut goal after
the same bolt insertion (the bolt estimate moved 1 mm; the nut pick then missed where the base's classical wrist
refine had found it), bolt_to_tray 916 (a standing M30x100, estimate moved 2 mm, the tipped descent stalled at 108 mm).
The specialist answered on all 89 bolt goals it surveyed (54 ms per call on the container CPU, 2 threads),
changed one rest pose (fixture 911: lying -> leaning, moved 21 mm, completed in both) and moved the estimate by a
median 3 mm (max 41 mm). The stand failures (seeds 0, 5, 7) are leaning bolts, correctly read as leaning, whose plan
is declined in both runs ("a leaning bolt needs a lay-flat and re-pick"); this is where natalie's direct leaning
grasp comes in.

The survey costs about 100 steps (50 there, 50 back to the look pose), which takes 3-7 points of speed bonus off
episodes that complete anyway, and tray and stand goals gained nothing here. So the default is now
`RC_BOLT_SPEC_GOALS=hole`: only bolt-into-bore goals are surveyed, and tray and stand goals run the base code path.
Assembled from the measured runs above (hole tasks from the specialist run, tray and stand from the base), that gives
practice 36/64 (base 31/64, mean 51.0 vs 44.6) and public 36/40 (base 33/40, mean 79.6 vs 74.6), 0 protective stops.
`RC_BOLT_SPEC_GOALS=all` gives the measured all-goals behaviour.

Per-episode rows: [e2e-rollouts.jsonl](e2e-rollouts.jsonl) (`python experiments/bolt_spec/e2e_table.py` rebuilds it).

## Reproduce

```sh
~/Desktop/hackathons/rc-venv/bin/modal run tools/modal_bolt_train.py::main --epochs 10 --name v1   # renders + trains, ~12 min
~/Desktop/hackathons/rc-venv/bin/modal run tools/modal_bolt_train.py::compare --split practice --model v1   # needs tools/modal_bolt_data.py --practice renders in the volume
RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-bolt RC_EVAL_GPU=L40S RC_BOLT_SPECIALIST=1 \
  ~/Desktop/hackathons/rc-venv/bin/modal run tools/modal_eval.py --entry policy.router:RouterPolicy \
  --task bore_16,bore_24,pair_16_30_any,pair_16_24_bn,pair_24_36_any --seeds 0:8 --per-container 4 --name bspec_check
```
