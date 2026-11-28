# Classical fallback detector: 400 distinct scenes

## Per part and resting pose, task parts (goal parts and decoys)

`found`: a classical detection on the part; `right size`: one with its part id. Network = the run's part detector on the same camera.

| part, pose | right n | right: found | right: right size | network right size | left n | left right size | wrist n | wrist right size |
|---|---|---|---|---|---|---|---|---|
| bolt_m16x50 leaning | 29 | 100% | 90% | 24% | 0 | n/a | 29 | 83% |
| bolt_m16x50 lying | 231 | 100% | 100% | 38% | 230 | 57% | 231 | 100% |
| bolt_m16x50 standing | 30 | 100% | 100% | 70% | 30 | 50% | 30 | 100% |
| bolt_m24x70 leaning | 28 | 100% | 100% | 0% | 0 | n/a | 28 | 100% |
| bolt_m24x70 lying | 118 | 100% | 100% | 48% | 118 | 57% | 118 | 100% |
| bolt_m24x70 standing | 44 | 100% | 100% | 9% | 44 | 55% | 44 | 100% |
| bolt_m30x100 leaning | 29 | 100% | 100% | 76% | 14 | 0% | 29 | 100% |
| bolt_m30x100 lying | 30 | 100% | 100% | 100% | 30 | 60% | 30 | 100% |
| bolt_m30x100 standing | 46 | 100% | 100% | 100% | 46 | 52% | 46 | 100% |
| nut_m24 lying | 86 | 100% | 79% | 50% | 86 | 21% | 74 | 100% |
| nut_m24 on_edge | 34 | 100% | 74% | 18% | 34 | 41% | 16 | 81% |
| nut_m30 lying | 63 | 100% | 90% | 13% | 63 | 41% | 44 | 100% |
| nut_m30 on_edge | 37 | 100% | 95% | 3% | 37 | 57% | 16 | 100% |
| nut_m36 lying | 26 | 100% | 100% | 0% | 26 | 38% | 14 | 86% |
| nut_m36 on_edge | 34 | 100% | 85% | 0% | 34 | 38% | 16 | 88% |
| washer_m33 lying | 55 | 100% | 93% | 24% | 55 | 84% | 15 | 100% |

- right camera, task parts visible: classical right size 95%, found 100% (n=920); network right size 38%
- left camera, task parts visible: classical right size 50%, found 91% (n=847); network right size 25%
- wrist camera, task parts visible: classical right size 98%, found 100% (n=780); network right size 50%

- bolt keypoints, right camera, right-size bolts (n=582): head error median 0.8 px, p90 2.0 px; tip median 0.9 px, p90 2.5 px

## False positives (classical detections on no part), per camera

- wrist: 0 in 400 images (0 labelled as kit parts); on ; kit labels ; runtime median 30.2 ms, p90 50.2 ms
  - clutter parts read as kit parts: nut_m24 3
- left: 0 in 400 images (0 labelled as kit parts); on ; kit labels ; runtime median 29.6 ms, p90 48.3 ms
  - clutter parts read as kit parts: none
- right: 0 in 400 images (0 labelled as kit parts); on ; kit labels ; runtime median 0.0 ms, p90 34.3 ms
  - clutter parts read as kit parts: nut_m24 4

## First look by the goal's part

| goal part | n | with fallback: right part | of which classical | wrong part | nothing | baseline network alone |
|---|---|---|---|---|---|---|
| bolt_m16x50 | 88 | 98% | 41 | 0% | 2% | 51% |
| bolt_m24x70 | 80 | 100% | 64 | 0% | 0% | 20% |
| bolt_m30x100 | 85 | 100% | 0 | 0% | 0% | 100% |
| nut_m24 | 30 | 47% | 1 | 47% | 7% | 23% |
| nut_m30 | 32 | 84% | 25 | 3% | 12% | 6% |
| nut_m36 | 30 | 93% | 28 | 0% | 7% | 0% |
| washer_m33 | 55 | 100% | 6 | 0% | 0% | 89% |

Wrong picks (goal part -> chosen part, detector): nut_m24 -> nut_m30:task (network) x14, nut_m30 -> nut_m24:task (classical) x1
Position error of classical picks of the right part (estimate xy vs true centre, n=165): median 30.6 mm, p90 62.4 mm

