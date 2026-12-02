# Larger bolt insertion and nut seating

The engine on port 8098 returned public true poses with `render_pose: true`. Both passes ran the policy's instruction parsing, goal sequencing, `Stage` plans and `Mover` actions. The harness replaced only image decoding and perception inputs at the ordinary look and re-look points. True-pose input stays inside the harness.

## Measurement

| Task | Pass | Bolt seated | Nut seated | Task success | Hard stops | Force/momentum/power aborts | Steps min / median / max |
|---|---|---:|---:|---:|---:|---:|---:|
| `bore_24` | Before | 5/10 | - | 5/10 | 0 | 0 | 24 / 241.5 / 327 |
| `bore_24` | After | 8/10 | - | 8/10 | 0 | 0 | 298 / 460 / 633 |
| `bore_30` | Before | 4/10 | - | 4/10 | 0 | 0 | 24 / 261 / 335 |
| `bore_30` | After | 10/10 | - | 10/10 | 0 | 0 | 295 / 335 / 634 |
| `pair_24_36_any` | Before | 5/10 | 0/10 | 0/10 | 0 | 9 | 133 / 556 / 1080 |
| `pair_24_36_any` | After | 8/10 | 10/10 | 8/10 | 0 | 0 | 677 / 836 / 1097 |
| `pair_30_36_nb` | Before | 0/10 | 0/10 | 0/10 | 0 | 10 | 132 / 138 / 145 |
| `pair_30_36_nb` | After | 10/10 | 10/10 | 10/10 | 0 | 0 | 602 / 785.5 / 1058 |

Across 40 after episodes, peak TCP force was 77.5 N, momentum 5.35 kg m/s and power 53.7 W. The highest 20 Hz flange-speed sample was 0.444 m/s.

First measured result at approximately 17:48 GMT. Baseline `bore_24` seed 0 seated in 247 steps.

`Seated` uses the final published pose, the engine's geometric seat tolerances and its first-met flag. The separate `task success` column is the engine's full verdict, including ordered goals, release, rest and the success hold. An episode that never reached the second skill counts as an unsuccessful episode for that part. The harness stops after 24 final policy holds when the engine has not ended the run.

The 8098 build always enforced the box, J1/J3, and 0.6 m/s flange speed stop. Its ready response reported `safety_stop: measure` for force, momentum and power. The harness stopped sending actions at the first reported breach of 150 N, 25 kg m/s or 300 W. These aborts are listed separately from actual engine protective stops. The runner retained its 0.45 m/s command-lead cap and its existing joint and box margins.

## Skill changes

- M24 and M30 bolts use a near-bearing-face shank pinch when lying. The pinch is 16 mm below the bearing face for M24 and 18 mm for M30, leaving room for the 27 mm-wide pads. The larger plans use a calibrated pad travel estimate and checked joint-path waypoints. The approach yaw search checks wrist clearance around the fixture block and prefers clearance from any seated M30 or M36 nut during finger opening. The depth request follows the expert's bearing-face release height of 14 mm above rest, bounded by the grasp's finger clearance. Short insertion strokes continue while the grip advances, then release and back away. The M24 route rises before returning to the look posture on checked waypoints, avoiding the direct return's box clamp in M24-first pairs.
- Standing larger bolts are set down with the shank almost horizontal, then regrasped. The regrasp uses the planned set-down geometry and a size-dependent estimate of how far the bolt settles on the table. Leaning bolts retain the tilted pickup before the revised turn and insertion.
- M30 and M36 nuts use the nearest available pair of flats, settle before closing and align over the pocket. The approach holds the pads above the rim and opens with a fixed palm target. For an on-edge pose, the plan tips the nut with short pushes and requests a fresh policy look. Early trials of the expert's across-face lift and roll left the horizontal nut resting on the lower pad, where it moved with the hand during withdrawal.
- The M16 legacy insertion body, shared kinematics and Mover are byte-identical. Raised-seat insertions through a washer stay on the legacy plan.

## Apply and reproduce

From this workspace, with an absolute path to a policy checkout:

```sh
patch --dry-run -p1 -d /absolute/path/to/policy_repo < work/pair_skills.diff
patch -p1 -d /absolute/path/to/policy_repo < work/pair_skills.diff
```

Only `policy/rc_v1/insert_plan.py`, `policy/rc_v1/fixture.py` and the nut path in `policy/rc_v1/policy.py` are in the patch. The applied working copy is under `work/policy_repo`. Three copied SDK docstrings had inherited punctuation replaced to meet the workspace's character rule.

The before pass used normal camera poses. The after pass pointed the unused benchmark cameras away from the scene with the public reset option to keep render latency down. A paired 15-step check with seed 0 produced identical engine state hashes. Both passes fed the same true poses to the control path. The ordered M30/M36 sweep preceded the final M24-only return change. Its path skips that new branch.

The harness needs Python with NumPy and MuJoCo for the policy's existing kinematic twin. It connects only to the already-running HTTP simulator. Run the commands from the workspace root, one at a time so the resets do not interrupt each other.

```sh
PYTHONPATH="$PWD/ref/policy_repo" "$ENGINE_PYTHON" -B work/pair_bench.py --out work/before-replay.jsonl
PYTHONPATH="$PWD/work/policy_repo" "$ENGINE_PYTHON" -B work/pair_bench.py --empty-views --out work/after-replay.jsonl
```

Set `ENGINE_PYTHON` to a Python executable with those dependencies. The harness appends output, so use unused output paths. `before.jsonl` and `after.jsonl` contain the measurements, pose errors and Mover logs.

## Limits and open questions

- Results are conditional on accurate part and fixture poses and cover the four configured stand-ins, seeds 0 through 9. Deployment perception must supply `pose="on_edge"` and the horizontal face normal in `axis_xy` for the edge recovery. The bundled nut detector currently supplies flat-normal estimates for ordinary flat seating only.
- The bolt set-down assumes a clear area and uses an estimated 16 mm or 20 mm rearward slide. That regrasp and the held-bolt alignment use estimated geometry throughout. The best in-hand offset after a pickup is still estimated from the close log and hardware geometry. The fixture clearance check uses conservative radii around wrist bodies. Extra clutter and camera error can change the outcome.
- Port 8098 serves the four listed stand-ins. The public M16 fixture and M30 nut pocket tasks are unavailable there. The M16 legacy path was verified by source comparison. M30 nut stage construction passed a local kinematic smoke check.
- Per-part seating uses published geometry. Engine per-part contact and rest flags are unavailable over HTTP, so the complete engine verdict is reported alongside the geometry counts.

## Failure log

### Before

| Task | Seed | Steps | Failed skill and cause |
|---|---:|---:|---|
| `bore_24` | 1 | 24 | **bolt_m24x70** `plan` declined a standing start before any bolt motion. |
| `bore_24` | 3 | 24 | **bolt_m24x70** `plan` declined a standing start before any bolt motion. |
| `bore_24` | 6 | 24 | **bolt_m24x70** `plan` declined a standing start before any bolt motion. |
| `bore_24` | 7 | 327 | **bolt_m24x70** `release` let go with the tip guided only 15 mm. The bolt tilted and hung in the chamfer as the fingers opened. |
| `bore_24` | 8 | 24 | **bolt_m24x70** `plan` declined a standing start before any bolt motion. |
| `bore_30` | 1 | 24 | **bolt_m30x100** `plan` declined a standing start before any bolt motion. |
| `bore_30` | 3 | 24 | **bolt_m30x100** `plan` declined a standing start before any bolt motion. |
| `bore_30` | 5 | 327 | **bolt_m30x100** `held-look` timed out 53.1 mm above its commanded alignment target. |
| `bore_30` | 6 | 24 | **bolt_m30x100** `plan` declined a standing start before any bolt motion. |
| `bore_30` | 7 | 335 | **bolt_m30x100** `held-look` timed out 61.3 mm above its commanded alignment target. |
| `bore_30` | 8 | 24 | **bolt_m30x100** `plan` declined a standing start before any bolt motion. |
| `pair_24_36_any` | 0 | 1080 | **nut_m36** `carry` timed out with the edge-standing nut still in the jaws. It fell outside the pocket when the policy opened. |
| `pair_24_36_any` | 1 | 140 | **bolt_m24x70** `plan` declined a standing start before any bolt motion. **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 170.2 N. |
| `pair_24_36_any` | 2 | 559 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 182.9 N. |
| `pair_24_36_any` | 3 | 138 | **bolt_m24x70** `plan` declined a standing start before any bolt motion. **nut_m36** `lower` pads stalled against the pocket rim. The harness aborted at 184.9 N. |
| `pair_24_36_any` | 4 | 584 | **nut_m36** `lower` pads stalled against the pocket rim. The harness aborted at 191.7 N. |
| `pair_24_36_any` | 5 | 558 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 190.7 N. |
| `pair_24_36_any` | 6 | 133 | **bolt_m24x70** `plan` declined a standing start before any bolt motion. **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 194.0 N. |
| `pair_24_36_any` | 7 | 554 | **bolt_m24x70** `release` let go with the tip guided only 15 mm. The bolt tilted and hung in the chamfer as the fingers opened. **nut_m36** `lower` pads stalled against the pocket rim. The harness aborted at 204.9 N. |
| `pair_24_36_any` | 8 | 135 | **bolt_m24x70** `plan` declined a standing start before any bolt motion. **nut_m36** `lower` pads stalled against the pocket rim. The harness aborted at 202.7 N. |
| `pair_24_36_any` | 9 | 576 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 183.1 N. |
| `pair_30_36_nb` | 0 | 141 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 214.2 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 1 | 139 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 170.2 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 2 | 132 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 182.8 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 3 | 137 | **nut_m36** `lower` pads stalled against the pocket rim. The harness aborted at 184.9 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 4 | 145 | **nut_m36** `lower` pads stalled against the pocket rim. The harness aborted at 191.7 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 5 | 144 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 190.9 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 6 | 132 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 194.0 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 7 | 134 | **nut_m36** `lower` pads stalled against the pocket rim. The harness aborted at 204.5 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 8 | 134 | **nut_m36** `lower` pads stalled against the pocket rim. The harness aborted at 202.7 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |
| `pair_30_36_nb` | 9 | 140 | **nut_m36** `lower` edge-standing nut met the pocket in the wrong orientation. The harness aborted at 186.2 N. **bolt_m30x100** Bolt skill unreached because nut descent breached the force limit. |

### After

| Task | Seed | Steps | Failed skill and cause |
|---|---:|---:|---|
| `bore_24` | 5 | 443 | **bolt_m24x70** `release` had 1.0 mm lateral tip error and 18.0 mm insertion depth. The bolt tilted as the fingers opened. |
| `bore_24` | 7 | 477 | **bolt_m24x70** `release` had 1.6 mm lateral tip error and 14.0 mm insertion depth. The bolt tilted as the fingers opened. |
| `pair_24_36_any` | 5 | 841 | **bolt_m24x70** `release` had 1.0 mm lateral tip error and 18.0 mm insertion depth. The bolt tilted as the fingers opened. |
| `pair_24_36_any` | 7 | 706 | **bolt_m24x70** `release` had 1.6 mm lateral tip error and 14.0 mm insertion depth. The bolt tilted as the fingers opened. |
