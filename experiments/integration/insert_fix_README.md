# Bolt insertion: seating fix (insert_fix.diff) and early release (insert_speed.diff)

Written 28 Nov, for the 23:49 submission. All numbers are from Modal runs (harness
`experiments/gallery/modal_runs.py`, weights `auto/weights-b8a4275fd1`, engine `pack-new/reality-check-practice/engine`).

## Files

| what | where |
|---|---|
| item 1 + D, the seating fix | `experiments/integration/insert_fix.diff` (touches `policy/rc_v1/insert_plan.py` and `policy/rc_v1/strategy.py` only) |
| item 2, early release | `experiments/integration/insert_speed.diff` (one hunk in `insert_plan.py`, applies on top of insert_fix.diff) |
| item 3, double return | dropped on the coordinator's instruction; `_return_after_m24`, `_next_goal` and the home stage are untouched |
| tree with the fix | `<scratchpad>/insert-fix/tree/` (= cand-2249e + insert_fix.diff) |
| tree with fix + early release | `<scratchpad>/insert-fix/tree-speed/` |

`<scratchpad>` = `/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad`.

Both diffs use `a/policy/...` and `b/policy/...` paths: apply at the tree root with `patch -p1 < insert_fix.diff`
(then `patch -p1 < insert_speed.diff`). Checked: they apply to `cand-2200b` exactly and to `cand-2249e` with
`patch -p1 --batch` (exit 0, no rejects; `strategy.py` applies with an offset because cand-2249e added
`RELEASE_MARGIN` next to the same constants).

## What the videos and notes showed

Frames were extracted with ffmpeg from `runs/cand2200-fde7e46-p1-{public,hidden}/<task>-<seed>/replay.mp4`.
The `notes` field in results.jsonl is cut at 400 characters and never reaches the stage log, so I added a
diagnostic run (`runs/insfix-diag`, a copy of the tree that writes the insertion stage log at the front of
the notes) to get the heights. The teammate's description fits the end state, but not the mechanism in two cases.

| episode | path | what the frames and logs show |
|---|---|---|
| pair_24_24_bn seed 5 (same start as bore_24 seed 5) | rc_v1 `_plan_large_bolt`, leaning pick | Right bore (bore_m24). The bolt is NOT 85 percent in while held: the hand goes down 15 mm (grip height 164 to 149 mm, tip about 11 mm below the mouth, 3 mm past the chamfer), stalls, `lower()` freezes for 7 more stages, and the bolt is let go with about 55 mm of shank above the block. It then falls in by itself, cocked, and ends proud and tilted. Peak force of the whole episode 13.8 N: it was never pushed. |
| pair_24_24_bn seed 7 (same start as bore_24 seed 7) | same | Right bore. Stalls after 5 mm (grip height 164 to 159 mm), so the tip is on the upper part of the chamfer: several millimetres off the axis. Frozen for 8 stages, released, the bolt topples and ends lying in the tray step. Peak 13.6 N. |
| stack_24 seed 7 | lean_stack, which calls rc_v1 `plan_insert_bolt` with the seat raised by the washer | Right bore, washer centred. This path lowers the tip only 18 mm through the washer and lets go. End frame: bolt upright in the washer with about 25 mm of thread showing (wedged high). |
| stack_24 seed 4 | same | Right bore. End frame: bolt through the washer, tilted about 30 degrees, thread showing. |
| bolt_and_nut_to_fixture seed 916 | rc_v1 `plan_insert_bolt`, leaning M16 | Bolt picked cleanly and held upright over bore_m16; the hand stops and the bolt is left standing at the mouth. The equivalent start bore_16 seed 0 logs: descent ends 4.0 mm short and counts as reached (the runner's tolerance is 4 mm), the 13-step settle then presses on with no movement (95.7 N peak), release at the same height. This path lowers a leaning M16 only 6 mm, which is inside the 8 mm chamfer, so any offset leaves the tip on the cone. |
| stack_30 seed 6 (C) | lean_stack | End frame: washer hanging off the block edge, M30 standing by the bore. This is a target error (about 10 mm), not a seating error. Not addressed here. |

So the "freeze on the first stall" in `lower()` is real and is the cause for the pair episodes, but the stall is
at the mouth (tip on the chamfer or catching the bore edge, 5 to 15 mm of travel), not 8 to 12 mm above full depth.
The 8 to 12 mm proud, cocked state is where the bolt comes to rest after it is dropped from there.

## The change (insert_fix.diff)

One set of helpers in `insert_plan.py`, used by both plans (`plan_insert_bolt` for M16 and for every bolt through
a washer, `_plan_large_bolt` for M24 and M30 into a bare bore):

1. `lower()` no longer freezes on the first stall above depth (large bolts). A stall more than 5 mm above the
   planned depth starts a gripped cross search: 3 mm each way under a light press (target 4 mm below the hand),
   one 8-step stage per side; the first side that lets the hand sink 2 mm is kept, the descent continues from
   there, and that side is tried first on the next stall. At most 4 rounds; 6 extra insert stages exist for
   this and cost no steps unless a search started. If no side helps it freezes as before.
2. `_seat_stages`: only after a stall or for a leaning pick, the pads open 0.045 past the held opening for 8
   steps (a cage: the shank is free, the head cannot pass), so a bolt held cocked or shallow hangs plumb and
   slides down before the release. For the M16 and washer path the cage also walks a 2.5 mm cross (this is the
   rim search of item D). A clean insertion spends zero steps here.
3. `_tap_stages`: after the release and the finger clearance, for a stall, a leaning pick, or a bolt through a
   washer: the pads close, move over the bore axis and come down in 6 mm stages of 3 steps until they are 1 mm
   above where a seated head's top is (seat height + head height - chamfer sink). A seated bolt is not touched;
   a proud, cocked one is pressed home. It gives up after 2 stages without progress, which bounds the push.
4. `strategy.py`: `Stage` gets an optional `stall_ok` flag (default False, read with `getattr` because
   `bolt_strategies.py` has its own Stage class). The M16 "insert" stage sets it: a descent blocked within 3 cm
   of its target for 10 steps ends as "stalled-release" and the plan goes on to the seating stages, instead of
   the 60-step timeout that aborts the plan with the bolt still in the hand. Stages without the flag behave
   exactly as before.

Not done: releasing "only when the head is at seat height". The policy cannot see the head; the tap is the
substitute (it stops at seat height or when blocked).

## The change (insert_speed.diff, item 2)

In `lower()`: once the hand is within 2 mm of the planned depth, or has stalled for good, the remaining
insert stages get a zero step limit, so the release starts at once instead of after the idle 8-step stages.
Large bolts into a bare bore only (the M16 and washer path has no such idle stages).

RESULTS
