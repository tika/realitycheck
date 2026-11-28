# Policy /act timing & timeout audit: 10 episodes, 5 tasks, 4,036 /act calls

- Transport failures (`policy_timeout` / `TransportError` with `retries=0`): **0**
- Watchdog stalls (>5 s in a single call): **0**
- Cumulative `/act` seconds per episode (judged cap 90.0 s): median **1.31 s**, p90 **1.94 s**, max **2.22 s**
- Slowest `/act` call per episode (HTTP client round-trip): min **268.3 ms**, p50 **293.5 ms**, p90 **393.8 ms**, p99 **415.6 ms**, max **418.0 ms**
- Slowest `policy.act()` inner time per episode: p50 **292.1 ms**, p90 **392.3 ms**, p99 **414.2 ms**, max **416.6 ms**
- Calls >= 300 ms across all 4,036 calls: **6** (calls >= 100 ms: **21**)

## Slowest call per episode: distribution by what that step was doing

| phase transition | stage | episodes | median max_ms | p90 max_ms | worst ms |
|---|---|---|---|---|---|
| `approach->pick` | `approach->descend` | 1 | 418.0 | 418.0 | 418.0 |
| `nut_relook->approach` | `nut-tip-settle->nut-approach-1` | 1 | 391.1 | 391.1 | 391.1 |
| `new->approach` | `-->nut-approach-1` | 4 | 311.6 | 314.7 | 315.5 |
| `new->place` | `-->approach` | 4 | 273.3 | 275.4 | 276.1 |

## Every call >= 300 ms (6 total, sorted slowest first)

| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) | notes |
|---|---|---|---|---|---|---|---|---|
| `bolt_and_nut_to_fixture` | 0 | 640 | 418.0 | 416.6 | `approach->pick` | `approach->descend` | classical_parts_ms=184.3, classical_parts_ms_n=1, detect_parts_ms=45.22, detect_parts_ms_n=1 | goal 1: wrist classical refine; goal 1: refined by 3 mm |
| `pocket_36` | 1 | 237 | 391.1 | 389.6 | `nut_relook->approach` | `nut-tip-settle->nut-approach-1` | calibrate_sides_ms=1.96, calibrate_sides_ms_n=1, classical_parts_ms=59.01, classical_parts_ms_n=1, detect_parts_ms=207.0, detect_parts_ms_n=3, detect_seats_ms=116.19, detect_seats_ms_n=3, ik_solve_ms=0.91, ik_solve_n=1 | goal 0: classical detector supplied nut_m36 |
| `pocket_36` | 0 | 0 | 315.5 | 314.2 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.61, calibrate_sides_ms_n=1, classical_parts_ms=39.37, classical_parts_ms_n=1, detect_parts_ms=141.77, detect_parts_ms_n=3, detect_seats_ms=104.91, detect_seats_ms_n=3, fixture_fit_ms=17.67, fixture_fit_ms_n=1, fixture_right_ms=2.43, fixture_right_ms_n=1, ik_solve_ms=1.28, ik_solve_n=1 | route: m36 -> rc_v1; goals: [('nut', None, None, 'pocket')]; fixture refined by  |
| `pocket_30` | 0 | 0 | 312.9 | 311.5 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.63, calibrate_sides_ms_n=1, classical_parts_ms=40.84, classical_parts_ms_n=1, detect_parts_ms=135.38, detect_parts_ms_n=3, detect_seats_ms=106.8, detect_seats_ms_n=3, fixture_fit_ms=17.46, fixture_fit_ms_n=1, fixture_right_ms=2.54, fixture_right_ms_n=1, ik_solve_ms=1.27, ik_solve_n=1 | route: other -> rc_v1; goals: [('nut', None, None, 'pocket')]; fixture refined b |
| `pocket_30` | 1 | 0 | 310.3 | 308.9 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.51, calibrate_sides_ms_n=1, classical_parts_ms=45.15, classical_parts_ms_n=1, detect_parts_ms=133.19, detect_parts_ms_n=3, detect_seats_ms=102.38, detect_seats_ms_n=3, fixture_fit_ms=17.01, fixture_fit_ms_n=1, fixture_right_ms=3.1, fixture_right_ms_n=1, ik_solve_ms=1.39, ik_solve_n=1 | route: other -> rc_v1; goals: [('nut', None, None, 'pocket')]; fixture refined b |
| `pocket_36` | 1 | 0 | 308.7 | 307.3 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.86, calibrate_sides_ms_n=1, classical_parts_ms=41.05, classical_parts_ms_n=1, detect_parts_ms=134.71, detect_parts_ms_n=3, detect_seats_ms=102.95, detect_seats_ms_n=3, fixture_fit_ms=17.02, fixture_fit_ms_n=1, fixture_right_ms=3.04, fixture_right_ms_n=1, ik_solve_ms=1.37, ik_solve_n=1 | route: m36 -> rc_v1; goals: [('nut', None, None, 'pocket')]; fixture refined by  |

## Top 20 slowest calls overall

| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) |
|---|---|---|---|---|---|---|---|
| `bolt_and_nut_to_fixture` | 0 | 640 | 418.0 | 416.6 | `approach->pick` | `approach->descend` | classical_parts_ms=184.3, classical_parts_ms_n=1, detect_parts_ms=45.22, detect_parts_ms_n=1 |
| `pocket_36` | 1 | 237 | 391.1 | 389.6 | `nut_relook->approach` | `nut-tip-settle->nut-approach-1` | calibrate_sides_ms=1.96, calibrate_sides_ms_n=1, classical_parts_ms=59.01, classical_parts_ms_n=1, detect_parts_ms=207.0, detect_parts_ms_n=3, detect_seats_ms=116.19, detect_seats_ms_n=3, ik_solve_ms=0.91, ik_solve_n=1 |
| `pocket_36` | 0 | 0 | 315.5 | 314.2 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.61, calibrate_sides_ms_n=1, classical_parts_ms=39.37, classical_parts_ms_n=1, detect_parts_ms=141.77, detect_parts_ms_n=3, detect_seats_ms=104.91, detect_seats_ms_n=3, fixture_fit_ms=17.67, fixture_fit_ms_n=1, fixture_right_ms=2.43, fixture_right_ms_n=1, ik_solve_ms=1.28, ik_solve_n=1 |
| `pocket_30` | 0 | 0 | 312.9 | 311.5 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.63, calibrate_sides_ms_n=1, classical_parts_ms=40.84, classical_parts_ms_n=1, detect_parts_ms=135.38, detect_parts_ms_n=3, detect_seats_ms=106.8, detect_seats_ms_n=3, fixture_fit_ms=17.46, fixture_fit_ms_n=1, fixture_right_ms=2.54, fixture_right_ms_n=1, ik_solve_ms=1.27, ik_solve_n=1 |
| `pocket_30` | 1 | 0 | 310.3 | 308.9 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.51, calibrate_sides_ms_n=1, classical_parts_ms=45.15, classical_parts_ms_n=1, detect_parts_ms=133.19, detect_parts_ms_n=3, detect_seats_ms=102.38, detect_seats_ms_n=3, fixture_fit_ms=17.01, fixture_fit_ms_n=1, fixture_right_ms=3.1, fixture_right_ms_n=1, ik_solve_ms=1.39, ik_solve_n=1 |
| `pocket_36` | 1 | 0 | 308.7 | 307.3 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.86, calibrate_sides_ms_n=1, classical_parts_ms=41.05, classical_parts_ms_n=1, detect_parts_ms=134.71, detect_parts_ms_n=3, detect_seats_ms=102.95, detect_seats_ms_n=3, fixture_fit_ms=17.02, fixture_fit_ms_n=1, fixture_right_ms=3.04, fixture_right_ms_n=1, ik_solve_ms=1.37, ik_solve_n=1 |
| `pocket_30` | 1 | 223 | 297.3 | 295.6 | `nut_relook->approach` | `nut-tip-settle->nut-approach-1` | calibrate_sides_ms=1.68, calibrate_sides_ms_n=1, classical_parts_ms=47.95, classical_parts_ms_n=1, detect_parts_ms=133.28, detect_parts_ms_n=3, detect_seats_ms=108.28, detect_seats_ms_n=3, ik_solve_ms=0.57, ik_solve_n=1 |
| `pocket_36` | 0 | 233 | 289.0 | 287.3 | `nut_relook->approach` | `nut-tip-settle->nut-approach-1` | calibrate_sides_ms=1.63, calibrate_sides_ms_n=1, classical_parts_ms=44.28, classical_parts_ms_n=1, detect_parts_ms=133.6, detect_parts_ms_n=3, detect_seats_ms=103.45, detect_seats_ms_n=3, ik_solve_ms=0.83, ik_solve_n=1 |
| `bolt_and_nut_to_fixture` | 0 | 0 | 280.2 | 278.5 | `new->place` | `-->approach` | calibrate_sides_ms=1.67, calibrate_sides_ms_n=1, classify_pose_ms=0.72, detect_parts_ms=136.5, detect_parts_ms_n=3, detect_seats_ms=103.02, detect_seats_ms_n=3, fixture_fit_ms=17.95, fixture_fit_ms_n=1, fixture_right_ms=2.75, fixture_right_ms_n=1 |
| `bolt_and_nut_to_fixture` | 1 | 0 | 276.7 | 275.3 | `new->approach` | `-->nut-approach-1` | calibrate_sides_ms=1.59, calibrate_sides_ms_n=1, detect_parts_ms=136.67, detect_parts_ms_n=3, detect_seats_ms=102.92, detect_seats_ms_n=3, fixture_fit_ms=17.35, fixture_fit_ms_n=1, fixture_right_ms=3.05, fixture_right_ms_n=1, ik_solve_ms=1.52, ik_solve_n=1 |
| `stand_16` | 0 | 0 | 276.1 | 274.6 | `new->place` | `-->approach` | calibrate_sides_ms=0.98, calibrate_sides_ms_n=1, classify_pose_ms=0.71, detect_parts_ms=140.61, detect_parts_ms_n=3, detect_seats_ms=103.53, detect_seats_ms_n=3, fixture_fit_ms=17.71, fixture_fit_ms_n=1, fixture_right_ms=2.98, fixture_right_ms_n=1 |
| `stand_16` | 1 | 0 | 273.9 | 272.2 | `new->place` | `-->approach` | calibrate_sides_ms=1.52, calibrate_sides_ms_n=1, classify_pose_ms=0.9, detect_parts_ms=140.04, detect_parts_ms_n=3, detect_seats_ms=103.31, detect_seats_ms_n=3, fixture_fit_ms=17.09, fixture_fit_ms_n=1, fixture_right_ms=2.97, fixture_right_ms_n=1 |
| `tray_16_standing` | 0 | 0 | 272.8 | 271.5 | `new->place` | `-->approach` | calibrate_sides_ms=1.76, calibrate_sides_ms_n=1, classify_pose_ms=0.9, detect_parts_ms=135.59, detect_parts_ms_n=3, detect_seats_ms=103.51, detect_seats_ms_n=3, fixture_fit_ms=18.05, fixture_fit_ms_n=1, fixture_right_ms=2.68, fixture_right_ms_n=1 |
| `tray_16_standing` | 1 | 0 | 268.3 | 266.9 | `new->place` | `-->approach` | calibrate_sides_ms=1.59, calibrate_sides_ms_n=1, classify_pose_ms=1.04, detect_parts_ms=134.68, detect_parts_ms_n=3, detect_seats_ms=102.82, detect_seats_ms_n=3, fixture_fit_ms=17.38, fixture_fit_ms_n=1, fixture_right_ms=3.0, fixture_right_ms_n=1 |
| `bolt_and_nut_to_fixture` | 1 | 428 | 263.2 | 261.8 | `go_look->place` | `home->approach-1` | calibrate_sides_ms=1.8, calibrate_sides_ms_n=1, classify_pose_ms=1.75, detect_parts_ms=135.84, detect_parts_ms_n=3, detect_seats_ms=104.68, detect_seats_ms_n=3, ik_solve_ms=1.89, ik_solve_n=1 |
| `pocket_30` | 0 | 238 | 251.4 | 250.0 | `nut_relook->approach` | `nut-tip-settle->nut-approach-1` | calibrate_sides_ms=2.02, calibrate_sides_ms_n=1, detect_parts_ms=136.96, detect_parts_ms_n=3, detect_seats_ms=105.11, detect_seats_ms_n=3, ik_solve_ms=0.97, ik_solve_n=1 |
| `bolt_and_nut_to_fixture` | 0 | 521 | 250.8 | 249.5 | `go_look->approach` | `home->approach` | calibrate_sides_ms=1.04, calibrate_sides_ms_n=1, detect_parts_ms=133.89, detect_parts_ms_n=3, detect_seats_ms=102.44, detect_seats_ms_n=3, ik_solve_ms=2.78, ik_solve_n=1 |
| `bolt_and_nut_to_fixture` | 1 | 217 | 249.0 | 247.5 | `nut_relook->approach` | `nut-tip-settle->nut-approach-1` | calibrate_sides_ms=0.92, calibrate_sides_ms_n=1, detect_parts_ms=135.1, detect_parts_ms_n=3, detect_seats_ms=102.48, detect_seats_ms_n=3, ik_solve_ms=0.99, ik_solve_n=1 |
| `pocket_30` | 1 | 238 | 166.2 | 164.9 | `approach->pick` | `nut-approach-8->descend` | classical_parts_ms=118.97, classical_parts_ms_n=1, detect_parts_ms=43.81, detect_parts_ms_n=1 |
| `bolt_and_nut_to_fixture` | 0 | 129 | 141.4 | 140.0 | `place->place` | `lift->turn-1` | ik_solve_ms=126.28, ik_solve_n=36, upright_ms=139.47, upright_n=1 |
