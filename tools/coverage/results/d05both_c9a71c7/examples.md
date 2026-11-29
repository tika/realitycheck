# Failure examples with stage traces (tools/coverage/results/d05both_c9a71c7)

## insertion missed / not seated (7 rows, 254.2 weighted points)
- `pair_16_24_lying_lying:17:eval` score 9.6, 501 steps: g1: d 2.7 mm, pose_ok False, released True, at_rest True [1/2 met]
  - instruction: Seat the M24 nut in its hex pocket and the M16 bolt in its hole.
  - trace: posefit final stage done; stages 0:survey 23:execute/nut_m24_0_grasp 93:execute/nut_m24_0_place 164:execute/bolt_m16x50_0_grasp 232:execute/bolt_m16x50_0_turn 301:execute/bolt_m16x50_0_insert 356:execute/done
- `pair_16_36_lying_lying_nb:47:eval` score 9.6, 480 steps: g0: d 5.0 mm, pose_ok False, released False, at_rest True [1/2 met]
  - instruction: First put the M36 nut in the hex pocket that matches its size, then the M16 bolt in the hole that matches its size.
  - trace: posefit final stage done; stages 0:survey 23:execute/nut_m36_0_grasp 92:execute/nut_m36_0_place 153:execute/bolt_m16x50_0_grasp 215:execute/bolt_m16x50_0_turn 280:execute/bolt_m16x50_0_insert 335:execute/done
- `pair_16_36_lying_on_edge:19:eval` score 9.6, 749 steps: g1: d 11.9 mm, pose_ok False, released True, at_rest True [1/2 met]
  - instruction: Insert the M16 bolt into the hole that matches its size, then seat the M36 nut in the hex pocket that matches its size.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m16x50_0_grasp 97:execute/bolt_m16x50_0_turn 174:execute/bolt_m16x50_0_insert 234:execute/nut_m36_0_laydown 415:execute/nut_m36_0_grasp 494:execute/nut_m36_0_place 604:execute/done

## wrong part (3 rows, 168.4 weighted points)
- `stack_24_lying_rule_smaller:72:eval` score 1.0, 479 steps: g0: bolt in wrong seat bore_m30 [0/2 met]
  - instruction: Centre the washer over the hole that matches the smaller bolt, then insert the smaller bolt through it.
  - trace: posefit final stage done; stages 0:survey 23:execute/washer_m33_0_grasp 98:execute/washer_m33_0_place 158:execute/bolt_m24x70_0_grasp 222:execute/bolt_m24x70_0_turn 287:execute/bolt_m24x70_0_insert 334:execute/done
- `stand_24_leaning_size:1:eval` score 0.0, 417 steps: decoy decoy in tray
  - instruction: Stand the M24 bolt on its head in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m24x70_0_stand_grasp 92:execute/bolt_m24x70_0_stand_place 272:execute/done

## time out (3 rows, 77.0 weighted points)
- `bolts2_16_30_lying_lying:40:public` score 0.8, 1200 steps: g0: d 311.9 mm, pose_ok False, released True, at_rest True [0/2 met]
  - instruction: Seat the M30 bolt and the M16 bolt in their holes.
  - trace: posefit final stage bolt_m30x100_0_insert; stages 0:survey 23:execute/bolt_m30x100_0_laydown 635:execute/bolt_m30x100_0_turn 728:execute/bolt_m30x100_0_insert
- `mixed_bore30_nut24tray:1:eval` score 1.5, 1200 steps: g0: d 109.1 mm, pose_ok False, released True, at_rest True [0/2 met]
  - instruction: Insert the M30 bolt into its matching hole and put the M24 nut in the tray.
  - trace: posefit final stage nut_m24_0_tray_grasp; stages 0:survey 23:execute/bolt_m30x100_0_laydown 406:execute/bolt_m30x100_0_grasp 516:execute/bolt_m30x100_0_turn 553:execute/bolt_m30x100_0_insert 588:execute/nut_m24_0_tray_grasp

## grasp missed (2 rows, 63.8 weighted points)
- `stand_30_leaning_pos_tray:42:eval` score 0.0, 742 steps: goal 0: grasp missed (posefit stage bolt_m30x100_1_stand_grasp failed)
  - instruction: Place the bolt nearer the tray in the tray, standing on its head.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m30x100_1_stand_grasp 405:execute/bolt_m30x100_1_stand_place 597:execute/done
- `tray_b30_leaning_size:43:eval` score 0.0, 588 steps: part barely moved (doneness 0.0, d 318.1 mm, Fmax 68.9 N): planned, picked nothing, held
  - instruction: Pick up the M30 bolt and place it in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m30x100_0_laydown 221:execute/bolt_m30x100_0_tray_grasp 395:execute/bolt_m30x100_0_tray_place 443:execute/done

## dropped / not delivered (2 rows, 60.8 weighted points)
- `stand_24_leaning_rule_larger:39:eval` score 1.4, 750 steps: d 132.6 mm, pose_ok False, released True, at_rest True, doneness 0.334: picked and moved, left away from the seat
  - instruction: Stand the larger bolt on its head in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m24x70_0_laydown 291:execute/bolt_m24x70_0_stand_grasp 332:execute/bolt_m24x70_0_stand_place 605:execute/done
- `tray2_b30_w33_standing:58:eval` score 9.0, 388 steps: g1: d 109.7 mm, pose_ok False, released True, at_rest True, doneness 0.719: picked and moved, left away from the seat [1/2 met]
  - instruction: Put the bolt and the washer in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/bolt_m30x100_0_tray_grasp 83:execute/bolt_m30x100_0_tray_place 136:execute/washer_m33_0_grasp 198:execute/washer_m33_0_place 243:execute/done

## pose misread (1 rows, 25.8 weighted points)
- `p2_leaning_on_edge_rule:68:eval` score 7.5, 737 steps: g0: policy saw lying, engine start pose leaning [1/2 met]
  - instruction: Seat the nut in its hex pocket and the smaller bolt in its hole.
  - trace: posefit final stage done; stages 0:survey 23:execute/nut_m30_0_laydown 182:execute/nut_m30_0_grasp 261:execute/nut_m30_0_place 325:execute/bolt_m16x50_0_grasp 382:execute/bolt_m16x50_0_turn 567:execute/bolt_m16x50_0_insert 592:execute/done

## parse wrong (1 rows, 19.4 weighted points)
- `nuts2_30_36_on_edge_lying:9:eval` score 7.5, 373 steps: parsed 1 goals [('nut', 'pocket')], true [('nut', 'pocket'), ('nut', 'pocket')]
  - instruction: Place the M36 nut and the M30 nut in their hex pockets.
  - trace: posefit final stage done; stages 0:survey 23:rescan 119:execute/nut_m36_0_grasp 173:execute/nut_m36_0_place 228:execute/done

