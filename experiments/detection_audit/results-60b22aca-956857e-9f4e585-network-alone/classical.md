# Classical fallback detector: 400 distinct scenes

(No standalone columns in this run: it was made without --classical.)

## First look by the goal's part

| goal part | n | with fallback: right part | of which classical | wrong part | nothing | baseline network alone |
|---|---|---|---|---|---|---|
| bolt_m16x50 | 88 | 81% | 0 | 0% | 19% | 81% |
| bolt_m24x70 | 80 | 99% | 0 | 0% | 1% | 99% |
| bolt_m30x100 | 85 | 92% | 0 | 0% | 8% | 92% |
| nut_m24 | 30 | 10% | 0 | 90% | 0% | 10% |
| nut_m30 | 32 | 6% | 0 | 9% | 84% | 6% |
| nut_m36 | 30 | 83% | 0 | 0% | 17% | 83% |
| washer_m33 | 55 | 100% | 0 | 0% | 0% | 100% |

Wrong picks (goal part -> chosen part, detector): nut_m24 -> nut_m30:task (network) x27, nut_m30 -> nut_m24:task (network) x3
Position error of classical picks of the right part (estimate xy vs true centre, n=0): median n/a mm, p90 n/a mm

