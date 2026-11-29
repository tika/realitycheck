# Coverage matrix summary

candidate: d05both keanucz/realitycheck-policy c9a71c7 (CPU, complete)

136 cells, 329 episodes, 310 completed (94%), mean score 86.6; protective stops 0; episodes over 150 N 9 (max 714 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 5/6 | 65.2 | 0/1 | 0.8 | 5/7 | 71% | 537! | 0 |
| bore | 32/32 | 87.0 | 3/3 | 91.5 | 35/35 | 100% | 67 | 0 |
| fixture | 15/16 | 78.1 | 5/6 | 73.2 | 20/22 | 91% | 256! | 0 |
| mixed | 7/8 | 73.4 | - | - | 7/8 | 88% | 714! | 0 |
| nuts2 | 2/4 | 49.8 | - | - | 2/4 | 50% | 57 | 0 |
| pair | 33/36 | 76.8 | 5/5 | 79.9 | 38/41 | 93% | 68 | 0 |
| pocket | 18/20 | 85.3 | 3/3 | 102.7 | 21/23 | 91% | 39 | 0 |
| ring | 14/14 | 94.8 | 2/2 | 90.2 | 16/16 | 100% | 38 | 0 |
| stack | 18/20 | 73.3 | 5/5 | 81.7 | 23/25 | 92% | 96 | 0 |
| stand | 73/76 | 93.1 | 7/7 | 93.5 | 80/83 | 96% | 292! | 0 |
| tray | 43/44 | 99.0 | 5/5 | 101.2 | 48/49 | 98% | 278! | 0 |
| tray2 | 5/6 | 78.5 | 1/1 | 96.5 | 6/7 | 86% | 332! | 0 |
| washer_hole | 8/8 | 94.4 | 1/1 | 101.1 | 9/9 | 100% | 88 | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 2/2 | 79.9 | - | - | 2/2 | 100% | 52 | 0 |
| bolts2 / bolt16:lying+bolt30:lying | 1/2 | 36.9 | 0/1 | 0.8 | 1/3 | 33% | 537! | 0 |
| bolts2 / bolt24:standing+bolt30:lying | 2/2 | 78.8 | - | - | 2/2 | 100% | 27 | 0 |
| bore / bolt:leaning | 8/8 | 84.1 | - | - | 8/8 | 100% | 67 | 0 |
| bore / bolt:lying | 16/16 | 91.4 | 3/3 | 91.5 | 19/19 | 100% | 47 | 0 |
| bore / bolt:standing | 8/8 | 81.1 | - | - | 8/8 | 100% | 33 | 0 |
| fixture / bolt:leaning+nut:lying | 2/2 | 80.8 | 1/1 | 78.6 | 3/3 | 100% | 60 | 0 |
| fixture / bolt:leaning+nut:on_edge | 1/2 | 41.6 | 0/1 | 9.0 | 1/3 | 33% | 119 | 0 |
| fixture / bolt:lying+nut:lying | 8/8 | 87.1 | 3/3 | 89.4 | 11/11 | 100% | 35 | 0 |
| fixture / bolt:lying+nut:on_edge | 2/2 | 75.3 | 1/1 | 83.6 | 3/3 | 100% | 256! | 0 |
| fixture / bolt:standing+nut:on_edge | 2/2 | 78.7 | - | - | 2/2 | 100% | 29 | 0 |
| mixed / bolt:lying+nut:lying | 2/2 | 81.5 | - | - | 2/2 | 100% | 51 | 0 |
| mixed / bolt:lying+washer:lying | 2/2 | 80.5 | - | - | 2/2 | 100% | 58 | 0 |
| mixed / bolt:standing+nut:on_edge | 1/2 | 37.2 | - | - | 1/2 | 50% | 714! | 0 |
| mixed / nut:lying+washer:lying | 2/2 | 94.3 | - | - | 2/2 | 100% | 140 | 0 |
| nuts2 / nut24:lying+nut36:lying | 2/2 | 91.0 | - | - | 2/2 | 100% | 3 | 0 |
| nuts2 / nut30:on_edge+nut36:lying | 0/2 | 8.6 | - | - | 0/2 | 0% | 57 | 0 |
| pair / bolt:leaning+nut:lying | 4/4 | 77.8 | 1/1 | 83.3 | 5/5 | 100% | 62 | 0 |
| pair / bolt:leaning+nut:on_edge | 2/2 | 74.4 | 1/1 | 75.4 | 3/3 | 100% | 26 | 0 |
| pair / bolt:lying+nut:lying | 20/22 | 79.5 | 3/3 | 80.3 | 23/25 | 92% | 68 | 0 |
| pair / bolt:lying+nut:on_edge | 3/4 | 61.1 | - | - | 3/4 | 75% | 41 | 0 |
| pair / bolt:standing+nut:lying | 2/2 | 80.8 | - | - | 2/2 | 100% | 27 | 0 |
| pair / bolt:standing+nut:on_edge | 2/2 | 76.1 | - | - | 2/2 | 100% | 4 | 0 |
| pocket / nut:lying | 12/12 | 100.1 | 3/3 | 102.7 | 15/15 | 100% | 2 | 0 |
| pocket / nut:on_edge | 6/8 | 63.1 | - | - | 6/8 | 75% | 39 | 0 |
| ring / bolt:standing+washer:lying | 12/12 | 92.9 | 2/2 | 90.2 | 14/14 | 100% | 38 | 0 |
| ring / bolt:standing+washer:lying+decoy:standing | 2/2 | 105.9 | - | - | 2/2 | 100% | 32 | 0 |
| stack / bolt:leaning+washer:lying | 4/4 | 79.7 | 2/2 | 81.8 | 6/6 | 100% | 72 | 0 |
| stack / bolt:lying+washer:lying | 8/10 | 67.2 | 2/2 | 84.7 | 10/12 | 83% | 96 | 0 |
| stack / bolt:standing+washer:lying | 6/6 | 79.1 | 1/1 | 75.4 | 7/7 | 100% | 90 | 0 |
| stand / bolt:leaning | 21/24 | 77.2 | 3/3 | 87.7 | 24/27 | 89% | 292! | 0 |
| stand / bolt:lying | 26/26 | 96.4 | 3/3 | 95.3 | 29/29 | 100% | 100 | 0 |
| stand / bolt:standing | 26/26 | 104.4 | 1/1 | 105.6 | 27/27 | 100% | 36 | 0 |
| tray / bolt:leaning | 7/8 | 81.8 | 2/2 | 93.8 | 9/10 | 90% | 140 | 0 |
| tray / bolt:lying | 12/12 | 104.9 | 1/1 | 105.5 | 13/13 | 100% | 53 | 0 |
| tray / bolt:standing | 8/8 | 104.6 | 1/1 | 107.0 | 9/9 | 100% | 45 | 0 |
| tray / nut:lying | 6/6 | 104.1 | - | - | 6/6 | 100% | 46 | 0 |
| tray / nut:on_edge | 6/6 | 92.9 | - | - | 6/6 | 100% | 278! | 0 |
| tray / washer:lying | 4/4 | 105.7 | 1/1 | 106.1 | 5/5 | 100% | 34 | 0 |
| tray2 / bolt:lying+nut:lying | 2/2 | 95.7 | 1/1 | 96.5 | 3/3 | 100% | 40 | 0 |
| tray2 / bolt:standing+washer:lying | 1/2 | 53.1 | - | - | 1/2 | 50% | 50 | 0 |
| tray2 / nut_a:on_edge+nut_b:lying | 2/2 | 86.5 | - | - | 2/2 | 100% | 332! | 0 |
| washer_hole / washer:lying | 8/8 | 94.4 | 1/1 | 101.1 | 9/9 | 100% | 88 | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:leaning | 36/40 | 79.5 | 5/5 | 90.1 | 41/45 | 91% | 292! | 0 |
| bolt:leaning+nut:lying | 6/6 | 78.8 | 2/2 | 80.9 | 8/8 | 100% | 62 | 0 |
| bolt:leaning+nut:on_edge | 3/4 | 58.0 | 1/2 | 42.2 | 4/6 | 67% | 119 | 0 |
| bolt:leaning+washer:lying | 4/4 | 79.7 | 2/2 | 81.8 | 6/6 | 100% | 72 | 0 |
| bolt:lying | 54/54 | 96.8 | 7/7 | 95.1 | 61/61 | 100% | 100 | 0 |
| bolt:lying+nut:lying | 32/34 | 82.3 | 7/7 | 86.5 | 39/41 | 95% | 68 | 0 |
| bolt:lying+nut:on_edge | 5/6 | 65.9 | 1/1 | 83.6 | 6/7 | 86% | 256! | 0 |
| bolt:lying+washer:lying | 10/12 | 69.5 | 2/2 | 84.7 | 12/14 | 86% | 96 | 0 |
| bolt:standing | 42/42 | 100.0 | 2/2 | 106.3 | 44/44 | 100% | 45 | 0 |
| bolt:standing+nut:lying | 2/2 | 80.8 | - | - | 2/2 | 100% | 27 | 0 |
| bolt:standing+nut:on_edge | 5/6 | 64.0 | - | - | 5/6 | 83% | 714! | 0 |
| bolt:standing+washer:lying | 21/22 | 86.7 | 3/3 | 85.3 | 24/25 | 96% | 90 | 0 |
| bolt_a:leaning+bolt_b:lying | 2/2 | 79.9 | - | - | 2/2 | 100% | 52 | 0 |
| bolt_a:lying+bolt_b:lying | 1/2 | 36.9 | 0/1 | 0.8 | 1/3 | 33% | 537! | 0 |
| bolt_a:standing+bolt_b:lying | 2/2 | 78.8 | - | - | 2/2 | 100% | 27 | 0 |
| nut:lying | 18/18 | 101.4 | 3/3 | 102.7 | 21/21 | 100% | 46 | 0 |
| nut:lying+washer:lying | 2/2 | 94.3 | - | - | 2/2 | 100% | 140 | 0 |
| nut:on_edge | 12/14 | 75.9 | - | - | 12/14 | 86% | 278! | 0 |
| nut_a:lying+nut_b:lying | 2/2 | 91.0 | - | - | 2/2 | 100% | 3 | 0 |
| nut_a:on_edge+nut_b:lying | 2/4 | 47.5 | - | - | 2/4 | 50% | 332! | 0 |
| washer:lying | 12/12 | 98.2 | 2/2 | 103.6 | 14/14 | 100% | 88 | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bare | 23/24 | 91.2 | 4/4 | 103.0 | 27/28 | 96% | 60 | 0 |
| pos | 25/26 | 92.2 | 1/1 | 84.4 | 26/27 | 96% | 292! | 0 |
| rule | 72/76 | 88.0 | 4/5 | 71.0 | 76/81 | 94% | 256! | 0 |
| size | 153/164 | 84.5 | 28/29 | 86.8 | 181/193 | 94% | 714! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| - | 273/290 | 86.7 | 37/39 | 86.4 | 310/329 | 94% | 714! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| insertion missed / not seated | 7 | 6 | 254.2 | pocket_24_on_edge_size(2), p2_leaning_on_edge_rule(1), nuts2_30_36_on_edge_lying(1), pair_16_24_lying_lying(1), pair_16_36_lying_lying_nb(1), pair_16_36_lying_on_edge(1) |
| wrong part | 3 | 3 | 168.4 | stack_24_lying_rule_smaller(2), stand_24_leaning_size(1) |
| time out | 3 | 2 | 77.0 | bolts2_16_30_lying_lying(2), mixed_bore30_nut24tray(1) |
| grasp missed | 2 | 2 | 63.8 | stand_30_leaning_pos_tray(1), tray_b30_leaning_size(1) |
| dropped / not delivered | 2 | 2 | 60.8 | stand_24_leaning_rule_larger(1), tray2_b30_w33_standing(1) |
| pose misread | 1 | 1 | 25.8 | p2_leaning_on_edge_rule(1) |
| parse wrong | 1 | 1 | 19.4 | nuts2_30_36_on_edge_lying(1) |

## Decline reasons (plan declined rows, grouped)


## Cells scoring exactly 0 on every row (declines / decoy zeroes)


## Cells failing on every row

- nuts2_30_36_on_edge_lying: eval:8 9.6 insertion missed / not seated; eval:9 7.5 parse wrong
- pocket_24_on_edge_size: eval:26 4.2 insertion missed / not seated; eval:27 4.2 insertion missed / not seated
- stack_24_lying_rule_smaller: eval:72 1.0 wrong part; eval:73 1.1 wrong part

## Policy time guard (hold steps answered while a slow /act step ran)

0 of 329 rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call cost); max act_s 15.3 s per episode. CPU-container rows can differ from GPU rows here only through these holds.

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- mixed_bore30_nut24tray:1:eval (mixed, bolt:standing+nut:on_edge) Fmax 714.4 N at step 732/1200 stage execute/nut_m24_0_tray_grasp ok False stop -; trace 729:222(execute/nut_m24_0_tray_grasp) 730:375(execute/nut_m24_0_tray_grasp) 731:553(execute/nut_m24_0_tray_grasp) 732:714(execute/nut_m24_0_tray_grasp)
- bolts2_16_30_lying_lying:39:eval (bolts2, bolt16:lying+bolt30:lying) Fmax 536.8 N at step 325/559 stage execute/bolt_m30x100_0_grasp ok True stop -; trace 318:356(execute/bolt_m30x100_0_grasp) 323:419(execute/bolt_m30x100_0_grasp) 324:479(execute/bolt_m30x100_0_grasp) 325:537(execute/bolt_m30x100_0_grasp)
- tray2_n24_n36:49:eval (tray2, nut_a:on_edge+nut_b:lying) Fmax 332.2 N at step 513/541 stage execute/nut_m36_0_tray_place ok True stop -; trace 513:332(execute/nut_m36_0_tray_place)
- bolts2_16_30_lying_lying:40:public (bolts2, bolt16:lying+bolt30:lying) Fmax 308.8 N at step 712/1200 stage execute/bolt_m30x100_0_turn ok False stop -; trace 712:309(execute/bolt_m30x100_0_turn)
- stand_30_leaning_pos_tray:42:eval (stand, bolt:leaning) Fmax 291.8 N at step 295/742 stage execute/bolt_m30x100_1_stand_grasp ok False stop -; trace 53:254(execute/bolt_m30x100_1_stand_grasp) 174:282(execute/bolt_m30x100_1_stand_grasp) 295:292(execute/bolt_m30x100_1_stand_grasp)
- tray_n36_on_edge_size:49:eval (tray, nut:on_edge) Fmax 278.4 N at step 377/386 stage execute/nut_m36_0_tray_place ok True stop -; trace 377:278(execute/nut_m36_0_tray_place)
- p2_lying_on_edge_rule:44:eval (fixture, bolt:lying+nut:on_edge) Fmax 256.0 N at step 323/711 stage execute/nut_m30_0_laydown ok True stop -; trace 292:253(execute/nut_m30_0_laydown) 293:254(execute/nut_m30_0_laydown) 294:254(execute/nut_m30_0_laydown) 295:254(execute/nut_m30_0_laydown)
- bolts2_16_30_lying_lying:38:eval (bolts2, bolt16:lying+bolt30:lying) Fmax 236.8 N at step 770/1200 stage execute/bolt_m30x100_0_turn ok False stop -; trace 762:201(execute/bolt_m30x100_0_turn) 766:233(execute/bolt_m30x100_0_turn) 770:237(execute/bolt_m30x100_0_turn)
- stand_24_leaning_size:1:eval (stand, bolt:leaning) Fmax 163.2 N at step 176/417 stage execute/bolt_m24x70_0_stand_place ok False stop -; trace 170:147(execute/bolt_m24x70_0_stand_place) 176:163(execute/bolt_m24x70_0_stand_place)

over-150 N rows by stage at the peak: tray_place 2, turn 2, tray_grasp 1, grasp 1, stand_grasp 1, laydown 1, stand_place 1
over-150 N rows by goal type: bolts2 3/7, fixture 1/22, mixed 1/8, stand 2/83, tray 1/49, tray2 1/7
