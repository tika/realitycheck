# Policy /act timing & timeout audit: 32 episodes, 16 tasks, 24,203 /act calls

- Transport failures (`policy_timeout` / `TransportError` with `retries=0`): **1**
- Watchdog stalls (>5 s in a single call): **0**
- Cumulative `/act` seconds per episode (judged cap 90.0 s): median **2.84 s**, p90 **3.59 s**, max **6.80 s**
- Slowest `/act` call per episode (HTTP client round-trip): min **77.8 ms**, p50 **122.6 ms**, p90 **1062.2 ms**, p99 **1209.9 ms**, max **1242.7 ms**
- Slowest `policy.act()` inner time per episode: p50 **119.9 ms**, p90 **1059.9 ms**, p99 **1207.5 ms**, max **1240.2 ms**
- Calls >= 300 ms across all 24,203 calls: **8** (calls >= 100 ms: **24**)

## Slowest call per episode: distribution by what that step was doing

| phase transition | stage | episodes | median max_ms | p90 max_ms | worst ms |
|---|---|---|---|---|---|
| `place->place` | `lift->turn-1` | 8 | 1061.0 | 1168.8 | 1242.7 |
| `go_look->approach` | `home->approach` | 1 | 185.9 | 185.9 | 185.9 |
| `new->hold` | `-->done` | 5 | 88.0 | 140.9 | 172.2 |
| `new->approach` | `-->approach` | 9 | 87.1 | 146.8 | 166.6 |
| `go_look->place` | `home->approach-1` | 1 | 166.2 | 166.2 | 166.2 |
| `new->place` | `-->approach` | 5 | 120.6 | 131.4 | 136.0 |
| `new->place` | `-->approach-1` | 2 | 96.5 | 97.4 | 97.7 |
| `go_look->hold` | `home->done` | 1 | 93.9 | 93.9 | 93.9 |

## Every call >= 300 ms (8 total, sorted slowest first)

| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) | notes |
|---|---|---|---|---|---|---|---|---|
| `bore_30` | 0 | 132 | 1242.7 | 1240.2 | `place->place` | `lift->turn-1` | ik_solve_ms=1012.2, ik_solve_n=82, upright_ms=1238.62, upright_n=2 |  |
| `stand_16` | 1 | 164 | 1137.1 | 1134.8 | `place->place` | `lift->turn-1` | ik_solve_ms=997.16, ik_solve_n=72, upright_ms=1133.3, upright_n=2 |  |
| `bolt_and_nut_to_fixture` | 0 | 127 | 1111.2 | 1108.6 | `place->place` | `lift->turn-1` | ik_solve_ms=951.42, ik_solve_n=70, upright_ms=1107.11, upright_n=2 |  |
| `pair_24_36_any` | 0 | 136 | 1062.5 | 1060.2 | `place->place` | `lift->turn-1` | ik_solve_ms=968.43, ik_solve_n=66, upright_ms=1058.74, upright_n=2 |  |
| `bore_24` | 0 | 135 | 1059.4 | 1057.4 | `place->place` | `lift->turn-1` | ik_solve_ms=965.41, ik_solve_n=66, upright_ms=1055.89, upright_n=2 |  |
| `stack_24` | 0 | 461 | 1059.2 | 1056.6 | `place->place` | `lift->turn-1` | ik_solve_ms=964.23, ik_solve_n=66, upright_ms=1055.15, upright_n=2 |  |
| `pair_16_36_any` | 1 | 164 | 989.9 | 986.9 | `place->place` | `lift->turn-1` | ik_solve_ms=898.52, ik_solve_n=64, upright_ms=985.39, upright_n=2 |  |
| `bore_16` | 1 | 164 | 984.2 | 981.8 | `place->place` | `lift->turn-1` | ik_solve_ms=893.19, ik_solve_n=64, upright_ms=980.28, upright_n=2 |  |

## Top 20 slowest calls overall

| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) |
|---|---|---|---|---|---|---|---|
| `bore_30` | 0 | 132 | 1242.7 | 1240.2 | `place->place` | `lift->turn-1` | ik_solve_ms=1012.2, ik_solve_n=82, upright_ms=1238.62, upright_n=2 |
| `stand_16` | 1 | 164 | 1137.1 | 1134.8 | `place->place` | `lift->turn-1` | ik_solve_ms=997.16, ik_solve_n=72, upright_ms=1133.3, upright_n=2 |
| `bolt_and_nut_to_fixture` | 0 | 127 | 1111.2 | 1108.6 | `place->place` | `lift->turn-1` | ik_solve_ms=951.42, ik_solve_n=70, upright_ms=1107.11, upright_n=2 |
| `pair_24_36_any` | 0 | 136 | 1062.5 | 1060.2 | `place->place` | `lift->turn-1` | ik_solve_ms=968.43, ik_solve_n=66, upright_ms=1058.74, upright_n=2 |
| `bore_24` | 0 | 135 | 1059.4 | 1057.4 | `place->place` | `lift->turn-1` | ik_solve_ms=965.41, ik_solve_n=66, upright_ms=1055.89, upright_n=2 |
| `stack_24` | 0 | 461 | 1059.2 | 1056.6 | `place->place` | `lift->turn-1` | ik_solve_ms=964.23, ik_solve_n=66, upright_ms=1055.15, upright_n=2 |
| `pair_16_36_any` | 1 | 164 | 989.9 | 986.9 | `place->place` | `lift->turn-1` | ik_solve_ms=898.52, ik_solve_n=64, upright_ms=985.39, upright_n=2 |
| `bore_16` | 1 | 164 | 984.2 | 981.8 | `place->place` | `lift->turn-1` | ik_solve_ms=893.19, ik_solve_n=64, upright_ms=980.28, upright_n=2 |
| `pair_24_36_any` | 0 | 526 | 207.8 | 205.2 | `go_look->approach` | `home->approach` | calibrate_sides_ms=0.55, calibrate_sides_ms_n=1, classical_parts_ms=130.07, classical_parts_ms_n=1, detect_parts_ms=31.86, detect_parts_ms_n=3, detect_seats_ms=34.29, detect_seats_ms_n=3 |
| `pair_16_36_any` | 1 | 415 | 195.3 | 192.5 | `go_look->approach` | `home->approach` | calibrate_sides_ms=0.76, calibrate_sides_ms_n=1, classical_parts_ms=104.65, classical_parts_ms_n=1, detect_parts_ms=36.54, detect_parts_ms_n=3, detect_seats_ms=36.7, detect_seats_ms_n=3 |
| `pair_24_36_any` | 1 | 1 | 185.9 | 182.7 | `go_look->approach` | `home->approach` | calibrate_sides_ms=0.79, calibrate_sides_ms_n=1, classical_parts_ms=96.16, classical_parts_ms_n=1, detect_parts_ms=34.84, detect_parts_ms_n=3, detect_seats_ms=36.21, detect_seats_ms_n=3 |
| `pocket_36` | 0 | 0 | 172.2 | 169.4 | `new->hold` | `-->done` | calibrate_sides_ms=0.42, calibrate_sides_ms_n=1, classical_parts_ms=96.27, classical_parts_ms_n=1, detect_parts_ms=30.23, detect_parts_ms_n=3, detect_seats_ms=34.21, detect_seats_ms_n=3 |
| `bolt_and_nut_to_fixture` | 0 | 0 | 170.7 | 167.6 | `new->place` | `-->approach` | calibrate_sides_ms=0.49, calibrate_sides_ms_n=1, classify_pose_ms=3.54, detect_parts_ms=99.03, detect_parts_ms_n=9, detect_seats_ms=35.98, detect_seats_ms_n=3 |
| `pocket_30` | 0 | 0 | 166.6 | 163.5 | `new->approach` | `-->approach` | calibrate_sides_ms=0.48, calibrate_sides_ms_n=1, classical_parts_ms=85.71, classical_parts_ms_n=1, detect_parts_ms=31.86, detect_parts_ms_n=3, detect_seats_ms=35.46, detect_seats_ms_n=3 |
| `bolt_and_nut_to_fixture` | 1 | 262 | 166.2 | 162.8 | `go_look->place` | `home->approach-1` | calibrate_sides_ms=0.75, calibrate_sides_ms_n=1, classify_pose_ms=3.43, detect_parts_ms=91.49, detect_parts_ms_n=9, detect_seats_ms=34.81, detect_seats_ms_n=3, ik_solve_ms=6.05, ik_solve_n=1 |
| `bolt_and_nut_to_fixture` | 1 | 0 | 159.7 | 156.6 | `new->approach` | `-->approach` | calibrate_sides_ms=0.68, calibrate_sides_ms_n=1, detect_parts_ms=97.34, detect_parts_ms_n=9, detect_seats_ms=36.56, detect_seats_ms_n=3 |
| `bolt_and_nut_to_fixture` | 0 | 507 | 147.0 | 144.9 | `go_look->approach` | `home->approach` | calibrate_sides_ms=0.52, calibrate_sides_ms_n=1, detect_parts_ms=93.3, detect_parts_ms_n=9, detect_seats_ms=33.04, detect_seats_ms_n=3 |
| `pocket_36` | 1 | 0 | 141.8 | 139.4 | `new->approach` | `-->approach` | calibrate_sides_ms=0.66, calibrate_sides_ms_n=1, classical_parts_ms=62.54, classical_parts_ms_n=1, detect_parts_ms=31.19, detect_parts_ms_n=3, detect_seats_ms=35.38, detect_seats_ms_n=3 |
| `pocket_30` | 1 | 0 | 138.7 | 136.2 | `new->approach` | `-->approach` | calibrate_sides_ms=0.66, calibrate_sides_ms_n=1, classical_parts_ms=61.11, classical_parts_ms_n=1, detect_parts_ms=31.12, detect_parts_ms_n=3, detect_seats_ms=33.75, detect_seats_ms_n=3 |
| `bolt_and_nut_to_fixture` | 0 | 162 | 138.5 | 0.7 | `place->place` | `turn-6->turn-6` |  |

## Transport failures

- `stack_24` seed 1: {'step': 587, 'code': 'policy_timeout', 'reason': 'act_timeout', 'message': '/act timed out or was unreachable after 1 attempts', 'attempts': [{'attempt': 1, 'error': 'ConnectTimeout', 'ms': 5001.8}], 'elapsed_s': 6.8}
