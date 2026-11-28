# Question for Gemini 4 Neon: why didn't run #102 improve on run #84?

You are reviewing a robot-manipulation competition submission. Be concrete: rank causes by points lost,
and for each give the fix that recovers the most points by Sun 12:30 London (about 18 hourly submissions left).

## Scoring (exact, from the organisers' engine/rc_engine/score.py, scorer engine-v2)

- Per repetition, completed: 70 + Q * (5 + 10*log2(1200/steps)). Q = worst precision measurement (1 inside 25% of
  pass tolerance, linear to 0 at tolerance), min over parts and the whole success hold.
- Not completed: 15/0.7 * (0.7*k + 0.2*sum(progress_i)) / n. k = placements made (released, at rest, own seat),
  n = placements in task, progress = fraction of start distance closed beyond 1 cm. Decoy in any seat = 0.
  Ordered tasks count only placements made in order. Always < 15.
- Task score = mean of 4 reps. Total = (p1 + p2 + 1.5*(h1+h2+h3+h4)) / 8. Best submission counts.

## Tasks

- p1 bolt_to_tray: M30x100 bolt (lying / leaning / standing) or M33 washer -> anywhere in tray. n=1.
- p2 bolt_and_nut_to_fixture: M16x50 into bore_m16, M30 nut flat in hex_m30, any order; M24 decoy bolt. n=2.
- Hidden (our hypothesis, unconfirmed, ids "1".."4" unmapped):
  1. washer flat over bore_m30, then M30x100 bolt through it (ordered, n=2)
  2. washer dropped over a standing M30 bolt's shank onto its head (n=1)
  3. stand a bolt on its head inside the tray (n=1)
  4. unused sizes: M24/M30 bolts into bore_m24/bore_m30, M24/M36 nuts into hex_m24/hex_m36, decoys (n=1-2)

## Runs

| run | policy | p1 | p2 | h1-h4 | total |
|---|---|---|---|---|---|
| #49 | organisers' starter (does nothing) | 0 | 0 | 0 | 0.00 |
| #84 | natalie/policy-v1 @155205b: tray only | 104.75 (4/4, 136-170 steps, Q=1) | 0 (holds still) | 0,0,0,0 (2 hidden reps policy_timeout) | 13.09, rank 9 |
| #102 | merged @2fcc089 (see below) | ? | ? | ? | did NOT beat 13.09 |

Our expectation for #102 before submitting: tray ~83 (held-out 15/19), fixture ~8 (nut only), hidden ~0-4
each -> total ~11.4-12.8. Leaderboard top 3 at ~67-71.

## What #102 contains

Camera-only: YOLO part detector + fixture seat keypoints, wrist-camera 3D, per-episode side-camera PnP calibration;
multi-goal instruction parser; staged scripted pick/place with IK; command-lead speed cap 0.45 m/s, safety box,
J1/J3 guards, empty-grasp check; standing/leaning bolt grasps; nut-in-pocket strategy.

## Known failure evidence (practice benchmark on our guessed hidden tasks, 4 starts each)

- "Stand the M16 bolt on its head inside the tray." -> parser returns no goals, robot holds still.
- "Centre the washer over the M24 bore, then insert the M24 bolt through it." -> no goals, holds still.
- "Insert the M24 bolt into its matching bore." -> parsed, then grasp missed on M24 and M30.
- "Seat the M36 nut in its matching pocket." -> parsed, 0/4; detector does not find M36 (sometimes M24) nuts.
- Small bolts (M16, M24) standing or leaning: "bolt pose unclear", perception never trained on those poses.
- Fixture task bolt insertion: 0/12 (turn-head-up motion leaves the safety box / hits J3 limit). Nut seats when run first
  (7.5-8.8 pts). A separate camera-only M16 insertion (12/13 on lying starts) exists but is not yet wrapped in.
- Tray task: ~75% success on held-out starts; failures run to 1200 steps; washer pick loses parts off pad edges.

## Questions

1. Given the formula, why is #102 not above 13.09 even though it added strategies? (Consider the tray variance:
   #84's 4/4 was ~32% likely at 75% success.)
2. Rank the next changes by expected total points gained per hour of work.
3. Which hidden-task skills are cheapest to reach completion (70+), given partial credit is capped < 15?
