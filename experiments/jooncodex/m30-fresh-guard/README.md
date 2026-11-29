# Fresh-seed M30 stack guard check

Completions 30→30 of 32, mean score 78.74→79.259, mean Q 0.7048→0.7584, mean steps 558.19→567.28, stops 0→0, >150 N 0→0. Lost [], gained [].

Keep the M30 guard on this evidence.

Policy pins are 726771cf0a816051d8b5df5195c45fed0ad50f11 and 90b33b90b4f4a4ecefe4a1d88cdfc0a6e68508dc. Both loaded the same rgb_seg_v2_best.pt and used RC_STACK_GUARD_TASKS=* and RC_SAFETY_STOP=enforce. All seed pairs ran on the native HTTP simulator with EGL. The base practice pack is stack_30 from tika/realitycheck on keanu/perception. The fixed-pose packs set the target bolt spawn pose to leaning, lying or standing. The practice profiles default to the engine reset. Seeds 8 through 15 are included. These are practice measurements.

| Target bolt spawn | Mean score, baseline → guard | Mean Q, baseline → guard | Completions |
|---|---:|---:|---:|
| stack_30 | 73.698 → 74.58 | 0.6209 → 0.6984 | 7 → 7 |
| stack_30_leaning | 82.654 → 82.586 | 0.8267 → 0.8331 | 8 → 8 |
| stack_30_lying | 87.874 → 87.335 | 0.7974 → 0.789 | 8 → 8 |
| stack_30_standing | 70.736 → 72.534 | 0.5742 → 0.7133 | 7 → 7 |
