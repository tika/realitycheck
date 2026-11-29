# Coverage matrix summary

candidate: keanucz/realitycheck-policy cand-0157-b @ 3e9a37c

37 cells, 103 episodes, 35 completed (34%), mean score 31.9; protective stops 0; episodes over 150 N 15 (max 350 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 0/2 | 7.5 | - | - | 0/2 | 0% | 68 | 0 |
| bore | 5/8 | 54.6 | - | - | 5/8 | 62% | 125 | 0 |
| fixture | 1/4 | 21.1 | 1/2 | 42.4 | 2/6 | 33% | 165! | 0 |
| pair | 3/6 | 43.7 | 0/2 | 4.5 | 3/8 | 38% | 83 | 0 |
| stack | 0/4 | 3.0 | 1/2 | 38.8 | 1/6 | 17% | 66 | 0 |
| stand | 19/60 | 30.3 | 0/3 | 0.0 | 19/63 | 30% | 350! | 0 |
| tray | 4/8 | 49.0 | 1/2 | 48.0 | 5/10 | 50% | 153! | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 0/2 | 7.5 | - | - | 0/2 | 0% | 68 | 0 |
| bore / bolt:leaning | 5/8 | 54.6 | - | - | 5/8 | 62% | 125 | 0 |
| fixture / bolt:leaning+nut:lying | 1/2 | 42.2 | 1/1 | 81.7 | 2/3 | 67% | 165! | 0 |
| fixture / bolt:leaning+nut:on_edge | 0/2 | 0.0 | 0/1 | 3.1 | 0/3 | 0% | 131 | 0 |
| pair / bolt:leaning+nut:lying | 3/4 | 61.3 | 0/1 | 7.5 | 3/5 | 60% | 83 | 0 |
| pair / bolt:leaning+nut:on_edge | 0/2 | 8.4 | 0/1 | 1.6 | 0/3 | 0% | 61 | 0 |
| stack / bolt:leaning+washer:lying | 0/4 | 3.0 | 1/2 | 38.8 | 1/6 | 17% | 66 | 0 |
| stand / bolt:leaning | 0/24 | 0.1 | 0/3 | 0.0 | 0/27 | 0% | 350! | 0 |
| stand / bolt:lying | 11/18 | 57.4 | - | - | 11/18 | 61% | 62 | 0 |
| stand / bolt:standing | 8/18 | 43.5 | - | - | 8/18 | 44% | 193! | 0 |
| tray / bolt:leaning | 4/8 | 49.0 | 1/2 | 48.0 | 5/10 | 50% | 153! | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:leaning | 9/40 | 20.8 | 1/5 | 19.2 | 10/45 | 22% | 350! | 0 |
| bolt:leaning+nut:lying | 4/6 | 54.9 | 1/2 | 44.6 | 5/8 | 62% | 165! | 0 |
| bolt:leaning+nut:on_edge | 0/4 | 4.2 | 0/2 | 2.4 | 0/6 | 0% | 131 | 0 |
| bolt:leaning+washer:lying | 0/4 | 3.0 | 1/2 | 38.8 | 1/6 | 17% | 66 | 0 |
| bolt:lying | 11/18 | 57.4 | - | - | 11/18 | 61% | 62 | 0 |
| bolt:standing | 8/18 | 43.5 | - | - | 8/18 | 44% | 193! | 0 |
| bolt_a:leaning+bolt_b:lying | 0/2 | 7.5 | - | - | 0/2 | 0% | 68 | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bare | 2/2 | 97.2 | 1/1 | 95.9 | 3/3 | 100% | 153! | 0 |
| pos | 8/18 | 43.1 | - | - | 8/18 | 44% | 299! | 0 |
| rule | 12/42 | 26.8 | 1/2 | 42.4 | 13/44 | 30% | 234! | 0 |
| size | 10/30 | 30.8 | 1/8 | 10.8 | 11/38 | 29% | 350! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| m36 -> rc_v1 | 2/2 | 81.3 | - | - | 2/2 | 100% | 71 | 0 |
| other -> rc_v1 | 6/14 | 38.3 | 1/2 | 42.4 | 7/16 | 44% | 165! | 0 |
| pair -> rc_v1 | 1/4 | 24.9 | 0/2 | 4.5 | 1/6 | 17% | 83 | 0 |
| stack -> lean_stack | 0/4 | 3.0 | 1/2 | 38.8 | 1/6 | 17% | 66 | 0 |
| stand -> rc_v1 | 19/60 | 30.3 | 0/3 | 0.0 | 19/63 | 30% | 350! | 0 |
| tray -> rc_v1 | 4/8 | 49.0 | 1/2 | 48.0 | 5/10 | 50% | 153! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| pose misread | 19 | 16 | 827.8 | stand_30_leaning_pos_tray(3), stand_24_leaning_pos_robot(2), stand_24_leaning_size(2), stand_24_standing_rule_shorter(2), stand_30_leaning_rule_longer(2), stand_30_leaning_size(2), stand_30_standing_rule_longer(2), bore_24_leaning_rule_shorter(1), stand_16_leaning_size(1), stand_24_leaning_rule_larger(1), stand_24_leaning_rule_shorter(1) |
| plan declined | 16 | 16 | 642.7 | stand_16_leaning_rule_smaller(3), bolts2_16_24_leaning_lying(1), p2_leaning_on_edge_rule(1), stand_16_leaning_size(1), stand_16_standing_pos_tray(1), stand_16_standing_rule_smaller(1), stand_24_leaning_pos_robot(1), stand_24_leaning_rule_shorter(1), stand_24_leaning_size(1), stand_24_lying_pos(1), stand_24_standing_rule_shorter(1), stand_30_leaning_size(1), stand_30_lying_pos_robot(1), stand_30_lying_rule_longer(1) |
| grasp missed | 12 | 10 | 398.9 | tray_b16_leaning_size(3), pair_16_24_leaning_lying(2), stand_16_lying_rule_smaller(2), bolts2_16_24_leaning_lying(1), p2_leaning_lying_rule(1), stand_24_standing_rule_larger(1), stand_30_standing_rule_longer(1), tray_b24_leaning_size(1) |
| part not found | 5 | 5 | 233.8 | bore_24_leaning_rule_shorter(1), stand_16_leaning_size(1), stand_24_leaning_rule_larger(1), stand_30_leaning_rule_longer(1), stand_30_lying_rule_larger(1) |
| stack/ring specialist failed | 5 | 4 | 204.4 | stack_24_leaning_size(3), stack_30_leaning_size(2) |
| insertion missed / not seated | 4 | 2 | 150.6 | bore_24_leaning_size(1), p2_leaning_on_edge_rule(1), pair_24_30_leaning_on_edge(1), tray_b30_leaning_size(1) |
| dropped / not delivered | 3 | 3 | 118.1 | pair_24_30_leaning_on_edge(2), stand_30_lying_rule_larger(1) |
| wrong part | 3 | 3 | 113.3 | p2_leaning_on_edge_rule(1), stand_16_standing_pos_tray(1), stand_24_leaning_rule_shorter(1) |
| error | 1 | 1 | 42.5 | stand_24_leaning_rule_larger(1) |

## Decline reasons (plan declined rows, grouped)

- 6x `a leaning bolt needs a lay-flat and re-pick before it can be stood in the tray`: stand_16_leaning_rule_smaller, stand_24_leaning_pos_robot, stand_24_leaning_rule_shorter, stand_30_leaning_size
- 6x `bolt insertion needs calibrated head_xyz and tip_xyz for this pose`: stand_16_leaning_size, stand_16_standing_pos_tray, stand_16_standing_rule_smaller, stand_24_lying_pos, stand_24_standing_rule_shorter, stand_30_lying_rule_longer
- 2x `no safe leaning grasp approach`: bolts2_16_24_leaning_lying, p2_leaning_on_edge_rule
- 2x `fixture=False, target=True`: stand_24_leaning_size, stand_30_lying_pos_robot

## Cells scoring exactly 0 on every row (declines / decoy zeroes)

- bore_24_leaning_rule_shorter (bore, bolt:leaning, rule): eval:4 pose misread - policy saw lying, engine start pose leaning; eval:5 part not found - goal 0: look failed (fixture=True, target=False), skipping
- stand_16_leaning_rule_smaller (stand, bolt:leaning, rule): eval:40 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:41 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:42 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_16_leaning_size (stand, bolt:leaning, size): eval:24 plan declined - goal 0: plan declined (bolt insertion needs calibrated head_xyz and tip_xyz for this pose); eval:25 part not found - goal 0: look failed (fixture=True, target=False), skipping; public:26 pose misread - policy saw lying, engine start pose leaning
- stand_24_leaning_pos_robot (stand, bolt:leaning, pos): eval:32 pose misread - policy saw lying, engine start pose leaning; eval:33 pose misread - policy saw lying, engine start pose leaning; eval:34 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_24_leaning_rule_larger (stand, bolt:leaning, rule): eval:38 pose misread - policy saw lying, engine start pose leaning; eval:39 part not found - goal 0: look failed (fixture=True, target=False), skipping; eval:40 error - policy raised and held: step 143: ValueError: no safe head-down turn after lift [at hidden
- stand_24_leaning_rule_shorter (stand, bolt:leaning, rule): eval:14 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:15 wrong part - decoy decoy in tray; eval:16 pose misread - policy saw lying, engine start pose leaning
- stand_24_leaning_size (stand, bolt:leaning, size): eval:0 plan declined - goal 0: look failed (fixture=False, target=True), skipping; eval:1 pose misread - policy saw lying, engine start pose leaning; public:2 pose misread - policy saw lying, engine start pose leaning
- stand_24_standing_rule_shorter (stand, bolt:standing, rule): eval:16 pose misread - policy saw lying, engine start pose standing; eval:17 pose misread - policy saw lying, engine start pose standing; eval:18 plan declined - goal 0: plan declined (bolt insertion needs calibrated head_xyz and tip_xyz for this pose)
- stand_30_leaning_rule_longer (stand, bolt:leaning, rule): eval:28 pose misread - policy saw lying, engine start pose leaning; eval:29 pose misread - policy saw lying, engine start pose leaning; eval:30 part not found - goal 0: look failed (fixture=True, target=False), skipping
- stand_30_leaning_size (stand, bolt:leaning, size): eval:6 pose misread - policy saw lying, engine start pose leaning; eval:7 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; public:8 pose misread - policy saw lying, engine start pose leaning
- stand_30_standing_rule_longer (stand, bolt:standing, rule): eval:26 pose misread - policy saw lying, engine start pose standing; eval:27 pose misread - policy saw lying, engine start pose standing; eval:28 grasp missed - part barely moved (doneness 0.0, d 424.1 mm, Fmax 68.7 N): planned, picked nothing, held
- tray_b16_leaning_size (tray, bolt:leaning, size): eval:52 grasp missed - part barely moved (doneness 0.0, d 175.5 mm, Fmax 64.7 N): planned, picked nothing, held; eval:53 grasp missed - part barely moved (doneness 0.0, d 174.2 mm, Fmax 59.6 N): planned, picked nothing, held; public:54 grasp missed - part barely moved (doneness 0.0, d 175.1 mm, Fmax 95.6 N): planned, picked nothing, held

## Cells failing on every row

- bolts2_16_24_leaning_lying: eval:68 7.5 plan declined; eval:69 7.5 grasp missed
- p2_leaning_on_edge_rule: eval:68 0.0 plan declined; eval:69 0.0 wrong part; public:70 3.1 insertion missed / not seated
- pair_24_30_leaning_on_edge: eval:76 8.5 dropped / not delivered; eval:77 8.4 dropped / not delivered; public:78 1.6 insertion missed / not seated
- stack_24_leaning_size: eval:44 2.9 stack/ring specialist failed; eval:45 3.3 stack/ring specialist failed; public:46 4.2 stack/ring specialist failed
- stand_30_leaning_pos_tray: eval:40 2.0 pose misread; eval:41 0.0 pose misread; eval:42 0.0 pose misread

## Policy time guard (hold steps answered while a slow /act step ran)

0 of 103 rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call cost); max act_s 4.1 s per episode. CPU-container rows can differ from GPU rows here only through these holds.

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- stand_16_leaning_size:26:public (stand, bolt:leaning) Fmax 350.5 N at step 39/210 stage g0/place/approach ok False stop -; trace 38:203(g0/place/approach) 39:350(g0/place/approach)
- stand_24_leaning_pos_robot:32:eval (stand, bolt:leaning) Fmax 298.6 N at step 55/210 stage g0/place/approach ok False stop -; trace 52:293(g0/place/approach) 53:297(g0/place/approach) 54:298(g0/place/approach) 55:299(g0/place/approach)
- stand_24_leaning_pos_robot:33:eval (stand, bolt:leaning) Fmax 234.3 N at step 91/237 stage g0/place/descend ok False stop -; trace 83:142(g0/place/descend) 84:222(g0/place/descend) 89:233(g0/place/descend) 91:234(g0/place/descend)
- stand_24_leaning_rule_larger:38:eval (stand, bolt:leaning) Fmax 233.7 N at step 80/210 stage g0/place/approach ok False stop -; trace 77:225(g0/place/approach) 78:225(g0/place/approach) 79:226(g0/place/approach) 80:234(g0/place/approach)
- stand_30_leaning_rule_longer:29:eval (stand, bolt:leaning) Fmax 202.5 N at step 59/210 stage g0/place/approach ok False stop -; trace 56:200(g0/place/approach) 57:201(g0/place/approach) 58:202(g0/place/approach) 59:202(g0/place/approach)
- stand_16_standing_pos_tray:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage g0/place/lower ok True stop -; trace 165:190(g0/place/lower) 166:193(g0/place/lower)
- stand_16_standing_rule_smaller:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage g0/place/lower ok True stop -; trace 165:190(g0/place/lower) 166:193(g0/place/lower)
- stand_16_standing_pos_robot:3:eval (stand, bolt:standing) Fmax 182.5 N at step 154/276 stage g0/place/lower ok True stop -; trace 154:182(g0/place/lower)
- stand_16_standing_rule_smaller:47:eval (stand, bolt:standing) Fmax 181.7 N at step 191/214 stage g0/place/lower ok True stop -; trace 191:182(g0/place/lower)
- p2_leaning_lying_rule:53:eval (fixture, bolt:leaning+nut:lying) Fmax 164.7 N at step 93/581 stage g0/place/descend ok False stop -; trace 90:151(g0/place/descend) 91:159(g0/place/descend) 92:162(g0/place/descend) 93:165(g0/place/descend)
- stand_24_leaning_size:2:public (stand, bolt:leaning) Fmax 161.0 N at step 210/210 stage g1/hold ok False stop -; trace 160:160(g1/hold) 161:160(g1/hold) 162:160(g1/hold) 163:160(g1/hold)
- stand_30_leaning_pos_tray:41:eval (stand, bolt:leaning) Fmax 156.3 N at step 76/210 stage g0/place/approach ok False stop -; trace 73:154(g0/place/approach) 74:155(g0/place/approach) 75:156(g0/place/approach) 76:156(g0/place/approach)
- p1_bolt_leaning:52:public (tray, bolt:leaning) Fmax 153.2 N at step 225/281 stage g0/place/lower ok True stop -; trace 222:132(g0/place/lower) 223:133(g0/place/lower) 224:135(g0/place/lower) 225:153(g0/place/lower)
- stand_24_leaning_size:1:eval (stand, bolt:leaning) Fmax 151.0 N at step 67/210 stage g0/place/approach ok False stop -; trace 64:150(g0/place/approach) 65:151(g0/place/approach) 66:151(g0/place/approach) 67:151(g0/place/approach)
- tray_b30_leaning_size:42:eval (tray, bolt:leaning) Fmax 150.3 N at step 179/470 stage g0/place/lower ok False stop -; trace 176:129(g0/place/lower) 177:140(g0/place/lower) 178:147(g0/place/lower) 179:150(g0/place/lower)

over-150 N rows by stage at the peak: place/approach 6, place/lower 6, place/descend 2, hold 1
over-150 N rows by goal type: fixture 1/6, stand 12/63, tray 2/10
