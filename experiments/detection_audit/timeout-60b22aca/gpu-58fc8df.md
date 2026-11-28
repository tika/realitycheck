# Policy /act timing & timeout audit: 32 episodes, 16 tasks, 16,978 /act calls

- Transport failures (`policy_timeout` / `TransportError` with `retries=0`): **0**
- Watchdog stalls (>5 s in a single call): **0**
- Cumulative `/act` seconds per episode (judged cap 90.0 s): median **2.67 s**, p90 **5.15 s**, max **6.66 s**
- Slowest `/act` call per episode (HTTP client round-trip): min **155.8 ms**, p50 **342.0 ms**, p90 **1141.9 ms**, p99 **4843.2 ms**, max **4880.9 ms**
- Slowest `policy.act()` inner time per episode: p50 **339.5 ms**, p90 **1139.2 ms**, p99 **4840.8 ms**, max **4878.4 ms**
- Calls >= 300 ms across all 16,978 calls: **26** (calls >= 100 ms: **65**)

## Slowest call per episode: distribution by what that step was doing

| phase transition | stage | episodes | median max_ms | p90 max_ms | worst ms |
|---|---|---|---|---|---|
| `approach->pick` | `nut-approach-8->descend` | 4 | 2724.8 | 4844.4 | 4880.9 |
| `approach->pick` | `approach->descend` | 6 | 556.1 | 2882.1 | 4620.8 |
| `place->place` | `lift->turn-1` | 4 | 996.1 | 1088.5 | 1127.7 |
| `new->place` | `-->standing-approach-1` | 2 | 617.0 | 617.7 | 617.9 |
| `approach->nut_relook` | `nut-approach-8->nut-edge-approach-1` | 3 | 311.3 | 360.4 | 372.7 |
| `new->approach` | `-->approach` | 3 | 166.1 | 185.6 | 190.5 |
| `new->place` | `-->approach-1` | 3 | 175.4 | 181.9 | 183.5 |
| `new->ring_act` | `-->done` | 2 | 177.5 | 179.3 | 179.8 |
| `new->bolt_relook` | `-->bolt-look` | 2 | 168.6 | 174.2 | 175.6 |
| `new->place` | `-->approach` | 3 | 168.6 | 171.2 | 171.9 |

## Every call >= 300 ms (26 total, sorted slowest first)

| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) | notes |
|---|---|---|---|---|---|---|---|---|
| `pocket_36` | 0 | 256 | 4880.9 | 4878.3 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=4851.57, classical_parts_ms_n=1, detect_parts_ms=22.86, detect_parts_ms_n=1 | goal 0: wrist classical refine; goal 0: refined by 7 mm |
| `pocket_30` | 0 | 254 | 4759.4 | 4757.1 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=4731.76, classical_parts_ms_n=1, detect_parts_ms=21.88, detect_parts_ms_n=1 |  |
| `tray_16_standing` | 1 | 92 | 4620.8 | 4617.8 | `approach->pick` | `approach->descend` | classical_parts_ms=4592.33, classical_parts_ms_n=1, detect_parts_ms=21.9, detect_parts_ms_n=1 |  |
| `bolt_and_nut_to_fixture` | 0 | 640 | 1143.4 | 1140.8 | `approach->pick` | `approach->descend` | classical_parts_ms=560.0, classical_parts_ms_n=1, detect_parts_ms=21.04, detect_parts_ms_n=1 | goal 1: wrist classical refine; goal 1: refined by 3 mm |
| `stand_16` | 1 | 164 | 1127.7 | 1125.2 | `place->place` | `lift->turn-1` | ik_solve_ms=992.87, ik_solve_n=70, upright_ms=1123.73, upright_n=2 |  |
| `bolt_and_nut_to_fixture` | 0 | 129 | 1125.9 | 1123.1 | `place->place` | `lift->turn-1` | ik_solve_ms=951.5, ik_solve_n=72, upright_ms=1121.54, upright_n=2 |  |
| `bore_16` | 1 | 164 | 996.9 | 994.0 | `place->place` | `lift->turn-1` | ik_solve_ms=914.49, ik_solve_n=64, upright_ms=992.32, upright_n=2 |  |
| `pair_16_36_any` | 1 | 164 | 995.2 | 992.9 | `place->place` | `lift->turn-1` | ik_solve_ms=913.29, ik_solve_n=64, upright_ms=991.42, upright_n=2 |  |
| `pocket_24` | 1 | 48 | 690.1 | 687.3 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=330.69, classical_parts_ms_n=1, detect_parts_ms=24.01, detect_parts_ms_n=1 |  |
| `bore_30` | 1 | 435 | 655.7 | 653.3 | `place->place` | `lift->turn-1` | ik_solve_ms=508.99, ik_solve_n=58 |  |
| `bore_30` | 1 | 0 | 620.7 | 617.7 | `new->place` | `-->standing-approach-1` | calibrate_sides_ms=5.64, calibrate_sides_ms_n=1, classify_pose_ms=3.52, detect_parts_ms=35.99, detect_parts_ms_n=3, detect_seats_ms=36.96, detect_seats_ms_n=3, fixture_fit_ms=69.13, fixture_fit_ms_n=1, fixture_right_ms=9.08, fixture_right_ms_n=1, ik_solve_ms=336.5, ik_solve_n=40 | route: other -> rc_v1; goals: [('bolt', None, None, 'hole')]; fixture refined by |
| `bore_24` | 1 | 0 | 617.9 | 614.9 | `new->place` | `-->standing-approach-1` | calibrate_sides_ms=5.6, calibrate_sides_ms_n=1, classify_pose_ms=3.47, detect_parts_ms=33.97, detect_parts_ms_n=3, detect_seats_ms=35.28, detect_seats_ms_n=3, fixture_fit_ms=67.45, fixture_fit_ms_n=1, fixture_right_ms=8.62, fixture_right_ms_n=1, ik_solve_ms=339.54, ik_solve_n=40 | route: other -> rc_v1; goals: [('bolt', None, None, 'hole')]; fixture refined by |
| `pair_24_36_any` | 1 | 0 | 616.1 | 612.9 | `new->place` | `-->standing-approach-1` | calibrate_sides_ms=5.56, calibrate_sides_ms_n=1, classify_pose_ms=3.5, detect_parts_ms=36.76, detect_parts_ms_n=3, detect_seats_ms=36.06, detect_seats_ms_n=3, fixture_fit_ms=64.22, fixture_fit_ms_n=1, fixture_right_ms=8.84, fixture_right_ms_n=1, ik_solve_ms=337.22, ik_solve_n=40 | route: m36 -> rc_v1; goals: [('bolt', None, None, 'hole'), ('nut', None, None, ' |
| `stack_24` | 1 | 55 | 560.8 | 558.1 | `approach->pick` | `approach->descend` | classical_parts_ms=531.6, classical_parts_ms_n=1, detect_parts_ms=22.64, detect_parts_ms_n=1 | goal 0: wrist classical refine; goal 0: refined by 8 mm |
| `tray_24_leaning` | 1 | 55 | 551.4 | 546.5 | `approach->pick` | `approach->descend` | classical_parts_ms=520.8, classical_parts_ms_n=1, detect_parts_ms=20.56, detect_parts_ms_n=1 | goal 0: wrist classical refine; goal 0: refined by 28 mm |
| `bore_24` | 1 | 443 | 521.7 | 519.3 | `place->place` | `lift->turn-1` | ik_solve_ms=469.16, ik_solve_n=36 |  |
| `pair_24_36_any` | 1 | 443 | 514.0 | 511.8 | `place->place` | `lift->turn-1` | ik_solve_ms=463.07, ik_solve_n=36 |  |
| `bolt_to_tray` | 0 | 50 | 505.2 | 502.3 | `approach->pick` | `approach->descend` | classical_parts_ms=478.27, classical_parts_ms_n=1, detect_parts_ms=20.1, detect_parts_ms_n=1 | goal 0: wrist classical refine; goal 0: refined by 53 mm |
| `pocket_24` | 0 | 61 | 491.0 | 488.5 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=234.91, classical_parts_ms_n=1, detect_parts_ms=21.97, detect_parts_ms_n=1 |  |
| `pair_24_36_any` | 1 | 786 | 424.6 | 422.0 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=196.56, classical_parts_ms_n=1, detect_parts_ms=22.43, detect_parts_ms_n=1 |  |
| `pair_16_36_any` | 1 | 471 | 394.5 | 392.2 | `approach->nut_relook` | `nut-approach-8->nut-edge-approach-1` | ik_solve_ms=8.21, ik_solve_n=3 | goal 1: nut on edge, tipping it flat |
| `pocket_30` | 1 | 61 | 372.7 | 370.3 | `approach->nut_relook` | `nut-approach-8->nut-edge-approach-1` | ik_solve_ms=11.48, ik_solve_n=3 | goal 0: nut on edge, tipping it flat |
| `pocket_36` | 1 | 61 | 311.3 | 308.8 | `approach->nut_relook` | `nut-approach-8->nut-edge-approach-1` | ik_solve_ms=10.38, ik_solve_n=3 | goal 0: nut on edge, tipping it flat |
| `pocket_30` | 1 | 261 | 310.2 | 307.8 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=283.45, classical_parts_ms_n=1, detect_parts_ms=21.0, detect_parts_ms_n=1 | goal 0: wrist classical refine; goal 0: refined by 16 mm |
| `bolt_and_nut_to_fixture` | 1 | 52 | 305.6 | 302.3 | `approach->nut_relook` | `nut-approach-8->nut-edge-approach-1` | ik_solve_ms=6.54, ik_solve_n=3 | goal 0: nut on edge, tipping it flat |
| `pocket_30` | 1 | 0 | 301.2 | 297.9 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=5.59, calibrate_sides_ms_n=1, classical_parts_ms=126.44, classical_parts_ms_n=1, detect_parts_ms=33.52, detect_parts_ms_n=3, detect_seats_ms=37.25, detect_seats_ms_n=3, fixture_fit_ms=66.03, fixture_fit_ms_n=1, fixture_right_ms=8.69, fixture_right_ms_n=1, ik_solve_ms=5.23, ik_solve_n=1 | route: other -> rc_v1; goals: [('nut', None, None, 'pocket')]; fixture refined b |

## Top 20 slowest calls overall

| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) |
|---|---|---|---|---|---|---|---|
| `pocket_36` | 0 | 256 | 4880.9 | 4878.3 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=4851.57, classical_parts_ms_n=1, detect_parts_ms=22.86, detect_parts_ms_n=1 |
| `pocket_30` | 0 | 254 | 4759.4 | 4757.1 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=4731.76, classical_parts_ms_n=1, detect_parts_ms=21.88, detect_parts_ms_n=1 |
| `tray_16_standing` | 1 | 92 | 4620.8 | 4617.8 | `approach->pick` | `approach->descend` | classical_parts_ms=4592.33, classical_parts_ms_n=1, detect_parts_ms=21.9, detect_parts_ms_n=1 |
| `bolt_and_nut_to_fixture` | 0 | 640 | 1143.4 | 1140.8 | `approach->pick` | `approach->descend` | classical_parts_ms=560.0, classical_parts_ms_n=1, detect_parts_ms=21.04, detect_parts_ms_n=1 |
| `stand_16` | 1 | 164 | 1127.7 | 1125.2 | `place->place` | `lift->turn-1` | ik_solve_ms=992.87, ik_solve_n=70, upright_ms=1123.73, upright_n=2 |
| `bolt_and_nut_to_fixture` | 0 | 129 | 1125.9 | 1123.1 | `place->place` | `lift->turn-1` | ik_solve_ms=951.5, ik_solve_n=72, upright_ms=1121.54, upright_n=2 |
| `bore_16` | 1 | 164 | 996.9 | 994.0 | `place->place` | `lift->turn-1` | ik_solve_ms=914.49, ik_solve_n=64, upright_ms=992.32, upright_n=2 |
| `pair_16_36_any` | 1 | 164 | 995.2 | 992.9 | `place->place` | `lift->turn-1` | ik_solve_ms=913.29, ik_solve_n=64, upright_ms=991.42, upright_n=2 |
| `pocket_24` | 1 | 48 | 690.1 | 687.3 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=330.69, classical_parts_ms_n=1, detect_parts_ms=24.01, detect_parts_ms_n=1 |
| `bore_30` | 1 | 435 | 655.7 | 653.3 | `place->place` | `lift->turn-1` | ik_solve_ms=508.99, ik_solve_n=58 |
| `bore_30` | 1 | 0 | 620.7 | 617.7 | `new->place` | `-->standing-approach-1` | calibrate_sides_ms=5.64, calibrate_sides_ms_n=1, classify_pose_ms=3.52, detect_parts_ms=35.99, detect_parts_ms_n=3, detect_seats_ms=36.96, detect_seats_ms_n=3, fixture_fit_ms=69.13, fixture_fit_ms_n=1, fixture_right_ms=9.08, fixture_right_ms_n=1, ik_solve_ms=336.5, ik_solve_n=40 |
| `bore_24` | 1 | 0 | 617.9 | 614.9 | `new->place` | `-->standing-approach-1` | calibrate_sides_ms=5.6, calibrate_sides_ms_n=1, classify_pose_ms=3.47, detect_parts_ms=33.97, detect_parts_ms_n=3, detect_seats_ms=35.28, detect_seats_ms_n=3, fixture_fit_ms=67.45, fixture_fit_ms_n=1, fixture_right_ms=8.62, fixture_right_ms_n=1, ik_solve_ms=339.54, ik_solve_n=40 |
| `pair_24_36_any` | 1 | 0 | 616.1 | 612.9 | `new->place` | `-->standing-approach-1` | calibrate_sides_ms=5.56, calibrate_sides_ms_n=1, classify_pose_ms=3.5, detect_parts_ms=36.76, detect_parts_ms_n=3, detect_seats_ms=36.06, detect_seats_ms_n=3, fixture_fit_ms=64.22, fixture_fit_ms_n=1, fixture_right_ms=8.84, fixture_right_ms_n=1, ik_solve_ms=337.22, ik_solve_n=40 |
| `stack_24` | 1 | 55 | 560.8 | 558.1 | `approach->pick` | `approach->descend` | classical_parts_ms=531.6, classical_parts_ms_n=1, detect_parts_ms=22.64, detect_parts_ms_n=1 |
| `tray_24_leaning` | 1 | 55 | 551.4 | 546.5 | `approach->pick` | `approach->descend` | classical_parts_ms=520.8, classical_parts_ms_n=1, detect_parts_ms=20.56, detect_parts_ms_n=1 |
| `bore_24` | 1 | 443 | 521.7 | 519.3 | `place->place` | `lift->turn-1` | ik_solve_ms=469.16, ik_solve_n=36 |
| `pair_24_36_any` | 1 | 443 | 514.0 | 511.8 | `place->place` | `lift->turn-1` | ik_solve_ms=463.07, ik_solve_n=36 |
| `bolt_to_tray` | 0 | 50 | 505.2 | 502.3 | `approach->pick` | `approach->descend` | classical_parts_ms=478.27, classical_parts_ms_n=1, detect_parts_ms=20.1, detect_parts_ms_n=1 |
| `pocket_24` | 0 | 61 | 491.0 | 488.5 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=234.91, classical_parts_ms_n=1, detect_parts_ms=21.97, detect_parts_ms_n=1 |
| `pair_24_36_any` | 1 | 786 | 424.6 | 422.0 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=196.56, classical_parts_ms_n=1, detect_parts_ms=22.43, detect_parts_ms_n=1 |
