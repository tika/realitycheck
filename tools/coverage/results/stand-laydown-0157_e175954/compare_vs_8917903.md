# Coverage: 8917903 vs e175954 (30 common starts)

| cell | start pose | wording | prof | 8917903 ok/n | mean | e175954 ok/n | mean | d mean | 8917903 failures | e175954 failures |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| stand_16_leaning_rule_smaller | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_16_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s24: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s25: part not found (goal 0: wrist search found nothing, skipping) | s24: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s25: part not found (goal 0: wrist search found nothing, skipping) |
| stand_16_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s26: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s26: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_16_standing_pos_tray | bolt:standing | pos | eval | 2/3 | 66.2 | 2/3 | 66.2 | +0.0 | s44: wrong part (decoy decoy in tray) | s44: wrong part (decoy decoy in tray) |
| stand_24_leaning_pos_robot | bolt:leaning | pos | eval | 0/3 | 0.0 | 1/3 | 28.7 | +28.7 | s32: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s33: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s33: wrong part (decoy decoy in tray); s34: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_24_leaning_rule_larger | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s38: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s39: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held); s40: error (policy raised and held: step 143: ValueError: no safe head-down turn a) | s38: plan declined (goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat); s39: grasp missed (no contact at all (Fmax 0.0 N): planned, never touched the part, held); s40: error (policy raised and held: step 143: ValueError: no safe head-down turn a) |
| stand_24_leaning_rule_shorter | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s15: wrong part (decoy decoy in tray); s16: wrong part (decoy decoy in tray) | s14: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s15: wrong part (decoy decoy in tray); s16: wrong part (decoy decoy in tray) |
| stand_24_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s0: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s1: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s0: plan declined (goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat); s1: plan declined (goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat) |
| stand_24_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s2: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s2: plan declined (goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat) |
| stand_30_leaning_pos_tray | bolt:leaning | pos | eval | 0/3 | 0.0 | 2/3 | 55.9 | +55.9 | s40: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s41: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s42: pose misread (policy saw lying, engine start pose leaning) | s42: pose misread (policy saw lying, engine start pose leaning) |
| stand_30_leaning_rule_longer | bolt:leaning | rule | eval | 0/3 | 0.0 | 0/3 | 0.0 | +0.0 | s28: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s29: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef); s30: part not found (goal 0: wrist search found nothing, skipping) | s28: plan declined (goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat); s29: plan declined (goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat); s30: part not found (goal 0: wrist search found nothing, skipping) |
| stand_30_leaning_size | bolt:leaning | size | eval | 0/2 | 0.0 | 0/2 | 0.0 | +0.0 | s6: pose misread (policy saw lying, engine start pose leaning); s7: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s6: pose misread (policy saw lying, engine start pose leaning); s7: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) |
| stand_30_leaning_size | bolt:leaning | size | public | 0/1 | 0.0 | 0/1 | 0.0 | +0.0 | s8: plan declined (goal 0: plan declined (a leaning bolt needs a lay-flat and re-pick bef) | s8: plan declined (goal 0: stand lay-down: plan declined (a leaning bolt needs a lay-flat) |

## Totals by goal type

| goal type | n | 8917903 ok | 8917903 mean | e175954 ok | e175954 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| stand | 30 | 2 | 6.6 | 5 | 15.1 | +8.5 |

## Totals by goal type x start pose

| goal type x start pose | n | 8917903 ok | 8917903 mean | e175954 ok | e175954 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| stand / bolt:leaning | 27 | 0 | 0.0 | 3 | 9.4 | +9.4 |
| stand / bolt:standing | 3 | 2 | 66.2 | 2 | 66.2 | +0.0 |

## Totals by wording kind

| wording kind | n | 8917903 ok | 8917903 mean | e175954 ok | e175954 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| pos | 9 | 2 | 22.1 | 5 | 50.3 | +28.2 |
| rule | 12 | 0 | 0.0 | 0 | 0.0 | +0.0 |
| size | 9 | 0 | 0.0 | 0 | 0.0 | +0.0 |

## Totals by profile

| profile | n | 8917903 ok | 8917903 mean | e175954 ok | e175954 mean | d mean |
| --- | --- | --- | --- | --- | --- | --- |
| eval | 27 | 2 | 7.4 | 5 | 16.8 | +9.4 |
| public | 3 | 0 | 0.0 | 0 | 0.0 | +0.0 |

all: 8917903 2/30 mean 6.6, >150 N 2; e175954 5/30 mean 15.1, >150 N 11
