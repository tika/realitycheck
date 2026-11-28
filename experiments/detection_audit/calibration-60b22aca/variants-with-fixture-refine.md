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
| right | refine | 903 | 5.0 | 8.8 | 400/400 | 13.7 | 0.69 |
| right | prior_refined_fixture | 903 | 12.2 | 29.3 | 339/400 | 11.5 | 1.22 |
| right | refine_prior | 903 | 5.0 | 8.8 | 400/400 | 13.7 | 0.69 |
| left | nominal | 920 | 72.8 | 135.9 | 0/400 | 15.6 | 1.43 |
| left | pnp | 920 | 20.4 | 40.4 | 400/400 | 11.4 | 1.31 |
| left | prior | 920 | 19.2 | 33.1 | 400/400 | 7.5 | 0.73 |
| left | prior_px3 | 920 | 18.2 | 31.2 | 400/400 | 7.9 | 0.75 |
| left | prior_px4 | 920 | 17.7 | 34.9 | 400/400 | 7.8 | 0.81 |
| left | prior_px6 | 920 | 18.5 | 36.1 | 400/400 | 9.2 | 1.00 |
| left | prior_px8 | 920 | 20.9 | 35.4 | 400/400 | 9.8 | 1.12 |
| left | rot_only | 920 | 25.3 | 51.8 | 0/400 | 15.6 | 1.70 |
| left | pnp_true_fixture | 920 | 17.0 | 38.5 | 400/400 | 10.1 | 1.19 |
| left | refine | 920 | 18.1 | 41.1 | 400/400 | 8.8 | 1.18 |
| left | prior_refined_fixture | 920 | 15.9 | 31.0 | 400/400 | 6.8 | 0.87 |
| left | refine_prior | 920 | 15.9 | 31.0 | 400/400 | 6.8 | 0.87 |

Fixture seats (bore mouths and pocket centres) vs the true fixture pose, mm:

- bore policy: median 2.32, p90 4.74, max 16.30 (n=1200)
- bore refined: median 1.72, p90 2.29, max 2.67 (n=1200)
- hex policy: median 2.21, p90 4.96, max 15.56 (n=1200)
- hex refined: median 1.83, p90 2.51, max 2.80 (n=1200)
- fixture pose changed by fit_pose in 400/400 scenes; right camera refined (not the fallback) in 400/400 (with the prior as fallback: 400/400)
