# Pose fix: bolt pose, head and tip from the silhouette fit (P1), and seated parts left out of picks (P3)

Written 28 Nov 2026, against the router tree `cand-2149` (entry `policy.router:RouterPolicy`).
All simulation ran on Modal (`experiments/gallery/modal_runs.py`); nothing was simulated on the Mac.

## Result in one table

Cells are wins/episodes (mean score). Hidden tasks: seeds 0 to 7. Public tasks: seeds 900 to 919.

| task | baseline in the brief | baseline (cand-2149, measured) | pose fix only | DELIVERED: pose fix + seated | rejected variant |
|---|---|---|---|---|---|
| stand_16 | 3/8 | 3/8 (36.6) | 5/8 (61.2) | 5/8 (61.2) | 5/8 (61.2) |
| stand_24 | 3/8 | 2/8 (23.5) | 5/8 (61.4) | 5/8 (61.4) | 5/8 (61.4) |
| stand_30 | 5/8 | 4/8 (48.0) | 5/8 (61.7) | 5/8 (61.7) | 5/8 (61.7) |
| pair_16_24_nb | 2/8 | 2/8 (25.5) | 4/8 (42.9) | 4/8 (42.9) | 4/8 (42.9) |
| pair_16_30_any | 2/8 | 2/8 (24.8) | 2/8 (25.0) | 2/8 (25.0) | 2/8 (24.5) |
| pair_24_24_bn | 3/8 | 2/8 (21.5) | 6/8 (57.3) | 6/8 (57.3) | 6/8 (57.0) |
| pair_24_36_any | 2/8 | 2/8 (26.2) | 4/8 (41.6) | 6/8 (58.7) | 6/8 (58.7) |
| pair_30_36_nb | 4/8 | 2/8 (25.9) | 8/8 (74.4) | 8/8 (74.4) | 8/8 (74.2) |
| bolt_to_tray | 19/20 (92.3) | 19/20 (92.3) | 20/20 (96.4) | 20/20 (96.4) | 20/20 (96.4) |
| bolt_and_nut_to_fixture | 15/20 (59.7) | 15/20 (59.7) | 15/20 (60.1) | 15/20 (60.1) | 14/20 (56.7) |
| ring_24 | (ring 15/16) | 8/8 (87.8) | 8/8 (87.8) | 8/8 (87.8) | 8/8 (85.7) |

Protective stops: baseline (cand-2149, measured): 0 in 136 episodes; pose fix only: 0 in 112 episodes; DELIVERED: pose fix + seated: 0 in 112 episodes; rejected variant: 0 in 112 episodes.

Wins over the eleven tasks: baseline (cand-2149, measured): 61/112; pose fix only: 82/112; DELIVERED: pose fix + seated: 84/112; rejected variant: 83/112.

Columns:
- "baseline in the brief" is the number given with the task. "baseline (cand-2149, measured)" is the run
  `runs/cand2149-58fc8df-goal-hidden` and `-public` of the unpatched tree on the same seeds. They differ by
  one or two episodes on four tasks, so read a difference of one episode as noise.
- "pose fix only" is `pose_fix.diff` alone: runs `p1pose-a-hidden`, `p1pose-a-public`.
- "DELIVERED" is the patched tree, both diffs: runs `p1pose-b-hidden1`, `p1pose-b-public1` (pair_24_24_bn,
  pair_24_36_any, fixture) and `p1pose-d-hidden`, `p1pose-d-public` (the rest).
- "rejected variant" is the delivered tree plus `rejected_classical_wrist.diff` (see "Tried and rejected"):
  runs `p1pose-c-hidden`, `p1pose-c-public`. It lost one fixture episode and is NOT in the delivered tree.

ring_24 is routed to `ring_act` and never enters the patched code. Its mean is 87.8 in the baseline, in the
pose-fix-only run and in the delivered tree's run (every episode identical).
One run of the rejected variant gave 85.7 (seeds 3 and 5 differ by a few steps); a second run of that same
tree gave 87.8, as did a second run of the unpatched tree (`p1pose-c-ring2`, `p1pose-base-ring2`): run-to-run
variation of the learned ring policy.

stack_24 and stack_30 (another agent's task, 0/16 before) were run once with the delivered tree only to check
protective stops: 3/16 wins, mean 17.9 (unpatched: 0/16, mean 5.5), 0 protective stops (`p1pose-d-stack`).
Where the bolt is labelled standing (6 of 16 episodes), `hidden_stack.plan_bolt_through_washer` declines it
("standing insertion requires tipping and reacquiring the bolt"). That file was not edited (other agent's lane):
it needs a standing path to use the corrected pose.

## Diagnosis: confirmed, with four corrections

Confirmed in the code:
- `policy/rc_v1/perception.py` `orient` (lines 259 to 278 of the unpatched file): a network bolt's head and tip
  pixels are the 88 percent and 1 percent points of the mask along its long axis, and only when the mask
  widths at the two ends differ by more than 1 px. Otherwise `head_px` stays `None`.
- `policy/rc_v1/policy.py` `bolt_posed` sends those two pixels to `bolt_strategies.classify_bolt_pose`. With
  `head_px` `None`, or when the classifier raises, the three goal branches fall back to "lying".
- A bolt found by the classical detector already kept its fitted pose (`CLASSICAL_POSE`). Only network bolts
  went through the mask rule.

Corrections:
1. The tree already carries `fallback_detect.py` in its v3 form (byte-identical to
   `experiments/fallback_detect/fallback_detect.py`). Nothing had to be ported.
2. The damage comes mostly from the WRIST view, not the right view. `_choose` takes wrist detections first,
   and the mask rule on the oblique home wrist view is what mislabels standing and leaning bolts. In the
   patched runs almost every pose came from the wrist-view fit (41 of 43 pose notes in `p1pose-d-hidden`).
   On the right view alone the mask rule is already decent (offline pre-check below: 187 of 197, the fit 194).
3. Leaning bolts in the stand tasks cannot be won by perception. They are now labelled "leaning" correctly,
   and `hidden_stand.plan_stand_in_tray` then declines them on purpose ("a leaning bolt needs a lay-flat and
   re-pick"). That is 8 of the 9 stand episodes that still fail. Before the fix the same episodes failed as a
   "lying" plan; now they are skipped without motion. The score is 0 either way.
4. `lean_accepted` and `reconstruct` were not changed. They now only run when no confident fit matches the
   bolt: in `p1pose-d-hidden` that happened 0 times (note "no confident silhouette fit"); a bolt supplied by the classical detector keeps its own right-view fit and gets no note.

## What changed

`pose_fix.diff` (P1), files `policy/rc_v1/perception.py` and `policy/rc_v1/policy.py`:
1. `Perception.silhouette_fits`: runs `fallback_detect.find_parts` on the wrist and right views and keeps bolts
   that are whole (not cut by the image border) with confidence at least 0.30.
2. `Perception.silhouette_pose`: for one bolt estimate, finds the fit of the same physical bolt (the fitted
   model's middle, projected into the estimate's own camera, must fall within 4 px of the estimate's mask, or
   12 px when the fit comes from the other camera). It prefers the wrist fit when its confidence is at least
   0.60, else the right fit. A confident standing or leaning fit in either view is never replaced by a lying
   one. The estimate keeps the network's part id and, for lying bolts, its position. Pose, head and tip
   pixels, 3D head and tip, axis direction and (for standing and leaning) position come from the fit. When the
   fit measured another size, only its pose label and pixels are used and the 3D points are rebuilt with the
   network size's drawing.
3. `NataliePolicyV1._silhouette_posed` is called once per look, right after the target is chosen (also after a
   wrist re-look). `bolt_posed` returns such a bolt unchanged, and `_side_pose` uses its pose, so a standing or
   leaning bolt no longer gets the overhead wrist re-look.
4. Every use is in the notes: `goal 0: bolt pose from silhouette fit: standing (wrist view, conf 0.91)`. When
   no fit matches: `no confident silhouette fit for <part>; pose from the mask rule`, and the old path runs.
   `RC_SILHOUETTE_POSE=0` turns the change off.

`pose_fix_seated.diff` (P3), same two files, applied after P1:
- `Perception.seated_on` and `NataliePolicyV1._without_seated`: a network detection is left out of the
  candidates for a pick when at least half of its pixels lie inside the cyan block's outline (the classical
  detector's own rule) and its middle, cast onto the block's top, is within 25 mm of a bore or hex pocket.
  Note: `<part> seen by <camera> is already seated on <seat>: not a pick candidate`. `RC_SEATED_EXCLUDE=0`
  turns it off.
- It fired in 2 episodes, pair_24_36_any seeds 1 and 4 (the seated M24 bolt head was
  read as nut_m36). Both failed with the pose fix alone and succeed with it.

## Tried and rejected

`rejected_classical_wrist.diff` (applies on top of both diffs): a bolt that the classical detector itself
supplied (always from the right view) also moves to the wrist view's fit when that one is confident. The brief
asked for the wrist view to be preferred for every bolt, so it was built and run on all eleven tasks. It won
nothing and lost bolt_and_nut_to_fixture seed 911: the wrist fit (confidence 0.61, just over the 0.60 bar)
called the M16 leaning, which skipped the overhead wrist re-look that wins this episode in the other three
runs. In the delivered tree a classical-supplied bolt keeps its own right-view fit, as before.

Not touched: `hidden_stack.py`, `insert_plan.py`, `bolt_strategies.py`, `fallback_detect.py`, the ring
delegate, the router.

## Episodes

| episode | baseline | pose fix only | delivered tree |
|---|---|---|---|
| stand_16-0 | no 0.0 | no 0.0 | no 0.0 |
| stand_16-1 | no 3.9 | OK 100.3 | OK 100.3 |
| stand_16-2 | OK 92.8 | OK 94.4 | OK 94.4 |
| stand_16-3 | no 0.0 | OK 98.8 | OK 98.8 |
| stand_16-4 | OK 93.9 | OK 93.8 | OK 93.8 |
| stand_16-5 | no 0.0 | no 0.0 | no 0.0 |
| stand_16-6 | OK 102.2 | OK 102.2 | OK 102.2 |
| stand_16-7 | no 0.0 | no 0.0 | no 0.0 |
| stand_24-0 | no 0.0 | no 0.0 | no 0.0 |
| stand_24-1 | no 0.0 | OK 100.9 | OK 100.9 |
| stand_24-2 | OK 93.1 | OK 93.2 | OK 93.2 |
| stand_24-3 | no 0.0 | OK 100.6 | OK 100.6 |
| stand_24-4 | OK 93.8 | OK 93.7 | OK 93.7 |
| stand_24-5 | no 0.0 | no 0.0 | no 0.0 |
| stand_24-6 | no 0.9 | OK 102.9 | OK 102.9 |
| stand_24-7 | no 0.0 | no 0.0 | no 0.0 |
| stand_30-0 | no 0.0 | no 0.0 | no 0.0 |
| stand_30-1 | OK 92.2 | OK 101.6 | OK 101.6 |
| stand_30-2 | OK 94.3 | OK 93.0 | OK 93.0 |
| stand_30-3 | no 0.0 | OK 101.5 | OK 101.5 |
| stand_30-4 | OK 93.8 | OK 93.7 | OK 93.7 |
| stand_30-5 | no 0.0 | no 0.0 | no 0.0 |
| stand_30-6 | OK 104.0 | OK 103.8 | OK 103.8 |
| stand_30-7 | no 0.0 | no 0.0 | no 0.0 |
| pair_16_24_nb-0 | no 7.5 | OK 75.0 | OK 75.0 |
| pair_16_24_nb-1 | no 7.5 | no 7.5 | no 7.5 |
| pair_16_24_nb-2 | OK 77.9 | OK 77.9 | OK 77.9 |
| pair_16_24_nb-3 | no 7.5 | no 7.5 | no 7.5 |
| pair_16_24_nb-4 | OK 81.3 | OK 82.6 | OK 82.6 |
| pair_16_24_nb-5 | no 7.5 | OK 76.0 | OK 76.0 |
| pair_16_24_nb-6 | no 7.5 | no 7.5 | no 7.5 |
| pair_16_24_nb-7 | no 7.5 | no 9.2 | no 9.2 |
| pair_16_30_any-0 | no 2.1 | no 8.2 | no 8.2 |
| pair_16_30_any-1 | no 9.5 | no 7.5 | no 7.5 |
| pair_16_30_any-2 | OK 75.1 | OK 77.8 | OK 77.8 |
| pair_16_30_any-3 | no 7.5 | no 7.5 | no 7.5 |
| pair_16_30_any-4 | OK 81.8 | OK 76.6 | OK 76.6 |
| pair_16_30_any-5 | no 7.5 | no 7.5 | no 7.5 |
| pair_16_30_any-6 | no 7.5 | no 7.5 | no 7.5 |
| pair_16_30_any-7 | no 7.5 | no 7.5 | no 7.5 |
| pair_24_24_bn-0 | no 2.1 | OK 74.6 | OK 74.6 |
| pair_24_24_bn-1 | no 4.1 | OK 75.8 | OK 75.8 |
| pair_24_24_bn-2 | OK 75.2 | OK 76.7 | OK 76.7 |
| pair_24_24_bn-3 | no 4.0 | OK 74.4 | OK 74.4 |
| pair_24_24_bn-4 | OK 76.8 | OK 75.9 | OK 75.9 |
| pair_24_24_bn-5 | no 3.8 | no 3.7 | no 3.7 |
| pair_24_24_bn-6 | no 3.9 | OK 74.2 | OK 74.2 |
| pair_24_24_bn-7 | no 2.1 | no 3.3 | no 3.3 |
| pair_24_36_any-0 | no 7.5 | OK 74.6 | OK 74.6 |
| pair_24_36_any-1 | no 9.4 | no 7.5 | OK 76.1 |
| pair_24_36_any-2 | OK 80.6 | OK 76.8 | OK 76.8 |
| pair_24_36_any-3 | no 9.4 | OK 74.4 | OK 74.4 |
| pair_24_36_any-4 | OK 76.9 | no 7.5 | OK 76.0 |
| pair_24_36_any-5 | no 9.1 | no 9.0 | no 9.0 |
| pair_24_36_any-6 | no 9.3 | OK 74.2 | OK 74.2 |
| pair_24_36_any-7 | no 7.5 | no 8.6 | no 8.6 |
| pair_30_36_nb-0 | no 8.2 | OK 76.9 | OK 76.9 |
| pair_30_36_nb-1 | no 9.3 | OK 71.9 | OK 71.9 |
| pair_30_36_nb-2 | OK 73.5 | OK 81.4 | OK 81.4 |
| pair_30_36_nb-3 | no 9.4 | OK 71.6 | OK 71.6 |
| pair_30_36_nb-4 | OK 80.3 | OK 73.7 | OK 73.7 |
| pair_30_36_nb-5 | no 9.0 | OK 73.7 | OK 73.7 |
| pair_30_36_nb-6 | no 9.1 | OK 72.8 | OK 72.8 |
| pair_30_36_nb-7 | no 8.5 | OK 73.3 | OK 73.3 |

## Stand and pair episodes that still fail (delivered tree), cause from notes and video

- stand_16-0, stand_16-7, stand_24-0, stand_24-5, stand_24-7, stand_30-0, stand_30-5, stand_30-7 (8): bolt leans on the block and is labelled leaning; `plan_stand_in_tray` declines a leaning bolt on purpose, no motion (start frame of stand_24-0 checked: bolt leaning on the block).
- pair_16_24_nb-1, pair_16_24_nb-3, pair_16_24_nb-6, pair_16_30_any-1, pair_16_30_any-3, pair_16_30_any-6 (6): standing M16, labelled standing; `insert_plan` declines ("standing insertion requires tipping and reacquiring the bolt"); the nut is seated (7.5 points).
- pair_16_24_nb-7, pair_16_30_any-0, pair_16_30_any-7, pair_24_24_bn-5, pair_24_24_bn-7, pair_24_36_any-5, pair_24_36_any-7 (7): leaning bolt, labelled leaning, the leaning insertion plan runs and the bolt does not end in the bore. Videos: pair_16_30_any-0 left standing on top of the block beside its bore; pair_24_24_bn-5 and pair_24_36_any-5 left lying on top of the block; pair_24_24_bn-7 and pair_24_36_any-7 end leaning against the side of the block; the nut is seated.
- pair_16_30_any-5, stand_16-5 (2): labelled lying and the lying plan fails. Video of stand_16-5 and pair_16_30_any-5 (same start): the M16 leans on the block's corner, the network misses it, the right-view fit supplies it as "lying", the pick closes beside the block on nothing.

## Offline pre-check (cheap, before Modal)

`precheck.py` (next to this file; arguments: the tree, an output json), on the 160 recorded scenes of
`experiments/strategies/tune/data` (290 true bolts), RIGHT view only, right camera calibrated with the
simulator's fixture pose. The wrist view was not checked offline: its camera pose needs the kinematics model
(mujoco), which was not run on this Mac. For bolts the network detected (any bolt class, mask within 8 px of
the true middle):

| true pose | bolts | detected by the network | right label, mask rule | right label, with the fit |
|---|---|---|---|---|
| lying | 194 | 133 | 129 | 131 |
| leaning | 51 | 19 | 15 | 18 |
| standing | 45 | 45 | 43 | 45 |

Total 187 to 194 of 197. A fit was used for 195 of the 197.

## How to apply

    cd <tree with policy/>      # cand-2149
    patch -p1 < experiments/pose_fix/pose_fix.diff
    patch -p1 < experiments/pose_fix/pose_fix_seated.diff     # optional, needs the first

Both were dry-applied to a fresh copy of cand-2149 and give exactly the patched tree at
`/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad/p1-pose/tree/`
(scratch: copy it somewhere durable to keep it). No commit was made.

## Doubts

- The wrist-view fit carries the result and has no offline accuracy number of its own here. The evidence is
  the Modal episodes: every stand and pair episode's label is consistent with what the plan then did.
- Thresholds (0.30, 0.60, 4 px, 12 px, 25 mm) were chosen by reasoning, not tuned.
- Never exercised in any run: the path for a fit that measured another size, and the rule that keeps a
  confident standing or leaning fit over a lying one from the other view.
- P3 fired in only 2 episodes. Its test is geometric and untuned.
- Not run at all: ring_30, bore_*, pocket_*, the other 25 pair tasks, and any judged submission.
- One run per configuration and task (the delivered tree's table column is stitched from two launches). The baseline itself moves by one or two episodes between runs.
- Policy time per episode (`act_s`, hidden stand and pair): unpatched mean 9.2 s, max 11.6 s over 64 episodes; pose fix only mean 9.7 s, max 16.9 s over 64 episodes; delivered tree mean 10.0 s, max 16.4 s over 64 episodes. Two silhouette fits are added per look.
  Whether the judged time budget has that room was not checked.
- `fallback_detect.py:273` warns "invalid value encountered in cast" for the wrist view (workspace corners
  behind the camera). The unpatched tree prints the same warning; the wrist fit worked regardless, but that
  polygon is not clean.
- The videos of failures were looked at in the pose-fix-only run and the rejected variant's run; the delivered
  tree's failing episodes were matched to them by their notes, not re-watched one by one.
- In the pose-fix-only runs and in `p1pose-b-*` the harness cut the notes at 400 characters; the later runs
  used a scratch copy of the harness that keeps 6000.
