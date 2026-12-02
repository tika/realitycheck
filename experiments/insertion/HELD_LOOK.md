# Held-bolt look

## Full-policy benchmark

Task `bolt_and_nut_to_fixture`, seeds 900 through 919, Natalie export `85c3dbc`, supplied `natalie_weights/rc_v1` at revision `8488f02`. All runs use the same full policy, unmodified Mover and 1,200-step engine budget. Every control step calls the policy. Reported steps include the full budget for timeouts. The simulator serves the public profile. It rejected `eval` because no eval task pack is mounted.

| Held look | Completions | Small bolt seated | Protective stops | Episodes over measured force limit | Mean steps | Mean points |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Off | 6/20 | 14/20 | 0 | 12 | 1,048.55 | 27.12 |
| On, vision only | 6/20 | 14/20 | 0 | 12 | 1,045.60 | 27.69 |
| On, final plan | 6/20 | 14/20 | 0 | 12 | 1,046.65 | 27.73 |

Port 8092 reports `safety_stop=measure`. Joint, work envelope and flange-speed stops are always enforced. Force, momentum and power are measured with this setting. All first crossings in both enabled arms happened during nut lowering or release. All six completions in each arm crossed the force limit. Full enforcement remains untested on this server.

The seed-level outcomes match between baseline and vision only. On seven accepted M16 fits, the median replay tip error was 1.87 mm before fitting and 2.28 mm after. Seed 900 improved from 2.20 mm to 0.65 mm. Seed 914 had a 39.76 mm prior error, outside the search, and seated after release anyway. The replay errors give mixed evidence on measurement accuracy.

Per-seed rows and stage traces are in `.bench/held-baseline-measure.jsonl`, `.bench/held-candidate-measure.jsonl` and `.bench/held-release-measure.jsonl`. The final plan changed timing and points on seed 918. It went from 609 to 630 steps and from 75.371 to 76.203 points. An off-mode rerun on the final code matched the original baseline for that seed, including all Mover stage logs.

## Where the baseline lost the bolt

All 14 baseline runs that reached insertion with the intended M16 seated it. The other six failed as follows. A loaded insertion plan can fail before the bore.

| Seed | Evidence |
| ---: | --- |
| 901 | The M16 remained leaning. The policy declined insertion because it had no head direction. The nut seated. |
| 904 | The selector sent the M24 decoy to the M24 bore. The M16 tip stayed about 125 mm laterally from its mouth. |
| 905 | The M16 path reached lift with a fully closed, empty grasp. The planned pinch was about 67 mm from the start-pose shaft pinch. |
| 906 | The detector supplied no usable bolt target. The M16 stayed leaning. |
| 907 | The M16 path reached lift with a fully closed, empty grasp. The planned pinch was about 53 mm from the start-pose shaft pinch. |
| 911 | The selector sent the M24 decoy to the M24 bore. The M16 tip stayed about 141 mm laterally from its mouth. |

## Earlier post-turn misses

Earlier isolated-insertion traces include five cases that reached the bore. These earlier runs are supplemental. Distances are from the actual bore mouth.

| Task / seed | Trace evidence |
| --- | --- |
| M16 fixture / 3 | Tip 3.9 mm off-axis and 2.1 mm below at release. At retreat it was 16.5 mm off-axis and 19.9 mm above. The bolt moved out while the fingers cleared. |
| M16 fixture / 15 | Tip 1.7 mm off-axis and 2.1 mm above at release. It moved 31.4 mm off-axis by retreat. The movement during finger clearance is consistent with contact after a shallow release. |
| M16 fixture / 13 | Tip began descent 4.7 mm off-axis. Mover timed out 11.6 mm short of target, with no release. The blockage is consistent with contact at the lead-in or at the fingers. |
| M24 bore / 7 | Tip 2.1 mm off-axis and 15.2 mm below at release. Final axis tilt was 20 degrees and bearing height was 47.3 mm high. The bolt entered but did not fall through to its seat. |
| M30 bore / 0 | Tip began descent 2.5 mm off-axis. Mover timed out 14.5 mm short with no release. Final tilt and lateral position passed, but the bolt stayed high. The contact point is unknown. |

Two more full-policy replays found earlier failures. Seed 927 reached lift with an empty gripper. Seed 933 selected the leaning M16 and timed out in `descend`, 18.1 mm from the pickup target. Neither reached the held look.

I replayed fixture seeds 3, 13 and 15 on port 8092 with exact initial part and fixture geometry to isolate the plan. Seeds 3 and 13 seated in both original modes. Seed 15 reproduced a post-turn failure in both modes. It timed out 5.1 mm from the insert target with the tip 2.7 mm off-axis and 1.2 mm above the actual mouth. The vision fit was inconclusive.

`insert_plan.py` now lets a leaning M16 with the callback attached settle and release at its achieved pose after a short descent if it is 4 to 8 mm short, above target and within 4 mm laterally. With a larger miss, Mover still requires its normal reach condition. The path with no callback uses the original stages. In the isolated replay, seed 15 seated in 310 steps at a peak force of 62.9 N with zero stops. The tip went from 1.8 mm above the mouth at release to 24.3 mm below at retreat. Seeds 3 and 13 still seated. These checks used replay geometry at initialization to isolate the motion failure, so they are separate from the camera-only full-policy table.

## Integration

The held-look stage uses the planner's existing `part.measure_held(kin, q)` hook. The policy exposes the current observation only while Mover resolves the stage. The estimator fits an ISO bolt silhouette near the planned grip transform in the exact current wrist camera. It can also use calibrated side views when their silhouettes agree. The fit uses NumPy for the camera geometry and search, and OpenCV for convex hulls, rasterization and dilation. Natalie's `perception.py` already imports `cv2` in `Perception.orient` for nut contours. JPEG decoding delegates to the policy's existing decoder.

1. At the root of Natalie's policy repository, apply `held_look_policy.diff` with `patch -p1 -i /absolute/path/to/held_look_policy.diff`.
2. Copy `held_look.py` and `insert_plan.py` into `policy/rc_v1/`. The policy uses existing weights and enables the callback through `NataliePolicyV1.use_held_look`.
3. To reproduce, run `sim_check_held_look.py` with the policy environment and the pack's `engine` directory on `PYTHONPATH`. The default compares both arms sequentially on port 8092 and writes `.bench/held_look.jsonl`. The harness builds `.bench/policy_patched/` from the read-only export. Pass `--require-enforce` to reject a measure-mode server.

## Scope and limitations

- The near-target release is limited to leaning M16 with an attached callback. Its position gate uses the arm target and measured joints as a proxy for contact.
- The fitter approximates the bolt and finger pads with drawing-based geometry. It rejects weak fits and the planner retains its existing alignment if a fit would leave too little clearance. The fit has a bounded search around the grasp prior. Large shifts, dropped bolts, gray backgrounds and occluded side views can defeat it.
- Side cameras are calibrated from the initial fixture keypoints. The wrist pose comes from the same observed joints as the callback frame.
- The benchmark uses replay pose and the pack's goal checks to identify missing placements and diagnose motion. The full policy receives only the observation. Placement attribution is left unknown if the final poses and first-met fields disagree with the engine score.
- The paired public runs compare only these seeds. Captured public wrist frames informed the fitting tolerances.
