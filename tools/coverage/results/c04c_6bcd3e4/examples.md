# Failure examples with stage traces (tools/coverage/results/c04c_6bcd3e4)

## insertion missed / not seated (7 rows, 254.2 weighted points)
- `pair_16_36_lying_lying_nb:47:eval` score 9.6, 474 steps: g0: d 5.0 mm, pose_ok False, released False, at_rest True [1/2 met]
  - instruction: First put the M36 nut in the hex pocket that matches its size, then the M16 bolt in the hole that matches its size.
  - trace: posefit final stage done; stages 0:survey 23:execute/nut_m36_0_grasp 89:execute/nut_m36_0_place 147:execute/bolt_m16x50_0_grasp 209:execute/bolt_m16x50_0_turn 274:execute/bolt_m16x50_0_insert 329:execute/done
- `pair_16_36_lying_on_edge:19:eval` score 9.6, 697 steps: g1: d 7.7 mm, pose_ok False, released True, at_rest True [1/2 met]
  - instruction: Insert the M16 bolt into the hole that matches its size, then seat the M36 nut in the hex pocket that matches its size.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m16x50_0_grasp 97:execute/bolt_m16x50_0_turn 174:execute/bolt_m16x50_0_insert 234:execute/nut_m36_0_laydown 415:execute/nut_m36_0_grasp 490:execute/nut_m36_0_place 552:execute/done

## dropped / not delivered (5 rows, 248.7 weighted points)
- `stand_30_standing_size:62:eval` score 2.0, 433 steps: d 171.0 mm, pose_ok False, released True, at_rest True, doneness 0.465: picked and moved, left away from the seat
  - instruction: Stand the M30 bolt on its head in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m30x100_0_stand_grasp 82:execute/bolt_m30x100_0_stand_place 288:execute/done
- `stand_24_leaning_rule_larger:39:eval` score 1.4, 750 steps: d 132.6 mm, pose_ok False, released True, at_rest True, doneness 0.334: picked and moved, left away from the seat
  - instruction: Stand the larger bolt on its head in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m24x70_0_laydown 291:execute/bolt_m24x70_0_stand_grasp 332:execute/bolt_m24x70_0_stand_place 605:execute/done

## wrong part (6 rows, 241.3 weighted points)
- `stack_24_lying_rule_smaller:72:eval` score 1.0, 479 steps: g0: bolt in wrong seat bore_m30 [0/2 met]
  - instruction: Centre the washer over the hole that matches the smaller bolt, then insert the smaller bolt through it.
  - trace: posefit final stage done; stages 0:survey 23:execute/washer_m33_0_grasp 98:execute/washer_m33_0_place 158:execute/bolt_m24x70_0_grasp 222:execute/bolt_m24x70_0_turn 287:execute/bolt_m24x70_0_insert 334:execute/done
- `stand_24_leaning_size:1:eval` score 0.0, 417 steps: decoy decoy in tray
  - instruction: Stand the M24 bolt on its head in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m24x70_0_stand_grasp 92:execute/bolt_m24x70_0_stand_place 272:execute/done

## time out (8 rows, 202.4 weighted points)
- `stack_24_leaning_size:45:eval` score 8.4, 1200 steps: g1: d 120.4 mm, pose_ok False, released False, at_rest True [1/2 met]
  - instruction: Centre the washer over the M24 hole, then insert the M24 bolt through it.
  - trace: posefit final stage bolt_m24x70_0_insert; stages 0:survey 23:execute/washer_m33_0_grasp 97:execute/washer_m33_0_place 152:execute/bolt_m24x70_0_laydown 336:execute/bolt_m24x70_0_grasp 389:execute/bolt_m24x70_0_turn 458:execute/bolt_m24x70_0_insert
- `p2_leaning_lying_rule:52:eval` score 0.9, 1200 steps: g0: d 86.2 mm, pose_ok False, released False, at_rest True [0/2 met]
  - instruction: Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size.
  - trace: posefit final stage bolt_m16x50_0_insert; stages 0:survey 23:execute/bolt_m16x50_0_laydown 215:execute/bolt_m16x50_0_grasp 326:execute/bolt_m16x50_0_turn 399:execute/bolt_m16x50_0_insert

## size misread (4 rows, 169.7 weighted points)
- `bore_30_standing_size:17:eval` score 1.4, 574 steps: bolt_m30x100 not among the survey's parts; same-shape parts read: bolt_m24x70, bolt_m16x50
  - instruction: Seat the M30 bolt in its hole.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m24x70_0_laydown 196:execute/bolt_m24x70_0_grasp 343:execute/bolt_m24x70_0_turn 404:execute/bolt_m24x70_0_insert 429:execute/done
- `pair_30_30_standing_on_edge:71:eval` score 8.3, 908 steps: g0: bolt_m30x100 not among the survey's parts; same-shape parts read: bolt_m24x70, bolt_m16x50 [1/2 met]
  - instruction: Insert the M30 bolt into the hole that matches its size, then seat the M30 nut in the hex pocket that matches its size.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m24x70_0_laydown 199:execute/bolt_m24x70_0_grasp 350:execute/bolt_m24x70_0_turn 411:execute/bolt_m24x70_0_insert 447:execute/nut_m30_0_laydown 632:execute/nut_m30_0_grasp 707:execute/nut_m30_0_place 763:execute/done

## parse wrong (6 rows, 135.6 weighted points)
- `tray2_b24_n30:66:eval` score 7.5, 282 steps: parsed 1 goals [('bolt', 'tray')], true [('bolt', 'tray'), ('nut', 'tray')]
  - instruction: Place the M24 bolt in the tray, then the M30 nut.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m24x70_0_tray_grasp 90:execute/bolt_m24x70_0_tray_place 137:execute/done
- `nuts2_30_36_on_edge_lying:9:eval` score 7.5, 284 steps: parsed 1 goals [('nut', 'pocket')], true [('nut', 'pocket'), ('nut', 'pocket')]
  - instruction: Place the M36 nut and the M30 nut in their hex pockets.
  - trace: posefit final stage done; stages 0:survey 23:execute/nut_m36_0_grasp 87:execute/nut_m36_0_place 139:execute/done

## grasp missed (2 rows, 63.8 weighted points)
- `stand_30_leaning_pos_tray:42:eval` score 0.0, 737 steps: goal 0: grasp missed (posefit stage bolt_m30x100_1_stand_grasp failed)
  - instruction: Place the bolt nearer the tray in the tray, standing on its head.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m30x100_1_stand_grasp 399:execute/bolt_m30x100_1_stand_place 592:execute/done
- `tray_b30_leaning_size:43:eval` score 0.0, 588 steps: part barely moved (doneness 0.0, d 308.4 mm, Fmax 68.9 N): planned, picked nothing, held
  - instruction: Pick up the M30 bolt and place it in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m30x100_0_laydown 221:execute/bolt_m30x100_0_tray_grasp 395:execute/bolt_m30x100_0_tray_place 443:execute/done

## pose misread (1 rows, 25.8 weighted points)
- `p2_leaning_on_edge_rule:68:eval` score 7.5, 624 steps: g0: policy saw lying, engine start pose leaning [1/2 met]
  - instruction: Seat the nut in its hex pocket and the smaller bolt in its hole.
  - trace: posefit final stage done; stages 0:survey 23:execute/nut_m30_0_laydown 182:execute/nut_m30_0_grasp 257:execute/nut_m30_0_place 316:execute/bolt_m16x50_0_grasp 373:execute/bolt_m16x50_0_turn 454:execute/bolt_m16x50_0_insert 479:execute/done

