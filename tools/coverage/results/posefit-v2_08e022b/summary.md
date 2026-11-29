# Coverage matrix summary

candidate: PoseFit v2 tika/realitycheck tikadevin/posefit-integrated @ 08e022b (CPU)

136 cells, 329 episodes, 272 completed (83%), mean score 76.1; protective stops 0; episodes over 150 N 17 (max 714 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 2/6 | 29.0 | 0/1 | 7.5 | 2/7 | 29% | 537! | 0 |
| bore | 31/32 | 84.5 | 3/3 | 91.5 | 34/35 | 97% | 434! | 0 |
| fixture | 12/16 | 62.5 | 5/6 | 70.0 | 17/22 | 77% | 256! | 0 |
| mixed | 7/8 | 70.7 | - | - | 7/8 | 88% | 714! | 0 |
| nuts2 | 2/4 | 44.2 | - | - | 2/4 | 50% | 110 | 0 |
| pair | 32/36 | 74.2 | 5/5 | 78.7 | 37/41 | 90% | 600! | 0 |
| pocket | 16/20 | 75.7 | 3/3 | 98.6 | 19/23 | 83% | 124 | 0 |
| ring | 8/14 | 52.8 | 2/2 | 90.2 | 10/16 | 62% | 58 | 0 |
| stack | 10/20 | 42.4 | 4/5 | 62.5 | 14/25 | 56% | 480! | 0 |
| stand | 70/76 | 88.8 | 7/7 | 93.5 | 77/83 | 93% | 297! | 0 |
| tray | 42/44 | 96.5 | 5/5 | 101.2 | 47/49 | 96% | 278! | 0 |
| tray2 | 2/6 | 33.9 | 0/1 | 7.5 | 2/7 | 29% | 332! | 0 |
| washer_hole | 4/8 | 48.5 | 0/1 | 3.2 | 4/9 | 44% | 39 | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 0/2 | 4.7 | - | - | 0/2 | 0% | 127 | 0 |
| bolts2 / bolt16:lying+bolt30:lying | 1/2 | 37.2 | 0/1 | 7.5 | 1/3 | 33% | 537! | 0 |
| bolts2 / bolt24:standing+bolt30:lying | 1/2 | 45.1 | - | - | 1/2 | 50% | 210! | 0 |
| bore / bolt:leaning | 8/8 | 83.0 | - | - | 8/8 | 100% | 434! | 0 |
| bore / bolt:lying | 16/16 | 91.4 | 3/3 | 91.5 | 19/19 | 100% | 47 | 0 |
| bore / bolt:standing | 7/8 | 72.1 | - | - | 7/8 | 88% | 73 | 0 |
| fixture / bolt:leaning+nut:lying | 0/2 | 0.9 | 1/1 | 78.7 | 1/3 | 33% | 130 | 0 |
| fixture / bolt:leaning+nut:on_edge | 0/2 | 4.2 | 0/1 | 9.0 | 0/3 | 0% | 123 | 0 |
| fixture / bolt:lying+nut:lying | 8/8 | 84.3 | 3/3 | 84.5 | 11/11 | 100% | 58 | 0 |
| fixture / bolt:lying+nut:on_edge | 2/2 | 78.8 | 1/1 | 78.5 | 3/3 | 100% | 256! | 0 |
| fixture / bolt:standing+nut:on_edge | 2/2 | 78.8 | - | - | 2/2 | 100% | 130 | 0 |
| mixed / bolt:lying+nut:lying | 2/2 | 79.9 | - | - | 2/2 | 100% | 82 | 0 |
| mixed / bolt:lying+washer:lying | 2/2 | 75.7 | - | - | 2/2 | 100% | 31 | 0 |
| mixed / bolt:standing+nut:on_edge | 1/2 | 37.2 | - | - | 1/2 | 50% | 714! | 0 |
| mixed / nut:lying+washer:lying | 2/2 | 89.8 | - | - | 2/2 | 100% | 136 | 0 |
| nuts2 / nut24:lying+nut36:lying | 2/2 | 79.9 | - | - | 2/2 | 100% | 110 | 0 |
| nuts2 / nut30:on_edge+nut36:lying | 0/2 | 8.6 | - | - | 0/2 | 0% | 78 | 0 |
| pair / bolt:leaning+nut:lying | 4/4 | 77.7 | 1/1 | 75.6 | 5/5 | 100% | 108 | 0 |
| pair / bolt:leaning+nut:on_edge | 2/2 | 78.5 | 1/1 | 76.4 | 3/3 | 100% | 600! | 0 |
| pair / bolt:lying+nut:lying | 21/22 | 81.0 | 3/3 | 80.5 | 24/25 | 96% | 98 | 0 |
| pair / bolt:lying+nut:on_edge | 2/4 | 44.7 | - | - | 2/4 | 50% | 107 | 0 |
| pair / bolt:standing+nut:lying | 2/2 | 79.5 | - | - | 2/2 | 100% | 60 | 0 |
| pair / bolt:standing+nut:on_edge | 1/2 | 42.4 | - | - | 1/2 | 50% | 84 | 0 |
| pocket / nut:lying | 11/12 | 90.5 | 3/3 | 98.6 | 14/15 | 93% | 124 | 0 |
| pocket / nut:on_edge | 5/8 | 53.6 | - | - | 5/8 | 62% | 109 | 0 |
| ring / bolt:standing+washer:lying | 8/12 | 61.5 | 2/2 | 90.2 | 10/14 | 71% | 58 | 0 |
| ring / bolt:standing+washer:lying+decoy:standing | 0/2 | 0.6 | - | - | 0/2 | 0% | 32 | 0 |
| stack / bolt:leaning+washer:lying | 3/4 | 61.9 | 1/2 | 39.2 | 4/6 | 67% | 480! | 0 |
| stack / bolt:lying+washer:lying | 4/10 | 37.1 | 2/2 | 77.8 | 6/12 | 50% | 144 | 0 |
| stack / bolt:standing+washer:lying | 3/6 | 38.3 | 1/1 | 78.3 | 4/7 | 57% | 65 | 0 |
| stand / bolt:leaning | 22/24 | 80.8 | 3/3 | 87.7 | 25/27 | 93% | 297! | 0 |
| stand / bolt:lying | 26/26 | 96.4 | 3/3 | 95.3 | 29/29 | 100% | 100 | 0 |
| stand / bolt:standing | 22/26 | 88.6 | 1/1 | 105.7 | 23/27 | 85% | 81 | 0 |
| tray / bolt:leaning | 7/8 | 81.8 | 2/2 | 93.8 | 9/10 | 90% | 140 | 0 |
| tray / bolt:lying | 12/12 | 104.9 | 1/1 | 105.5 | 13/13 | 100% | 53 | 0 |
| tray / bolt:standing | 8/8 | 103.9 | 1/1 | 106.8 | 9/9 | 100% | 265! | 0 |
| tray / nut:lying | 5/6 | 87.0 | - | - | 5/6 | 83% | 46 | 0 |
| tray / nut:on_edge | 6/6 | 92.9 | - | - | 6/6 | 100% | 278! | 0 |
| tray / washer:lying | 4/4 | 105.7 | 1/1 | 106.1 | 5/5 | 100% | 34 | 0 |
| tray2 / bolt:lying+nut:lying | 0/2 | 7.5 | 0/1 | 7.5 | 0/3 | 0% | 47 | 0 |
| tray2 / bolt:standing+washer:lying | 0/2 | 7.5 | - | - | 0/2 | 0% | 34 | 0 |
| tray2 / nut_a:on_edge+nut_b:lying | 2/2 | 86.5 | - | - | 2/2 | 100% | 332! | 0 |
| washer_hole / washer:lying | 4/8 | 48.5 | 0/1 | 3.2 | 4/9 | 44% | 39 | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:leaning | 37/40 | 81.4 | 5/5 | 90.1 | 42/45 | 93% | 434! | 0 |
| bolt:leaning+nut:lying | 4/6 | 52.1 | 2/2 | 77.2 | 6/8 | 75% | 130 | 0 |
| bolt:leaning+nut:on_edge | 2/4 | 41.3 | 1/2 | 42.7 | 3/6 | 50% | 600! | 0 |
| bolt:leaning+washer:lying | 3/4 | 61.9 | 1/2 | 39.2 | 4/6 | 67% | 480! | 0 |
| bolt:lying | 54/54 | 96.8 | 7/7 | 95.1 | 61/61 | 100% | 100 | 0 |
| bolt:lying+nut:lying | 31/34 | 77.4 | 6/7 | 71.8 | 37/41 | 90% | 98 | 0 |
| bolt:lying+nut:on_edge | 4/6 | 56.1 | 1/1 | 78.5 | 5/7 | 71% | 256! | 0 |
| bolt:lying+washer:lying | 6/12 | 43.5 | 2/2 | 77.8 | 8/14 | 57% | 144 | 0 |
| bolt:standing | 37/42 | 88.4 | 2/2 | 106.2 | 39/44 | 89% | 265! | 0 |
| bolt:standing+nut:lying | 2/2 | 79.5 | - | - | 2/2 | 100% | 60 | 0 |
| bolt:standing+nut:on_edge | 4/6 | 52.8 | - | - | 4/6 | 67% | 714! | 0 |
| bolt:standing+washer:lying | 11/22 | 44.7 | 3/3 | 86.2 | 14/25 | 56% | 65 | 0 |
| bolt_a:leaning+bolt_b:lying | 0/2 | 4.7 | - | - | 0/2 | 0% | 127 | 0 |
| bolt_a:lying+bolt_b:lying | 1/2 | 37.2 | 0/1 | 7.5 | 1/3 | 33% | 537! | 0 |
| bolt_a:standing+bolt_b:lying | 1/2 | 45.1 | - | - | 1/2 | 50% | 210! | 0 |
| nut:lying | 16/18 | 89.3 | 3/3 | 98.6 | 19/21 | 90% | 124 | 0 |
| nut:lying+washer:lying | 2/2 | 89.8 | - | - | 2/2 | 100% | 136 | 0 |
| nut:on_edge | 11/14 | 70.4 | - | - | 11/14 | 79% | 278! | 0 |
| nut_a:lying+nut_b:lying | 2/2 | 79.9 | - | - | 2/2 | 100% | 110 | 0 |
| nut_a:on_edge+nut_b:lying | 2/4 | 47.5 | - | - | 2/4 | 50% | 332! | 0 |
| washer:lying | 8/12 | 67.6 | 1/2 | 54.6 | 9/14 | 64% | 39 | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bare | 17/24 | 69.0 | 4/4 | 103.0 | 21/28 | 75% | 71 | 0 |
| pos | 25/26 | 92.4 | 1/1 | 76.3 | 26/27 | 96% | 297! | 0 |
| rule | 65/76 | 80.1 | 4/5 | 68.7 | 69/81 | 85% | 256! | 0 |
| size | 131/164 | 72.2 | 25/29 | 76.7 | 156/193 | 81% | 714! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| - | 238/290 | 75.8 | 34/39 | 78.3 | 272/329 | 83% | 714! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| parse wrong | 22 | 19 | 937.2 | tray2_b24_n30(3), washer_hole_24(3), ring_24_standing_bare(2), stack_24_lying_rule_smaller(2), stack_30_lying_rule_larger(2), stack_30_standing_bare(2), tray2_b30_w33_standing(2), nuts2_30_36_on_edge_lying(1), ring_30_standing_bare(1), stack_24_leaning_size(1), stack_24_lying_size(1), stack_30_lying_size(1), washer_hole_30(1) |
| insertion missed / not seated | 8 | 7 | 294.8 | pocket_24_on_edge_size(2), p2_leaning_on_edge_rule(1), nuts2_30_36_on_edge_lying(1), pair_16_36_lying_lying_nb(1), pair_16_36_lying_on_edge(1), pair_24_24_lying_on_edge(1), stack_24_standing_size(1) |
| wrong part | 6 | 5 | 280.0 | ring_24_standing_decoy_standing(2), bolts2_16_30_lying_lying(1), pocket_30_on_edge_size(1), ring_30_standing_rule_larger(1), stand_24_leaning_size(1) |
| time out | 9 | 9 | 230.3 | bolts2_16_24_leaning_lying(2), p2_leaning_lying_rule(2), bolts2_16_30_lying_lying(1), bolts2_24_30_standing_lying(1), p2_leaning_on_edge_rule(1), mixed_bore30_nut24tray(1), stack_24_leaning_size(1) |
| dropped / not delivered | 4 | 4 | 206.9 | stand_30_standing_rule_longer(2), stand_30_standing_size(2) |
| size misread | 4 | 4 | 169.7 | bore_30_standing_size(1), pair_30_30_standing_on_edge(1), pocket_30_lying_size(1), tray_n30_lying_size(1) |
| grasp missed | 2 | 2 | 63.8 | stand_30_leaning_pos_tray(1), tray_b30_leaning_size(1) |
| pose misread | 1 | 1 | 25.8 | p2_leaning_on_edge_rule(1) |
| error | 1 | 1 | 21.2 | washer_hole_16(1) |

## Decline reasons (plan declined rows, grouped)


## Cells scoring exactly 0 on every row (declines / decoy zeroes)

- ring_24_standing_bare (ring, bolt:standing+washer:lying, bare): eval:30 parse wrong - parsed 0 goals [], true [('washer', None)]; eval:31 parse wrong - parsed 0 goals [], true [('washer', None)]
- stack_30_standing_bare (stack, bolt:standing+washer:lying, bare): eval:4 parse wrong - parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]; eval:5 parse wrong - parsed 1 goals [('bolt', None)], true [('washer', 'hole'), ('bolt', 'hole')]

## Cells failing on every row

- bolts2_16_24_leaning_lying: eval:68 8.4 time out; eval:69 0.9 time out
- nuts2_30_36_on_edge_lying: eval:8 9.6 insertion missed / not seated; eval:9 7.5 parse wrong
- p2_leaning_on_edge_rule: eval:68 7.5 pose misread; eval:69 0.9 time out; public:70 9.0 insertion missed / not seated
- pocket_24_on_edge_size: eval:26 4.2 insertion missed / not seated; eval:27 4.2 insertion missed / not seated
- ring_24_standing_decoy_standing: eval:66 0.0 wrong part; eval:67 1.1 wrong part
- stack_24_lying_rule_smaller: eval:72 0.0 parse wrong; eval:73 0.7 parse wrong
- stack_30_lying_rule_larger: eval:26 0.0 parse wrong; eval:27 1.0 parse wrong
- stand_30_standing_size: eval:62 2.0 dropped / not delivered; eval:63 2.8 dropped / not delivered
- tray2_b24_n30: eval:66 7.5 parse wrong; eval:67 7.5 parse wrong; public:68 7.5 parse wrong
- tray2_b30_w33_standing: eval:58 7.5 parse wrong; eval:59 7.5 parse wrong
- washer_hole_24: eval:72 3.2 parse wrong; eval:73 3.1 parse wrong; public:74 3.2 parse wrong

## Policy time guard (hold steps answered while a slow /act step ran)

0 of 329 rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call cost); max act_s 14.9 s per episode. CPU-container rows can differ from GPU rows here only through these holds.

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- mixed_bore30_nut24tray:1:eval (mixed, bolt:standing+nut:on_edge) Fmax 714.4 N at step 732/1200 stage execute/nut_m24_0_tray_grasp ok False stop -; trace 729:222(execute/nut_m24_0_tray_grasp) 730:375(execute/nut_m24_0_tray_grasp) 731:553(execute/nut_m24_0_tray_grasp) 732:714(execute/nut_m24_0_tray_grasp)
- pair_24_30_leaning_on_edge:78:public (pair, bolt:leaning+nut:on_edge) Fmax 599.6 N at step 429/918 stage execute/bolt_m24x70_0_insert ok True stop -; trace 424:166(execute/bolt_m24x70_0_insert) 426:232(execute/bolt_m24x70_0_insert) 427:328(execute/bolt_m24x70_0_insert) 429:600(execute/bolt_m24x70_0_insert)
- bolts2_16_30_lying_lying:39:eval (bolts2, bolt16:lying+bolt30:lying) Fmax 536.8 N at step 325/559 stage execute/bolt_m30x100_0_grasp ok True stop -; trace 318:356(execute/bolt_m30x100_0_grasp) 323:419(execute/bolt_m30x100_0_grasp) 324:479(execute/bolt_m30x100_0_grasp) 325:537(execute/bolt_m30x100_0_grasp)
- stack_24_leaning_size:46:public (stack, bolt:leaning+washer:lying) Fmax 480.0 N at step 54/1049 stage execute/bolt_m24x70_0_grasp ok False stop -; trace 53:191(execute/bolt_m24x70_0_grasp) 54:480(execute/bolt_m24x70_0_grasp)
- bore_24_leaning_size:31:eval (bore, bolt:leaning) Fmax 434.1 N at step 439/522 stage execute/bolt_m24x70_0_insert ok True stop -; trace 428:214(execute/bolt_m24x70_0_insert) 429:312(execute/bolt_m24x70_0_insert) 432:413(execute/bolt_m24x70_0_insert) 439:434(execute/bolt_m24x70_0_insert)
- pair_24_30_leaning_on_edge:76:eval (pair, bolt:leaning+nut:on_edge) Fmax 397.3 N at step 438/853 stage execute/bolt_m24x70_0_insert ok True stop -; trace 421:230(execute/bolt_m24x70_0_insert) 422:241(execute/bolt_m24x70_0_insert) 436:325(execute/bolt_m24x70_0_insert) 438:397(execute/bolt_m24x70_0_insert)
- tray2_n24_n36:49:eval (tray2, nut_a:on_edge+nut_b:lying) Fmax 332.2 N at step 513/541 stage execute/nut_m36_0_tray_place ok True stop -; trace 513:332(execute/nut_m36_0_tray_place)
- stand_30_leaning_pos_tray:42:eval (stand, bolt:leaning) Fmax 296.9 N at step 301/737 stage execute/bolt_m30x100_1_stand_grasp ok False stop -; trace 298:295(execute/bolt_m30x100_1_stand_grasp) 299:296(execute/bolt_m30x100_1_stand_grasp) 300:297(execute/bolt_m30x100_1_stand_grasp) 301:297(execute/bolt_m30x100_1_stand_grasp)
- tray_n36_on_edge_size:49:eval (tray, nut:on_edge) Fmax 278.4 N at step 377/386 stage execute/nut_m36_0_tray_place ok True stop -; trace 377:278(execute/nut_m36_0_tray_place)
- tray_b30_standing_size:71:eval (tray, bolt:standing) Fmax 264.9 N at step 286/287 stage execute/bolt_m24x70_0_tray_place ok True stop -; trace 283:242(execute/bolt_m24x70_0_tray_place) 284:255(execute/bolt_m24x70_0_tray_place) 285:262(execute/bolt_m24x70_0_tray_place) 286:265(execute/bolt_m24x70_0_tray_place)
- p2_lying_on_edge_rule:44:eval (fixture, bolt:lying+nut:on_edge) Fmax 256.0 N at step 323/705 stage execute/nut_m30_0_laydown ok True stop -; trace 292:253(execute/nut_m30_0_laydown) 293:254(execute/nut_m30_0_laydown) 294:254(execute/nut_m30_0_laydown) 295:254(execute/nut_m30_0_laydown)
- bolts2_24_30_standing_lying:57:eval (bolts2, bolt24:standing+bolt30:lying) Fmax 209.5 N at step 949/1200 stage execute/bolt_m24x70_0_insert ok False stop -; trace 946:188(execute/bolt_m24x70_0_insert) 947:202(execute/bolt_m24x70_0_insert) 948:208(execute/bolt_m24x70_0_insert) 949:210(execute/bolt_m24x70_0_insert)
- bore_24_leaning_rule_shorter:4:eval (bore, bolt:leaning) Fmax 183.3 N at step 444/504 stage execute/bolt_m24x70_0_insert ok True stop -; trace 441:173(execute/bolt_m24x70_0_insert) 442:180(execute/bolt_m24x70_0_insert) 443:183(execute/bolt_m24x70_0_insert) 444:183(execute/bolt_m24x70_0_insert)
- bore_24_leaning_rule_shorter:5:eval (bore, bolt:leaning) Fmax 178.9 N at step 444/504 stage execute/bolt_m24x70_0_insert ok True stop -; trace 441:157(execute/bolt_m24x70_0_insert) 442:165(execute/bolt_m24x70_0_insert) 443:171(execute/bolt_m24x70_0_insert) 444:179(execute/bolt_m24x70_0_insert)
- bolts2_16_30_lying_lying:38:eval (bolts2, bolt16:lying+bolt30:lying) Fmax 170.1 N at step 665/1200 stage execute/bolt_m24x70_0_insert ok False stop -; trace 403:153(execute/bolt_m24x70_0_insert) 405:156(execute/bolt_m24x70_0_insert) 664:161(execute/bolt_m24x70_0_insert) 665:170(execute/bolt_m24x70_0_insert)
- stack_24_leaning_size:45:eval (stack, bolt:leaning+washer:lying) Fmax 168.8 N at step 465/1200 stage execute/bolt_m24x70_0_insert ok False stop -; trace 462:151(execute/bolt_m24x70_0_insert) 463:154(execute/bolt_m24x70_0_insert) 464:165(execute/bolt_m24x70_0_insert) 465:169(execute/bolt_m24x70_0_insert)
- stand_24_leaning_size:1:eval (stand, bolt:leaning) Fmax 163.2 N at step 176/417 stage execute/bolt_m24x70_0_stand_place ok False stop -; trace 170:147(execute/bolt_m24x70_0_stand_place) 176:163(execute/bolt_m24x70_0_stand_place)

over-150 N rows by stage at the peak: insert 8, tray_place 3, grasp 2, tray_grasp 1, stand_grasp 1, laydown 1, stand_place 1
over-150 N rows by goal type: bolts2 3/7, bore 3/35, fixture 1/22, mixed 1/8, pair 2/41, stack 2/25, stand 2/83, tray 2/49, tray2 1/7
