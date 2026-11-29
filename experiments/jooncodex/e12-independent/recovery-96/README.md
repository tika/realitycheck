# Recovery on 96 paired task-4 starts

| Panel | Finishes, base → recovery | Mean score | Stops | Peak force |
|---|---|---|---|---|
| 12 compound starts | 11 → 11 | 75.68 → 75.67 | 0 → 1 | 54.5 → 234.8 N |
| 84 two-goal washer starts | 75 → 77 | 76.31 → 78.12 | 1 → 1 | 150.2 → 150.2 N |
| All 96 | 86 → 88 | 76.23 → 77.81 | 1 → 2 | 150.2 → 234.8 N |

The new stop on compound_01 seed 21 disqualifies this patch under the team’s safety gate. Recovery changed the scores of 18 of the 86 successful baseline starts. The smallest change was −2.53 and the largest was +6.18. The two extra completions were on washer tasks. No baseline completion was lost. Every requested start produced an engine score for each arm.

Baseline was ee91b38. The candidate added recovery_on_e08g.diff from dfe386a with RC_RECOVERY_TASKS=4. The recovery code in a581f54 is identical under that gate. We used 12 public compound starts from the team’s authored task-4 pack and 84 eval starts across all 21 r2 cells at 0803b90. Both arms used the v2 weights, policy-visible task 4 and A10G/EGL. We validated the mounted profile from tools/leaning_sweep_design.json at 81aa08e against all 76 available reference draws. Every logged scene field matched, including wording, part poses and positions, fixture pose, room, clutter, cameras and lighting. Initial calls with a missing profile returned HTTP 400. The corrected replay supplies every r2 row included here.

For replay, copy tools/coverage/tasks/r2_*.json from the team coverage branch into a directory and put eval-profile.json in its profiles subdirectory as eval.json. Point POSEFIT_R2_PACK to that directory and POSEFIT_PRACTICE to the compound pack. The paired.csv file lists the score and force of every baseline completion. The raw episode logs retain stop reasons.
