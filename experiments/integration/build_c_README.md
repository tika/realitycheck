# Build C: seated-part filter on the 22:00 base (lay-flat measured, then dropped)

Written 28 Nov 2026, about 22:10. Base: `cand-2200b` (router fde7e46 + pose fix, commit 7f926c0), entry
`policy.router:RouterPolicy`, weights `auto/weights-b8a4275fd1`. All simulation on Modal
(`experiments/gallery/modal_runs.py`; a scratch copy that keeps 6000 characters of notes instead of 400, no
other change). Nothing was simulated on the Mac. No commit was made.

This file is named `build_c_README.md` because `README.md` in this folder belongs to another build.

## Scope as delivered

The coordinator changed the scope mid-task (about 22:01):
- Item 1, lay-flat then re-pick: DROPPED from the tree. Its numbers were already measured and are kept below
  as a comparison only. No lay-flat code is in the delivered tree. At 22:10 the coordinator asked for it to
  be kept ready: `build_c_layflat.diff` and `build-c/tree-layflat/`, see the last section of this file.
- Item 2, seated-part filter: DELIVERED. `build_c_seated.diff`.
- Item 3, washer release: NOT in this tree. `int_a.diff` carries it and is applied on top by the coordinator.

Delivered tree (test-ready: policy/, rc_sdk/, manifest.json, COMMIT):
`/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad/build-c/tree/`
Same change, uncommitted, in a copy of the git clone:
`/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad/build-c/repo/`
(scratch folders: copy them somewhere durable to keep them).

`patch -p1 --dry-run < experiments/integration/int_a.diff` on the delivered tree: all three files
(`policy/rc_v1/policy.py`, `policy/rc_v1/strategy.py`, `policy/router.py`) patch with exit 0, no offset or fuzz
message. The combination int_a + seated was NOT simulated.

## What the diff does

`build_c_seated.diff` = `experiments/pose_fix/pose_fix_seated.diff` ported by hand (2 of its 3 `policy.py`
hunks did not apply to this base). 77 added lines, nothing reformatted:
- `perception.py`: two constants and `Perception.seated_on` (applied as written).
- `policy.py`: the flag `SEATED_EXCLUDE` (`RC_SEATED_EXCLUDE=0` turns it off), `_without_seated`, and two lines
  in `_choose`: network candidates that already sit on a bore or hex pocket of the block are left out before
  the classical fallback is asked, and each one is noted (`<part> seen by <camera> is already seated on <seat>:
  not a pick candidate`).

## Result: seated filter alone against the 64.46 baseline rows

Wins/episodes (mean score). Baseline: `runs/cand2200-fde7e46-p1-hidden` and `-public`. New:
`runs/buildc-seatedonly-hidden` (seeds 0 to 7) and `runs/buildc-seatedonly-public-900`, `-905`, `-910`, `-915`
(bolt_and_nut_to_fixture seeds 900 to 919 split over four containers).

| task | baseline | seated filter |
|---|---|---|
| pair_16_24_nb | 1/8 (12.1) | 1/8 (12.1) |
| pair_16_30_any | 2/8 (25.0) | 2/8 (23.1) |
| pair_24_24_bn | 6/8 (57.3) | 6/8 (57.3) |
| pair_24_36_any | 4/8 (41.6) | 6/8 (58.6) |
| pair_30_36_nb | 4/8 (38.2) | 4/8 (38.2) |
| pair family | 17/40 (34.9) | 19/40 (37.9) |
| bolt_and_nut_to_fixture | 14/20 (56.7) | 14/20 (56.6) |

Protective stops: 0 in 60 episodes. Longest episode 1116 steps (pair_24_24_bn-1, same as the baseline).

Total over all 14 tasks, taking the untouched rows from the baseline (tray 96.7, stack 62.3, ring 82.8, stand
61.4): 64.46 -> about 65.0. Those four rows were not re-run with the delivered tree.

Starts whose outcome changed:
- pair_24_36_any-1: no 7.5 -> OK 74.8 (the seated M24 bolt head was read as nut_m36 by right and left; left out).
- pair_24_36_any-4: no 7.5 -> OK 76.6 (same, seen by left).
- pair_16_30_any-3: no 7.5 -> no 0.0, and pair_16_30_any-5: no 7.5 -> no 0.0. In both the look for the M30 nut
  found nothing ("look failed"), where the baseline's classical detector supplied the nut and it was seated for
  7.5. The filter left nothing out in either episode (no seated note). See REPEAT CHECK below.
- bolt_and_nut_to_fixture-910: the filter fired (bolt_m30x100 seen by left "already seated on hex_m30") with
  no change in outcome (OK 75.9, same steps). That bolt is the decoy, not a seated part: a false positive of
  the left view. See Doubts.

REPEAT CHECK (pair_16_30_any re-run, delivered tree and unpatched base side by side):
- unpatched base `cand-2200b`, run `runs/buildc-base-1630-r2`: 2/8 (23.1), seeds 3 and 5 at 0.0 with the same
  "goal 1: look failed".
- delivered tree, run `runs/buildc-seatedonly-1630-r2`: 2/8 (22.6), seeds 3 and 5 at 0.0 (seed 2: 73.7
  against 77.8, same steps).
So the two lost partial scores are NOT caused by the filter: the base itself gives 25.0 in one run and 23.1 in
the next on this task. The cause was not traced (likely the classical nut detector under its 1.2 s soft time
budget); it is a property of the base and worth 1.9 points on this row either way.

## Stand and pair episodes that still fail with the delivered tree

Pair (from the notes of `buildc-seatedonly-hidden`):
- pair_16_24_nb-0, -4, -5: the M24 nut is not found (look failed); then the M16 insertion plan runs (leaning in 0, lying in 4 and 5) and the bolt does not end in the bore.
- pair_16_24_nb-1, -6: the M24 nut is not found, and the M16 stands: `insert_plan` declines a standing bolt.
- pair_16_24_nb-3: nut seated; the M16 stands and `insert_plan` declines it.
- pair_16_24_nb-7: nut seated; leaning M16 insertion runs and misses the bore.
- pair_16_30_any-0: leaning M16 insertion runs and misses the bore (986 steps).
- pair_16_30_any-1, -6: the M16 stands and `insert_plan` declines it; nut seated.
- pair_16_30_any-3: the M16 stands and is declined; the M30 nut was not found in this run.
- pair_16_30_any-5: the M16 is not found (leans on the block's corner); the M30 nut was not found in this run.
- pair_16_30_any-7: the M16 is not found; nut seated.
- pair_24_24_bn-5, -7 and pair_24_36_any-5, -7: leaning M24 insertion runs and misses the bore.
- pair_30_36_nb-1, -3, -6: the M36 nut is not found; the standing M30 insertion runs (bolt scores 2.1).
- pair_30_36_nb-2: the M36 nut is not found; the lying M30 insertion runs (2.1).

Stand (NOT re-run with the delivered tree; from the baseline run, whose code path for them is the same):
- stand_16-0, stand_24-0, -5, -7, stand_30-0, -5, -7: bolt leans, `plan_stand_in_tray` declines a leaning bolt.
- stand_16-5, stand_16-7: the M16 is not found at the look (target=False).

## Lay-flat (item 1): measured before it was dropped, comparison only

Port of `origin/natalie/lean-regrasp` d07a21f onto the base (`lay_flat.py` unchanged; in `policy.py` a helper,
used when the stand-in-tray plan declines, when the insertion plan declines a leaning or standing bolt, and
before the leaning M16 insertion; once per goal; the stack branch untouched). Tree `build-c/t1`, run
`runs/buildc-layflat-hidden`. Also run with seated filter and washer release on top (`runs/buildc-all-hidden`,
tree `build-c/t3-layflat-seated-release`): same lay-flat outcomes.

| task | baseline | lay-flat alone | lay-flat + seated + release |
|---|---|---|---|
| stand_16 | 5/8 (61.2) | 6/8 (71.6) | 6/8 (71.6) |
| stand_24 | 5/8 (61.4) | 8/8 (92.7) | 8/8 (92.7) |
| stand_30 | 5/8 (61.7) | 8/8 (93.1) | 8/8 (93.1) |
| pair_16_24_nb | 1/8 (12.1) | 2/8 (20.9) | 2/8 (20.6) |
| pair_16_30_any | 2/8 (25.0) | 4/8 (41.6) | 4/8 (41.6) |
| pair_24_24_bn | 6/8 (57.3) | 6/8 (57.3) | 6/8 (57.3) |
| pair_24_36_any | 4/8 (41.6) | 4/8 (41.6) | 6/8 (58.7) |
| pair_30_36_nb | 4/8 (38.2) | 4/8 (38.7) | 4/8 (38.2) |

Protective stops: 0 in 64 + 64 episodes. Changed starts, all gains: stand_16-0, stand_24-0, -5, -7,
stand_30-0, -5, -7 (leaning, laid flat, stood: about 83 points at 645 to 694 steps); pair_16_24_nb-3,
pair_16_30_any-1, -6 (standing M16 laid flat, then inserted lying: about 73 points at 957 to 1172 steps, close
to the 1200 limit). No start got worse. Laid flat but still not completed: pair_16_24_nb-0, -1, -6, -7,
pair_16_30_any-0, -3.
Variant with the leaning M24 also laid flat before insertion (tree `build-c/t1b`, run
`runs/buildc-lean24-hidden`, two tasks only): pair_24_24_bn 8/8 (74.8), pair_24_36_any 6/8 (57.5); seeds 5 and
7 of both recovered, but the two seed-0 starts that already completed directly went from about 845 to 1197
and 1190 steps: three to ten steps from the limit.
Same tree as the third column, other rows: bolt_to_tray 20/20 (97.8, baseline 96.7), stack_24 6/8 (58.9) and
stack_30 7/8 (65.7) identical to the baseline, ring_24 8/8 (87.8), ring_30 7/8 (76.1) (the learned ring policy
moves between runs: baseline 85.7 and 80.0). 0 protective stops in those 52 episodes.

Stopped when the scope changed, incomplete, do not read: `runs/buildc-layflat-public`,
`runs/buildc-all24-hidden`, and the fixture rows of `runs/buildc-all-public`.

## Doubts

- One run per configuration. The seated filter's gain is two episodes of one task (the same two the original
  author saw), and its measured loss is two partial scores on another task.
- The filter can leave out a part that is not seated: on fixture 910 the left view's M30 decoy bolt was called
  seated on hex_m30. With a size rule ("the smaller bolt") `_choose` needs two sizes in view; if the decoy were
  seen only by the view that misjudges it, the goal would be skipped. It did not happen in 60 episodes.
- The test (half the pixels inside the block outline, middle within 25 mm of a seat) is untuned, as its author said.
- The filter runs once per candidate per look and recomputes the block outline each time; the classical
  fallback after it works under a 1.2 s soft budget in the same call. Policy time was not compared in detail.
- Not run with the delivered tree: tray, stack, ring, stand, and anything combined with `int_a.diff`.

## Lay-flat, ready to include at short notice (added 22:12, no new simulation)

Exact rows of every lay-flat run, wins/episodes (mean score). Columns:
- A: lay-flat alone (`build_c_layflat.diff`), run `buildc-layflat-hidden`
- B: seated + lay-flat (= `tree-layflat`), run `buildc-seated-hidden`
- C: lay-flat + seated + washer release, runs `buildc-all-hidden`, `buildc-all-stackring`, `buildc-all-public`
- D: lay-flat alone with leaning M24 too (default "16,24"), run `buildc-lean24-hidden`

| task | baseline | A | B | C | D |
|---|---|---|---|---|---|
| stand_16 | 5/8 (61.2) | 6/8 (71.6) | not run | 6/8 (71.6) | not run |
| stand_24 | 5/8 (61.4) | 8/8 (92.7) | not run | 8/8 (92.7) | not run |
| stand_30 | 5/8 (61.7) | 8/8 (93.1) | not run | 8/8 (93.1) | not run |
| pair_16_24_nb | 1/8 (12.1) | 2/8 (20.9) | 2/8 (20.9) | 2/8 (20.6) | not run |
| pair_16_30_any | 2/8 (25.0) | 4/8 (41.6) | 4/8 (41.6) | 4/8 (41.6) | not run |
| pair_24_24_bn | 6/8 (57.3) | 6/8 (57.3) | 6/8 (57.3) | 6/8 (57.3) | 8/8 (74.8) |
| pair_24_36_any | 4/8 (41.6) | 4/8 (41.6) | 6/8 (58.7) | 6/8 (58.7) | 6/8 (57.5) |
| pair_30_36_nb | 4/8 (38.2) | 4/8 (38.7) | 4/8 (38.2) | 4/8 (38.2) | not run |
| stack_24 | 6/8 (58.9) | not run | not run | 6/8 (58.9) | not run |
| stack_30 | 7/8 (65.7) | not run | not run | 7/8 (65.7) | not run |
| ring_24 | 8/8 (85.7) | not run | not run | 8/8 (87.8) | not run |
| ring_30 | 7/8 (80.0) | not run | not run | 7/8 (76.1) | not run |
| bolt_to_tray | 20/20 (96.7) | not run | not run | 20/20 (97.8) | not run |
| bolt_and_nut_to_fixture | 14/20 (56.7) | not run | not run | not run | not run |

Protective stops, column A: 0 in 64 episodes.

Protective stops, column B: 0 in 40 episodes.

Protective stops, column C: 0 in 116 episodes.

Protective stops, column D: 0 in 16 episodes.

Every start lay-flat was triggered on, column A (the default: RC_LAY_FLAT on, leaning insertion laid flat for M16 only):

| start | bolt as seen | why laid flat | baseline | with lay-flat | steps |
|---|---|---|---|---|---|
| pair_16_24_nb-0 | leaning bolt_m16x50 | leaning insertion not attempted directly | no 0.1 (357 steps) | no 2.1 | 679 |
| pair_16_24_nb-1 | standing bolt_m16x50 | insertion plan declines a standing bolt | no 0.0 (61 steps) | no 2.1 | 700 |
| pair_16_24_nb-3 | standing bolt_m16x50 | insertion plan declines a standing bolt | no 7.5 (339 steps) | OK 73.1 | 985 |
| pair_16_24_nb-6 | standing bolt_m16x50 | insertion plan declines a standing bolt | no 0.0 (61 steps) | no 2.1 | 715 |
| pair_16_24_nb-7 | leaning bolt_m16x50 | leaning insertion not attempted directly | no 9.2 (650 steps) | no 7.5 | 704 |
| pair_16_30_any-0 | leaning bolt_m16x50 | leaning insertion not attempted directly | no 8.2 (986 steps) | no 7.5 | 891 |
| pair_16_30_any-1 | standing bolt_m16x50 | insertion plan declines a standing bolt | no 7.5 (454 steps) | OK 73.7 | 1148 |
| pair_16_30_any-3 | standing bolt_m16x50 | insertion plan declines a standing bolt | no 7.5 (287 steps) | no 8.4 | 864 |
| pair_16_30_any-6 | standing bolt_m16x50 | insertion plan declines a standing bolt | no 7.5 (457 steps) | OK 73.7 | 1172 |
| stand_16-0 | leaning bolt_m16x50 | stand-in-tray plan declines a leaning bolt | no 0.0 (60 steps) | OK 83.0 | 690 |
| stand_24-0 | leaning bolt_m24x70 | stand-in-tray plan declines a leaning bolt | no 0.0 (60 steps) | OK 82.9 | 694 |
| stand_24-5 | leaning bolt_m24x70 | stand-in-tray plan declines a leaning bolt | no 0.0 (60 steps) | OK 83.8 | 654 |
| stand_24-7 | leaning bolt_m24x70 | stand-in-tray plan declines a leaning bolt | no 0.0 (60 steps) | OK 83.7 | 655 |
| stand_30-0 | leaning bolt_m30x100 | stand-in-tray plan declines a leaning bolt | no 0.0 (60 steps) | OK 83.6 | 663 |
| stand_30-5 | leaning bolt_m30x100 | stand-in-tray plan declines a leaning bolt | no 0.0 (60 steps) | OK 83.9 | 648 |
| stand_30-7 | leaning bolt_m30x100 | stand-in-tray plan declines a leaning bolt | no 0.0 (60 steps) | OK 84.0 | 645 |

Starts it was triggered on in column D (leaning M24 also laid flat before insertion):

| start | bolt as seen | why laid flat | baseline | with lay-flat | steps |
|---|---|---|---|---|---|
| pair_24_24_bn-0 | leaning bolt_m24x70 | leaning insertion not attempted directly | OK 74.6 (845 steps) | OK 74.3 | 1197 |
| pair_24_24_bn-5 | leaning bolt_m24x70 | leaning insertion not attempted directly | no 3.7 (875 steps) | OK 72.9 | 1139 |
| pair_24_24_bn-7 | leaning bolt_m24x70 | leaning insertion not attempted directly | no 3.3 (722 steps) | OK 73.9 | 946 |
| pair_24_36_any-0 | leaning bolt_m24x70 | leaning insertion not attempted directly | OK 74.6 (843 steps) | OK 73.2 | 1190 |
| pair_24_36_any-5 | leaning bolt_m24x70 | leaning insertion not attempted directly | no 9.0 (869 steps) | OK 73.2 | 1131 |
| pair_24_36_any-7 | leaning bolt_m24x70 | leaning insertion not attempted directly | no 8.6 (716 steps) | OK 73.4 | 939 |

How to include it:
- `build_c_layflat.diff` is against the same base as `build_c_seated.diff` (`cand-2200b`, 7f926c0) and is
  independent of it: `patch -p1 --dry-run` passes in both orders (seated then lay-flat, lay-flat then seated),
  and both orders give the same files, identical to the tree measured in column B.
- Test-ready tree with seated + lay-flat (policy/, rc_sdk/, manifest.json, COMMIT):
  `/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad/build-c/tree-layflat/`
- `patch -p1 --dry-run < int_a.diff` on `tree-layflat`: all three files patch, exit 0. Not simulated together.
- Flags: `RC_LAY_FLAT` (default on, as in every measured run; `RC_LAY_FLAT=0` turns it off) and
  `RC_LAY_FLAT_LEAN_INSERT` (default "16", as in columns A, B, C; "16,24" is column D). The Modal harness does
  not pass these variables to its containers, so every measured run used the defaults in the file; column D
  used a copy of the tree with the default edited.
- Files: new `policy/rc_v1/lay_flat.py` (natalie/lean-regrasp d07a21f, unchanged) and about 60 added lines in
  `policy/rc_v1/policy.py`. `hidden_stack.py`, `insert_plan.py`, `hidden_stand.py` and the router are untouched.

What is NOT measured for lay-flat:
- bolt_and_nut_to_fixture: both fixture runs with lay-flat were stopped when the scope changed, before any
  row was written. The insertion path it changes is the same one the fixture task uses (a standing or
  leaning M16 there would now be laid flat), so the fixture row must be run before lay-flat is submitted.
- stand_16/24/30 with seated + lay-flat only (column B ran the pair tasks; the stand rows come from A and C,
  whose trees differ from `tree-layflat` by the seated filter or the washer release).
- One run per column. Pair recoveries end at 957 to 1172 steps of 1200; column D's two seed-0 starts, which
  complete directly today, end at 1197 and 1190.
- The time one `act` call spends in `plan_lay_flat` (up to 40 candidate spots checked with IK) was not measured
  against the judged time limit.
