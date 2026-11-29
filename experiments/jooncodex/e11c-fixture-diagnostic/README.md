# Which pose limits fixture placement?

On exact e11c, fixture-center XY error averaged 0.195 mm across 16 starts, with a maximum of 0.433 mm. The team’s 0.5 mm trigger for training a fixture keypoint network was never reached. Including yaw, the M16 bore center was within 0.449 mm on every start. The farther M30 pocket reached 0.642 mm on seed 904. Fourteen runs finished. Force stops ended runs 904 and 906 at 154.3 and 155.3 N.

| Quantity | Starts with held samples | Median of within-start medians | Range across starts |
|---|---:|---:|---:|
| M30 nut, placement, hand-local Y (true minus modeled) | 15 | +0.71 mm | +0.70 to +0.74 mm |
| M16 bolt, insertion, hand-local Y (true minus modeled) | 15 | +0.69 mm | −0.58 to +2.02 mm |
| M16 bolt, insertion, hand-local X (true minus modeled) | 15 | +3.84 mm | −0.53 to +8.28 mm |
| M16 bolt, insertion, hand-local Z (true minus modeled) | 15 | +1.76 mm | +0.33 to +3.61 mm |
| M16 bolt, insertion, world XY center error | 15 | 1.54 mm | 0.64 to 3.32 mm |
| M16 bolt, insertion, 3-D tip error | 15 | 4.68 mm | 1.53 to 8.39 mm |
| M16 bolt, turn, world XY center error | 15 | 1.65 mm | 0.94 to 7.30 mm |

The nut shows a repeatable pad offset. The bolt varies by start and axis. The table measures pose discrepancy and cannot establish which correction improves scored placement. The separate paired controller experiments test that question.

## How to reproduce

The policy was keanucz/realitycheck-policy at ee91b38599c7c8bbd4f375a76295cee9b518266e with the v2 segmentation weights. Modal used an A10G, EGL and protective stops. Seeds 900 through 907 used practice resets and 908 through 915 used randomized eval resets. Sim truth was recorded only by the diagnostic outside the policy. A unique part type was required for each match.

The raw first pass, `diag.jsonl`, sampled the controller after it produced an action. For multi-action turns that compares the predicted hand several steps ahead with the current physics state. The second pass, `aligned.jsonl`, expresses the policy’s latched object transform in the physical gripper frame at the observation instant. Both passes produced the same successes and stop keys. Use the second pass for held-pose measurements. Recompute with `python3 summarize.py`. Samples are taken at policy-call boundaries at least five physics steps apart. Last samples can precede release.

To rerun the benchmark, set RC_DIAG_ENGINE to the contestant engine directory, RC_DIAG_POOL to the calibrated catalog pool, RC_DIAG_PRACTICE to the practice pack, RC_DIAG_POLICY to the pinned policy checkout, and RC_DIAG_WEIGHTS to the segmentation weights folder. Run `modal run modal_runner.py` in a fresh output directory containing the script.

We consulted the public project descriptions for their use of multiview perception and simulation-generated evidence. This probe uses the team’s own pose estimator and the contestant simulator. [FHL-08 brain](https://github.com/FHL-08/reality_check_brain) · [FHL-08 learn](https://github.com/FHL-08/reality_check_learn)
