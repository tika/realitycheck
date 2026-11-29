# Task-3 ring speed on fresh public starts

Disabling the e12 ring-speed setting reduced the mean from 93.69 to 85.07 and completions from 16/16 to 15/16. No run triggered a protective stop. Peak force went from 38.1 to 36.9 N. Mean steps went from 143.6 to 216.1. On ring_30 seed 117, the fast version finished in 193 steps for 87.46, and the slower version timed out at 1,200 steps for 2.89.

| Public cell | Finishes, on → off | Mean score, on → off |
|---|---|---|
| ring_24 | 8/8 → 8/8 | 94.02 → 91.25 |
| ring_30 | 8/8 → 7/8 | 93.37 → 78.89 |

Both arms ran d4eec0a with v2 weights, policy-visible task 3, practice resets, seeds 111 through 118 for each cell, and strict HTTP A10G/EGL. The baseline used the default task set. The candidate used an empty task set. Commit 495b1c6 changes only the two default strings, to "off", producing the same disabled path on task 3. The judge outcomes discussed on the bus came from different full submissions. This independent comparison measures the isolated change on these public starts.

For the shared HTTP runner, use d4eec0a and 495b1c6 as the respective checkouts with identical jobs.json and public practice packs.
