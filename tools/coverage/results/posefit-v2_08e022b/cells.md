# Coverage matrix: per cell x profile (PoseFit v2 tika/realitycheck tikadevin/posefit-integrated @ 08e022b (CPU))

| cell | goal | start pose | size | wording | variant | prof | ok/n | mean score | steps | stops | Fmax N | route | failure categories |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolts2 | bolt16:leaning+bolt24:lying | M16 + M24 bolts | size | two bolts, no decoy | eval | 0/2 | 4.7 | 1200/1200 | 0 | 127 | - | s68: time out (g0: d 87.3 mm, pose_ok False, released False, at_rest True [1/2 met]); s69: time out (g0: d 85.1 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| bolts2_16_30_lying_lying | bolts2 | bolt16:lying+bolt30:lying | M16 + M30 bolts | size | two bolts, no decoy | eval | 1/2 | 37.2 | 1200/559 | 0 | 537! | - | s38: time out (g0: d 369.7 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| bolts2_16_30_lying_lying | bolts2 | bolt16:lying+bolt30:lying | M16 + M30 bolts | size | two bolts, no decoy | public | 0/1 | 7.5 | 748 | 0 | 64 | - | s40: wrong part (g1: bolt_b in wrong seat bore_m24 [1/2 met] (survey read the parts as: bolt_m24x) |
| bolts2_24_30_standing_lying | bolts2 | bolt24:standing+bolt30:lying | M24 + M30 bolts | size | two bolts, no decoy | eval | 1/2 | 45.1 | 707/1200 | 0 | 210! | - | s57: time out (g0: d 122.9 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| bore_16_leaning_size | bore | bolt:leaning | M16 | size | decoy bolt | eval | 2/2 | 88.5 | 341/476 | 0 | 67 | - | - |
| bore_16_lying_pos | bore | bolt:lying | M16 vs M24 | pos | 'nearer the tray/robot' | eval | 2/2 | 96.3 | 223/221 | 0 | 34 | - | - |
| bore_16_lying_rule_smaller | bore | bolt:lying | M16 vs M24 | rule | 'smaller' | eval | 2/2 | 94.3 | 223/240 | 0 | 33 | - | - |
| bore_16_lying_size | bore | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 89.3 | 224/217 | 0 | 47 | - | - |
| bore_16_lying_size | bore | bolt:lying | M16 | size | decoy bolt | public | 1/1 | 82.9 | 212 | 0 | 36 | - | - |
| bore_16_standing_size | bore | bolt:standing | M16 | size | decoy bolt | eval | 2/2 | 83.2 | 476/504 | 0 | 33 | - | - |
| bore_24_leaning_rule_shorter | bore | bolt:leaning | M24 vs M30 | rule | 'shorter' | eval | 2/2 | 82.5 | 504/504 | 0 | 183! | - | - |
| bore_24_leaning_size | bore | bolt:leaning | M24 | size | decoy bolt | eval | 2/2 | 83.8 | 456/522 | 0 | 434! | - | - |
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
| bore_30_standing_size | bore | bolt:standing | M30 | size | decoy bolt | eval | 1/2 | 40.8 | 495/574 | 0 | 73 | - | s17: size misread (bolt_m30x100 not among the survey's parts; same-shape parts read: bolt_m24x70, b) |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 0/2 | 0.9 | 1200/1200 | 0 | 130 | - | s52: time out (g0: d 86.2 mm, pose_ok False, released False, at_rest True [0/2 met]); s53: time out (g0: d 88.7 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 78.7 | 586 | 0 | 60 | - | - |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 0/2 | 4.2 | 624/1200 | 0 | 123 | - | s68: pose misread (g0: policy saw lying, engine start pose leaning [1/2 met]); s69: time out (g0: d 87.0 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 0/1 | 9.0 | 877 | 0 | 117 | - | s70: insertion missed / not seated (g1: d 73.8 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | P2 public shape | eval | 2/2 | 85.7 | 367/351 | 0 | 54 | - | - |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | P2 public shape | public | 1/1 | 76.3 | 320 | 0 | 55 | - | - |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 2/2 | 83.2 | 339/344 | 0 | 58 | - | - |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 88.6 | 366 | 0 | 49 | - | - |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 2/2 | 83.2 | 339/344 | 0 | 58 | - | - |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 88.6 | 366 | 0 | 49 | - | - |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 2/2 | 78.8 | 705/555 | 0 | 256! | - | - |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 78.5 | 570 | 0 | 56 | - | - |
| p2like_24_24_larger_standing | fixture | bolt:standing+nut:on_edge | M24 bolt + M24 nut (decoy M16) | rule | P2 shape, 'larger', standing bolt | eval | 2/2 | 78.8 | 884/791 | 0 | 130 | - | - |
| p2like_30_36_larger | fixture | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | rule | P2 shape, 'larger', M36 nut | eval | 2/2 | 84.9 | 336/375 | 0 | 45 | - | - |
| mixed_bore24_washer16 | mixed | bolt:lying+washer:lying | M24 bolt + washer over M16 hole | size | bore + washer over another hole | eval | 2/2 | 75.7 | 348/322 | 0 | 31 | - | - |
| mixed_bore30_nut24tray | mixed | bolt:standing+nut:on_edge | M30 bolt hole + M24 nut tray | size | bore + nut to tray | eval | 1/2 | 37.2 | 701/1200 | 0 | 714! | - | s1: time out (g0: d 108.8 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| mixed_pocket36_washer_tray | mixed | nut:lying+washer:lying | M36 nut pocket + washer tray | size | pocket + washer to tray | eval | 2/2 | 89.8 | 244/242 | 0 | 136 | - | - |
| mixed_stand24_pocket30 | mixed | bolt:lying+nut:lying | M24 bolt stand + M30 nut pocket | size | stand + pocket | eval | 2/2 | 79.9 | 712/718 | 0 | 82 | - | - |
| nuts2_24_36_lying_lying | nuts2 | nut24:lying+nut36:lying | M24 + M36 nuts | size | two nuts, no decoy | eval | 2/2 | 79.9 | 266/269 | 0 | 110 | - | - |
| nuts2_30_36_on_edge_lying | nuts2 | nut30:on_edge+nut36:lying | M30 + M36 nuts | size | two nuts, no decoy | eval | 0/2 | 8.6 | 699/284 | 0 | 78 | - | s8: insertion missed / not seated (g1: d 7.1 mm, pose_ok False, released True, at_rest True [1/2 met]); s9: parse wrong (parsed 1 goals [('nut', 'pocket')], true [('nut', 'pocket'), ('nut', 'pocket')]) |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | eval | 2/2 | 81.8 | 485/685 | 0 | 108 | - | - |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | public | 1/1 | 75.6 | 642 | 0 | 101 | - | - |
| pair_16_24_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | eval | 2/2 | 86.0 | 373/336 | 0 | 95 | - | - |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | decoy bolt | eval | 2/2 | 83.6 | 350/346 | 0 | 53 | - | - |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | decoy bolt | public | 1/1 | 81.1 | 375 | 0 | 48 | - | - |
| pair_16_36_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | decoy bolt | eval | 2/2 | 85.2 | 366/393 | 0 | 64 | - | - |
| pair_16_36_lying_lying_nb | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | decoy bolt, ordered | eval | 1/2 | 50.4 | 365/474 | 0 | 68 | - | s47: insertion missed / not seated (g0: d 5.0 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| pair_16_36_lying_on_edge | pair | bolt:lying+nut:on_edge | M16 bolt + M36 nut (decoy M24) | size | decoy bolt | eval | 1/2 | 43.1 | 612/697 | 0 | 37 | - | s19: insertion missed / not seated (g1: d 7.7 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| pair_24_24_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 88.7 | 359/332 | 0 | 98 | - | - |
| pair_24_24_lying_on_edge | pair | bolt:lying+nut:on_edge | M24 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 1/2 | 46.2 | 518/720 | 0 | 107 | - | s23: insertion missed / not seated (g1: d 4.3 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 78.5 | 853/822 | 0 | 397! | - | - |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | public | 1/1 | 76.4 | 918 | 0 | 600! | - | - |
| pair_24_30_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 77.9 | 358/326 | 0 | 60 | - | - |
| pair_24_30_lying_lying_ord | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt, ordered | eval | 2/2 | 83.2 | 371/371 | 0 | 52 | - | - |
| pair_24_30_standing_lying | pair | bolt:standing+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 79.5 | 638/641 | 0 | 60 | - | - |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 80.2 | 366/331 | 0 | 44 | - | - |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | decoy bolt | public | 1/1 | 87.3 | 327 | 0 | 65 | - | - |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 88.2 | 350/385 | 0 | 91 | - | - |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | decoy bolt | public | 1/1 | 73.1 | 314 | 0 | 83 | - | - |
| pair_30_30_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 81.9 | 343/407 | 0 | 51 | - | - |
| pair_30_30_standing_on_edge | pair | bolt:standing+nut:on_edge | M30 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 1/2 | 42.4 | 716/908 | 0 | 84 | - | s71: size misread (g0: bolt_m30x100 not among the survey's parts; same-shape parts read: bolt_m24x7) |
| pair_30_36_leaning_lying | pair | bolt:leaning+nut:lying | M30 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 73.5 | 547/474 | 0 | 41 | - | - |
| pair_30_36_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 85.8 | 304/380 | 0 | 41 | - | - |
| pocket_24_lying_rule_smaller | pocket | nut:lying | M24 vs M36 nut | rule | 'smaller' | eval | 2/2 | 105.2 | 137/161 | 0 | 114 | - | - |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | decoy nut | eval | 2/2 | 93.7 | 163/159 | 0 | 114 | - | - |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | decoy nut | public | 1/1 | 105.8 | 142 | 0 | 124 | - | - |
| pocket_24_on_edge_size | pocket | nut:on_edge | M24 nut | size | decoy nut | eval | 0/2 | 4.2 | 467/466 | 0 | 109 | - | s26: insertion missed / not seated (d 6.7 mm, pose_ok False, released True, at_rest True); s27: insertion missed / not seated (d 4.7 mm, pose_ok False, released True, at_rest True) |
| pocket_30_lying_pos | pocket | nut:lying | M30 vs M24 nut | pos | 'nearer the tray/robot' | eval | 2/2 | 101.8 | 139/134 | 0 | 58 | - | - |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | decoy nut | eval | 1/2 | 42.7 | 136/622 | 0 | 56 | - | s11: size misread (nut_m30 not among the survey's parts; same-shape parts read: nut_m36, nut_m24) |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | decoy nut | public | 1/1 | 103.7 | 135 | 0 | 60 | - | - |
| pocket_30_on_edge_bare | pocket | nut:on_edge | M30 nut | bare | no decoy | eval | 2/2 | 81.3 | 302/334 | 0 | 71 | - | - |
| pocket_30_on_edge_size | pocket | nut:on_edge | M30 nut | size | decoy nut | eval | 1/2 | 44.9 | 408/483 | 0 | 49 | - | s45: wrong part (nut in wrong seat hex_m36 (survey read the parts as: nut_m36 on_edge (cost 0.231) |
| pocket_36_lying_rule_larger | pocket | nut:lying | M36 vs M30 nut | rule | 'larger' | eval | 2/2 | 104.0 | 142/159 | 0 | 46 | - | - |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | decoy nut | eval | 2/2 | 95.5 | 137/161 | 0 | 64 | - | - |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | decoy nut | public | 1/1 | 86.4 | 135 | 0 | 55 | - | - |
| pocket_36_on_edge_size | pocket | nut:on_edge | M36 nut | size | decoy nut | eval | 2/2 | 84.2 | 302/407 | 0 | 43 | - | - |
| ring_24_standing_bare | ring | bolt:standing+washer:lying | M24 | bare | no decoy | eval | 0/2 | 0.0 | 168/168 | 0 | 0 | - | s30: parse wrong (parsed 0 goals [], true [('washer', None)]); s31: parse wrong (parsed 0 goals [], true [('washer', None)]) |
| ring_24_standing_decoy_standing | ring | bolt:standing+washer:lying+decoy:standing | M24 vs M30 (both standing) | size | decoy bolt also standing | eval | 0/2 | 0.6 | 289/282 | 0 | 32 | - | s66: wrong part (washer aimed at bolt_m30x100, the goal bolt is bolt_m24x70); s67: wrong part (washer aimed at bolt_m30x100, the goal bolt is bolt_m24x70) |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt lying | eval | 2/2 | 99.6 | 138/144 | 0 | 31 | - | - |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt lying | public | 1/1 | 96.2 | 137 | 0 | 27 | - | - |
| ring_30_standing_bare | ring | bolt:standing+washer:lying | M30 | bare | no decoy | eval | 1/2 | 42.1 | 168/139 | 0 | 34 | - | s10: parse wrong (parsed 0 goals [], true [('washer', None)]) |
| ring_30_standing_nut_decoy | ring | bolt:standing+washer:lying | M30 + M30 nut | size | nut on the table (decoy) | eval | 2/2 | 99.9 | 140/145 | 0 | 27 | - | - |
| ring_30_standing_rule_larger | ring | bolt:standing+washer:lying | M30 vs M24 | rule | 'larger', decoy M24 lying | eval | 1/2 | 44.4 | 606/146 | 0 | 58 | - | s76: wrong part (washer aimed at bolt_m24x70, the goal bolt is bolt_m30x100) |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt lying | eval | 2/2 | 83.1 | 138/145 | 0 | 32 | - | - |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt lying | public | 1/1 | 84.2 | 138 | 0 | 27 | - | - |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | decoy bolt | eval | 1/2 | 45.2 | 620/1200 | 0 | 169! | - | s45: time out (g1: d 119.8 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | decoy bolt | public | 0/1 | 0.0 | 1049 | 0 | 480! | - | s46: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]) |
| stack_24_lying_rule_smaller | stack | bolt:lying+washer:lying | M24 vs M30 | rule | 'smaller', decoy M30 | eval | 0/2 | 0.3 | 843/847 | 0 | 139 | - | s72: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]); s73: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]) |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt | eval | 1/2 | 45.2 | 316/530 | 0 | 69 | - | s55: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]) |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt | public | 1/1 | 81.2 | 333 | 0 | 27 | - | - |
| stack_24_lying_unordered | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt, unordered | eval | 2/2 | 93.1 | 308/321 | 0 | 27 | - | - |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt | eval | 1/2 | 40.4 | 588/752 | 0 | 65 | - | s53: insertion missed / not seated (g0: d 9.7 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt | public | 1/1 | 78.3 | 592 | 0 | 27 | - | - |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | decoy bolt | eval | 2/2 | 78.5 | 582/603 | 0 | 27 | - | - |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | decoy bolt | public | 1/1 | 78.4 | 592 | 0 | 31 | - | - |
| stack_30_lying_rule_larger | stack | bolt:lying+washer:lying | M30 vs M24 | rule | 'larger', decoy M24 | eval | 0/2 | 0.5 | 974/891 | 0 | 144 | - | s26: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]); s27: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]) |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | decoy bolt | eval | 1/2 | 46.4 | 337/815 | 0 | 104 | - | s51: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]) |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | decoy bolt | public | 1/1 | 74.5 | 332 | 0 | 25 | - | - |
| stack_30_standing_bare | stack | bolt:standing+washer:lying | M30 | bare | no decoy | eval | 0/2 | 0.0 | 259/262 | 0 | 3 | - | s4: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]); s5: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]) |
| stack_30_standing_size | stack | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt | eval | 2/2 | 74.7 | 613/603 | 0 | 31 | - | - |
| stand_16_leaning_rule_smaller | stand | bolt:leaning | M16 vs M30 | rule | 'smaller' | eval | 3/3 | 87.4 | 486/413/560 | 0 | 131 | - | - |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | decoy bolt | eval | 2/2 | 89.5 | 467/414 | 0 | 86 | - | - |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | decoy bolt | public | 1/1 | 87.6 | 502 | 0 | 110 | - | - |
| stand_16_lying_rule_shorter | stand | bolt:lying | M16 vs M24 | rule | 'shorter' | eval | 3/3 | 95.2 | 273/350/273 | 0 | 52 | - | - |
| stand_16_lying_rule_smaller | stand | bolt:lying | M16 vs M30 | rule | 'smaller' | eval | 3/3 | 93.3 | 268/265/337 | 0 | 100 | - | - |
| stand_16_lying_size | stand | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 95.8 | 270/299 | 0 | 48 | - | - |
| stand_16_lying_size | stand | bolt:lying | M16 | size | decoy bolt | public | 1/1 | 89.7 | 334 | 0 | 52 | - | - |
| stand_16_standing_bare | stand | bolt:standing | M16 | bare | no decoy | eval | 2/2 | 105.3 | 146/147 | 0 | 33 | - | - |
| stand_16_standing_pos_robot | stand | bolt:standing | M16 vs M30 | pos | 'nearer the robot' | eval | 3/3 | 105.4 | 146/145/148 | 0 | 32 | - | - |
| stand_16_standing_pos_tray | stand | bolt:standing | M16 vs M24 | pos | 'nearer the tray' | eval | 3/3 | 105.3 | 147/145/150 | 0 | 33 | - | - |
| stand_16_standing_rule_smaller | stand | bolt:standing | M16 vs M24 | rule | 'smaller' | eval | 3/3 | 104.7 | 150/164/145 | 0 | 31 | - | - |
| stand_16_standing_size | stand | bolt:standing | M16 | size | decoy bolt | eval | 2/2 | 104.7 | 148/160 | 0 | 29 | - | - |
| stand_24_leaning_pos_robot | stand | bolt:leaning | M24 vs M30 | pos | 'nearer the robot' | eval | 3/3 | 90.0 | 395/412/472 | 0 | 87 | - | - |
| stand_24_leaning_rule_larger | stand | bolt:leaning | M24 vs M16 | rule | 'larger' | eval | 3/3 | 88.0 | 452/534/479 | 0 | 86 | - | - |
| stand_24_leaning_rule_shorter | stand | bolt:leaning | M24 vs M30 | rule | 'shorter' | eval | 3/3 | 83.8 | 527/419/498 | 0 | 87 | - | - |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | decoy bolt | eval | 1/2 | 44.6 | 445/417 | 0 | 163! | - | s1: wrong part (decoy decoy in tray) |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | decoy bolt | public | 1/1 | 88.6 | 469 | 0 | 53 | - | - |
| stand_24_lying_pos | stand | bolt:lying | M24 vs M16 | pos | 'nearer the tray/robot' | eval | 3/3 | 92.0 | 280/330/268 | 0 | 52 | - | - |
| stand_24_lying_size | stand | bolt:lying | M24 | size | decoy bolt | eval | 2/2 | 93.8 | 285/373 | 0 | 45 | - | - |
| stand_24_lying_size | stand | bolt:lying | M24 | size | decoy bolt | public | 1/1 | 96.1 | 278 | 0 | 51 | - | - |
| stand_24_standing_rule_larger | stand | bolt:standing | M24 vs M16 | rule | 'larger' | eval | 3/3 | 105.2 | 142/159/144 | 0 | 29 | - | - |
| stand_24_standing_rule_shorter | stand | bolt:standing | M24 vs M30 | rule | 'shorter' | eval | 3/3 | 104.9 | 145/166/143 | 0 | 23 | - | - |
| stand_24_standing_size | stand | bolt:standing | M24 | size | decoy bolt | eval | 2/2 | 104.5 | 144/166 | 0 | 25 | - | - |
| stand_24_standing_size | stand | bolt:standing | M24 | size | decoy bolt | public | 1/1 | 105.7 | 143 | 0 | 26 | - | - |
| stand_30_leaning_pos_tray | stand | bolt:leaning | M30 vs M24 | pos | 'nearer the tray' | eval | 2/3 | 58.6 | 583/413/737 | 0 | 297! | - | s42: grasp missed (goal 0: grasp missed (posefit stage bolt_m30x100_1_stand_grasp failed)) |
| stand_30_leaning_rule_longer | stand | bolt:leaning | M30 vs M24 | rule | 'longer' | eval | 3/3 | 90.0 | 412/470/397 | 0 | 112 | - | - |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | decoy bolt | eval | 2/2 | 88.3 | 471/481 | 0 | 36 | - | - |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | decoy bolt | public | 1/1 | 86.9 | 477 | 0 | 34 | - | - |
| stand_30_lying_bare | stand | bolt:lying | M30 | bare | no decoy | eval | 2/2 | 94.8 | 327/285 | 0 | 34 | - | - |
| stand_30_lying_pos_robot | stand | bolt:lying | M30 vs M16 | pos | 'nearer the robot' | eval | 3/3 | 101.4 | 197/196/184 | 0 | 31 | - | - |
| stand_30_lying_rule_larger | stand | bolt:lying | M30 vs M16 | rule | 'larger' | eval | 3/3 | 97.0 | 291/222/273 | 0 | 31 | - | - |
| stand_30_lying_rule_longer | stand | bolt:lying | M30 vs M24 | rule | 'longer' | eval | 3/3 | 100.9 | 199/204/197 | 0 | 29 | - | - |
| stand_30_lying_size | stand | bolt:lying | M30 | size | decoy bolt | eval | 2/2 | 98.6 | 262/209 | 0 | 27 | - | - |
| stand_30_lying_size | stand | bolt:lying | M30 | size | decoy bolt | public | 1/1 | 100.0 | 212 | 0 | 35 | - | - |
| stand_30_standing_rule_longer | stand | bolt:standing | M30 vs M16 | rule | 'longer' | eval | 1/3 | 30.9 | 440/463/438 | 0 | 81 | - | s26: dropped / not delivered (d 169.3 mm, pose_ok False, released True, at_rest True, doneness 0.551: picked a); s28: dropped / not delivered (d 202.2 mm, pose_ok False, released True, at_rest True, doneness 0.384: picked a) |
| stand_30_standing_size | stand | bolt:standing | M30 | size | decoy bolt | eval | 0/2 | 2.4 | 433/454 | 0 | 62 | - | s62: dropped / not delivered (d 171.0 mm, pose_ok False, released True, at_rest True, doneness 0.465: picked a); s63: dropped / not delivered (d 162.2 mm, pose_ok False, released True, at_rest True, doneness 0.663: picked a) |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 94.0 | 309/332 | 0 | 30 | - | - |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | P1 public shape, no decoy | public | 1/1 | 93.6 | 330 | 0 | 31 | - | - |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 105.0 | 157/143 | 0 | 53 | - | - |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | P1 public shape, no decoy | public | 1/1 | 105.5 | 145 | 0 | 37 | - | - |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 106.2 | 133/142 | 0 | 54 | - | - |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | P1 public shape, no decoy | public | 1/1 | 106.8 | 132 | 0 | 28 | - | - |
| p1_washer_lying | tray | washer:lying | M33 | bare | P1 public shape, no decoy | eval | 2/2 | 105.9 | 139/142 | 0 | 34 | - | - |
| p1_washer_lying | tray | washer:lying | M33 | bare | P1 public shape, no decoy | public | 1/1 | 106.1 | 139 | 0 | 34 | - | - |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | decoy bolt | eval | 2/2 | 93.8 | 325/323 | 0 | 66 | - | - |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | decoy bolt | public | 1/1 | 93.9 | 324 | 0 | 64 | - | - |
| tray_b16_lying_rule_shorter | tray | bolt:lying | M16 vs M24 | rule | 'shorter' | eval | 2/2 | 104.8 | 143/161 | 0 | 34 | - | - |
| tray_b16_lying_size | tray | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 105.0 | 139/161 | 0 | 40 | - | - |
| tray_b16_standing_size | tray | bolt:standing | M16 | size | decoy bolt | eval | 2/2 | 105.4 | 138/154 | 0 | 20 | - | - |
| tray_b24_leaning_size | tray | bolt:leaning | M24 | size | decoy bolt | eval | 2/2 | 93.4 | 325/345 | 0 | 140 | - | - |
| tray_b24_lying_size | tray | bolt:lying | M24 | size | decoy bolt | eval | 2/2 | 105.0 | 141/160 | 0 | 30 | - | - |
| tray_b24_standing_size | tray | bolt:standing | M24 | size | decoy bolt | eval | 2/2 | 105.5 | 134/155 | 0 | 25 | - | - |
| tray_b30_leaning_size | tray | bolt:leaning | M30 | size | decoy bolt | eval | 1/2 | 46.1 | 363/588 | 0 | 69 | - | s43: grasp missed (part barely moved (doneness 0.0, d 318.1 mm, Fmax 68.9 N): planned, picked nothi) |
| tray_b30_lying_rule_larger | tray | bolt:lying | M30 vs M16 | rule | 'larger' | eval | 2/2 | 104.7 | 145/163 | 0 | 35 | - | - |
| tray_b30_lying_size | tray | bolt:lying | M30 | size | decoy bolt | eval | 2/2 | 104.6 | 143/167 | 0 | 28 | - | - |
| tray_b30_standing_size | tray | bolt:standing | M30 | size | decoy bolt | eval | 2/2 | 98.3 | 198/287 | 0 | 265! | - | - |
| tray_n24_lying_size | tray | nut:lying | M24 nut | size | decoy nut | eval | 2/2 | 104.2 | 145/172 | 0 | 43 | - | - |
| tray_n24_on_edge_size | tray | nut:on_edge | M24 nut | size | decoy nut | eval | 2/2 | 93.4 | 337/333 | 0 | 60 | - | - |
| tray_n30_lying_size | tray | nut:lying | M30 nut | size | decoy nut | eval | 1/2 | 52.5 | 149/582 | 0 | 46 | - | s59: size misread (nut_m30 not among the survey's parts; same-shape parts read: nut_m36, nut_m24) |
| tray_n30_on_edge_size | tray | nut:on_edge | M30 nut | size | decoy nut | eval | 2/2 | 93.8 | 339/313 | 0 | 43 | - | - |
| tray_n36_lying_size | tray | nut:lying | M36 nut | size | decoy nut | eval | 2/2 | 104.1 | 153/167 | 0 | 38 | - | - |
| tray_n36_on_edge_size | tray | nut:on_edge | M36 nut | size | decoy nut | eval | 2/2 | 91.4 | 386/386 | 0 | 278! | - | - |
| tray_w33_lying_rule | tray | washer:lying | M33 vs M20 washer | rule | decoy M20 washer | eval | 2/2 | 105.5 | 138/152 | 0 | 33 | - | - |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | decoy bolt | eval | 0/2 | 7.5 | 282/316 | 0 | 46 | - | s66: parse wrong (parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tray')]); s67: parse wrong (parsed 1 goals [('nut', 'tray')], true [('bolt', 'tray'), ('nut', 'tray')]) |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | decoy bolt | public | 0/1 | 7.5 | 282 | 0 | 47 | - | s68: parse wrong (parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tray')]) |
| tray2_b30_w33_standing | tray2 | bolt:standing+washer:lying | M30 bolt + M33 washer | bare | no decoy | eval | 0/2 | 7.5 | 282/281 | 0 | 34 | - | s58: parse wrong (parsed 1 goals [('washer', 'tray')], true [('bolt', 'tray'), ('washer', 'tray')]); s59: parse wrong (parsed 1 goals [('washer', 'tray')], true [('bolt', 'tray'), ('washer', 'tray')]) |
| tray2_n24_n36 | tray2 | nut_a:on_edge+nut_b:lying | M24 + M36 nut | size | two nuts | eval | 2/2 | 86.5 | 537/541 | 0 | 332! | - | - |
| washer_hole_16 | washer_hole | washer:lying | M33 over M16 hole | size | no decoy | eval | 1/2 | 48.2 | None/138 | 0 | 33 | - | s38: error (KeyError: 'bolt') |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | no decoy | eval | 0/2 | 3.2 | 819/1200 | 0 | 33 | - | s72: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: phantom ex); s73: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: phantom ex) |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | no decoy | public | 0/1 | 3.2 | 757 | 0 | 39 | - | s74: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: phantom ex) |
| washer_hole_30 | washer_hole | washer:lying | M33 over M30 hole | size | no decoy | eval | 1/2 | 49.4 | 145/1200 | 0 | 34 | - | s57: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m30 (+ parse: phantom ex) |
| washer_hole_30_rule | washer_hole | washer:lying | M33 vs M20 washer | rule | decoy M20 washer | eval | 2/2 | 93.4 | 137/157 | 0 | 35 | - | - |
