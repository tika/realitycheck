# Side-camera calibration variants: 400 scenes

Ground error at the task parts: each part's TRUE pixel cast through the variant camera onto its true height, distance to its true centre of mass. Camera errors are per scene.

| camera | variant | parts | ground median mm | ground p90 mm | scenes solved | camera centre median mm | rotation median deg |
|---|---|---|---|---|---|---|---|
| right | nominal | 903 | 30.1 | 40.4 | 0/400 | 13.8 | 1.61 |
| right | pnp | 903 | 26.6 | 45.2 | 339/400 | 25.9 | 2.33 |
| right | prior | 903 | 19.0 | 35.9 | 339/400 | 14.1 | 1.55 |
| right | prior_px3 | 903 | 14.9 | 31.6 | 339/400 | 11.4 | 1.20 |
| right | prior_px4 | 903 | 14.1 | 30.3 | 339/400 | 10.8 | 1.28 |
| right | prior_px6 | 903 | 13.5 | 29.2 | 339/400 | 10.7 | 1.39 |
| right | prior_px8 | 903 | 14.5 | 29.2 | 339/400 | 11.1 | 1.34 |
| right | rot_only | 903 | 24.1 | 44.6 | 0/400 | 13.8 | 2.27 |
| right | pnp_true_fixture | 903 | 25.1 | 41.9 | 339/400 | 28.0 | 2.48 |
| left | nominal | 920 | 72.8 | 135.9 | 0/400 | 15.6 | 1.43 |
| left | pnp | 920 | 20.4 | 40.4 | 400/400 | 11.4 | 1.31 |
| left | prior | 920 | 19.2 | 33.1 | 400/400 | 7.5 | 0.73 |
| left | prior_px3 | 920 | 18.2 | 31.2 | 400/400 | 7.9 | 0.75 |
| left | prior_px4 | 920 | 17.7 | 34.9 | 400/400 | 7.8 | 0.81 |
| left | prior_px6 | 920 | 18.5 | 36.1 | 400/400 | 9.2 | 1.00 |
| left | prior_px8 | 920 | 20.9 | 35.4 | 400/400 | 9.8 | 1.12 |
| left | rot_only | 920 | 25.3 | 51.8 | 0/400 | 15.6 | 1.70 |
| left | pnp_true_fixture | 920 | 17.0 | 38.5 | 400/400 | 10.1 | 1.19 |
