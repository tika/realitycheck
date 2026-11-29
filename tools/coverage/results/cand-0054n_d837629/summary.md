# Coverage matrix summary

candidate: ref natalie/cand-0054n @ d837629ea

136 cells, 329 episodes, 216 completed (66%), mean score 58.9; protective stops 0; episodes over 150 N 30 (max 396 N).

## By goal type

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 | 4/6 | 51.8 | 1/1 | 73.1 | 5/7 | 71% | 68 | 0 |
| bore | 26/32 | 67.9 | 3/3 | 81.6 | 29/35 | 83% | 125 | 0 |
| fixture | 6/16 | 32.3 | 4/6 | 55.3 | 10/22 | 45% | 165! | 0 |
| mixed | 3/8 | 35.1 | - | - | 3/8 | 38% | 117 | 0 |
| nuts2 | 2/4 | 42.4 | - | - | 2/4 | 50% | 43 | 0 |
| pair | 25/36 | 56.1 | 3/5 | 47.0 | 28/41 | 68% | 245! | 0 |
| pocket | 16/20 | 71.4 | 3/3 | 88.4 | 19/23 | 83% | 41 | 0 |
| ring | 12/14 | 78.8 | 2/2 | 95.8 | 14/16 | 88% | 60 | 0 |
| stack | 6/20 | 25.6 | 4/5 | 60.8 | 10/25 | 40% | 84 | 0 |
| stand | 42/76 | 53.3 | 4/7 | 54.7 | 46/83 | 55% | 396! | 0 |
| tray | 36/44 | 80.7 | 4/5 | 77.9 | 40/49 | 82% | 232! | 0 |
| tray2 | 6/6 | 82.5 | 1/1 | 84.3 | 7/7 | 100% | 251! | 0 |
| washer_hole | 2/8 | 24.4 | 1/1 | 75.9 | 3/9 | 33% | 43 | 0 |

## By goal type x start pose

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolts2 / bolt16:leaning+bolt24:lying | 0/2 | 7.5 | - | - | 0/2 | 0% | 68 | 0 |
| bolts2 / bolt16:lying+bolt30:lying | 2/2 | 76.2 | 1/1 | 73.1 | 3/3 | 100% | 62 | 0 |
| bolts2 / bolt24:standing+bolt30:lying | 2/2 | 71.8 | - | - | 2/2 | 100% | 62 | 0 |
| bore / bolt:leaning | 6/8 | 65.8 | - | - | 6/8 | 75% | 125 | 0 |
| bore / bolt:lying | 16/16 | 83.5 | 3/3 | 81.6 | 19/19 | 100% | 64 | 0 |
| bore / bolt:standing | 4/8 | 38.9 | - | - | 4/8 | 50% | 72 | 0 |
| fixture / bolt:leaning+nut:lying | 0/2 | 7.5 | 1/1 | 81.7 | 1/3 | 33% | 165! | 0 |
| fixture / bolt:leaning+nut:on_edge | 0/2 | 3.8 | 0/1 | 7.5 | 0/3 | 0% | 131 | 0 |
| fixture / bolt:lying+nut:lying | 6/8 | 58.3 | 3/3 | 78.4 | 9/11 | 82% | 39 | 0 |
| fixture / bolt:lying+nut:on_edge | 0/2 | 9.5 | 0/1 | 7.5 | 0/3 | 0% | 33 | 0 |
| fixture / bolt:standing+nut:on_edge | 0/2 | 4.5 | - | - | 0/2 | 0% | 29 | 0 |
| mixed / bolt:lying+nut:lying | 1/2 | 43.9 | - | - | 1/2 | 50% | 61 | 0 |
| mixed / bolt:lying+washer:lying | 0/2 | 9.6 | - | - | 0/2 | 0% | 61 | 0 |
| mixed / bolt:standing+nut:on_edge | 1/2 | 42.2 | - | - | 1/2 | 50% | 58 | 0 |
| mixed / nut:lying+washer:lying | 1/2 | 44.5 | - | - | 1/2 | 50% | 117 | 0 |
| nuts2 / nut24:lying+nut36:lying | 2/2 | 80.3 | - | - | 2/2 | 100% | 16 | 0 |
| nuts2 / nut30:on_edge+nut36:lying | 0/2 | 4.3 | - | - | 0/2 | 0% | 43 | 0 |
| pair / bolt:leaning+nut:lying | 2/4 | 44.4 | 0/1 | 7.5 | 2/5 | 40% | 83 | 0 |
| pair / bolt:leaning+nut:on_edge | 0/2 | 8.4 | 0/1 | 1.6 | 0/3 | 0% | 61 | 0 |
| pair / bolt:lying+nut:lying | 17/22 | 61.8 | 3/3 | 75.2 | 20/25 | 80% | 245! | 0 |
| pair / bolt:lying+nut:on_edge | 4/4 | 75.4 | - | - | 4/4 | 100% | 64 | 0 |
| pair / bolt:standing+nut:lying | 2/2 | 75.5 | - | - | 2/2 | 100% | 74 | 0 |
| pair / bolt:standing+nut:on_edge | 0/2 | 7.5 | - | - | 0/2 | 0% | 16 | 0 |
| pocket / nut:lying | 12/12 | 89.8 | 3/3 | 88.4 | 15/15 | 100% | 16 | 0 |
| pocket / nut:on_edge | 4/8 | 43.9 | - | - | 4/8 | 50% | 41 | 0 |
| ring / bolt:standing+washer:lying | 10/12 | 76.5 | 2/2 | 95.8 | 12/14 | 86% | 60 | 0 |
| ring / bolt:standing+washer:lying+decoy:standing | 2/2 | 92.8 | - | - | 2/2 | 100% | 51 | 0 |
| stack / bolt:leaning+washer:lying | 0/4 | 3.0 | 1/2 | 38.8 | 1/6 | 17% | 66 | 0 |
| stack / bolt:lying+washer:lying | 4/10 | 33.8 | 2/2 | 76.3 | 6/12 | 50% | 64 | 0 |
| stack / bolt:standing+washer:lying | 2/6 | 27.2 | 1/1 | 73.6 | 3/7 | 43% | 84 | 0 |
| stand / bolt:leaning | 0/24 | 0.0 | 0/3 | 0.0 | 0/27 | 0% | 396! | 0 |
| stand / bolt:lying | 21/26 | 75.7 | 3/3 | 94.0 | 24/29 | 83% | 201! | 0 |
| stand / bolt:standing | 21/26 | 80.0 | 1/1 | 100.8 | 22/27 | 81% | 351! | 0 |
| tray / bolt:leaning | 4/8 | 49.0 | 1/2 | 48.0 | 5/10 | 50% | 153! | 0 |
| tray / bolt:lying | 12/12 | 101.7 | 1/1 | 102.1 | 13/13 | 100% | 81 | 0 |
| tray / bolt:standing | 8/8 | 95.1 | 1/1 | 96.6 | 9/9 | 100% | 204! | 0 |
| tray / nut:lying | 5/6 | 81.4 | - | - | 5/6 | 83% | 166! | 0 |
| tray / nut:on_edge | 3/6 | 50.1 | - | - | 3/6 | 50% | 131 | 0 |
| tray / washer:lying | 4/4 | 96.8 | 1/1 | 95.0 | 5/5 | 100% | 232! | 0 |
| tray2 / bolt:lying+nut:lying | 2/2 | 83.6 | 1/1 | 84.3 | 3/3 | 100% | 218! | 0 |
| tray2 / bolt:standing+washer:lying | 2/2 | 80.6 | - | - | 2/2 | 100% | 228! | 0 |
| tray2 / nut_a:on_edge+nut_b:lying | 2/2 | 83.2 | - | - | 2/2 | 100% | 251! | 0 |
| washer_hole / washer:lying | 2/8 | 24.4 | 1/1 | 75.9 | 3/9 | 33% | 43 | 0 |

## By start pose of the goal parts (as drawn by the engine)

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bolt:leaning | 10/40 | 23.0 | 1/5 | 19.2 | 11/45 | 24% | 396! | 0 |
| bolt:leaning+nut:lying | 2/6 | 32.1 | 1/2 | 44.6 | 3/8 | 38% | 165! | 0 |
| bolt:leaning+nut:on_edge | 0/4 | 6.1 | 0/2 | 4.5 | 0/6 | 0% | 131 | 0 |
| bolt:leaning+washer:lying | 0/4 | 3.0 | 1/2 | 38.8 | 1/6 | 17% | 66 | 0 |
| bolt:lying | 49/54 | 83.8 | 7/7 | 89.8 | 56/61 | 92% | 201! | 0 |
| bolt:lying+nut:lying | 26/34 | 61.2 | 7/7 | 77.9 | 33/41 | 80% | 245! | 0 |
| bolt:lying+nut:on_edge | 4/6 | 53.4 | 0/1 | 7.5 | 4/7 | 57% | 64 | 0 |
| bolt:lying+washer:lying | 4/12 | 29.7 | 2/2 | 76.3 | 6/14 | 43% | 64 | 0 |
| bolt:standing | 33/42 | 75.0 | 2/2 | 98.7 | 35/44 | 80% | 351! | 0 |
| bolt:standing+nut:lying | 2/2 | 75.5 | - | - | 2/2 | 100% | 74 | 0 |
| bolt:standing+nut:on_edge | 1/6 | 18.1 | - | - | 1/6 | 17% | 58 | 0 |
| bolt:standing+washer:lying | 16/22 | 64.9 | 3/3 | 88.4 | 19/25 | 76% | 228! | 0 |
| bolt_a:leaning+bolt_b:lying | 0/2 | 7.5 | - | - | 0/2 | 0% | 68 | 0 |
| bolt_a:lying+bolt_b:lying | 2/2 | 76.2 | 1/1 | 73.1 | 3/3 | 100% | 62 | 0 |
| bolt_a:standing+bolt_b:lying | 2/2 | 71.8 | - | - | 2/2 | 100% | 62 | 0 |
| nut:lying | 17/18 | 87.0 | 3/3 | 88.4 | 20/21 | 95% | 166! | 0 |
| nut:lying+washer:lying | 1/2 | 44.5 | - | - | 1/2 | 50% | 117 | 0 |
| nut:on_edge | 7/14 | 46.5 | - | - | 7/14 | 50% | 131 | 0 |
| nut_a:lying+nut_b:lying | 2/2 | 80.3 | - | - | 2/2 | 100% | 16 | 0 |
| nut_a:on_edge+nut_b:lying | 2/4 | 43.8 | - | - | 2/4 | 50% | 251! | 0 |
| washer:lying | 6/12 | 48.6 | 2/2 | 85.5 | 8/14 | 57% | 232! | 0 |

## By wording kind

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bare | 22/24 | 85.1 | 4/4 | 97.4 | 26/28 | 93% | 279! | 0 |
| pos | 18/26 | 63.4 | 1/1 | 77.9 | 19/27 | 70% | 351! | 0 |
| rule | 42/76 | 51.4 | 3/5 | 50.8 | 45/81 | 56% | 396! | 0 |
| size | 104/164 | 56.1 | 22/29 | 64.0 | 126/193 | 65% | 251! | 0 |

## By routed owner

|  | eval ok/n | eval mean | public ok/n | public mean | all ok/n | rate | Fmax | stops |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| m36 -> rc_v1 | 16/20 | 65.2 | 2/2 | 83.3 | 18/22 | 82% | 245! | 0 |
| other -> rc_v1 | 58/92 | 54.0 | 12/14 | 70.4 | 70/106 | 66% | 228! | 0 |
| pair -> rc_v1 | 14/24 | 48.4 | 2/4 | 39.5 | 16/28 | 57% | 83 | 0 |
| ring -> rc_v1 | 12/14 | 78.8 | 2/2 | 95.8 | 14/16 | 88% | 60 | 0 |
| stack -> lean_stack | 6/18 | 28.0 | 4/5 | 60.8 | 10/23 | 43% | 84 | 0 |
| stand -> rc_v1 | 42/76 | 53.3 | 4/7 | 54.7 | 46/83 | 55% | 396! | 0 |
| tray -> rc_v1 | 38/46 | 80.8 | 4/5 | 77.9 | 42/51 | 82% | 251! | 0 |

## Failure categories by weighted points lost

Points lost = (85 - score) x cell weight / the cell's rows (1.5 likely-hidden: stack/stand/ring/pair/bore; 1.0 public look-alikes; 0.5 other), summed over failed rows.

| category | rows | eval rows | weighted pts lost | cells (rows) |
| --- | --- | --- | --- | --- |
| plan declined | 33 | 30 | 1335.2 | stand_24_leaning_pos_robot(3), stand_24_leaning_rule_larger(3), stand_24_leaning_size(3), bore_16_standing_size(2), pocket_24_on_edge_size(2), stand_16_leaning_rule_smaller(2), stand_16_leaning_size(2), stand_24_leaning_rule_shorter(2), stand_30_leaning_pos_tray(2), stand_30_leaning_rule_longer(2), stand_30_leaning_size(2), bolts2_16_24_leaning_lying(1), p2_leaning_on_edge_rule(1), p2_lying_lying_rule(1), p2_lying_lying_shorter(1), p2_lying_on_edge_rule(1), pair_16_30_lying_lying(1), pair_24_30_lying_lying(1), stand_30_lying_pos_robot(1) |
| grasp missed | 25 | 22 | 945.1 | tray_b16_leaning_size(3), p2_leaning_lying_rule(2), pair_16_24_leaning_lying(2), bolts2_16_24_leaning_lying(1), bore_24_standing_rule_longer(1), bore_30_standing_size(1), p2_leaning_on_edge_rule(1), p2like_24_24_larger_standing(1), pair_16_36_lying_lying(1), pair_30_24_lying_lying(1), pair_30_30_standing_on_edge(1), pocket_36_on_edge_size(1), ring_30_standing_nut_decoy(1), ring_30_standing_size(1), stand_16_lying_rule_smaller(1), stand_30_standing_rule_longer(1), stand_30_standing_size(1), tray_b24_leaning_size(1), tray_n24_on_edge_size(1), tray_n30_lying_size(1), tray_n30_on_edge_size(1) |
| stack/ring specialist failed | 13 | 12 | 656.4 | stack_24_leaning_size(3), stack_30_leaning_size(2), stack_30_lying_rule_larger(2), stack_30_standing_bare(2), stack_30_standing_size(2), stack_24_lying_size(1), stack_30_lying_size(1) |
| parse wrong | 12 | 12 | 436.8 | stand_30_lying_rule_larger(2), mixed_bore30_nut24tray(1), mixed_pocket36_washer_tray(1), mixed_stand24_pocket30(1), stand_16_leaning_rule_smaller(1), stand_16_standing_pos_robot(1), stand_16_standing_rule_smaller(1), stand_24_standing_rule_larger(1), stand_30_leaning_pos_tray(1), stand_30_leaning_rule_longer(1), stand_30_lying_rule_longer(1) |
| insertion missed / not seated | 13 | 12 | 351.9 | mixed_bore24_washer16(2), washer_hole_16(2), washer_hole_30(2), bore_24_leaning_size(1), p2_lying_on_edge_rule(1), pair_16_30_lying_lying(1), pair_24_30_leaning_on_edge(1), tray_b30_leaning_size(1), washer_hole_24(1), washer_hole_30_rule(1) |
| wrong part | 5 | 4 | 136.4 | p2_leaning_on_edge_rule(1), p2_lying_on_edge_rule(1), nuts2_30_36_on_edge_lying(1), stand_24_leaning_rule_shorter(1), tray_n24_on_edge_size(1) |
| route wrong | 2 | 2 | 121.4 | stack_24_lying_unordered(2) |
| part not found | 3 | 3 | 119.3 | p2like_24_24_larger_standing(1), pair_16_24_leaning_lying(1), stand_16_leaning_size(1) |
| pose misread | 2 | 2 | 106.2 | bore_24_leaning_rule_shorter(1), stand_30_leaning_size(1) |
| nut tipping failed | 3 | 3 | 97.7 | nuts2_30_36_on_edge_lying(1), pair_30_30_standing_on_edge(1), pocket_30_on_edge_size(1) |
| dropped / not delivered | 2 | 2 | 76.5 | pair_24_30_leaning_on_edge(2) |

## Decline reasons (plan declined rows, grouped)

- 20x `a leaning bolt needs a lay-flat and re-pick before it can be stood in the tray`: stand_16_leaning_rule_smaller, stand_16_leaning_size, stand_24_leaning_pos_robot, stand_24_leaning_rule_larger, stand_24_leaning_rule_shorter, stand_24_leaning_size, stand_30_leaning_pos_tray, stand_30_leaning_rule_longer, stand_30_leaning_size
- 5x `fixture=False, target=True`: p2_lying_lying_rule, p2_lying_lying_shorter, pair_16_30_lying_lying, stand_24_leaning_size, stand_30_lying_pos_robot
- 2x `no safe leaning grasp approach`: bolts2_16_24_leaning_lying, p2_leaning_on_edge_rule
- 2x `standing insertion requires tipping and reacquiring the bolt`: bore_16_standing_size
- 2x `no plan / skip note for policy goal 0`: pocket_24_on_edge_size
- 1x `no safe on-edge nut tipping path`: p2_lying_on_edge_rule
- 1x `no plan / skip note for policy goal 1`: pair_24_30_lying_lying

## Cells scoring exactly 0 on every row (declines / decoy zeroes)

- bore_16_standing_size (bore, bolt:standing, size): eval:66 plan declined - goal 0: insertion declined (standing insertion requires tipping and reacquiring the bolt),; eval:67 plan declined - goal 0: insertion declined (standing insertion requires tipping and reacquiring the bolt),
- pocket_24_on_edge_size (pocket, nut:on_edge, size): eval:26 plan declined - silent: the goal never attempted (no plan / skip note for policy goal 0), policy held from; eval:27 plan declined - silent: the goal never attempted (no plan / skip note for policy goal 0), policy held from
- stand_16_leaning_rule_smaller (stand, bolt:leaning, rule): eval:40 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:41 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:42 parse wrong - goal images overrode a stand goal, pose 'standing' dropped (plain tray goals): words [('bo
- stand_16_leaning_size (stand, bolt:leaning, size): eval:24 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:25 part not found - goal 0: wrist search found nothing, skipping; public:26 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_24_leaning_pos_robot (stand, bolt:leaning, pos): eval:32 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:33 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:34 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_24_leaning_rule_larger (stand, bolt:leaning, rule): eval:38 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:39 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:40 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_24_leaning_rule_shorter (stand, bolt:leaning, rule): eval:14 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:15 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:16 wrong part - decoy decoy in tray
- stand_24_leaning_size (stand, bolt:leaning, size): eval:0 plan declined - goal 0: look failed (fixture=False, target=True), skipping; eval:1 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; public:2 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_30_leaning_pos_tray (stand, bolt:leaning, pos): eval:40 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:41 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:42 parse wrong - goal images overrode a stand goal, pose 'standing' dropped (plain tray goals): words [('bo
- stand_30_leaning_rule_longer (stand, bolt:leaning, rule): eval:28 parse wrong - goal images overrode a stand goal, pose 'standing' dropped (plain tray goals): words [('bo; eval:29 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; eval:30 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- stand_30_leaning_size (stand, bolt:leaning, size): eval:6 pose misread - policy saw lying, engine start pose leaning; eval:7 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood ; public:8 plan declined - goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick before it can be stood 
- tray_b16_leaning_size (tray, bolt:leaning, size): eval:52 grasp missed - part barely moved (doneness 0.0, d 175.5 mm, Fmax 64.7 N): planned, picked nothing, held; eval:53 grasp missed - part barely moved (doneness 0.0, d 174.2 mm, Fmax 59.6 N): planned, picked nothing, held; public:54 grasp missed - part barely moved (doneness 0.0, d 175.1 mm, Fmax 95.6 N): planned, picked nothing, held

## Cells failing on every row

- bolts2_16_24_leaning_lying: eval:68 7.5 plan declined; eval:69 7.5 grasp missed
- mixed_bore24_washer16: eval:28 9.6 insertion missed / not seated; eval:29 9.6 insertion missed / not seated
- nuts2_30_36_on_edge_lying: eval:8 7.5 nut tipping failed; eval:9 1.2 wrong part
- p2_leaning_on_edge_rule: eval:68 0.0 plan declined; eval:69 7.5 wrong part; public:70 7.5 grasp missed
- p2_lying_on_edge_rule: eval:44 9.5 plan declined; eval:45 9.5 insertion missed / not seated; public:46 7.5 wrong part
- p2like_24_24_larger_standing: eval:28 0.0 grasp missed; eval:29 8.9 part not found
- pair_16_24_leaning_lying: eval:48 7.5 part not found; eval:49 7.5 grasp missed; public:50 7.5 grasp missed
- pair_24_30_leaning_on_edge: eval:76 8.5 dropped / not delivered; eval:77 8.4 dropped / not delivered; public:78 1.6 insertion missed / not seated
- pair_30_30_standing_on_edge: eval:70 7.5 grasp missed; eval:71 7.5 nut tipping failed
- stack_24_leaning_size: eval:44 2.9 stack/ring specialist failed; eval:45 3.3 stack/ring specialist failed; public:46 4.2 stack/ring specialist failed
- stack_24_lying_unordered: eval:14 3.9 route wrong; eval:15 4.2 route wrong
- stack_30_lying_rule_larger: eval:26 7.6 stack/ring specialist failed; eval:27 1.0 stack/ring specialist failed
- stack_30_standing_bare: eval:4 2.1 stack/ring specialist failed; eval:5 2.0 stack/ring specialist failed
- stack_30_standing_size: eval:0 2.0 stack/ring specialist failed; eval:1 2.2 stack/ring specialist failed
- tray_n24_on_edge_size: eval:26 0.6 grasp missed; eval:27 0.0 wrong part
- washer_hole_16: eval:38 4.2 insertion missed / not seated; eval:39 4.2 insertion missed / not seated
- washer_hole_30: eval:56 4.2 insertion missed / not seated; eval:57 4.2 insertion missed / not seated

## Rows over 150 N or with a protective stop

Peak = the step the episode's running max TCP force was set, of the episode's steps; stage = the policy's goal index / phase / mover stage at that step (only rows from runs with stage capture); trace = each rise of the running max above 100 N as step:N(stage).

- stand_30_leaning_rule_longer:28:eval (stand, bolt:leaning) Fmax 396.4 N at step 341/470 stage ? ok False stop -
- stand_16_standing_pos_tray:45:eval (stand, bolt:standing) Fmax 351.0 N at step 158/194 stage ? ok True stop -
- stand_16_standing_bare:73:eval (stand, bolt:standing) Fmax 279.0 N at step 160/216 stage g0/place/lower ok True stop -; trace 160:279(g0/place/lower)
- tray2_n24_n36:48:eval (tray2, nut_a:on_edge+nut_b:lying) Fmax 251.1 N at step 174/667 stage g0/place/lower ok True stop -; trace 171:242(g0/place/lower) 172:248(g0/place/lower) 173:250(g0/place/lower) 174:251(g0/place/lower)
- stand_16_standing_size:12:eval (stand, bolt:standing) Fmax 245.8 N at step 157/279 stage g0/place/lower ok True stop -; trace 157:246(g0/place/lower)
- pair_16_36_lying_lying:75:eval (pair, bolt:lying+nut:lying) Fmax 245.4 N at step 654/757 stage g1/pick/descend ok False stop -; trace 651:244(g1/pick/descend) 652:245(g1/pick/descend) 653:245(g1/pick/descend) 654:245(g1/pick/descend)
- tray2_n24_n36:49:eval (tray2, nut_a:on_edge+nut_b:lying) Fmax 232.0 N at step 145/691 stage g0/place/lower ok True stop -; trace 145:232(g0/place/lower)
- p1_washer_lying:51:eval (tray, washer:lying) Fmax 231.7 N at step 156/172 stage g0/place/lower ok True stop -; trace 156:232(g0/place/lower)
- tray2_b30_w33_standing:58:eval (tray2, bolt:standing+washer:lying) Fmax 227.9 N at step 187/763 stage g0/place/lower ok True stop -; trace 184:206(g0/place/lower) 185:217(g0/place/lower) 186:224(g0/place/lower) 187:228(g0/place/lower)
- tray2_b24_n30:67:eval (tray2, bolt:lying+nut:lying) Fmax 217.9 N at step 561/660 stage g1/place/lower ok True stop -; trace 561:218(g1/place/lower)
- tray_w33_lying_rule:46:eval (tray, washer:lying) Fmax 217.5 N at step 191/293 stage g0/place/lower ok True stop -; trace 191:218(g0/place/lower)
- tray_b24_standing_size:50:eval (tray, bolt:standing) Fmax 203.9 N at step 268/314 stage g0/place/lower ok True stop -; trace 268:204(g0/place/lower)
- stand_16_standing_pos_tray:46:eval (stand, bolt:standing) Fmax 203.3 N at step 168/218 stage ? ok True stop -
- stand_16_standing_rule_smaller:46:eval (stand, bolt:standing) Fmax 203.3 N at step 168/218 stage ? ok True stop -
- stand_16_standing_bare:72:eval (stand, bolt:standing) Fmax 201.5 N at step 162/217 stage g0/place/lower ok True stop -; trace 162:202(g0/place/lower)
- stand_30_lying_rule_larger:72:eval (stand, bolt:lying) Fmax 201.4 N at step 451/779 stage ? ok False stop -
- p1_washer_lying:52:public (tray, washer:lying) Fmax 189.0 N at step 200/301 stage g0/place/lower ok True stop -; trace 200:189(g0/place/lower)
- tray_w33_lying_rule:47:eval (tray, washer:lying) Fmax 184.4 N at step 214/317 stage g0/place/lower ok True stop -; trace 214:184(g0/place/lower)
- stand_16_standing_pos_robot:3:eval (stand, bolt:standing) Fmax 183.9 N at step 154/275 stage ? ok True stop -
- stand_16_standing_rule_smaller:47:eval (stand, bolt:standing) Fmax 183.3 N at step 190/213 stage ? ok True stop -
- p1_bolt_standing:67:eval (tray, bolt:standing) Fmax 183.0 N at step 261/279 stage g0/place/lower ok True stop -; trace 260:118(g0/place/lower) 261:183(g0/place/lower)
- p1_washer_lying:50:eval (tray, washer:lying) Fmax 179.5 N at step 208/305 stage g0/place/lower ok True stop -; trace 208:180(g0/place/lower)
- tray_b24_standing_size:51:eval (tray, bolt:standing) Fmax 179.0 N at step 285/328 stage g0/place/lower ok True stop -; trace 281:166(g0/place/lower) 285:179(g0/place/lower)
- tray_b16_standing_size:5:eval (tray, bolt:standing) Fmax 168.3 N at step 287/332 stage g0/place/lower ok True stop -; trace 287:168(g0/place/lower)
- tray_n36_lying_size:27:eval (tray, nut:lying) Fmax 165.5 N at step 176/273 stage g0/place/lower ok True stop -; trace 175:131(g0/place/lower) 176:166(g0/place/lower)
- p2_leaning_lying_rule:53:eval (fixture, bolt:leaning+nut:lying) Fmax 164.7 N at step 93/581 stage g0/place/descend ok False stop -; trace 90:151(g0/place/descend) 91:159(g0/place/descend) 92:162(g0/place/descend) 93:165(g0/place/descend)
- tray_b16_standing_size:4:eval (tray, bolt:standing) Fmax 161.2 N at step 283/304 stage g0/place/lower ok True stop -; trace 283:161(g0/place/lower)
- tray2_b30_w33_standing:59:eval (tray2, bolt:standing+washer:lying) Fmax 159.8 N at step 194/866 stage g0/place/lower ok True stop -; trace 190:152(g0/place/lower) 192:154(g0/place/lower) 193:158(g0/place/lower) 194:160(g0/place/lower)
- p1_bolt_leaning:52:public (tray, bolt:leaning) Fmax 153.2 N at step 225/281 stage g0/place/lower ok True stop -; trace 222:132(g0/place/lower) 223:133(g0/place/lower) 224:135(g0/place/lower) 225:153(g0/place/lower)
- tray_b30_leaning_size:42:eval (tray, bolt:leaning) Fmax 150.3 N at step 179/470 stage g0/place/lower ok False stop -; trace 176:129(g0/place/lower) 177:140(g0/place/lower) 178:147(g0/place/lower) 179:150(g0/place/lower)

over-150 N rows by stage at the peak: place/lower 21, ? 7, pick/descend 1, place/descend 1
over-150 N rows by goal type: fixture 1/22, pair 1/41, stand 10/83, tray 13/49, tray2 5/7
