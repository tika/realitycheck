# Noise/Dust estimator against exact gradients: a like-for-like test

Question: does training with the Noise library's Dust output-perturbation estimator give a better or
worse model than ordinary gradients, everything else equal?

Everything else is taken unchanged from `experiments/noise/train.py` on `jooncodex/astra-grasp-demo`
(commit `9bffbcf`): the dataset loader, the features, the 18 held-out episodes (seed 0), the 7 x 55 linear
readout, the Adam settings and the 552 updates. Five seeds per arm.

## Result (28 Nov, Modal CPU, `report.json`)

17,643 training and 4,677 held-out transitions.

| Arm | Held-out joint error (mrad) | Held-out gripper error | Fit time |
|---|---|---|---|
| Dust, 16 perturbations (the original setting) | 5.34 (5.25 to 5.43) | 0.061 | 0.36 s |
| Dust, 64 | 5.25 (5.20 to 5.31) | 0.061 | 1.14 s |
| Dust, 256 | 5.30 (5.24 to 5.34) | 0.060 | 4.17 s |
| Exact gradient of the same loss | 5.27 (5.16 to 5.40) | 0.060 | 0.05 s |
| Closed-form least squares | 5.17 | 0.060 | 0.01 s |
| Predict no motion | 4.39 | 0.478 | 0 |

The Dust estimate of the output gradient has cosine 0.80, 0.94 and 0.98 to the exact one at 16, 64 and
256 perturbations.

## What it says

- The estimator does what it claims: it reaches the same held-out error as the exact gradient, within
  the spread between seeds.
- On this model it has no advantage: the exact gradient is 7 times faster and least squares is better
  than both.
- Every trained arm has a larger joint error than predicting no arm motion at all. Only the gripper is
  learned. The limit is the model and its features (a linear readout of a 4 x 3 pixel wrist image), not
  the training rule.

## What it does not say

- Nothing about Dust on a deep network, where backpropagation is the expensive part. This is one
  linear model.
- The error metric is the original script's mean absolute error, while training minimises squared
  error; that favours "no motion" somewhat on a dataset with many still frames.
- Batch order differs from the original script's run (the split is identical); five seeds cover that.

## Reproduce

```sh
git archive origin/jooncodex/astra-grasp-demo experiments/noise/train.py policy rc_sdk | tar -x -C experiments/noise_ab/repo
modal run experiments/noise_ab/ab_modal.py
```

(`mkdir experiments/noise_ab/repo` first; the folder is ignored by git so the other branch's code is
not copied into this one.)
