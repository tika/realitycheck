# Integration A (conservative): specialist fallback + washer release fix G

Base: `snowcodeer/realitycheck-policy` commit `fde7e463894d8d24f4ffbf922e48066df3455f50` (entry
`policy.router:RouterPolicy`), weights `nfc22/realitycheck-policy` revision
`b8a4275fd190bfb445ea14612951a63d8f3c9db4`. **Weights are unchanged**: no file added, removed or renamed, the
tree reads the same paths.

Files here:

- `int_a.diff`: the whole change against fde7e46 (`patch -p1` on a clean checkout reproduces the tree, checked).
  Three files: `policy/router.py` (fallback), `policy/rc_v1/policy.py` and `policy/rc_v1/strategy.py` (fix G).
- `int_a_plus_H.diff`: the optional hover-align change (38b776f) on top of A. Measured separately, see RESULTS.
- `route_check.py`, `wordings.py`, `adversarial.py`: the offline wording -> route checks. `route_before.json`,
  `route_after.json`: their output on fde7e46 and on A.
- `smoke.py`: local load-and-act smoke of the fallback paths on the export's sample observation (no simulator).
- `table.py`: the score table against the 53.09 baseline from `runs/`.
- `RESULTS.md`: the measured tables.

Submission-shaped tree (manifest.json, policy/, rc_sdk/, scripts/, README.md, .gitignore as in the export repo):
`/private/tmp/claude-501/-Users-keanu-hackathons-aienginerobot/b064405b-f136-4f0d-a281-c919714850be/scratchpad/int-a/tree/`
(variant with H: `.../scratchpad/int-a/tree-h/`). The scratchpad is temporary: `int_a.diff` is the durable copy.

## What changed

### 1. Specialist fallback (`policy/router.py`)

A specialist (ring_act, lean_stack) now gets an episode only on positive evidence. Three layers:

1. **Words** (`specialist_evidence`, used by `RouterPolicy.owner`): the instruction must name the specialist's
   task and nothing else. Ring: exactly one washer-onto-bolt goal, one washer word, one bolt word, bolt size
   M24, M30 or unnamed, no negation, and none of: nut, tray, bin, pocket, socket, bore, hole, fixture, lying,
   both, each, every, all, two, three, remove, off, away, under, beneath, beside, lean, against, table, floor,
   bench (words after "without / leaving / keeping / while / but" are a side note and are not counted).
   Stack: washer over a bore then bolt through the washer, one size (M24 or M30) or none, no nut, tray,
   pocket, standing, plural parts. Everything else goes to rc_v1.
2. **Step 0, before the specialist is called** (`RouterPolicy._decline`): the first request is step 0, the arm
   is at home (within 0.02 rad), all three camera views and goal views are present, the specialist's own
   precondition holds (ring_act: its `is_ring`; lean_stack: its `_stack_size` bore check, words or goal view,
   24 or 30), and rc_v1's goal reader, **when it reads the goal pictures at all**, sees the same task as the
   words. If not: rc_v1 gets the episode from that same step, note
   `route: <family> -> <specialist> declined (<why>) -> rc_v1`. The arm has not moved, so rc_v1 starts exactly
   as on a route of its own (it reads the goal pictures itself, from a fresh state).
3. **Later failure**: a specialist that raises, or whose first answer is not a usable action (not a
   joint_delta or a non-empty chunk of six finite numbers). At step 0 with the arm at home: rc_v1 at once.
   After the arm has moved: the router opens the hand, lifts to 0.25 m, returns to the home look pose with
   rc_v1's own Mover (same speed cap and safety box), and only then hands over, because rc_v1 reads the goal
   pictures only with the arm at home. Before this change rc_v1 planned from wherever the arm was.

`RC_ROUTER_PICTURE_VETO=0` turns the picture check off (testing only).

### 2. Fix G (natalie/audit-fixes 8cf0e00)

Tray release opens to `max(0.4, held + 0.15)` (capped at 1.0) instead of a fixed 0.4. Applied unchanged.

### 3. Optional H (natalie/audit-fixes 38b776f), separate variant

Align over the refined pinch at hover height before the descent. The second hunk applied as is; the first
(the `ALIGN_HOVER` constant) was placed by hand because its context (`POSE_SHIM`, commit 0d3cd34) is not in
fde7e46. Not part of A.

## Not covered by any test

- The decline path and the return-home path never fire on the 136 standard starts (their four ring and stack
  wordings agree with their scenes). They are covered by `smoke.py` (forced failures, a simulated perfect servo)
  and by four deliberately mislabelled tasks on Modal (`runs/inta-fbG-mislabel`, see RESULTS).
- The judges' wording is unknown. The wording sets are ours.
