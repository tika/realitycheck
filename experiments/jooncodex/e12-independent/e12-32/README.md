# e12 build on fresh fixture and task-1 stack starts

These 32 paired public starts compare e11c at ee91b38 and the full e12 build at d4eec0a. Both used the same practice pack, v2 weights and enforced protective stops in MuJoCo over HTTP on A10G/EGL. Fixture used seeds 970–985. The M24 and M30 stack cells each used seeds 31–38 with policy-visible task 1.

| Family | Finished, e11c → e12 | Mean score | Protective stops | Peak force |
|---|---|---|---|---|
| Fixture | 11/16 → 13/16 | 60.42 → 69.92 | 5 → 3 | 169.7 → 165.6 N |
| Stack | 16/16 → 16/16 | 81.56 → 82.38 | 0 → 0 | 86.1 → 86.1 N |

The combined build introduced zero new stop keys. Three fixture runs still stopped. Maximum action latency across the panel was 4.155 s for e11c and 4.387 s for e12. A family average here applies to the listed starts and gives no estimate for untested families. The local results preceded the next judge decision.
