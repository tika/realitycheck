# Integration A: measured results (Modal, 28 Nov 2026, 21:46 to 21:58)

Standard 136 starts (public 900:920, hidden stand-ins 0:8), same harness and weights as the 53.09 baseline
(`runs/auto-fde7e46-b8a4275-*`). Runs: `runs/inta-fbG-*` (A), `runs/inta-fbGH-*` (A + H).

| | baseline fde7e46 | A (fallback + G) | A + H (38b776f) |
|---|---|---|---|
| tray | 92.3 | 93.4 | 92.7 |
| fixture | 56.3 | 56.3 | 56.3 |
| stack (24, 30) | 44.3 | 44.7 | 44.3 |
| ring (24, 30) | 83.9 | 83.9 | 83.9 |
| stand (16, 24, 30) | 36.0 | 36.0 | 36.0 |
| pair (5 tasks) | 19.8 | 19.8 | 19.8 |
| **total** | **53.09** | **53.28** | **53.14** |
| protective stops | 0 | 0 | 0 |
| completions | 74 | 74 | 74 |

Per task: `table.txt`.

Starts whose score moved by 1 point or more, A against baseline (127 of 136 are identical to the decimal, no
completion gained or lost):

- bolt_to_tray 907, 909, 911, 913, 915, 919 (six of the ten washer starts): +3.3 to +3.7 each, fix G (the
  washer leaves the hand sooner). Washer tray starts 94.4 -> 96.6, bolt tray starts 90.2 -> 90.2.
- stack_30 seed 3: 71.8 -> 76.9. The stack path is not changed by A; A + H gave 71.8 again on the same start,
  so this is run-to-run variation, not a gain.

A + H against A: bolt_to_tray 917 102.8 -> 95.4 (still completed) and nothing gained anywhere. H is **not
included**: it costs 0.14 on these starts and helps none of them.

/act time (judged budget 90 s per repetition): the step-0 picture check adds about 1.2 to 1.4 s to a specialist
episode (ring mean 0.3 -> 1.5 s, stack 1.9 -> 3.3 s). Largest episode in A: 6.7 s (baseline 8.3 s).

## The fallback in a real engine: mislabelled tasks

The standard starts never trigger the fallback, so four practice scenes were given the WRONG family's wording
(`mislabel-tasks/`, seeds 0:4, `runs/inta-fbG-mislabel` and `runs/inta-base-mislabel`):

| wording / scene | baseline fde7e46 | A | what A did |
|---|---|---|---|
| ring words on the stack_24 scene | 0.1 | 4.8 | ring_act declined, rc_v1 followed the pictures (its own stack plan) |
| ring words on the stand_24 scene | 0.0 | 23.3 | ring_act declined, rc_v1 stood the bolt (stand_24 itself scores 23.5) |
| stack words on the ring_24 scene | 0.0 | 89.8 | lean_stack declined, rc_v1 put the washer on the bolt |
| stack words on the stand_24 scene | 1.5 | 23.3 | lean_stack declined, rc_v1 stood the bolt |
| mean | 0.4 | 35.3 | 16 of 16 declined at step 0, 0 protective stops in both |

The baseline's 0.0 to 1.5 here is the same signature as the judged 0.07: the specialist runs its motion on a
scene that is not its task. Whether the judges' hidden task 3 is this case is not known.

## Wording -> route (offline, `route_check.py`, `adversarial.py`)

465 wordings: the team's 271 (`experiments/parser_check/cases.json`, true family from its expected goals) plus
194 new (32 to 34 per family: ring, stack, stand, pair, tray, fixture), and a second adversarial batch of 72
non-specialist wordings that use ring and stack prepositions.

| | fde7e46 | A |
|---|---|---|
| to a specialist it should not (465 set) | 2 | 0 |
| to a specialist it should not (72 adversarial) | 6 | 0 |
| ring wordings to ring_act (60) | 55 | 54 |
| stack wordings to lean_stack (57) | 51 | 49 |
| every other family to rc_v1 (348) | 346 | 348 |

Wrong before: "Put the washer over the bolt seated in the fixture.", "Place the washer around each standing
bolt.", "Put the washer on the bolt's side of the tray.", "Place the washer around the M16 bolt.", "Put the
washer over the M36 bolt.", "Lean the washer on the bolt.", "Remove the washer from around the bolt.", "Pull the
washer up over the bolt and set it on the table." (all to ring_act; none to lean_stack).

True specialist wordings that A newly sends to rc_v1 (safe, but they lose the specialist): "Fit the ring over
the vertical bolt nearest the tray." (ring), and two stack wordings with sizes lean_stack cannot do anyway (M36
bore; M24 bore with M30 bolt). Full lists: `route_before.json`, `route_after.json`.

## What exactly was measured

- The 136-start table for A ran on the tree as of 21:46. Afterwards one line of the ring word rule gained
  eleven words (remove, removed, off, away, under, beneath, beside, lean, against, table, floor, bench) to close
  the last three adversarial wordings. That line is used only on ring routes: the 16 ring starts were run again
  on the final tree (`runs/inta-final-ringcheck`): 16 of 16 identical to baseline (83.9). The routes of all 30
  distinct practice instructions are identical on fde7e46 and the final tree.
- Export self-test (`scripts/selftest.py --weights ...`): ALL PASS, 10 passed, on fde7e46, on A and on A + H
  (A again after the eleven-word edit: ALL PASS).
- Weights: unchanged, revision b8a4275fd190bfb445ea14612951a63d8f3c9db4.
