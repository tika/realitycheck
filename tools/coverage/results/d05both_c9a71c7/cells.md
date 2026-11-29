# Coverage matrix: per cell x profile (d05both keanucz/realitycheck-policy c9a71c7 (CPU, complete))

| cell | goal | start pose | size | wording | variant | prof | ok/n | mean score | steps | stops | Fmax N | route | failure categories |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolts2 | bolt16:leaning+bolt24:lying | M16 + M24 bolts | size | two bolts, no decoy | eval | 2/2 | 79.9 | 757/756 | 0 | 52 | - | - |
| bolts2_16_30_lying_lying | bolts2 | bolt16:lying+bolt30:lying | M16 + M30 bolts | size | two bolts, no decoy | eval | 1/2 | 36.9 | 1200/559 | 0 | 537! | - | s38: time out (g0: d 369.7 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| bolts2_16_30_lying_lying | bolts2 | bolt16:lying+bolt30:lying | M16 + M30 bolts | size | two bolts, no decoy | public | 0/1 | 0.8 | 1200 | 0 | 309! | - | s40: time out (g0: d 311.9 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| bolts2_24_30_standing_lying | bolts2 | bolt24:standing+bolt30:lying | M24 + M30 bolts | size | two bolts, no decoy | eval | 2/2 | 78.8 | 707/1069 | 0 | 27 | - | - |
| bore_16_leaning_size | bore | bolt:leaning | M16 | size | decoy bolt | eval | 2/2 | 88.5 | 341/476 | 0 | 67 | - | - |
| bore_16_lying_pos | bore | bolt:lying | M16 vs M24 | pos | 'nearer the tray/robot' | eval | 2/2 | 96.3 | 223/221 | 0 | 34 | - | - |
| bore_16_lying_rule_smaller | bore | bolt:lying | M16 vs M24 | rule | 'smaller' | eval | 2/2 | 94.3 | 223/240 | 0 | 33 | - | - |
| bore_16_lying_size | bore | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 89.3 | 224/217 | 0 | 47 | - | - |
| bore_16_lying_size | bore | bolt:lying | M16 | size | decoy bolt | public | 1/1 | 82.9 | 212 | 0 | 36 | - | - |
| bore_16_standing_size | bore | bolt:standing | M16 | size | decoy bolt | eval | 2/2 | 83.2 | 476/504 | 0 | 33 | - | - |
| bore_24_leaning_rule_shorter | bore | bolt:leaning | M24 vs M30 | rule | 'shorter' | eval | 2/2 | 84.0 | 518/518 | 0 | 28 | - | - |
| bore_24_leaning_size | bore | bolt:leaning | M24 | size | decoy bolt | eval | 2/2 | 86.6 | 471/540 | 0 | 28 | - | - |
| bore_24_lying_pos | bore | bolt:lying | M24 vs M30 | pos | 'nearer the tray/robot' | eval | 2/2 | 88.3 | 196/200 | 0 | 27 | - | - |
| bore_24_lying_size | bore | bolt:lying | M24 | size | decoy bolt | eval | 2/2 | 93.8 | 198/207 | 0 | 32 | - | - |
| bore_24_lying_size | bore | bolt:lying | M24 | size | decoy bolt | public | 1/1 | 101.1 | 197 | 0 | 27 | - | - |
| bore_24_standing_rule_longer | bore | bolt:standing | M24 vs M16 | rule | 'longer' | eval | 2/2 | 83.0 | 475/478 | 0 | 22 | - | - |
| bore_24_standing_size | bore | bolt:standing | M24 | size | decoy bolt | eval | 2/2 | 81.5 | 477/480 | 0 | 23 | - | - |
| bore_30_leaning_size | bore | bolt:leaning | M30 | size | decoy bolt | eval | 2/2 | 77.3 | 458/404 | 0 | 14 | - | - |
| bore_30_lying_bare | bore | bolt:lying | M30 | bare | no decoy | eval | 2/2 | 85.8 | 213/238 | 0 | 14 | - | - |
| bore_30_lying_rule_larger | bore | bolt:lying | M30 vs M24 | rule | 'larger' | eval | 2/2 | 83.2 | 202/245 | 0 | 13 | - | - |
| bore_30_lying_size | bore | bolt:lying | M30 | size | decoy bolt | eval | 2/2 | 99.8 | 226/207 | 0 | 17 | - | - |
| bore_30_lying_size | bore | bolt:lying | M30 | size | decoy bolt | public | 1/1 | 90.6 | 207 | 0 | 17 | - | - |
| bore_30_standing_size | bore | bolt:standing | M30 | size | decoy bolt | eval | 2/2 | 76.7 | 495/946 | 0 | 20 | - | - |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 2/2 | 80.8 | 706/696 | 0 | 54 | - | - |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 78.6 | 591 | 0 | 60 | - | - |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 1/2 | 41.6 | 737/862 | 0 | 58 | - | s68: pose misread (g0: policy saw lying, engine start pose leaning [1/2 met]) |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 0/1 | 9.0 | 885 | 0 | 119 | - | s70: insertion missed / not seated (g1: d 74.9 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | P2 public shape | eval | 2/2 | 86.7 | 373/356 | 0 | 35 | - | - |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | P2 public shape | public | 1/1 | 84.4 | 326 | 0 | 33 | - | - |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 2/2 | 86.2 | 345/350 | 0 | 29 | - | - |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 91.9 | 372 | 0 | 33 | - | - |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 2/2 | 86.2 | 345/350 | 0 | 29 | - | - |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 91.9 | 372 | 0 | 33 | - | - |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 2/2 | 75.3 | 711/568 | 0 | 256! | - | - |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 83.6 | 579 | 0 | 34 | - | - |
| p2like_24_24_larger_standing | fixture | bolt:standing+nut:on_edge | M24 bolt + M24 nut (decoy M16) | rule | P2 shape, 'larger', standing bolt | eval | 2/2 | 78.7 | 892/799 | 0 | 29 | - | - |
| p2like_30_36_larger | fixture | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | rule | P2 shape, 'larger', M36 nut | eval | 2/2 | 89.3 | 343/381 | 0 | 13 | - | - |
| mixed_bore24_washer16 | mixed | bolt:lying+washer:lying | M24 bolt + washer over M16 hole | size | bore + washer over another hole | eval | 2/2 | 80.5 | 358/332 | 0 | 58 | - | - |
| mixed_bore30_nut24tray | mixed | bolt:standing+nut:on_edge | M30 bolt hole + M24 nut tray | size | bore + nut to tray | eval | 1/2 | 37.2 | 701/1200 | 0 | 714! | - | s1: time out (g0: d 109.1 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| mixed_pocket36_washer_tray | mixed | nut:lying+washer:lying | M36 nut pocket + washer tray | size | pocket + washer to tray | eval | 2/2 | 94.3 | 249/248 | 0 | 140 | - | - |
| mixed_stand24_pocket30 | mixed | bolt:lying+nut:lying | M24 bolt stand + M30 nut pocket | size | stand + pocket | eval | 2/2 | 81.5 | 722/728 | 0 | 51 | - | - |
| nuts2_24_36_lying_lying | nuts2 | nut24:lying+nut36:lying | M24 + M36 nuts | size | two nuts, no decoy | eval | 2/2 | 91.0 | 279/284 | 0 | 3 | - | - |
| nuts2_30_36_on_edge_lying | nuts2 | nut30:on_edge+nut36:lying | M30 + M36 nuts | size | two nuts, no decoy | eval | 0/2 | 8.6 | 719/373 | 0 | 57 | - | s8: insertion missed / not seated (g0: d 4.4 mm, pose_ok False, released True, at_rest True [1/2 met]); s9: parse wrong (parsed 1 goals [('nut', 'pocket')], true [('nut', 'pocket'), ('nut', 'pocket')]) |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | eval | 2/2 | 82.1 | 492/694 | 0 | 62 | - | - |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | public | 1/1 | 83.3 | 650 | 0 | 61 | - | - |
| pair_16_24_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | eval | 1/2 | 45.3 | 381/501 | 0 | 58 | - | s17: insertion missed / not seated (g1: d 2.7 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | decoy bolt | eval | 2/2 | 85.6 | 355/352 | 0 | 34 | - | - |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | decoy bolt | public | 1/1 | 91.6 | 381 | 0 | 33 | - | - |
| pair_16_36_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | decoy bolt | eval | 2/2 | 89.5 | 373/402 | 0 | 34 | - | - |
| pair_16_36_lying_lying_nb | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | decoy bolt, ordered | eval | 1/2 | 50.1 | 374/480 | 0 | 68 | - | s47: insertion missed / not seated (g0: d 5.0 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| pair_16_36_lying_on_edge | pair | bolt:lying+nut:on_edge | M16 bolt + M36 nut (decoy M24) | size | decoy bolt | eval | 1/2 | 44.7 | 631/749 | 0 | 41 | - | s19: insertion missed / not seated (g1: d 11.9 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| pair_24_24_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 89.0 | 368/343 | 0 | 26 | - | - |
| pair_24_24_lying_on_edge | pair | bolt:lying+nut:on_edge | M24 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 77.6 | 526/581 | 0 | 29 | - | - |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 74.4 | 881/829 | 0 | 26 | - | - |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | public | 1/1 | 75.4 | 941 | 0 | 26 | - | - |
| pair_24_30_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 85.2 | 365/333 | 0 | 28 | - | - |
| pair_24_30_lying_lying_ord | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt, ordered | eval | 2/2 | 83.1 | 377/378 | 0 | 27 | - | - |
| pair_24_30_standing_lying | pair | bolt:standing+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 80.8 | 645/647 | 0 | 27 | - | - |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 81.8 | 371/337 | 0 | 28 | - | - |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | decoy bolt | public | 1/1 | 75.9 | 332 | 0 | 65 | - | - |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 87.2 | 360/392 | 0 | 11 | - | - |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | decoy bolt | public | 1/1 | 73.5 | 323 | 0 | 8 | - | - |
| pair_30_30_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 89.4 | 350/413 | 0 | 14 | - | - |
| pair_30_30_standing_on_edge | pair | bolt:standing+nut:on_edge | M30 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 76.1 | 723/683 | 0 | 4 | - | - |
| pair_30_36_leaning_lying | pair | bolt:leaning+nut:lying | M30 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 73.4 | 553/481 | 0 | 16 | - | - |
| pair_30_36_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 87.8 | 310/387 | 0 | 11 | - | - |
| pocket_24_lying_rule_smaller | pocket | nut:lying | M24 vs M36 nut | rule | 'smaller' | eval | 2/2 | 100.0 | 146/169 | 0 | 1 | - | - |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | decoy nut | eval | 2/2 | 101.2 | 172/165 | 0 | 1 | - | - |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | decoy nut | public | 1/1 | 100.2 | 149 | 0 | 1 | - | - |
| pocket_24_on_edge_size | pocket | nut:on_edge | M24 nut | size | decoy nut | eval | 0/2 | 4.2 | 464/473 | 0 | 39 | - | s26: insertion missed / not seated (d 6.3 mm, pose_ok False, released True, at_rest True); s27: insertion missed / not seated (d 3.5 mm, pose_ok False, released True, at_rest True) |
| pocket_30_lying_pos | pocket | nut:lying | M30 vs M24 nut | pos | 'nearer the tray/robot' | eval | 2/2 | 97.8 | 144/138 | 0 | 1 | - | - |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | decoy nut | eval | 2/2 | 99.5 | 140/164 | 0 | 2 | - | - |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | decoy nut | public | 1/1 | 103.6 | 138 | 0 | 1 | - | - |
| pocket_30_on_edge_bare | pocket | nut:on_edge | M30 nut | bare | no decoy | eval | 2/2 | 79.5 | 308/341 | 0 | 10 | - | - |
| pocket_30_on_edge_size | pocket | nut:on_edge | M30 nut | size | decoy nut | eval | 2/2 | 88.3 | 414/340 | 0 | 2 | - | - |
| pocket_36_lying_rule_larger | pocket | nut:lying | M36 vs M30 nut | rule | 'larger' | eval | 2/2 | 98.8 | 146/164 | 0 | 2 | - | - |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | decoy nut | eval | 2/2 | 103.2 | 142/169 | 0 | 2 | - | - |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | decoy nut | public | 1/1 | 104.3 | 142 | 0 | 2 | - | - |
| pocket_36_on_edge_size | pocket | nut:on_edge | M36 nut | size | decoy nut | eval | 2/2 | 80.6 | 315/419 | 0 | 11 | - | - |
| ring_24_standing_bare | ring | bolt:standing+washer:lying | M24 | bare | no decoy | eval | 2/2 | 102.7 | 141/137 | 0 | 38 | - | - |
| ring_24_standing_decoy_standing | ring | bolt:standing+washer:lying+decoy:standing | M24 vs M30 (both standing) | size | decoy bolt also standing | eval | 2/2 | 105.9 | 137/144 | 0 | 32 | - | - |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt lying | eval | 2/2 | 99.6 | 138/144 | 0 | 31 | - | - |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt lying | public | 1/1 | 96.2 | 137 | 0 | 27 | - | - |
| ring_30_standing_bare | ring | bolt:standing+washer:lying | M30 | bare | no decoy | eval | 2/2 | 84.9 | 137/139 | 0 | 34 | - | - |
| ring_30_standing_nut_decoy | ring | bolt:standing+washer:lying | M30 + M30 nut | size | nut on the table (decoy) | eval | 2/2 | 99.9 | 140/145 | 0 | 27 | - | - |
| ring_30_standing_rule_larger | ring | bolt:standing+washer:lying | M30 vs M24 | rule | 'larger', decoy M24 lying | eval | 2/2 | 87.3 | 139/146 | 0 | 27 | - | - |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt lying | eval | 2/2 | 83.1 | 138/145 | 0 | 32 | - | - |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt lying | public | 1/1 | 84.2 | 138 | 0 | 27 | - | - |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | decoy bolt | eval | 2/2 | 78.3 | 635/608 | 0 | 62 | - | - |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | decoy bolt | public | 1/1 | 84.9 | 553 | 0 | 42 | - | - |
| stack_24_lying_rule_smaller | stack | bolt:lying+washer:lying | M24 vs M30 | rule | 'smaller', decoy M30 | eval | 0/2 | 1.1 | 479/504 | 0 | 96 | - | s72: wrong part (g0: bolt in wrong seat bore_m30 [0/2 met]); s73: wrong part (g0: bolt in wrong seat bore_m30 [0/2 met]) |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt | eval | 2/2 | 77.6 | 333/341 | 0 | 62 | - | - |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt | public | 1/1 | 81.8 | 351 | 0 | 62 | - | - |
| stack_24_lying_unordered | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt, unordered | eval | 2/2 | 85.9 | 326/339 | 0 | 62 | - | - |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt | eval | 2/2 | 79.2 | 604/609 | 0 | 64 | - | - |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt | public | 1/1 | 75.4 | 608 | 0 | 40 | - | - |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | decoy bolt | eval | 2/2 | 81.1 | 598/619 | 0 | 66 | - | - |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | decoy bolt | public | 1/1 | 78.8 | 607 | 0 | 72 | - | - |
| stack_30_lying_rule_larger | stack | bolt:lying+washer:lying | M30 vs M24 | rule | 'larger', decoy M24 | eval | 2/2 | 85.6 | 332/338 | 0 | 77 | - | - |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | decoy bolt | eval | 2/2 | 86.1 | 352/366 | 0 | 77 | - | - |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | decoy bolt | public | 1/1 | 87.6 | 352 | 0 | 50 | - | - |
| stack_30_standing_bare | stack | bolt:standing+washer:lying | M30 | bare | no decoy | eval | 2/2 | 77.4 | 931/737 | 0 | 60 | - | - |
| stack_30_standing_size | stack | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt | eval | 2/2 | 80.8 | 629/618 | 0 | 90 | - | - |
| stand_16_leaning_rule_smaller | stand | bolt:leaning | M16 vs M30 | rule | 'smaller' | eval | 3/3 | 87.4 | 486/413/560 | 0 | 131 | - | - |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | decoy bolt | eval | 2/2 | 89.5 | 467/414 | 0 | 86 | - | - |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | decoy bolt | public | 1/1 | 87.6 | 502 | 0 | 110 | - | - |
| stand_16_lying_rule_shorter | stand | bolt:lying | M16 vs M24 | rule | 'shorter' | eval | 3/3 | 95.2 | 273/350/273 | 0 | 52 | - | - |
| stand_16_lying_rule_smaller | stand | bolt:lying | M16 vs M30 | rule | 'smaller' | eval | 3/3 | 93.3 | 268/265/337 | 0 | 100 | - | - |
| stand_16_lying_size | stand | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 95.8 | 270/299 | 0 | 48 | - | - |
| stand_16_lying_size | stand | bolt:lying | M16 | size | decoy bolt | public | 1/1 | 89.7 | 334 | 0 | 52 | - | - |
| stand_16_standing_bare | stand | bolt:standing | M16 | bare | no decoy | eval | 2/2 | 105.3 | 147/147 | 0 | 33 | - | - |
| stand_16_standing_pos_robot | stand | bolt:standing | M16 vs M30 | pos | 'nearer the robot' | eval | 3/3 | 105.5 | 144/144/148 | 0 | 32 | - | - |
| stand_16_standing_pos_tray | stand | bolt:standing | M16 vs M24 | pos | 'nearer the tray' | eval | 3/3 | 105.3 | 146/145/151 | 0 | 33 | - | - |
| stand_16_standing_rule_smaller | stand | bolt:standing | M16 vs M24 | rule | 'smaller' | eval | 3/3 | 104.7 | 151/164/145 | 0 | 32 | - | - |
| stand_16_standing_size | stand | bolt:standing | M16 | size | decoy bolt | eval | 2/2 | 104.7 | 147/160 | 0 | 29 | - | - |
| stand_24_leaning_pos_robot | stand | bolt:leaning | M24 vs M30 | pos | 'nearer the robot' | eval | 3/3 | 90.0 | 395/412/472 | 0 | 87 | - | - |
| stand_24_leaning_rule_larger | stand | bolt:leaning | M24 vs M16 | rule | 'larger' | eval | 2/3 | 59.6 | 452/750/479 | 0 | 72 | - | s39: dropped / not delivered (d 132.6 mm, pose_ok False, released True, at_rest True, doneness 0.334: picked a) |
| stand_24_leaning_rule_shorter | stand | bolt:leaning | M24 vs M30 | rule | 'shorter' | eval | 3/3 | 83.8 | 527/419/498 | 0 | 87 | - | - |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | decoy bolt | eval | 1/2 | 44.6 | 445/417 | 0 | 163! | - | s1: wrong part (decoy decoy in tray) |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | decoy bolt | public | 1/1 | 88.6 | 469 | 0 | 53 | - | - |
| stand_24_lying_pos | stand | bolt:lying | M24 vs M16 | pos | 'nearer the tray/robot' | eval | 3/3 | 92.0 | 280/330/268 | 0 | 52 | - | - |
| stand_24_lying_size | stand | bolt:lying | M24 | size | decoy bolt | eval | 2/2 | 93.8 | 285/373 | 0 | 45 | - | - |
| stand_24_lying_size | stand | bolt:lying | M24 | size | decoy bolt | public | 1/1 | 96.1 | 278 | 0 | 51 | - | - |
| stand_24_standing_rule_larger | stand | bolt:standing | M24 vs M16 | rule | 'larger' | eval | 3/3 | 105.0 | 143/161/146 | 0 | 29 | - | - |
| stand_24_standing_rule_shorter | stand | bolt:standing | M24 vs M30 | rule | 'shorter' | eval | 3/3 | 104.7 | 147/169/144 | 0 | 24 | - | - |
| stand_24_standing_size | stand | bolt:standing | M24 | size | decoy bolt | eval | 2/2 | 104.5 | 145/168 | 0 | 24 | - | - |
| stand_24_standing_size | stand | bolt:standing | M24 | size | decoy bolt | public | 1/1 | 105.6 | 144 | 0 | 25 | - | - |
| stand_30_leaning_pos_tray | stand | bolt:leaning | M30 vs M24 | pos | 'nearer the tray' | eval | 2/3 | 58.6 | 583/413/742 | 0 | 292! | - | s42: grasp missed (goal 0: grasp missed (posefit stage bolt_m30x100_1_stand_grasp failed)) |
| stand_30_leaning_rule_longer | stand | bolt:leaning | M30 vs M24 | rule | 'longer' | eval | 3/3 | 90.0 | 412/470/397 | 0 | 112 | - | - |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | decoy bolt | eval | 2/2 | 88.3 | 471/481 | 0 | 36 | - | - |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | decoy bolt | public | 1/1 | 86.9 | 477 | 0 | 34 | - | - |
| stand_30_lying_bare | stand | bolt:lying | M30 | bare | no decoy | eval | 2/2 | 94.8 | 327/285 | 0 | 34 | - | - |
| stand_30_lying_pos_robot | stand | bolt:lying | M30 vs M16 | pos | 'nearer the robot' | eval | 3/3 | 101.4 | 197/196/184 | 0 | 31 | - | - |
| stand_30_lying_rule_larger | stand | bolt:lying | M30 vs M16 | rule | 'larger' | eval | 3/3 | 97.0 | 291/222/273 | 0 | 31 | - | - |
| stand_30_lying_rule_longer | stand | bolt:lying | M30 vs M24 | rule | 'longer' | eval | 3/3 | 100.9 | 199/204/197 | 0 | 29 | - | - |
| stand_30_lying_size | stand | bolt:lying | M30 | size | decoy bolt | eval | 2/2 | 98.6 | 262/209 | 0 | 27 | - | - |
| stand_30_lying_size | stand | bolt:lying | M30 | size | decoy bolt | public | 1/1 | 100.0 | 212 | 0 | 35 | - | - |
| stand_30_standing_rule_longer | stand | bolt:standing | M30 vs M16 | rule | 'longer' | eval | 3/3 | 100.4 | 146/395/143 | 0 | 36 | - | - |
| stand_30_standing_size | stand | bolt:standing | M30 | size | decoy bolt | eval | 2/2 | 105.1 | 141/159 | 0 | 22 | - | - |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 94.0 | 309/332 | 0 | 30 | - | - |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | P1 public shape, no decoy | public | 1/1 | 93.6 | 330 | 0 | 31 | - | - |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 105.0 | 157/143 | 0 | 53 | - | - |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | P1 public shape, no decoy | public | 1/1 | 105.5 | 145 | 0 | 37 | - | - |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 106.4 | 132/140 | 0 | 45 | - | - |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | P1 public shape, no decoy | public | 1/1 | 107.0 | 131 | 0 | 29 | - | - |
| p1_washer_lying | tray | washer:lying | M33 | bare | P1 public shape, no decoy | eval | 2/2 | 105.9 | 139/142 | 0 | 34 | - | - |
| p1_washer_lying | tray | washer:lying | M33 | bare | P1 public shape, no decoy | public | 1/1 | 106.1 | 139 | 0 | 34 | - | - |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | decoy bolt | eval | 2/2 | 93.8 | 325/323 | 0 | 66 | - | - |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | decoy bolt | public | 1/1 | 93.9 | 324 | 0 | 64 | - | - |
| tray_b16_lying_rule_shorter | tray | bolt:lying | M16 vs M24 | rule | 'shorter' | eval | 2/2 | 104.8 | 143/161 | 0 | 34 | - | - |
| tray_b16_lying_size | tray | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 105.0 | 139/161 | 0 | 40 | - | - |
| tray_b16_standing_size | tray | bolt:standing | M16 | size | decoy bolt | eval | 2/2 | 105.4 | 138/154 | 0 | 20 | - | - |
| tray_b24_leaning_size | tray | bolt:leaning | M24 | size | decoy bolt | eval | 2/2 | 93.4 | 325/345 | 0 | 140 | - | - |
| tray_b24_lying_size | tray | bolt:lying | M24 | size | decoy bolt | eval | 2/2 | 105.0 | 141/160 | 0 | 30 | - | - |
| tray_b24_standing_size | tray | bolt:standing | M24 | size | decoy bolt | eval | 2/2 | 105.6 | 133/155 | 0 | 22 | - | - |
| tray_b30_leaning_size | tray | bolt:leaning | M30 | size | decoy bolt | eval | 1/2 | 46.1 | 363/588 | 0 | 69 | - | s43: grasp missed (part barely moved (doneness 0.0, d 318.1 mm, Fmax 68.9 N): planned, picked nothi) |
| tray_b30_lying_rule_larger | tray | bolt:lying | M30 vs M16 | rule | 'larger' | eval | 2/2 | 104.7 | 145/163 | 0 | 35 | - | - |
| tray_b30_lying_size | tray | bolt:lying | M30 | size | decoy bolt | eval | 2/2 | 104.6 | 143/167 | 0 | 28 | - | - |
| tray_b30_standing_size | tray | bolt:standing | M30 | size | decoy bolt | eval | 2/2 | 101.2 | 130/295 | 0 | 29 | - | - |
| tray_n24_lying_size | tray | nut:lying | M24 nut | size | decoy nut | eval | 2/2 | 104.2 | 145/172 | 0 | 43 | - | - |
| tray_n24_on_edge_size | tray | nut:on_edge | M24 nut | size | decoy nut | eval | 2/2 | 93.4 | 337/333 | 0 | 60 | - | - |
| tray_n30_lying_size | tray | nut:lying | M30 nut | size | decoy nut | eval | 2/2 | 104.0 | 149/173 | 0 | 46 | - | - |
| tray_n30_on_edge_size | tray | nut:on_edge | M30 nut | size | decoy nut | eval | 2/2 | 93.8 | 339/314 | 0 | 43 | - | - |
| tray_n36_lying_size | tray | nut:lying | M36 nut | size | decoy nut | eval | 2/2 | 104.1 | 153/167 | 0 | 38 | - | - |
| tray_n36_on_edge_size | tray | nut:on_edge | M36 nut | size | decoy nut | eval | 2/2 | 91.4 | 386/386 | 0 | 278! | - | - |
| tray_w33_lying_rule | tray | washer:lying | M33 vs M20 washer | rule | decoy M20 washer | eval | 2/2 | 105.5 | 138/152 | 0 | 33 | - | - |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | decoy bolt | eval | 2/2 | 95.7 | 270/304 | 0 | 37 | - | - |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | decoy bolt | public | 1/1 | 96.5 | 270 | 0 | 40 | - | - |
| tray2_b30_w33_standing | tray2 | bolt:standing+washer:lying | M30 bolt + M33 washer | bare | no decoy | eval | 1/2 | 53.1 | 388/255 | 0 | 50 | - | s58: dropped / not delivered (g1: d 109.7 mm, pose_ok False, released True, at_rest True, doneness 0.719: pick) |
| tray2_n24_n36 | tray2 | nut_a:on_edge+nut_b:lying | M24 + M36 nut | size | two nuts | eval | 2/2 | 86.5 | 537/541 | 0 | 332! | - | - |
| washer_hole_16 | washer_hole | washer:lying | M33 over M16 hole | size | no decoy | eval | 2/2 | 97.7 | 150/149 | 0 | 64 | - | - |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | no decoy | eval | 2/2 | 105.3 | 148/143 | 0 | 53 | - | - |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | no decoy | public | 1/1 | 101.1 | 144 | 0 | 41 | - | - |
| washer_hole_30 | washer_hole | washer:lying | M33 over M30 hole | size | no decoy | eval | 2/2 | 83.0 | 157/153 | 0 | 88 | - | - |
| washer_hole_30_rule | washer_hole | washer:lying | M33 vs M20 washer | rule | decoy M20 washer | eval | 2/2 | 91.8 | 148/167 | 0 | 82 | - | - |
