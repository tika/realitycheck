# Failure examples with stage traces (tools/coverage/results/ring2_e08g-726771c)

## parse wrong (61 rows, 1208.0 weighted points)
- `r2_24_h30_lying:68:eval` score 1.6, 491 steps: g0: washer planned into bore_m30 (a stack), its goal is onto the standing bolt_m24x70 [0/2 met]
  - instruction: Slide the washer over the standing M24 bolt; also seat the M30 bolt in its hole.
  - trace: posefit final stage done; stages 0:survey 23:execute/washer_m33_0_grasp 97:execute/washer_m33_0_place 155:execute/bolt_m30x100_0_grasp 223:execute/bolt_m30x100_0_turn 320:execute/bolt_m30x100_0_insert 346:execute/done
- `r2_24_h16_lying:12:eval` score 2.1, 503 steps: g0: washer planned into bore_m16 (a stack), its goal is onto the standing bolt_m24x70 [0/2 met]
  - instruction: Put the washer onto the M24 bolt standing on its head, and put the M16 bolt in its matching hole.
  - trace: posefit final stage done; stages 0:survey 23:execute/washer_m33_0_grasp 98:execute/washer_m33_0_place 160:execute/bolt_m16x50_0_grasp 235:execute/bolt_m16x50_0_turn 308:execute/bolt_m16x50_0_insert 358:execute/done
- `r2_30_h16_decoy24:47:eval` score 2.1, 515 steps: g0: washer planned into bore_m16 (a stack), its goal is onto the standing bolt_m30x100 [0/2 met]
  - instruction: Drop the washer over the shank of the upright M30 bolt and push the M16 bolt home in the hole sized for it.
  - trace: posefit final stage done; stages 0:survey 23:execute/washer_m33_0_grasp 97:execute/washer_m33_0_place 151:execute/bolt_m16x50_0_grasp 212:execute/bolt_m16x50_0_turn 273:execute/bolt_m16x50_0_insert 370:execute/done

## insertion missed / not seated (3 rows, 58.1 weighted points)
- `r2_24_s16_leaning:58:eval` score 7.5, 827 steps: g0: washer ring toss missed the bolt: ends 9.4 mm off [1/2 met]
  - instruction: Place the washer around the standing M24 bolt and stand the M16 bolt on its head in the tray.
  - trace: posefit final stage done; stages 0:survey 23:execute/washer_m33_0_grasp 95:execute/washer_m33_0_ring_toss 161:execute/bolt_m16x50_0_laydown 364:execute/bolt_m16x50_0_stand_grasp 466:execute/bolt_m16x50_0_stand_place 682:execute/done
- `r2_30_p24_lying:6:eval` score 7.5, 399 steps: g0: washer ring toss missed the bolt: ends 14.1 mm off [1/2 met]
  - instruction: Slide the washer over the standing M30 bolt; also place the M24 nut in its hex pocket.
  - trace: posefit final stage done; stages 0:survey 23:execute/washer_m33_0_grasp 96:execute/washer_m33_0_ring_toss 141:execute/nut_m24_0_grasp 189:execute/nut_m24_0_place 254:execute/done

