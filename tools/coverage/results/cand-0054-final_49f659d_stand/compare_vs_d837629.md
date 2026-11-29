# Coverage: d837629 vs 49f659d (54 common starts)

| cell | start pose | wording | prof | d837629 ok/n | mean | 49f659d ok/n | mean | d mean | d837629 failures | 49f659d failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stand_16_leaning_rule_smaller | bolt:leaning | rule | eval | 0/3 | 0.0 | 2/3 | 55.7 | +55.7 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s42: plan declined (goal 0: lay-flat (stand family): plan declined (a leaning bolt needs a) |
| stand_16_lying_rule_shorter | bolt:lying | rule | eval | 3/3 | 93.4 | 3/3 | 93.9 | +0.5 | - | - |
| stand_16_lying_rule_smaller | bolt:lying | rule | eval | 2/3 | 60.8 | 1/3 | 31.5 | -29.4 | s12: grasp missed (part barely moved (doneness 0.07, d 321.1 mm, Fmax 29.3 N): planned, p) | s11: grasp missed (part barely moved (doneness 0.0, d 627.5 mm, Fmax 62.3 N): planned, pi); s12: grasp missed (part barely moved (doneness 0.0, d 353.8 mm, Fmax 28.0 N): planned, pi) |
| stand_16_standing_pos_robot | bolt:standing | pos | eval | 2/3 | 65.4 | 3/3 | 99.6 | +34.1 | s2: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | - |
| stand_16_standing_pos_tray | bolt:standing | pos | eval | 3/3 | 99.0 | 2/3 | 66.2 | -32.8 | - | s44: wrong part (decoy decoy in tray) |
| stand_16_standing_rule_smaller | bolt:standing | rule | eval | 2/3 | 66.5 | 3/3 | 100.8 | +34.3 | s48: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | - |
| stand_24_leaning_pos_robot | bolt:leaning | pos | eval | 0/3 | 0.0 | 1/3 | 27.7 | +27.7 | s32: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s33: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s33: wrong part (decoy decoy in tray); s34: plan declined (goal 0: lay-flat (stand family): plan declined (a leaning bolt needs a) |
| stand_24_leaning_rule_larger | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s38: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s39: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s38: plan declined (goal 0: lay-flat (stand family): plan declined (a leaning bolt needs a); s39: part not found (goal 0: part not found from the look pose; wrist search over ['far', '); s40: error (policy raised and held: step 143: ValueError: no safe head-down turn a) |
| stand_24_leaning_rule_shorter | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s15: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s16: wrong part (decoy decoy in tray) | s14: plan declined (goal 0: lay-flat (stand family): plan declined (a leaning bolt needs a); s15: wrong part (decoy decoy in tray); s16: wrong part (decoy decoy in tray) |
| stand_24_lying_pos | bolt:lying | pos | eval | 3/3 | 94.2 | 2/3 | 62.6 | -31.6 | - | s75: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_24_standing_rule_larger | bolt:standing | rule | eval | 2/3 | 67.8 | 2/3 | 61.4 | -6.3 | s62: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s62: grasp missed (no contact at all (Fmax 0.2 N): planned, never touched the part, held) |
| stand_24_standing_rule_shorter | bolt:standing | rule | eval | 3/3 | 101.7 | 2/3 | 67.5 | -34.2 | - | s18: plan declined (goal 0: plan declined (bolt insertion needs calibrated head_xyz and ti) |
| stand_30_leaning_pos_tray | bolt:leaning | pos | eval | 0/3 | 0.0 | 1/3 | 28.7 | +28.7 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s41: plan declined (goal 0: lay-flat (stand family): plan declined (a leaning bolt needs a); s42: pose misread (policy saw lying, engine start pose leaning) |
| stand_30_leaning_rule_longer | bolt:leaning | rule | eval | 0/3 | 0.0 | 1/3 | 28.2 | +28.2 | s28: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray); s29: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s30: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s28: plan declined (goal 0: lay-flat (stand family): plan declined (a leaning bolt needs a); s30: part not found (goal 0: wrist search found nothing, skipping) |
| stand_30_lying_pos_robot | bolt:lying | pos | eval | 2/3 | 62.2 | 2/3 | 62.2 | -0.0 | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping) | s0: plan declined (goal 0: look failed (fixture=False, target=True), skipping) |
| stand_30_lying_rule_larger | bolt:lying | rule | eval | 1/3 | 33.4 | 2/3 | 61.7 | +28.4 | s72: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray); s74: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | s74: dropped / not delivered (d 210.6 mm, pose_ok False, released True, at_rest True, doneness 0.449) |
| stand_30_lying_rule_longer | bolt:lying | rule | eval | 2/3 | 62.1 | 3/3 | 93.6 | +31.5 | s20: parse wrong (goal images overrode a stand goal, pose 'standing' dropped (plain tray) | - |
| stand_30_standing_rule_longer | bolt:standing | rule | eval | 2/3 | 68.2 | 1/3 | 33.8 | -34.4 | s28: grasp missed (part barely moved (doneness 0.0, d 433.4 mm, Fmax 69.2 N): planned, pi) | s26: pose misread (policy saw lying, engine start pose standing); s28: grasp missed (part barely moved (doneness 0.0, d 424.1 mm, Fmax 68.7 N): planned, pi) |

## Totals by goal type

| goal type | n | d837629 ok | d837629 mean | 49f659d ok | 49f659d mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| stand | 54 | 27 | 48.6 | 31 | 54.2 | +5.6 |

## Totals by goal type x start pose

| goal type x start pose | n | d837629 ok | d837629 mean | 49f659d ok | 49f659d mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| stand / bolt:leaning | 18 | 0 | 0.0 | 5 | 23.4 | +23.4 |
| stand / bolt:lying | 18 | 13 | 67.7 | 13 | 67.6 | -0.1 |
| stand / bolt:standing | 18 | 14 | 78.1 | 13 | 71.5 | -6.6 |

## Totals by wording kind

| wording kind | n | d837629 ok | d837629 mean | 49f659d ok | 49f659d mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| pos | 18 | 10 | 53.5 | 11 | 57.8 | +4.3 |
| rule | 36 | 17 | 46.2 | 20 | 52.3 | +6.2 |

## Totals by profile

| profile | n | d837629 ok | d837629 mean | 49f659d ok | 49f659d mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| eval | 54 | 27 | 48.6 | 31 | 54.2 | +5.6 |

all: d837629 27/54 mean 48.6, >150 N 7; 49f659d 31/54 mean 54.2, >150 N 13
