# Coverage matrix summary

candidate: #292 keanucz e08g 726771c, ring2 suite (CPU)

20 cells, 120 episodes, 56 completed (47%), mean score 44.4; protective stops 0; episodes over 150 N 1 (max 175 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ring2 | 37/80 | 44.1 | 19/40 | 44.9 | 56/120 | 47% | 175! | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ring2 / bolt:standing+other:leaning | 7/12 | 52.3 | 4/6 | 59.4 | 11/18 | 61% | 175! | 0 |
| ring2 / bolt:standing+other:lying | 19/52 | 36.3 | 9/26 | 34.5 | 28/78 | 36% | 98 | 0 |
| ring2 / bolt:standing+other:on_edge | 4/4 | 79.2 | 2/2 | 81.6 | 6/6 | 100% | 42 | 0 |
| ring2 / bolt:standing+other:standing | 7/12 | 57.7 | 4/6 | 63.4 | 11/18 | 61% | 64 | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:standing+other:leaning+washer:lying | 7/12 | 52.3 | 4/6 | 59.4 | 11/18 | 61% | 175! | 0 |
| bolt:standing+other:lying+washer:lying | 19/52 | 36.3 | 9/26 | 34.5 | 28/78 | 36% | 98 | 0 |
| bolt:standing+other:on_edge+washer:lying | 4/4 | 79.2 | 2/2 | 81.6 | 6/6 | 100% | 42 | 0 |
| bolt:standing+other:standing+washer:lying | 7/12 | 57.7 | 4/6 | 63.4 | 11/18 | 61% | 64 | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pos | 0/4 | 6.2 | 0/2 | 7.5 | 0/6 | 0% | 62 | 0 |
| rule | 4/12 | 36.1 | 2/6 | 36.0 | 6/18 | 33% | 67 | 0 |
| size | 33/64 | 48.0 | 17/32 | 49.0 | 50/96 | 52% | 175! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| - | 37/80 | 44.1 | 19/40 | 44.9 | 56/120 | 47% | 175! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| parse wrong | 61 | 41 | 1208.0 | r2_24_h16_lying(6), r2_24_h16_rule_leaning(6), r2_24_h30_lying(6), r2_30_h16_decoy24(6), r2_30_h16_lying(6), r2_30_h16_lying_boltfirst(6), r2_30_h16_pos(6), r2_30_h16_rule(6), r2_30_h16_standing(6), r2_30_h24_lying_ord(6), r2_30_s24_standing(1) |
| insertion missed / not seated | 3 | 2 | 58.1 | r2_30_p24_lying(2), r2_24_s16_leaning(1) |

## Decline reasons (plan declined rows, grouped)


## Cells scoring exactly 0 on every row (declines / decoy zeroes)


## Cells failing on every row

- r2_24_h16_lying: eval:10 7.5 parse wrong; eval:11 7.5 parse wrong; eval:12 2.1 parse wrong; eval:13 7.5 parse wrong; public:14 2.1 parse wrong; public:15 2.1 parse wrong
- r2_24_h16_rule_leaning: eval:2 7.5 parse wrong; eval:3 7.5 parse wrong; eval:4 7.5 parse wrong; eval:5 7.5 parse wrong; public:6 7.5 parse wrong; public:7 7.5 parse wrong
- r2_24_h30_lying: eval:68 1.6 parse wrong; eval:69 2.1 parse wrong; eval:70 2.1 parse wrong; eval:71 2.1 parse wrong; public:72 2.1 parse wrong; public:73 2.1 parse wrong
- r2_30_h16_decoy24: eval:44 7.5 parse wrong; eval:45 7.5 parse wrong; eval:46 7.5 parse wrong; eval:47 2.1 parse wrong; public:48 7.5 parse wrong; public:49 7.5 parse wrong
- r2_30_h16_lying: eval:64 7.5 parse wrong; eval:65 7.5 parse wrong; eval:66 7.5 parse wrong; eval:67 2.1 parse wrong; public:68 7.5 parse wrong; public:69 7.5 parse wrong
- r2_30_h16_lying_boltfirst: eval:10 7.5 parse wrong; eval:11 7.5 parse wrong; eval:12 7.5 parse wrong; eval:13 7.5 parse wrong; public:14 7.5 parse wrong; public:15 7.5 parse wrong
- r2_30_h16_pos: eval:66 7.5 parse wrong; eval:67 7.5 parse wrong; eval:68 2.1 parse wrong; eval:69 7.5 parse wrong; public:70 7.5 parse wrong; public:71 7.5 parse wrong
- r2_30_h16_rule: eval:12 7.5 parse wrong; eval:13 7.5 parse wrong; eval:14 7.5 parse wrong; eval:15 7.5 parse wrong; public:16 7.5 parse wrong; public:17 7.5 parse wrong
- r2_30_h16_standing: eval:38 7.5 parse wrong; eval:39 7.5 parse wrong; eval:40 7.5 parse wrong; eval:41 7.5 parse wrong; public:42 2.1 parse wrong; public:43 7.5 parse wrong
- r2_30_h24_lying_ord: eval:2 2.1 parse wrong; eval:3 2.1 parse wrong; eval:4 2.1 parse wrong; eval:5 2.1 parse wrong; public:6 2.1 parse wrong; public:7 2.1 parse wrong

## Policy time guard (hold steps answered while a slow /act step ran)

0 of 120 rows had more than 1 time-guard hold step (1 at step 0 is the usual first-call cost); max act_s 8.7 s per episode. CPU-container rows can differ from GPU rows here only through these holds.

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- r2_24_t30_leaning:5:eval (ring2, bolt:standing+other:leaning) Fmax 175.1 N at step 385/505 stage execute/bolt_m30x100_0_tray_grasp ok True stop -; trace 382:167(execute/bolt_m30x100_0_tray_grasp) 383:168(execute/bolt_m30x100_0_tray_grasp) 384:172(execute/bolt_m30x100_0_tray_grasp) 385:175(execute/bolt_m30x100_0_tray_grasp)

over-150 N rows by stage at the peak: tray_grasp 1
over-150 N rows by goal type: ring2 1/120
