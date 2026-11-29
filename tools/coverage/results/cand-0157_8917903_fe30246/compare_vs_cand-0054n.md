# Coverage: cand-0054n vs cand-0157 (232 common starts)

| cell | start pose | wording | prof | cand-0054n ok/n | mean | cand-0157 ok/n | mean | d mean | cand-0054n failures | cand-0157 failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolt16:leaning+bolt24:lying | size | eval | 0/2 | 7.5 | 2/2 | 74.2 | +66.7 | s68: plan declined (goal 0: insertion declined (no safe leaning grasp approach), skipping ); s69: grasp missed (g0: part barely moved (doneness 0.0, d 293.8 mm, Fmax 68.2 N): planned) | - |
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
| bore_30_lying_rule_larger | bolt:lying | rule | eval | 2/2 | 79.5 | 2/2 | 82.6 | +3.1 | - | - |
| bore_30_lying_size | bolt:lying | size | eval | 2/2 | 85.6 | 2/2 | 78.4 | -7.2 | - | - |
| bore_30_lying_size | bolt:lying | size | public | 1/1 | 74.0 | 1/1 | 74.0 | +0.0 | - | - |
| bore_30_standing_size | bolt:standing | size | eval | 1/2 | 40.2 | 1/2 | 39.5 | -0.8 | s16: grasp missed (part barely moved (doneness 0.048, d 373.3 mm, Fmax 2.6 N): planned, p) | s16: grasp missed (part barely moved (doneness 0.041, d 375.8 mm, Fmax 1.4 N): planned, p) |
| mixed_bore30_nut24tray | bolt:standing+nut:on_edge | size | eval | 1/2 | 42.2 | 1/2 | 40.2 | -2.0 | s0: parse wrong (parsed 3 goals [('bolt', 'hole'), ('bolt', 'tray'), ('bolt', 'tray')],) | s0: grasp missed (g0: part barely moved (doneness 0.0, d 331.9 mm, Fmax 56.9 N): planned) |
| mixed_pocket36_washer_tray | nut:lying+washer:lying | size | eval | 1/2 | 44.5 | 0/2 | 8.2 | -36.3 | s44: parse wrong (parsed 3 goals [('nut', 'pocket'), ('nut', 'tray'), ('nut', 'tray')], ) | s44: parse wrong (parsed 3 goals [('nut', 'pocket'), ('nut', 'tray'), ('nut', 'tray')], ); s45: unknown (g0: d 93.4 mm, pose_ok False, released True, at_rest True; phase hold;) |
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
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | eval | 0/2 | 7.5 | 1/2 | 42.2 | +34.7 | s48: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]); s49: grasp missed (g0: part barely moved (doneness 0.0, d 198.8 mm, Fmax 82.9 N): planned) | s48: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]) |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | public | 0/1 | 7.5 | 1/1 | 82.3 | +74.8 | s50: grasp missed (g0: part barely moved (doneness 0.0, d 531.1 mm, Fmax 22.1 N): planned) | - |
| pair_16_36_lying_lying_nb | bolt:lying+nut:lying | size | eval | 2/2 | 75.8 | 2/2 | 75.8 | +0.0 | - | - |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | eval | 0/2 | 8.4 | 2/2 | 76.5 | +68.0 | s76: dropped / not delivered (g0: d 94.7 mm, pose_ok False, released True, at_rest True, doneness 0.); s77: dropped / not delivered (g0: d 122.1 mm, pose_ok False, released True, at_rest True, doneness 0) | - |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | public | 0/1 | 1.6 | 0/1 | 7.5 | +5.9 | s78: insertion missed / not seated (g0: d 49.7 mm, pose_ok False, released True, at_rest True [0/2 met]) | s78: plan declined (silent: g1: never attempted (no plan / skip note for policy goal 1), p) |
| pair_24_30_lying_lying_ord | bolt:lying+nut:lying | size | eval | 2/2 | 78.3 | 2/2 | 76.8 | -1.6 | - | - |
| pair_30_24_lying_lying | bolt:lying+nut:lying | size | eval | 1/2 | 40.9 | 2/2 | 73.1 | +32.2 | s70: grasp missed (g1: part barely moved (doneness 0.0, d 357.7 mm, Fmax 61.0 N): planned) | - |
| pair_30_24_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 72.2 | 1/1 | 71.7 | -0.5 | - | - |
| pair_30_30_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 79.2 | 2/2 | 73.4 | -5.8 | - | - |
| pair_30_36_leaning_lying | bolt:leaning+nut:lying | size | eval | 2/2 | 81.3 | 2/2 | 75.1 | -6.2 | - | - |
| pair_30_36_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 77.8 | 2/2 | 77.5 | -0.3 | - | - |
| pocket_24_lying_rule_smaller | nut:lying | rule | eval | 2/2 | 83.5 | 2/2 | 93.8 | +10.2 | - | - |
| pocket_24_lying_size | nut:lying | size | eval | 2/2 | 92.4 | 2/2 | 92.7 | +0.2 | - | - |
| pocket_24_lying_size | nut:lying | size | public | 1/1 | 86.7 | 1/1 | 87.2 | +0.5 | - | - |
| pocket_30_lying_pos | nut:lying | pos | eval | 2/2 | 96.5 | 2/2 | 85.0 | -11.5 | - | - |
| pocket_30_lying_size | nut:lying | size | eval | 2/2 | 90.8 | 2/2 | 90.6 | -0.2 | - | - |
| pocket_30_lying_size | nut:lying | size | public | 1/1 | 88.8 | 1/1 | 91.4 | +2.6 | - | - |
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
| stack_30_leaning_size | bolt:leaning+washer:lying | size | eval | 0/2 | 2.9 | 1/2 | 39.9 | +37.0 | s42: stack/ring specialist failed (lean_stack: g0: d 14.9 mm, pose_ok False, released True, at_rest True ); s43: stack/ring specialist failed (lean_stack: g0: d 19.7 mm, pose_ok False, released True, at_rest True ) | s42: stack/ring specialist failed (lean_stack: g0: d 400.0 mm, pose_ok False, released True, at_rest True) |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | public | 1/1 | 73.4 | 1/1 | 74.4 | +1.0 | - | - |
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
| tray_n36_lying_size | nut:lying | size | eval | 2/2 | 96.8 | 2/2 | 96.5 | -0.3 | - | - |
| tray_n36_on_edge_size | nut:on_edge | size | eval | 2/2 | 98.6 | 2/2 | 98.5 | -0.1 | - | - |
| tray_w33_lying_rule | washer:lying | rule | eval | 2/2 | 94.8 | 2/2 | 94.8 | +0.0 | - | - |
| washer_hole_16 | washer:lying | size | eval | 0/2 | 4.2 | 1/2 | 37.6 | +33.4 | s38: insertion missed / not seated (d 6.5 mm, pose_ok False, released True, at_rest True); s39: insertion missed / not seated (d 5.8 mm, pose_ok False, released True, at_rest True) | s38: insertion missed / not seated (d 7.0 mm, pose_ok False, released True, at_rest True) |
| washer_hole_24 | washer:lying | size | eval | 1/2 | 47.2 | 1/2 | 46.3 | -0.9 | s73: insertion missed / not seated (d 8.6 mm, pose_ok False, released True, at_rest True) | s73: insertion missed / not seated (d 6.1 mm, pose_ok False, released True, at_rest True) |
| washer_hole_24 | washer:lying | size | public | 1/1 | 75.9 | 1/1 | 92.7 | +16.8 | - | - |

## Totals by goal type

| goal type | n | cand-0054n ok | cand-0054n mean | cand-0157 ok | cand-0157 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 2 | 0 | 7.5 | 2 | 74.2 | +66.7 |
| bore | 33 | 27 | 68.3 | 27 | 66.5 | -1.8 |
| fixture | 6 | 1 | 18.6 | 3 | 40.9 | +22.2 |
| mixed | 4 | 2 | 43.4 | 1 | 24.2 | -19.2 |
| pair | 19 | 12 | 51.6 | 17 | 68.5 | +17.0 |
| pocket | 17 | 16 | 84.3 | 16 | 85.3 | +1.0 |
| ring | 16 | 14 | 80.9 | 14 | 83.5 | +2.6 |
| stack | 6 | 1 | 14.9 | 5 | 63.3 | +48.4 |
| stand | 83 | 46 | 53.4 | 46 | 53.1 | -0.3 |
| tray | 41 | 36 | 86.4 | 38 | 90.9 | +4.6 |
| washer_hole | 5 | 2 | 35.8 | 3 | 52.1 | +16.4 |

## Totals by goal type x start pose

| goal type x start pose | n | cand-0054n ok | cand-0054n mean | cand-0157 ok | cand-0157 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 2 | 0 | 7.5 | 2 | 74.2 | +66.7 |
| bore / bolt:leaning | 8 | 6 | 65.8 | 6 | 59.8 | -6.0 |
| bore / bolt:lying | 17 | 17 | 83.3 | 17 | 82.3 | -1.0 |
| bore / bolt:standing | 8 | 4 | 38.9 | 4 | 39.7 | +0.8 |
| fixture / bolt:leaning+nut:lying | 3 | 1 | 32.2 | 2 | 53.5 | +21.3 |
| fixture / bolt:leaning+nut:on_edge | 3 | 0 | 5.0 | 1 | 28.2 | +23.2 |
| mixed / bolt:standing+nut:on_edge | 2 | 1 | 42.2 | 1 | 40.2 | -2.0 |
| mixed / nut:lying+washer:lying | 2 | 1 | 44.5 | 0 | 8.2 | -36.3 |
| pair / bolt:leaning+nut:lying | 5 | 2 | 37.0 | 4 | 63.4 | +26.3 |
| pair / bolt:leaning+nut:on_edge | 3 | 0 | 6.2 | 2 | 53.5 | +47.3 |
| pair / bolt:lying+nut:lying | 11 | 10 | 70.5 | 11 | 75.0 | +4.4 |
| pocket / nut:lying | 15 | 15 | 89.5 | 15 | 90.4 | +0.9 |
| pocket / nut:on_edge | 2 | 1 | 45.4 | 1 | 47.1 | +1.7 |
| ring / bolt:standing+washer:lying | 14 | 12 | 79.2 | 12 | 83.2 | +4.0 |
| ring / bolt:standing+washer:lying+decoy:standing | 2 | 2 | 92.8 | 2 | 86.0 | -6.8 |
| stack / bolt:leaning+washer:lying | 6 | 1 | 14.9 | 5 | 63.3 | +48.4 |
| stand / bolt:leaning | 27 | 0 | 0.0 | 0 | 0.0 | +0.0 |
| stand / bolt:lying | 29 | 24 | 77.6 | 25 | 80.8 | +3.2 |
| stand / bolt:standing | 27 | 22 | 80.7 | 21 | 76.4 | -4.4 |
| tray / bolt:leaning | 10 | 5 | 48.8 | 7 | 67.7 | +18.9 |
| tray / bolt:lying | 13 | 13 | 101.8 | 13 | 101.8 | +0.0 |
| tray / bolt:standing | 9 | 9 | 95.3 | 9 | 95.2 | -0.0 |
| tray / nut:lying | 2 | 2 | 96.8 | 2 | 96.5 | -0.3 |
| tray / nut:on_edge | 2 | 2 | 98.6 | 2 | 98.5 | -0.1 |
| tray / washer:lying | 5 | 5 | 96.5 | 5 | 96.3 | -0.2 |
| washer_hole / washer:lying | 5 | 2 | 35.8 | 3 | 52.1 | +16.4 |

## Totals by wording kind

| wording kind | n | cand-0054n ok | cand-0054n mean | cand-0157 ok | cand-0157 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bare | 20 | 20 | 96.7 | 20 | 98.0 | +1.3 |
| pos | 24 | 16 | 61.9 | 16 | 61.4 | -0.5 |
| rule | 62 | 36 | 55.0 | 37 | 55.6 | +0.5 |
| size | 126 | 85 | 60.9 | 99 | 68.8 | +7.9 |

## Totals by profile

| profile | n | cand-0054n ok | cand-0054n mean | cand-0157 ok | cand-0157 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| eval | 204 | 137 | 62.3 | 150 | 66.6 | +4.3 |
| public | 28 | 20 | 64.2 | 22 | 70.1 | +5.8 |

all: cand-0054n 157/232 mean 62.5, >150 N 24; cand-0157 172/232 mean 67.0, >150 N 20
