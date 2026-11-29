# Coverage: cand-0054n vs cand-0157-b (103 common starts)

| cell | start pose | wording | prof | cand-0054n ok/n | mean | cand-0157-b ok/n | mean | d mean | cand-0054n failures | cand-0157-b failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolt16:leaning+bolt24:lying | size | eval | 0/2 | 7.5 | 0/2 | 7.5 | +0.0 | s68: plan declined (goal 0: insertion declined (no safe leaning grasp approach), skipping ); s69: grasp missed (g0: part barely moved (doneness 0.0, d 293.8 mm, Fmax 68.2 N): planned) | s68: plan declined (goal 0: insertion declined (no safe leaning grasp approach), skipping ); s69: grasp missed (g0: part barely moved (doneness 0.0, d 293.8 mm, Fmax 68.2 N): planned) |
| bore_16_leaning_size | bolt:leaning | size | eval | 2/2 | 90.3 | 2/2 | 90.3 | +0.0 | - | - |
| bore_24_leaning_rule_shorter | bolt:leaning | rule | eval | 1/2 | 44.9 | 0/2 | 0.0 | -44.9 | s4: pose misread (policy saw lying, engine start pose leaning) | s4: pose misread (policy saw lying, engine start pose leaning); s5: part not found (goal 0: look failed (fixture=True, target=False), skipping) |
| bore_24_leaning_size | bolt:leaning | size | eval | 1/2 | 41.7 | 1/2 | 41.7 | +0.0 | s30: insertion missed / not seated (d 53.4 mm, pose_ok False, released True, at_rest True) | s30: insertion missed / not seated (d 53.4 mm, pose_ok False, released True, at_rest True) |
| bore_30_leaning_size | bolt:leaning | size | eval | 2/2 | 86.2 | 2/2 | 86.2 | +0.0 | - | - |
| p1_bolt_leaning | bolt:leaning | bare | eval | 2/2 | 97.2 | 2/2 | 97.2 | +0.0 | - | - |
| p1_bolt_leaning | bolt:leaning | bare | public | 1/1 | 95.9 | 1/1 | 95.9 | +0.0 | - | - |
| p2_leaning_lying_rule | bolt:leaning+nut:lying | rule | eval | 0/2 | 7.5 | 1/2 | 42.2 | +34.7 | s52: grasp missed (g0: part barely moved (doneness 0.0, d 160.4 mm, Fmax 103.4 N): planne); s53: grasp missed (g0: part barely moved (doneness 0.0, d 159.1 mm, Fmax 164.7 N): planne) | s53: grasp missed (g0: part barely moved (doneness 0.0, d 159.1 mm, Fmax 164.7 N): planne) |
| p2_leaning_lying_rule | bolt:leaning+nut:lying | rule | public | 1/1 | 81.7 | 1/1 | 81.7 | +0.0 | - | - |
| p2_leaning_on_edge_rule | bolt:leaning+nut:on_edge | rule | eval | 0/2 | 3.8 | 0/2 | 0.0 | -3.8 | s68: plan declined (goal 1: insertion declined (no safe leaning grasp approach), skipping ); s69: wrong part (g1: nut in wrong seat hex_m36 [1/2 met]) | s68: plan declined (goal 1: insertion declined (no safe leaning grasp approach), skipping ); s69: wrong part (g0: nut in wrong seat hex_m36 [0/2 met]) |
| p2_leaning_on_edge_rule | bolt:leaning+nut:on_edge | rule | public | 0/1 | 7.5 | 0/1 | 3.1 | -4.4 | s70: grasp missed (g0: part barely moved (doneness 0.0, d 156.1 mm, Fmax 70.5 N): planned) | s70: insertion missed / not seated (g0: d 78.2 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | eval | 0/2 | 7.5 | 1/2 | 41.3 | +33.8 | s48: part not found (goal 1: look failed (fixture=True, target=False), skipping [1/2 met]); s49: grasp missed (g0: part barely moved (doneness 0.0, d 198.8 mm, Fmax 82.9 N): planned) | s49: grasp missed (g0: part barely moved (doneness 0.0, d 198.8 mm, Fmax 82.9 N): planned) |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | public | 0/1 | 7.5 | 0/1 | 7.5 | +0.0 | s50: grasp missed (g0: part barely moved (doneness 0.0, d 531.1 mm, Fmax 22.1 N): planned) | s50: grasp missed (g0: part barely moved (doneness 0.0, d 531.1 mm, Fmax 22.1 N): planned) |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | eval | 0/2 | 8.4 | 0/2 | 8.4 | +0.0 | s76: dropped / not delivered (g0: d 94.7 mm, pose_ok False, released True, at_rest True, doneness 0.); s77: dropped / not delivered (g0: d 122.1 mm, pose_ok False, released True, at_rest True, doneness 0) | s76: dropped / not delivered (g0: d 94.7 mm, pose_ok False, released True, at_rest True, doneness 0.); s77: dropped / not delivered (g0: d 122.1 mm, pose_ok False, released True, at_rest True, doneness 0) |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | public | 0/1 | 1.6 | 0/1 | 1.6 | +0.0 | s78: insertion missed / not seated (g0: d 49.7 mm, pose_ok False, released True, at_rest True [0/2 met]) | s78: insertion missed / not seated (g0: d 49.7 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| pair_30_36_leaning_lying | bolt:leaning+nut:lying | size | eval | 2/2 | 81.3 | 2/2 | 81.3 | +0.0 | - | - |
| stack_24_leaning_size | bolt:leaning+washer:lying | size | eval | 0/2 | 3.1 | 0/2 | 3.1 | +0.0 | s44: stack/ring specialist failed (lean_stack: g0: d 25.4 mm, pose_ok False, released True, at_rest True ); s45: stack/ring specialist failed (lean_stack: g0: d 5.9 mm, pose_ok False, released True, at_rest True [) | s44: stack/ring specialist failed (lean_stack: g0: d 25.4 mm, pose_ok False, released True, at_rest True ); s45: stack/ring specialist failed (lean_stack: g0: d 5.9 mm, pose_ok False, released True, at_rest True [) |
| stack_24_leaning_size | bolt:leaning+washer:lying | size | public | 0/1 | 4.2 | 0/1 | 4.2 | +0.0 | s46: stack/ring specialist failed (lean_stack: g0: d 5.9 mm, pose_ok False, released True, at_rest True [) | s46: stack/ring specialist failed (lean_stack: g0: d 5.9 mm, pose_ok False, released True, at_rest True [) |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | eval | 0/2 | 2.9 | 0/2 | 2.9 | +0.0 | s42: stack/ring specialist failed (lean_stack: g0: d 14.9 mm, pose_ok False, released True, at_rest True ); s43: stack/ring specialist failed (lean_stack: g0: d 19.7 mm, pose_ok False, released True, at_rest True ) | s42: stack/ring specialist failed (lean_stack: g0: d 14.9 mm, pose_ok False, released True, at_rest True ); s43: stack/ring specialist failed (lean_stack: g0: d 19.7 mm, pose_ok False, released True, at_rest True ) |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | public | 1/1 | 73.4 | 1/1 | 73.4 | +0.0 | - | - |
| stand_16_leaning_rule_smaller | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_16_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s24: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s25: part not found (goal 0: wrist search found nothing, skipping) | s24: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti); s25: part not found (goal 0: look failed (fixture=True, target=False), skipping) |
| stand_16_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s26: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s26: pose misread (policy saw lying, engine start pose leaning) |
| stand_16_lying_rule_shorter | bolt:lying | rule | eval | 3/3 | 93.4 | 3/3 | 93.9 | +0.5 | - | - |
| stand_16_lying_rule_smaller | bolt:lying | rule | eval | 2/3 | 60.8 | 1/3 | 31.5 | -29.4 | s12: grasp missed (part barely moved (doneness 0.07, d 321.1 mm, Fmax 29.3 N): planned, p) | s11: grasp missed (part barely moved (doneness 0.0, d 627.5 mm, Fmax 62.3 N): planned, pi); s12: grasp missed (part barely moved (doneness 0.0, d 353.8 mm, Fmax 28.0 N): planned, pi) |
| stand_16_standing_pos_robot | bolt:standing | pos | eval | 2/3 | 65.4 | 3/3 | 99.6 | +34.1 | s2: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | - |
| stand_16_standing_pos_tray | bolt:standing | pos | eval | 3/3 | 99.0 | 1/3 | 33.3 | -65.6 | - | s44: wrong part (decoy decoy in tray); s45: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_16_standing_rule_smaller | bolt:standing | rule | eval | 2/3 | 66.5 | 2/3 | 66.6 | +0.1 | s48: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s48: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_24_leaning_pos_robot | bolt:leaning | pos | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s32: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s33: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s32: pose misread (policy saw lying, engine start pose leaning); s33: pose misread (policy saw lying, engine start pose leaning); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_24_leaning_rule_larger | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s38: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s39: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s38: pose misread (policy saw lying, engine start pose leaning); s39: part not found (goal 0: look failed (fixture=True, target=False), skipping); s40: error (policy raised and held: step 143: ValueError: no safe head-down turn a) |
| stand_24_leaning_rule_shorter | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s15: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s16: wrong part (decoy decoy in tray) | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s15: wrong part (decoy decoy in tray); s16: pose misread (policy saw lying, engine start pose leaning) |
| stand_24_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping); s1: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping); s1: pose misread (policy saw lying, engine start pose leaning) |
| stand_24_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s2: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s2: pose misread (policy saw lying, engine start pose leaning) |
| stand_24_lying_pos | bolt:lying | pos | eval | 3/3 | 94.2 | 2/3 | 62.6 | -31.6 | - | s75: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_24_standing_rule_larger | bolt:standing | rule | eval | 2/3 | 67.8 | 2/3 | 61.4 | -6.3 | s62: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s62: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held) |
| stand_24_standing_rule_shorter | bolt:standing | rule | eval | 3/3 | 101.7 | 0/3 | 0.0 | -101.7 | - | s16: pose misread (policy saw lying, engine start pose standing); s17: pose misread (policy saw lying, engine start pose standing); s18: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_30_leaning_pos_tray | bolt:leaning | pos | eval | 0/3 | 0.0 | 0/3 | 0.7 | +0.7 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s40: pose misread (policy saw lying, engine start pose leaning); s41: pose misread (policy saw lying, engine start pose leaning); s42: pose misread (policy saw lying, engine start pose leaning) |
| stand_30_leaning_rule_longer | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s28: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray); s29: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s30: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s28: pose misread (policy saw lying, engine start pose leaning); s29: pose misread (policy saw lying, engine start pose leaning); s30: part not found (goal 0: look failed (fixture=True, target=False), skipping) |
| stand_30_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s6: pose misread (policy saw lying, engine start pose leaning); s7: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s6: pose misread (policy saw lying, engine start pose leaning); s7: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_30_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s8: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s8: pose misread (policy saw lying, engine start pose leaning) |
| stand_30_lying_pos_robot | bolt:lying | pos | eval | 2/3 | 62.2 | 2/3 | 62.2 | -0.0 | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping) | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping) |
| stand_30_lying_rule_larger | bolt:lying | rule | eval | 1/3 | 33.4 | 1/3 | 31.9 | -1.5 | s72: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray); s74: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s73: part not found (goal 0: look failed (fixture=True, target=False), skipping); s74: dropped / not delivered (d 210.6 mm, pose_ok False, released True, at_rest True, doneness 0.449) |
| stand_30_lying_rule_longer | bolt:lying | rule | eval | 2/3 | 62.1 | 2/3 | 62.3 | +0.2 | s20: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s22: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_30_standing_rule_longer | bolt:standing | rule | eval | 2/3 | 68.2 | 0/3 | 0.0 | -68.2 | s28: grasp missed (part barely moved (doneness 0.0, d 433.4 mm, Fmax 69.2 N): planned, pi) | s26: pose misread (policy saw lying, engine start pose standing); s27: pose misread (policy saw lying, engine start pose standing); s28: grasp missed (part barely moved (doneness 0.0, d 424.1 mm, Fmax 68.7 N): planned, pi) |
| tray_b16_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s52: grasp missed (part barely moved (doneness 0.0, d 175.5 mm, Fmax 64.7 N): planned, pi); s53: grasp missed (part barely moved (doneness 0.0, d 174.2 mm, Fmax 59.6 N): planned, pi) | s52: grasp missed (part barely moved (doneness 0.0, d 175.5 mm, Fmax 64.7 N): planned, pi); s53: grasp missed (part barely moved (doneness 0.0, d 174.2 mm, Fmax 59.6 N): planned, pi) |
| tray_b16_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s54: grasp missed (part barely moved (doneness 0.0, d 175.1 mm, Fmax 95.6 N): planned, pi) | s54: grasp missed (part barely moved (doneness 0.0, d 175.1 mm, Fmax 95.6 N): planned, pi) |
| tray_b24_leaning_size | bolt:leaning | size | eval | 1/2 | 48.3 | 1/2 | 48.3 | +0.0 | s12: grasp missed (part barely moved (doneness 0.0, d 185.9 mm, Fmax 95.5 N): planned, pi) | s12: grasp missed (part barely moved (doneness 0.0, d 185.9 mm, Fmax 95.5 N): planned, pi) |
| tray_b30_leaning_size | bolt:leaning | size | eval | 1/2 | 50.6 | 1/2 | 50.6 | +0.0 | s42: insertion missed / not seated (d 5.7 mm, pose_ok False, released True, at_rest True) | s42: insertion missed / not seated (d 5.7 mm, pose_ok False, released True, at_rest True) |

## Totals by goal type

| goal type | n | cand-0054n ok | cand-0054n mean | cand-0157-b ok | cand-0157-b mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 2 | 0 | 7.5 | 0 | 7.5 | +0.0 |
| bore | 8 | 6 | 65.8 | 5 | 54.6 | -11.2 |
| fixture | 6 | 1 | 18.6 | 2 | 28.2 | +9.6 |
| pair | 8 | 2 | 25.5 | 3 | 33.9 | +8.4 |
| stack | 6 | 1 | 14.9 | 1 | 14.9 | +0.0 |
| stand | 63 | 27 | 41.6 | 19 | 28.9 | -12.8 |
| tray | 10 | 5 | 48.8 | 5 | 48.8 | +0.0 |

## Totals by goal type x start pose

| goal type x start pose | n | cand-0054n ok | cand-0054n mean | cand-0157-b ok | cand-0157-b mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 2 | 0 | 7.5 | 0 | 7.5 | +0.0 |
| bore / bolt:leaning | 8 | 6 | 65.8 | 5 | 54.6 | -11.2 |
| fixture / bolt:leaning+nut:lying | 3 | 1 | 32.2 | 2 | 55.4 | +23.1 |
| fixture / bolt:leaning+nut:on_edge | 3 | 0 | 5.0 | 0 | 1.0 | -4.0 |
| pair / bolt:leaning+nut:lying | 5 | 2 | 37.0 | 3 | 50.6 | +13.5 |
| pair / bolt:leaning+nut:on_edge | 3 | 0 | 6.2 | 0 | 6.2 | +0.0 |
| stack / bolt:leaning+washer:lying | 6 | 1 | 14.9 | 1 | 14.9 | +0.0 |
| stand / bolt:leaning | 27 | 0 | 0.0 | 0 | 0.1 | +0.1 |
| stand / bolt:lying | 18 | 13 | 67.7 | 11 | 57.4 | -10.3 |
| stand / bolt:standing | 18 | 14 | 78.1 | 8 | 43.5 | -34.6 |
| tray / bolt:leaning | 10 | 5 | 48.8 | 5 | 48.8 | +0.0 |

## Totals by wording kind

| wording kind | n | cand-0054n ok | cand-0054n mean | cand-0157-b ok | cand-0157-b mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bare | 3 | 3 | 96.8 | 3 | 96.8 | +0.0 |
| pos | 18 | 10 | 53.5 | 8 | 43.1 | -10.4 |
| rule | 44 | 19 | 42.3 | 13 | 27.5 | -14.8 |
| size | 38 | 10 | 24.8 | 11 | 26.6 | +1.8 |

## Totals by profile

| profile | n | cand-0054n ok | cand-0054n mean | cand-0157-b ok | cand-0157-b mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| eval | 92 | 39 | 41.2 | 32 | 32.8 | -8.3 |
| public | 11 | 3 | 24.7 | 3 | 24.3 | -0.4 |

all: cand-0054n 42/103 mean 39.4, >150 N 10; cand-0157-b 35/103 mean 31.9, >150 N 15
