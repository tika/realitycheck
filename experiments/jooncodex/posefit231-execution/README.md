# 04:01 integration decision

Hold the execution branch. The final candidate also missed the release gate. [Final 153 matched starts](held/e934222/summary.json), [per-start measurements](held/e934222/paired.csv), [cumulative patch](held/e934222/posefit-execution.diff) and [export selftest](held/e934222/selftest.txt).

# Integration status

Hold both `7d59bcf` and `7041e2c`. Both lost stack seed 11302 in the full HTTP harness and exceeded the one-point family regression threshold. See [first HTTP comparison](held/7d59bcf/summary.json) and [second HTTP comparison](held/7041e2c/summary.json). The direct GPU comparison below is superseded for integration decisions.

# PoseFit execution gate

Policy commit `7d59bcf260b15feb3856934dbfeedfde07e662f1` on `08e022b7eb04d340ca90c5d4e4f98a8eef73ce68`. Both arms use the weight blob `6839e10f31d09d2ac7d14119129a8df9ab978f6f` from `2a1a6d67206311d0a8572ab3b7ff13093d1d9bed`.

Both runs used Modal A10-class GPUs in the likethemonth workspace. The supplied suite contributes 129 calibrated or supplemental starts and 24 extra stand starts. Both arms ran the same pack 60b22aca engine with the same profiles, seeds, action parsing and physics steps. The harness rendered a camera on access at the current state with the engine JPEG encoder. The policy used only contract observations. Action timing excludes fixture-side rendering and encoding. Safety used the judged measurement mode with joint, workspace and speed stops active.

| Family | Completed | Raw score | Mean steps on starts both completed | Above 150 N |
|---|---:|---:|---:|---:|
| tray | 12 → 12 / 12 | 103.67 → 103.59 | 175.5 → 176.5 | 0 → 0 |
| fixture | 15 → 17 / 24 | 53.10 → 59.23 | 453.8 → 445.1 | 5 → 3 |
| stack | 26 → 26 / 27 | 78.26 → 78.79 | 431.7 → 435.7 | 1 → 1 |
| stand | 21 → 21 / 21 | 95.32 → 95.26 | 317.2 → 318.4 | 1 → 1 |
| ring | 17 → 19 / 24 | 64.37 → 75.19 | 145.4 → 147.8 | 1 → 1 |
| pair | 18 → 19 / 21 | 69.89 → 73.35 | 531.2 → 532.9 | 6 → 6 |
| pr20_stand_j3 | 23 → 23 / 24 | 90.69 → 90.61 | 342.8 → 344.5 | 0 → 0 |

The baseline scored 81.99 in official run #231. See the two predict.txt files for the proxy estimates, ranges and calibration coverage. Only three non-Core6 pair starts contribute to that family estimate. The extra 24 stand starts test safety and are excluded from the proxy. Each family’s step average above uses only starts completed by both policies.

The unified diff contains only the two policy files. It resolves a uniquely upright ring target from fitted bolt orientations, checks the held nut against the instructed size using the measured jaw opening, and retreats toward the measured pre-insertion posture when a low inter-goal lift stalls. Survey masks are evaluated per frame and pose fitting uses a single worker with bounded waits.

Modal baseline app `ap-zYIuimFlhijzQ5Z5f8FGj7`, candidate app `ap-xZh6GHygFC1wfKJChUkJ8T`. See paired.csv for individual force crossings, latencies, steps and scores. The all.jsonl files include every start and controller stage counts. The results.jsonl files exclude the 24 supplemental stand checks for calib.py predict.
