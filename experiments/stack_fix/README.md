# Stack fix: large-bolt plan on a washer, and the washer's place offset

Patch against the `cand-2149` router tree (entry `policy.router:RouterPolicy`, scripted side `policy/rc_v1/`).
Measured on Modal, 28 Nov 2026, 21:06 to 21:21. No simulator was run on the Mac.

## Result in one table

Same starts before and after. "Before" is the unpatched `cand-2149` tree unless a row says otherwise.

| Task | Starts | Before | After (this patch) | Protective stops after |
|---|---|---|---|---|
| stack_24 | 0:8 | 0/8, mean 5.4 (4.2 in the 58fc8df auto run) | **2/8, mean 25.2** | 0 |
| stack_30 | 0:8 | 0/8, mean 5.5 (3.0 in the 58fc8df auto run) | **2/8, mean 23.6** | 0 |
| bolt_and_nut_to_fixture | 900:920 | 15/20, mean 59.7 | 17/20, mean 66.5 | 0 |
| pair_24_24_bn | 0:8 | 2/8, mean 21.5 | 2/8, mean 21.5 | 0 |
| pair_30_36_nb | 0:8 | 2/8, mean 25.9 | 2/8, mean 25.8 | 0 |
| pair_24_36_any | 0:8 | 2/8, mean 26.2 | 2/8, mean 26.2 | 0 |
| bore_24 | 0:8 | 2/8, mean 24.0 | 2/8, mean 24.0 | 0 |
| bore_30 | 0:8 | 3/8, mean 34.0 | 3/8, mean 34.0 | 0 |

Stack goes from 0/16 to 4/16 (mean 5.5 to 24.4 on the cand-2149 baseline). That is far below the audit's
forecast of 12 to 14 of 16. The reason is in "Why only 4 of 16" below: the two bugs are fixed, and what is
left is the bolt pose stage, which is not stack code.

Runs: `runs/p0stack-v1` (stack), `runs/p0stack-v1-reg` (pair and bore), `runs/p0stack-v1-pub` (fixture),
`runs/p0stack-base-bore` (unpatched tree on the bore tasks), `runs/p0stack-v2` (the wrist experiment, not shipped).

### Notes on the regression rows

- The pair rows match the cand-2149 tree's own earlier run to 0.1 point
  (`scratchpad/cand2149-hidden.log`: 21.5, 25.9, 26.2). The brief quoted "pair family 13/40 mean 29.5":
  that number is from the 58fc8df auto run, where pair_24_24_bn was 3/8 (30.1) and pair_30_36_nb 4/8 (41.8).
  The cand-2149 tree was already lower on those two tasks before this patch. That drop is not from this patch
  and nobody has explained it yet.
- The fixture row went up by two episodes. This patch does not touch that path. The bore check below shows
  the engine repeats exactly on an untouched path, so the difference is more likely the earlier 15/20 run being
  made under other conditions (weights, harness or GPU type) than chance. I did not rerun the unpatched tree on
  the fixture task, so this row is not a clean before and after.
- By construction the patch changes behaviour only when (1) `plan_insert_bolt` is called with
  `washer_thickness > 0` (only `hidden_stack.plan_bolt_through_washer` does that) or (2) the goal is a washer
  onto a bore (the 10-step settle before the close). Every other caller takes the same branches as before.

### Bore baseline

The brief said "bore tasks about 4/8" with no run on this tree, so I ran the unpatched `cand-2149` tree on
bore_24 and bore_30 myself (`runs/p0stack-base-bore`). Before and after are identical episode by episode, to
one decimal of score (bore_24: 0.0, 3.8, 95.1, 3.8, 82.1, 3.3, 3.6, 0.0; bore_30: 0.0, 3.6, 95.6, 3.9, 91.3,
3.0, 72.8, 1.9). The engine is repeatable on an untouched code path, which also means the pair rows above
(equal to 0.1) are a true no-change and not a coincidence.

## What was wrong (each claim checked in the code first)

**(a) Confirmed.** `policy/rc_v1/insert_plan.py:163` was
`if bolt.length > .05 and float(seat[2]) <= CELL["block_top_z"] + .001:` and
`policy/rc_v1/hidden_stack.py:37` passes `raised = seat + [0, 0, thickness]`. `block_top_z` is 0.115 and the
washer is 0.005 thick, so the seat is 0.120 and the test is false in every stack episode. M24 and M30 bolts
fell through to the legacy plan (insertion depth 18 to 20 mm from `_BOLTS`), and a bolt labelled standing hit
`raise ValueError("standing insertion requires tipping and reacquiring the bolt")`.

**(b) Confirmed, with one correction to the audit's wording.** `hidden_stack.py:60` used
`c_tool = grasp_rot.T @ (centre_at_grasp - realised)` with all three components. The jaw axis is tool axis 1:
`strategy.tool_rotation` builds the tool frame as `column_stack((cross(closing, down), closing, down))`, so
column 1 is the closing direction, and `insert_plan.CLOSING = [0, 1, 0]` says the same. I could not check this
against the pad geometry in `kinematics.py` numerically (mujoco is not installed on the Mac), so it rests on
those two definitions. The pick stages (`strategy.pick_stages`) went from `descend` straight to `close` with no
hold.

## What changed

`stack_fix.diff`, 3 files, 33 added lines:

- `insert_plan.py`: `plan_insert_bolt(..., washer_thickness=0.)`. With a washer declared, M24 and M30 take
  `_plan_large_bolt` although the seat is raised. `_plan_large_bolt(..., on_washer=False)`: on a washer the
  chamfer sink is set to zero (the head rests on the washer's top face, not in the bore's chamfer). Every other
  height in that plan is already measured from `seat`, which is the washer's top, so release height and finger
  clearance follow without further change.
- `hidden_stack.py`: passes `washer_thickness=thickness`; zeroes `c_tool[JAW_AXIS]`; new
  `with_pinch_settle()` that inserts a 10-step `pinch-height` hold before `close`.
- `policy.py`: applies `with_pinch_settle` to the pick stages only when the goal is a washer onto a bore.

## Why only 4 of 16: every remaining failure starts with a bolt that is not lying

Seeds share the bolt's start pose across tasks. After the patch, the stack tasks succeed on exactly the seeds
where the plain bore and pair tasks succeed:

| Seed | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| stack_24 after | . | . | Y | . | Y | . | . | . |
| stack_30 after | . | . | Y | . | Y | . | . | . |
| bore_24 after | . | . | Y | . | Y | . | . | . |
| bore_30 after | . | . | Y | . | Y | . | Y | . |
| pair tasks after | . | . | Y | . | Y | . | . | . |

Start frames of stack_30 (`frames/stack_30_starts_seeds_1_3_6_5_2_4.jpg`): seeds 2 and 4 are the only bolts
lying flat. Seeds 1, 3 and 6 stand on their heads, seed 5 leans on the block. Seeds 0 and 7 lean (per the
notes). So **on bolts that really lie flat, stack is now 4 of 4**, scoring 72 to 80.

The policy's own notes for the other seeds (from `runs/p0stack-v2`, same bolt code as the shipped patch):

- Seeds 1, 3, 5, 6: `goal 1: lying bolt_... bolt-through-washer plan`. The bolt stands or leans, the pose stage
  calls it lying, and the lying pick is run on it. Seed 6 on bore_30 is labelled `standing`, takes
  `_set_bolt_flat`, and succeeds (73). The same start on stack_30 is labelled `lying` and fails.
- Seed 0: `bolt pose unclear (... 'leaning': 0.0005 ...); assuming lying`.
- Seed 7: `leaning bolt_... plan`, the leaning pick itself fails.

Consequence for claim (a): on this tree no stack episode was labelled standing, so the "standing bolts are
refused" symptom did not occur in the before run, and **`_set_bolt_flat` on the stack path was never executed
in my tests**. It is unblocked in code and it works on bore_30 seed 6, but it is unproven for stack.

## Every stack episode that still fails (shipped patch, `runs/p0stack-v1`)

"Not through" means: the bolt is carried upright to the bore, lowered, and stops with its tip at the washer or
bore mouth; the fingers open anyway.

| Episode | Score | Start pose | Label | Stage that failed | What the video shows |
|---|---|---|---|---|---|
| stack_24-0 | 7.5 | leaning | assumed lying | bolt pick | washer on the block over the bore; arm goes to the bolt, never lifts it; bolt still leaning on the block side at the end |
| stack_24-1 | 9.4 | standing (by seed) | lying | insertion | not through; on release the bolt falls over and lies on the block across the washer |
| stack_24-3 | 9.4 | standing (by seed) | lying | insertion | same, checked frame by frame: upright over the washer, tip in the washer's hole but not in the bore, released, topples |
| stack_24-5 | 9.1 | leaning (by seed) | lying | insertion | same: not through, bolt ends lying on the block |
| stack_24-6 | 9.3 | standing (by seed) | lying | insertion | same: not through, bolt ends lying on the block |
| stack_24-7 | 7.5 | leaning | leaning | bolt pick | arm reaches the leaning bolt and comes away without it; bolt still upright against the block side at the end, fingers open |
| stack_30-0 | 2.1 | leaning | assumed lying | bolt pick | as stack_24-0 |
| stack_30-1 | 3.9 | standing | lying | insertion | not through; bolt left standing, tilted, in the washer's hole with its whole thread above the washer |
| stack_30-3 | 9.3 | standing | lying | insertion | same as stack_30-1 |
| stack_30-5 | 9.0 | leaning | lying | insertion | same: stands in the washer, head high |
| stack_30-6 | 9.1 | standing | lying | insertion | same; bore_30-6 (labelled standing) succeeds |
| stack_30-7 | 3.0 | leaning | leaning | insertion | held upright over the washer, not through, falls off the block onto the table |

"(by seed)" marks stack_24 rows where I inferred the start pose from the same seed on stack_30 and from the
identical success pattern; I looked at the start frames for stack_30 only.

Washer position: in every wrist frame I checked after release (stack_24-0, 24-4, 24-5, 30-1, 30-5) the bore is
visible inside the washer's hole, so the washer is within a few millimetres. I could not measure it to the
millimetre from 640 x 360 video, so I do not claim a number, and I cannot say how many washers are inside the
5 mm tolerance. The episodes at 9.0 to 9.4 against 2.1 to 3.9 probably differ in washer credit, but I did not
read the scorer to confirm what those values mean.

**Next fix, in order:** (1) the bolt pose label (standing and leaning bolts called lying; this is the audit's
P1 and it caps bore, pair and stack alike at the two lying seeds), (2) the leaning pick, (3) only then washer
centring.

## Wrist-camera centring: tried, measured, not shipped

`wrist_centring_experiment_not_shipped.diff` (tree at `scratchpad/p0-stack/tree-v2`). After the carry the arm
pauses 3 steps over the bore, samples the wrist image along tool x in a strip between the pads, finds the
washer's far rim and replaces `c_tool[0]`. Result: stack_24 2/8 mean 23.8, stack_30 2/8 mean 23.3, no stops,
so no gain over the shipped patch (25.2 and 23.6). The readings were -8.7 to +11.0 mm on 11 of 16 episodes
and "unclear" on 5. In stack_24-4 the shipped patch leaves the bore centred in the washer's hole and the
experiment moves the washer visibly toward the camera
(`frames/washer_release_stack_24-4_top_shipped_bottom_wrist_experiment.jpg`), so the reading is probably biased
by several millimetres. I wrote it without a local renderer and had time for one run. Do not merge it as is.

## How to apply

    patch -p1 -d <cand-2149 tree> < experiments/stack_fix/stack_fix.diff

Checked: applied to a fresh copy of `cand-2149`, the result is identical to the tested tree at
`scratchpad/p0-stack/tree/` (full path:
`/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad/p0-stack/tree/`).
Nothing was committed or pushed.

## Doubts

1. **The two fixes were tested together.** I cannot say how much of the 4 successes comes from (a) and how
   much from (b). On lying bolts (a) is certainly needed (the legacy plan inserts 18 to 20 mm).
2. **`_set_bolt_flat` for stack is untested** (see above). When the pose label is fixed, standing bolts will
   enter that path on a washer for the first time.
3. **Jaw axis = tool axis 1** rests on `tool_rotation` and `CLOSING`, not on a kinematic check.
4. **The 10-step settle is unproven on its own**: no run isolates it.
5. **Sink = 0 on a washer** is my reading of the geometry (M24 across flats 36 mm and M30 46 mm, both over the
   34 mm hole). The engine's bearing-height tolerance was not read.
6. **8 starts per task.** 2/8 against 0/8 is a real change (the mechanism is visible in the videos), but the
   rate itself is loose, and two lying seeds is a small sample for "4 of 4".
7. **The fixture row (15 to 17 of 20) is not a gain from this patch** and has no same-conditions baseline;
   the pair numbers show that this tree differs from the 58fc8df auto run for reasons outside this patch.
8. `ring_act` failed to load in every run (`No module named 'rc_sdk.policy'`: the tree's `rc_sdk/` is the
   packaged layout, the harness expects the flat one from `policy-52b774f/rc_sdk`). No task tested here routes
   to it, but ring tasks would fall through to the next owner under this harness.
9. Harness notes are cut to 400 characters. I used a copy that keeps the last 1500
   (`scratchpad/p0-stack/modal_runs_longnotes.py`) for the v2 run only; the repo's harness is unchanged.
