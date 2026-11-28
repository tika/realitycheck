# Classical fallback detector: 400 distinct scenes

(No standalone columns in this run: it was made without --classical.)

## First look by the goal's part

| goal part | n | with fallback: right part | of which classical | wrong part | nothing | baseline network alone |
|---|---|---|---|---|---|---|
| bolt_m16x50 | 88 | 100% | 18 | 0% | 0% | 81% |
| bolt_m24x70 | 80 | 100% | 1 | 0% | 0% | 99% |
| bolt_m30x100 | 85 | 100% | 8 | 0% | 0% | 92% |
| nut_m24 | 30 | 43% | 0 | 50% | 7% | 10% |
| nut_m30 | 32 | 84% | 25 | 0% | 16% | 6% |
| nut_m36 | 30 | 100% | 5 | 0% | 0% | 83% |
| washer_m33 | 55 | 100% | 0 | 0% | 0% | 100% |

Wrong picks (goal part -> chosen part, detector): nut_m24 -> nut_m30:task (network) x15
Position error of classical picks of the right part (estimate xy vs true centre, n=57): median 24.7 mm, p90 50.5 mm

