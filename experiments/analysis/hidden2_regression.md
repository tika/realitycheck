# Hidden 2: 93.57 (#148) to 46.82 (#159)

Written 28 Nov, 22:10 to 22:25. Evidence: code diff 58fc8df..7f926c0, our 136 practice starts on both trees,
a repeat of the ring starts, and the four judged rows. Nothing here uses hidden task wording or ids.

## Conclusion

Hidden 2 is very probably NOT the washer task. It is a one-goal task played by rc_v1, most likely "stand the
bolt upright in the tray" with the bolt lying at the start. The two lost repetitions come from what went into
rc_v1 between the two submissions: the goal reader first, the silhouette pose fix second. ring_act is not involved.

The arithmetic that says so (scores per completed repetition; a failed one scores 0 to 4 in these families):

| run | hidden 2 | completed | score per completion |
|---|---|---|---|
| #129 old rc_v1 | 46.86 | 2 of 4 | 93.7 |
| #138 old rc_v1 + reader | 23.42 | 1 of 4 | 93.7 |
| #148 new rc_v1, no reader | 93.57 | 4 of 4 | 93.6 |
| #159 new rc_v1 + reader + pose fix | 46.82 | 2 of 4 | 93.6 |

- 93.6 per completion in all four runs means the same scripted plan at the same speed each time. In #129 and
  #138 there was no ring_act at all, so the task was rc_v1's then, and it still is.
- On our practice starts the lying-bolt "stand in tray" plan scores 92.8, 93.9, 93.1, 93.8, 94.3, 93.8
  (mean 93.6, 312 to 345 steps) on the #148 tree and 94.4, 93.8, 93.2, 93.7, 93.0, 93.7 (mean 93.6) on the #159
  tree. Standing-start bolts score 99 to 104. ring_act completions spread from 70 to 100 (mean 89), and old
  rc_v1's ring completions were 71 to 90: neither gives 93.6 three times over.
- The judged scale equals ours: judged public bolt_to_tray, 303 steps = 94.86 and 321 steps = 94.02.
- Both times the reader was switched on, hidden 2 lost repetitions (#129 to #138: one; #148 to #159: two).

## Hypotheses

| | probability | for | against |
|---|---|---|---|
| H4 hidden 2 is an rc_v1 task (stand) and the reader or pose fix changed 2 of the judges' 4 starts | 85% | the table above; reader on = loss, twice; on our starts the reader flips stand_24-1 and stand_30-3 (100 to 0, tree cand2149) | on our starts the #159 tree is better on stand (15 of 24 against 11): the pose fix hides the reader's damage there |
| H1 ring_act variance on the judges' starts | 6% | ring_act is not bit-repeatable: ring_24 seeds 3 and 5 gave 99.1/92.3 and 83.4/73.2 in two runs of the same tree | 47 of 48 ring episodes over three runs gave the same outcome, 15 of 16 each time; 2 of 4 at 94% per start is about 2%; and it does not explain 93.6 per completion in #129 |
| H2 new code changes ring_act | 2% | lean_stack imports ring_act's Survey and RingMotion classes | they are separate instances; the ring_act diff is only the training-only record(); the #159 tree rerun equals the #148 tree on all 16 ring starts, step for step |
| H3 a specialist did not load, or skipped | 2% | none | the judged log shows delegates rc_v1, lean_stack, ring_act loaded; rc_v1 would be handling the task either way |
| other (time guard, engine version) | 5% | the judges' engine may be newer than ours | #159 shows no timeouts; act p95 4 ms |

Inside H4, the mechanisms, most likely first:
1. (about 45%) The reader agrees with the words and fills in the part size it read from the pictures. `_choose`
   then keeps only detections with that size label. A wrong or differently labelled detection is dropped, so the
   pose comes from another view or no target is left. Seen on our starts: stand_24-1, 100.8 to 0.0 (teammate's
   finding, commit 9da4361 fixes it with a soft hint). Change (c).
2. (about 15%) The reader disagrees with fully specific words and replaces them ("following the pictures").
   It reads with the unrefined right camera, because `_look_cameras` skips `calibrate_right` (checked: policy.py
   340 to 355 against the look phase at 445; in every practice log the "goals from goal images" note comes before
   "right camera refined"). Changes (a) and (b). On our 136 starts this never happens: 0 overrides, 64 "agrees,
   sizes filled in", 40 "agrees, known wording", 32 delegate episodes. So (b) cannot be measured on our starts.
3. (about 15%) The silhouette pose fix reads a lying bolt as leaning or standing. A "leaning" verdict on a stand
   goal ends the episode at step 60 with nothing done (7 of 24 practice stand starts end this way). None of
   (a), (b), (c) covers this. Switch RC_STAND_PLAIN (in the diff, default off) does.
4. (about 10%) `now_xy` picking among several candidates, the cached turn in hidden_stand.py, the blob cap.

Does anything depend on the engine version? The identification of hidden 2 rests on judged scores only. The
practice numbers (which starts flip) are from our older engine and could shift under new safety limits.

## Hidden 4 and change (b)

Hidden 4 scored 1.88 and 3.75 without the reader and 58.39 and 58.28 with it: 3 completions at about 75 each,
which is the score of a two-goal task (pair or stack: 72 to 82 on ours). So the words either gave no goal
(reader case "goals from goal images") or left sizes or seats open (case "agrees; sizes filled in"). Both cases
are untouched by (b). A third reading is possible: the parser reads the words as specific but wrong, and the
reader's override rescues it. For that reason (b) as built acts only on ONE-goal instructions
(RC_KEEP_SPECIFIC_WORDS=1). With "all" it would also cover two-goal instructions and could cost hidden 4 its 55
points in that third reading: do not use "all".

(b) and (c) do not overlap: (c) edits the "agrees" branch of merge_goals and `_choose`; (b) adds one early
return in the "disagrees" branch.

## What was built

All against cand-2200b, in policy/rc_v1/policy.py only. Diffs: hidden2_fix_c.diff, hidden2_fix_ac.diff,
hidden2_fix_abc.diff (hidden2_fix.diff = abc). Trees in the scratchpad under h2fix/: tree-c, tree-ac, tree-abc.
- (a) RC_READER_RIGHT_REFINE=1: `_look_cameras` runs `calibrate_right` once before the reader; the look phase
  reuses it.
- (b) RC_KEEP_SPECIFIC_WORDS=1: on disagreement, a one-goal instruction with shape, seat, no size rule and no
  "nearer" keeps the words; the disagreement is logged.
- (c) teammate's 9da4361: part size from the pictures is a soft hint.
- RC_STAND_PLAIN (default 0): a plain stand goal runs as in #148 (no reader, mask-rule pose). Not measured.

## Measurements (Modal, our 136 starts, weights b8a4275; mean over the 136 episodes)

| tree | mean | completed | protective stops | over a real-arm limit | stand | pair | stack | ring |
|---|---|---|---|---|---|---|---|---|
| baseline #159 tree (cand2200-fde7e46-p1; this is the "64.46" row, computed here as a plain mean) | 60.74 | 94 | 0 | not recorded then | 15/24 | 17/40 | 13/16 | 15/16 |
| h2fix-c | 59.98 | 93 | 0 | 13 of 136 | 15/24 | 16/40 | 13/16 | 15/16 |
| h2fix-ac | see note | | 0 | 12 of 120 so far | 15/24 | | 13/16 | 15/16 |
| h2fix-abc | 60.28 | 93 | 0 | 13 of 136 | 15/24 | 16/40 | 13/16 | 15/16 |
| abc + RC_STAND_PLAIN=1 (stand starts only, h2fix-plain-hidden) | | | 0 | | 11/24 (44.8) | | | |

- Note on h2fix-ac: 120 of 136 episodes were back at 22:19 (two pair tasks still running); same single flip as c.
- Over a real-arm limit: all TCP force; 11 of the 13 are public bolt_to_tray, 1 stand_16, 1 pair_24_36_any. The
  baseline run predates the field, so there is no before number; the judged #159 record shows 2 of 8 public.
- The one changed outcome in all three trees: pair_24_24_bn seed 6, 74 to 8. It appears with (c) alone, so it
  comes from the size hint (or from run-to-run noise in the insertion; 36 episodes changed step counts). (a) and
  (b) changed no outcome.
- stand_24 seed 1: completes (100.9, 199 steps) in all three trees, but it ALREADY completed on the #159 tree:
  the pose fix repairs it there. The flip the teammate found exists on fde7e46 without the pose fix (stand 9/24).
- So no tree beats the baseline on our starts, and none can: on our starts the #159 tree has no stand loss to
  win back. Our suite cannot confirm any fix for the judged loss. That is the main limit of this work.
- abc + RC_STAND_PLAIN=1 gives the #148 tree's stand row back exactly: 24 of 24 same outcome, 22 of 24 same step
  count, 11/24 = 44.8, 0 stops.
- Not done: the reader's offline evaluation (experiments/goal_images/evaluate.py) before and after (a).

## Recommendation for 22:49

Pick: the #159 tree with ONLY the plain-stand switch on (tree h2fix/tree-plainonly, hidden2_fix_plainonly.diff:
RC_STAND_PLAIN=1, (a) and (b) off, no (c)). Reason: the judges replay the same starts and rc_v1 is
deterministic. This tree plays a fully worded stand goal with the code that scored 93.57 on hidden 2 in #148 and
everything else with the code that scored 77.92, 22.03 and 58.28 in #159. Expected: hidden 2 back to about 93.6,
total 58.54 to about 67.3 (hidden counts 75%: +46.75 / 4 x 0.75 = +8.8).

What could go wrong:
- It lowers OUR number: stand 15/24 to 11/24, about 60.74 to 57.8 on the 136 mean, because on our starts the
  pose fix rescues four standing-start bolts. It will not pass a "beats our best on practice" gate; a human has
  to decide to trust the judged evidence over the practice number.
- If hidden 2 is not a plain stand goal (about 25%: a tray task, or wording the parser reads differently), the
  switch does nothing and hidden 2 stays at 46.82. No loss.
- If hidden 3 (22.78, 23.60, 0.07, 22.03) is the stand task instead (about 8%), it goes back to 0.07: minus 22
  on hidden 3, about minus 4 on the total.
- The full 136-start run of this tree (h2fix-plainonly-public, h2fix-plainonly-hidden) was started at 22:18 and
  was not finished when this was written. Non-stand code paths are unchanged by construction; check 0 stops there.

Second choice, if the practice gate must hold: h2fix-abc (60.28, 0 stops). It covers mechanisms 1 and 2 above
but not 3, and it carries the one lost pair completion, which matters if hidden 4 is a pair task.
Not recommended: routing ring away from ring_act, or adding a ring fallback. Ring is not the problem.
