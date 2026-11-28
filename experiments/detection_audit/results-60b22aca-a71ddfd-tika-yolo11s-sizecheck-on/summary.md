# Detection coverage audit: 400 distinct scenes (580 with the pair order variants), 58 tasks

Right camera, parts with at least 40 true pixels in it. `missed`: no detection on the part; `confused`: only wrong-class detections on it. Task parts include decoys; clutter is the random washer_m12 / nut_m16 / washer_m20 pool.

- task parts: 920 visible in the right camera, missed 19%, confused 15%
- clutter: 309 visible in the right camera, missed 75%, confused 13%
- task parts, ANY camera (what the policy's look needs): 920 visible somewhere, missed everywhere 5%, only confused 13%
- goal parts only, ANY camera (what the policy's look needs): 520 visible somewhere, missed everywhere 6%, only confused 18%

## By part and resting pose (task parts)

| part, pose | n visible (right) | right missed | right confused | any-camera missed (n) |
|---|---|---|---|---|
| bolt_m16x50 leaning | 29 | 62% | 0% | 55% (29) |
| bolt_m16x50 lying | 231 | 14% | 3% | 8% (231) |
| bolt_m16x50 standing | 30 | 3% | 0% | 0% (30) |
| bolt_m24x70 leaning | 28 | 61% | 0% | 4% (28) |
| bolt_m24x70 lying | 118 | 16% | 12% | 0% (118) |
| bolt_m24x70 standing | 44 | 0% | 5% | 0% (44) |
| bolt_m30x100 leaning | 29 | 28% | 0% | 0% (29) |
| bolt_m30x100 lying | 30 | 10% | 53% | 0% (30) |
| bolt_m30x100 standing | 46 | 0% | 0% | 0% (46) |
| nut_m24 lying | 86 | 9% | 9% | 1% (86) |
| nut_m24 on_edge | 34 | 59% | 15% | 18% (34) |
| nut_m30 lying | 63 | 0% | 70% | 0% (63) |
| nut_m30 on_edge | 37 | 49% | 30% | 8% (37) |
| nut_m36 lying | 26 | 19% | 38% | 0% (26) |
| nut_m36 on_edge | 34 | 41% | 26% | 9% (34) |
| washer_m33 lying | 55 | 16% | 25% | 0% (55) |

## By family (task parts)

| family | n visible (right) | right missed | any-camera missed (n) |
|---|---|---|---|
| bore | 60 | 17% | 7% (60) |
| pair | 270 | 29% | 9% (270) |
| pocket | 60 | 12% | 0% (60) |
| public | 40 | 12% | 2% (40) |
| ring | 60 | 10% | 3% (60) |
| stack | 60 | 17% | 3% (60) |
| stand | 60 | 17% | 7% (60) |
| tray | 310 | 15% | 4% (310) |

## Goal parts (the part the first instruction names), any camera

| family | n | missed everywhere | only wrong class |
|---|---|---|---|
| bore | 30 | 7% | 3% |
| pair | 180 | 11% | 27% |
| pocket | 30 | 0% | 43% |
| public | 30 | 3% | 3% |
| ring | 20 | 0% | 0% |
| stack | 40 | 0% | 2% |
| stand | 30 | 7% | 3% |
| tray | 160 | 4% | 18% |

## Right camera by the part's visible size (task parts)

| true pixels in the right image | n visible (right) | missed | confused |
|---|---|---|---|
| 0200-0399 px | 285 | 21% | 3% |
| 0400-0599 px | 195 | 27% | 10% |
| 0600-0799 px | 158 | 20% | 20% |
| 0800-0999 px | 162 | 14% | 30% |
| 1000+ px | 120 | 5% | 26% |

## Right camera by 3x3 image region (task parts; r0 = top row, c0 = left column)

| region | n visible (right) | missed | confused |
|---|---|---|---|
| r1c0 | 84 | 7% | 6% |
| r1c1 | 85 | 51% | 0% |
| r2c0 | 738 | 16% | 18% |
| r2c1 | 13 | 38% | 0% |

## Right camera by part, clutter

| part | n visible (right) | missed | confused |
|---|---|---|---|
| nut_m12 | 1 | 100% | 0% |
| nut_m16 | 92 | 83% | 12% |
| nut_m20 | 1 | 0% | 100% |
| nut_m24 | 4 | 25% | 0% |
| washer_m12 | 52 | 88% | 0% |
| washer_m16 | 3 | 67% | 33% |
| washer_m20 | 156 | 67% | 18% |

## Wrong-class detections on a part (all roles; camera, true -> predicted, count)

- wrist: nut_m24 -> nut_m20: 74
- wrist: nut_m16 -> nut_m12: 60
- wrist: bolt_m30x100 -> bolt_m24x70: 47
- wrist: nut_m30 -> nut_m24: 44
- wrist: washer_m20 -> washer_m16: 34
- wrist: washer_m20 -> nut_m20: 34
- left: nut_m30 -> nut_m24: 32
- right: nut_m30 -> nut_m24: 32
- right: nut_m30 -> nut_m36: 32
- left: nut_m36 -> nut_m30: 27
- right: washer_m20 -> nut_m20: 25
- right: washer_m33 -> nut_m30: 24
- right: nut_m24 -> nut_m20: 22
- left: bolt_m30x100 -> bolt_m24x70: 20
- right: nut_m36 -> nut_m30: 18
- left: nut_m24 -> nut_m20: 17
- right: bolt_m30x100 -> bolt_m24x70: 16
- left: nut_m24 -> nut_m30: 15
- left: washer_m20 -> washer_m33: 14
- left: bolt_m16x50 -> nut_m16: 14
- right: nut_m16 -> nut_m12: 11
- wrist: washer_m20 -> nut_m16: 11
- right: bolt_m24x70 -> bolt_m30x100: 10
- left: nut_m30 -> nut_m36: 8
- left: bolt_m30x100 -> bolt_m16x50: 8
- left: nut_m16 -> nut_m12: 7
- left: nut_m30 -> bolt_m24x70: 7
- wrist: nut_m36 -> nut_m24: 7
- left: nut_m24 -> bolt_m24x70: 7
- right: bolt_m16x50 -> bolt_m24x70: 6
- right: bolt_m24x70 -> bolt_m16x50: 6
- wrist: nut_m36 -> bolt_m30x100: 6
- left: nut_m36 -> bolt_m30x100: 6
- wrist: nut_m30 -> bolt_m24x70: 6
- right: washer_m20 -> washer_m16: 5
- left: nut_m36 -> nut_m24: 4
- left: bolt_m16x50 -> bolt_m24x70: 3
- wrist: nut_m24 -> bolt_m24x70: 3
- wrist: nut_m30 -> washer_m33: 3
- wrist: nut_m30 -> nut_m36: 3
- left: nut_m30 -> washer_m33: 3
- right: nut_m30 -> washer_m33: 3
- right: nut_m24 -> nut_m30: 3
- right: washer_m20 -> nut_m24: 3
- wrist: nut_m16 -> washer_m12: 3
- right: nut_m24 -> nut_m36: 2
- right: nut_m24 -> bolt_m16x50: 2
- left: bolt_m16x50 -> nut_m20: 2
- left: nut_m30 -> bolt_m30x100: 2
- wrist: washer_m16 -> washer_m12: 2
- wrist: bolt_m24x70 -> bolt_m30x100: 2
- left: bolt_m24x70 -> nut_m36: 2
- right: nut_m36 -> nut_m24: 2
- wrist: nut_m20 -> nut_m16: 1
- right: nut_m20 -> nut_m16: 1
- wrist: washer_m20 -> nut_m24: 1
- right: washer_m16 -> washer_m12: 1
- left: nut_m24 -> washer_m20: 1
- wrist: washer_m12 -> nut_m12: 1

## First look, replayed with the policy's own code on the start frames

`look_failed_nothing_seen`: no candidate part detected in any camera; `look_failed_refused`: candidates seen but _choose returned none (for 'small'/'large', only one size in view); `unsupported_goal:`: the policy skips this goal today (stand / ring), looked up anyway.

- bore: right_part 27, look_failed_nothing_seen 3
- pair (bolt first): right_part 81, look_failed_nothing_seen 9
- pair (nut first): look_failed_nothing_seen 56, right_part 32, wrong_part 2
- pocket: look_failed_nothing_seen 11, wrong_part 10, right_part 9
- public: right_part 19, look_failed_refused 1
- ring: right_part 20
- stack: right_part 20
- stand: right_part 27, look_failed_nothing_seen 3
- tray: right_part 109, look_failed_nothing_seen 31, wrong_part 20

Metric size relabels on detections of a part (all cameras): fixed 160, broke 95, wrong to wrong 23

## First look by the goal's part (all families; unsupported goals included)

| goal part | n | right part | nothing seen | wrong part | refused |
|---|---|---|---|---|---|
| bolt_m16x50 | 88 | 81% | 18% | 0% | 1% |
| bolt_m24x70 | 80 | 99% | 1% | 0% | 0% |
| bolt_m30x100 | 85 | 91% | 9% | 0% | 0% |
| nut_m24 | 60 | 18% | 37% | 45% | 0% |
| nut_m30 | 62 | 42% | 53% | 5% | 0% |
| nut_m36 | 60 | 42% | 55% | 3% | 0% |
| washer_m33 | 55 | 100% | 0% | 0% | 0% |

Wrong picks (goal part -> the part actually chosen, kit id and role): nut_m24 -> nut_m30:task x27, nut_m30 -> nut_m24:task x3, nut_m36 -> bolt_m24x70:task x2

