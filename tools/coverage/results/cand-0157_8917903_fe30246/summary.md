# Coverage matrix summary

candidate: natalie/cand-0157: stand+leaning @ 8917903 (GPU); rest @ fe30246 (CPU, pending)

46 cells, 126 episodes, 78 completed (62%), mean score 56.1; protective stops 0; episodes over 150 N 10 (max 349 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 2/2 | 74.2 | - | - | 2/2 | 100% | 64 | 0 |
| bore | 8/10 | 64.8 | 1/1 | 86.6 | 9/11 | 82% | 69 | 0 |
| fixture | 2/4 | 40.1 | 1/2 | 42.2 | 3/6 | 50% | 120 | 0 |
| pair | 5/6 | 64.6 | 1/2 | 44.9 | 6/8 | 75% | 83 | 0 |
| stack | 3/4 | 57.7 | 2/2 | 74.6 | 5/6 | 83% | 65 | 0 |
| stand | 42/76 | 52.9 | 4/7 | 54.7 | 46/83 | 55% | 349! | 0 |
| tray | 6/8 | 72.6 | 1/2 | 48.0 | 7/10 | 70% | 249! | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 2/2 | 74.2 | - | - | 2/2 | 100% | 64 | 0 |
| bore / bolt:leaning | 6/8 | 59.8 | - | - | 6/8 | 75% | 69 | 0 |
| bore / bolt:lying | 2/2 | 84.8 | 1/1 | 86.6 | 3/3 | 100% | 34 | 0 |
| fixture / bolt:leaning+nut:lying | 1/2 | 42.4 | 1/1 | 75.8 | 2/3 | 67% | 111 | 0 |
| fixture / bolt:leaning+nut:on_edge | 1/2 | 37.9 | 0/1 | 8.7 | 1/3 | 33% | 120 | 0 |
| pair / bolt:leaning+nut:lying | 3/4 | 58.7 | 1/1 | 82.3 | 4/5 | 80% | 83 | 0 |
| pair / bolt:leaning+nut:on_edge | 2/2 | 76.5 | 0/1 | 7.5 | 2/3 | 67% | 19 | 0 |
| stack / bolt:leaning+washer:lying | 3/4 | 57.7 | 2/2 | 74.6 | 5/6 | 83% | 65 | 0 |
| stand / bolt:leaning | 0/24 | 0.0 | 0/3 | 0.0 | 0/27 | 0% | 102 | 0 |
| stand / bolt:lying | 22/26 | 79.3 | 3/3 | 94.0 | 25/29 | 86% | 62 | 0 |
| stand / bolt:standing | 20/26 | 75.4 | 1/1 | 100.8 | 21/27 | 78% | 349! | 0 |
| tray / bolt:leaning | 6/8 | 72.6 | 1/2 | 48.0 | 7/10 | 70% | 249! | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:leaning | 12/40 | 26.5 | 1/5 | 19.2 | 13/45 | 29% | 249! | 0 |
| bolt:leaning+nut:lying | 4/6 | 53.2 | 2/2 | 79.0 | 6/8 | 75% | 111 | 0 |
| bolt:leaning+nut:on_edge | 3/4 | 57.2 | 0/2 | 8.1 | 3/6 | 50% | 120 | 0 |
| bolt:leaning+washer:lying | 3/4 | 57.7 | 2/2 | 74.6 | 5/6 | 83% | 65 | 0 |
| bolt:lying | 24/28 | 79.6 | 4/4 | 92.2 | 28/32 | 88% | 62 | 0 |
| bolt:standing | 20/26 | 75.4 | 1/1 | 100.8 | 21/27 | 78% | 349! | 0 |
| bolt_a:leaning+bolt_b:lying | 2/2 | 74.2 | - | - | 2/2 | 100% | 64 | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bare | 6/6 | 96.8 | 1/1 | 95.9 | 7/7 | 100% | 279! | 0 |
| pos | 10/18 | 53.7 | - | - | 10/18 | 56% | 349! | 0 |
| rule | 19/42 | 42.8 | 1/2 | 42.2 | 20/44 | 45% | 193! | 0 |
| size | 33/44 | 64.4 | 8/13 | 54.5 | 41/57 | 72% | 249! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bore -> rc_v1 | 8/10 | 64.8 | 1/1 | 86.6 | 9/11 | 82% | 69 | 0 |
| fixture -> rc_v1 | 2/4 | 40.1 | 1/2 | 42.2 | 3/6 | 50% | 120 | 0 |
| m36 -> rc_v1 | 2/2 | 75.1 | - | - | 2/2 | 100% | 83 | 0 |
| other -> rc_v1 | 2/2 | 74.2 | - | - | 2/2 | 100% | 64 | 0 |
| pair -> rc_v1 | 3/4 | 59.3 | 1/2 | 44.9 | 4/6 | 67% | 77 | 0 |
| stack -> lean_stack | 3/4 | 57.7 | 2/2 | 74.6 | 5/6 | 83% | 65 | 0 |
| stand -> rc_v1 | 42/76 | 52.9 | 4/7 | 54.7 | 46/83 | 55% | 349! | 0 |
| tray -> rc_v1 | 6/8 | 72.6 | 1/2 | 48.0 | 7/10 | 70% | 249! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| plan declined | 22 | 18 | 931.2 | stand_16_leaning_rule_smaller(3), stand_24_leaning_pos_robot(3), stand_24_leaning_size(3), stand_16_leaning_size(2), stand_30_leaning_pos_tray(2), stand_30_leaning_rule_longer(2), stand_30_leaning_size(2), pair_24_30_leaning_on_edge(1), stand_24_leaning_rule_larger(1), stand_24_leaning_rule_shorter(1), stand_24_lying_pos(1), stand_24_standing_rule_shorter(1) |
| grasp missed | 10 | 9 | 380.0 | stand_16_lying_rule_smaller(2), tray_b16_leaning_size(2), p2_leaning_lying_rule(1), stand_24_leaning_rule_larger(1), stand_24_standing_rule_larger(1), stand_30_standing_rule_longer(1), stand_30_standing_size(1), tray_b24_leaning_size(1) |
| pose misread | 4 | 4 | 191.2 | bore_24_leaning_rule_shorter(1), stand_30_leaning_pos_tray(1), stand_30_leaning_size(1), stand_30_standing_rule_longer(1) |
| wrong part | 4 | 4 | 155.8 | stand_24_leaning_rule_shorter(2), p2_leaning_on_edge_rule(1), stand_16_standing_pos_tray(1) |
| part not found | 3 | 3 | 123.8 | pair_16_24_leaning_lying(1), stand_16_leaning_size(1), stand_30_leaning_rule_longer(1) |
| insertion missed / not seated | 2 | 1 | 86.9 | bore_24_leaning_rule_shorter(1), p2_leaning_on_edge_rule(1) |
| error | 1 | 1 | 42.5 | stand_24_leaning_rule_larger(1) |
| dropped / not delivered | 1 | 1 | 41.5 | stand_30_lying_rule_larger(1) |
| stack/ring specialist failed | 1 | 1 | 41.5 | stack_30_leaning_size(1) |

## Decline reasons (plan declined rows, grouped)

- 19x `a leaning bolt needs a lay-flat and re-pick before it can be stood in the tray`: stand_16_leaning_rule_smaller, stand_16_leaning_size, stand_24_leaning_pos_robot, stand_24_leaning_rule_larger, stand_24_leaning_rule_shorter, stand_24_leaning_size, stand_30_leaning_pos_tray, stand_30_leaning_rule_longer, stand_30_leaning_size
- 2x `bolt insertion needs calibrated head_xyz and tip_xyz for this pose`: stand_24_lying_pos, stand_24_standing_rule_shorter
- 1x `no plan / skip note for policy goal 1`: pair_24_30_leaning_on_edge

## Cells scoring exactly 0 on every row (declines / decoy zeroes)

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

## Policy time guard (hold steps answered while a slow /act step ran)

4 of 126 rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call cost); max act_s 5.5 s per episode. CPU-container rows can differ from GPU rows here only through these holds.
- bore_16_leaning_size:22:eval 3 hold steps, act_s 3.8, ok True
- pair_16_24_leaning_lying:48:eval 3 hold steps, act_s 4.1, ok False
- stack_30_leaning_size:44:public 3 hold steps, act_s 5.2, ok True
- stand_24_leaning_rule_larger:40:eval 3 hold steps, act_s 4.1, ok False

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- stand_16_standing_pos_tray:45:eval (stand, bolt:standing) Fmax 349.1 N at step 158/174 stage g0/place/lower ok True stop -; trace 157:119(g0/place/lower) 158:349(g0/place/lower)
- stand_16_standing_bare:73:eval (stand, bolt:standing) Fmax 279.0 N at step 160/216 stage g0/place/lower ok True stop -; trace 160:279(g0/place/lower)
- tray_b16_leaning_size:52:eval (tray, bolt:leaning) Fmax 249.1 N at step 240/300 stage g0/place/lower ok True stop -; trace 237:212(g0/place/lower) 238:224(g0/place/lower) 239:236(g0/place/lower) 240:249(g0/place/lower)
- stand_16_standing_size:12:eval (stand, bolt:standing) Fmax 245.8 N at step 157/279 stage g0/place/lower ok True stop -; trace 157:246(g0/place/lower)
- stand_16_standing_bare:72:eval (stand, bolt:standing) Fmax 201.5 N at step 162/217 stage g0/place/lower ok True stop -; trace 162:202(g0/place/lower)
- stand_16_standing_pos_tray:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage g0/place/lower ok True stop -; trace 165:190(g0/place/lower) 166:193(g0/place/lower)
- stand_16_standing_rule_smaller:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage g0/place/lower ok True stop -; trace 165:190(g0/place/lower) 166:193(g0/place/lower)
- stand_16_standing_pos_robot:3:eval (stand, bolt:standing) Fmax 182.5 N at step 154/276 stage g0/place/lower ok True stop -; trace 154:182(g0/place/lower)
- stand_16_standing_rule_smaller:47:eval (stand, bolt:standing) Fmax 181.7 N at step 191/214 stage g0/place/lower ok True stop -; trace 191:182(g0/place/lower)
- p1_bolt_leaning:52:public (tray, bolt:leaning) Fmax 153.2 N at step 226/282 stage g0/place/lower ok True stop -; trace 223:132(g0/place/lower) 224:133(g0/place/lower) 225:135(g0/place/lower) 226:153(g0/place/lower)

over-150 N rows by stage at the peak: place/lower 10
over-150 N rows by goal type: stand 8/83, tray 2/10
