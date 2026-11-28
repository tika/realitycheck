# Wrist-camera search sweep

## Policy behavior

The existing home look checks the wrist, right, and left cameras. A goal that still lacks its part starts a sweep. A ring goal also searches for a missing standing bolt. A candidate whose reconstructed pose contradicts that standing requirement is ineligible for the ring handoff.

The sweep moves the open gripper to a high approach before descending. It compensates for the camera's fixed pitch relative to the gripper, so the camera points down while the tool is tilted. The camera centres are biased toward the robot so that the parts appear above the fingers in the image. Positions are in world metres.

| Stop | x | y | z | Coverage |
|---|---:|---:|---:|---|
| High approach | 0.66 | -0.11 | 0.48 | Establishes the tilted tool pose with clearance |
| Central | 0.57 | -0.19 | 0.37 | Fixture-side bolt lane |
| Outer | 0.56 | -0.34 | 0.37 | Second bolt lane, including swapped spawns |
| Far | 0.76 | -0.10 | 0.37 | Far-x nut and washer patch |
| Tray side | 0.61 | 0.12 | 0.40 | Opposite side of the fixture |

The practice part starts cluster near (0.69, -0.17), (0.67, -0.36), and (0.88, -0.16), each with 17 mm of nominal jitter. The public `bolt_to_tray` task samples a 12 by 12 cm square around (0.72, -0.22). Public `bolt_and_nut_to_fixture` has bolt lanes around (0.70, -0.15) and (0.70, -0.34) and a nut patch near (0.87, -0.07). Task instructions and live camera observations drive the policy. Bolt goals start at Central. A missing nut or washer starts at Far, unless a ring goal still needs its standing bolt. This lets a later goal reach its most relevant view with the remaining episode budget.

Each reached viewpoint runs the existing segmentation and 3D projection once with current wrist kinematics. Sweep detections need confidence of at least 0.35. The JSONL also logs raw labels from the detector's usual 0.25 threshold. The normal goal selector combines the initial and sweep candidates, deduplicating within 30 mm and preferring wrist geometry for duplicates. Relative-size goals still require two distinct sizes. A sweep with an unknown fixture can also retry fixture pose from the wrist. The existing skill receives control as soon as all estimates it needs are available. An exhausted search skips that goal and enters terminal hold after the last goal.

Every sweep action passes through the existing `Mover`. It applies its 0.45 m/s commanded flange speed cap, J1 and J3 range margins, and joint-origin box checks. The simulator enforces a 0.60 m/s flange speed limit and box bounds of x in [-0.50, 0.95] m, y in [-0.60, 0.45] m, and z at least -0.20 m in the base frame. Each leg gets up to 75 actions and all sweeps in an episode share 250 actions, including the high approaches. The regular home motion between goals uses the existing policy's budget. Timed-out scan poses advance to the next stop if budget remains. A timed-out high approach ends that sweep.

## Results

Measured 64/64 episodes across seeds 0–7. The simulator reported 0 protective stops. 19 original and 15 patched runs ended after 120 consecutive terminal holds. The remaining runs reached the simulator's end condition. Every point-scoring run reached the simulator's end condition. Full-length replays replaced 19 initially shortened rows. 0 changed success or protective-stop status. The largest absolute point change was 0.0913.

| Task | Original completions | Patched completions | Original mean points | Patched mean points | Protective stops original / patched |
|---|---:|---:|---:|---:|---:|
| `stand_24` | 0/8 | 0/8 | 0.00 | 0.00 | 0 / 0 |
| `ring_24` | 0/8 | 0/8 | 0.00 | 0.00 | 0 / 0 |
| `stack_24` | 0/8 | 0/8 | 2.22 | 2.22 | 0 / 0 |
| `pair_24_24_bn` | 0/8 | 0/8 | 0.71 | 0.70 | 0 / 0 |

| Task | Goal sweeps | Initially missing targets found | New standing bases | Skill handoffs | Sweep steps min / median / max |
|---|---:|---:|---:|---:|---:|
| `stand_24` | 8 | 4/8 | 0 | 4 | 78 / 116 / 154 |
| `ring_24` | 8 | 1/1 | 0 | 0 | 154 / 154 / 154 |
| `stack_24` | 8 | 3/8 | 0 | 3 | 78 / 154 / 154 |
| `pair_24_24_bn` | 9 | 4/9 | 0 | 4 | 78 / 96 / 154 |

- First target detections by viewpoint were Central 11, Outer 1.
- First standing-base detections by viewpoint were none.
- Skill handoffs by viewpoint were Central 10, Outer 1.
- Successful search handoffs used 78 / 78 / 95 steps (min / median / max). Total sweep steps in episodes with a sweep were 78 / 154 / 250.
- Every high approach reached its target. One viewpoint timed out on the remaining budget in pair seed 0.
- Found and handoff counts track the policy's accepted camera estimates. They do not use true part positions. An episode with two missing goals can contribute two sweep attempts.

The wrist detector output the M24 bolt label above threshold in 4 ring runs that still lacked an accepted standing base. The existing pose reconstruction and standing requirement blocked the handoff. For example, ring seed 1 saw the M24 label at confidence 0.899 at Central and 0.712 at Outer.

The per-episode data includes scores, policy notes, stage outcomes, per-view detector labels and confidence, and safety telemetry. [Results JSONL](results.jsonl)

### After the sweep handed off

8 of the 11 handoffs in unfinished episodes reached the existing safe-turn or transfer check after a lift and stopped there. That exception puts the policy in terminal hold, so later goals in the same episode are skipped.

| Task | Seed | Goal index | Handoff | Observed skill outcome in an unfinished episode |
|---|---:|---:|---|---|
| `stand_24` | 1 | 0 | Central | step 182: ValueError: no safe head-down turn after lift |
| `stand_24` | 3 | 0 | Central | step 182: ValueError: no safe head-down turn after lift |
| `stand_24` | 4 | 0 | Central | Ran through `settle`. The scorer recorded 0% episode doneness |
| `stand_24` | 5 | 0 | Central | step 181: ValueError: no safe head-down turn after lift |
| `stack_24` | 1 | 1 | Central | step 484: ValueError: no safe upright transfer after lift |
| `stack_24` | 2 | 0 | Central | `lift` empty-grasp |
| `stack_24` | 5 | 1 | Outer | step 495: ValueError: no safe upright transfer after lift |
| `pair_24_24_bn` | 1 | 0 | Central | step 182: ValueError: no safe upright transfer after lift |
| `pair_24_24_bn` | 3 | 0 | Central | step 182: ValueError: no safe upright transfer after lift |
| `pair_24_24_bn` | 4 | 0 | Central | Ran through `settle`. The scorer recorded 0% episode doneness |
| `pair_24_24_bn` | 5 | 0 | Central | step 181: ValueError: no safe upright transfer after lift |

### Safety measurements

- Original force, momentum and power peaked at 428.3 N (5 episodes above 150 N), 4.6 kg m/s (0 episodes above 25 kg m/s), 39.5 W (0 episodes above 300 W).
- Patched force, momentum and power peaked at 427.6 N (4 episodes above 150 N), 5.3 kg m/s (0 episodes above 25 kg m/s), 49.9 W (0 episodes above 300 W).

## Apply and reproduce

The original policy snapshot is `1268acd`. The runs used weight revision `8488f02b9ac6701e7092698705f1426c478f1d66`, Python 3.12, PyTorch 2.15.0, Ultralytics 8.4.220, and MuJoCo 4.0.1.

The policy entry point is `policy.rc_v1.policy:NataliePolicyV1`. The diff updates `policy.py` and adds `search_sweep.py`. This command applies it to a copy of the original policy.

```sh
patch -p1 -d "$POLICY_REPO" < "$PWD/work/search_sweep.diff"
```

The provided policy copy already contains both changes. Three copied SDK files have punctuation-only normalization to comply with the file character rule. The diff covers the two policy files. [Policy copy](policy_repo/)

Run the supplied harness from the workspace root. [run_tasks.py](run_tasks.py)

```sh
YOLO_OFFLINE=1 RC_WEIGHTS_DIR="$PWD/ref/weights" \
  uv run --no-project --python 3.12 --with torch --with torchvision \
  --with ultralytics --with opencv-python-headless --with numpy \
  --with pillow --with scipy --with mujoco python "$PWD/work/run_tasks.py"
```

Use `--resume` to keep completed rows in the default results file or `--results "$PWD/work/new-results.jsonl"` for a fresh comparison. The harness polls `/readyz`, runs one episode at a time on port 8097, and sends a policy action for each active control step. In the absorbing hold phase, it batches up to 16 identical hold actions per request and still steps the simulator to success, a protective stop, or step 1,200. `--single-step-hold` also calls the policy individually for each of those steps. The benchmark used `--settle-hold 120` on remaining runs after full-length renders slowed. The flag ends a run only after 120 consecutive actions in absorbing hold and records `settled_hold: true` when it takes effect. Scores and stops for those runs come from the simulator at that cutoff. Any subsequent passive settling lies outside those measurements.

## Shortcuts and limits

- In a kinematics-only check with perfect tracking, both scan orders reached all four stops and the lowest pad bottom was 145 mm above the table. This check covered commanded geometry. The HTTP runs exercised the live servo and engine limits.
- Stops are sampled once on arrival. Continuous inference while moving would increase model calls and introduce frames with a moving viewpoint.
- Viewpoint coordinates and the confidence threshold came from the public and practice layout plus short pilots on the supplied simulator. The seed comparison is a practice benchmark, with the first few starts also used to inspect motion and visibility.
- Pilots revealed a low dip during a combined turn and descent, finger occlusion in downward images, and competition for the remaining sweep budget on two-goal tasks. The final route uses a high approach, aims the spawn areas above the fingers, and prioritizes the first stop by part shape.
- The engine reports `safety_stop=measure` for TCP force, momentum, and power. The flange-speed, joint-range, and workspace-box protective stops are always enforced. JSON rows include force, momentum, and power peaks for each episode.
- The sweep uses model classes for size labels. A clear image can still produce a wrong size label. Mask-based bolt pose and grasp geometry, fixture pose, and contact-sensitive placement remain sources of error.
