# Classical fallback detector: 400 distinct scenes

(No standalone columns in this run: it was made without --classical.)

## First look by the goal's part

| goal part | n | with fallback: right part | of which classical | wrong part | nothing | baseline network alone |
|---|---|---|---|---|---|---|
| bolt_m16x50 | 88 | 99% | 16 | 0% | 1% | 81% |
| bolt_m24x70 | 80 | 100% | 8 | 0% | 0% | 90% |
| bolt_m30x100 | 85 | 100% | 0 | 0% | 0% | 100% |
| nut_m24 | 30 | 50% | 2 | 50% | 0% | 10% |
| nut_m30 | 32 | 75% | 22 | 12% | 12% | 6% |
| nut_m36 | 30 | 100% | 5 | 0% | 0% | 83% |
| washer_m33 | 55 | 100% | 0 | 0% | 0% | 100% |

Wrong picks (goal part -> chosen part, detector): nut_m24 -> nut_m30:task (network) x15, nut_m30 -> nut_m24:task (network) x3, nut_m30 -> nut_m24:task (classical) x1
Position error of classical picks of the right part (estimate xy vs true centre, n=53): median 30.6 mm, p90 50.5 mm

