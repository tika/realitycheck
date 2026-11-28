# Classical fallback detector: 400 distinct scenes

## Per part and resting pose, task parts (goal parts and decoys)

`found`: a classical detection on the part; `right size`: one with its part id. Network = the run's part detector on the same camera.

| part, pose | right n | right: found | right: right size | network right size | left n | left right size | wrist n | wrist right size |
|---|---|---|---|---|---|---|---|---|
| bolt_m16x50 leaning | 29 | 100% | 90% | 38% | 0 | n/a | 29 | 83% |
| bolt_m16x50 lying | 231 | 100% | 100% | 83% | 230 | 57% | 231 | 100% |
| bolt_m16x50 standing | 30 | 100% | 100% | 97% | 30 | 50% | 30 | 100% |
| bolt_m24x70 leaning | 28 | 100% | 100% | 39% | 0 | n/a | 28 | 100% |
| bolt_m24x70 lying | 118 | 100% | 100% | 77% | 118 | 57% | 118 | 100% |
| bolt_m24x70 standing | 44 | 100% | 100% | 95% | 44 | 36% | 44 | 100% |
| bolt_m30x100 leaning | 29 | 100% | 100% | 72% | 14 | 0% | 29 | 100% |
| bolt_m30x100 lying | 30 | 100% | 100% | 40% | 30 | 60% | 30 | 100% |
| bolt_m30x100 standing | 46 | 100% | 100% | 100% | 46 | 52% | 46 | 100% |
| nut_m24 lying | 86 | 100% | 92% | 81% | 86 | 15% | 74 | 100% |
| nut_m24 on_edge | 34 | 100% | 79% | 26% | 34 | 41% | 16 | 100% |
| nut_m30 lying | 63 | 100% | 100% | 30% | 63 | 46% | 44 | 100% |
| nut_m30 on_edge | 37 | 100% | 95% | 22% | 37 | 57% | 16 | 100% |
| nut_m36 lying | 26 | 100% | 100% | 42% | 26 | 38% | 14 | 86% |
| nut_m36 on_edge | 34 | 100% | 94% | 32% | 34 | 47% | 16 | 88% |
| washer_m33 lying | 55 | 100% | 93% | 58% | 55 | 84% | 15 | 100% |

- right camera, task parts visible: classical right size 97%, found 100% (n=920); network right size 67%
- left camera, task parts visible: classical right size 49%, found 91% (n=847); network right size 54%
- wrist camera, task parts visible: classical right size 99%, found 100% (n=780); network right size 56%

World position of right-size classical parts, right camera, vs the true centre of mass (the camera is the look's calibrated one):

- bolt_m16x50 leaning: median 31.4 mm, p90 45.6 mm (n=26)
- bolt_m16x50 lying: median 26.9 mm, p90 41.5 mm (n=231)
- bolt_m16x50 standing: median 27.4 mm, p90 53.8 mm (n=30)
- bolt_m24x70 leaning: median 16.0 mm, p90 45.7 mm (n=28)
- bolt_m24x70 lying: median 26.7 mm, p90 42.4 mm (n=118)
- bolt_m24x70 standing: median 28.4 mm, p90 50.7 mm (n=44)
- bolt_m30x100 leaning: median 14.6 mm, p90 44.9 mm (n=29)
- bolt_m30x100 lying: median 21.6 mm, p90 44.0 mm (n=30)
- bolt_m30x100 standing: median 26.8 mm, p90 51.2 mm (n=46)
- nut_m24 lying: median 20.5 mm, p90 37.8 mm (n=79)
- nut_m24 on_edge: median 25.1 mm, p90 43.0 mm (n=27)
- nut_m30 lying: median 20.3 mm, p90 39.4 mm (n=63)
- nut_m30 on_edge: median 24.9 mm, p90 35.0 mm (n=35)
- nut_m36 lying: median 20.8 mm, p90 44.3 mm (n=26)
- nut_m36 on_edge: median 25.1 mm, p90 36.7 mm (n=32)
- washer_m33 lying: median 22.0 mm, p90 34.6 mm (n=51)

- bolt keypoints, right camera, right-size bolts (n=582): head error median 0.6 px, p90 1.3 px; tip median 0.9 px, p90 2.3 px

## False positives (classical detections on no part), per camera

- wrist: 0 in 400 images (0 labelled as kit parts); on ; kit labels ; runtime median 76.7 ms, p90 195.8 ms
  - clutter parts read as kit parts: nut_m24 3
- left: 0 in 400 images (0 labelled as kit parts); on ; kit labels ; runtime median 73.8 ms, p90 134.7 ms
  - clutter parts read as kit parts: nut_m24 1
- right: 0 in 400 images (0 labelled as kit parts); on ; kit labels ; runtime median 76.6 ms, p90 132.2 ms
  - clutter parts read as kit parts: nut_m24 4

## First look by the goal's part

| goal part | n | with fallback: right part | of which classical | wrong part | nothing | baseline network alone |
|---|---|---|---|---|---|---|
| bolt_m16x50 | 88 | 100% | 17 | 0% | 0% | 81% |
| bolt_m24x70 | 80 | 100% | 1 | 0% | 0% | 99% |
| bolt_m30x100 | 85 | 100% | 7 | 0% | 0% | 92% |
| nut_m24 | 30 | 10% | 0 | 90% | 0% | 10% |
| nut_m30 | 32 | 84% | 25 | 9% | 6% | 6% |
| nut_m36 | 30 | 100% | 5 | 0% | 0% | 83% |
| washer_m33 | 55 | 100% | 0 | 0% | 0% | 100% |

Wrong picks (goal part -> chosen part, detector): nut_m24 -> nut_m30:task (network) x27, nut_m30 -> nut_m24:task (network) x3
Position error of classical picks of the right part (estimate xy vs true centre, n=55): median 24.7 mm, p90 50.5 mm

