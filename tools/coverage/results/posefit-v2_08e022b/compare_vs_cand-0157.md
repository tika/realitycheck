# Coverage: cand-0157 vs posefit-v2 (329 common starts)

| cell | start pose | wording | prof | cand-0157 ok/n | mean | posefit-v2 ok/n | mean | d mean | cand-0157 failures | posefit-v2 failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolt16:leaning+bolt24:lying | size | eval | 2/2 | 74.2 | 0/2 | 4.7 | -69.5 | - | s68: time out (g0: d 87.3 mm, pose_ok False, released False, at_rest True [1/2 met]); s69: time out (g0: d 85.1 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| bolts2_16_30_lying_lying | bolt16:lying+bolt30:lying | size | eval | 1/2 | 40.5 | 1/2 | 37.2 | -3.4 | s39: error (policy raised and held: step 1027: ValueError: no safe approach path [) | s38: time out (g0: d 369.7 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| bolts2_16_30_lying_lying | bolt16:lying+bolt30:lying | size | public | 1/1 | 73.4 | 0/1 | 7.5 | -65.9 | - | s40: wrong part (g1: bolt_b in wrong seat bore_m24 [1/2 met] (survey read the parts as:) |
| bolts2_24_30_standing_lying | bolt24:standing+bolt30:lying | size | eval | 1/2 | 39.3 | 1/2 | 45.1 | +5.9 | s57: pose misread (g0: policy saw lying, engine start pose standing [1/2 met]) | s57: time out (g0: d 122.9 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| bore_16_leaning_size | bolt:leaning | size | eval | 2/2 | 80.1 | 2/2 | 88.5 | +8.4 | - | - |
| bore_16_lying_pos | bolt:lying | pos | eval | 2/2 | 83.8 | 2/2 | 96.3 | +12.5 | - | - |
| bore_16_lying_rule_smaller | bolt:lying | rule | eval | 2/2 | 83.7 | 2/2 | 94.3 | +10.6 | - | - |
| bore_16_lying_size | bolt:lying | size | eval | 2/2 | 84.8 | 2/2 | 89.3 | +4.6 | - | - |
| bore_16_lying_size | bolt:lying | size | public | 1/1 | 86.6 | 1/1 | 82.9 | -3.7 | - | - |
| bore_16_standing_size | bolt:standing | size | eval | 0/2 | 0.0 | 2/2 | 83.2 | +83.2 | s66: plan declined (goal 0: insertion declined (standing insertion requires tipping and re); s67: plan declined (goal 0: insertion declined (standing insertion requires tipping and re) | - |
| bore_24_leaning_rule_shorter | bolt:leaning | rule | eval | 0/2 | 1.6 | 2/2 | 82.5 | +81.0 | s4: pose misread (policy saw lying, engine start pose leaning (+ router family bore, tru); s5: insertion missed / not seated (d 52.9 mm, pose_ok False, released True, at_rest True (+ router family) | - |
| bore_24_leaning_size | bolt:leaning | size | eval | 2/2 | 78.4 | 2/2 | 83.8 | +5.4 | - | - |
| bore_24_lying_pos | bolt:lying | pos | eval | 2/2 | 85.5 | 2/2 | 88.3 | +2.8 | - | - |
| bore_24_lying_size | bolt:lying | size | eval | 2/2 | 82.6 | 2/2 | 93.8 | +11.3 | - | - |
| bore_24_lying_size | bolt:lying | size | public | 1/1 | 75.2 | 1/1 | 101.1 | +25.9 | - | - |
| bore_24_standing_rule_longer | bolt:standing | rule | eval | 1/2 | 39.8 | 2/2 | 83.0 | +43.2 | s8: grasp missed (part barely moved (doneness 0.03, d 370.6 mm, Fmax 1.0 N): planned, pi) | - |
| bore_24_standing_size | bolt:standing | size | eval | 2/2 | 79.7 | 2/2 | 81.5 | +1.8 | - | - |
| bore_30_leaning_size | bolt:leaning | size | eval | 2/2 | 79.0 | 2/2 | 77.3 | -1.7 | - | - |
| bore_30_lying_bare | bolt:lying | bare | eval | 2/2 | 76.7 | 2/2 | 85.8 | +9.2 | - | - |
| bore_30_lying_rule_larger | bolt:lying | rule | eval | 2/2 | 82.6 | 2/2 | 83.2 | +0.7 | - | - |
| bore_30_lying_size | bolt:lying | size | eval | 2/2 | 78.4 | 2/2 | 99.8 | +21.3 | - | - |
| bore_30_lying_size | bolt:lying | size | public | 1/1 | 74.0 | 1/1 | 90.6 | +16.6 | - | - |
| bore_30_standing_size | bolt:standing | size | eval | 1/2 | 39.5 | 1/2 | 40.8 | +1.3 | s16: grasp missed (part barely moved (doneness 0.041, d 375.8 mm, Fmax 1.4 N): planned, p) | s17: size misread (bolt_m30x100 not among the survey's parts; same-shape parts read: bolt) |
| mixed_bore24_washer16 | bolt:lying+washer:lying | size | eval | 0/2 | 9.6 | 2/2 | 75.7 | +66.1 | s28: route wrong (routed stack -> lean_stack, true family other -> rc_v1); s29: route wrong (routed stack -> lean_stack, true family other -> rc_v1) | - |
| mixed_bore30_nut24tray | bolt:standing+nut:on_edge | size | eval | 1/2 | 40.2 | 1/2 | 37.2 | -3.0 | s0: grasp missed (g0: part barely moved (doneness 0.0, d 331.9 mm, Fmax 56.9 N): planned) | s1: time out (g0: d 108.8 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| mixed_pocket36_washer_tray | nut:lying+washer:lying | size | eval | 0/2 | 8.2 | 2/2 | 89.8 | +81.6 | s44: parse wrong (parsed 3 goals [('nut', 'pocket'), ('nut', 'tray'), ('nut', 'tray')], ); s45: unknown (g0: d 93.4 mm, pose_ok False, released True, at_rest True; phase hold;) | - |
| mixed_stand24_pocket30 | bolt:lying+nut:lying | size | eval | 1/2 | 43.0 | 2/2 | 79.9 | +37.0 | s57: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | - |
| nuts2_24_36_lying_lying | nut24:lying+nut36:lying | size | eval | 2/2 | 81.5 | 2/2 | 79.9 | -1.6 | - | - |
| nuts2_30_36_on_edge_lying | nut30:on_edge+nut36:lying | size | eval | 0/2 | 7.5 | 0/2 | 8.6 | +1.1 | s8: nut tipping failed (g0: nut started on_edge [1/2 met]); s9: grasp missed (g0: part barely moved (doneness 0.0, d 411.2 mm, Fmax 16.3 N): planned) | s8: insertion missed / not seated (g1: d 7.1 mm, pose_ok False, released True, at_rest True [1/2 met]); s9: parse wrong (parsed 1 goals [('nut', 'pocket')], true [('nut', 'pocket'), ('nut', ') |
| p1_bolt_leaning | bolt:leaning | bare | eval | 2/2 | 97.1 | 2/2 | 94.0 | -3.0 | - | - |
| p1_bolt_leaning | bolt:leaning | bare | public | 1/1 | 95.9 | 1/1 | 93.6 | -2.3 | - | - |
| p1_bolt_lying | bolt:lying | bare | eval | 2/2 | 101.0 | 2/2 | 105.0 | +4.0 | - | - |
| p1_bolt_lying | bolt:lying | bare | public | 1/1 | 102.5 | 1/1 | 105.5 | +3.0 | - | - |
| p1_bolt_standing | bolt:standing | bare | eval | 2/2 | 96.3 | 2/2 | 106.2 | +9.9 | - | - |
| p1_bolt_standing | bolt:standing | bare | public | 1/1 | 96.6 | 1/1 | 106.8 | +10.2 | - | - |
| p1_washer_lying | washer:lying | bare | eval | 2/2 | 98.6 | 2/2 | 105.9 | +7.4 | - | - |
| p1_washer_lying | washer:lying | bare | public | 1/1 | 94.8 | 1/1 | 106.1 | +11.3 | - | - |
| p2_leaning_lying_rule | bolt:leaning+nut:lying | rule | eval | 1/2 | 42.4 | 0/2 | 0.9 | -41.5 | s53: grasp missed (g0: part barely moved (doneness 0.0, d 191.5 mm, Fmax 27.4 N): planned) | s52: time out (g0: d 86.2 mm, pose_ok False, released False, at_rest True [0/2 met]); s53: time out (g0: d 88.7 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| p2_leaning_lying_rule | bolt:leaning+nut:lying | rule | public | 1/1 | 75.8 | 1/1 | 78.7 | +2.9 | - | - |
| p2_leaning_on_edge_rule | bolt:leaning+nut:on_edge | rule | eval | 1/2 | 37.9 | 0/2 | 4.2 | -33.7 | s68: wrong part (g0: bolt in wrong seat hex_m36 [0/2 met] (+ router family fixture, tru) | s68: pose misread (g0: policy saw lying, engine start pose leaning [1/2 met]); s69: time out (g0: d 87.0 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| p2_leaning_on_edge_rule | bolt:leaning+nut:on_edge | rule | public | 0/1 | 8.7 | 0/1 | 9.0 | +0.3 | s70: insertion missed / not seated (g0: d 66.1 mm, pose_ok False, released True, at_rest True [1/2 met] (+) | s70: insertion missed / not seated (g1: d 73.8 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| p2_lying_lying_pos | bolt:lying+nut:lying | pos | eval | 1/2 | 42.9 | 2/2 | 85.7 | +42.8 | s63: grasp missed (g1: part barely moved (doneness 0.149, d 149.2 mm, Fmax 31.4 N): plann) | - |
| p2_lying_lying_pos | bolt:lying+nut:lying | pos | public | 1/1 | 75.8 | 1/1 | 76.3 | +0.5 | - | - |
| p2_lying_lying_rule | bolt:lying+nut:lying | rule | eval | 1/2 | 38.6 | 2/2 | 83.2 | +44.6 | s0: grasp missed (g0: part barely moved (doneness 0.0, d 338.6 mm, Fmax 27.0 N): planned) | - |
| p2_lying_lying_rule | bolt:lying+nut:lying | rule | public | 1/1 | 76.0 | 1/1 | 88.6 | +12.6 | - | - |
| p2_lying_lying_shorter | bolt:lying+nut:lying | rule | eval | 1/2 | 38.6 | 2/2 | 83.2 | +44.6 | s0: grasp missed (g0: part barely moved (doneness 0.0, d 338.6 mm, Fmax 26.9 N): planned) | - |
| p2_lying_lying_shorter | bolt:lying+nut:lying | rule | public | 1/1 | 76.0 | 1/1 | 88.6 | +12.6 | - | - |
| p2_lying_on_edge_rule | bolt:lying+nut:on_edge | rule | eval | 1/2 | 41.0 | 2/2 | 78.8 | +37.8 | s44: plan declined (goal 1: nut on edge, set-down declined (no safe on-edge nut tipping pa) | - |
| p2_lying_on_edge_rule | bolt:lying+nut:on_edge | rule | public | 1/1 | 74.9 | 1/1 | 78.5 | +3.6 | - | - |
| p2like_24_24_larger_standing | bolt:standing+nut:on_edge | rule | eval | 0/2 | 3.8 | 2/2 | 78.8 | +75.1 | s28: grasp missed (g0: part barely moved (doneness 0.0, d 298.0 mm, Fmax 13.6 N): planned); s29: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met] () | - |
| p2like_30_36_larger | bolt:lying+nut:lying | rule | eval | 2/2 | 76.4 | 2/2 | 84.9 | +8.5 | - | - |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | eval | 1/2 | 42.2 | 2/2 | 81.8 | +39.6 | s48: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]) | - |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | public | 1/1 | 82.3 | 1/1 | 75.6 | -6.7 | - | - |
| pair_16_24_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 76.2 | 2/2 | 86.0 | +9.8 | - | - |
| pair_16_30_lying_lying | bolt:lying+nut:lying | size | eval | 1/2 | 42.4 | 2/2 | 83.6 | +41.2 | s0: grasp missed (g1: part barely moved (doneness 0.0, d 351.6 mm, Fmax 31.7 N): planned) | - |
| pair_16_30_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 79.5 | 1/1 | 81.1 | +1.6 | - | - |
| pair_16_36_lying_lying | bolt:lying+nut:lying | size | eval | 1/2 | 41.9 | 2/2 | 85.2 | +43.4 | s75: grasp missed (goal 1: grasp missed (opening 1.00) [1/2 met]) | - |
| pair_16_36_lying_lying_nb | bolt:lying+nut:lying | size | eval | 2/2 | 75.8 | 1/2 | 50.4 | -25.4 | - | s47: insertion missed / not seated (g0: d 5.0 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| pair_16_36_lying_on_edge | bolt:lying+nut:on_edge | size | eval | 1/2 | 41.1 | 1/2 | 43.1 | +2.0 | s18: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]) | s19: insertion missed / not seated (g1: d 7.7 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| pair_24_24_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 78.8 | 2/2 | 88.7 | +9.9 | - | - |
| pair_24_24_lying_on_edge | bolt:lying+nut:on_edge | size | eval | 2/2 | 73.8 | 1/2 | 46.2 | -27.5 | - | s23: insertion missed / not seated (g1: d 4.3 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | eval | 2/2 | 76.5 | 2/2 | 78.5 | +2.0 | - | - |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | public | 0/1 | 7.5 | 1/1 | 76.4 | +68.9 | s78: plan declined (silent: g1: never attempted (no plan / skip note for policy goal 1), p) | - |
| pair_24_30_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 74.9 | 2/2 | 77.9 | +3.0 | - | - |
| pair_24_30_lying_lying_ord | bolt:lying+nut:lying | size | eval | 2/2 | 76.8 | 2/2 | 83.2 | +6.4 | - | - |
| pair_24_30_standing_lying | bolt:standing+nut:lying | size | eval | 2/2 | 76.3 | 2/2 | 79.5 | +3.2 | - | - |
| pair_24_36_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 78.9 | 2/2 | 80.2 | +1.3 | - | - |
| pair_24_36_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 76.0 | 1/1 | 87.3 | +11.3 | - | - |
| pair_30_24_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 73.1 | 2/2 | 88.2 | +15.1 | - | - |
| pair_30_24_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 71.7 | 1/1 | 73.1 | +1.4 | - | - |
| pair_30_30_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 73.4 | 2/2 | 81.9 | +8.5 | - | - |
| pair_30_30_standing_on_edge | bolt:standing+nut:on_edge | size | eval | 0/2 | 7.5 | 1/2 | 42.4 | +34.9 | s70: pose misread (g1: policy saw standing, engine start pose on_edge [1/2 met]); s71: nut tipping failed (g1: nut started on_edge [1/2 met]) | s71: size misread (g0: bolt_m30x100 not among the survey's parts; same-shape parts read: ) |
| pair_30_36_leaning_lying | bolt:leaning+nut:lying | size | eval | 2/2 | 75.1 | 2/2 | 73.5 | -1.5 | - | - |
| pair_30_36_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 77.5 | 2/2 | 85.8 | +8.4 | - | - |
| pocket_24_lying_rule_smaller | nut:lying | rule | eval | 2/2 | 93.8 | 2/2 | 105.2 | +11.4 | - | - |
| pocket_24_lying_size | nut:lying | size | eval | 2/2 | 92.7 | 2/2 | 93.7 | +1.0 | - | - |
| pocket_24_lying_size | nut:lying | size | public | 1/1 | 87.2 | 1/1 | 105.8 | +18.6 | - | - |
| pocket_24_on_edge_size | nut:on_edge | size | eval | 0/2 | 0.0 | 0/2 | 4.2 | +4.2 | s26: plan declined (silent: the goal never attempted (no plan / skip note for policy goal ); s27: plan declined (silent: the goal never attempted (no plan / skip note for policy goal ) | s26: insertion missed / not seated (d 6.7 mm, pose_ok False, released True, at_rest True); s27: insertion missed / not seated (d 4.7 mm, pose_ok False, released True, at_rest True) |
| pocket_30_lying_pos | nut:lying | pos | eval | 2/2 | 85.0 | 2/2 | 101.8 | +16.8 | - | - |
| pocket_30_lying_size | nut:lying | size | eval | 2/2 | 90.6 | 1/2 | 42.7 | -47.9 | - | s11: size misread (nut_m30 not among the survey's parts; same-shape parts read: nut_m36, ) |
| pocket_30_lying_size | nut:lying | size | public | 1/1 | 91.4 | 1/1 | 103.7 | +12.3 | - | - |
| pocket_30_on_edge_bare | nut:on_edge | bare | eval | 2/2 | 89.4 | 2/2 | 81.3 | -8.1 | - | - |
| pocket_30_on_edge_size | nut:on_edge | size | eval | 1/2 | 45.4 | 1/2 | 44.9 | -0.5 | s44: nut tipping failed (nut started on_edge (+ router family pocket, true other: same owner rc) | s45: wrong part (nut in wrong seat hex_m36 (survey read the parts as: nut_m36 on_edge () |
| pocket_36_lying_rule_larger | nut:lying | rule | eval | 2/2 | 91.0 | 2/2 | 104.0 | +13.0 | - | - |
| pocket_36_lying_size | nut:lying | size | eval | 2/2 | 92.8 | 2/2 | 95.5 | +2.6 | - | - |
| pocket_36_lying_size | nut:lying | size | public | 1/1 | 85.0 | 1/1 | 86.4 | +1.4 | - | - |
| pocket_36_on_edge_size | nut:on_edge | size | eval | 1/2 | 47.1 | 2/2 | 84.2 | +37.1 | s65: nut tipping failed (nut started on_edge) | - |
| ring_24_standing_bare | bolt:standing+washer:lying | bare | eval | 2/2 | 98.7 | 0/2 | 0.0 | -98.7 | - | s30: parse wrong (parsed 0 goals [], true [('washer', None)]); s31: parse wrong (parsed 0 goals [], true [('washer', None)]) |
| ring_24_standing_decoy_standing | bolt:standing+washer:lying+decoy:standing | size | eval | 2/2 | 86.0 | 0/2 | 0.6 | -85.5 | - | s66: wrong part (washer aimed at bolt_m30x100, the goal bolt is bolt_m24x70); s67: wrong part (washer aimed at bolt_m30x100, the goal bolt is bolt_m24x70) |
| ring_24_standing_size | bolt:standing+washer:lying | size | eval | 2/2 | 88.5 | 2/2 | 99.6 | +11.0 | - | - |
| ring_24_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 102.3 | 1/1 | 96.2 | -6.1 | - | - |
| ring_30_standing_bare | bolt:standing+washer:lying | bare | eval | 2/2 | 99.7 | 1/2 | 42.1 | -57.6 | - | s10: parse wrong (parsed 0 goals [], true [('washer', None)]) |
| ring_30_standing_nut_decoy | bolt:standing+washer:lying | size | eval | 1/2 | 50.2 | 2/2 | 99.9 | +49.7 | s0: grasp missed (goal 0: washer not in the hand after the second pick, skipping) | - |
| ring_30_standing_rule_larger | bolt:standing+washer:lying | rule | eval | 2/2 | 92.9 | 1/2 | 44.4 | -48.6 | - | s76: wrong part (washer aimed at bolt_m24x70, the goal bolt is bolt_m30x100) |
| ring_30_standing_size | bolt:standing+washer:lying | size | eval | 1/2 | 51.4 | 2/2 | 83.1 | +31.7 | s47: grasp missed (goal 0: washer not in the hand after the second pick, skipping) | - |
| ring_30_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 99.4 | 1/1 | 84.2 | -15.2 | - | - |
| stack_24_leaning_size | bolt:leaning+washer:lying | size | eval | 2/2 | 75.5 | 1/2 | 45.2 | -30.3 | - | s45: time out (g1: d 119.8 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| stack_24_leaning_size | bolt:leaning+washer:lying | size | public | 1/1 | 74.7 | 0/1 | 0.0 | -74.7 | - | s46: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) |
| stack_24_lying_rule_smaller | bolt:lying+washer:lying | rule | eval | 2/2 | 74.9 | 0/2 | 0.3 | -74.6 | - | s72: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h); s73: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) |
| stack_24_lying_size | bolt:lying+washer:lying | size | eval | 2/2 | 75.1 | 1/2 | 45.2 | -29.8 | - | s55: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) |
| stack_24_lying_size | bolt:lying+washer:lying | size | public | 1/1 | 75.8 | 1/1 | 81.2 | +5.4 | - | - |
| stack_24_lying_unordered | bolt:lying+washer:lying | size | eval | 2/2 | 75.8 | 2/2 | 93.1 | +17.2 | - | - |
| stack_24_standing_size | bolt:standing+washer:lying | size | eval | 2/2 | 75.4 | 1/2 | 40.4 | -35.1 | - | s53: insertion missed / not seated (g0: d 9.7 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| stack_24_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 74.0 | 1/1 | 78.3 | +4.3 | - | - |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | eval | 1/2 | 39.9 | 2/2 | 78.5 | +38.6 | s42: stack/ring specialist failed (lean_stack: g0: d 400.0 mm, pose_ok False, released True, at_rest True) | - |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | public | 1/1 | 74.4 | 1/1 | 78.4 | +4.0 | - | - |
| stack_30_lying_rule_larger | bolt:lying+washer:lying | rule | eval | 0/2 | 5.3 | 0/2 | 0.5 | -4.8 | s26: stack/ring specialist failed (lean_stack: g1: d 346.5 mm, pose_ok False, released True, at_rest True); s27: stack/ring specialist failed (lean_stack: g0: d 211.8 mm, pose_ok False, released True, at_rest True) | s26: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h); s27: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) |
| stack_30_lying_size | bolt:lying+washer:lying | size | eval | 1/2 | 42.3 | 1/2 | 46.4 | +4.1 | s51: stack/ring specialist failed (lean_stack: g1: d 572.9 mm, pose_ok False, released True, at_rest True) | s51: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) |
| stack_30_lying_size | bolt:lying+washer:lying | size | public | 1/1 | 75.8 | 1/1 | 74.5 | -1.3 | - | - |
| stack_30_standing_bare | bolt:standing+washer:lying | bare | eval | 1/2 | 41.5 | 0/2 | 0.0 | -41.5 | s4: stack/ring specialist failed (lean_stack: g1: d 412.6 mm, pose_ok False, released False, at_rest Tru) | s4: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h); s5: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) |
| stack_30_standing_size | bolt:standing+washer:lying | size | eval | 1/2 | 36.8 | 2/2 | 74.7 | +37.8 | s1: stack/ring specialist failed (lean_stack: g0: d 5.6 mm, pose_ok False, released True, at_rest True [) | - |
| stand_16_leaning_rule_smaller | bolt:leaning | rule | eval | 0/3 | 0.0 | 3/3 | 87.4 | +87.4 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | - |
| stand_16_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 2/2 | 89.5 | +89.5 | s24: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s25: part not found (goal 0: wrist search found nothing, skipping) | - |
| stand_16_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 1/1 | 87.6 | +87.6 | s26: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | - |
| stand_16_lying_rule_shorter | bolt:lying | rule | eval | 3/3 | 93.9 | 3/3 | 95.2 | +1.3 | - | - |
| stand_16_lying_rule_smaller | bolt:lying | rule | eval | 1/3 | 31.5 | 3/3 | 93.3 | +61.9 | s11: grasp missed (part barely moved (doneness 0.0, d 627.5 mm, Fmax 62.3 N): planned, pi); s12: grasp missed (part barely moved (doneness 0.0, d 353.8 mm, Fmax 28.0 N): planned, pi) | - |
| stand_16_lying_size | bolt:lying | size | eval | 2/2 | 94.2 | 2/2 | 95.8 | +1.5 | - | - |
| stand_16_lying_size | bolt:lying | size | public | 1/1 | 94.9 | 1/1 | 89.7 | -5.2 | - | - |
| stand_16_standing_bare | bolt:standing | bare | eval | 2/2 | 99.7 | 2/2 | 105.3 | +5.6 | - | - |
| stand_16_standing_pos_robot | bolt:standing | pos | eval | 3/3 | 99.6 | 3/3 | 105.4 | +5.8 | - | - |
| stand_16_standing_pos_tray | bolt:standing | pos | eval | 2/3 | 66.2 | 3/3 | 105.3 | +39.1 | s44: wrong part (decoy decoy in tray) | - |
| stand_16_standing_rule_smaller | bolt:standing | rule | eval | 3/3 | 100.8 | 3/3 | 104.7 | +3.9 | - | - |
| stand_16_standing_size | bolt:standing | size | eval | 2/2 | 97.5 | 2/2 | 104.7 | +7.2 | - | - |
| stand_24_leaning_pos_robot | bolt:leaning | pos | eval | 0/3 | 0.0 | 3/3 | 90.0 | +90.0 | s32: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s33: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | - |
| stand_24_leaning_rule_larger | bolt:leaning | rule | eval | 0/3 | 0.0 | 3/3 | 88.0 | +88.0 | s38: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s39: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held); s40: error (policy raised and held: step 143: ValueError: no safe head-down turn a) | - |
| stand_24_leaning_rule_shorter | bolt:leaning | rule | eval | 0/3 | 0.0 | 3/3 | 83.8 | +83.8 | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s15: wrong part (decoy decoy in tray); s16: wrong part (decoy decoy in tray) | - |
| stand_24_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 1/2 | 44.6 | +44.6 | s0: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s1: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s1: wrong part (decoy decoy in tray) |
| stand_24_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 1/1 | 88.6 | +88.6 | s2: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | - |
| stand_24_lying_pos | bolt:lying | pos | eval | 2/3 | 62.6 | 3/3 | 92.0 | +29.5 | s75: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) | - |
| stand_24_lying_size | bolt:lying | size | eval | 2/2 | 93.3 | 2/2 | 93.8 | +0.5 | - | - |
| stand_24_lying_size | bolt:lying | size | public | 1/1 | 93.6 | 1/1 | 96.1 | +2.5 | - | - |
| stand_24_standing_rule_larger | bolt:standing | rule | eval | 2/3 | 61.4 | 3/3 | 105.2 | +43.8 | s62: grasp missed (no contact at all (Fmax 0.2 N): planned, never touched the part, held) | - |
| stand_24_standing_rule_shorter | bolt:standing | rule | eval | 2/3 | 67.5 | 3/3 | 104.9 | +37.4 | s18: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) | - |
| stand_24_standing_size | bolt:standing | size | eval | 2/2 | 87.7 | 2/2 | 104.5 | +16.9 | - | - |
| stand_24_standing_size | bolt:standing | size | public | 1/1 | 100.8 | 1/1 | 105.7 | +4.9 | - | - |
| stand_30_leaning_pos_tray | bolt:leaning | pos | eval | 0/3 | 0.0 | 2/3 | 58.6 | +58.6 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: pose misread (policy saw lying, engine start pose leaning) | s42: grasp missed (goal 0: grasp missed (posefit stage bolt_m30x100_1_stand_grasp failed)) |
| stand_30_leaning_rule_longer | bolt:leaning | rule | eval | 0/3 | 0.0 | 3/3 | 90.0 | +90.0 | s28: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s29: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s30: part not found (goal 0: wrist search found nothing, skipping) | - |
| stand_30_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 2/2 | 88.3 | +88.3 | s6: pose misread (policy saw lying, engine start pose leaning); s7: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | - |
| stand_30_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 1/1 | 86.9 | +86.9 | s8: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | - |
| stand_30_lying_bare | bolt:lying | bare | eval | 2/2 | 93.7 | 2/2 | 94.8 | +1.1 | - | - |
| stand_30_lying_pos_robot | bolt:lying | pos | eval | 3/3 | 93.6 | 3/3 | 101.4 | +7.8 | - | - |
| stand_30_lying_rule_larger | bolt:lying | rule | eval | 2/3 | 61.7 | 3/3 | 97.0 | +35.3 | s74: dropped / not delivered (d 210.6 mm, pose_ok False, released True, at_rest True, doneness 0.449) | - |
| stand_30_lying_rule_longer | bolt:lying | rule | eval | 3/3 | 93.6 | 3/3 | 100.9 | +7.3 | - | - |
| stand_30_lying_size | bolt:lying | size | eval | 2/2 | 93.8 | 2/2 | 98.6 | +4.8 | - | - |
| stand_30_lying_size | bolt:lying | size | public | 1/1 | 93.5 | 1/1 | 100.0 | +6.5 | - | - |
| stand_30_standing_rule_longer | bolt:standing | rule | eval | 1/3 | 33.8 | 1/3 | 30.9 | -2.9 | s26: pose misread (policy saw lying, engine start pose standing); s28: grasp missed (part barely moved (doneness 0.0, d 424.1 mm, Fmax 68.7 N): planned, pi) | s26: dropped / not delivered (d 169.3 mm, pose_ok False, released True, at_rest True, doneness 0.551); s28: dropped / not delivered (d 202.2 mm, pose_ok False, released True, at_rest True, doneness 0.384) |
| stand_30_standing_size | bolt:standing | size | eval | 1/2 | 51.9 | 0/2 | 2.4 | -49.5 | s63: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held) | s62: dropped / not delivered (d 171.0 mm, pose_ok False, released True, at_rest True, doneness 0.465); s63: dropped / not delivered (d 162.2 mm, pose_ok False, released True, at_rest True, doneness 0.663) |
| tray2_b24_n30 | bolt:lying+nut:lying | size | eval | 2/2 | 83.5 | 0/2 | 7.5 | -76.0 | - | s66: parse wrong (parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tr); s67: parse wrong (parsed 1 goals [('nut', 'tray')], true [('bolt', 'tray'), ('nut', 'tra) |
| tray2_b24_n30 | bolt:lying+nut:lying | size | public | 1/1 | 83.0 | 0/1 | 7.5 | -75.5 | - | s68: parse wrong (parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tr) |
| tray2_b30_w33_standing | bolt:standing+washer:lying | bare | eval | 2/2 | 80.7 | 0/2 | 7.5 | -73.2 | - | s58: parse wrong (parsed 1 goals [('washer', 'tray')], true [('bolt', 'tray'), ('washer'); s59: parse wrong (parsed 1 goals [('washer', 'tray')], true [('bolt', 'tray'), ('washer') |
| tray2_n24_n36 | nut_a:on_edge+nut_b:lying | size | eval | 2/2 | 82.6 | 2/2 | 86.5 | +4.0 | - | - |
| tray_b16_leaning_size | bolt:leaning | size | eval | 1/2 | 47.5 | 2/2 | 93.8 | +46.3 | s53: grasp missed (part barely moved (doneness 0.0, d 174.2 mm, Fmax 59.6 N): planned, pi) | - |
| tray_b16_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 1/1 | 93.9 | +93.9 | s54: grasp missed (part barely moved (doneness 0.0, d 175.1 mm, Fmax 95.6 N): planned, pi) | - |
| tray_b16_lying_rule_shorter | bolt:lying | rule | eval | 2/2 | 102.1 | 2/2 | 104.8 | +2.8 | - | - |
| tray_b16_lying_size | bolt:lying | size | eval | 2/2 | 101.8 | 2/2 | 105.0 | +3.2 | - | - |
| tray_b16_standing_size | bolt:standing | size | eval | 2/2 | 94.1 | 2/2 | 105.4 | +11.3 | - | - |
| tray_b24_leaning_size | bolt:leaning | size | eval | 1/2 | 48.2 | 2/2 | 93.4 | +45.2 | s12: grasp missed (part barely moved (doneness 0.0, d 185.9 mm, Fmax 95.5 N): planned, pi) | - |
| tray_b24_lying_size | bolt:lying | size | eval | 2/2 | 101.7 | 2/2 | 105.0 | +3.3 | - | - |
| tray_b24_standing_size | bolt:standing | size | eval | 2/2 | 94.0 | 2/2 | 105.5 | +11.5 | - | - |
| tray_b30_leaning_size | bolt:leaning | size | eval | 2/2 | 97.7 | 1/2 | 46.1 | -51.6 | - | s43: grasp missed (part barely moved (doneness 0.0, d 318.1 mm, Fmax 68.9 N): planned, pi) |
| tray_b30_lying_rule_larger | bolt:lying | rule | eval | 2/2 | 101.2 | 2/2 | 104.7 | +3.5 | - | - |
| tray_b30_lying_size | bolt:lying | size | eval | 2/2 | 102.5 | 2/2 | 104.6 | +2.1 | - | - |
| tray_b30_standing_size | bolt:standing | size | eval | 2/2 | 95.8 | 2/2 | 98.3 | +2.5 | - | - |
| tray_n24_lying_size | nut:lying | size | eval | 2/2 | 99.4 | 2/2 | 104.2 | +4.8 | - | - |
| tray_n24_on_edge_size | nut:on_edge | size | eval | 0/2 | 0.5 | 2/2 | 93.4 | +92.9 | s26: grasp missed (goal 0: grasp missed (opening 1.00)); s27: wrong part (decoy decoy in tray) | - |
| tray_n30_lying_size | nut:lying | size | eval | 1/2 | 48.1 | 1/2 | 52.5 | +4.4 | s59: grasp missed (part barely moved (doneness 0.0, d 520.7 mm, Fmax 59.7 N): planned, pi) | s59: size misread (nut_m30 not among the survey's parts; same-shape parts read: nut_m36, ) |
| tray_n30_on_edge_size | nut:on_edge | size | eval | 1/2 | 51.2 | 2/2 | 93.8 | +42.6 | s12: grasp missed (part barely moved (doneness 0.0, d 311.9 mm, Fmax 60.4 N): planned, pi) | - |
| tray_n36_lying_size | nut:lying | size | eval | 2/2 | 96.5 | 2/2 | 104.1 | +7.6 | - | - |
| tray_n36_on_edge_size | nut:on_edge | size | eval | 2/2 | 98.5 | 2/2 | 91.4 | -7.1 | - | - |
| tray_w33_lying_rule | washer:lying | rule | eval | 2/2 | 94.8 | 2/2 | 105.5 | +10.7 | - | - |
| washer_hole_16 | washer:lying | size | eval | 1/2 | 37.6 | 1/2 | 48.2 | +10.6 | s38: insertion missed / not seated (d 7.0 mm, pose_ok False, released True, at_rest True) | s38: error (KeyError: 'bolt') |
| washer_hole_24 | washer:lying | size | eval | 1/2 | 46.3 | 0/2 | 3.2 | -43.2 | s73: insertion missed / not seated (d 6.1 mm, pose_ok False, released True, at_rest True) | s72: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: ); s73: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: ) |
| washer_hole_24 | washer:lying | size | public | 1/1 | 92.7 | 0/1 | 3.2 | -89.5 | - | s74: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: ) |
| washer_hole_30 | washer:lying | size | eval | 0/2 | 4.2 | 1/2 | 49.4 | +45.1 | s56: insertion missed / not seated (d 5.4 mm, pose_ok False, released True, at_rest True); s57: insertion missed / not seated (d 7.2 mm, pose_ok False, released True, at_rest True) | s57: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m30 (+ parse: ) |
| washer_hole_30_rule | washer:lying | rule | eval | 1/2 | 40.8 | 2/2 | 93.4 | +52.7 | s78: insertion missed / not seated (d 5.5 mm, pose_ok False, released True, at_rest True) | - |

## Totals by goal type

| goal type | n | cand-0157 ok | cand-0157 mean | posefit-v2 ok | posefit-v2 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 7 | 5 | 54.5 | 2 | 25.9 | -28.6 |
| bore | 35 | 29 | 67.1 | 34 | 85.1 | +18.0 |
| fixture | 22 | 13 | 46.8 | 17 | 64.5 | +17.7 |
| mixed | 8 | 2 | 25.2 | 7 | 70.7 | +45.4 |
| nuts2 | 4 | 2 | 44.5 | 2 | 44.2 | -0.3 |
| pair | 41 | 34 | 64.4 | 37 | 74.8 | +10.4 |
| pocket | 23 | 19 | 74.7 | 19 | 78.7 | +4.0 |
| ring | 16 | 14 | 83.5 | 10 | 57.5 | -26.1 |
| stack | 25 | 19 | 58.4 | 14 | 46.4 | -12.0 |
| stand | 83 | 46 | 53.1 | 77 | 89.2 | +36.1 |
| tray | 49 | 42 | 84.2 | 47 | 97.0 | +12.8 |
| tray2 | 7 | 7 | 82.4 | 2 | 30.1 | -52.3 |
| washer_hole | 9 | 4 | 38.9 | 4 | 43.5 | +4.6 |

## Totals by goal type x start pose

| goal type x start pose | n | cand-0157 ok | cand-0157 mean | posefit-v2 ok | posefit-v2 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 2 | 2 | 74.2 | 0 | 4.7 | -69.5 |
| bolts2 / bolt16:lying+bolt30:lying | 3 | 2 | 51.5 | 1 | 27.3 | -24.2 |
| bolts2 / bolt24:standing+bolt30:lying | 2 | 1 | 39.3 | 1 | 45.1 | +5.9 |
| bore / bolt:leaning | 8 | 6 | 59.8 | 8 | 83.0 | +23.3 |
| bore / bolt:lying | 19 | 19 | 81.7 | 19 | 91.4 | +9.7 |
| bore / bolt:standing | 8 | 4 | 39.7 | 7 | 72.1 | +32.4 |
| fixture / bolt:leaning+nut:lying | 3 | 2 | 53.5 | 1 | 26.8 | -26.7 |
| fixture / bolt:leaning+nut:on_edge | 3 | 1 | 28.2 | 0 | 5.8 | -22.4 |
| fixture / bolt:lying+nut:lying | 11 | 8 | 56.5 | 11 | 84.3 | +27.9 |
| fixture / bolt:lying+nut:on_edge | 3 | 2 | 52.3 | 3 | 78.7 | +26.4 |
| fixture / bolt:standing+nut:on_edge | 2 | 0 | 3.8 | 2 | 78.8 | +75.1 |
| mixed / bolt:lying+nut:lying | 2 | 1 | 43.0 | 2 | 79.9 | +37.0 |
| mixed / bolt:lying+washer:lying | 2 | 0 | 9.6 | 2 | 75.7 | +66.1 |
| mixed / bolt:standing+nut:on_edge | 2 | 1 | 40.2 | 1 | 37.2 | -3.0 |
| mixed / nut:lying+washer:lying | 2 | 0 | 8.2 | 2 | 89.8 | +81.6 |
| nuts2 / nut24:lying+nut36:lying | 2 | 2 | 81.5 | 2 | 79.9 | -1.6 |
| nuts2 / nut30:on_edge+nut36:lying | 2 | 0 | 7.5 | 0 | 8.6 | +1.1 |
| pair / bolt:leaning+nut:lying | 5 | 4 | 63.4 | 5 | 77.3 | +13.9 |
| pair / bolt:leaning+nut:on_edge | 3 | 2 | 53.5 | 3 | 77.8 | +24.3 |
| pair / bolt:lying+nut:lying | 25 | 23 | 70.7 | 24 | 80.9 | +10.3 |
| pair / bolt:lying+nut:on_edge | 4 | 3 | 57.5 | 2 | 44.7 | -12.8 |
| pair / bolt:standing+nut:lying | 2 | 2 | 76.3 | 2 | 79.5 | +3.2 |
| pair / bolt:standing+nut:on_edge | 2 | 0 | 7.5 | 1 | 42.4 | +34.9 |
| pocket / nut:lying | 15 | 15 | 90.4 | 14 | 92.1 | +1.8 |
| pocket / nut:on_edge | 8 | 4 | 45.5 | 5 | 53.6 | +8.2 |
| ring / bolt:standing+washer:lying | 14 | 12 | 83.2 | 10 | 65.6 | -17.6 |
| ring / bolt:standing+washer:lying+decoy:standing | 2 | 2 | 86.0 | 0 | 0.6 | -85.5 |
| stack / bolt:leaning+washer:lying | 6 | 5 | 63.3 | 4 | 54.3 | -9.0 |
| stack / bolt:lying+washer:lying | 12 | 9 | 58.2 | 6 | 43.9 | -14.3 |
| stack / bolt:standing+washer:lying | 7 | 5 | 54.5 | 4 | 44.0 | -10.5 |
| stand / bolt:leaning | 27 | 0 | 0.0 | 25 | 81.5 | +81.5 |
| stand / bolt:lying | 29 | 25 | 80.8 | 29 | 96.3 | +15.5 |
| stand / bolt:standing | 27 | 21 | 76.4 | 23 | 89.2 | +12.8 |
| tray / bolt:leaning | 10 | 7 | 67.7 | 9 | 84.2 | +16.5 |
| tray / bolt:lying | 13 | 13 | 101.8 | 13 | 104.9 | +3.1 |
| tray / bolt:standing | 9 | 9 | 95.2 | 9 | 104.2 | +9.0 |
| tray / nut:lying | 6 | 5 | 81.3 | 5 | 87.0 | +5.6 |
| tray / nut:on_edge | 6 | 3 | 50.1 | 6 | 92.9 | +42.8 |
| tray / washer:lying | 5 | 5 | 96.3 | 5 | 105.8 | +9.5 |
| tray2 / bolt:lying+nut:lying | 3 | 3 | 83.3 | 0 | 7.5 | -75.8 |
| tray2 / bolt:standing+washer:lying | 2 | 2 | 80.7 | 0 | 7.5 | -73.2 |
| tray2 / nut_a:on_edge+nut_b:lying | 2 | 2 | 82.6 | 2 | 86.5 | +4.0 |
| washer_hole / washer:lying | 9 | 4 | 38.9 | 4 | 43.5 | +4.6 |

## Totals by wording kind

| wording kind | n | cand-0157 ok | cand-0157 mean | posefit-v2 ok | posefit-v2 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bare | 28 | 27 | 90.6 | 21 | 73.9 | -16.7 |
| pos | 27 | 18 | 60.6 | 26 | 91.8 | +31.2 |
| rule | 81 | 48 | 53.2 | 69 | 79.4 | +26.1 |
| size | 193 | 143 | 63.6 | 156 | 72.8 | +9.3 |

## Totals by profile

| profile | n | cand-0157 ok | cand-0157 mean | posefit-v2 ok | posefit-v2 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| eval | 290 | 203 | 61.9 | 238 | 75.8 | +13.9 |
| public | 39 | 33 | 71.8 | 34 | 78.3 | +6.5 |

all: cand-0157 236/329 mean 63.1, >150 N 26; posefit-v2 272/329 mean 76.1, >150 N 17
