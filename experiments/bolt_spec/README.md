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

## Results

(filled in below)
