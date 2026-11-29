# Coverage matrix summary

candidate: natalie/cand-0157: stand + leaning cells @ 8917903 (GPU); other cells @ fe30246 (CPU; partial at 01:49)

93 cells, 232 episodes, 172 completed (74%), mean score 67.0; protective stops 0; episodes over 150 N 20 (max 349 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 2/2 | 74.2 | - | - | 2/2 | 100% | 64 | 0 |
| bore | 24/30 | 65.3 | 3/3 | 78.6 | 27/33 | 82% | 69 | 0 |
| fixture | 2/4 | 40.1 | 1/2 | 42.2 | 3/6 | 50% | 120 | 0 |
| mixed | 1/4 | 24.2 | - | - | 1/4 | 25% | 118 | 0 |
| pair | 15/16 | 71.3 | 2/3 | 53.8 | 17/19 | 89% | 83 | 0 |
| pocket | 13/14 | 84.7 | 3/3 | 87.9 | 16/17 | 94% | 17 | 0 |
| ring | 12/14 | 81.1 | 2/2 | 100.8 | 14/16 | 88% | 62 | 0 |
| stack | 3/4 | 57.7 | 2/2 | 74.6 | 5/6 | 83% | 65 | 0 |
| stand | 42/76 | 52.9 | 4/7 | 54.7 | 46/83 | 55% | 349! | 0 |
| tray | 34/36 | 92.7 | 4/5 | 78.0 | 38/41 | 93% | 249! | 0 |
| washer_hole | 2/4 | 42.0 | 1/1 | 92.7 | 3/5 | 60% | 42 | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 2/2 | 74.2 | - | - | 2/2 | 100% | 64 | 0 |
| bore / bolt:leaning | 6/8 | 59.8 | - | - | 6/8 | 75% | 69 | 0 |
| bore / bolt:lying | 14/14 | 83.0 | 3/3 | 78.6 | 17/17 | 100% | 64 | 0 |
| bore / bolt:standing | 4/8 | 39.7 | - | - | 4/8 | 50% | 64 | 0 |
| fixture / bolt:leaning+nut:lying | 1/2 | 42.4 | 1/1 | 75.8 | 2/3 | 67% | 111 | 0 |
| fixture / bolt:leaning+nut:on_edge | 1/2 | 37.9 | 0/1 | 8.7 | 1/3 | 33% | 120 | 0 |
| mixed / bolt:standing+nut:on_edge | 1/2 | 40.2 | - | - | 1/2 | 50% | 59 | 0 |
| mixed / nut:lying+washer:lying | 0/2 | 8.2 | - | - | 0/2 | 0% | 118 | 0 |
| pair / bolt:leaning+nut:lying | 3/4 | 58.7 | 1/1 | 82.3 | 4/5 | 80% | 83 | 0 |
| pair / bolt:leaning+nut:on_edge | 2/2 | 76.5 | 0/1 | 7.5 | 2/3 | 67% | 19 | 0 |
| pair / bolt:lying+nut:lying | 10/10 | 75.3 | 1/1 | 71.7 | 11/11 | 100% | 63 | 0 |
| pocket / nut:lying | 12/12 | 91.0 | 3/3 | 87.9 | 15/15 | 100% | 17 | 0 |
| pocket / nut:on_edge | 1/2 | 47.1 | - | - | 1/2 | 50% | 14 | 0 |
| ring / bolt:standing+washer:lying | 10/12 | 80.2 | 2/2 | 100.8 | 12/14 | 86% | 62 | 0 |
| ring / bolt:standing+washer:lying+decoy:standing | 2/2 | 86.0 | - | - | 2/2 | 100% | 51 | 0 |
| stack / bolt:leaning+washer:lying | 3/4 | 57.7 | 2/2 | 74.6 | 5/6 | 83% | 65 | 0 |
| stand / bolt:leaning | 0/24 | 0.0 | 0/3 | 0.0 | 0/27 | 0% | 102 | 0 |
| stand / bolt:lying | 22/26 | 79.3 | 3/3 | 94.0 | 25/29 | 86% | 62 | 0 |
| stand / bolt:standing | 20/26 | 75.4 | 1/1 | 100.8 | 21/27 | 78% | 349! | 0 |
| tray / bolt:leaning | 6/8 | 72.6 | 1/2 | 48.0 | 7/10 | 70% | 249! | 0 |
| tray / bolt:lying | 12/12 | 101.7 | 1/1 | 102.5 | 13/13 | 100% | 79 | 0 |
| tray / bolt:standing | 8/8 | 95.1 | 1/1 | 96.6 | 9/9 | 100% | 204! | 0 |
| tray / nut:lying | 2/2 | 96.5 | - | - | 2/2 | 100% | 139 | 0 |
| tray / nut:on_edge | 2/2 | 98.5 | - | - | 2/2 | 100% | 97 | 0 |
| tray / washer:lying | 4/4 | 96.7 | 1/1 | 94.8 | 5/5 | 100% | 217! | 0 |
| washer_hole / washer:lying | 2/4 | 42.0 | 1/1 | 92.7 | 3/5 | 60% | 42 | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:leaning | 12/40 | 26.5 | 1/5 | 19.2 | 13/45 | 29% | 249! | 0 |
| bolt:leaning+nut:lying | 4/6 | 53.2 | 2/2 | 79.0 | 6/8 | 75% | 111 | 0 |
| bolt:leaning+nut:on_edge | 3/4 | 57.2 | 0/2 | 8.1 | 3/6 | 50% | 120 | 0 |
| bolt:leaning+washer:lying | 3/4 | 57.7 | 2/2 | 74.6 | 5/6 | 83% | 65 | 0 |
| bolt:lying | 48/52 | 85.5 | 7/7 | 88.6 | 55/59 | 93% | 79 | 0 |
| bolt:lying+nut:lying | 10/10 | 75.3 | 1/1 | 71.7 | 11/11 | 100% | 63 | 0 |
| bolt:standing | 32/42 | 72.4 | 2/2 | 98.7 | 34/44 | 77% | 349! | 0 |
| bolt:standing+nut:on_edge | 1/2 | 40.2 | - | - | 1/2 | 50% | 59 | 0 |
| bolt:standing+washer:lying | 12/14 | 81.1 | 2/2 | 100.8 | 14/16 | 88% | 62 | 0 |
| bolt_a:leaning+bolt_b:lying | 2/2 | 74.2 | - | - | 2/2 | 100% | 64 | 0 |
| nut:lying | 14/14 | 91.8 | 3/3 | 87.9 | 17/17 | 100% | 139 | 0 |
| nut:lying+washer:lying | 0/2 | 8.2 | - | - | 0/2 | 0% | 118 | 0 |
| nut:on_edge | 3/4 | 72.8 | - | - | 3/4 | 75% | 97 | 0 |
| washer:lying | 6/8 | 69.3 | 2/2 | 93.8 | 8/10 | 80% | 217! | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bare | 16/16 | 98.1 | 4/4 | 97.5 | 20/20 | 100% | 279! | 0 |
| pos | 16/24 | 61.4 | - | - | 16/24 | 67% | 349! | 0 |
| rule | 36/60 | 56.0 | 1/2 | 42.2 | 37/62 | 60% | 208! | 0 |
| size | 82/104 | 69.0 | 17/22 | 67.6 | 99/126 | 79% | 249! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bore -> rc_v1 | 24/30 | 65.3 | 3/3 | 78.6 | 27/33 | 82% | 69 | 0 |
| fixture -> rc_v1 | 2/4 | 40.1 | 1/2 | 42.2 | 3/6 | 50% | 120 | 0 |
| m36 -> rc_v1 | 9/12 | 62.8 | 1/1 | 85.0 | 10/13 | 77% | 118 | 0 |
| other -> rc_v1 | 5/8 | 49.6 | 1/1 | 92.7 | 6/9 | 67% | 64 | 0 |
| pair -> rc_v1 | 9/10 | 68.4 | 2/3 | 53.8 | 11/13 | 85% | 77 | 0 |
| pocket -> rc_v1 | 10/10 | 90.6 | 2/2 | 89.3 | 12/12 | 100% | 17 | 0 |
| ring -> rc_v1 | 12/14 | 81.1 | 2/2 | 100.8 | 14/16 | 88% | 62 | 0 |
| stack -> lean_stack | 3/4 | 57.7 | 2/2 | 74.6 | 5/6 | 83% | 65 | 0 |
| stand -> rc_v1 | 42/76 | 52.9 | 4/7 | 54.7 | 46/83 | 55% | 349! | 0 |
| tray -> rc_v1 | 34/36 | 92.7 | 4/5 | 78.0 | 38/41 | 93% | 249! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| plan declined | 24 | 20 | 1058.8 | stand_16_leaning_rule_smaller(3), stand_24_leaning_pos_robot(3), stand_24_leaning_size(3), bore_16_standing_size(2), stand_16_leaning_size(2), stand_30_leaning_pos_tray(2), stand_30_leaning_rule_longer(2), stand_30_leaning_size(2), pair_24_30_leaning_on_edge(1), stand_24_leaning_rule_larger(1), stand_24_leaning_rule_shorter(1), stand_24_lying_pos(1), stand_24_standing_rule_shorter(1) |
| grasp missed | 15 | 14 | 632.9 | stand_16_lying_rule_smaller(2), tray_b16_leaning_size(2), bore_24_standing_rule_longer(1), bore_30_standing_size(1), p2_leaning_lying_rule(1), mixed_bore30_nut24tray(1), ring_30_standing_nut_decoy(1), ring_30_standing_size(1), stand_24_leaning_rule_larger(1), stand_24_standing_rule_larger(1), stand_30_standing_rule_longer(1), stand_30_standing_size(1), tray_b24_leaning_size(1) |
| pose misread | 4 | 4 | 191.2 | bore_24_leaning_rule_shorter(1), stand_30_leaning_pos_tray(1), stand_30_leaning_size(1), stand_30_standing_rule_longer(1) |
| wrong part | 4 | 4 | 155.8 | stand_24_leaning_rule_shorter(2), p2_leaning_on_edge_rule(1), stand_16_standing_pos_tray(1) |
| insertion missed / not seated | 4 | 3 | 134.0 | bore_24_leaning_rule_shorter(1), p2_leaning_on_edge_rule(1), washer_hole_16(1), washer_hole_24(1) |
| part not found | 3 | 3 | 123.8 | pair_16_24_leaning_lying(1), stand_16_leaning_size(1), stand_30_leaning_rule_longer(1) |
| error | 1 | 1 | 42.5 | stand_24_leaning_rule_larger(1) |
| dropped / not delivered | 1 | 1 | 41.5 | stand_30_lying_rule_larger(1) |
| stack/ring specialist failed | 1 | 1 | 41.5 | stack_30_leaning_size(1) |
| nut tipping failed | 1 | 1 | 20.2 | pocket_36_on_edge_size(1) |
| parse wrong | 1 | 1 | 19.4 | mixed_pocket36_washer_tray(1) |
| unknown | 1 | 1 | 19.0 | mixed_pocket36_washer_tray(1) |

## Decline reasons (plan declined rows, grouped)

- 19x `a leaning bolt needs a lay-flat and re-pick before it can be stood in the tray`: stand_16_leaning_rule_smaller, stand_16_leaning_size, stand_24_leaning_pos_robot, stand_24_leaning_rule_larger, stand_24_leaning_rule_shorter, stand_24_leaning_size, stand_30_leaning_pos_tray, stand_30_leaning_rule_longer, stand_30_leaning_size
- 2x `standing insertion requires tipping and reacquiring the bolt`: bore_16_standing_size
- 2x `bolt insertion needs calibrated head_xyz and tip_xyz for this pose`: stand_24_lying_pos, stand_24_standing_rule_shorter
- 1x `no plan / skip note for policy goal 1`: pair_24_30_leaning_on_edge

## Cells scoring exactly 0 on every row (declines / decoy zeroes)

- bore_16_standing_size (bore, bolt:standing, size): eval:66 plan declined - goal 0: insertion declined (standing insertion requires tipping and reacquiring the bolt),; eval:67 plan declined - goal 0: insertion declined (standing insertion requires tipping and reacquiring the bolt),
- stand_16_leaning_rule_smaller (stand, bolt:leaning, rule): eval:40 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:41 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:42 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_16_leaning_size (stand, bolt:leaning, size): eval:24 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:25 part not found - goal 0: wrist search found nothing, skipping; public:26 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_24_leaning_pos_robot (stand, bolt:leaning, pos): eval:32 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:33 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:34 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_24_leaning_rule_larger (stand, bolt:leaning, rule): eval:38 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:39 grasp missed - no contact at all (Fmax 0.0 N): planned, never touched the part, held; eval:40 error - policy raised and held: step 143: ValueError: no safe head-down turn after lift [at hidden
- stand_24_leaning_rule_shorter (stand, bolt:leaning, rule): eval:14 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:15 wrong part - decoy decoy in tray; eval:16 wrong part - decoy decoy in tray
- stand_24_leaning_size (stand, bolt:leaning, size): eval:0 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:1 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; public:2 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_30_leaning_pos_tray (stand, bolt:leaning, pos): eval:40 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:41 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:42 pose misread - policy saw lying, engine start pose leaning
- stand_30_leaning_rule_longer (stand, bolt:leaning, rule): eval:28 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:29 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:30 part not found - goal 0: wrist search found nothing, skipping
- stand_30_leaning_size (stand, bolt:leaning, size): eval:6 pose misread - policy saw lying, engine start pose leaning; eval:7 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; public:8 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 

## Cells failing on every row

- bore_24_leaning_rule_shorter: eval:4 0.0 pose misread; eval:5 3.1 insertion missed / not seated
- mixed_pocket36_washer_tray: eval:44 7.5 parse wrong; eval:45 9.0 unknown

## Policy time guard (hold steps answered while a slow /act step ran)

19 of 232 rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call cost); max act_s 7.4 s per episode. CPU-container rows can differ from GPU rows here only through these holds.
- pair_16_36_lying_lying_nb:47:eval 6 hold steps, act_s 5.8, ok True
- bore_16_leaning_size:22:eval 3 hold steps, act_s 3.8, ok True
- bore_30_lying_size:42:eval 3 hold steps, act_s 3.6, ok True
- bore_30_lying_size:44:public 3 hold steps, act_s 3.6, ok True
- bore_30_standing_size:16:eval 3 hold steps, act_s 3.7, ok False
- bore_30_standing_size:17:eval 3 hold steps, act_s 5.0, ok True
- mixed_bore30_nut24tray:1:eval 3 hold steps, act_s 6.8, ok True
- mixed_pocket36_washer_tray:44:eval 3 hold steps, act_s 7.4, ok False
- mixed_pocket36_washer_tray:45:eval 3 hold steps, act_s 4.5, ok False
- pair_16_24_leaning_lying:48:eval 3 hold steps, act_s 4.1, ok False
- pair_16_36_lying_lying_nb:46:eval 3 hold steps, act_s 5.3, ok True
- pocket_36_lying_size:74:eval 3 hold steps, act_s 2.9, ok True
- ring_30_standing_rule_larger:76:eval 3 hold steps, act_s 2.4, ok True
- ring_30_standing_rule_larger:77:eval 3 hold steps, act_s 3.2, ok True
- stack_30_leaning_size:44:public 3 hold steps, act_s 5.2, ok True

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- stand_16_standing_pos_tray:45:eval (stand, bolt:standing) Fmax 349.1 N at step 158/174 stage g0/place/lower ok True stop -; trace 157:119(g0/place/lower) 158:349(g0/place/lower)
- stand_16_standing_bare:73:eval (stand, bolt:standing) Fmax 279.0 N at step 160/216 stage g0/place/lower ok True stop -; trace 160:279(g0/place/lower)
- tray_b16_leaning_size:52:eval (tray, bolt:leaning) Fmax 249.1 N at step 240/300 stage g0/place/lower ok True stop -; trace 237:212(g0/place/lower) 238:224(g0/place/lower) 239:236(g0/place/lower) 240:249(g0/place/lower)
- stand_16_standing_size:12:eval (stand, bolt:standing) Fmax 245.8 N at step 157/279 stage g0/place/lower ok True stop -; trace 157:246(g0/place/lower)
- p1_washer_lying:51:eval (tray, washer:lying) Fmax 216.6 N at step 166/182 stage g0/place/lower ok True stop -; trace 166:217(g0/place/lower)
- tray_w33_lying_rule:46:eval (tray, washer:lying) Fmax 207.8 N at step 191/293 stage g0/place/lower ok True stop -; trace 191:208(g0/place/lower)
- tray_b24_standing_size:50:eval (tray, bolt:standing) Fmax 203.8 N at step 270/316 stage g0/place/lower ok True stop -; trace 270:204(g0/place/lower)
- stand_16_standing_bare:72:eval (stand, bolt:standing) Fmax 201.5 N at step 162/217 stage g0/place/lower ok True stop -; trace 162:202(g0/place/lower)
- p1_washer_lying:52:public (tray, washer:lying) Fmax 193.8 N at step 202/304 stage g0/place/lower ok True stop -; trace 202:194(g0/place/lower)
- stand_16_standing_pos_tray:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage g0/place/lower ok True stop -; trace 165:190(g0/place/lower) 166:193(g0/place/lower)
- stand_16_standing_rule_smaller:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage g0/place/lower ok True stop -; trace 165:190(g0/place/lower) 166:193(g0/place/lower)
- tray_w33_lying_rule:47:eval (tray, washer:lying) Fmax 185.7 N at step 215/316 stage g0/place/lower ok True stop -; trace 215:186(g0/place/lower)
- p1_washer_lying:50:eval (tray, washer:lying) Fmax 184.2 N at step 206/303 stage g0/place/lower ok True stop -; trace 206:184(g0/place/lower)
- p1_bolt_standing:67:eval (tray, bolt:standing) Fmax 183.1 N at step 263/281 stage g0/place/lower ok True stop -; trace 262:118(g0/place/lower) 263:183(g0/place/lower)
- stand_16_standing_pos_robot:3:eval (stand, bolt:standing) Fmax 182.5 N at step 154/276 stage g0/place/lower ok True stop -; trace 154:182(g0/place/lower)
- stand_16_standing_rule_smaller:47:eval (stand, bolt:standing) Fmax 181.7 N at step 191/214 stage g0/place/lower ok True stop -; trace 191:182(g0/place/lower)
- tray_b24_standing_size:51:eval (tray, bolt:standing) Fmax 180.2 N at step 286/329 stage g0/place/lower ok True stop -; trace 282:160(g0/place/lower) 286:180(g0/place/lower)
- tray_b16_standing_size:5:eval (tray, bolt:standing) Fmax 164.6 N at step 288/333 stage g0/place/lower ok True stop -; trace 288:165(g0/place/lower)
- tray_b16_standing_size:4:eval (tray, bolt:standing) Fmax 162.6 N at step 285/306 stage g0/place/lower ok True stop -; trace 285:163(g0/place/lower)
- p1_bolt_leaning:52:public (tray, bolt:leaning) Fmax 153.2 N at step 226/282 stage g0/place/lower ok True stop -; trace 223:132(g0/place/lower) 224:133(g0/place/lower) 225:135(g0/place/lower) 226:153(g0/place/lower)

over-150 N rows by stage at the peak: place/lower 20
over-150 N rows by goal type: stand 8/83, tray 12/41
