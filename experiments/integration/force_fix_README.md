# Force fix: the tray release no longer lands on the block (rc_v1)

Diff against `cand-2200b`: `experiments/integration/force_fix.diff` (policy/rc_v1/strategy.py, one line
each in policy/rc_v1/policy.py and policy/rc_v1/bolt_strategies.py). Tree: scratchpad `force-fix/tree/`. Router, ring_act and lean_stack are untouched.
Verification runs: runs/forcefix-v6-tray, runs/forcefix-v2-fixture, runs/forcefix-v2-hidden (each row carries a per-step `trace`: step, running peak force, phase, stage,
gripper command, opening, grip height, commanded grip height, joint gap).

## Cause: not the pick, the lowering into the tray

Per-step trace of the judged version (runs/forcefix-trace-base, runs/forcefix-trace-hidden; harness copy
`force-fix/trace_runs.py`). Tray seed 901, washer, the stage is `lower` of `place_in_tray_stages`:

| step | stage | gripper cmd | opening | grip z mm | commanded z mm | running peak N |
|---|---|---|---|---|---|---|
| 190 | carry | 0.0 | 0.443 | 160.0 | 160.0 | 38.3 |
| 191 | lower | 0.0 | 0.443 | 160.0 | 138.0 | 38.3 |
| 192 | lower | 0.0 | 0.443 | 148.5 | 126.9 | 38.3 |
| 193 | lower | 0.0 | 0.443 | 133.8 | 112.0 | 38.3 |
| 194 | lower | 0.0 | 0.443 | 121.4 | 99.3 | 62.4 |
| 195 | lower | 0.0 | 0.447 | 111.6 | 89.3 | 202.8 |
| 196 | lower | 0.0 | 0.461 | 111.9 | 89.9 | 202.8 |
| 202 | lower | 0.0 | 0.466 | 112.4 | 89.9 | 202.8 |
| 203 | lower | 0.0 | 0.446 | 109.0 | 86.5 | 202.8 |
| 206 | lower | 0.0 | 0.441 | 86.6 | 66.7 | 202.8 |
| 210 | lower | 0.0 | 0.44 | 80.2 | 63.5 | 202.8 |
| 280 | lower | 0.0 | 0.434 | 77.3 | 64.0 | 202.8 |
| 281 | release | 0.4 | 0.434 | 77.3 | 64.0 | 202.8 |
| 284 | release | 0.4 | 0.433 | 77.3 | 64.0 | 202.8 |

- All 9 washer starts over the limit jump in this same step pattern, at grip height 111 to 112 mm, in `lower`.
  The washer is held at opening 0.44 (60 mm) with the fingers closing across the tray, which is towards the
  block. The tray is 95 mm wide and the 115 mm block is its back wall, 47.5 mm from the tray centre. The finger
  on the block side comes down on the block's top edge at full speed (12 to 15 mm per step) with the command
  22 mm ahead of the arm: 62 N to 203 N in one control step.
- The stage then keeps pushing for its whole 90 steps (opening forced from 0.443 to 0.466, a slip to 78 mm, stuck
  again) and ends as `stalled-release` or `timeout`. The release opening 0.4 is tighter than the washer's 0.44,
  so the fingers never opened: the washer only left the hand later (retreat, or the hold after the plan gave
  up). That is why washer starts took 260 to 374 steps.
- Tray seed 906 (standing bolt plan), seed 918 (leaning bolt plan, 167 N) and hidden stand_16 seed 3 (209 N):
  the same jump at grip height 111 to 112 mm in their `lower` with the bolt in the hand. Same height, so most
  likely the same edge; I did not confirm it on video for these three.
- pair_24_36_any seed 1 (338 N, not completed): `descend` of the open gripper for the nut pick stops at grip
  height 143 mm (pad bottoms at about the block top): 167 N on impact, then 338 N as the command piles up over
  the stage's 100 steps.
- The picks themselves do not exceed: the pads touch the table while the fingers close, 24 to 61 N.

## The change

1. `place_in_tray_stages` takes the opening the part is held at. A wide grasp (opening above 0.35: the
   washer) closes along the tray, where there is 222 mm of room, and is released 0.2 wider than it was held.
   A narrow grasp (a bolt by its shank) is placed as before.
2. The tray `release` keeps the arm where the lowering ended while the fingers open (it used to aim on at
   the release height from a few millimetres short, adding command while the opening fingers rested on the
   block: 75 to 104 N on bolt starts).
3. `Mover._speed_cap`: when a held part is lowered to a target under 0.12 m (the table or the tray floor, not
   the block top), the flange is capped at 0.28 m/s (14 mm command lead, was 0.45 m/s and 22 mm) and at 0.12 m/s
   (6 mm) over the last 40 mm. Any such descent that stops moving short of its target (two steps under 0.5 mm) is capped at 0.12 m/s
   too, held part or not, so a blocked arm no longer piles up 22 mm of command.
4. `bolt_strategies.place_stages`: the `lower` of the standing and leaning bolt plans may take 110 steps (was 70),
   because it is now slower near the tray floor.

Tried and dropped:
- Slowing every descent near the table, picks included: tray was fine but fixture lost 2 of the first 8
  completions (seeds 901 and 905, runs/forcefix-v1-fixture). Pick descents are therefore left exactly as they were.
- A lower cap before the last 40 mm (0.18 m/s): stand_16 seed 3 came down to 73 N, but the leaning bolt
  plan's `lower` ran out of steps and tray seeds 908 and 918 were lost (runs/forcefix-v4-tray). The same caps on
  the grip point instead of the flange lost seed 908 again (runs/forcefix-v5-tray): a leaning bolt's lowering
  meets the block edge at grip height 110 mm and only gets past it by pushing, which 6 mm of lead does not do.
  So 0.28 m/s stays, and stand_16 seed 3 stays at 134 N (under the limit, over the 100 N aim).

## Before and after (same starts; before = judged version, runs/force-7f926c0-public and -hidden)

Tray was run on the delivered tree (runs/forcefix-v6-tray). Fixture, stand and pair rows were run on the tree
one step earlier (runs/forcefix-v2-fixture, runs/forcefix-v2-hidden; scratchpad `force-fix/tree-v2`), which
differs from the delivered one only in two places that tray goals alone reach: the tray `release` that keeps the
arm still, and the 110-step `lower` of the standing and leaning bolt plans. They were not rerun on the final tree.

| task | before: done | mean score | over 150 N | peak N | mean steps | after: done | mean score | over 150 N | peak N | mean steps |
|---|---|---|---|---|---|---|---|---|---|---|
| bolt_to_tray (20) | 20/20 | 96.7 | 11 | 250 | 275 | 20/20 | 99.8 | 0 | 83 | 219 |
| bolt_and_nut_to_fixture (20) | 14/20 | 56.7 | 0 | 94 | 614 | 15/20 | 60.1 | 0 | 92 | 617 |
| stand_16 (8) | 5/8 | 61.2 | 1 | 209 | 180 | 5/8 | 60.8 | 0 | 134 | 185 |
| stand_24 (8) | 5/8 | 61.4 | 0 | 130 | 178 | 5/8 | 61.0 | 0 | 43 | 184 |
| stand_30 (8) | 5/8 | 61.7 | 0 | 28 | 175 | 5/8 | 61.3 | 0 | 28 | 179 |
| pair_16_30_any (8) | 2/8 | 25.0 | 0 | 96 | 561 | 2/8 | 23.0 | 0 | 96 | 490 |
| pair_24_24_bn (8) | 6/8 | 57.3 | 0 | 64 | 887 | 6/8 | 57.1 | 0 | 64 | 905 |
| pair_30_36_nb (8) | 4/8 | 38.2 | 0 | 63 | 649 | 4/8 | 37.8 | 0 | 63 | 659 |
| pair_16_24_nb (8) | 1/8 | 12.1 | 0 | 122 | 341 | 1/8 | 11.8 | 0 | 122 | 343 |
| pair_24_36_any (8) | 4/8 | 41.6 | 1 | 338 | 850 | 4/8 | 41.8 | 1 | 271 | 865 |

Tray by kind of start:
- washer starts: before 319 steps, mean 94.4, peak 41 to 250 N; after 198 steps, mean 101.0, peak 35 to 43 N
- bolt starts: before 231 steps, mean 99.1, peak 44 to 219 N; after 240 steps, mean 98.6, peak 49 to 83 N

Repetitions whose outcome or score changed outside the tray:
- bolt_and_nut_to_fixture seed 916: not done 9.6 -> done 76.6 (711 steps, success)
- pair_16_30_any seed 3: not done 7.5 -> not done 0.0 (61 steps, not completed, policy phase hold)
- pair_16_30_any seed 5: not done 7.5 -> not done 0.0 (61 steps, not completed, policy phase hold)

Repetitions still over 100 N after the fix:
- pair_16_24_nb seed 5: 122 N (before 122 N), not done
- pair_24_36_any seed 1: 271 N (before 338 N), not done
- stand_16 seed 3: 134 N (before 209 N), done

## Margin and cost

- Washer picks and places now peak where the pick's close does (pads on the table while closing). The cost is
  negative: the 90-step stall is gone.
- Bolt starts pay a few steps for the slower last centimetres of the lowering.
- Not fixed at the cause: the standing and leaning bolt plans and the stand plan still touch the block edge when
  they lower into the tray (their release point or closing direction would have to move); they are only slowed.
- Not covered: a collision of the open gripper far above its target (pair_24_36_any seed 1, 338 N to 271 N, still
  over the limit, not completed before or after). The blocked rule stops the pile-up but the first impact at
  full speed remains.

## Doubts

- The simulator's contact stiffness set these numbers; the real arm and table will differ.
- Fixture and pair outcomes are sensitive to small timing changes (two fixture runs of nearly the same code
  differ by a completion either way), so a difference of one completion there is within noise.
- Some repetitions hold from step 0 (score 0, 60 steps) in one run and not in another with no motion involved
  (pair_16_30_any seeds 3 and 5 in runs/forcefix-v2-hidden): this looks like the perception time budget on a
  slow container, not this change, but I did not prove it.
