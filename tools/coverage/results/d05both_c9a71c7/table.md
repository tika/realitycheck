# Coverage matrix: per-episode table (329 rows)

candidate: d05both keanucz/realitycheck-policy c9a71c7 (CPU, complete)

| cell | goal | start | size | wording | prof | seed | ok | score | steps | met | stop | Fmax N | route | category | detail | instruction played |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolts2 | bolt_a:leaning+bolt_b:lying | M16 + M24 bolts | size | eval | 68 | OK | 80.4 | 757 | 2/2 |  | 52 | - | ok |  | Seat the M24 bolt and the M16 bolt in their holes. |
| bolts2_16_24_leaning_lying | bolts2 | bolt_a:leaning+bolt_b:lying | M16 + M24 bolts | size | eval | 69 | OK | 79.4 | 756 | 2/2 |  | 38 | - | ok |  | Put the M16 bolt in its matching hole, then the M24 bolt in its matching hole. |
| bolts2_16_30_lying_lying | bolts2 | bolt_a:lying+bolt_b:lying | M16 + M30 bolts | size | eval | 38 | - | 0.9 | 1200 | 0/2 |  | 237! | - | time out | g0: d 369.7 mm, pose_ok False, released True, at_rest True [0/2 met] | Seat the M30 bolt and the M16 bolt in their holes. |
| bolts2_16_30_lying_lying | bolts2 | bolt_a:lying+bolt_b:lying | M16 + M30 bolts | size | eval | 39 | OK | 72.9 | 559 | 2/2 |  | 537! | - | ok |  | Insert the M16 bolt and the M30 bolt into the holes that match their sizes. |
| bolts2_16_30_lying_lying | bolts2 | bolt_a:lying+bolt_b:lying | M16 + M30 bolts | size | public | 40 | - | 0.8 | 1200 | 0/2 |  | 309! | - | time out | g0: d 311.9 mm, pose_ok False, released True, at_rest True [0/2 met] | Seat the M30 bolt and the M16 bolt in their holes. |
| bolts2_24_30_standing_lying | bolts2 | bolt_a:standing+bolt_b:lying | M24 + M30 bolts | size | eval | 56 | OK | 81.2 | 707 | 2/2 |  | 22 | - | ok |  | Put the M24 bolt in its matching hole, then the M30 bolt in its matching hole. |
| bolts2_24_30_standing_lying | bolts2 | bolt_a:standing+bolt_b:lying | M24 + M30 bolts | size | eval | 57 | OK | 76.4 | 1069 | 2/2 |  | 27 | - | ok |  | Seat the M30 bolt and the M24 bolt in their holes. |
| bore_16_leaning_size | bore | bolt:leaning | M16 | size | eval | 22 | OK | 88.7 | 341 | 1/1 |  | 45 | - | ok |  | Insert the M16 bolt into the hole that matches its size. |
| bore_16_leaning_size | bore | bolt:leaning | M16 | size | eval | 23 | OK | 88.3 | 476 | 1/1 |  | 67 | - | ok |  | Put the M16 bolt in its matching hole. |
| bore_16_lying_pos | bore | bolt:lying | M16 vs M24 | pos | eval | 74 | OK | 93.3 | 223 | 1/1 |  | 33 | - | ok |  | Seat the bolt nearer the tray in its hole. |
| bore_16_lying_pos | bore | bolt:lying | M16 vs M24 | pos | eval | 75 | OK | 99.4 | 221 | 1/1 |  | 34 | - | ok |  | Put the bolt nearer the robot in its matching hole. |
| bore_16_lying_rule_smaller | bore | bolt:lying | M16 vs M24 | rule | eval | 74 | OK | 93.3 | 223 | 1/1 |  | 33 | - | ok |  | Seat the smaller bolt in its hole. |
| bore_16_lying_rule_smaller | bore | bolt:lying | M16 vs M24 | rule | eval | 75 | OK | 95.3 | 240 | 1/1 |  | 24 | - | ok |  | Put the smaller of the two bolts in its matching hole. |
| bore_16_lying_size | bore | bolt:lying | M16 | size | eval | 76 | OK | 82.8 | 224 | 1/1 |  | 30 | - | ok |  | Insert the M16 bolt into the hole that matches its size. |
| bore_16_lying_size | bore | bolt:lying | M16 | size | eval | 77 | OK | 95.9 | 217 | 1/1 |  | 47 | - | ok |  | Insert the M16 bolt into the hole that matches its size. |
| bore_16_lying_size | bore | bolt:lying | M16 | size | public | 78 | OK | 82.9 | 212 | 1/1 |  | 36 | - | ok |  | Insert the M16 bolt into the hole that matches its size. |
| bore_16_standing_size | bore | bolt:standing | M16 | size | eval | 66 | OK | 78.8 | 476 | 1/1 |  | 33 | - | ok |  | Put the M16 bolt in its matching hole. |
| bore_16_standing_size | bore | bolt:standing | M16 | size | eval | 67 | OK | 87.5 | 504 | 1/1 |  | 33 | - | ok |  | Insert the M16 bolt into the hole that matches its size. |
| bore_24_leaning_rule_shorter | bore | bolt:leaning | M24 vs M30 | rule | eval | 4 | OK | 86.7 | 518 | 1/1 |  | 23 | - | ok |  | Insert the shorter bolt into the hole that matches its size. |
| bore_24_leaning_rule_shorter | bore | bolt:leaning | M24 vs M30 | rule | eval | 5 | OK | 81.3 | 518 | 1/1 |  | 28 | - | ok |  | Insert the shorter bolt into the hole that matches its size. |
| bore_24_leaning_size | bore | bolt:leaning | M24 | size | eval | 30 | OK | 87.4 | 471 | 1/1 |  | 26 | - | ok |  | Put the M24 bolt in its matching hole. |
| bore_24_leaning_size | bore | bolt:leaning | M24 | size | eval | 31 | OK | 85.8 | 540 | 1/1 |  | 28 | - | ok |  | Put the M24 bolt in its matching hole. |
| bore_24_lying_pos | bore | bolt:lying | M24 vs M30 | pos | eval | 40 | OK | 93.5 | 196 | 1/1 |  | 24 | - | ok |  | Seat the bolt nearer the tray in its hole. |
| bore_24_lying_pos | bore | bolt:lying | M24 vs M30 | pos | eval | 41 | OK | 83.1 | 200 | 1/1 |  | 27 | - | ok |  | Seat the bolt nearer the tray in its hole. |
| bore_24_lying_size | bore | bolt:lying | M24 | size | eval | 46 | OK | 101.0 | 198 | 1/1 |  | 32 | - | ok |  | Seat the M24 bolt in its hole. |
| bore_24_lying_size | bore | bolt:lying | M24 | size | eval | 47 | OK | 86.7 | 207 | 1/1 |  | 28 | - | ok |  | Put the M24 bolt in its matching hole. |
| bore_24_lying_size | bore | bolt:lying | M24 | size | public | 48 | OK | 101.1 | 197 | 1/1 |  | 27 | - | ok |  | Insert the M24 bolt into the hole that matches its size. |
| bore_24_standing_rule_longer | bore | bolt:standing | M24 vs M16 | rule | eval | 8 | OK | 78.0 | 475 | 1/1 |  | 21 | - | ok |  | Put the longer of the two bolts in its matching hole. |
| bore_24_standing_rule_longer | bore | bolt:standing | M24 vs M16 | rule | eval | 9 | OK | 88.0 | 478 | 1/1 |  | 22 | - | ok |  | Seat the longer bolt in its hole. |
| bore_24_standing_size | bore | bolt:standing | M24 | size | eval | 68 | OK | 74.8 | 477 | 1/1 |  | 22 | - | ok |  | Seat the M24 bolt in its hole. |
| bore_24_standing_size | bore | bolt:standing | M24 | size | eval | 69 | OK | 88.2 | 480 | 1/1 |  | 23 | - | ok |  | Put the M24 bolt in its matching hole. |
| bore_30_leaning_size | bore | bolt:leaning | M30 | size | eval | 72 | OK | 82.2 | 458 | 1/1 |  | 9 | - | ok |  | Seat the M30 bolt in its hole. |
| bore_30_leaning_size | bore | bolt:leaning | M30 | size | eval | 73 | OK | 72.4 | 404 | 1/1 |  | 14 | - | ok |  | Seat the M30 bolt in its hole. |
| bore_30_lying_bare | bore | bolt:lying | M30 | bare | eval | 78 | OK | 95.7 | 213 | 1/1 |  | 8 | - | ok |  | Insert the bolt into the hole that matches its size. |
| bore_30_lying_bare | bore | bolt:lying | M30 | bare | eval | 79 | OK | 76.0 | 238 | 1/1 |  | 14 | - | ok |  | Seat the bolt in its hole. |
| bore_30_lying_rule_larger | bore | bolt:lying | M30 vs M24 | rule | eval | 56 | OK | 90.6 | 202 | 1/1 |  | 11 | - | ok |  | Put the larger of the two bolts in its matching hole. |
| bore_30_lying_rule_larger | bore | bolt:lying | M30 vs M24 | rule | eval | 57 | OK | 75.9 | 245 | 1/1 |  | 13 | - | ok |  | Seat the larger bolt in its hole. |
| bore_30_lying_size | bore | bolt:lying | M30 | size | eval | 42 | OK | 99.1 | 226 | 1/1 |  | 11 | - | ok |  | Put the M30 bolt in its matching hole. |
| bore_30_lying_size | bore | bolt:lying | M30 | size | eval | 43 | OK | 100.4 | 207 | 1/1 |  | 17 | - | ok |  | Put the M30 bolt in its matching hole. |
| bore_30_lying_size | bore | bolt:lying | M30 | size | public | 44 | OK | 90.6 | 207 | 1/1 |  | 17 | - | ok |  | Put the M30 bolt in its matching hole. |
| bore_30_standing_size | bore | bolt:standing | M30 | size | eval | 16 | OK | 80.1 | 495 | 1/1 |  | 20 | - | ok |  | Put the M30 bolt in its matching hole. |
| bore_30_standing_size | bore | bolt:standing | M30 | size | eval | 17 | OK | 73.3 | 946 | 1/1 |  | 12 | - | ok |  | Seat the M30 bolt in its hole. |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | eval | 52 | OK | 81.0 | 706 | 2/2 |  | 50 | - | ok |  | Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | eval | 53 | OK | 80.7 | 696 | 2/2 |  | 54 | - | ok |  | Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | public | 54 | OK | 78.6 | 591 | 2/2 |  | 60 | - | ok |  | Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | eval | 68 | - | 7.5 | 737 | 1/2 |  | 31 | - | pose misread | g0: policy saw lying, engine start pose leaning [1/2 met] | Seat the nut in its hex pocket and the smaller bolt in its hole. |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | eval | 69 | OK | 75.8 | 862 | 2/2 |  | 58 | - | ok |  | Put the smaller of the two bolts in its matching hole, then the nut in its matching hex pocket. |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | public | 70 | - | 9.0 | 885 | 1/2 |  | 119 | - | insertion missed / not seated | g1: d 74.9 mm, pose_ok False, released True, at_rest True [1/2 met] | Seat the nut in its hex pocket and the smaller bolt in its hole. |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | eval | 62 | OK | 88.7 | 373 | 2/2 |  | 33 | - | ok |  | Put the bolt nearer the tray in its matching hole and the nut in its matching hex pocket. |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | eval | 63 | OK | 84.7 | 356 | 2/2 |  | 35 | - | ok |  | Insert the bolt nearer the tray into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | public | 64 | OK | 84.4 | 326 | 2/2 |  | 33 | - | ok |  | Put the bolt nearer the tray in its matching hole and the nut in its matching hex pocket. |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | eval | 0 | OK | 87.5 | 345 | 2/2 |  | 29 | - | ok |  | Put the smaller of the two bolts in its matching hole, then the nut in its matching hex pocket. |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | eval | 1 | OK | 85.0 | 350 | 2/2 |  | 28 | - | ok |  | Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | public | 2 | OK | 91.9 | 372 | 2/2 |  | 33 | - | ok |  | Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | eval | 0 | OK | 87.5 | 345 | 2/2 |  | 29 | - | ok |  | Put the shorter bolt in its matching hole and the nut in its matching hex pocket. |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | eval | 1 | OK | 85.0 | 350 | 2/2 |  | 28 | - | ok |  | Insert the shorter bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | public | 2 | OK | 91.9 | 372 | 2/2 |  | 33 | - | ok |  | Insert the shorter bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | eval | 44 | OK | 74.7 | 711 | 2/2 |  | 256! | - | ok |  | Put the smaller of the two bolts in its matching hole, then the nut in its matching hex pocket. |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | eval | 45 | OK | 76.0 | 568 | 2/2 |  | 23 | - | ok |  | Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | public | 46 | OK | 83.6 | 579 | 2/2 |  | 34 | - | ok |  | Seat the nut in its hex pocket and the smaller bolt in its hole. |
| p2like_24_24_larger_standing | fixture | bolt:standing+nut:on_edge | M24 bolt + M24 nut (decoy M16) | rule | eval | 28 | OK | 76.8 | 892 | 2/2 |  | 26 | - | ok |  | Insert the larger bolt into its matching hole and seat the nut in its matching hex pocket. |
| p2like_24_24_larger_standing | fixture | bolt:standing+nut:on_edge | M24 bolt + M24 nut (decoy M16) | rule | eval | 29 | OK | 80.6 | 799 | 2/2 |  | 29 | - | ok |  | Put the larger bolt in the hole that matches its size, then the nut in the hex pocket that matches its size. |
| p2like_30_36_larger | fixture | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | rule | eval | 70 | OK | 92.9 | 343 | 2/2 |  | 10 | - | ok |  | Insert the larger bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| p2like_30_36_larger | fixture | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | rule | eval | 71 | OK | 85.7 | 381 | 2/2 |  | 13 | - | ok |  | Insert the larger bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size. |
| mixed_bore24_washer16 | mixed | bolt:lying+washer:lying | M24 bolt + washer over M16 hole | size | eval | 28 | OK | 83.2 | 358 | 2/2 |  | 49 | - | ok |  | Insert the M24 bolt into its matching hole, then place the washer flat over the M16 hole. |
| mixed_bore24_washer16 | mixed | bolt:lying+washer:lying | M24 bolt + washer over M16 hole | size | eval | 29 | OK | 77.7 | 332 | 2/2 |  | 58 | - | ok |  | Place the washer flat over the M16 hole and put the M24 bolt in its matching hole. |
| mixed_bore30_nut24tray | mixed | bolt:standing+nut:on_edge | M30 bolt hole + M24 nut tray | size | eval | 0 | OK | 72.9 | 701 | 2/2 |  | 40 | - | ok |  | Put the M24 nut in the tray, then insert the M30 bolt into the hole that matches its size. |
| mixed_bore30_nut24tray | mixed | bolt:standing+nut:on_edge | M30 bolt hole + M24 nut tray | size | eval | 1 | - | 1.5 | 1200 | 0/2 |  | 714! | - | time out | g0: d 109.1 mm, pose_ok False, released True, at_rest True [0/2 met] | Insert the M30 bolt into its matching hole and put the M24 nut in the tray. |
| mixed_pocket36_washer_tray | mixed | nut:lying+washer:lying | M36 nut pocket + washer tray | size | eval | 44 | OK | 91.8 | 249 | 2/2 |  | 40 | - | ok |  | Put the washer in the tray and the M36 nut in its matching hex pocket. |
| mixed_pocket36_washer_tray | mixed | nut:lying+washer:lying | M36 nut pocket + washer tray | size | eval | 45 | OK | 96.8 | 248 | 2/2 |  | 140 | - | ok |  | Seat the M36 nut in its hex pocket, then put the washer in the tray. |
| mixed_stand24_pocket30 | mixed | bolt:lying+nut:lying | M24 bolt stand + M30 nut pocket | size | eval | 56 | OK | 82.3 | 722 | 2/2 |  | 51 | - | ok |  | Stand the M24 bolt on its head in the tray, then seat the M30 nut in its hex pocket. |
| mixed_stand24_pocket30 | mixed | bolt:lying+nut:lying | M24 bolt stand + M30 nut pocket | size | eval | 57 | OK | 80.8 | 728 | 2/2 |  | 36 | - | ok |  | Stand the M24 bolt on its head in the tray, then seat the M30 nut in its hex pocket. |
| nuts2_24_36_lying_lying | nuts2 | nut_a:lying+nut_b:lying | M24 + M36 nuts | size | eval | 64 | OK | 89.4 | 279 | 2/2 |  | 3 | - | ok |  | Put the M24 nut in its matching hex pocket, then the M36 nut in its matching hex pocket. |
| nuts2_24_36_lying_lying | nuts2 | nut_a:lying+nut_b:lying | M24 + M36 nuts | size | eval | 65 | OK | 92.5 | 284 | 2/2 |  | 3 | - | ok |  | Place the M36 nut and the M24 nut in their hex pockets. |
| nuts2_30_36_on_edge_lying | nuts2 | nut_a:on_edge+nut_b:lying | M30 + M36 nuts | size | eval | 8 | - | 9.6 | 719 | 1/2 |  | 57 | - | insertion missed / not seated | g0: d 4.4 mm, pose_ok False, released True, at_rest True [1/2 met] | Put the M30 nut in its matching hex pocket, then the M36 nut in its matching hex pocket. |
| nuts2_30_36_on_edge_lying | nuts2 | nut_a:on_edge+nut_b:lying | M30 + M36 nuts | size | eval | 9 | - | 7.5 | 373 | 1/2 |  | 2 | - | parse wrong | parsed 1 goals [('nut', 'pocket')], true [('nut', 'pocket'), ('nut', 'pocket')] | Place the M36 nut and the M30 nut in their hex pockets. |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | eval | 48 | OK | 83.6 | 492 | 2/2 |  | 40 | - | ok |  | Insert the M16 bolt into the hole that matches its size, then seat the M24 nut in the hex pocket that matches its size. |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | eval | 49 | OK | 80.6 | 694 | 2/2 |  | 62 | - | ok |  | Put the M16 bolt in its matching hole and the M24 nut in its matching hex pocket. |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | public | 50 | OK | 83.3 | 650 | 2/2 |  | 61 | - | ok |  | Insert the M16 bolt into the hole that matches its size, then seat the M24 nut in the hex pocket that matches its size. |
| pair_16_24_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M24 nut (decoy M24) | size | eval | 16 | OK | 81.1 | 381 | 2/2 |  | 58 | - | ok |  | Put the M16 bolt in its matching hole and the M24 nut in its matching hex pocket. |
| pair_16_24_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M24 nut (decoy M24) | size | eval | 17 | - | 9.6 | 501 | 1/2 |  | 58 | - | insertion missed / not seated | g1: d 2.7 mm, pose_ok False, released True, at_rest True [1/2 met] | Seat the M24 nut in its hex pocket and the M16 bolt in its hole. |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | eval | 0 | OK | 84.3 | 355 | 2/2 |  | 34 | - | ok |  | Put the M16 bolt in its matching hole and the M30 nut in its matching hex pocket. |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | eval | 1 | OK | 86.9 | 352 | 2/2 |  | 30 | - | ok |  | Insert the M16 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | public | 2 | OK | 91.6 | 381 | 2/2 |  | 33 | - | ok |  | Insert the M16 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_16_36_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | eval | 74 | OK | 90.2 | 373 | 2/2 |  | 34 | - | ok |  | Seat the M36 nut in its hex pocket and the M16 bolt in its hole. |
| pair_16_36_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | eval | 75 | OK | 88.7 | 402 | 2/2 |  | 24 | - | ok |  | Put the M16 bolt in its matching hole and the M36 nut in its matching hex pocket. |
| pair_16_36_lying_lying_nb | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | eval | 46 | OK | 90.7 | 374 | 2/2 |  | 37 | - | ok |  | First put the M36 nut in the hex pocket that matches its size, then the M16 bolt in the hole that matches its size. |
| pair_16_36_lying_lying_nb | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | eval | 47 | - | 9.6 | 480 | 1/2 |  | 68 | - | insertion missed / not seated | g0: d 5.0 mm, pose_ok False, released False, at_rest True [1/2 met] | First put the M36 nut in the hex pocket that matches its size, then the M16 bolt in the hole that matches its size. |
| pair_16_36_lying_on_edge | pair | bolt:lying+nut:on_edge | M16 bolt + M36 nut (decoy M24) | size | eval | 18 | OK | 79.8 | 631 | 2/2 |  | 36 | - | ok |  | Put the M16 bolt in its matching hole and the M36 nut in its matching hex pocket. |
| pair_16_36_lying_on_edge | pair | bolt:lying+nut:on_edge | M16 bolt + M36 nut (decoy M24) | size | eval | 19 | - | 9.6 | 749 | 1/2 |  | 41 | - | insertion missed / not seated | g1: d 11.9 mm, pose_ok False, released True, at_rest True [1/2 met] | Insert the M16 bolt into the hole that matches its size, then seat the M36 nut in the hex pocket that matches its size. |
| pair_24_24_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M24 nut (decoy M16) | size | eval | 62 | OK | 91.9 | 368 | 2/2 |  | 23 | - | ok |  | Insert the M24 bolt into the hole that matches its size, then seat the M24 nut in the hex pocket that matches its size. |
| pair_24_24_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M24 nut (decoy M16) | size | eval | 63 | OK | 86.0 | 343 | 2/2 |  | 26 | - | ok |  | Seat the M24 nut in its hex pocket and the M24 bolt in its hole. |
| pair_24_24_lying_on_edge | pair | bolt:lying+nut:on_edge | M24 bolt + M24 nut (decoy M16) | size | eval | 22 | OK | 77.6 | 526 | 2/2 |  | 28 | - | ok |  | Insert the M24 bolt into the hole that matches its size, then seat the M24 nut in the hex pocket that matches its size. |
| pair_24_24_lying_on_edge | pair | bolt:lying+nut:on_edge | M24 bolt + M24 nut (decoy M16) | size | eval | 23 | OK | 77.6 | 581 | 2/2 |  | 29 | - | ok |  | Put the M24 bolt in its matching hole and the M24 nut in its matching hex pocket. |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | eval | 76 | OK | 74.7 | 881 | 2/2 |  | 26 | - | ok |  | Insert the M24 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | eval | 77 | OK | 74.1 | 829 | 2/2 |  | 26 | - | ok |  | Insert the M24 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | public | 78 | OK | 75.4 | 941 | 2/2 |  | 26 | - | ok |  | Insert the M24 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_24_30_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | eval | 78 | OK | 92.0 | 365 | 2/2 |  | 28 | - | ok |  | Insert the M24 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_24_30_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | eval | 79 | OK | 78.4 | 333 | 2/2 |  | 20 | - | ok |  | Seat the M30 nut in its hex pocket and the M24 bolt in its hole. |
| pair_24_30_lying_lying_ord | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | eval | 42 | OK | 85.2 | 377 | 2/2 |  | 22 | - | ok |  | Put the M24 bolt in its matching hole and the M30 nut in its matching hex pocket. |
| pair_24_30_lying_lying_ord | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | eval | 43 | OK | 81.0 | 378 | 2/2 |  | 27 | - | ok |  | Put the M24 bolt in its matching hole and the M30 nut in its matching hex pocket. |
| pair_24_30_standing_lying | pair | bolt:standing+nut:lying | M24 bolt + M30 nut (decoy M16) | size | eval | 44 | OK | 80.3 | 645 | 2/2 |  | 27 | - | ok |  | Put the M24 bolt in its matching hole and the M30 nut in its matching hex pocket. |
| pair_24_30_standing_lying | pair | bolt:standing+nut:lying | M24 bolt + M30 nut (decoy M16) | size | eval | 45 | OK | 81.2 | 647 | 2/2 |  | 20 | - | ok |  | Insert the M24 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | eval | 36 | OK | 83.8 | 371 | 2/2 |  | 24 | - | ok |  | Insert the M24 bolt into the hole that matches its size, then seat the M36 nut in the hex pocket that matches its size. |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | eval | 37 | OK | 79.9 | 337 | 2/2 |  | 28 | - | ok |  | Seat the M36 nut in its hex pocket and the M24 bolt in its hole. |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | public | 38 | OK | 75.9 | 332 | 2/2 |  | 65 | - | ok |  | Seat the M36 nut in its hex pocket and the M24 bolt in its hole. |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | eval | 70 | OK | 85.3 | 360 | 2/2 |  | 11 | - | ok |  | Seat the M24 nut in its hex pocket and the M30 bolt in its hole. |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | eval | 71 | OK | 89.1 | 392 | 2/2 |  | 11 | - | ok |  | Insert the M30 bolt into the hole that matches its size, then seat the M24 nut in the hex pocket that matches its size. |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | public | 72 | OK | 73.5 | 323 | 2/2 |  | 8 | - | ok |  | Seat the M24 nut in its hex pocket and the M30 bolt in its hole. |
| pair_30_30_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M30 nut (decoy M16) | size | eval | 22 | OK | 88.4 | 350 | 2/2 |  | 14 | - | ok |  | Insert the M30 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_30_30_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M30 nut (decoy M16) | size | eval | 23 | OK | 90.4 | 413 | 2/2 |  | 10 | - | ok |  | Put the M30 bolt in its matching hole and the M30 nut in its matching hex pocket. |
| pair_30_30_standing_on_edge | pair | bolt:standing+nut:on_edge | M30 bolt + M30 nut (decoy M16) | size | eval | 70 | OK | 79.4 | 723 | 2/2 |  | 4 | - | ok |  | Seat the M30 nut in its hex pocket and the M30 bolt in its hole. |
| pair_30_30_standing_on_edge | pair | bolt:standing+nut:on_edge | M30 bolt + M30 nut (decoy M16) | size | eval | 71 | OK | 72.8 | 683 | 2/2 |  | 4 | - | ok |  | Insert the M30 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size. |
| pair_30_36_leaning_lying | pair | bolt:leaning+nut:lying | M30 bolt + M36 nut (decoy M16) | size | eval | 40 | OK | 73.2 | 553 | 2/2 |  | 12 | - | ok |  | Seat the M36 nut in its hex pocket and the M30 bolt in its hole. |
| pair_30_36_leaning_lying | pair | bolt:leaning+nut:lying | M30 bolt + M36 nut (decoy M16) | size | eval | 41 | OK | 73.6 | 481 | 2/2 |  | 16 | - | ok |  | Seat the M36 nut in its hex pocket and the M30 bolt in its hole. |
| pair_30_36_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | size | eval | 60 | OK | 84.7 | 310 | 2/2 |  | 11 | - | ok |  | Seat the M36 nut in its hex pocket and the M30 bolt in its hole. |
| pair_30_36_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | size | eval | 61 | OK | 90.9 | 387 | 2/2 |  | 10 | - | ok |  | Insert the M30 bolt into the hole that matches its size, then seat the M36 nut in the hex pocket that matches its size. |
| pocket_24_lying_rule_smaller | pocket | nut:lying | M24 vs M36 nut | rule | eval | 40 | OK | 104.1 | 146 | 1/1 |  | 1 | - | ok |  | Place the smaller nut in its hex pocket. |
| pocket_24_lying_rule_smaller | pocket | nut:lying | M24 vs M36 nut | rule | eval | 41 | OK | 95.9 | 169 | 1/1 |  | 1 | - | ok |  | Place the smaller nut in its hex pocket. |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | eval | 78 | OK | 103.0 | 172 | 1/1 |  | 1 | - | ok |  | Seat the M24 nut in the hex pocket that matches its size. |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | eval | 79 | OK | 99.4 | 165 | 1/1 |  | 1 | - | ok |  | Place the M24 nut in its hex pocket. |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | public | 80 | OK | 100.2 | 149 | 1/1 |  | 1 | - | ok |  | Seat the M24 nut in the hex pocket that matches its size. |
| pocket_24_on_edge_size | pocket | nut:on_edge | M24 nut | size | eval | 26 | - | 4.2 | 464 | 0/1 |  | 39 | - | insertion missed / not seated | d 6.3 mm, pose_ok False, released True, at_rest True | Place the M24 nut in its hex pocket. |
| pocket_24_on_edge_size | pocket | nut:on_edge | M24 nut | size | eval | 27 | - | 4.2 | 473 | 0/1 |  | 29 | - | insertion missed / not seated | d 3.5 mm, pose_ok False, released True, at_rest True | Put the M24 nut in its matching hex pocket. |
| pocket_30_lying_pos | pocket | nut:lying | M30 vs M24 nut | pos | eval | 44 | OK | 98.7 | 144 | 1/1 |  | 1 | - | ok |  | Put the nut nearer the robot in its matching hex pocket. |
| pocket_30_lying_pos | pocket | nut:lying | M30 vs M24 nut | pos | eval | 45 | OK | 96.8 | 138 | 1/1 |  | 1 | - | ok |  | Seat the nut nearer the tray in the hex pocket that matches its size. |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | eval | 10 | OK | 99.8 | 140 | 1/1 |  | 2 | - | ok |  | Put the M30 nut in its matching hex pocket. |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | eval | 11 | OK | 99.3 | 164 | 1/1 |  | 2 | - | ok |  | Seat the M30 nut in the hex pocket that matches its size. |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | public | 12 | OK | 103.6 | 138 | 1/1 |  | 1 | - | ok |  | Place the M30 nut in its hex pocket. |
| pocket_30_on_edge_bare | pocket | nut:on_edge | M30 nut | bare | eval | 56 | OK | 79.4 | 308 | 1/1 |  | 2 | - | ok |  | Put the nut in its matching hex pocket. |
| pocket_30_on_edge_bare | pocket | nut:on_edge | M30 nut | bare | eval | 57 | OK | 79.5 | 341 | 1/1 |  | 10 | - | ok |  | Place the nut in its hex pocket. |
| pocket_30_on_edge_size | pocket | nut:on_edge | M30 nut | size | eval | 44 | OK | 83.6 | 414 | 1/1 |  | 2 | - | ok |  | Put the M30 nut in its matching hex pocket. |
| pocket_30_on_edge_size | pocket | nut:on_edge | M30 nut | size | eval | 45 | OK | 93.0 | 340 | 1/1 |  | 2 | - | ok |  | Seat the M30 nut in the hex pocket that matches its size. |
| pocket_36_lying_rule_larger | pocket | nut:lying | M36 vs M30 nut | rule | eval | 22 | OK | 97.0 | 146 | 1/1 |  | 1 | - | ok |  | Seat the larger nut in the hex pocket that matches its size. |
| pocket_36_lying_rule_larger | pocket | nut:lying | M36 vs M30 nut | rule | eval | 23 | OK | 100.6 | 164 | 1/1 |  | 2 | - | ok |  | Put the larger of the two nuts in its matching hex pocket. |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | eval | 74 | OK | 104.2 | 142 | 1/1 |  | 2 | - | ok |  | Place the M36 nut in its hex pocket. |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | eval | 75 | OK | 102.3 | 169 | 1/1 |  | 2 | - | ok |  | Put the M36 nut in its matching hex pocket. |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | public | 76 | OK | 104.3 | 142 | 1/1 |  | 2 | - | ok |  | Seat the M36 nut in the hex pocket that matches its size. |
| pocket_36_on_edge_size | pocket | nut:on_edge | M36 nut | size | eval | 64 | OK | 80.6 | 315 | 1/1 |  | 5 | - | ok |  | Put the M36 nut in its matching hex pocket. |
| pocket_36_on_edge_size | pocket | nut:on_edge | M36 nut | size | eval | 65 | OK | 80.6 | 419 | 1/1 |  | 11 | - | ok |  | Place the M36 nut in its hex pocket. |
| ring_24_standing_bare | ring | bolt:standing+washer:lying | M24 | bare | eval | 30 | OK | 104.0 | 141 | 1/1 |  | 27 | - | ok |  | Put the washer on the bolt standing on its head. |
| ring_24_standing_bare | ring | bolt:standing+washer:lying | M24 | bare | eval | 31 | OK | 101.3 | 137 | 1/1 |  | 38 | - | ok |  | Put the washer on the bolt standing on its head. |
| ring_24_standing_decoy_standing | ring | bolt:standing+washer:lying | M24 vs M30 (both standing) | size | eval | 66 | OK | 106.3 | 137 | 1/1 |  | 32 | - | ok |  | Put the washer onto the M24 bolt standing on its head. |
| ring_24_standing_decoy_standing | ring | bolt:standing+washer:lying | M24 vs M30 (both standing) | size | eval | 67 | OK | 105.6 | 144 | 1/1 |  | 27 | - | ok |  | Place the washer around the standing M24 bolt. |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | eval | 26 | OK | 100.0 | 138 | 1/1 |  | 27 | - | ok |  | Slide the washer over the standing M24 bolt so it rests on the head. |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | eval | 27 | OK | 99.2 | 144 | 1/1 |  | 31 | - | ok |  | Put the washer onto the M24 bolt standing on its head. |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | public | 28 | OK | 96.2 | 137 | 1/1 |  | 27 | - | ok |  | Slide the washer over the standing M24 bolt so it rests on the head. |
| ring_30_standing_bare | ring | bolt:standing+washer:lying | M30 | bare | eval | 10 | OK | 85.6 | 137 | 1/1 |  | 32 | - | ok |  | Put the washer on the bolt standing on its head. |
| ring_30_standing_bare | ring | bolt:standing+washer:lying | M30 | bare | eval | 11 | OK | 84.2 | 139 | 1/1 |  | 34 | - | ok |  | Place the washer around the standing bolt. |
| ring_30_standing_nut_decoy | ring | bolt:standing+washer:lying | M30 + M30 nut | size | eval | 0 | OK | 106.0 | 140 | 1/1 |  | 27 | - | ok |  | Put the washer onto the M30 bolt standing on its head. |
| ring_30_standing_nut_decoy | ring | bolt:standing+washer:lying | M30 + M30 nut | size | eval | 1 | OK | 93.8 | 145 | 1/1 |  | 27 | - | ok |  | Place the washer around the standing M30 bolt. |
| ring_30_standing_rule_larger | ring | bolt:standing+washer:lying | M30 vs M24 | rule | eval | 76 | OK | 85.9 | 139 | 1/1 |  | 27 | - | ok |  | Place the washer around the larger bolt. |
| ring_30_standing_rule_larger | ring | bolt:standing+washer:lying | M30 vs M24 | rule | eval | 77 | OK | 88.7 | 146 | 1/1 |  | 27 | - | ok |  | Place the washer around the larger bolt. |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | eval | 46 | OK | 83.9 | 138 | 1/1 |  | 27 | - | ok |  | Slide the washer over the standing M30 bolt so it rests on the head. |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | eval | 47 | OK | 82.2 | 145 | 1/1 |  | 32 | - | ok |  | Put the washer onto the M30 bolt standing on its head. |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | public | 48 | OK | 84.2 | 138 | 1/1 |  | 27 | - | ok |  | Place the washer around the standing M30 bolt. |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | eval | 44 | OK | 78.5 | 635 | 2/2 |  | 62 | - | ok |  | Place the washer flat over the M24 hole, then insert the M24 bolt through the washer into the hole. |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | eval | 45 | OK | 78.2 | 608 | 2/2 |  | 60 | - | ok |  | Centre the washer over the M24 hole, then insert the M24 bolt through it. |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | public | 46 | OK | 84.9 | 553 | 2/2 |  | 42 | - | ok |  | Put the washer over the hole that matches the M24 bolt and insert the bolt through it. |
| stack_24_lying_rule_smaller | stack | bolt:lying+washer:lying | M24 vs M30 | rule | eval | 72 | - | 1.0 | 479 | 0/2 |  | 60 | - | wrong part | g0: bolt in wrong seat bore_m30 [0/2 met] | Centre the washer over the hole that matches the smaller bolt, then insert the smaller bolt through it. |
| stack_24_lying_rule_smaller | stack | bolt:lying+washer:lying | M24 vs M30 | rule | eval | 73 | - | 1.1 | 504 | 0/2 |  | 96 | - | wrong part | g0: bolt in wrong seat bore_m30 [0/2 met] | Centre the washer over the hole that matches the smaller bolt, then insert the smaller bolt through it. |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | eval | 54 | OK | 75.1 | 333 | 2/2 |  | 62 | - | ok |  | Centre the washer over the M24 hole, then insert the M24 bolt through it. |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | eval | 55 | OK | 80.1 | 341 | 2/2 |  | 62 | - | ok |  | Put the washer over the hole that matches the M24 bolt and insert the bolt through it. |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | public | 56 | OK | 81.8 | 351 | 2/2 |  | 62 | - | ok |  | Place the washer flat over the M24 hole, then insert the M24 bolt through the washer into the hole. |
| stack_24_lying_unordered | stack | bolt:lying+washer:lying | M24 vs M16 | size | eval | 14 | OK | 90.6 | 326 | 2/2 |  | 47 | - | ok |  | Insert the M24 bolt into its hole through the washer, with the washer lying flat under its head. |
| stack_24_lying_unordered | stack | bolt:lying+washer:lying | M24 vs M16 | size | eval | 15 | OK | 81.2 | 339 | 2/2 |  | 62 | - | ok |  | Insert the M24 bolt into its hole through the washer, with the washer lying flat under its head. |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | eval | 52 | OK | 83.6 | 604 | 2/2 |  | 57 | - | ok |  | Centre the washer over the M24 hole, then insert the M24 bolt through it. |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | eval | 53 | OK | 74.7 | 609 | 2/2 |  | 64 | - | ok |  | Centre the washer over the M24 hole, then insert the M24 bolt through it. |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | public | 54 | OK | 75.4 | 608 | 2/2 |  | 40 | - | ok |  | Centre the washer over the M24 hole, then insert the M24 bolt through it. |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | eval | 42 | OK | 79.7 | 598 | 2/2 |  | 66 | - | ok |  | Place the washer flat over the M30 hole, then insert the M30 bolt through the washer into the hole. |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | eval | 43 | OK | 82.5 | 619 | 2/2 |  | 60 | - | ok |  | Place the washer flat over the M30 hole, then insert the M30 bolt through the washer into the hole. |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | public | 44 | OK | 78.8 | 607 | 2/2 |  | 72 | - | ok |  | Place the washer flat over the M30 hole, then insert the M30 bolt through the washer into the hole. |
| stack_30_lying_rule_larger | stack | bolt:lying+washer:lying | M30 vs M24 | rule | eval | 26 | OK | 87.4 | 332 | 2/2 |  | 67 | - | ok |  | Centre the washer over the hole that matches the larger bolt, then insert the larger bolt through it. |
| stack_30_lying_rule_larger | stack | bolt:lying+washer:lying | M30 vs M24 | rule | eval | 27 | OK | 83.8 | 338 | 2/2 |  | 77 | - | ok |  | Centre the washer over the hole that matches the larger bolt, then insert the larger bolt through it. |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | eval | 50 | OK | 85.4 | 352 | 2/2 |  | 66 | - | ok |  | Centre the washer over the M30 hole, then insert the M30 bolt through it. |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | eval | 51 | OK | 86.8 | 366 | 2/2 |  | 77 | - | ok |  | Put the washer over the hole that matches the M30 bolt and insert the bolt through it. |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | public | 52 | OK | 87.6 | 352 | 2/2 |  | 50 | - | ok |  | Centre the washer over the M30 hole, then insert the M30 bolt through it. |
| stack_30_standing_bare | stack | bolt:standing+washer:lying | M30 | bare | eval | 4 | OK | 73.3 | 931 | 2/2 |  | 56 | - | ok |  | Centre the washer over the hole that matches the bolt, then insert the bolt through it. |
| stack_30_standing_bare | stack | bolt:standing+washer:lying | M30 | bare | eval | 5 | OK | 81.6 | 737 | 2/2 |  | 60 | - | ok |  | Centre the washer over the hole that matches the bolt, then insert the bolt through it. |
| stack_30_standing_size | stack | bolt:standing+washer:lying | M30 vs M16 | size | eval | 0 | OK | 81.0 | 629 | 2/2 |  | 90 | - | ok |  | Place the washer flat over the M30 hole, then insert the M30 bolt through the washer into the hole. |
| stack_30_standing_size | stack | bolt:standing+washer:lying | M30 vs M16 | size | eval | 1 | OK | 80.5 | 618 | 2/2 |  | 68 | - | ok |  | Centre the washer over the M30 hole, then insert the M30 bolt through it. |
| stand_16_leaning_rule_smaller | stand | bolt:leaning | M16 vs M30 | rule | eval | 40 | OK | 85.9 | 486 | 1/1 |  | 59 | - | ok |  | Set the smaller bolt upright on its head inside the tray. |
| stand_16_leaning_rule_smaller | stand | bolt:leaning | M16 vs M30 | rule | eval | 41 | OK | 90.4 | 413 | 1/1 |  | 107 | - | ok |  | Set the smaller bolt upright on its head inside the tray. |
| stand_16_leaning_rule_smaller | stand | bolt:leaning | M16 vs M30 | rule | eval | 42 | OK | 86.0 | 560 | 1/1 |  | 131 | - | ok |  | Place the smaller of the two bolts in the tray, standing on its head. |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | eval | 24 | OK | 88.6 | 467 | 1/1 |  | 86 | - | ok |  | Set the M16 bolt upright on its head inside the tray. |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | eval | 25 | OK | 90.4 | 414 | 1/1 |  | 78 | - | ok |  | Stand the M16 bolt on its head in the tray. |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | public | 26 | OK | 87.6 | 502 | 1/1 |  | 110 | - | ok |  | Set the M16 bolt upright on its head inside the tray. |
| stand_16_lying_rule_shorter | stand | bolt:lying | M16 vs M24 | rule | eval | 22 | OK | 96.4 | 273 | 1/1 |  | 52 | - | ok |  | Stand the shorter bolt on its head in the tray. |
| stand_16_lying_rule_shorter | stand | bolt:lying | M16 vs M24 | rule | eval | 23 | OK | 92.8 | 350 | 1/1 |  | 35 | - | ok |  | Place the shorter of the two bolts in the tray, standing on its head. |
| stand_16_lying_rule_shorter | stand | bolt:lying | M16 vs M24 | rule | eval | 24 | OK | 96.4 | 273 | 1/1 |  | 50 | - | ok |  | Set the shorter bolt upright on its head inside the tray. |
| stand_16_lying_rule_smaller | stand | bolt:lying | M16 vs M30 | rule | eval | 10 | OK | 96.6 | 268 | 1/1 |  | 50 | - | ok |  | Place the smaller of the two bolts in the tray, standing on its head. |
| stand_16_lying_rule_smaller | stand | bolt:lying | M16 vs M30 | rule | eval | 11 | OK | 96.8 | 265 | 1/1 |  | 100 | - | ok |  | Stand the smaller bolt on its head in the tray. |
| stand_16_lying_rule_smaller | stand | bolt:lying | M16 vs M30 | rule | eval | 12 | OK | 86.6 | 337 | 1/1 |  | 53 | - | ok |  | Set the smaller bolt upright on its head inside the tray. |
| stand_16_lying_size | stand | bolt:lying | M16 | size | eval | 76 | OK | 96.5 | 270 | 1/1 |  | 48 | - | ok |  | Stand the M16 bolt on its head in the tray. |
| stand_16_lying_size | stand | bolt:lying | M16 | size | eval | 77 | OK | 95.0 | 299 | 1/1 |  | 37 | - | ok |  | Stand the M16 bolt on its head in the tray. |
| stand_16_lying_size | stand | bolt:lying | M16 | size | public | 78 | OK | 89.7 | 334 | 1/1 |  | 52 | - | ok |  | Stand the M16 bolt on its head in the tray. |
| stand_16_standing_bare | stand | bolt:standing | M16 | bare | eval | 72 | OK | 105.3 | 147 | 1/1 |  | 31 | - | ok |  | Set the bolt upright on its head inside the tray. |
| stand_16_standing_bare | stand | bolt:standing | M16 | bare | eval | 73 | OK | 105.3 | 147 | 1/1 |  | 33 | - | ok |  | Set the bolt upright on its head inside the tray. |
| stand_16_standing_pos_robot | stand | bolt:standing | M16 vs M30 | pos | eval | 2 | OK | 105.6 | 144 | 1/1 |  | 32 | - | ok |  | Stand the bolt nearer the robot on its head in the tray. |
| stand_16_standing_pos_robot | stand | bolt:standing | M16 vs M30 | pos | eval | 3 | OK | 105.6 | 144 | 1/1 |  | 24 | - | ok |  | Set the bolt nearer the robot upright on its head inside the tray. |
| stand_16_standing_pos_robot | stand | bolt:standing | M16 vs M30 | pos | eval | 4 | OK | 105.2 | 148 | 1/1 |  | 23 | - | ok |  | Stand the bolt nearer the robot on its head in the tray. |
| stand_16_standing_pos_tray | stand | bolt:standing | M16 vs M24 | pos | eval | 44 | OK | 105.4 | 146 | 1/1 |  | 32 | - | ok |  | Place the bolt nearer the tray in the tray, standing on its head. |
| stand_16_standing_pos_tray | stand | bolt:standing | M16 vs M24 | pos | eval | 45 | OK | 105.5 | 145 | 1/1 |  | 33 | - | ok |  | Stand the bolt nearer the tray on its head in the tray. |
| stand_16_standing_pos_tray | stand | bolt:standing | M16 vs M24 | pos | eval | 46 | OK | 104.9 | 151 | 1/1 |  | 31 | - | ok |  | Set the bolt nearer the tray upright on its head inside the tray. |
| stand_16_standing_rule_smaller | stand | bolt:standing | M16 vs M24 | rule | eval | 46 | OK | 104.9 | 151 | 1/1 |  | 31 | - | ok |  | Set the smaller bolt upright on its head inside the tray. |
| stand_16_standing_rule_smaller | stand | bolt:standing | M16 vs M24 | rule | eval | 47 | OK | 103.7 | 164 | 1/1 |  | 31 | - | ok |  | Place the smaller of the two bolts in the tray, standing on its head. |
| stand_16_standing_rule_smaller | stand | bolt:standing | M16 vs M24 | rule | eval | 48 | OK | 105.5 | 145 | 1/1 |  | 32 | - | ok |  | Stand the smaller bolt on its head in the tray. |
| stand_16_standing_size | stand | bolt:standing | M16 | size | eval | 12 | OK | 105.3 | 147 | 1/1 |  | 29 | - | ok |  | Set the M16 bolt upright on its head inside the tray. |
| stand_16_standing_size | stand | bolt:standing | M16 | size | eval | 13 | OK | 104.1 | 160 | 1/1 |  | 22 | - | ok |  | Place the M16 bolt in the tray, standing on its head. |
| stand_24_leaning_pos_robot | stand | bolt:leaning | M24 vs M30 | pos | eval | 32 | OK | 91.0 | 395 | 1/1 |  | 87 | - | ok |  | Stand the bolt nearer the robot on its head in the tray. |
| stand_24_leaning_pos_robot | stand | bolt:leaning | M24 vs M30 | pos | eval | 33 | OK | 90.4 | 412 | 1/1 |  | 81 | - | ok |  | Place the bolt nearer the robot in the tray, standing on its head. |
| stand_24_leaning_pos_robot | stand | bolt:leaning | M24 vs M30 | pos | eval | 34 | OK | 88.5 | 472 | 1/1 |  | 59 | - | ok |  | Set the bolt nearer the robot upright on its head inside the tray. |
| stand_24_leaning_rule_larger | stand | bolt:leaning | M24 vs M16 | rule | eval | 38 | OK | 89.1 | 452 | 1/1 |  | 72 | - | ok |  | Set the larger bolt upright on its head inside the tray. |
| stand_24_leaning_rule_larger | stand | bolt:leaning | M24 vs M16 | rule | eval | 39 | - | 1.4 | 750 | 0/1 |  | 45 | - | dropped / not delivered | d 132.6 mm, pose_ok False, released True, at_rest True, doneness 0.334: picked and moved, left away from the seat | Stand the larger bolt on its head in the tray. |
| stand_24_leaning_rule_larger | stand | bolt:leaning | M24 vs M16 | rule | eval | 40 | OK | 88.2 | 479 | 1/1 |  | 71 | - | ok |  | Set the larger bolt upright on its head inside the tray. |
| stand_24_leaning_rule_shorter | stand | bolt:leaning | M24 vs M30 | rule | eval | 14 | OK | 86.9 | 527 | 1/1 |  | 76 | - | ok |  | Stand the shorter bolt on its head in the tray. |
| stand_24_leaning_rule_shorter | stand | bolt:leaning | M24 vs M30 | rule | eval | 15 | OK | 90.2 | 419 | 1/1 |  | 87 | - | ok |  | Stand the shorter bolt on its head in the tray. |
| stand_24_leaning_rule_shorter | stand | bolt:leaning | M24 vs M30 | rule | eval | 16 | OK | 74.2 | 498 | 1/1 |  | 84 | - | ok |  | Place the shorter of the two bolts in the tray, standing on its head. |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | eval | 0 | OK | 89.3 | 445 | 1/1 |  | 80 | - | ok |  | Place the M24 bolt in the tray, standing on its head. |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | eval | 1 | - | 0.0 | 417 | 0/1 |  | 163! | - | wrong part | decoy decoy in tray | Stand the M24 bolt on its head in the tray. |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | public | 2 | OK | 88.6 | 469 | 1/1 |  | 53 | - | ok |  | Stand the M24 bolt on its head in the tray. |
| stand_24_lying_pos | stand | bolt:lying | M24 vs M16 | pos | eval | 74 | OK | 96.0 | 280 | 1/1 |  | 45 | - | ok |  | Set the bolt nearer the tray upright on its head inside the tray. |
| stand_24_lying_pos | stand | bolt:lying | M24 vs M16 | pos | eval | 75 | OK | 83.5 | 330 | 1/1 |  | 52 | - | ok |  | Place the bolt nearer the robot in the tray, standing on its head. |
| stand_24_lying_pos | stand | bolt:lying | M24 vs M16 | pos | eval | 76 | OK | 96.6 | 268 | 1/1 |  | 50 | - | ok |  | Stand the bolt nearer the tray on its head in the tray. |
| stand_24_lying_size | stand | bolt:lying | M24 | size | eval | 46 | OK | 95.7 | 285 | 1/1 |  | 45 | - | ok |  | Set the M24 bolt upright on its head inside the tray. |
| stand_24_lying_size | stand | bolt:lying | M24 | size | eval | 47 | OK | 91.9 | 373 | 1/1 |  | 36 | - | ok |  | Place the M24 bolt in the tray, standing on its head. |
| stand_24_lying_size | stand | bolt:lying | M24 | size | public | 48 | OK | 96.1 | 278 | 1/1 |  | 51 | - | ok |  | Stand the M24 bolt on its head in the tray. |
| stand_24_standing_rule_larger | stand | bolt:standing | M24 vs M16 | rule | eval | 62 | OK | 105.7 | 143 | 1/1 |  | 29 | - | ok |  | Stand the larger bolt on its head in the tray. |
| stand_24_standing_rule_larger | stand | bolt:standing | M24 vs M16 | rule | eval | 63 | OK | 104.0 | 161 | 1/1 |  | 21 | - | ok |  | Set the larger bolt upright on its head inside the tray. |
| stand_24_standing_rule_larger | stand | bolt:standing | M24 vs M16 | rule | eval | 64 | OK | 105.4 | 146 | 1/1 |  | 29 | - | ok |  | Place the larger of the two bolts in the tray, standing on its head. |
| stand_24_standing_rule_shorter | stand | bolt:standing | M24 vs M30 | rule | eval | 16 | OK | 105.3 | 147 | 1/1 |  | 20 | - | ok |  | Place the shorter of the two bolts in the tray, standing on its head. |
| stand_24_standing_rule_shorter | stand | bolt:standing | M24 vs M30 | rule | eval | 17 | OK | 103.3 | 169 | 1/1 |  | 24 | - | ok |  | Set the shorter bolt upright on its head inside the tray. |
| stand_24_standing_rule_shorter | stand | bolt:standing | M24 vs M30 | rule | eval | 18 | OK | 105.6 | 144 | 1/1 |  | 19 | - | ok |  | Place the shorter of the two bolts in the tray, standing on its head. |
| stand_24_standing_size | stand | bolt:standing | M24 | size | eval | 10 | OK | 105.5 | 145 | 1/1 |  | 24 | - | ok |  | Place the M24 bolt in the tray, standing on its head. |
| stand_24_standing_size | stand | bolt:standing | M24 | size | eval | 11 | OK | 103.4 | 168 | 1/1 |  | 21 | - | ok |  | Stand the M24 bolt on its head in the tray. |
| stand_24_standing_size | stand | bolt:standing | M24 | size | public | 12 | OK | 105.6 | 144 | 1/1 |  | 25 | - | ok |  | Set the M24 bolt upright on its head inside the tray. |
| stand_30_leaning_pos_tray | stand | bolt:leaning | M30 vs M24 | pos | eval | 40 | OK | 85.4 | 583 | 1/1 |  | 32 | - | ok |  | Set the bolt nearer the tray upright on its head inside the tray. |
| stand_30_leaning_pos_tray | stand | bolt:leaning | M30 vs M24 | pos | eval | 41 | OK | 90.4 | 413 | 1/1 |  | 111 | - | ok |  | Set the bolt nearer the tray upright on its head inside the tray. |
| stand_30_leaning_pos_tray | stand | bolt:leaning | M30 vs M24 | pos | eval | 42 | - | 0.0 | 742 | 0/1 |  | 292! | - | grasp missed | goal 0: grasp missed (posefit stage bolt_m30x100_1_stand_grasp failed) | Place the bolt nearer the tray in the tray, standing on its head. |
| stand_30_leaning_rule_longer | stand | bolt:leaning | M30 vs M24 | rule | eval | 28 | OK | 90.4 | 412 | 1/1 |  | 112 | - | ok |  | Set the longer bolt upright on its head inside the tray. |
| stand_30_leaning_rule_longer | stand | bolt:leaning | M30 vs M24 | rule | eval | 29 | OK | 88.5 | 470 | 1/1 |  | 30 | - | ok |  | Stand the longer bolt on its head in the tray. |
| stand_30_leaning_rule_longer | stand | bolt:leaning | M30 vs M24 | rule | eval | 30 | OK | 91.0 | 397 | 1/1 |  | 31 | - | ok |  | Place the longer of the two bolts in the tray, standing on its head. |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | eval | 6 | OK | 88.5 | 471 | 1/1 |  | 31 | - | ok |  | Set the M30 bolt upright on its head inside the tray. |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | eval | 7 | OK | 88.2 | 481 | 1/1 |  | 36 | - | ok |  | Place the M30 bolt in the tray, standing on its head. |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | public | 8 | OK | 86.9 | 477 | 1/1 |  | 34 | - | ok |  | Place the M30 bolt in the tray, standing on its head. |
| stand_30_lying_bare | stand | bolt:lying | M30 | bare | eval | 14 | OK | 93.8 | 327 | 1/1 |  | 30 | - | ok |  | Stand the bolt on its head in the tray. |
| stand_30_lying_bare | stand | bolt:lying | M30 | bare | eval | 15 | OK | 95.7 | 285 | 1/1 |  | 34 | - | ok |  | Stand the bolt on its head in the tray. |
| stand_30_lying_pos_robot | stand | bolt:lying | M30 vs M16 | pos | eval | 0 | OK | 101.1 | 197 | 1/1 |  | 23 | - | ok |  | Place the bolt nearer the robot in the tray, standing on its head. |
| stand_30_lying_pos_robot | stand | bolt:lying | M30 vs M16 | pos | eval | 1 | OK | 101.1 | 196 | 1/1 |  | 27 | - | ok |  | Stand the bolt nearer the robot on its head in the tray. |
| stand_30_lying_pos_robot | stand | bolt:lying | M30 vs M16 | pos | eval | 2 | OK | 102.1 | 184 | 1/1 |  | 31 | - | ok |  | Stand the bolt nearer the robot on its head in the tray. |
| stand_30_lying_rule_larger | stand | bolt:lying | M30 vs M16 | rule | eval | 72 | OK | 95.4 | 291 | 1/1 |  | 26 | - | ok |  | Set the larger bolt upright on its head inside the tray. |
| stand_30_lying_rule_larger | stand | bolt:lying | M30 vs M16 | rule | eval | 73 | OK | 99.3 | 222 | 1/1 |  | 27 | - | ok |  | Set the larger bolt upright on its head inside the tray. |
| stand_30_lying_rule_larger | stand | bolt:lying | M30 vs M16 | rule | eval | 74 | OK | 96.4 | 273 | 1/1 |  | 31 | - | ok |  | Set the larger bolt upright on its head inside the tray. |
| stand_30_lying_rule_longer | stand | bolt:lying | M30 vs M24 | rule | eval | 20 | OK | 100.9 | 199 | 1/1 |  | 26 | - | ok |  | Place the longer of the two bolts in the tray, standing on its head. |
| stand_30_lying_rule_longer | stand | bolt:lying | M30 vs M24 | rule | eval | 21 | OK | 100.6 | 204 | 1/1 |  | 26 | - | ok |  | Set the longer bolt upright on its head inside the tray. |
| stand_30_lying_rule_longer | stand | bolt:lying | M30 vs M24 | rule | eval | 22 | OK | 101.1 | 197 | 1/1 |  | 29 | - | ok |  | Stand the longer bolt on its head in the tray. |
| stand_30_lying_size | stand | bolt:lying | M30 | size | eval | 42 | OK | 97.0 | 262 | 1/1 |  | 27 | - | ok |  | Place the M30 bolt in the tray, standing on its head. |
| stand_30_lying_size | stand | bolt:lying | M30 | size | eval | 43 | OK | 100.2 | 209 | 1/1 |  | 26 | - | ok |  | Place the M30 bolt in the tray, standing on its head. |
| stand_30_lying_size | stand | bolt:lying | M30 | size | public | 44 | OK | 100.0 | 212 | 1/1 |  | 35 | - | ok |  | Place the M30 bolt in the tray, standing on its head. |
| stand_30_standing_rule_longer | stand | bolt:standing | M30 vs M16 | rule | eval | 26 | OK | 105.4 | 146 | 1/1 |  | 22 | - | ok |  | Set the longer bolt upright on its head inside the tray. |
| stand_30_standing_rule_longer | stand | bolt:standing | M30 vs M16 | rule | eval | 27 | OK | 90.0 | 395 | 1/1 |  | 36 | - | ok |  | Place the longer of the two bolts in the tray, standing on its head. |
| stand_30_standing_rule_longer | stand | bolt:standing | M30 vs M16 | rule | eval | 28 | OK | 105.7 | 143 | 1/1 |  | 12 | - | ok |  | Set the longer bolt upright on its head inside the tray. |
| stand_30_standing_size | stand | bolt:standing | M30 | size | eval | 62 | OK | 105.9 | 141 | 1/1 |  | 22 | - | ok |  | Stand the M30 bolt on its head in the tray. |
| stand_30_standing_size | stand | bolt:standing | M30 | size | eval | 63 | OK | 104.2 | 159 | 1/1 |  | 15 | - | ok |  | Set the M30 bolt upright on its head inside the tray. |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | eval | 50 | OK | 94.6 | 309 | 1/1 |  | 30 | - | ok |  | Pick up the bolt and place it in the tray. |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | eval | 51 | OK | 93.5 | 332 | 1/1 |  | 28 | - | ok |  | Carry the bolt over to the tray. |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | public | 52 | OK | 93.6 | 330 | 1/1 |  | 31 | - | ok |  | Pick up the bolt and place it in the tray. |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | eval | 28 | OK | 104.3 | 157 | 1/1 |  | 26 | - | ok |  | Carry the bolt over to the tray. |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | eval | 29 | OK | 105.7 | 143 | 1/1 |  | 53 | - | ok |  | Pick up the bolt and place it in the tray. |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | public | 30 | OK | 105.5 | 145 | 1/1 |  | 37 | - | ok |  | Drop the bolt into the tray. |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | eval | 66 | OK | 106.8 | 132 | 1/1 |  | 45 | - | ok |  | Drop the bolt into the tray. |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | eval | 67 | OK | 106.0 | 140 | 1/1 |  | 19 | - | ok |  | Pick up the bolt and place it in the tray. |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | public | 68 | OK | 107.0 | 131 | 1/1 |  | 29 | - | ok |  | Carry the bolt over to the tray. |
| p1_washer_lying | tray | washer:lying | M33 | bare | eval | 50 | OK | 106.1 | 139 | 1/1 |  | 34 | - | ok |  | Pick up the washer and place it in the tray. |
| p1_washer_lying | tray | washer:lying | M33 | bare | eval | 51 | OK | 105.8 | 142 | 1/1 |  | 34 | - | ok |  | Set the washer down in the tray. |
| p1_washer_lying | tray | washer:lying | M33 | bare | public | 52 | OK | 106.1 | 139 | 1/1 |  | 34 | - | ok |  | Pick up the washer and place it in the tray. |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | eval | 52 | OK | 93.8 | 325 | 1/1 |  | 57 | - | ok |  | Put the M16 bolt in the tray. |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | eval | 53 | OK | 93.9 | 323 | 1/1 |  | 66 | - | ok |  | Put the M16 bolt in the tray. |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | public | 54 | OK | 93.9 | 324 | 1/1 |  | 64 | - | ok |  | Put the M16 bolt in the tray. |
| tray_b16_lying_rule_shorter | tray | bolt:lying | M16 vs M24 | rule | eval | 38 | OK | 105.7 | 143 | 1/1 |  | 34 | - | ok |  | Set the shorter bolt down in the tray. |
| tray_b16_lying_rule_shorter | tray | bolt:lying | M16 vs M24 | rule | eval | 39 | OK | 104.0 | 161 | 1/1 |  | 32 | - | ok |  | Put the shorter bolt in the tray. |
| tray_b16_lying_size | tray | bolt:lying | M16 | size | eval | 70 | OK | 106.1 | 139 | 1/1 |  | 40 | - | ok |  | Set the M16 bolt down in the tray. |
| tray_b16_lying_size | tray | bolt:lying | M16 | size | eval | 71 | OK | 104.0 | 161 | 1/1 |  | 30 | - | ok |  | Put the M16 bolt in the tray. |
| tray_b16_standing_size | tray | bolt:standing | M16 | size | eval | 4 | OK | 106.2 | 138 | 1/1 |  | 20 | - | ok |  | Put the M16 bolt in the tray. |
| tray_b16_standing_size | tray | bolt:standing | M16 | size | eval | 5 | OK | 104.6 | 154 | 1/1 |  | 20 | - | ok |  | Put the M16 bolt in the tray. |
| tray_b24_leaning_size | tray | bolt:leaning | M24 | size | eval | 12 | OK | 93.8 | 325 | 1/1 |  | 67 | - | ok |  | Set the M24 bolt down in the tray. |
| tray_b24_leaning_size | tray | bolt:leaning | M24 | size | eval | 13 | OK | 93.0 | 345 | 1/1 |  | 140 | - | ok |  | Pick up the M24 bolt and place it in the tray. |
| tray_b24_lying_size | tray | bolt:lying | M24 | size | eval | 4 | OK | 105.9 | 141 | 1/1 |  | 30 | - | ok |  | Put the M24 bolt in the tray. |
| tray_b24_lying_size | tray | bolt:lying | M24 | size | eval | 5 | OK | 104.1 | 160 | 1/1 |  | 28 | - | ok |  | Put the M24 bolt in the tray. |
| tray_b24_standing_size | tray | bolt:standing | M24 | size | eval | 50 | OK | 106.7 | 133 | 1/1 |  | 21 | - | ok |  | Put the M24 bolt in the tray. |
| tray_b24_standing_size | tray | bolt:standing | M24 | size | eval | 51 | OK | 104.5 | 155 | 1/1 |  | 22 | - | ok |  | Set the M24 bolt down in the tray. |
| tray_b30_leaning_size | tray | bolt:leaning | M30 | size | eval | 42 | OK | 92.2 | 363 | 1/1 |  | 47 | - | ok |  | Pick up the M30 bolt and place it in the tray. |
| tray_b30_leaning_size | tray | bolt:leaning | M30 | size | eval | 43 | - | 0.0 | 588 | 0/1 |  | 69 | - | grasp missed | part barely moved (doneness 0.0, d 318.1 mm, Fmax 68.9 N): planned, picked nothing, held | Pick up the M30 bolt and place it in the tray. |
| tray_b30_lying_rule_larger | tray | bolt:lying | M30 vs M16 | rule | eval | 38 | OK | 105.5 | 145 | 1/1 |  | 35 | - | ok |  | Set the larger bolt down in the tray. |
| tray_b30_lying_rule_larger | tray | bolt:lying | M30 vs M16 | rule | eval | 39 | OK | 103.8 | 163 | 1/1 |  | 28 | - | ok |  | Put the larger bolt in the tray. |
| tray_b30_lying_size | tray | bolt:lying | M30 | size | eval | 16 | OK | 105.7 | 143 | 1/1 |  | 26 | - | ok |  | Pick up the M30 bolt and place it in the tray. |
| tray_b30_lying_size | tray | bolt:lying | M30 | size | eval | 17 | OK | 103.5 | 167 | 1/1 |  | 28 | - | ok |  | Set the M30 bolt down in the tray. |
| tray_b30_standing_size | tray | bolt:standing | M30 | size | eval | 70 | OK | 107.1 | 130 | 1/1 |  | 24 | - | ok |  | Set the M30 bolt down in the tray. |
| tray_b30_standing_size | tray | bolt:standing | M30 | size | eval | 71 | OK | 95.2 | 295 | 1/1 |  | 29 | - | ok |  | Put the M30 bolt in the tray. |
| tray_n24_lying_size | tray | nut:lying | M24 nut | size | eval | 78 | OK | 105.5 | 145 | 1/1 |  | 43 | - | ok |  | Put the M24 nut in the tray. |
| tray_n24_lying_size | tray | nut:lying | M24 nut | size | eval | 79 | OK | 103.0 | 172 | 1/1 |  | 38 | - | ok |  | Set the M24 nut down in the tray. |
| tray_n24_on_edge_size | tray | nut:on_edge | M24 nut | size | eval | 26 | OK | 93.3 | 337 | 1/1 |  | 60 | - | ok |  | Set the M24 nut down in the tray. |
| tray_n24_on_edge_size | tray | nut:on_edge | M24 nut | size | eval | 27 | OK | 93.5 | 333 | 1/1 |  | 45 | - | ok |  | Pick up the M24 nut and place it in the tray. |
| tray_n30_lying_size | tray | nut:lying | M30 nut | size | eval | 58 | OK | 105.1 | 149 | 1/1 |  | 46 | - | ok |  | Set the M30 nut down in the tray. |
| tray_n30_lying_size | tray | nut:lying | M30 nut | size | eval | 59 | OK | 102.9 | 173 | 1/1 |  | 40 | - | ok |  | Put the M30 nut in the tray. |
| tray_n30_on_edge_size | tray | nut:on_edge | M30 nut | size | eval | 12 | OK | 93.2 | 339 | 1/1 |  | 43 | - | ok |  | Set the M30 nut down in the tray. |
| tray_n30_on_edge_size | tray | nut:on_edge | M30 nut | size | eval | 13 | OK | 94.3 | 314 | 1/1 |  | 32 | - | ok |  | Pick up the M30 nut and place it in the tray. |
| tray_n36_lying_size | tray | nut:lying | M36 nut | size | eval | 26 | OK | 104.7 | 153 | 1/1 |  | 38 | - | ok |  | Set the M36 nut down in the tray. |
| tray_n36_lying_size | tray | nut:lying | M36 nut | size | eval | 27 | OK | 103.5 | 167 | 1/1 |  | 28 | - | ok |  | Pick up the M36 nut and place it in the tray. |
| tray_n36_on_edge_size | tray | nut:on_edge | M36 nut | size | eval | 48 | OK | 91.4 | 386 | 1/1 |  | 38 | - | ok |  | Put the M36 nut in the tray. |
| tray_n36_on_edge_size | tray | nut:on_edge | M36 nut | size | eval | 49 | OK | 91.4 | 386 | 1/1 |  | 278! | - | ok |  | Pick up the M36 nut and place it in the tray. |
| tray_w33_lying_rule | tray | washer:lying | M33 vs M20 washer | rule | eval | 46 | OK | 106.2 | 138 | 1/1 |  | 33 | - | ok |  | Set the M33 washer down in the tray. |
| tray_w33_lying_rule | tray | washer:lying | M33 vs M20 washer | rule | eval | 47 | OK | 104.8 | 152 | 1/1 |  | 30 | - | ok |  | Pick up the larger of the two washers and place it in the tray. |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | eval | 66 | OK | 96.5 | 270 | 2/2 |  | 37 | - | ok |  | Place the M24 bolt in the tray, then the M30 nut. |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | eval | 67 | OK | 94.8 | 304 | 2/2 |  | 33 | - | ok |  | Put the M24 bolt and the M30 nut in the tray. |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | public | 68 | OK | 96.5 | 270 | 2/2 |  | 40 | - | ok |  | Move the M30 nut and the M24 bolt to the tray. |
| tray2_b30_w33_standing | tray2 | bolt:standing+washer:lying | M30 bolt + M33 washer | bare | eval | 58 | - | 9.0 | 388 | 1/2 |  | 50 | - | dropped / not delivered | g1: d 109.7 mm, pose_ok False, released True, at_rest True, doneness 0.719: picked and moved, left away from the seat [1/2 met] | Put the bolt and the washer in the tray. |
| tray2_b30_w33_standing | tray2 | bolt:standing+washer:lying | M30 bolt + M33 washer | bare | eval | 59 | OK | 97.3 | 255 | 2/2 |  | 46 | - | ok |  | Place the washer in the tray, then the bolt. |
| tray2_n24_n36 | tray2 | nut_a:on_edge+nut_b:lying | M24 + M36 nut | size | eval | 48 | OK | 86.6 | 537 | 2/2 |  | 50 | - | ok |  | Put the M24 nut and the M36 nut in the tray. |
| tray2_n24_n36 | tray2 | nut_a:on_edge+nut_b:lying | M24 + M36 nut | size | eval | 49 | OK | 86.5 | 541 | 2/2 |  | 332! | - | ok |  | Put the M24 nut and the M36 nut in the tray. |
| washer_hole_16 | washer_hole | washer:lying | M33 over M16 hole | size | eval | 38 | OK | 98.5 | 150 | 1/1 |  | 55 | - | ok |  | Lay the washer flat on top of the hole for the M16 bolt. |
| washer_hole_16 | washer_hole | washer:lying | M33 over M16 hole | size | eval | 39 | OK | 96.8 | 149 | 1/1 |  | 64 | - | ok |  | Place the washer flat over the M16 hole. |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | eval | 72 | OK | 104.9 | 148 | 1/1 |  | 36 | - | ok |  | Lay the washer flat on top of the hole for the M24 bolt. |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | eval | 73 | OK | 105.7 | 143 | 1/1 |  | 53 | - | ok |  | Lay the washer flat on top of the hole for the M24 bolt. |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | public | 74 | OK | 101.1 | 144 | 1/1 |  | 41 | - | ok |  | Lay the washer flat on top of the hole for the M24 bolt. |
| washer_hole_30 | washer_hole | washer:lying | M33 over M30 hole | size | eval | 56 | OK | 80.9 | 157 | 1/1 |  | 88 | - | ok |  | Centre the washer over the M30 hole. |
| washer_hole_30 | washer_hole | washer:lying | M33 over M30 hole | size | eval | 57 | OK | 85.1 | 153 | 1/1 |  | 87 | - | ok |  | Lay the washer flat on top of the hole for the M30 bolt. |
| washer_hole_30_rule | washer_hole | washer:lying | M33 vs M20 washer | rule | eval | 78 | OK | 94.4 | 148 | 1/1 |  | 82 | - | ok |  | Place the larger washer flat over the M30 hole. |
| washer_hole_30_rule | washer_hole | washer:lying | M33 vs M20 washer | rule | eval | 79 | OK | 89.2 | 167 | 1/1 |  | 61 | - | ok |  | Place the larger washer flat over the M30 hole. |
