# Coverage: cand-0054n vs cand-0157 (329 common starts)

| cell | start pose | wording | prof | cand-0054n ok/n | mean | cand-0157 ok/n | mean | d mean | cand-0054n failures | cand-0157 failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolt16:leaning+bolt24:lying | size | eval | 0/2 | 7.5 | 2/2 | 74.2 | +66.7 | s68: plan declined (goal 0: insertion declined (no safe leaning grasp approach), skipping ); s69: grasp missed (g0: part barely moved (doneness 0.0, d 293.8 mm, Fmax 68.2 N): planned) | - |
| bolts2_16_30_lying_lying | bolt16:lying+bolt30:lying | size | eval | 2/2 | 76.2 | 1/2 | 40.5 | -35.6 | - | s39: error (policy raised and held: step 1027: ValueError: no safe approach path [) |
| bolts2_16_30_lying_lying | bolt16:lying+bolt30:lying | size | public | 1/1 | 73.1 | 1/1 | 73.4 | +0.3 | - | - |
| bolts2_24_30_standing_lying | bolt24:standing+bolt30:lying | size | eval | 2/2 | 71.8 | 1/2 | 39.3 | -32.5 | - | s57: pose misread (g0: policy saw lying, engine start pose standing [1/2 met]) |
| bore_16_leaning_size | bolt:leaning | size | eval | 2/2 | 90.3 | 2/2 | 80.1 | -10.3 | - | - |
| bore_16_lying_pos | bolt:lying | pos | eval | 2/2 | 85.8 | 2/2 | 83.8 | -2.0 | - | - |
| bore_16_lying_rule_smaller | bolt:lying | rule | eval | 2/2 | 85.0 | 2/2 | 83.7 | -1.4 | - | - |
| bore_16_lying_size | bolt:lying | size | eval | 2/2 | 87.6 | 2/2 | 84.8 | -2.8 | - | - |
| bore_16_lying_size | bolt:lying | size | public | 1/1 | 92.1 | 1/1 | 86.6 | -5.5 | - | - |
| bore_16_standing_size | bolt:standing | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s66: plan declined (goal 0: insertion declined (standing insertion requires tipping and re); s67: plan declined (goal 0: insertion declined (standing insertion requires tipping and re) | s66: plan declined (goal 0: insertion declined (standing insertion requires tipping and re); s67: plan declined (goal 0: insertion declined (standing insertion requires tipping and re) |
| bore_24_leaning_rule_shorter | bolt:leaning | rule | eval | 1/2 | 44.9 | 0/2 | 1.6 | -43.4 | s4: pose misread (policy saw lying, engine start pose leaning) | s4: pose misread (policy saw lying, engine start pose leaning (+ router family bore, tru); s5: insertion missed / not seated (d 52.9 mm, pose_ok False, released True, at_rest True (+ router family) |
| bore_24_leaning_size | bolt:leaning | size | eval | 1/2 | 41.7 | 2/2 | 78.4 | +36.7 | s30: insertion missed / not seated (d 53.4 mm, pose_ok False, released True, at_rest True) | - |
| bore_24_lying_pos | bolt:lying | pos | eval | 2/2 | 79.3 | 2/2 | 85.5 | +6.2 | - | - |
| bore_24_lying_size | bolt:lying | size | eval | 2/2 | 82.6 | 2/2 | 82.6 | +0.0 | - | - |
| bore_24_lying_size | bolt:lying | size | public | 1/1 | 78.7 | 1/1 | 75.2 | -3.5 | - | - |
| bore_24_standing_rule_longer | bolt:standing | rule | eval | 1/2 | 41.0 | 1/2 | 39.8 | -1.2 | s8: grasp missed (part barely moved (doneness 0.033, d 369.4 mm, Fmax 1.4 N): planned, p) | s8: grasp missed (part barely moved (doneness 0.03, d 370.6 mm, Fmax 1.0 N): planned, pi) |
| bore_24_standing_size | bolt:standing | size | eval | 2/2 | 74.5 | 2/2 | 79.7 | +5.2 | - | - |
| bore_30_leaning_size | bolt:leaning | size | eval | 2/2 | 86.2 | 2/2 | 79.0 | -7.1 | - | - |
| bore_30_lying_bare | bolt:lying | bare | eval | 2/2 | 82.3 | 2/2 | 76.7 | -5.7 | - | - |
| bore_30_lying_rule_larger | bolt:lying | rule | eval | 2/2 | 79.5 | 2/2 | 82.6 | +3.1 | - | - |
| bore_30_lying_size | bolt:lying | size | eval | 2/2 | 85.6 | 2/2 | 78.4 | -7.2 | - | - |
| bore_30_lying_size | bolt:lying | size | public | 1/1 | 74.0 | 1/1 | 74.0 | +0.0 | - | - |
| bore_30_standing_size | bolt:standing | size | eval | 1/2 | 40.2 | 1/2 | 39.5 | -0.8 | s16: grasp missed (part barely moved (doneness 0.048, d 373.3 mm, Fmax 2.6 N): planned, p) | s16: grasp missed (part barely moved (doneness 0.041, d 375.8 mm, Fmax 1.4 N): planned, p) |
| mixed_bore24_washer16 | bolt:lying+washer:lying | size | eval | 0/2 | 9.6 | 0/2 | 9.6 | +0.0 | s28: insertion missed / not seated (g1: d 8.9 mm, pose_ok False, released True, at_rest True [1/2 met]); s29: insertion missed / not seated (g1: d 7.1 mm, pose_ok False, released True, at_rest True [1/2 met]) | s28: route wrong (routed stack -> lean_stack, true family other -> rc_v1); s29: route wrong (routed stack -> lean_stack, true family other -> rc_v1) |
| mixed_bore30_nut24tray | bolt:standing+nut:on_edge | size | eval | 1/2 | 42.2 | 1/2 | 40.2 | -2.0 | s0: parse wrong (parsed 3 goals [('bolt', 'hole'), ('bolt', 'tray'), ('bolt', 'tray')],) | s0: grasp missed (g0: part barely moved (doneness 0.0, d 331.9 mm, Fmax 56.9 N): planned) |
| mixed_pocket36_washer_tray | nut:lying+washer:lying | size | eval | 1/2 | 44.5 | 0/2 | 8.2 | -36.3 | s44: parse wrong (parsed 3 goals [('nut', 'pocket'), ('nut', 'tray'), ('nut', 'tray')], ) | s44: parse wrong (parsed 3 goals [('nut', 'pocket'), ('nut', 'tray'), ('nut', 'tray')], ); s45: unknown (g0: d 93.4 mm, pose_ok False, released True, at_rest True; phase hold;) |
| mixed_stand24_pocket30 | bolt:lying+nut:lying | size | eval | 1/2 | 43.9 | 1/2 | 43.0 | -0.9 | s57: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s57: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) |
| nuts2_24_36_lying_lying | nut24:lying+nut36:lying | size | eval | 2/2 | 80.3 | 2/2 | 81.5 | +1.2 | - | - |
| nuts2_30_36_on_edge_lying | nut30:on_edge+nut36:lying | size | eval | 0/2 | 4.3 | 0/2 | 7.5 | +3.2 | s8: nut tipping failed (g0: nut started on_edge [1/2 met]); s9: wrong part (g0: nut_a in wrong seat hex_m36 [0/2 met] (+ router family other, true) | s8: nut tipping failed (g0: nut started on_edge [1/2 met]); s9: grasp missed (g0: part barely moved (doneness 0.0, d 411.2 mm, Fmax 16.3 N): planned) |
| p1_bolt_leaning | bolt:leaning | bare | eval | 2/2 | 97.2 | 2/2 | 97.1 | -0.1 | - | - |
| p1_bolt_leaning | bolt:leaning | bare | public | 1/1 | 95.9 | 1/1 | 95.9 | +0.0 | - | - |
| p1_bolt_lying | bolt:lying | bare | eval | 2/2 | 101.1 | 2/2 | 101.0 | -0.1 | - | - |
| p1_bolt_lying | bolt:lying | bare | public | 1/1 | 102.1 | 1/1 | 102.5 | +0.4 | - | - |
| p1_bolt_standing | bolt:standing | bare | eval | 2/2 | 96.4 | 2/2 | 96.3 | -0.1 | - | - |
| p1_bolt_standing | bolt:standing | bare | public | 1/1 | 96.6 | 1/1 | 96.6 | +0.0 | - | - |
| p1_washer_lying | washer:lying | bare | eval | 2/2 | 98.9 | 2/2 | 98.6 | -0.3 | - | - |
| p1_washer_lying | washer:lying | bare | public | 1/1 | 95.0 | 1/1 | 94.8 | -0.2 | - | - |
| p2_leaning_lying_rule | bolt:leaning+nut:lying | rule | eval | 0/2 | 7.5 | 1/2 | 42.4 | +34.9 | s52: grasp missed (g0: part barely moved (doneness 0.0, d 160.4 mm, Fmax 103.4 N): planne); s53: grasp missed (g0: part barely moved (doneness 0.0, d 159.1 mm, Fmax 164.7 N): planne) | s53: grasp missed (g0: part barely moved (doneness 0.0, d 191.5 mm, Fmax 27.4 N): planned) |
| p2_leaning_lying_rule | bolt:leaning+nut:lying | rule | public | 1/1 | 81.7 | 1/1 | 75.8 | -5.9 | - | - |
| p2_leaning_on_edge_rule | bolt:leaning+nut:on_edge | rule | eval | 0/2 | 3.8 | 1/2 | 37.9 | +34.1 | s68: plan declined (goal 1: insertion declined (no safe leaning grasp approach), skipping ); s69: wrong part (g1: nut in wrong seat hex_m36 [1/2 met]) | s68: wrong part (g0: bolt in wrong seat hex_m36 [0/2 met] (+ router family fixture, tru) |
| p2_leaning_on_edge_rule | bolt:leaning+nut:on_edge | rule | public | 0/1 | 7.5 | 0/1 | 8.7 | +1.2 | s70: grasp missed (g0: part barely moved (doneness 0.0, d 156.1 mm, Fmax 70.5 N): planned) | s70: insertion missed / not seated (g0: d 66.1 mm, pose_ok False, released True, at_rest True [1/2 met] (+) |
| p2_lying_lying_pos | bolt:lying+nut:lying | pos | eval | 2/2 | 81.0 | 1/2 | 42.9 | -38.1 | - | s63: grasp missed (g1: part barely moved (doneness 0.149, d 149.2 mm, Fmax 31.4 N): plann) |
| p2_lying_lying_pos | bolt:lying+nut:lying | pos | public | 1/1 | 77.9 | 1/1 | 75.8 | -2.1 | - | - |
| p2_lying_lying_rule | bolt:lying+nut:lying | rule | eval | 1/2 | 39.0 | 1/2 | 38.6 | -0.4 | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping [0/2 met]) | s0: grasp missed (g0: part barely moved (doneness 0.0, d 338.6 mm, Fmax 27.0 N): planned) |
| p2_lying_lying_rule | bolt:lying+nut:lying | rule | public | 1/1 | 78.7 | 1/1 | 76.0 | -2.7 | - | - |
| p2_lying_lying_shorter | bolt:lying+nut:lying | rule | eval | 1/2 | 39.0 | 1/2 | 38.6 | -0.4 | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping [0/2 met]) | s0: grasp missed (g0: part barely moved (doneness 0.0, d 338.6 mm, Fmax 26.9 N): planned) |
| p2_lying_lying_shorter | bolt:lying+nut:lying | rule | public | 1/1 | 78.7 | 1/1 | 76.0 | -2.7 | - | - |
| p2_lying_on_edge_rule | bolt:lying+nut:on_edge | rule | eval | 0/2 | 9.5 | 1/2 | 41.0 | +31.5 | s44: plan declined (goal 1: nut on edge, set-down declined (no safe on-edge nut tipping pa); s45: insertion missed / not seated (g1: d 10.2 mm, pose_ok False, released True, at_rest True [1/2 met]) | s44: plan declined (goal 1: nut on edge, set-down declined (no safe on-edge nut tipping pa) |
| p2_lying_on_edge_rule | bolt:lying+nut:on_edge | rule | public | 0/1 | 7.5 | 1/1 | 74.9 | +67.4 | s46: wrong part (g1: nut in wrong seat hex_m36 [1/2 met]) | - |
| p2like_24_24_larger_standing | bolt:standing+nut:on_edge | rule | eval | 0/2 | 4.5 | 0/2 | 3.8 | -0.7 | s28: grasp missed (g0: part barely moved (doneness 0.0, d 298.0 mm, Fmax 13.6 N): planned); s29: nut tipping failed (g1: nut started on_edge [1/2 met]) | s28: grasp missed (g0: part barely moved (doneness 0.0, d 298.0 mm, Fmax 13.6 N): planned); s29: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met] () |
| p2like_30_36_larger | bolt:lying+nut:lying | rule | eval | 2/2 | 74.2 | 2/2 | 76.4 | +2.2 | - | - |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | eval | 0/2 | 7.5 | 1/2 | 42.2 | +34.7 | s48: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]); s49: grasp missed (g0: part barely moved (doneness 0.0, d 198.8 mm, Fmax 82.9 N): planned) | s48: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]) |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | public | 0/1 | 7.5 | 1/1 | 82.3 | +74.8 | s50: grasp missed (g0: part barely moved (doneness 0.0, d 531.1 mm, Fmax 22.1 N): planned) | - |
| pair_16_24_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 79.7 | 2/2 | 76.2 | -3.5 | - | - |
| pair_16_30_lying_lying | bolt:lying+nut:lying | size | eval | 0/2 | 4.7 | 1/2 | 42.4 | +37.7 | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping [0/2 met]); s1: insertion missed / not seated (g0: d 49.6 mm, pose_ok False, released True, at_rest True [1/2 met]) | s0: grasp missed (g1: part barely moved (doneness 0.0, d 351.6 mm, Fmax 31.7 N): planned) |
| pair_16_30_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 76.5 | 1/1 | 79.5 | +3.0 | - | - |
| pair_16_36_lying_lying | bolt:lying+nut:lying | size | eval | 1/2 | 42.2 | 1/2 | 41.9 | -0.4 | s75: grasp missed (goal 1: grasp missed (opening 1.00) [1/2 met]) | s75: grasp missed (goal 1: grasp missed (opening 1.00) [1/2 met]) |
| pair_16_36_lying_lying_nb | bolt:lying+nut:lying | size | eval | 2/2 | 75.8 | 2/2 | 75.8 | +0.0 | - | - |
| pair_16_36_lying_on_edge | bolt:lying+nut:on_edge | size | eval | 2/2 | 75.1 | 1/2 | 41.1 | -33.9 | - | s18: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]) |
| pair_24_24_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 80.6 | 2/2 | 78.8 | -1.8 | - | - |
| pair_24_24_lying_on_edge | bolt:lying+nut:on_edge | size | eval | 2/2 | 75.7 | 2/2 | 73.8 | -1.9 | - | - |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | eval | 0/2 | 8.4 | 2/2 | 76.5 | +68.0 | s76: dropped / not delivered (g0: d 94.7 mm, pose_ok False, released True, at_rest True, doneness 0.); s77: dropped / not delivered (g0: d 122.1 mm, pose_ok False, released True, at_rest True, doneness 0) | - |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | public | 0/1 | 1.6 | 0/1 | 7.5 | +5.9 | s78: insertion missed / not seated (g0: d 49.7 mm, pose_ok False, released True, at_rest True [0/2 met]) | s78: plan declined (silent: g1: never attempted (no plan / skip note for policy goal 1), p) |
| pair_24_30_lying_lying | bolt:lying+nut:lying | size | eval | 1/2 | 43.0 | 2/2 | 74.9 | +31.9 | s78: plan declined (silent: g1: never attempted (no plan / skip note for policy goal 1), p) | - |
| pair_24_30_lying_lying_ord | bolt:lying+nut:lying | size | eval | 2/2 | 78.3 | 2/2 | 76.8 | -1.6 | - | - |
| pair_24_30_standing_lying | bolt:standing+nut:lying | size | eval | 2/2 | 75.5 | 2/2 | 76.3 | +0.8 | - | - |
| pair_24_36_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 77.5 | 2/2 | 78.9 | +1.4 | - | - |
| pair_24_36_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 77.0 | 1/1 | 76.0 | -1.0 | - | - |
| pair_30_24_lying_lying | bolt:lying+nut:lying | size | eval | 1/2 | 40.9 | 2/2 | 73.1 | +32.2 | s70: grasp missed (g1: part barely moved (doneness 0.0, d 357.7 mm, Fmax 61.0 N): planned) | - |
| pair_30_24_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 72.2 | 1/1 | 71.7 | -0.5 | - | - |
| pair_30_30_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 79.2 | 2/2 | 73.4 | -5.8 | - | - |
| pair_30_30_standing_on_edge | bolt:standing+nut:on_edge | size | eval | 0/2 | 7.5 | 0/2 | 7.5 | +0.0 | s70: grasp missed (g1: part barely moved (doneness 0.0, d 368.0 mm, Fmax 16.4 N): planned); s71: nut tipping failed (g1: nut started on_edge [1/2 met]) | s70: grasp missed (g1: part barely moved (doneness 0.0, d 368.0 mm, Fmax 16.4 N): planned); s71: nut tipping failed (g1: nut started on_edge [1/2 met]) |
| pair_30_36_leaning_lying | bolt:leaning+nut:lying | size | eval | 2/2 | 81.3 | 2/2 | 75.1 | -6.2 | - | - |
| pair_30_36_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 77.8 | 2/2 | 77.5 | -0.3 | - | - |
| pocket_24_lying_rule_smaller | nut:lying | rule | eval | 2/2 | 83.5 | 2/2 | 93.8 | +10.2 | - | - |
| pocket_24_lying_size | nut:lying | size | eval | 2/2 | 92.4 | 2/2 | 92.7 | +0.2 | - | - |
| pocket_24_lying_size | nut:lying | size | public | 1/1 | 86.7 | 1/1 | 87.2 | +0.5 | - | - |
| pocket_24_on_edge_size | nut:on_edge | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s26: plan declined (silent: the goal never attempted (no plan / skip note for policy goal ); s27: plan declined (silent: the goal never attempted (no plan / skip note for policy goal ) | s26: plan declined (silent: the goal never attempted (no plan / skip note for policy goal ); s27: plan declined (silent: the goal never attempted (no plan / skip note for policy goal ) |
| pocket_30_lying_pos | nut:lying | pos | eval | 2/2 | 96.5 | 2/2 | 85.0 | -11.5 | - | - |
| pocket_30_lying_size | nut:lying | size | eval | 2/2 | 90.8 | 2/2 | 90.6 | -0.2 | - | - |
| pocket_30_lying_size | nut:lying | size | public | 1/1 | 88.8 | 1/1 | 91.4 | +2.6 | - | - |
| pocket_30_on_edge_bare | nut:on_edge | bare | eval | 2/2 | 84.7 | 2/2 | 89.4 | +4.8 | - | - |
| pocket_30_on_edge_size | nut:on_edge | size | eval | 1/2 | 45.3 | 1/2 | 45.4 | +0.1 | s44: nut tipping failed (nut started on_edge) | s44: nut tipping failed (nut started on_edge (+ router family pocket, true other: same owner rc) |
| pocket_36_lying_rule_larger | nut:lying | rule | eval | 2/2 | 88.3 | 2/2 | 91.0 | +2.7 | - | - |
| pocket_36_lying_size | nut:lying | size | eval | 2/2 | 87.0 | 2/2 | 92.8 | +5.8 | - | - |
| pocket_36_lying_size | nut:lying | size | public | 1/1 | 89.6 | 1/1 | 85.0 | -4.6 | - | - |
| pocket_36_on_edge_size | nut:on_edge | size | eval | 1/2 | 45.4 | 1/2 | 47.1 | +1.7 | s65: grasp missed (goal 0: grasp missed (opening 1.00)) | s65: nut tipping failed (nut started on_edge) |
| ring_24_standing_bare | bolt:standing+washer:lying | bare | eval | 2/2 | 83.2 | 2/2 | 98.7 | +15.5 | - | - |
| ring_24_standing_decoy_standing | bolt:standing+washer:lying+decoy:standing | size | eval | 2/2 | 92.8 | 2/2 | 86.0 | -6.8 | - | - |
| ring_24_standing_size | bolt:standing+washer:lying | size | eval | 2/2 | 90.3 | 2/2 | 88.5 | -1.8 | - | - |
| ring_24_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 100.9 | 1/1 | 102.3 | +1.4 | - | - |
| ring_30_standing_bare | bolt:standing+washer:lying | bare | eval | 2/2 | 102.0 | 2/2 | 99.7 | -2.3 | - | - |
| ring_30_standing_nut_decoy | bolt:standing+washer:lying | size | eval | 1/2 | 39.8 | 1/2 | 50.2 | +10.4 | s0: grasp missed (goal 0: washer not in the hand after the second pick, skipping) | s0: grasp missed (goal 0: washer not in the hand after the second pick, skipping) |
| ring_30_standing_rule_larger | bolt:standing+washer:lying | rule | eval | 2/2 | 99.3 | 2/2 | 92.9 | -6.4 | - | - |
| ring_30_standing_size | bolt:standing+washer:lying | size | eval | 1/2 | 44.1 | 1/2 | 51.4 | +7.2 | s47: grasp missed (goal 0: washer not in the hand after the second pick, skipping) | s47: grasp missed (goal 0: washer not in the hand after the second pick, skipping) |
| ring_30_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 90.7 | 1/1 | 99.4 | +8.7 | - | - |
| stack_24_leaning_size | bolt:leaning+washer:lying | size | eval | 0/2 | 3.1 | 2/2 | 75.5 | +72.4 | s44: stack/ring specialist failed (lean_stack: g0: d 25.4 mm, pose_ok False, released True, at_rest True ); s45: stack/ring specialist failed (lean_stack: g0: d 5.9 mm, pose_ok False, released True, at_rest True [) | - |
| stack_24_leaning_size | bolt:leaning+washer:lying | size | public | 0/1 | 4.2 | 1/1 | 74.7 | +70.5 | s46: stack/ring specialist failed (lean_stack: g0: d 5.9 mm, pose_ok False, released True, at_rest True [) | - |
| stack_24_lying_rule_smaller | bolt:lying+washer:lying | rule | eval | 2/2 | 78.0 | 2/2 | 74.9 | -3.1 | - | - |
| stack_24_lying_size | bolt:lying+washer:lying | size | eval | 1/2 | 43.5 | 2/2 | 75.1 | +31.6 | s54: stack/ring specialist failed (lean_stack: g0: d 22.9 mm, pose_ok False, released True, at_rest True ) | - |
| stack_24_lying_size | bolt:lying+washer:lying | size | public | 1/1 | 79.1 | 1/1 | 75.8 | -3.3 | - | - |
| stack_24_lying_unordered | bolt:lying+washer:lying | size | eval | 0/2 | 4.0 | 2/2 | 75.8 | +71.8 | s14: route wrong (routed other -> rc_v1, true family stack -> lean_stack); s15: route wrong (routed other -> rc_v1, true family stack -> lean_stack) | - |
| stack_24_standing_size | bolt:standing+washer:lying | size | eval | 2/2 | 77.4 | 2/2 | 75.4 | -2.0 | - | - |
| stack_24_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 73.6 | 1/1 | 74.0 | +0.4 | - | - |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | eval | 0/2 | 2.9 | 1/2 | 39.9 | +37.0 | s42: stack/ring specialist failed (lean_stack: g0: d 14.9 mm, pose_ok False, released True, at_rest True ); s43: stack/ring specialist failed (lean_stack: g0: d 19.7 mm, pose_ok False, released True, at_rest True ) | s42: stack/ring specialist failed (lean_stack: g0: d 400.0 mm, pose_ok False, released True, at_rest True) |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | public | 1/1 | 73.4 | 1/1 | 74.4 | +1.0 | - | - |
| stack_30_lying_rule_larger | bolt:lying+washer:lying | rule | eval | 0/2 | 4.3 | 0/2 | 5.3 | +1.0 | s26: stack/ring specialist failed (lean_stack: g1: d 337.4 mm, pose_ok False, released True, at_rest True); s27: stack/ring specialist failed (lean_stack: g0: d 208.9 mm, pose_ok False, released True, at_rest True) | s26: stack/ring specialist failed (lean_stack: g1: d 346.5 mm, pose_ok False, released True, at_rest True); s27: stack/ring specialist failed (lean_stack: g0: d 211.8 mm, pose_ok False, released True, at_rest True) |
| stack_30_lying_size | bolt:lying+washer:lying | size | eval | 1/2 | 38.9 | 1/2 | 42.3 | +3.4 | s51: stack/ring specialist failed (lean_stack: g0: d 6.0 mm, pose_ok False, released True, at_rest True [) | s51: stack/ring specialist failed (lean_stack: g1: d 572.9 mm, pose_ok False, released True, at_rest True) |
| stack_30_lying_size | bolt:lying+washer:lying | size | public | 1/1 | 73.6 | 1/1 | 75.8 | +2.2 | - | - |
| stack_30_standing_bare | bolt:standing+washer:lying | bare | eval | 0/2 | 2.0 | 1/2 | 41.5 | +39.5 | s4: stack/ring specialist failed (lean_stack: g0: d 31.6 mm, pose_ok False, released True, at_rest True ); s5: stack/ring specialist failed (lean_stack: g0: d 29.7 mm, pose_ok False, released True, at_rest True ) | s4: stack/ring specialist failed (lean_stack: g1: d 412.6 mm, pose_ok False, released False, at_rest Tru) |
| stack_30_standing_size | bolt:standing+washer:lying | size | eval | 0/2 | 2.1 | 1/2 | 36.8 | +34.7 | s0: stack/ring specialist failed (lean_stack: g0: d 24.1 mm, pose_ok False, released True, at_rest True ); s1: stack/ring specialist failed (lean_stack: g0: d 13.1 mm, pose_ok False, released True, at_rest True ) | s1: stack/ring specialist failed (lean_stack: g0: d 5.6 mm, pose_ok False, released True, at_rest True [) |
| stand_16_leaning_rule_smaller | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_16_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s24: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s25: part not found (goal 0: wrist search found nothing, skipping) | s24: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s25: part not found (goal 0: wrist search found nothing, skipping) |
| stand_16_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s26: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s26: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_16_lying_rule_shorter | bolt:lying | rule | eval | 3/3 | 93.4 | 3/3 | 93.9 | +0.6 | - | - |
| stand_16_lying_rule_smaller | bolt:lying | rule | eval | 2/3 | 60.8 | 1/3 | 31.5 | -29.4 | s12: grasp missed (part barely moved (doneness 0.07, d 321.1 mm, Fmax 29.3 N): planned, p) | s11: grasp missed (part barely moved (doneness 0.0, d 627.5 mm, Fmax 62.3 N): planned, pi); s12: grasp missed (part barely moved (doneness 0.0, d 353.8 mm, Fmax 28.0 N): planned, pi) |
| stand_16_lying_size | bolt:lying | size | eval | 2/2 | 94.2 | 2/2 | 94.2 | +0.0 | - | - |
| stand_16_lying_size | bolt:lying | size | public | 1/1 | 94.9 | 1/1 | 94.9 | +0.0 | - | - |
| stand_16_standing_bare | bolt:standing | bare | eval | 2/2 | 99.7 | 2/2 | 99.7 | +0.0 | - | - |
| stand_16_standing_pos_robot | bolt:standing | pos | eval | 2/3 | 65.4 | 3/3 | 99.6 | +34.1 | s2: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | - |
| stand_16_standing_pos_tray | bolt:standing | pos | eval | 3/3 | 99.0 | 2/3 | 66.2 | -32.8 | - | s44: wrong part (decoy decoy in tray) |
| stand_16_standing_rule_smaller | bolt:standing | rule | eval | 2/3 | 66.5 | 3/3 | 100.8 | +34.3 | s48: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | - |
| stand_16_standing_size | bolt:standing | size | eval | 2/2 | 97.5 | 2/2 | 97.5 | +0.0 | - | - |
| stand_24_leaning_pos_robot | bolt:leaning | pos | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s32: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s33: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s32: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s33: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_24_leaning_rule_larger | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s38: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s39: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s38: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s39: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held); s40: error (policy raised and held: step 143: ValueError: no safe head-down turn a) |
| stand_24_leaning_rule_shorter | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s15: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s16: wrong part (decoy decoy in tray) | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s15: wrong part (decoy decoy in tray); s16: wrong part (decoy decoy in tray) |
| stand_24_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping); s1: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s0: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s1: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_24_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s2: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s2: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_24_lying_pos | bolt:lying | pos | eval | 3/3 | 94.2 | 2/3 | 62.6 | -31.6 | - | s75: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_24_lying_size | bolt:lying | size | eval | 2/2 | 93.3 | 2/2 | 93.3 | +0.0 | - | - |
| stand_24_lying_size | bolt:lying | size | public | 1/1 | 93.6 | 1/1 | 93.6 | +0.0 | - | - |
| stand_24_standing_rule_larger | bolt:standing | rule | eval | 2/3 | 67.8 | 2/3 | 61.4 | -6.3 | s62: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s62: grasp missed (no contact at all (Fmax 0.2 N): planned, never touched the part, held) |
| stand_24_standing_rule_shorter | bolt:standing | rule | eval | 3/3 | 101.7 | 2/3 | 67.5 | -34.2 | - | s18: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_24_standing_size | bolt:standing | size | eval | 2/2 | 87.7 | 2/2 | 87.7 | +0.0 | - | - |
| stand_24_standing_size | bolt:standing | size | public | 1/1 | 100.8 | 1/1 | 100.8 | +0.0 | - | - |
| stand_30_leaning_pos_tray | bolt:leaning | pos | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: pose misread (policy saw lying, engine start pose leaning) |
| stand_30_leaning_rule_longer | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s28: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray); s29: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s30: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s28: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s29: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s30: part not found (goal 0: wrist search found nothing, skipping) |
| stand_30_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s6: pose misread (policy saw lying, engine start pose leaning); s7: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s6: pose misread (policy saw lying, engine start pose leaning); s7: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_30_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s8: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s8: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_30_lying_bare | bolt:lying | bare | eval | 2/2 | 93.7 | 2/2 | 93.7 | +0.0 | - | - |
| stand_30_lying_pos_robot | bolt:lying | pos | eval | 2/3 | 62.2 | 3/3 | 93.6 | +31.4 | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping) | - |
| stand_30_lying_rule_larger | bolt:lying | rule | eval | 1/3 | 33.4 | 2/3 | 61.7 | +28.4 | s72: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray); s74: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s74: dropped / not delivered (d 210.6 mm, pose_ok False, released True, at_rest True, doneness 0.449) |
| stand_30_lying_rule_longer | bolt:lying | rule | eval | 2/3 | 62.1 | 3/3 | 93.6 | +31.5 | s20: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | - |
| stand_30_lying_size | bolt:lying | size | eval | 2/2 | 93.8 | 2/2 | 93.8 | +0.0 | - | - |
| stand_30_lying_size | bolt:lying | size | public | 1/1 | 93.5 | 1/1 | 93.5 | +0.0 | - | - |
| stand_30_standing_rule_longer | bolt:standing | rule | eval | 2/3 | 68.2 | 1/3 | 33.8 | -34.4 | s28: grasp missed (part barely moved (doneness 0.0, d 433.4 mm, Fmax 69.2 N): planned, pi) | s26: pose misread (policy saw lying, engine start pose standing); s28: grasp missed (part barely moved (doneness 0.0, d 424.1 mm, Fmax 68.7 N): planned, pi) |
| stand_30_standing_size | bolt:standing | size | eval | 1/2 | 51.9 | 1/2 | 51.9 | +0.0 | s63: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held) | s63: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held) |
| tray2_b24_n30 | bolt:lying+nut:lying | size | eval | 2/2 | 83.6 | 2/2 | 83.5 | -0.1 | - | - |
| tray2_b24_n30 | bolt:lying+nut:lying | size | public | 1/1 | 84.3 | 1/1 | 83.0 | -1.3 | - | - |
| tray2_b30_w33_standing | bolt:standing+washer:lying | bare | eval | 2/2 | 80.6 | 2/2 | 80.7 | +0.1 | - | - |
| tray2_n24_n36 | nut_a:on_edge+nut_b:lying | size | eval | 2/2 | 83.2 | 2/2 | 82.6 | -0.7 | - | - |
| tray_b16_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 1/2 | 47.5 | +47.5 | s52: grasp missed (part barely moved (doneness 0.0, d 175.5 mm, Fmax 64.7 N): planned, pi); s53: grasp missed (part barely moved (doneness 0.0, d 174.2 mm, Fmax 59.6 N): planned, pi) | s53: grasp missed (part barely moved (doneness 0.0, d 174.2 mm, Fmax 59.6 N): planned, pi) |
| tray_b16_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s54: grasp missed (part barely moved (doneness 0.0, d 175.1 mm, Fmax 95.6 N): planned, pi) | s54: grasp missed (part barely moved (doneness 0.0, d 175.1 mm, Fmax 95.6 N): planned, pi) |
| tray_b16_lying_rule_shorter | bolt:lying | rule | eval | 2/2 | 102.1 | 2/2 | 102.1 | +0.0 | - | - |
| tray_b16_lying_size | bolt:lying | size | eval | 2/2 | 101.7 | 2/2 | 101.8 | +0.2 | - | - |
| tray_b16_standing_size | bolt:standing | size | eval | 2/2 | 94.2 | 2/2 | 94.1 | -0.1 | - | - |
| tray_b24_leaning_size | bolt:leaning | size | eval | 1/2 | 48.3 | 1/2 | 48.2 | -0.0 | s12: grasp missed (part barely moved (doneness 0.0, d 185.9 mm, Fmax 95.5 N): planned, pi) | s12: grasp missed (part barely moved (doneness 0.0, d 185.9 mm, Fmax 95.5 N): planned, pi) |
| tray_b24_lying_size | bolt:lying | size | eval | 2/2 | 101.8 | 2/2 | 101.7 | -0.2 | - | - |
| tray_b24_standing_size | bolt:standing | size | eval | 2/2 | 94.0 | 2/2 | 94.0 | +0.0 | - | - |
| tray_b30_leaning_size | bolt:leaning | size | eval | 1/2 | 50.6 | 2/2 | 97.7 | +47.1 | s42: insertion missed / not seated (d 5.7 mm, pose_ok False, released True, at_rest True) | - |
| tray_b30_lying_rule_larger | bolt:lying | rule | eval | 2/2 | 101.2 | 2/2 | 101.2 | +0.0 | - | - |
| tray_b30_lying_size | bolt:lying | size | eval | 2/2 | 102.6 | 2/2 | 102.5 | -0.1 | - | - |
| tray_b30_standing_size | bolt:standing | size | eval | 2/2 | 95.8 | 2/2 | 95.8 | +0.0 | - | - |
| tray_n24_lying_size | nut:lying | size | eval | 2/2 | 99.4 | 2/2 | 99.4 | +0.0 | - | - |
| tray_n24_on_edge_size | nut:on_edge | size | eval | 0/2 | 0.3 | 0/2 | 0.5 | +0.2 | s26: grasp missed (goal 0: grasp missed (opening 1.00)); s27: wrong part (decoy decoy in tray) | s26: grasp missed (goal 0: grasp missed (opening 1.00)); s27: wrong part (decoy decoy in tray) |
| tray_n30_lying_size | nut:lying | size | eval | 1/2 | 48.1 | 1/2 | 48.1 | +0.0 | s59: grasp missed (part barely moved (doneness 0.0, d 520.7 mm, Fmax 59.0 N): planned, pi) | s59: grasp missed (part barely moved (doneness 0.0, d 520.7 mm, Fmax 59.7 N): planned, pi) |
| tray_n30_on_edge_size | nut:on_edge | size | eval | 1/2 | 51.2 | 1/2 | 51.2 | -0.0 | s12: grasp missed (part barely moved (doneness 0.0, d 311.9 mm, Fmax 60.4 N): planned, pi) | s12: grasp missed (part barely moved (doneness 0.0, d 311.9 mm, Fmax 60.4 N): planned, pi) |
| tray_n36_lying_size | nut:lying | size | eval | 2/2 | 96.8 | 2/2 | 96.5 | -0.3 | - | - |
| tray_n36_on_edge_size | nut:on_edge | size | eval | 2/2 | 98.6 | 2/2 | 98.5 | -0.1 | - | - |
| tray_w33_lying_rule | washer:lying | rule | eval | 2/2 | 94.8 | 2/2 | 94.8 | +0.0 | - | - |
| washer_hole_16 | washer:lying | size | eval | 0/2 | 4.2 | 1/2 | 37.6 | +33.4 | s38: insertion missed / not seated (d 6.5 mm, pose_ok False, released True, at_rest True); s39: insertion missed / not seated (d 5.8 mm, pose_ok False, released True, at_rest True) | s38: insertion missed / not seated (d 7.0 mm, pose_ok False, released True, at_rest True) |
| washer_hole_24 | washer:lying | size | eval | 1/2 | 47.2 | 1/2 | 46.3 | -0.9 | s73: insertion missed / not seated (d 8.6 mm, pose_ok False, released True, at_rest True) | s73: insertion missed / not seated (d 6.1 mm, pose_ok False, released True, at_rest True) |
| washer_hole_24 | washer:lying | size | public | 1/1 | 75.9 | 1/1 | 92.7 | +16.8 | - | - |
| washer_hole_30 | washer:lying | size | eval | 0/2 | 4.2 | 0/2 | 4.2 | +0.0 | s56: insertion missed / not seated (d 6.8 mm, pose_ok False, released True, at_rest True); s57: insertion missed / not seated (d 5.9 mm, pose_ok False, released True, at_rest True) | s56: insertion missed / not seated (d 5.4 mm, pose_ok False, released True, at_rest True); s57: insertion missed / not seated (d 7.2 mm, pose_ok False, released True, at_rest True) |
| washer_hole_30_rule | washer:lying | rule | eval | 1/2 | 42.1 | 1/2 | 40.8 | -1.4 | s78: insertion missed / not seated (d 5.7 mm, pose_ok False, released True, at_rest True) | s78: insertion missed / not seated (d 5.5 mm, pose_ok False, released True, at_rest True) |

## Totals by goal type

| goal type | n | cand-0054n ok | cand-0054n mean | cand-0157 ok | cand-0157 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 7 | 5 | 54.9 | 5 | 54.5 | -0.4 |
| bore | 35 | 29 | 69.1 | 29 | 67.1 | -2.0 |
| fixture | 22 | 10 | 38.6 | 13 | 46.8 | +8.2 |
| mixed | 8 | 3 | 35.1 | 2 | 25.2 | -9.8 |
| nuts2 | 4 | 2 | 42.4 | 2 | 44.5 | +2.2 |
| pair | 41 | 28 | 55.0 | 34 | 64.4 | +9.4 |
| pocket | 23 | 19 | 73.6 | 19 | 74.7 | +1.1 |
| ring | 16 | 14 | 80.9 | 14 | 83.5 | +2.6 |
| stack | 25 | 10 | 32.7 | 19 | 58.4 | +25.7 |
| stand | 83 | 46 | 53.4 | 46 | 53.1 | -0.3 |
| tray | 49 | 40 | 80.4 | 42 | 84.2 | +3.8 |
| tray2 | 7 | 7 | 82.7 | 7 | 82.4 | -0.4 |
| washer_hole | 9 | 3 | 30.2 | 4 | 38.9 | +8.8 |

## Totals by goal type x start pose

| goal type x start pose | n | cand-0054n ok | cand-0054n mean | cand-0157 ok | cand-0157 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 2 | 0 | 7.5 | 2 | 74.2 | +66.7 |
| bolts2 / bolt16:lying+bolt30:lying | 3 | 3 | 75.1 | 2 | 51.5 | -23.6 |
| bolts2 / bolt24:standing+bolt30:lying | 2 | 2 | 71.8 | 1 | 39.3 | -32.5 |
| bore / bolt:leaning | 8 | 6 | 65.8 | 6 | 59.8 | -6.0 |
| bore / bolt:lying | 19 | 19 | 83.2 | 19 | 81.7 | -1.5 |
| bore / bolt:standing | 8 | 4 | 38.9 | 4 | 39.7 | +0.8 |
| fixture / bolt:leaning+nut:lying | 3 | 1 | 32.2 | 2 | 53.5 | +21.3 |
| fixture / bolt:leaning+nut:on_edge | 3 | 0 | 5.0 | 1 | 28.2 | +23.2 |
| fixture / bolt:lying+nut:lying | 11 | 9 | 63.8 | 8 | 56.5 | -7.4 |
| fixture / bolt:lying+nut:on_edge | 3 | 0 | 8.8 | 2 | 52.3 | +43.4 |
| fixture / bolt:standing+nut:on_edge | 2 | 0 | 4.5 | 0 | 3.8 | -0.7 |
| mixed / bolt:lying+nut:lying | 2 | 1 | 43.9 | 1 | 43.0 | -0.9 |
| mixed / bolt:lying+washer:lying | 2 | 0 | 9.6 | 0 | 9.6 | +0.0 |
| mixed / bolt:standing+nut:on_edge | 2 | 1 | 42.2 | 1 | 40.2 | -2.0 |
| mixed / nut:lying+washer:lying | 2 | 1 | 44.5 | 0 | 8.2 | -36.3 |
| nuts2 / nut24:lying+nut36:lying | 2 | 2 | 80.3 | 2 | 81.5 | +1.2 |
| nuts2 / nut30:on_edge+nut36:lying | 2 | 0 | 4.3 | 0 | 7.5 | +3.2 |
| pair / bolt:leaning+nut:lying | 5 | 2 | 37.0 | 4 | 63.4 | +26.3 |
| pair / bolt:leaning+nut:on_edge | 3 | 0 | 6.2 | 2 | 53.5 | +47.3 |
| pair / bolt:lying+nut:lying | 25 | 20 | 63.4 | 23 | 70.7 | +7.3 |
| pair / bolt:lying+nut:on_edge | 4 | 4 | 75.4 | 3 | 57.5 | -17.9 |
| pair / bolt:standing+nut:lying | 2 | 2 | 75.5 | 2 | 76.3 | +0.8 |
| pair / bolt:standing+nut:on_edge | 2 | 0 | 7.5 | 0 | 7.5 | +0.0 |
| pocket / nut:lying | 15 | 15 | 89.5 | 15 | 90.4 | +0.9 |
| pocket / nut:on_edge | 8 | 4 | 43.9 | 4 | 45.5 | +1.6 |
| ring / bolt:standing+washer:lying | 14 | 12 | 79.2 | 12 | 83.2 | +4.0 |
| ring / bolt:standing+washer:lying+decoy:standing | 2 | 2 | 92.8 | 2 | 86.0 | -6.8 |
| stack / bolt:leaning+washer:lying | 6 | 1 | 14.9 | 5 | 63.3 | +48.4 |
| stack / bolt:lying+washer:lying | 12 | 6 | 40.9 | 9 | 58.2 | +17.4 |
| stack / bolt:standing+washer:lying | 7 | 3 | 33.8 | 5 | 54.5 | +20.7 |
| stand / bolt:leaning | 27 | 0 | 0.0 | 0 | 0.0 | +0.0 |
| stand / bolt:lying | 29 | 24 | 77.6 | 25 | 80.8 | +3.2 |
| stand / bolt:standing | 27 | 22 | 80.7 | 21 | 76.4 | -4.4 |
| tray / bolt:leaning | 10 | 5 | 48.8 | 7 | 67.7 | +18.9 |
| tray / bolt:lying | 13 | 13 | 101.8 | 13 | 101.8 | +0.0 |
| tray / bolt:standing | 9 | 9 | 95.3 | 9 | 95.2 | -0.0 |
| tray / nut:lying | 6 | 5 | 81.4 | 5 | 81.3 | -0.1 |
| tray / nut:on_edge | 6 | 3 | 50.1 | 3 | 50.1 | +0.0 |
| tray / washer:lying | 5 | 5 | 96.5 | 5 | 96.3 | -0.2 |
| tray2 / bolt:lying+nut:lying | 3 | 3 | 83.8 | 3 | 83.3 | -0.5 |
| tray2 / bolt:standing+washer:lying | 2 | 2 | 80.6 | 2 | 80.7 | +0.1 |
| tray2 / nut_a:on_edge+nut_b:lying | 2 | 2 | 83.2 | 2 | 82.6 | -0.7 |
| washer_hole / washer:lying | 9 | 3 | 30.2 | 4 | 38.9 | +8.8 |

## Totals by wording kind

| wording kind | n | cand-0054n ok | cand-0054n mean | cand-0157 ok | cand-0157 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bare | 28 | 26 | 86.9 | 27 | 90.6 | +3.7 |
| pos | 27 | 19 | 63.9 | 18 | 60.6 | -3.3 |
| rule | 81 | 45 | 51.3 | 48 | 53.2 | +1.9 |
| size | 193 | 126 | 57.3 | 143 | 63.6 | +6.3 |

## Totals by profile

| profile | n | cand-0054n ok | cand-0054n mean | cand-0157 ok | cand-0157 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| eval | 290 | 186 | 57.9 | 203 | 61.9 | +4.0 |
| public | 39 | 30 | 66.1 | 33 | 71.8 | +5.7 |

all: cand-0054n 216/329 mean 58.9, >150 N 30; cand-0157 236/329 mean 63.1, >150 N 26
