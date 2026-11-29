# Coverage matrix summary

candidate: natalie/stand-laydown-0157 @ e175954

10 cells, 30 episodes, 5 completed (17%), mean score 15.1; protective stops 0; episodes over 150 N 11 (max 567 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stand | 5/27 | 16.8 | 0/3 | 0.0 | 5/30 | 17% | 567! | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stand / bolt:leaning | 3/24 | 10.6 | 0/3 | 0.0 | 3/27 | 11% | 567! | 0 |
| stand / bolt:standing | 2/3 | 66.2 | - | - | 2/3 | 67% | 349! | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:leaning | 3/24 | 10.6 | 0/3 | 0.0 | 3/27 | 11% | 567! | 0 |
| bolt:standing | 2/3 | 66.2 | - | - | 2/3 | 67% | 349! | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pos | 5/9 | 50.3 | - | - | 5/9 | 56% | 567! | 0 |
| rule | 0/12 | 0.0 | - | - | 0/12 | 0% | 394! | 0 |
| size | 0/6 | 0.0 | 0/3 | 0.0 | 0/9 | 0% | 362! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stand -> rc_v1 | 5/27 | 16.8 | 0/3 | 0.0 | 5/30 | 17% | 567! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| plan declined | 15 | 12 | 637.5 | stand_16_leaning_rule_smaller(3), stand_24_leaning_size(3), stand_16_leaning_size(2), stand_30_leaning_rule_longer(2), stand_30_leaning_size(2), stand_24_leaning_pos_robot(1), stand_24_leaning_rule_larger(1), stand_24_leaning_rule_shorter(1) |
| wrong part | 4 | 4 | 170.0 | stand_24_leaning_rule_shorter(2), stand_16_standing_pos_tray(1), stand_24_leaning_pos_robot(1) |
| part not found | 2 | 2 | 85.0 | stand_16_leaning_size(1), stand_30_leaning_rule_longer(1) |
| pose misread | 2 | 2 | 85.0 | stand_30_leaning_pos_tray(1), stand_30_leaning_size(1) |
| grasp missed | 1 | 1 | 42.5 | stand_24_leaning_rule_larger(1) |
| error | 1 | 1 | 42.5 | stand_24_leaning_rule_larger(1) |

## Decline reasons (plan declined rows, grouped)

- 15x `a leaning bolt needs a lay-flat and re-pick before it can be stood in the tray`: stand_16_leaning_rule_smaller, stand_16_leaning_size, stand_24_leaning_pos_robot, stand_24_leaning_rule_larger, stand_24_leaning_rule_shorter, stand_24_leaning_size, stand_30_leaning_rule_longer, stand_30_leaning_size

## Cells scoring exactly 0 on every row (declines / decoy zeroes)

- stand_16_leaning_rule_smaller (stand, bolt:leaning, rule): eval:40 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:41 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:42 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_16_leaning_size (stand, bolt:leaning, size): eval:24 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:25 part not found - goal 0: wrist search found nothing, skipping; public:26 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_24_leaning_rule_larger (stand, bolt:leaning, rule): eval:38 plan declined - goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat and re-pick before ; eval:39 grasp missed - no contact at all (Fmax 0.0 N): planned, never touched the part, held; eval:40 error - policy raised and held: step 143: ValueError: no safe head-down turn after lift [at hidden
- stand_24_leaning_rule_shorter (stand, bolt:leaning, rule): eval:14 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:15 wrong part - decoy decoy in tray; eval:16 wrong part - decoy decoy in tray
- stand_24_leaning_size (stand, bolt:leaning, size): eval:0 plan declined - goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat and re-pick before ; eval:1 plan declined - goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat and re-pick before ; public:2 plan declined - goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat and re-pick before 
- stand_30_leaning_rule_longer (stand, bolt:leaning, rule): eval:28 plan declined - goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat and re-pick before ; eval:29 plan declined - goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat and re-pick before ; eval:30 part not found - goal 0: wrist search found nothing, skipping
- stand_30_leaning_size (stand, bolt:leaning, size): eval:6 pose misread - policy saw lying, engine start pose leaning; eval:7 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; public:8 plan declined - goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat and re-pick before 

## Cells failing on every row


## Policy time guard (hold steps answered while a slow /act step ran)

3 of 30 rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call cost); max act_s 4.2 s per episode. CPU-container rows can differ from GPU rows here only through these holds.
- stand_24_leaning_rule_larger:40:eval 3 hold steps, act_s 4.2, ok False
- stand_24_leaning_size:1:eval 3 hold steps, act_s 2.4, ok False
- stand_24_leaning_size:2:public 3 hold steps, act_s 2.3, ok False

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- stand_24_leaning_pos_robot:32:eval (stand, bolt:leaning) Fmax 566.6 N at step 210/557 stage g0/place/lower ok True stop -; trace 58:268(g0/place/approach) 208:284(g0/place/lower) 209:429(g0/place/lower) 210:567(g0/place/lower)
- stand_30_leaning_pos_tray:41:eval (stand, bolt:leaning) Fmax 445.2 N at step 189/563 stage g0/place/lower ok True stop -; trace 186:146(g0/place/lower) 187:214(g0/place/lower) 188:285(g0/place/lower) 189:445(g0/place/lower)
- stand_30_leaning_pos_tray:40:eval (stand, bolt:leaning) Fmax 421.6 N at step 204/742 stage g0/place/lower ok True stop -; trace 201:372(g0/place/lower) 202:397(g0/place/lower) 203:414(g0/place/lower) 204:422(g0/place/lower)
- stand_30_leaning_rule_longer:28:eval (stand, bolt:leaning) Fmax 394.3 N at step 84/316 stage g0/place/descend ok False stop -; trace 77:383(g0/place/descend) 78:384(g0/place/descend) 79:386(g0/place/descend) 84:394(g0/place/descend)
- stand_30_leaning_size:8:public (stand, bolt:leaning) Fmax 362.1 N at step 198/627 stage g0/place/lower ok False stop -; trace 195:264(g0/place/lower) 196:308(g0/place/lower) 197:344(g0/place/lower) 198:362(g0/place/lower)
- stand_16_standing_pos_tray:45:eval (stand, bolt:standing) Fmax 349.1 N at step 158/174 stage g0/place/lower ok True stop -; trace 157:119(g0/place/lower) 158:349(g0/place/lower)
- stand_24_leaning_pos_robot:33:eval (stand, bolt:leaning) Fmax 253.3 N at step 91/650 stage g0/place/descend ok False stop -; trace 88:253(g0/place/descend) 89:253(g0/place/descend) 90:253(g0/place/descend) 91:253(g0/place/descend)
- stand_30_leaning_rule_longer:29:eval (stand, bolt:leaning) Fmax 236.0 N at step 185/480 stage g0/place/lower ok False stop -; trace 183:102(g0/place/lower) 184:152(g0/place/lower) 185:236(g0/place/lower)
- stand_24_leaning_rule_larger:38:eval (stand, bolt:leaning) Fmax 222.5 N at step 54/339 stage g0/place/approach ok False stop -; trace 51:220(g0/place/approach) 52:221(g0/place/approach) 53:222(g0/place/approach) 54:222(g0/place/approach)
- stand_16_standing_pos_tray:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage g0/place/lower ok True stop -; trace 165:190(g0/place/lower) 166:193(g0/place/lower)
- stand_24_leaning_size:1:eval (stand, bolt:leaning) Fmax 168.9 N at step 58/332 stage g0/place/approach ok False stop -; trace 55:167(g0/place/approach) 56:168(g0/place/approach) 57:169(g0/place/approach) 58:169(g0/place/approach)

over-150 N rows by stage at the peak: place/lower 7, place/descend 2, place/approach 2
over-150 N rows by goal type: stand 11/30
