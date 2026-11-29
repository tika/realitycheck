# Coverage: posefit-v2 vs c04c (329 common starts)

| cell | start pose | wording | prof | posefit-v2 ok/n | mean | c04c ok/n | mean | d mean | posefit-v2 failures | c04c failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2_16_24_leaning_lying | bolt16:leaning+bolt24:lying | size | eval | 0/2 | 4.7 | 0/2 | 4.7 | +0.0 | s68: time out (g0: d 87.3 mm, pose_ok False, released False, at_rest True [1/2 met]); s69: time out (g0: d 85.1 mm, pose_ok False, released False, at_rest True [0/2 met]) | s68: time out (g0: d 87.3 mm, pose_ok False, released False, at_rest True [1/2 met]); s69: time out (g0: d 85.1 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| bolts2_16_30_lying_lying | bolt16:lying+bolt30:lying | size | eval | 1/2 | 37.2 | 1/2 | 40.2 | +3.0 | s38: time out (g0: d 369.7 mm, pose_ok False, released True, at_rest True [0/2 met]) | s38: wrong part (g1: bolt_b in wrong seat bore_m24 [1/2 met] (survey read the parts as:) |
| bolts2_16_30_lying_lying | bolt16:lying+bolt30:lying | size | public | 0/1 | 7.5 | 0/1 | 7.5 | +0.0 | s40: wrong part (g1: bolt_b in wrong seat bore_m24 [1/2 met] (survey read the parts as:) | s40: wrong part (g1: bolt_b in wrong seat bore_m24 [1/2 met] (survey read the parts as:) |
| bolts2_24_30_standing_lying | bolt24:standing+bolt30:lying | size | eval | 1/2 | 45.1 | 1/2 | 45.1 | +0.0 | s57: time out (g0: d 122.9 mm, pose_ok False, released False, at_rest True [1/2 met]) | s57: time out (g0: d 122.9 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| bore_16_leaning_size | bolt:leaning | size | eval | 2/2 | 88.5 | 2/2 | 88.5 | +0.0 | - | - |
| bore_16_lying_pos | bolt:lying | pos | eval | 2/2 | 96.3 | 2/2 | 96.3 | +0.0 | - | - |
| bore_16_lying_rule_smaller | bolt:lying | rule | eval | 2/2 | 94.3 | 2/2 | 94.3 | +0.0 | - | - |
| bore_16_lying_size | bolt:lying | size | eval | 2/2 | 89.3 | 2/2 | 89.3 | +0.0 | - | - |
| bore_16_lying_size | bolt:lying | size | public | 1/1 | 82.9 | 1/1 | 82.9 | +0.0 | - | - |
| bore_16_standing_size | bolt:standing | size | eval | 2/2 | 83.2 | 2/2 | 83.2 | +0.0 | - | - |
| bore_24_leaning_rule_shorter | bolt:leaning | rule | eval | 2/2 | 82.5 | 2/2 | 82.5 | +0.0 | - | - |
| bore_24_leaning_size | bolt:leaning | size | eval | 2/2 | 83.8 | 2/2 | 83.8 | +0.0 | - | - |
| bore_24_lying_pos | bolt:lying | pos | eval | 2/2 | 88.3 | 2/2 | 88.3 | +0.0 | - | - |
| bore_24_lying_size | bolt:lying | size | eval | 2/2 | 93.8 | 2/2 | 93.8 | +0.0 | - | - |
| bore_24_lying_size | bolt:lying | size | public | 1/1 | 101.1 | 1/1 | 101.1 | +0.0 | - | - |
| bore_24_standing_rule_longer | bolt:standing | rule | eval | 2/2 | 83.0 | 2/2 | 83.0 | +0.0 | - | - |
| bore_24_standing_size | bolt:standing | size | eval | 2/2 | 81.5 | 2/2 | 81.5 | +0.0 | - | - |
| bore_30_leaning_size | bolt:leaning | size | eval | 2/2 | 77.3 | 2/2 | 77.3 | +0.0 | - | - |
| bore_30_lying_bare | bolt:lying | bare | eval | 2/2 | 85.8 | 2/2 | 85.8 | +0.0 | - | - |
| bore_30_lying_rule_larger | bolt:lying | rule | eval | 2/2 | 83.2 | 2/2 | 83.2 | +0.0 | - | - |
| bore_30_lying_size | bolt:lying | size | eval | 2/2 | 99.8 | 2/2 | 99.8 | +0.0 | - | - |
| bore_30_lying_size | bolt:lying | size | public | 1/1 | 90.6 | 1/1 | 90.6 | +0.0 | - | - |
| bore_30_standing_size | bolt:standing | size | eval | 1/2 | 40.8 | 1/2 | 40.8 | +0.0 | s17: size misread (bolt_m30x100 not among the survey's parts; same-shape parts read: bolt) | s17: size misread (bolt_m30x100 not among the survey's parts; same-shape parts read: bolt) |
| mixed_bore24_washer16 | bolt:lying+washer:lying | size | eval | 2/2 | 75.7 | 2/2 | 80.5 | +4.8 | - | - |
| mixed_bore30_nut24tray | bolt:standing+nut:on_edge | size | eval | 1/2 | 37.2 | 1/2 | 37.2 | +0.0 | s1: time out (g0: d 108.8 mm, pose_ok False, released True, at_rest True [0/2 met]) | s1: time out (g0: d 109.1 mm, pose_ok False, released True, at_rest True [0/2 met]) |
| mixed_pocket36_washer_tray | nut:lying+washer:lying | size | eval | 2/2 | 89.8 | 2/2 | 89.8 | +0.0 | - | - |
| mixed_stand24_pocket30 | bolt:lying+nut:lying | size | eval | 2/2 | 79.9 | 2/2 | 79.9 | +0.0 | - | - |
| nuts2_24_36_lying_lying | nut24:lying+nut36:lying | size | eval | 2/2 | 79.9 | 2/2 | 79.9 | +0.0 | - | - |
| nuts2_30_36_on_edge_lying | nut30:on_edge+nut36:lying | size | eval | 0/2 | 8.6 | 0/2 | 8.6 | +0.0 | s8: insertion missed / not seated (g1: d 7.1 mm, pose_ok False, released True, at_rest True [1/2 met]); s9: parse wrong (parsed 1 goals [('nut', 'pocket')], true [('nut', 'pocket'), ('nut', ') | s8: insertion missed / not seated (g1: d 7.4 mm, pose_ok False, released True, at_rest True [1/2 met]); s9: parse wrong (parsed 1 goals [('nut', 'pocket')], true [('nut', 'pocket'), ('nut', ') |
| p1_bolt_leaning | bolt:leaning | bare | eval | 2/2 | 94.0 | 2/2 | 94.0 | +0.0 | - | - |
| p1_bolt_leaning | bolt:leaning | bare | public | 1/1 | 93.6 | 1/1 | 93.6 | +0.0 | - | - |
| p1_bolt_lying | bolt:lying | bare | eval | 2/2 | 105.0 | 2/2 | 105.0 | +0.0 | - | - |
| p1_bolt_lying | bolt:lying | bare | public | 1/1 | 105.5 | 1/1 | 105.5 | +0.0 | - | - |
| p1_bolt_standing | bolt:standing | bare | eval | 2/2 | 106.2 | 2/2 | 106.2 | +0.0 | - | - |
| p1_bolt_standing | bolt:standing | bare | public | 1/1 | 106.8 | 1/1 | 106.8 | +0.0 | - | - |
| p1_washer_lying | washer:lying | bare | eval | 2/2 | 105.9 | 2/2 | 105.9 | +0.0 | - | - |
| p1_washer_lying | washer:lying | bare | public | 1/1 | 106.1 | 1/1 | 106.1 | +0.0 | - | - |
| p2_leaning_lying_rule | bolt:leaning+nut:lying | rule | eval | 0/2 | 0.9 | 0/2 | 0.9 | +0.0 | s52: time out (g0: d 86.2 mm, pose_ok False, released False, at_rest True [0/2 met]); s53: time out (g0: d 88.7 mm, pose_ok False, released False, at_rest True [0/2 met]) | s52: time out (g0: d 86.2 mm, pose_ok False, released False, at_rest True [0/2 met]); s53: time out (g0: d 88.7 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| p2_leaning_lying_rule | bolt:leaning+nut:lying | rule | public | 1/1 | 78.7 | 1/1 | 78.7 | +0.0 | - | - |
| p2_leaning_on_edge_rule | bolt:leaning+nut:on_edge | rule | eval | 0/2 | 4.2 | 0/2 | 4.2 | +0.0 | s68: pose misread (g0: policy saw lying, engine start pose leaning [1/2 met]); s69: time out (g0: d 87.0 mm, pose_ok False, released False, at_rest True [0/2 met]) | s68: pose misread (g0: policy saw lying, engine start pose leaning [1/2 met]); s69: time out (g0: d 87.0 mm, pose_ok False, released False, at_rest True [0/2 met]) |
| p2_leaning_on_edge_rule | bolt:leaning+nut:on_edge | rule | public | 0/1 | 9.0 | 0/1 | 9.0 | +0.0 | s70: insertion missed / not seated (g1: d 73.8 mm, pose_ok False, released True, at_rest True [1/2 met]) | s70: insertion missed / not seated (g1: d 73.8 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| p2_lying_lying_pos | bolt:lying+nut:lying | pos | eval | 2/2 | 85.7 | 2/2 | 85.7 | +0.0 | - | - |
| p2_lying_lying_pos | bolt:lying+nut:lying | pos | public | 1/1 | 76.3 | 1/1 | 76.3 | +0.0 | - | - |
| p2_lying_lying_rule | bolt:lying+nut:lying | rule | eval | 2/2 | 83.2 | 2/2 | 83.2 | +0.0 | - | - |
| p2_lying_lying_rule | bolt:lying+nut:lying | rule | public | 1/1 | 88.6 | 1/1 | 88.6 | +0.0 | - | - |
| p2_lying_lying_shorter | bolt:lying+nut:lying | rule | eval | 2/2 | 83.2 | 2/2 | 83.2 | +0.0 | - | - |
| p2_lying_lying_shorter | bolt:lying+nut:lying | rule | public | 1/1 | 88.6 | 1/1 | 88.6 | +0.0 | - | - |
| p2_lying_on_edge_rule | bolt:lying+nut:on_edge | rule | eval | 2/2 | 78.8 | 2/2 | 78.8 | +0.0 | - | - |
| p2_lying_on_edge_rule | bolt:lying+nut:on_edge | rule | public | 1/1 | 78.5 | 1/1 | 78.5 | +0.0 | - | - |
| p2like_24_24_larger_standing | bolt:standing+nut:on_edge | rule | eval | 2/2 | 78.8 | 2/2 | 75.2 | -3.7 | - | - |
| p2like_30_36_larger | bolt:lying+nut:lying | rule | eval | 2/2 | 84.9 | 2/2 | 84.9 | +0.0 | - | - |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | eval | 2/2 | 81.8 | 2/2 | 81.8 | +0.0 | - | - |
| pair_16_24_leaning_lying | bolt:leaning+nut:lying | size | public | 1/1 | 75.6 | 1/1 | 75.6 | +0.0 | - | - |
| pair_16_24_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 86.0 | 2/2 | 86.0 | +0.0 | - | - |
| pair_16_30_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 83.6 | 2/2 | 83.6 | +0.0 | - | - |
| pair_16_30_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 81.1 | 1/1 | 81.1 | +0.0 | - | - |
| pair_16_36_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 85.2 | 2/2 | 85.2 | +0.0 | - | - |
| pair_16_36_lying_lying_nb | bolt:lying+nut:lying | size | eval | 1/2 | 50.4 | 1/2 | 50.4 | +0.0 | s47: insertion missed / not seated (g0: d 5.0 mm, pose_ok False, released False, at_rest True [1/2 met]) | s47: insertion missed / not seated (g0: d 5.0 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| pair_16_36_lying_on_edge | bolt:lying+nut:on_edge | size | eval | 1/2 | 43.1 | 1/2 | 44.0 | +0.9 | s19: insertion missed / not seated (g1: d 7.7 mm, pose_ok False, released True, at_rest True [1/2 met]) | s19: insertion missed / not seated (g1: d 7.7 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| pair_24_24_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 88.7 | 2/2 | 88.7 | +0.0 | - | - |
| pair_24_24_lying_on_edge | bolt:lying+nut:on_edge | size | eval | 1/2 | 46.2 | 1/2 | 46.2 | +0.0 | s23: insertion missed / not seated (g1: d 4.3 mm, pose_ok False, released True, at_rest True [1/2 met]) | s23: insertion missed / not seated (g1: d 4.3 mm, pose_ok False, released True, at_rest True [1/2 met]) |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | eval | 2/2 | 78.5 | 2/2 | 78.5 | +0.0 | - | - |
| pair_24_30_leaning_on_edge | bolt:leaning+nut:on_edge | size | public | 1/1 | 76.4 | 1/1 | 76.4 | +0.0 | - | - |
| pair_24_30_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 77.9 | 2/2 | 77.9 | +0.0 | - | - |
| pair_24_30_lying_lying_ord | bolt:lying+nut:lying | size | eval | 2/2 | 83.2 | 2/2 | 83.2 | +0.0 | - | - |
| pair_24_30_standing_lying | bolt:standing+nut:lying | size | eval | 2/2 | 79.5 | 2/2 | 79.5 | +0.0 | - | - |
| pair_24_36_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 80.2 | 2/2 | 80.2 | +0.0 | - | - |
| pair_24_36_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 87.3 | 1/1 | 87.3 | +0.0 | - | - |
| pair_30_24_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 88.2 | 2/2 | 88.2 | +0.0 | - | - |
| pair_30_24_lying_lying | bolt:lying+nut:lying | size | public | 1/1 | 73.1 | 1/1 | 73.1 | +0.0 | - | - |
| pair_30_30_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 81.9 | 2/2 | 81.9 | +0.0 | - | - |
| pair_30_30_standing_on_edge | bolt:standing+nut:on_edge | size | eval | 1/2 | 42.4 | 1/2 | 42.4 | +0.0 | s71: size misread (g0: bolt_m30x100 not among the survey's parts; same-shape parts read: ) | s71: size misread (g0: bolt_m30x100 not among the survey's parts; same-shape parts read: ) |
| pair_30_36_leaning_lying | bolt:leaning+nut:lying | size | eval | 2/2 | 73.5 | 2/2 | 73.5 | +0.0 | - | - |
| pair_30_36_lying_lying | bolt:lying+nut:lying | size | eval | 2/2 | 85.8 | 2/2 | 85.8 | +0.0 | - | - |
| pocket_24_lying_rule_smaller | nut:lying | rule | eval | 2/2 | 105.2 | 2/2 | 105.2 | +0.0 | - | - |
| pocket_24_lying_size | nut:lying | size | eval | 2/2 | 93.7 | 2/2 | 93.7 | +0.0 | - | - |
| pocket_24_lying_size | nut:lying | size | public | 1/1 | 105.8 | 1/1 | 105.8 | +0.0 | - | - |
| pocket_24_on_edge_size | nut:on_edge | size | eval | 0/2 | 4.2 | 0/2 | 4.2 | +0.0 | s26: insertion missed / not seated (d 6.7 mm, pose_ok False, released True, at_rest True); s27: insertion missed / not seated (d 4.7 mm, pose_ok False, released True, at_rest True) | s26: insertion missed / not seated (d 6.7 mm, pose_ok False, released True, at_rest True); s27: insertion missed / not seated (d 4.7 mm, pose_ok False, released True, at_rest True) |
| pocket_30_lying_pos | nut:lying | pos | eval | 2/2 | 101.8 | 2/2 | 101.8 | +0.0 | - | - |
| pocket_30_lying_size | nut:lying | size | eval | 1/2 | 42.7 | 1/2 | 42.7 | +0.0 | s11: size misread (nut_m30 not among the survey's parts; same-shape parts read: nut_m36, ) | s11: size misread (nut_m30 not among the survey's parts; same-shape parts read: nut_m36, ) |
| pocket_30_lying_size | nut:lying | size | public | 1/1 | 103.7 | 1/1 | 103.7 | +0.0 | - | - |
| pocket_30_on_edge_bare | nut:on_edge | bare | eval | 2/2 | 81.3 | 2/2 | 81.3 | +0.0 | - | - |
| pocket_30_on_edge_size | nut:on_edge | size | eval | 1/2 | 44.9 | 1/2 | 44.9 | +0.0 | s45: wrong part (nut in wrong seat hex_m36 (survey read the parts as: nut_m36 on_edge () | s45: wrong part (nut in wrong seat hex_m36 (survey read the parts as: nut_m36 on_edge () |
| pocket_36_lying_rule_larger | nut:lying | rule | eval | 2/2 | 104.0 | 2/2 | 104.4 | +0.4 | - | - |
| pocket_36_lying_size | nut:lying | size | eval | 2/2 | 95.5 | 2/2 | 94.7 | -0.8 | - | - |
| pocket_36_lying_size | nut:lying | size | public | 1/1 | 86.4 | 1/1 | 86.4 | +0.0 | - | - |
| pocket_36_on_edge_size | nut:on_edge | size | eval | 2/2 | 84.2 | 2/2 | 84.0 | -0.1 | - | - |
| ring_24_standing_bare | bolt:standing+washer:lying | bare | eval | 0/2 | 0.0 | 2/2 | 102.7 | +102.7 | s30: parse wrong (parsed 0 goals [], true [('washer', None)]); s31: parse wrong (parsed 0 goals [], true [('washer', None)]) | - |
| ring_24_standing_decoy_standing | bolt:standing+washer:lying+decoy:standing | size | eval | 0/2 | 0.6 | 2/2 | 105.9 | +105.4 | s66: wrong part (washer aimed at bolt_m30x100, the goal bolt is bolt_m24x70); s67: wrong part (washer aimed at bolt_m30x100, the goal bolt is bolt_m24x70) | - |
| ring_24_standing_size | bolt:standing+washer:lying | size | eval | 2/2 | 99.6 | 2/2 | 99.6 | +0.0 | - | - |
| ring_24_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 96.2 | 1/1 | 96.2 | +0.0 | - | - |
| ring_30_standing_bare | bolt:standing+washer:lying | bare | eval | 1/2 | 42.1 | 2/2 | 84.8 | +42.7 | s10: parse wrong (parsed 0 goals [], true [('washer', None)]) | - |
| ring_30_standing_nut_decoy | bolt:standing+washer:lying | size | eval | 2/2 | 99.9 | 2/2 | 94.5 | -5.4 | - | - |
| ring_30_standing_rule_larger | bolt:standing+washer:lying | rule | eval | 1/2 | 44.4 | 2/2 | 87.2 | +42.8 | s76: wrong part (washer aimed at bolt_m24x70, the goal bolt is bolt_m30x100) | - |
| ring_30_standing_size | bolt:standing+washer:lying | size | eval | 2/2 | 83.1 | 2/2 | 82.9 | -0.1 | - | - |
| ring_30_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 84.2 | 1/1 | 84.1 | -0.1 | - | - |
| stack_24_leaning_size | bolt:leaning+washer:lying | size | eval | 1/2 | 45.2 | 1/2 | 43.5 | -1.8 | s45: time out (g1: d 119.8 mm, pose_ok False, released False, at_rest True [1/2 met]) | s45: time out (g1: d 120.4 mm, pose_ok False, released False, at_rest True [1/2 met]) |
| stack_24_leaning_size | bolt:leaning+washer:lying | size | public | 0/1 | 0.0 | 1/1 | 84.9 | +84.9 | s46: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) | - |
| stack_24_lying_rule_smaller | bolt:lying+washer:lying | rule | eval | 0/2 | 0.3 | 0/2 | 1.1 | +0.7 | s72: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h); s73: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) | s72: wrong part (g0: bolt in wrong seat bore_m30 [0/2 met]); s73: wrong part (g0: bolt in wrong seat bore_m30 [0/2 met]) |
| stack_24_lying_size | bolt:lying+washer:lying | size | eval | 1/2 | 45.2 | 2/2 | 77.6 | +32.3 | s55: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) | - |
| stack_24_lying_size | bolt:lying+washer:lying | size | public | 1/1 | 81.2 | 1/1 | 81.8 | +0.6 | - | - |
| stack_24_lying_unordered | bolt:lying+washer:lying | size | eval | 2/2 | 93.1 | 2/2 | 85.9 | -7.2 | - | - |
| stack_24_standing_size | bolt:standing+washer:lying | size | eval | 1/2 | 40.4 | 2/2 | 79.2 | +38.8 | s53: insertion missed / not seated (g0: d 9.7 mm, pose_ok False, released True, at_rest True [0/2 met]) | - |
| stack_24_standing_size | bolt:standing+washer:lying | size | public | 1/1 | 78.3 | 1/1 | 75.4 | -2.9 | - | - |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | eval | 2/2 | 78.5 | 2/2 | 81.1 | +2.6 | - | - |
| stack_30_leaning_size | bolt:leaning+washer:lying | size | public | 1/1 | 78.4 | 1/1 | 78.8 | +0.4 | - | - |
| stack_30_lying_rule_larger | bolt:lying+washer:lying | rule | eval | 0/2 | 0.5 | 2/2 | 85.6 | +85.1 | s26: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h); s27: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) | - |
| stack_30_lying_size | bolt:lying+washer:lying | size | eval | 1/2 | 46.4 | 2/2 | 86.1 | +39.7 | s51: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) | - |
| stack_30_lying_size | bolt:lying+washer:lying | size | public | 1/1 | 74.5 | 1/1 | 87.6 | +13.1 | - | - |
| stack_30_standing_bare | bolt:standing+washer:lying | bare | eval | 0/2 | 0.0 | 2/2 | 77.4 | +77.4 | s4: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h); s5: parse wrong (parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'h) | - |
| stack_30_standing_size | bolt:standing+washer:lying | size | eval | 2/2 | 74.7 | 2/2 | 80.8 | +6.1 | - | - |
| stand_16_leaning_rule_smaller | bolt:leaning | rule | eval | 3/3 | 87.4 | 3/3 | 87.4 | +0.0 | - | - |
| stand_16_leaning_size | bolt:leaning | size | eval | 2/2 | 89.5 | 2/2 | 89.5 | +0.0 | - | - |
| stand_16_leaning_size | bolt:leaning | size | public | 1/1 | 87.6 | 1/1 | 87.6 | +0.0 | - | - |
| stand_16_lying_rule_shorter | bolt:lying | rule | eval | 3/3 | 95.2 | 3/3 | 95.2 | +0.0 | - | - |
| stand_16_lying_rule_smaller | bolt:lying | rule | eval | 3/3 | 93.3 | 3/3 | 93.3 | +0.0 | - | - |
| stand_16_lying_size | bolt:lying | size | eval | 2/2 | 95.8 | 2/2 | 95.8 | +0.0 | - | - |
| stand_16_lying_size | bolt:lying | size | public | 1/1 | 89.7 | 1/1 | 89.7 | +0.0 | - | - |
| stand_16_standing_bare | bolt:standing | bare | eval | 2/2 | 105.3 | 2/2 | 105.3 | +0.0 | - | - |
| stand_16_standing_pos_robot | bolt:standing | pos | eval | 3/3 | 105.4 | 3/3 | 105.4 | +0.0 | - | - |
| stand_16_standing_pos_tray | bolt:standing | pos | eval | 3/3 | 105.3 | 3/3 | 105.3 | +0.0 | - | - |
| stand_16_standing_rule_smaller | bolt:standing | rule | eval | 3/3 | 104.7 | 3/3 | 104.7 | +0.0 | - | - |
| stand_16_standing_size | bolt:standing | size | eval | 2/2 | 104.7 | 2/2 | 104.7 | +0.0 | - | - |
| stand_24_leaning_pos_robot | bolt:leaning | pos | eval | 3/3 | 90.0 | 3/3 | 90.0 | +0.0 | - | - |
| stand_24_leaning_rule_larger | bolt:leaning | rule | eval | 3/3 | 88.0 | 2/3 | 59.6 | -28.4 | - | s39: dropped / not delivered (d 132.6 mm, pose_ok False, released True, at_rest True, doneness 0.334) |
| stand_24_leaning_rule_shorter | bolt:leaning | rule | eval | 3/3 | 83.8 | 3/3 | 83.8 | +0.0 | - | - |
| stand_24_leaning_size | bolt:leaning | size | eval | 1/2 | 44.6 | 1/2 | 44.6 | +0.0 | s1: wrong part (decoy decoy in tray) | s1: wrong part (decoy decoy in tray) |
| stand_24_leaning_size | bolt:leaning | size | public | 1/1 | 88.6 | 1/1 | 88.6 | +0.0 | - | - |
| stand_24_lying_pos | bolt:lying | pos | eval | 3/3 | 92.0 | 3/3 | 92.0 | +0.0 | - | - |
| stand_24_lying_size | bolt:lying | size | eval | 2/2 | 93.8 | 2/2 | 93.8 | +0.0 | - | - |
| stand_24_lying_size | bolt:lying | size | public | 1/1 | 96.1 | 1/1 | 96.1 | +0.0 | - | - |
| stand_24_standing_rule_larger | bolt:standing | rule | eval | 3/3 | 105.2 | 3/3 | 105.2 | +0.0 | - | - |
| stand_24_standing_rule_shorter | bolt:standing | rule | eval | 3/3 | 104.9 | 3/3 | 104.9 | +0.0 | - | - |
| stand_24_standing_size | bolt:standing | size | eval | 2/2 | 104.5 | 2/2 | 104.5 | +0.0 | - | - |
| stand_24_standing_size | bolt:standing | size | public | 1/1 | 105.7 | 1/1 | 105.7 | +0.0 | - | - |
| stand_30_leaning_pos_tray | bolt:leaning | pos | eval | 2/3 | 58.6 | 2/3 | 58.6 | +0.0 | s42: grasp missed (goal 0: grasp missed (posefit stage bolt_m30x100_1_stand_grasp failed)) | s42: grasp missed (goal 0: grasp missed (posefit stage bolt_m30x100_1_stand_grasp failed)) |
| stand_30_leaning_rule_longer | bolt:leaning | rule | eval | 3/3 | 90.0 | 3/3 | 90.0 | +0.0 | - | - |
| stand_30_leaning_size | bolt:leaning | size | eval | 2/2 | 88.3 | 2/2 | 88.3 | +0.0 | - | - |
| stand_30_leaning_size | bolt:leaning | size | public | 1/1 | 86.9 | 1/1 | 86.9 | +0.0 | - | - |
| stand_30_lying_bare | bolt:lying | bare | eval | 2/2 | 94.8 | 2/2 | 94.8 | +0.0 | - | - |
| stand_30_lying_pos_robot | bolt:lying | pos | eval | 3/3 | 101.4 | 3/3 | 101.4 | +0.0 | - | - |
| stand_30_lying_rule_larger | bolt:lying | rule | eval | 3/3 | 97.0 | 3/3 | 97.0 | +0.0 | - | - |
| stand_30_lying_rule_longer | bolt:lying | rule | eval | 3/3 | 100.9 | 3/3 | 100.9 | +0.0 | - | - |
| stand_30_lying_size | bolt:lying | size | eval | 2/2 | 98.6 | 2/2 | 98.6 | +0.0 | - | - |
| stand_30_lying_size | bolt:lying | size | public | 1/1 | 100.0 | 1/1 | 100.0 | +0.0 | - | - |
| stand_30_standing_rule_longer | bolt:standing | rule | eval | 1/3 | 30.9 | 1/3 | 30.9 | +0.0 | s26: dropped / not delivered (d 169.3 mm, pose_ok False, released True, at_rest True, doneness 0.551); s28: dropped / not delivered (d 202.2 mm, pose_ok False, released True, at_rest True, doneness 0.384) | s26: dropped / not delivered (d 169.3 mm, pose_ok False, released True, at_rest True, doneness 0.551); s28: dropped / not delivered (d 202.2 mm, pose_ok False, released True, at_rest True, doneness 0.384) |
| stand_30_standing_size | bolt:standing | size | eval | 0/2 | 2.4 | 0/2 | 2.4 | +0.0 | s62: dropped / not delivered (d 171.0 mm, pose_ok False, released True, at_rest True, doneness 0.465); s63: dropped / not delivered (d 162.2 mm, pose_ok False, released True, at_rest True, doneness 0.663) | s62: dropped / not delivered (d 171.0 mm, pose_ok False, released True, at_rest True, doneness 0.465); s63: dropped / not delivered (d 162.2 mm, pose_ok False, released True, at_rest True, doneness 0.663) |
| tray2_b24_n30 | bolt:lying+nut:lying | size | eval | 0/2 | 7.5 | 0/2 | 7.5 | +0.0 | s66: parse wrong (parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tr); s67: parse wrong (parsed 1 goals [('nut', 'tray')], true [('bolt', 'tray'), ('nut', 'tra) | s66: parse wrong (parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tr); s67: parse wrong (parsed 1 goals [('nut', 'tray')], true [('bolt', 'tray'), ('nut', 'tra) |
| tray2_b24_n30 | bolt:lying+nut:lying | size | public | 0/1 | 7.5 | 0/1 | 7.5 | +0.0 | s68: parse wrong (parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tr) | s68: parse wrong (parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tr) |
| tray2_b30_w33_standing | bolt:standing+washer:lying | bare | eval | 0/2 | 7.5 | 0/2 | 7.5 | +0.0 | s58: parse wrong (parsed 1 goals [('washer', 'tray')], true [('bolt', 'tray'), ('washer'); s59: parse wrong (parsed 1 goals [('washer', 'tray')], true [('bolt', 'tray'), ('washer') | s58: parse wrong (parsed 1 goals [('washer', 'tray')], true [('bolt', 'tray'), ('washer'); s59: parse wrong (parsed 1 goals [('washer', 'tray')], true [('bolt', 'tray'), ('washer') |
| tray2_n24_n36 | nut_a:on_edge+nut_b:lying | size | eval | 2/2 | 86.5 | 2/2 | 86.5 | +0.0 | - | - |
| tray_b16_leaning_size | bolt:leaning | size | eval | 2/2 | 93.8 | 2/2 | 93.8 | +0.0 | - | - |
| tray_b16_leaning_size | bolt:leaning | size | public | 1/1 | 93.9 | 1/1 | 93.9 | +0.0 | - | - |
| tray_b16_lying_rule_shorter | bolt:lying | rule | eval | 2/2 | 104.8 | 2/2 | 104.8 | +0.0 | - | - |
| tray_b16_lying_size | bolt:lying | size | eval | 2/2 | 105.0 | 2/2 | 105.0 | +0.0 | - | - |
| tray_b16_standing_size | bolt:standing | size | eval | 2/2 | 105.4 | 2/2 | 105.4 | +0.0 | - | - |
| tray_b24_leaning_size | bolt:leaning | size | eval | 2/2 | 93.4 | 2/2 | 93.4 | +0.0 | - | - |
| tray_b24_lying_size | bolt:lying | size | eval | 2/2 | 105.0 | 2/2 | 105.0 | +0.0 | - | - |
| tray_b24_standing_size | bolt:standing | size | eval | 2/2 | 105.5 | 2/2 | 105.5 | +0.0 | - | - |
| tray_b30_leaning_size | bolt:leaning | size | eval | 1/2 | 46.1 | 1/2 | 46.1 | +0.0 | s43: grasp missed (part barely moved (doneness 0.0, d 318.1 mm, Fmax 68.9 N): planned, pi) | s43: grasp missed (part barely moved (doneness 0.0, d 308.4 mm, Fmax 68.9 N): planned, pi) |
| tray_b30_lying_rule_larger | bolt:lying | rule | eval | 2/2 | 104.7 | 2/2 | 104.7 | +0.0 | - | - |
| tray_b30_lying_size | bolt:lying | size | eval | 2/2 | 104.6 | 2/2 | 104.6 | +0.0 | - | - |
| tray_b30_standing_size | bolt:standing | size | eval | 2/2 | 98.3 | 2/2 | 98.3 | +0.0 | - | - |
| tray_n24_lying_size | nut:lying | size | eval | 2/2 | 104.2 | 2/2 | 104.2 | +0.0 | - | - |
| tray_n24_on_edge_size | nut:on_edge | size | eval | 2/2 | 93.4 | 2/2 | 93.4 | +0.0 | - | - |
| tray_n30_lying_size | nut:lying | size | eval | 1/2 | 52.5 | 1/2 | 52.5 | +0.0 | s59: size misread (nut_m30 not among the survey's parts; same-shape parts read: nut_m36, ) | s59: size misread (nut_m30 not among the survey's parts; same-shape parts read: nut_m36, ) |
| tray_n30_on_edge_size | nut:on_edge | size | eval | 2/2 | 93.8 | 2/2 | 93.8 | +0.0 | - | - |
| tray_n36_lying_size | nut:lying | size | eval | 2/2 | 104.1 | 2/2 | 104.1 | +0.0 | - | - |
| tray_n36_on_edge_size | nut:on_edge | size | eval | 2/2 | 91.4 | 2/2 | 91.4 | +0.0 | - | - |
| tray_w33_lying_rule | washer:lying | rule | eval | 2/2 | 105.5 | 2/2 | 105.5 | +0.0 | - | - |
| washer_hole_16 | washer:lying | size | eval | 1/2 | 48.2 | 2/2 | 97.7 | +49.4 | s38: error (KeyError: 'bolt') | - |
| washer_hole_24 | washer:lying | size | eval | 0/2 | 3.2 | 2/2 | 105.3 | +102.2 | s72: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: ); s73: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: ) | - |
| washer_hole_24 | washer:lying | size | public | 0/1 | 3.2 | 1/1 | 101.1 | +97.9 | s74: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m24 (+ parse: ) | - |
| washer_hole_30 | washer:lying | size | eval | 1/2 | 49.4 | 2/2 | 83.0 | +33.6 | s57: parse wrong (washer_m33 planned into bore_m16, its goal seat is bore_m30 (+ parse: ) | - |
| washer_hole_30_rule | washer:lying | rule | eval | 2/2 | 93.4 | 2/2 | 91.8 | -1.6 | - | - |

## Totals by goal type

| goal type | n | posefit-v2 ok | posefit-v2 mean | c04c ok | c04c mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 7 | 2 | 25.9 | 2 | 26.8 | +0.9 |
| bore | 35 | 34 | 85.1 | 34 | 85.1 | +0.0 |
| fixture | 22 | 17 | 64.5 | 17 | 64.2 | -0.3 |
| mixed | 8 | 7 | 70.7 | 7 | 71.9 | +1.2 |
| nuts2 | 4 | 2 | 44.2 | 2 | 44.2 | +0.0 |
| pair | 41 | 37 | 74.8 | 37 | 74.8 | +0.0 |
| pocket | 23 | 19 | 78.7 | 19 | 78.7 | -0.0 |
| ring | 16 | 10 | 57.5 | 16 | 93.5 | +36.0 |
| stack | 25 | 14 | 46.4 | 22 | 72.2 | +25.8 |
| stand | 83 | 77 | 89.2 | 76 | 88.1 | -1.0 |
| tray | 49 | 47 | 97.0 | 47 | 97.0 | +0.0 |
| tray2 | 7 | 2 | 30.1 | 2 | 30.1 | +0.0 |
| washer_hole | 9 | 4 | 43.5 | 9 | 95.2 | +51.7 |

## Totals by goal type x start pose

| goal type x start pose | n | posefit-v2 ok | posefit-v2 mean | c04c ok | c04c mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 2 | 0 | 4.7 | 0 | 4.7 | +0.0 |
| bolts2 / bolt16:lying+bolt30:lying | 3 | 1 | 27.3 | 1 | 29.3 | +2.0 |
| bolts2 / bolt24:standing+bolt30:lying | 2 | 1 | 45.1 | 1 | 45.1 | +0.0 |
| bore / bolt:leaning | 8 | 8 | 83.0 | 8 | 83.0 | +0.0 |
| bore / bolt:lying | 19 | 19 | 91.4 | 19 | 91.4 | +0.0 |
| bore / bolt:standing | 8 | 7 | 72.1 | 7 | 72.1 | +0.0 |
| fixture / bolt:leaning+nut:lying | 3 | 1 | 26.8 | 1 | 26.8 | +0.0 |
| fixture / bolt:leaning+nut:on_edge | 3 | 0 | 5.8 | 0 | 5.8 | +0.0 |
| fixture / bolt:lying+nut:lying | 11 | 11 | 84.3 | 11 | 84.3 | +0.0 |
| fixture / bolt:lying+nut:on_edge | 3 | 3 | 78.7 | 3 | 78.7 | +0.0 |
| fixture / bolt:standing+nut:on_edge | 2 | 2 | 78.8 | 2 | 75.2 | -3.7 |
| mixed / bolt:lying+nut:lying | 2 | 2 | 79.9 | 2 | 79.9 | +0.0 |
| mixed / bolt:lying+washer:lying | 2 | 2 | 75.7 | 2 | 80.5 | +4.8 |
| mixed / bolt:standing+nut:on_edge | 2 | 1 | 37.2 | 1 | 37.2 | +0.0 |
| mixed / nut:lying+washer:lying | 2 | 2 | 89.8 | 2 | 89.8 | +0.0 |
| nuts2 / nut24:lying+nut36:lying | 2 | 2 | 79.9 | 2 | 79.9 | +0.0 |
| nuts2 / nut30:on_edge+nut36:lying | 2 | 0 | 8.6 | 0 | 8.6 | +0.0 |
| pair / bolt:leaning+nut:lying | 5 | 5 | 77.3 | 5 | 77.3 | +0.0 |
| pair / bolt:leaning+nut:on_edge | 3 | 3 | 77.8 | 3 | 77.8 | +0.0 |
| pair / bolt:lying+nut:lying | 25 | 24 | 80.9 | 24 | 80.9 | +0.0 |
| pair / bolt:lying+nut:on_edge | 4 | 2 | 44.7 | 2 | 45.1 | +0.4 |
| pair / bolt:standing+nut:lying | 2 | 2 | 79.5 | 2 | 79.5 | +0.0 |
| pair / bolt:standing+nut:on_edge | 2 | 1 | 42.4 | 1 | 42.4 | +0.0 |
| pocket / nut:lying | 15 | 14 | 92.1 | 14 | 92.1 | -0.1 |
| pocket / nut:on_edge | 8 | 5 | 53.6 | 5 | 53.6 | -0.0 |
| ring / bolt:standing+washer:lying | 14 | 10 | 65.6 | 14 | 91.7 | +26.1 |
| ring / bolt:standing+washer:lying+decoy:standing | 2 | 0 | 0.6 | 2 | 105.9 | +105.4 |
| stack / bolt:leaning+washer:lying | 6 | 4 | 54.3 | 5 | 68.8 | +14.5 |
| stack / bolt:lying+washer:lying | 12 | 6 | 43.9 | 10 | 70.2 | +26.3 |
| stack / bolt:standing+washer:lying | 7 | 4 | 44.0 | 7 | 78.6 | +34.5 |
| stand / bolt:leaning | 27 | 25 | 81.5 | 24 | 78.4 | -3.2 |
| stand / bolt:lying | 29 | 29 | 96.3 | 29 | 96.3 | +0.0 |
| stand / bolt:standing | 27 | 23 | 89.2 | 23 | 89.2 | +0.0 |
| tray / bolt:leaning | 10 | 9 | 84.2 | 9 | 84.2 | +0.0 |
| tray / bolt:lying | 13 | 13 | 104.9 | 13 | 104.9 | +0.0 |
| tray / bolt:standing | 9 | 9 | 104.2 | 9 | 104.2 | +0.0 |
| tray / nut:lying | 6 | 5 | 87.0 | 5 | 87.0 | +0.0 |
| tray / nut:on_edge | 6 | 6 | 92.9 | 6 | 92.9 | +0.0 |
| tray / washer:lying | 5 | 5 | 105.8 | 5 | 105.8 | +0.0 |
| tray2 / bolt:lying+nut:lying | 3 | 0 | 7.5 | 0 | 7.5 | +0.0 |
| tray2 / bolt:standing+washer:lying | 2 | 0 | 7.5 | 0 | 7.5 | +0.0 |
| tray2 / nut_a:on_edge+nut_b:lying | 2 | 2 | 86.5 | 2 | 86.5 | +0.0 |
| washer_hole / washer:lying | 9 | 4 | 43.5 | 9 | 95.2 | +51.7 |

## Totals by wording kind

| wording kind | n | posefit-v2 ok | posefit-v2 mean | c04c ok | c04c mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| bare | 28 | 21 | 73.9 | 26 | 89.8 | +15.9 |
| pos | 27 | 26 | 91.8 | 26 | 91.8 | +0.0 |
| rule | 81 | 69 | 79.4 | 71 | 81.4 | +2.0 |
| size | 193 | 156 | 72.8 | 167 | 78.0 | +5.2 |

## Totals by profile

| profile | n | posefit-v2 ok | posefit-v2 mean | c04c ok | c04c mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| eval | 290 | 238 | 75.8 | 254 | 80.7 | +4.9 |
| public | 39 | 34 | 78.3 | 36 | 83.3 | +5.0 |

all: posefit-v2 272/329 mean 76.1, >150 N 17; c04c 290/329 mean 81.0, >150 N 15
