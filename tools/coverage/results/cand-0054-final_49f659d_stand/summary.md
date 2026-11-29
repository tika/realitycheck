# Coverage matrix summary

candidate: natalie/cand-0054-final @ 49f659d (superseded)

18 cells, 54 episodes, 31 completed (57%), mean score 54.2; protective stops 0; episodes over 150 N 13 (max 394 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stand | 31/54 | 54.2 | - | - | 31/54 | 57% | 394! | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stand / bolt:leaning | 5/18 | 23.4 | - | - | 5/18 | 28% | 394! | 0 |
| stand / bolt:lying | 13/18 | 67.6 | - | - | 13/18 | 72% | 62 | 0 |
| stand / bolt:standing | 13/18 | 71.5 | - | - | 13/18 | 72% | 349! | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:leaning | 5/18 | 23.4 | - | - | 5/18 | 28% | 394! | 0 |
| bolt:lying | 13/18 | 67.6 | - | - | 13/18 | 72% | 62 | 0 |
| bolt:standing | 13/18 | 71.5 | - | - | 13/18 | 72% | 349! | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pos | 11/18 | 57.8 | - | - | 11/18 | 61% | 349! | 0 |
| rule | 20/36 | 52.3 | - | - | 20/36 | 56% | 394! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stand -> rc_v1 | 31/54 | 54.2 | - | - | 31/54 | 57% | 394! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| plan declined | 9 | 9 | 381.6 | stand_16_leaning_rule_smaller(1), stand_24_leaning_pos_robot(1), stand_24_leaning_rule_larger(1), stand_24_leaning_rule_shorter(1), stand_24_lying_pos(1), stand_24_standing_rule_shorter(1), stand_30_leaning_pos_tray(1), stand_30_leaning_rule_longer(1), stand_30_lying_pos_robot(1) |
| grasp missed | 5 | 5 | 212.5 | stand_16_lying_rule_smaller(2), stand_24_leaning_rule_larger(1), stand_24_standing_rule_larger(1), stand_30_standing_rule_longer(1) |
| wrong part | 4 | 4 | 170.0 | stand_24_leaning_rule_shorter(2), stand_16_standing_pos_tray(1), stand_24_leaning_pos_robot(1) |
| pose misread | 2 | 2 | 85.0 | stand_30_leaning_pos_tray(1), stand_30_standing_rule_longer(1) |
| error | 1 | 1 | 42.5 | stand_24_leaning_rule_larger(1) |
| part not found | 1 | 1 | 42.5 | stand_30_leaning_rule_longer(1) |
| dropped / not delivered | 1 | 1 | 41.5 | stand_30_lying_rule_larger(1) |

## Decline reasons (plan declined rows, grouped)

- 6x `stand family`: stand_16_leaning_rule_smaller, stand_24_leaning_pos_robot, stand_24_leaning_rule_larger, stand_24_leaning_rule_shorter, stand_30_leaning_pos_tray, stand_30_leaning_rule_longer
- 2x `bolt insertion needs calibrated head_xyz and tip_xyz for this pose`: stand_24_lying_pos, stand_24_standing_rule_shorter
- 1x `fixture=False, target=True`: stand_30_lying_pos_robot

## Cells scoring exactly 0 on every row (declines / decoy zeroes)

- stand_24_leaning_rule_larger (stand, bolt:leaning, rule): eval:38 plan declined - goal 0: lay-flat (stand family): plan declined (a leaning bolt needs a lay-flat and re-pic; eval:39 grasp missed - no contact at all (Fmax 0.0 N): planned, never touched the part, held; eval:40 error - policy raised and held: step 143: ValueError: no safe head-down turn after lift [at hidden
- stand_24_leaning_rule_shorter (stand, bolt:leaning, rule): eval:14 plan declined - goal 0: lay-flat (stand family): plan declined (a leaning bolt needs a lay-flat and re-pic; eval:15 wrong part - decoy decoy in tray; eval:16 wrong part - decoy decoy in tray

## Cells failing on every row


## Policy time guard (hold steps answered while a slow /act step ran)

0 of 54 rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call cost); max act_s 2.6 s per episode. CPU-container rows can differ from GPU rows here only through these holds.

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- stand_30_leaning_rule_longer:28:eval (stand, bolt:leaning) Fmax 394.3 N at step 84/316 stage ? ok False stop -
- stand_16_standing_pos_tray:45:eval (stand, bolt:standing) Fmax 349.1 N at step 158/174 stage ? ok True stop -
- stand_24_leaning_pos_robot:32:eval (stand, bolt:leaning) Fmax 268.3 N at step 58/687 stage ? ok True stop -
- stand_24_leaning_pos_robot:33:eval (stand, bolt:leaning) Fmax 253.3 N at step 90/648 stage ? ok False stop -
- stand_16_leaning_rule_smaller:42:eval (stand, bolt:leaning) Fmax 251.0 N at step 42/330 stage ? ok False stop -
- stand_24_leaning_pos_robot:34:eval (stand, bolt:leaning) Fmax 237.6 N at step 103/329 stage ? ok False stop -
- stand_24_leaning_rule_larger:38:eval (stand, bolt:leaning) Fmax 222.5 N at step 54/339 stage ? ok False stop -
- stand_24_leaning_rule_shorter:14:eval (stand, bolt:leaning) Fmax 214.3 N at step 60/334 stage ? ok False stop -
- stand_16_standing_pos_tray:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage ? ok True stop -
- stand_16_standing_rule_smaller:46:eval (stand, bolt:standing) Fmax 193.1 N at step 166/212 stage ? ok True stop -
- stand_16_standing_pos_robot:3:eval (stand, bolt:standing) Fmax 182.5 N at step 154/276 stage ? ok True stop -
- stand_16_standing_rule_smaller:47:eval (stand, bolt:standing) Fmax 181.7 N at step 191/214 stage ? ok True stop -
- stand_16_leaning_rule_smaller:40:eval (stand, bolt:leaning) Fmax 167.2 N at step 570/644 stage ? ok True stop -

over-150 N rows by stage at the peak: ? 13
over-150 N rows by goal type: stand 13/54
