# Noise/Dust estimator against exact gradients: a like-for-like test

Question: does training with the Noise library's Dust output-perturbation estimator give a better or
worse model than ordinary gradients, everything else equal?

Everything else is taken unchanged from `experiments/noise/train.py` at commit `9bffbcf`
(`jooncodex/astra-grasp-demo`): the dataset loader, the features, the 18 held-out episodes (seed 0), the
7 x 51 linear readout, the Adam settings and the 552 updates. Five seeds per arm; a seed fixes the batch
order, which is identical for every arm, and perturbations come from a separate random stream.

## Result (28 Nov, Modal CPU, `report.json`)

17,643 training and 4,677 held-out transitions. A held-out frame counts as "moving" when the
demonstrated arm step is over 5% of the largest allowed step: 3,268 frames are.

| Arm | Joint error, all frames (mrad) | Moving frames | Still frames | Gripper error | Fit time |
|---|---|---|---|---|---|
| Dust, 16 perturbations (the original setting) | 5.33 | 6.17 | 3.37 | 0.063 | 0.34 s |
| Dust, 64 | 5.29 | 6.14 | 3.32 | 0.060 | 1.11 s |
| Dust, 256 | 5.28 | 6.13 | 3.32 | 0.060 | 4.09 s |
| Exact gradient of the same loss | 5.27 | 6.12 | 3.31 | 0.060 | 0.05 s |
| Closed-form ridge regression (penalty 0.001) | 5.17 | 6.04 | 3.17 | 0.060 | 0.01 s |
| Predict no motion | 4.39 | 6.22 | 0.15 | 0.478 | 0 |
| Hold the current gripper opening | | | | 0.098 | |

The Dust estimate of the output gradient has cosine 0.80, 0.94 and 0.98 to the exact one at 16, 64 and
256 perturbations.

## What it says

- The estimator does what it claims: with the same batches its mean joint error over all held-out
  frames is within 1% of the exact gradient's. On the gripper the 16-perturbation arm is 4% worse
  (0.0625 against 0.0600); at 64 and 256 perturbations the gap closes.
- On this model it has no advantage: the exact gradient is about 7 times faster than Dust with 16
  perturbations, and ridge regression in closed form is better than both (it carries a small penalty,
  so it is a close neighbour of the same loss, not the identical objective).
- The model learns very little about arm motion. On moving frames the trained arms are 1 to 3% better
  than predicting no motion (6.04 to 6.17 against 6.22 mrad). On still frames they are far worse (3.2 to
  3.4 against 0.15 mrad): they move the arm when the demonstration holds still. That is why the
  all-frames error is worse than doing nothing.
- The gripper is learned, but less than the headline suggests: 0.060 against 0.098 for simply holding
  the current opening (and 0.478 for a constant zero).
- So, for this loss, the training rule is not what holds the result back: three ways of fitting the
  same readout land in the same place. Whether the features or the squared-error objective is the
  limit is not settled here: every arm was fitted on squared error and scored on absolute error, and a
  readout fitted directly for absolute error was not tried.

An earlier version of this page said "every trained arm is worse than predicting no motion; only the
gripper is learned". That was too strong: it rested on the all-frames average alone. The Codex review of
this change asked for the moving-frame split and the hold-current baseline, which give the picture above.

## What it does not say

- Nothing about Dust on a deep network, where backpropagation is the expensive part. This is one
  linear model.
- The error metric is the original script's mean absolute error, while training minimises squared
  error.
- The joint labels are the original loader's: consecutive target differences, each clipped to the step
  limit. A large jump followed by a hold is therefore labelled short of the demonstration. Kept for a
  like-for-like test; not corrected here.
- The gripper "hold" baseline compares the observed opening with the commanded one; if those are on
  different scales the 0.098 is pessimistic.

## Reproduce

```sh
set -e                                             # stop if any step fails: never launch on a stale folder
git fetch origin jooncodex/astra-grasp-demo        # 9bffbcf is on that branch, not in this one's history
rm -rf experiments/noise_ab/repo && mkdir -p experiments/noise_ab/repo
git archive 9bffbcf experiments/noise/train.py policy rc_sdk | tar -x -C experiments/noise_ab/repo
modal run experiments/noise_ab/ab_modal.py
```

The `repo` folder is ignored by git so the other branch's code is not copied into this one.
