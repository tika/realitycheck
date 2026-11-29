# Coverage matrix: per cell x profile (natalie/cand-0157: stand + leaning cells @ 8917903 (GPU); other cells @ fe30246 (CPU, complete))

| cell | goal | start pose | size | wording | variant | prof | ok/n | mean score | steps | stops | Fmax N | route | failure categories |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolts2 | bolt16:leaning+bolt24:lying | M16 + M24 bolts | size | two bolts, no decoy | eval | 2/2 | 74.2 | 926/885 | 0 | 64 | other -> rc_v1 | - |
| bolts2_16_30_lying_lying | bolts2 | bolt16:lying+bolt30:lying | M16 + M30 bolts | size | two bolts, no decoy | eval | 1/2 | 40.5 | 1007/1039 | 0 | 30 | other -> rc_v1 | s39: error (policy raised and held: step 1027: ValueError: no safe approach path [at insert_) |
| bolts2_16_30_lying_lying | bolts2 | bolt16:lying+bolt30:lying | M16 + M30 bolts | size | two bolts, no decoy | public | 1/1 | 73.4 | 1008 | 0 | 28 | other -> rc_v1 | - |
| bolts2_24_30_standing_lying | bolts2 | bolt24:standing+bolt30:lying | M24 + M30 bolts | size | two bolts, no decoy | eval | 1/2 | 39.3 | 1157/701 | 0 | 63 | other -> rc_v1 | s57: pose misread (g0: policy saw lying, engine start pose standing [1/2 met]) |
| bore_16_leaning_size | bore | bolt:leaning | M16 | size | decoy bolt | eval | 2/2 | 80.1 | 351/337 | 0 | 25 | bore -> rc_v1 | - |
| bore_16_lying_pos | bore | bolt:lying | M16 vs M24 | pos | 'nearer the tray/robot' | eval | 2/2 | 83.8 | 338/349 | 0 | 31 | bore -> rc_v1 | - |
| bore_16_lying_rule_smaller | bore | bolt:lying | M16 vs M24 | rule | 'smaller' | eval | 2/2 | 83.7 | 338/364 | 0 | 31 | bore -> rc_v1 | - |
| bore_16_lying_size | bore | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 84.8 | 343/386 | 0 | 32 | bore -> rc_v1 | - |
| bore_16_lying_size | bore | bolt:lying | M16 | size | decoy bolt | public | 1/1 | 86.6 | 355 | 0 | 34 | bore -> rc_v1 | - |
| bore_16_standing_size | bore | bolt:standing | M16 | size | decoy bolt | eval | 0/2 | 0.0 | 160/185 | 0 | 0 | bore -> rc_v1 | s66: plan declined (goal 0: insertion declined (standing insertion requires tipping and reacquiring ); s67: plan declined (goal 0: insertion declined (standing insertion requires tipping and reacquiring ) |
| bore_24_leaning_rule_shorter | bore | bolt:leaning | M24 vs M30 | rule | 'shorter' | eval | 0/2 | 1.6 | 621/637 | 0 | 69 | bore -> rc_v1 | s4: pose misread (policy saw lying, engine start pose leaning (+ router family bore, true other: s); s5: insertion missed / not seated (d 52.9 mm, pose_ok False, released True, at_rest True (+ router family bore, tru) |
| bore_24_leaning_size | bore | bolt:leaning | M24 | size | decoy bolt | eval | 2/2 | 78.4 | 438/421 | 0 | 48 | bore -> rc_v1 | - |
| bore_24_lying_pos | bore | bolt:lying | M24 vs M30 | pos | 'nearer the tray/robot' | eval | 2/2 | 85.5 | 420/416 | 0 | 64 | bore -> rc_v1 | - |
| bore_24_lying_size | bore | bolt:lying | M24 | size | decoy bolt | eval | 2/2 | 82.6 | 432/461 | 0 | 64 | bore -> rc_v1 | - |
| bore_24_lying_size | bore | bolt:lying | M24 | size | decoy bolt | public | 1/1 | 75.2 | 436 | 0 | 34 | bore -> rc_v1 | - |
| bore_24_standing_rule_longer | bore | bolt:standing | M24 vs M16 | rule | 'longer' | eval | 1/2 | 39.8 | 423/758 | 0 | 64 | bore -> rc_v1 | s8: grasp missed (part barely moved (doneness 0.03, d 370.6 mm, Fmax 1.0 N): planned, picked nothi) |
| bore_24_standing_size | bore | bolt:standing | M24 | size | decoy bolt | eval | 2/2 | 79.7 | 707/764 | 0 | 64 | bore -> rc_v1 | - |
| bore_30_leaning_size | bore | bolt:leaning | M30 | size | decoy bolt | eval | 2/2 | 79.0 | 431/434 | 0 | 5 | bore -> rc_v1 | - |
| bore_30_lying_bare | bore | bolt:lying | M30 | bare | no decoy | eval | 2/2 | 76.7 | 419/400 | 0 | 14 | bore -> rc_v1 | - |
| bore_30_lying_rule_larger | bore | bolt:lying | M30 vs M24 | rule | 'larger' | eval | 2/2 | 82.6 | 407/433 | 0 | 9 | bore -> rc_v1 | - |
| bore_30_lying_size | bore | bolt:lying | M30 | size | decoy bolt | eval | 2/2 | 78.4 | 396/477 | 0 | 15 | bore -> rc_v1 | - |
| bore_30_lying_size | bore | bolt:lying | M30 | size | decoy bolt | public | 1/1 | 74.0 | 430 | 0 | 15 | bore -> rc_v1 | - |
| bore_30_standing_size | bore | bolt:standing | M30 | size | decoy bolt | eval | 1/2 | 39.5 | 424/772 | 0 | 13 | bore -> rc_v1 | s16: grasp missed (part barely moved (doneness 0.041, d 375.8 mm, Fmax 1.4 N): planned, picked noth) |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 1/2 | 42.4 | 674/725 | 0 | 27 | fixture -> rc_v1 | s53: grasp missed (g0: part barely moved (doneness 0.0, d 191.5 mm, Fmax 27.4 N): planned, picked n) |
| p2_leaning_lying_rule | fixture | bolt:leaning+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 75.8 | 680 | 0 | 111 | fixture -> rc_v1 | - |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 1/2 | 37.9 | 812/860 | 0 | 120 | fixture -> rc_v1 | s68: wrong part (g0: bolt in wrong seat hex_m36 [0/2 met] (+ router family fixture, true other: s) |
| p2_leaning_on_edge_rule | fixture | bolt:leaning+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 0/1 | 8.7 | 865 | 0 | 62 | fixture -> rc_v1 | s70: insertion missed / not seated (g0: d 66.1 mm, pose_ok False, released True, at_rest True [1/2 met] (+ router fa) |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | P2 public shape | eval | 1/2 | 42.9 | 757/927 | 0 | 31 | fixture -> rc_v1 | s63: grasp missed (g1: part barely moved (doneness 0.149, d 149.2 mm, Fmax 31.4 N): planned, picked) |
| p2_lying_lying_pos | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | pos | P2 public shape | public | 1/1 | 75.8 | 881 | 0 | 30 | fixture -> rc_v1 | - |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 1/2 | 38.6 | 525/879 | 0 | 29 | fixture -> rc_v1 | s0: grasp missed (g0: part barely moved (doneness 0.0, d 338.6 mm, Fmax 27.0 N): planned, picked n) |
| p2_lying_lying_rule | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 76.0 | 758 | 0 | 30 | fixture -> rc_v1 | - |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 1/2 | 38.6 | 520/879 | 0 | 29 | fixture -> rc_v1 | s0: grasp missed (g0: part barely moved (doneness 0.0, d 338.6 mm, Fmax 26.9 N): planned, picked n) |
| p2_lying_lying_shorter | fixture | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 76.0 | 758 | 0 | 30 | fixture -> rc_v1 | - |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | eval | 1/2 | 41.0 | 941/964 | 0 | 34 | fixture -> rc_v1 | s44: plan declined (goal 1: nut on edge, set-down declined (no safe on-edge nut tipping path) [1/2 m) |
| p2_lying_on_edge_rule | fixture | bolt:lying+nut:on_edge | M16 bolt + M30 nut (decoy M24) | rule | P2 public shape | public | 1/1 | 74.9 | 790 | 0 | 32 | fixture -> rc_v1 | - |
| p2like_24_24_larger_standing | fixture | bolt:standing+nut:on_edge | M24 bolt + M24 nut (decoy M16) | rule | P2 shape, 'larger', standing bolt | eval | 0/2 | 3.8 | 490/885 | 0 | 62 | fixture -> rc_v1 | s28: grasp missed (g0: part barely moved (doneness 0.0, d 298.0 mm, Fmax 13.6 N): planned, picked n); s29: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met] (+ router f) |
| p2like_30_36_larger | fixture | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | rule | P2 shape, 'larger', M36 nut | eval | 2/2 | 76.4 | 879/844 | 0 | 15 | fixture -> rc_v1 | - |
| mixed_bore24_washer16 | mixed | bolt:lying+washer:lying | M24 bolt + washer over M16 hole | size | bore + washer over another hole | eval | 0/2 | 9.6 | 908/949 | 0 | 61 | stack -> lean_stack | s28: route wrong (routed stack -> lean_stack, true family other -> rc_v1); s29: route wrong (routed stack -> lean_stack, true family other -> rc_v1) |
| mixed_bore30_nut24tray | mixed | bolt:standing+nut:on_edge | M30 bolt hole + M24 nut tray | size | bore + nut to tray | eval | 1/2 | 40.2 | 772/1177 | 0 | 59 | other -> rc_v1 | s0: grasp missed (g0: part barely moved (doneness 0.0, d 331.9 mm, Fmax 56.9 N): planned, picked n) |
| mixed_pocket36_washer_tray | mixed | nut:lying+washer:lying | M36 nut pocket + washer tray | size | pocket + washer to tray | eval | 0/2 | 8.2 | 1125/719 | 0 | 118 | m36 -> rc_v1 | s44: parse wrong (parsed 3 goals [('nut', 'pocket'), ('nut', 'tray'), ('nut', 'tray')], true [('nu); s45: unknown (g0: d 93.4 mm, pose_ok False, released True, at_rest True; phase hold; last note) |
| mixed_stand24_pocket30 | mixed | bolt:lying+nut:lying | M24 bolt stand + M30 nut pocket | size | stand + pocket | eval | 1/2 | 43.0 | 672/733 | 0 | 60 | other -> rc_v1 | s57: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray goals): w) |
| nuts2_24_36_lying_lying | nuts2 | nut24:lying+nut36:lying | M24 + M36 nuts | size | two nuts, no decoy | eval | 2/2 | 81.5 | 485/476 | 0 | 17 | m36 -> rc_v1 | - |
| nuts2_30_36_on_edge_lying | nuts2 | nut30:on_edge+nut36:lying | M30 + M36 nuts | size | two nuts, no decoy | eval | 0/2 | 7.5 | 739/448 | 0 | 42 | m36 -> rc_v1 | s8: nut tipping failed (g0: nut started on_edge [1/2 met]); s9: grasp missed (g0: part barely moved (doneness 0.0, d 411.2 mm, Fmax 16.3 N): planned, picked n) |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | eval | 1/2 | 42.2 | 653/902 | 0 | 77 | pair -> rc_v1 | s48: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]) |
| pair_16_24_leaning_lying | pair | bolt:leaning+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | public | 1/1 | 82.3 | 691 | 0 | 23 | pair -> rc_v1 | - |
| pair_16_24_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M24 nut (decoy M24) | size | decoy bolt | eval | 2/2 | 76.2 | 934/645 | 0 | 30 | pair -> rc_v1 | - |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | decoy bolt | eval | 1/2 | 42.4 | 692/799 | 0 | 32 | pair -> rc_v1 | s0: grasp missed (g1: part barely moved (doneness 0.0, d 351.6 mm, Fmax 31.7 N): planned, picked n) |
| pair_16_30_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M30 nut (decoy M24) | size | decoy bolt | public | 1/1 | 79.5 | 774 | 0 | 28 | pair -> rc_v1 | - |
| pair_16_36_lying_lying | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | decoy bolt | eval | 1/2 | 41.9 | 618/870 | 0 | 253! | m36 -> rc_v1 | s75: grasp missed (goal 1: grasp missed (opening 1.00) [1/2 met]) |
| pair_16_36_lying_lying_nb | pair | bolt:lying+nut:lying | M16 bolt + M36 nut (decoy M24) | size | decoy bolt, ordered | eval | 2/2 | 75.8 | 635/661 | 0 | 36 | m36 -> rc_v1 | - |
| pair_16_36_lying_on_edge | pair | bolt:lying+nut:on_edge | M16 bolt + M36 nut (decoy M24) | size | decoy bolt | eval | 1/2 | 41.1 | 660/1019 | 0 | 33 | m36 -> rc_v1 | s18: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]) |
| pair_24_24_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 78.8 | 730/737 | 0 | 65 | pair -> rc_v1 | - |
| pair_24_24_lying_on_edge | pair | bolt:lying+nut:on_edge | M24 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 73.8 | 929/980 | 0 | 64 | pair -> rc_v1 | - |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 76.5 | 910/878 | 0 | 19 | pair -> rc_v1 | - |
| pair_24_30_leaning_on_edge | pair | bolt:leaning+nut:on_edge | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | public | 0/1 | 7.5 | 664 | 0 | 13 | pair -> rc_v1 | s78: plan declined (silent: g1: never attempted (no plan / skip note for policy goal 1), policy held) |
| pair_24_30_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 74.9 | 761/702 | 0 | 65 | pair -> rc_v1 | - |
| pair_24_30_lying_lying_ord | pair | bolt:lying+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt, ordered | eval | 2/2 | 76.8 | 741/782 | 0 | 63 | pair -> rc_v1 | - |
| pair_24_30_standing_lying | pair | bolt:standing+nut:lying | M24 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 76.3 | 1009/1052 | 0 | 62 | pair -> rc_v1 | - |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 78.9 | 762/731 | 0 | 64 | m36 -> rc_v1 | - |
| pair_24_36_lying_lying | pair | bolt:lying+nut:lying | M24 bolt + M36 nut (decoy M16) | size | decoy bolt | public | 1/1 | 76.0 | 692 | 0 | 62 | m36 -> rc_v1 | - |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 73.1 | 803/865 | 0 | 16 | pair -> rc_v1 | - |
| pair_30_24_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M24 nut (decoy M16) | size | decoy bolt | public | 1/1 | 71.7 | 709 | 0 | 26 | pair -> rc_v1 | - |
| pair_30_30_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 73.4 | 761/972 | 0 | 14 | pair -> rc_v1 | - |
| pair_30_30_standing_on_edge | pair | bolt:standing+nut:on_edge | M30 bolt + M30 nut (decoy M16) | size | decoy bolt | eval | 0/2 | 7.5 | 917/1193 | 0 | 16 | pair -> rc_v1 | s70: grasp missed (g1: part barely moved (doneness 0.0, d 368.0 mm, Fmax 16.4 N): planned, picked n); s71: nut tipping failed (g1: nut started on_edge [1/2 met]) |
| pair_30_36_leaning_lying | pair | bolt:leaning+nut:lying | M30 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 75.1 | 681/677 | 0 | 83 | m36 -> rc_v1 | - |
| pair_30_36_lying_lying | pair | bolt:lying+nut:lying | M30 bolt + M36 nut (decoy M16) | size | decoy bolt | eval | 2/2 | 77.5 | 680/855 | 0 | 14 | m36 -> rc_v1 | - |
| pocket_24_lying_rule_smaller | pocket | nut:lying | M24 vs M36 nut | rule | 'smaller' | eval | 2/2 | 93.8 | 194/230 | 0 | 16 | pocket -> rc_v1 | - |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | decoy nut | eval | 2/2 | 92.7 | 196/231 | 0 | 17 | pocket -> rc_v1 | - |
| pocket_24_lying_size | pocket | nut:lying | M24 nut | size | decoy nut | public | 1/1 | 87.2 | 197 | 0 | 15 | pocket -> rc_v1 | - |
| pocket_24_on_edge_size | pocket | nut:on_edge | M24 nut | size | decoy nut | eval | 0/2 | 0.0 | 194/275 | 0 | 13 | pocket -> rc_v1 | s26: plan declined (silent: the goal never attempted (no plan / skip note for policy goal 0), policy); s27: plan declined (silent: the goal never attempted (no plan / skip note for policy goal 0), policy) |
| pocket_30_lying_pos | pocket | nut:lying | M30 vs M24 nut | pos | 'nearer the tray/robot' | eval | 2/2 | 85.0 | 198/186 | 0 | 12 | pocket -> rc_v1 | - |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | decoy nut | eval | 2/2 | 90.6 | 191/225 | 0 | 12 | pocket -> rc_v1 | - |
| pocket_30_lying_size | pocket | nut:lying | M30 nut | size | decoy nut | public | 1/1 | 91.4 | 192 | 0 | 12 | pocket -> rc_v1 | - |
| pocket_30_on_edge_bare | pocket | nut:on_edge | M30 nut | bare | no decoy | eval | 2/2 | 89.4 | 388/387 | 0 | 12 | pocket -> rc_v1 | - |
| pocket_30_on_edge_size | pocket | nut:on_edge | M30 nut | size | decoy nut | eval | 1/2 | 45.4 | 466/399 | 0 | 41 | pocket -> rc_v1 | s44: nut tipping failed (nut started on_edge (+ router family pocket, true other: same owner rc_v1)) |
| pocket_36_lying_rule_larger | pocket | nut:lying | M36 vs M30 nut | rule | 'larger' | eval | 2/2 | 91.0 | 200/226 | 0 | 12 | pocket -> rc_v1 | - |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | decoy nut | eval | 2/2 | 92.8 | 191/229 | 0 | 15 | m36 -> rc_v1 | - |
| pocket_36_lying_size | pocket | nut:lying | M36 nut | size | decoy nut | public | 1/1 | 85.0 | 190 | 0 | 15 | m36 -> rc_v1 | - |
| pocket_36_on_edge_size | pocket | nut:on_edge | M36 nut | size | decoy nut | eval | 1/2 | 47.1 | 402/481 | 0 | 14 | m36 -> rc_v1 | s65: nut tipping failed (nut started on_edge) |
| ring_24_standing_bare | ring | bolt:standing+washer:lying | M24 | bare | no decoy | eval | 2/2 | 98.7 | 180/178 | 0 | 60 | ring -> rc_v1 | - |
| ring_24_standing_decoy_standing | ring | bolt:standing+washer:lying+decoy:standing | M24 vs M30 (both standing) | size | decoy bolt also standing | eval | 2/2 | 86.0 | 174/210 | 0 | 51 | ring -> rc_v1 | - |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt lying | eval | 2/2 | 88.5 | 184/204 | 0 | 51 | ring -> rc_v1 | - |
| ring_24_standing_size | ring | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt lying | public | 1/1 | 102.3 | 181 | 0 | 52 | ring -> rc_v1 | - |
| ring_30_standing_bare | ring | bolt:standing+washer:lying | M30 | bare | no decoy | eval | 2/2 | 99.7 | 173/175 | 0 | 62 | ring -> rc_v1 | - |
| ring_30_standing_nut_decoy | ring | bolt:standing+washer:lying | M30 + M30 nut | size | nut on the table (decoy) | eval | 1/2 | 50.2 | 214/206 | 0 | 50 | ring -> rc_v1 | s0: grasp missed (goal 0: washer not in the hand after the second pick, skipping) |
| ring_30_standing_rule_larger | ring | bolt:standing+washer:lying | M30 vs M24 | rule | 'larger', decoy M24 lying | eval | 2/2 | 92.9 | 178/206 | 0 | 50 | ring -> rc_v1 | - |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt lying | eval | 1/2 | 51.4 | 176/257 | 0 | 49 | ring -> rc_v1 | s47: grasp missed (goal 0: washer not in the hand after the second pick, skipping) |
| ring_30_standing_size | ring | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt lying | public | 1/1 | 99.4 | 178 | 0 | 49 | ring -> rc_v1 | - |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | decoy bolt | eval | 2/2 | 75.5 | 805/763 | 0 | 47 | stack -> lean_stack | - |
| stack_24_leaning_size | stack | bolt:leaning+washer:lying | M24 vs M16 | size | decoy bolt | public | 1/1 | 74.7 | 793 | 0 | 32 | stack -> lean_stack | - |
| stack_24_lying_rule_smaller | stack | bolt:lying+washer:lying | M24 vs M30 | rule | 'smaller', decoy M30 | eval | 2/2 | 74.9 | 716/775 | 0 | 63 | stack -> lean_stack | - |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt | eval | 2/2 | 75.1 | 703/771 | 0 | 62 | stack -> lean_stack | - |
| stack_24_lying_size | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt | public | 1/1 | 75.8 | 710 | 0 | 62 | stack -> lean_stack | - |
| stack_24_lying_unordered | stack | bolt:lying+washer:lying | M24 vs M16 | size | decoy bolt, unordered | eval | 2/2 | 75.8 | 705/760 | 0 | 63 | stack -> lean_stack | - |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt | eval | 2/2 | 75.4 | 1003/1054 | 0 | 59 | stack -> lean_stack | - |
| stack_24_standing_size | stack | bolt:standing+washer:lying | M24 vs M16 | size | decoy bolt | public | 1/1 | 74.0 | 1003 | 0 | 89 | stack -> lean_stack | - |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | decoy bolt | eval | 1/2 | 39.9 | 804/760 | 0 | 65 | stack -> lean_stack | s42: stack/ring specialist failed (lean_stack: g0: d 400.0 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| stack_30_leaning_size | stack | bolt:leaning+washer:lying | M30 vs M16 | size | decoy bolt | public | 1/1 | 74.4 | 796 | 0 | 64 | stack -> lean_stack | - |
| stack_30_lying_rule_larger | stack | bolt:lying+washer:lying | M30 vs M24 | rule | 'larger', decoy M24 | eval | 0/2 | 5.3 | 689/829 | 0 | 52 | stack -> lean_stack | s26: stack/ring specialist failed (lean_stack: g1: d 346.5 mm, pose_ok False, released True, at_rest True [1/2 met]); s27: stack/ring specialist failed (lean_stack: g0: d 211.8 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | decoy bolt | eval | 1/2 | 42.3 | 728/512 | 0 | 53 | stack -> lean_stack | s51: stack/ring specialist failed (lean_stack: g1: d 572.9 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| stack_30_lying_size | stack | bolt:lying+washer:lying | M30 vs M16 | size | decoy bolt | public | 1/1 | 75.8 | 737 | 0 | 53 | stack -> lean_stack | - |
| stack_30_standing_bare | stack | bolt:standing+washer:lying | M30 | bare | no decoy | eval | 1/2 | 41.5 | 719/1012 | 0 | 84 | stack -> lean_stack | s4: stack/ring specialist failed (lean_stack: g1: d 412.6 mm, pose_ok False, released False, at_rest True [1/2 met) |
| stack_30_standing_size | stack | bolt:standing+washer:lying | M30 vs M16 | size | decoy bolt | eval | 1/2 | 36.8 | 1021/742 | 0 | 48 | stack -> lean_stack | s1: stack/ring specialist failed (lean_stack: g0: d 5.6 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| stand_16_leaning_rule_smaller | stand | bolt:leaning | M16 vs M30 | rule | 'smaller' | eval | 0/3 | 0.0 | 60/60/60 | 0 | 0 | stand -> rc_v1 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s42: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can) |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | decoy bolt | eval | 0/2 | 0.0 | 60/167 | 0 | 0 | stand -> rc_v1 | s24: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s25: part not found (goal 0: wrist search found nothing, skipping) |
| stand_16_leaning_size | stand | bolt:leaning | M16 | size | decoy bolt | public | 0/1 | 0.0 | 60 | 0 | 0 | stand -> rc_v1 | s26: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can) |
| stand_16_lying_rule_shorter | stand | bolt:lying | M16 vs M24 | rule | 'shorter' | eval | 3/3 | 93.9 | 323/313/332 | 0 | 30 | stand -> rc_v1 | - |
| stand_16_lying_rule_smaller | stand | bolt:lying | M16 vs M30 | rule | 'smaller' | eval | 1/3 | 31.5 | 313/218/193 | 0 | 62 | stand -> rc_v1 | s11: grasp missed (part barely moved (doneness 0.0, d 627.5 mm, Fmax 62.3 N): planned, picked nothi); s12: grasp missed (part barely moved (doneness 0.0, d 353.8 mm, Fmax 28.0 N): planned, picked nothi) |
| stand_16_lying_size | stand | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 94.2 | 324/311 | 0 | 31 | stand -> rc_v1 | - |
| stand_16_lying_size | stand | bolt:lying | M16 | size | decoy bolt | public | 1/1 | 94.9 | 303 | 0 | 30 | stand -> rc_v1 | - |
| stand_16_standing_bare | stand | bolt:standing | M16 | bare | no decoy | eval | 2/2 | 99.7 | 217/216 | 0 | 279! | stand -> rc_v1 | - |
| stand_16_standing_pos_robot | stand | bolt:standing | M16 vs M30 | pos | 'nearer the robot' | eval | 3/3 | 99.6 | 177/276/213 | 0 | 182! | stand -> rc_v1 | - |
| stand_16_standing_pos_tray | stand | bolt:standing | M16 vs M24 | pos | 'nearer the tray' | eval | 2/3 | 66.2 | 435/174/212 | 0 | 349! | stand -> rc_v1 | s44: wrong part (decoy decoy in tray) |
| stand_16_standing_rule_smaller | stand | bolt:standing | M16 vs M24 | rule | 'smaller' | eval | 3/3 | 100.8 | 212/214/178 | 0 | 193! | stand -> rc_v1 | - |
| stand_16_standing_size | stand | bolt:standing | M16 | size | decoy bolt | eval | 2/2 | 97.5 | 279/227 | 0 | 246! | stand -> rc_v1 | - |
| stand_24_leaning_pos_robot | stand | bolt:leaning | M24 vs M30 | pos | 'nearer the robot' | eval | 0/3 | 0.0 | 60/61/60 | 0 | 0 | stand -> rc_v1 | s32: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s33: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can) |
| stand_24_leaning_rule_larger | stand | bolt:leaning | M24 vs M16 | rule | 'larger' | eval | 0/3 | 0.0 | 60/259/206 | 0 | 28 | stand -> rc_v1 | s38: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s39: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held); s40: error (policy raised and held: step 143: ValueError: no safe head-down turn after lift ) |
| stand_24_leaning_rule_shorter | stand | bolt:leaning | M24 vs M30 | rule | 'shorter' | eval | 0/3 | 0.0 | 61/422/426 | 0 | 75 | stand -> rc_v1 | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s15: wrong part (decoy decoy in tray); s16: wrong part (decoy decoy in tray) |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | decoy bolt | eval | 0/2 | 0.0 | 60/61 | 0 | 0 | stand -> rc_v1 | s0: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s1: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can) |
| stand_24_leaning_size | stand | bolt:leaning | M24 | size | decoy bolt | public | 0/1 | 0.0 | 61 | 0 | 0 | stand -> rc_v1 | s2: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can) |
| stand_24_lying_pos | stand | bolt:lying | M24 vs M16 | pos | 'nearer the tray/robot' | eval | 2/3 | 62.6 | 327/60/324 | 0 | 29 | stand -> rc_v1 | s75: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and tip_xyz for ) |
| stand_24_lying_size | stand | bolt:lying | M24 | size | decoy bolt | eval | 2/2 | 93.3 | 329/345 | 0 | 33 | stand -> rc_v1 | - |
| stand_24_lying_size | stand | bolt:lying | M24 | size | decoy bolt | public | 1/1 | 93.6 | 331 | 0 | 30 | stand -> rc_v1 | - |
| stand_24_standing_rule_larger | stand | bolt:standing | M24 vs M16 | rule | 'larger' | eval | 2/3 | 61.4 | 155/236/177 | 0 | 120 | stand -> rc_v1 | s62: grasp missed (no contact at all (Fmax 0.2 N): planned, never touched the part, held) |
| stand_24_standing_rule_shorter | stand | bolt:standing | M24 vs M30 | rule | 'shorter' | eval | 2/3 | 67.5 | 181/210/60 | 0 | 64 | stand -> rc_v1 | s18: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and tip_xyz for ) |
| stand_24_standing_size | stand | bolt:standing | M24 | size | decoy bolt | eval | 2/2 | 87.7 | 201/207 | 0 | 98 | stand -> rc_v1 | - |
| stand_24_standing_size | stand | bolt:standing | M24 | size | decoy bolt | public | 1/1 | 100.8 | 200 | 0 | 73 | stand -> rc_v1 | - |
| stand_30_leaning_pos_tray | stand | bolt:leaning | M30 vs M24 | pos | 'nearer the tray' | eval | 0/3 | 0.0 | 60/60/198 | 0 | 30 | stand -> rc_v1 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s42: pose misread (policy saw lying, engine start pose leaning) |
| stand_30_leaning_rule_longer | stand | bolt:leaning | M30 vs M24 | rule | 'longer' | eval | 0/3 | 0.0 | 60/61/167 | 0 | 0 | stand -> rc_v1 | s28: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s29: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can); s30: part not found (goal 0: wrist search found nothing, skipping) |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | decoy bolt | eval | 0/2 | 0.0 | 198/60 | 0 | 102 | stand -> rc_v1 | s6: pose misread (policy saw lying, engine start pose leaning); s7: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can) |
| stand_30_leaning_size | stand | bolt:leaning | M30 | size | decoy bolt | public | 0/1 | 0.0 | 61 | 0 | 0 | stand -> rc_v1 | s8: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can) |
| stand_30_lying_bare | stand | bolt:lying | M30 | bare | no decoy | eval | 2/2 | 93.7 | 332/325 | 0 | 34 | stand -> rc_v1 | - |
| stand_30_lying_pos_robot | stand | bolt:lying | M30 vs M16 | pos | 'nearer the robot' | eval | 3/3 | 93.6 | 318/325/347 | 0 | 30 | stand -> rc_v1 | - |
| stand_30_lying_rule_larger | stand | bolt:lying | M30 vs M16 | rule | 'larger' | eval | 2/3 | 61.7 | 325/439/435 | 0 | 33 | stand -> rc_v1 | s74: dropped / not delivered (d 210.6 mm, pose_ok False, released True, at_rest True, doneness 0.449: picked a) |
| stand_30_lying_rule_longer | stand | bolt:lying | M30 vs M24 | rule | 'longer' | eval | 3/3 | 93.6 | 313/360/322 | 0 | 30 | stand -> rc_v1 | - |
| stand_30_lying_size | stand | bolt:lying | M30 | size | decoy bolt | eval | 2/2 | 93.8 | 316/341 | 0 | 28 | stand -> rc_v1 | - |
| stand_30_lying_size | stand | bolt:lying | M30 | size | decoy bolt | public | 1/1 | 93.5 | 333 | 0 | 33 | stand -> rc_v1 | - |
| stand_30_standing_rule_longer | stand | bolt:standing | M30 vs M16 | rule | 'longer' | eval | 1/3 | 33.8 | 205/192/229 | 0 | 113 | stand -> rc_v1 | s26: pose misread (policy saw lying, engine start pose standing); s28: grasp missed (part barely moved (doneness 0.0, d 424.1 mm, Fmax 68.7 N): planned, picked nothi) |
| stand_30_standing_size | stand | bolt:standing | M30 | size | decoy bolt | eval | 1/2 | 51.9 | 163/160 | 0 | 20 | stand -> rc_v1 | s63: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held) |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 97.1 | 243/277 | 0 | 62 | tray -> rc_v1 | - |
| p1_bolt_leaning | tray | bolt:leaning | M30 | bare | P1 public shape, no decoy | public | 1/1 | 95.9 | 282 | 0 | 153! | tray -> rc_v1 | - |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 101.0 | 216/181 | 0 | 79 | tray -> rc_v1 | - |
| p1_bolt_lying | tray | bolt:lying | M30 | bare | P1 public shape, no decoy | public | 1/1 | 102.5 | 179 | 0 | 59 | tray -> rc_v1 | - |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | P1 public shape, no decoy | eval | 2/2 | 96.3 | 265/281 | 0 | 183! | tray -> rc_v1 | - |
| p1_bolt_standing | tray | bolt:standing | M30 | bare | P1 public shape, no decoy | public | 1/1 | 96.6 | 268 | 0 | 44 | tray -> rc_v1 | - |
| p1_washer_lying | tray | washer:lying | M33 | bare | P1 public shape, no decoy | eval | 2/2 | 98.6 | 303/182 | 0 | 217! | tray -> rc_v1 | - |
| p1_washer_lying | tray | washer:lying | M33 | bare | P1 public shape, no decoy | public | 1/1 | 94.8 | 304 | 0 | 194! | tray -> rc_v1 | - |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | decoy bolt | eval | 1/2 | 47.5 | 300/282 | 0 | 249! | tray -> rc_v1 | s53: grasp missed (part barely moved (doneness 0.0, d 174.2 mm, Fmax 59.6 N): planned, picked nothi) |
| tray_b16_leaning_size | tray | bolt:leaning | M16 | size | decoy bolt | public | 0/1 | 0.0 | 234 | 0 | 96 | tray -> rc_v1 | s54: grasp missed (part barely moved (doneness 0.0, d 175.1 mm, Fmax 95.6 N): planned, picked nothi) |
| tray_b16_lying_rule_shorter | tray | bolt:lying | M16 vs M24 | rule | 'shorter' | eval | 2/2 | 102.1 | 180/188 | 0 | 57 | tray -> rc_v1 | - |
| tray_b16_lying_size | tray | bolt:lying | M16 | size | decoy bolt | eval | 2/2 | 101.8 | 162/217 | 0 | 64 | tray -> rc_v1 | - |
| tray_b16_standing_size | tray | bolt:standing | M16 | size | decoy bolt | eval | 2/2 | 94.1 | 306/333 | 0 | 165! | tray -> rc_v1 | - |
| tray_b24_leaning_size | tray | bolt:leaning | M24 | size | decoy bolt | eval | 1/2 | 48.2 | 462/270 | 0 | 96 | tray -> rc_v1 | s12: grasp missed (part barely moved (doneness 0.0, d 185.9 mm, Fmax 95.5 N): planned, picked nothi) |
| tray_b24_lying_size | tray | bolt:lying | M24 | size | decoy bolt | eval | 2/2 | 101.7 | 184/194 | 0 | 54 | tray -> rc_v1 | - |
| tray_b24_standing_size | tray | bolt:standing | M24 | size | decoy bolt | eval | 2/2 | 94.0 | 316/329 | 0 | 204! | tray -> rc_v1 | - |
| tray_b30_leaning_size | tray | bolt:leaning | M30 | size | decoy bolt | eval | 2/2 | 97.7 | 238/262 | 0 | 93 | tray -> rc_v1 | - |
| tray_b30_lying_rule_larger | tray | bolt:lying | M30 vs M16 | rule | 'larger' | eval | 2/2 | 101.2 | 190/201 | 0 | 56 | tray -> rc_v1 | - |
| tray_b30_lying_size | tray | bolt:lying | M30 | size | decoy bolt | eval | 2/2 | 102.5 | 164/194 | 0 | 62 | tray -> rc_v1 | - |
| tray_b30_standing_size | tray | bolt:standing | M30 | size | decoy bolt | eval | 2/2 | 95.8 | 280/287 | 0 | 45 | tray -> rc_v1 | - |
| tray_n24_lying_size | tray | nut:lying | M24 nut | size | decoy nut | eval | 2/2 | 99.4 | 241/203 | 0 | 65 | tray -> rc_v1 | - |
| tray_n24_on_edge_size | tray | nut:on_edge | M24 nut | size | decoy nut | eval | 0/2 | 0.5 | 549/445 | 0 | 127 | tray -> rc_v1 | s26: grasp missed (goal 0: grasp missed (opening 1.00)); s27: wrong part (decoy decoy in tray) |
| tray_n30_lying_size | tray | nut:lying | M30 nut | size | decoy nut | eval | 1/2 | 48.1 | 277/884 | 0 | 119 | tray -> rc_v1 | s59: grasp missed (part barely moved (doneness 0.0, d 520.7 mm, Fmax 59.7 N): planned, picked nothi) |
| tray_n30_on_edge_size | tray | nut:on_edge | M30 nut | size | decoy nut | eval | 1/2 | 51.2 | 401/180 | 0 | 60 | tray -> rc_v1 | s12: grasp missed (part barely moved (doneness 0.0, d 311.9 mm, Fmax 60.4 N): planned, picked nothi) |
| tray_n36_lying_size | tray | nut:lying | M36 nut | size | decoy nut | eval | 2/2 | 96.5 | 261/281 | 0 | 139 | tray -> rc_v1 | - |
| tray_n36_on_edge_size | tray | nut:on_edge | M36 nut | size | decoy nut | eval | 2/2 | 98.5 | 216/256 | 0 | 97 | tray -> rc_v1 | - |
| tray_w33_lying_rule | tray | washer:lying | M33 vs M20 washer | rule | decoy M20 washer | eval | 2/2 | 94.8 | 293/316 | 0 | 208! | tray -> rc_v1 | - |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | decoy bolt | eval | 2/2 | 83.5 | 667/665 | 0 | 217! | other -> rc_v1, tray -> rc_v1 | - |
| tray2_b24_n30 | tray2 | bolt:lying+nut:lying | M24 bolt + M30 nut | size | decoy bolt | public | 1/1 | 83.0 | 687 | 0 | 78 | tray -> rc_v1 | - |
| tray2_b30_w33_standing | tray2 | bolt:standing+washer:lying | M30 bolt + M33 washer | bare | no decoy | eval | 2/2 | 80.7 | 753/869 | 0 | 219! | other -> rc_v1, tray -> rc_v1 | - |
| tray2_n24_n36 | tray2 | nut_a:on_edge+nut_b:lying | M24 + M36 nut | size | two nuts | eval | 2/2 | 82.6 | 705/713 | 0 | 238! | tray -> rc_v1 | - |
| washer_hole_16 | washer_hole | washer:lying | M33 over M16 hole | size | no decoy | eval | 1/2 | 37.6 | 357/190 | 0 | 42 | other -> rc_v1 | s38: insertion missed / not seated (d 7.0 mm, pose_ok False, released True, at_rest True) |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | no decoy | eval | 1/2 | 46.3 | 186/340 | 0 | 42 | other -> rc_v1 | s73: insertion missed / not seated (d 6.1 mm, pose_ok False, released True, at_rest True) |
| washer_hole_24 | washer_hole | washer:lying | M33 over M24 hole | size | no decoy | public | 1/1 | 92.7 | 185 | 0 | 42 | other -> rc_v1 | - |
| washer_hole_30 | washer_hole | washer:lying | M33 over M30 hole | size | no decoy | eval | 0/2 | 4.2 | 365/352 | 0 | 42 | other -> rc_v1 | s56: insertion missed / not seated (d 5.4 mm, pose_ok False, released True, at_rest True); s57: insertion missed / not seated (d 7.2 mm, pose_ok False, released True, at_rest True) |
| washer_hole_30_rule | washer_hole | washer:lying | M33 vs M20 washer | rule | decoy M20 washer | eval | 1/2 | 40.8 | 356/219 | 0 | 43 | other -> rc_v1 | s78: insertion missed / not seated (d 5.5 mm, pose_ok False, released True, at_rest True) |
