# Detection coverage audit: 400 distinct scenes (400 with the pair order variants), 40 tasks

Right camera, parts with at least 40 true pixels in it. `missed`: no detection on the part; `confused`: only wrong-class detections on it. Task parts include decoys; clutter is the random washer_m12 / nut_m16 / washer_m20 pool.

- task parts: 920 visible in the right camera, missed 32%, confused 30%
- clutter: 309 visible in the right camera, missed 71%, confused 18%
- task parts, ANY camera (what the policy's look needs): 920 visible somewhere, missed everywhere 16%, only confused 24%
- goal parts only, ANY camera (what the policy's look needs): 520 visible somewhere, missed everywhere 20%, only confused 30%

## By part and resting pose (task parts)

| part, pose | n visible (right) | right missed | right confused | any-camera missed (n) |
|---|---|---|---|---|
| bolt_m16x50 leaning | 29 | 76% | 0% | 76% (29) |
| bolt_m16x50 lying | 231 | 62% | 0% | 25% (231) |
| bolt_m16x50 standing | 30 | 27% | 3% | 27% (30) |
| bolt_m24x70 leaning | 28 | 54% | 46% | 54% (28) |
| bolt_m24x70 lying | 118 | 5% | 47% | 0% (118) |
| bolt_m24x70 standing | 44 | 0% | 91% | 0% (44) |
| bolt_m30x100 leaning | 29 | 24% | 0% | 0% (29) |
| bolt_m30x100 lying | 30 | 0% | 0% | 0% (30) |
| bolt_m30x100 standing | 46 | 0% | 0% | 0% (46) |
| nut_m24 lying | 86 | 1% | 49% | 0% (86) |
| nut_m24 on_edge | 34 | 71% | 12% | 44% (34) |
| nut_m30 lying | 63 | 5% | 83% | 2% (63) |
| nut_m30 on_edge | 37 | 57% | 41% | 32% (37) |
| nut_m36 lying | 26 | 15% | 85% | 0% (26) |
| nut_m36 on_edge | 34 | 56% | 44% | 50% (34) |
| washer_m33 lying | 55 | 42% | 35% | 4% (55) |

## By family (task parts)

| family | n visible (right) | right missed | any-camera missed (n) |
|---|---|---|---|
| bore | 60 | 40% | 22% (60) |
| pair | 270 | 41% | 26% (270) |
| pocket | 60 | 15% | 5% (60) |
| public | 40 | 15% | 5% (40) |
| ring | 60 | 40% | 10% (60) |
| stack | 60 | 33% | 7% (60) |
| stand | 60 | 40% | 22% (60) |
| tray | 310 | 25% | 12% (310) |

## Goal parts (the part the first instruction names), any camera

| family | n | missed everywhere | only wrong class |
|---|---|---|---|
| bore | 30 | 27% | 20% |
| pair | 180 | 32% | 29% |
| pocket | 30 | 10% | 70% |
| public | 30 | 7% | 0% |
| ring | 20 | 10% | 5% |
| stack | 40 | 5% | 22% |
| stand | 30 | 27% | 20% |
| tray | 160 | 14% | 38% |

## Right camera by the part's visible size (task parts)

| true pixels in the right image | n visible (right) | missed | confused |
|---|---|---|---|
| 0200-0399 px | 285 | 63% | 3% |
| 0400-0599 px | 195 | 30% | 31% |
| 0600-0799 px | 158 | 15% | 59% |
| 0800-0999 px | 162 | 15% | 53% |
| 1000+ px | 120 | 8% | 24% |

## Right camera by 3x3 image region (task parts; r0 = top row, c0 = left column)

| region | n visible (right) | missed | confused |
|---|---|---|---|
| r1c0 | 84 | 26% | 31% |
| r1c1 | 85 | 52% | 15% |
| r2c0 | 738 | 30% | 32% |
| r2c1 | 13 | 46% | 0% |

## Right camera by part, clutter

| part | n visible (right) | missed | confused |
|---|---|---|---|
| nut_m12 | 1 | 100% | 0% |
| nut_m16 | 92 | 86% | 0% |
| nut_m20 | 1 | 0% | 0% |
| nut_m24 | 4 | 0% | 0% |
| washer_m12 | 52 | 85% | 0% |
| washer_m16 | 3 | 67% | 33% |
| washer_m20 | 156 | 60% | 36% |

## Wrong-class detections on a part (all roles; camera, true -> predicted, count)

- right: bolt_m24x70 -> bolt_m30x100: 103
- wrist: washer_m20 -> nut_m24: 70
- wrist: bolt_m24x70 -> bolt_m30x100: 66
- right: nut_m24 -> nut_m20: 62
- right: nut_m30 -> nut_m24: 58
- wrist: nut_m30 -> nut_m24: 44
- right: washer_m20 -> nut_m20: 42
- right: nut_m36 -> bolt_m30x100: 29
- left: bolt_m24x70 -> bolt_m30x100: 28
- wrist: nut_m24 -> nut_m20: 26
- left: nut_m30 -> nut_m24: 20
- wrist: bolt_m30x100 -> bolt_m24x70: 19
- wrist: washer_m20 -> nut_m20: 18
- right: washer_m33 -> nut_m30: 15
- wrist: nut_m36 -> bolt_m30x100: 14
- wrist: washer_m12 -> nut_m12: 13
- right: washer_m20 -> washer_m16: 12
- right: nut_m30 -> bolt_m30x100: 11
- wrist: nut_m16 -> nut_m12: 10
- right: nut_m36 -> nut_m30: 10
- left: nut_m36 -> nut_m30: 9
- wrist: bolt_m24x70 -> bolt_m16x50: 8
- right: bolt_m24x70 -> bolt_m16x50: 8
- wrist: nut_m30 -> bolt_m30x100: 7
- right: washer_m20 -> nut_m24: 6
- left: nut_m24 -> nut_m20: 5
- right: washer_m33 -> nut_m24: 4
- left: bolt_m30x100 -> bolt_m24x70: 4
- right: bolt_m30x100 -> bolt_m24x70: 4
- left: nut_m24 -> nut_m30: 3
- wrist: bolt_m16x50 -> bolt_m30x100: 3
- wrist: nut_m36 -> nut_m24: 3
- right: nut_m24 -> bolt_m30x100: 2
- right: nut_m30 -> bolt_m24x70: 2
- right: bolt_m16x50 -> bolt_m30x100: 2
- right: nut_m36 -> nut_m24: 2
- wrist: washer_m16 -> nut_m16: 1
- right: washer_m16 -> washer_m12: 1
- left: bolt_m16x50 -> nut_m16: 1
- wrist: bolt_m16x50 -> bolt_m24x70: 1
- left: nut_m36 -> bolt_m30x100: 1

## First look, replayed with the policy's own code on the start frames

`look_failed_nothing_seen`: no candidate part detected in any camera; `look_failed_refused`: candidates seen but _choose returned none (for 'small'/'large', only one size in view); `unsupported_goal:`: the policy skips this goal today (stand / ring), looked up anyway.

- bore: right_part 30
- pair (bolt first): right_part 90
- pocket: right_part 20, wrong_part 6, look_failed_nothing_seen 3, look_failed_refused 1
- public: right_part 18, look_failed_refused 2
- ring: right_part 20
- stack: right_part 20
- stand: right_part 30
- tray: right_part 147, wrong_part 9, look_failed_nothing_seen 3, look_failed_refused 1

## First look by the goal's part (all families; unsupported goals included)

| goal part | n | right part | nothing seen | wrong part | refused |
|---|---|---|---|---|---|
| bolt_m16x50 | 88 | 98% | 0% | 0% | 2% |
| bolt_m24x70 | 80 | 100% | 0% | 0% | 0% |
| bolt_m30x100 | 85 | 100% | 0% | 0% | 0% |
| nut_m24 | 30 | 47% | 0% | 47% | 7% |
| nut_m30 | 32 | 84% | 12% | 3% | 0% |
| nut_m36 | 30 | 93% | 7% | 0% | 0% |
| washer_m33 | 55 | 100% | 0% | 0% | 0% |

Wrong picks (goal part -> the part actually chosen, kit id and role): nut_m24 -> nut_m30:task x14, nut_m30 -> nut_m24:task x1

