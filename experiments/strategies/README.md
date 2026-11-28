# Standing and leaning bolt strategies for the rc_v1 policy

`bolt_strategies.py` holds the standing and leaning bolt grasps from `experiments/pixel_pick` as Stage
lists for Natalie's strategy interface (`policy/rc_v1/strategy.py` on `natalie/policy-v1`, read at
f550240). Numpy only; it imports nothing from `experiments/pixel_pick`, `rc_engine` or `policy/`.

```python
import bolt_strategies as bs

pose = bs.classify_bolt_pose(camera, head_px, tip_px, part.part_id, fixture)   # camera: geometry.Camera
part = bs.with_pose(part, pose)             # fills pose, head_xyz, tip_xyz (and alternatives)
plan = {"standing": bs.plan_standing_bolt, "leaning": bs.plan_leaning_bolt}[part.pose]
mover.load(plan(kin, q, part, seat, fixture))        # seat: the tray's middle, fixture: (x, y, yaw)
```

## What the plans do

| | Standing (on its head) | Leaning (on the block) |
|---|---|---|
| Grasp | top of the shank, tool tipped 55 degrees about its closing axis, fingers closing along the measuring camera's line of sight | mid shank from straight above, fingers closing along the block face |
| Why | a round shank squirts out when a pad's edge meets it: pads straight down forgive 13 mm sideways, pads at an angle to the shank about 25 mm | the tilted shank already crosses the pads at an angle |
| Stages | approach (straight down), tip-1..3 (in place), descend, close, lift | approach, descend, close, lift |
| Place | turn-1..3 (in place), carry, drop, probe-1..26, centre, lower, release, retreat, wait | the same |

The release tips the tool until the bolt is 55 degrees off vertical along the tray, so it falls flat
along the tray (the tray is narrower than the bolt is long).

## What the runner has to do (interface notes for Natalie)

1. **Head and tip pixels.** `classify_bolt_pose` needs the pixel of the head's centre and of the shank's
   end (the engine's `bolt_points`) in one calibrated `geometry.Camera`. The part detector gives a mask,
   not these two points: they have to come from the keypoint model (`experiments/perception`, channels
   `<bolt>.head` and `<bolt>.tip`) or an equivalent. A standing bolt alone can be planned from `part.xy`
   and `pose="standing"` with no 3D points; a leaning bolt needs `head_xyz` and `tip_xyz`.
2. **Grasp check.** After the stage named `lift` (`bs.GRASP_CHECK_AFTER`) call `bs.holding(opening)` and
   drop the rest of the list when it is False. A Stage list cannot branch, so this is the runner's job.
   `pose.alternatives` lists `"lying"` when the two pixels also fit a lying bolt (about 1 in 4 standing
   bolts seen from one side camera): the standing grasp closes on nothing over a lying bolt without
   touching it, so try standing first, then the lying pick.
3. **Lazy targets.** The probe and everything after it use `target` callables of the stage log
   (`grip_point` of the `probe-*` entries). Stages are single use: plan again for a new attempt.
4. **Stage names.** `lower` relies on the runner's release-on-stall for that name. `release` is a
   25-step `count` stage because `still` can end before the fingers start to open.
5. **Not in the runner, would help:** a safety-box check (the plans keep the wrist inside by turning
   the tool in place before moving, but nothing refuses a step that would leave the box), and the
   gripper opening in the stage log (the touch offset is a constant for a shank-held bolt for that
   reason; a bolt caught by its head is 12 mm wider).

## Numbers

Simulator check, 28 Nov, new pack, engine on port 8092: `sim_check.py` drove the rc_v1 `Mover`
(unmodified, `natalie/policy-v1` at 15de7df) with these plans on the 8 standing and 8 leaning seeds of
`bolt_to_tray` in 0-59. Part pixels from the keypoint model; pose and fixture from the NOMINAL right
camera (no per-episode calibration in this check). Results in `runs/strategies-check-8092/results.json`.

| Start | Success | Protective stops | Steps |
|---|---|---|---|
| Standing (6, 8, 18, 20, 30, 32, 42, 54) | 8/8 | 0 | 308 to 326 |
| Leaning (0, 10, 22, 34, 44, 46, 56, 58) | 7/8 | 0 | 300 to 346 |

Seed 34 (leaning) fails: in an in-process run of the same seed the bolt was left standing near where
it was picked. The same grasp was marginal in pixel_pick (the bolt turns in the pads as they close).

- Grip point: `Kinematics.grip_point(opening)` and pixel_pick's `Arm.grip_point(opening)` agree to
  under 0.0001 mm on 8 random poses and openings; the finger-reach tables are identical.
- Across the tray after the probe (truth, in-process run, 15 placements): -19 to +24 mm from the
  middle line, mean about 0; the tray allows about 24 mm either way for an M30 bolt.
- Along the tray the bolt slides on about 2 cm as it lands (11, 23, 30 mm measured): `FALL_SLIDE`.
  The along-tray error that is left comes from the fixture estimate, which the probe does not correct.
- Tests: `test_bolt_strategies.py`, 19 passing (numpy and pytest only).

## Known limits

- M30x100 is the only bolt tried in the simulator. The drawings for M16x50 and M24x70 are in
  `DRAWINGS`, the grasp heights are not tuned for them (`STANDING_GRASP_Z` is fixed at 85 mm).
- The probe presses a finger pad on the fixture block with at most an 8 mm command lead; the contact
  force was not measured against the 150 N limit the engine reports.
- `PAD_PAST_SHANK` (grip point to block face at the touch) was measured with the pixel_pick stall
  detector, not with this probe; the across-tray offsets above say it is close enough, on 15 placements.
- The standing grasp's closing direction defaults to the nominal right camera's line of sight
  (`part.seen_from` overrides it). With a calibrated camera the direction matters less.
- Each plan adds about 60 steps for the probe. `feel=False` skips it when the fixture pose is trusted.
