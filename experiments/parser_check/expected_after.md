# Expected Results After `instruction_words.normalise()`

Format: `id | normalised text | expected outcome (yes / no and reason)`

Baseline: 127 exact, 72 empty, 38 wrong_part out of 271 cases (144 failing cases listed below).
Projected after normaliser (with unchanged `ref/instructions.py` and unchanged `out/check_parser.py`):
- 104 of 144 failures become exact matches under `check_parser.py` (231 / 271 exact total, 0 regressions on the 127 passing cases, all 79 `"source": "pack"` cases unchanged byte for byte).
- 16 additional failures (`ring_pack_01`, `ring_pack_02`, 13 `ring_para_*` cases, and `negative_para_21`) produce the exact goal dict in `ref/instructions.py` (including `on_mm`), and fail `check_parser.py` only because `check_parser.py` reads `seat_mm` instead of `on_mm` for `on == "bolt"`.
- Empty goal lists drop from 72 to 1 (`bore_para_19`, intentionally left alone because bare "seat" for a bolt is ambiguous).

```text
tray_para_01 | Put the bolt into the tray. | yes
tray_para_02 | Drop the bolt inside the tray. | yes
tray_para_03 | Move the M16 bolt into the tray. | yes
tray_para_04 | Place the M24 nut in the tray. | yes
tray_para_05 | Transfer the washer into the tray. | yes
tray_para_06 | Set the M33 washer down inside the tray. | yes
tray_para_07 | Place the M30 bolt in the tray. | yes
tray_para_08 | Deposit the M36 nut in the tray. | yes
tray_para_10 | Pick up the washer and drop it into the tray. | yes
tray_para_12 | Position the M16 bolt inside the tray. | yes
tray_para_14 | Place the M33 washer into the tray. | yes
tray_para_15 | Put the m30 nut in the tray. | yes
tray_para_16 | Place the M16 bolt in the tray and place the M30 nut in the tray. | yes
tray_para_17 | Place the M24 bolt in the tray. | yes
tray_para_18 | Set the M16 bolt down in the tray. | yes
tray_para_19 | Lift the washer and rest it in the tray. | yes
tray_para_20 | Move the M24 bolt into the tray. | yes
tray_para_21 | Place the M33 washer into the tray. | yes
tray_standing_para_01 | Stand the M24 bolt upright in the tray. | yes
tray_standing_para_02 | Place the M30 bolt upright in the tray. | yes
tray_standing_para_03 | Set the M16 bolt head-down in the tray. | yes
tray_standing_para_04 | Balance the M24 bolt on its head inside the tray. | yes
tray_standing_para_05 | Position the bolt upright in the tray with its head resting on the bottom. | yes
tray_standing_para_06 | Put the m24x70 bolt head down in the tray. | yes
tray_standing_para_07 | Stand the M30 bolt upright in the tray. | yes
tray_standing_para_08 | Stand the M16 bolt on its head inside the tray. | yes
tray_standing_para_11 | Stand the larger bolt upright inside the tray. | yes
tray_standing_para_13 | Pick up the bolt and place it upright on its head in the tray. | yes
tray_standing_para_15 | Set the M24 bolt down in the tray upright. | yes
tray_standing_para_17 | Put the middle bolt upright on its head in the tray. | no - needs parser change: no middle size category (only SMALL_RE and LARGE_RE)
tray_standing_para_18 | Stand the M16x50 bolt upright in the tray. | yes
tray_standing_para_19 | Stand the M24 bolt upright inside the tray. | yes
tray_standing_para_20 | Stand the M24 bolt on its head in the tray. | yes
tray_standing_para_21 | Stand the bolt upright in the tray. | yes
bore_para_01 | Slot the M16 bolt into its matching hole. | yes
bore_para_02 | Fit the M24 bolt into the matching hole. | yes
bore_para_03 | Slide the M30 bolt into the corresponding hole. | yes
bore_para_06 | Drop the M16 bolt into its round hole. | yes
bore_para_07 | Seat the M24 bolt inside the M24 hole. | yes
bore_para_09 | Pick up the M16x50 bolt and push it down into its matching hole. | yes
bore_para_10 | Insert the bolt into the largest hole. | no - needs parser change: SEAT_SIZE_RE only parses metric mXX, not relative seat sizes (hole_large)
bore_para_12 | Fit the longer bolt into the hole that matches its size. | yes
bore_para_14 | Move the M16 bolt into the M16 bore. | yes
bore_para_15 | Fit the M16 bolt into its hole. | yes
bore_para_16 | Lower the bolt into the hole that fits it. | yes
bore_para_18 | Insert the M24 bolt into its matching hole. | yes
bore_para_19 | Place the M30 bolt in its seat. | no - bare noun "seat" for a bolt is ambiguous so normaliser leaves it untouched (returns [])
bore_para_20 | Slot the middle bolt into its matching hole. | no - needs parser change: no middle size category (only SMALL_RE and LARGE_RE)
bore_para_21 | Fit the shortest bolt into the smallest bore. | no - needs parser change: SEAT_SIZE_RE only parses metric mXX, not relative seat sizes (hole_small); now non-empty with right bolt and hole
pocket_para_01 | Put the nut in its matching pocket. | yes
pocket_para_02 | Fit the M24 nut into its hex pocket. | yes
pocket_para_03 | Drop the M30 nut into the hex pocket that matches its size. | yes
pocket_para_04 | Slot the m36 nut into its pocket. | yes
pocket_para_06 | Insert the M24 nut into the M24 pocket. | yes
pocket_para_07 | Seat the M36 nut in its hex pocket. | yes
pocket_para_08 | Move the smaller nut into its matching pocket. | yes
pocket_para_09 | Position the largest nut inside the largest hex pocket. | no - needs parser change: SEAT_SIZE_RE only parses metric mXX, not relative seat sizes (pocket_large)
pocket_para_10 | Set the M30 nut down inside its matching pocket. | yes
pocket_para_12 | Place the middle nut into its hex pocket. | no - needs parser change: no middle size category (only SMALL_RE and LARGE_RE); now non-empty with pocket
pocket_para_13 | Slide the M36 nut into the M36 pocket. | yes
pocket_para_14 | Seat the M24 nut in its hex pocket. | yes
pocket_para_15 | Fit the m30 nut into the matching pocket. | yes
pocket_para_16 | Fit the nut into the M24 hex pocket. | yes
pocket_para_17 | Place the M36 nut in its matching hex pocket. | yes
pocket_para_18 | Lower the bigger nut into its matching pocket. | yes
pocket_para_19 | Lay the M24 nut flat in the smallest pocket. | no - needs parser change: SEAT_SIZE_RE only parses metric mXX, not relative seat sizes (pocket_small)
pocket_para_21 | Seat the nut in the M30 pocket. | yes
pair_para_01 | First fit the M16 bolt into its hole, then place the M30 nut into its pocket. | yes
pair_para_02 | Seat the M36 nut in its hex pocket, then insert the M24 bolt into its bore. | yes
pair_para_03 | Seat the M30 nut in its hex pocket, then insert the M16 bolt into its hole. | yes
pair_para_04 | After placing the M24 nut in its pocket, slot the M30 bolt into its hole. | yes
pair_para_07 | Put the M16 bolt into its hole. Then seat the M30 nut in its hex pocket. | yes
pair_para_08 | Place the M24 bolt in its bore and the M36 nut in its pocket. | yes
pair_para_09 | Insert the M16 bolt into its hole, and then seat the M24 nut in its pocket. | yes
pair_para_10 | Seat the nut in its hex pocket first and then insert the shorter bolt into its hole. | yes
pair_para_12 | Fit the bolt closer to the robot into its hole, then put the nut in its hex pocket. | yes
pair_para_14 | After the smaller bolt is fitted into its hole, place the nut in its matching hex pocket. | yes
pair_para_15 | Put the longer bolt in its bore, then place the nut in its pocket. | yes
pair_para_16 | Insert the M16 bolt into its matching hole, then seat the M24 nut in its pocket. | yes
pair_para_18 | Thread the M30 bolt into its circular bore and position the M36 nut in its hex pocket. | yes
pair_para_19 | Drop the nut into the M36 pocket, then insert the M24x70 bolt into the M24 bore. | yes
pair_para_20 | Put the bolt nearest to the tray into its hole, and seat the larger nut in its pocket. | yes
pair_para_21 | Place the M30 nut in its pocket first; afterwards, fit the M16 bolt into its hole. | yes
pair_para_22 | Slot the middle bolt into its bore and seat the middle nut in its pocket. | no - needs parser change: no middle size category (only SMALL_RE and LARGE_RE)
stack_pack_03 | Place the washer over the M30 hole first, then insert the bolt through the washer into the hole. | no - pack case kept byte-for-byte unchanged; needs parser change in lines 79-80 so base mention "through the washer into the hole" does not emit a 3rd washer goal
stack_pack_04 | Lay the washer over the largest hole, then insert the bolt through it. | no - pack case kept byte-for-byte unchanged; needs parser changes for relative seat size (hole_large) and size-window bleed onto bolt
stack_para_03 | Position the washer over the M24 hole, then thread the M24 bolt through the washer. | yes
stack_para_04 | Place the M33 washer over the M30 hole and slide the M30 bolt through it. | yes
stack_para_05 | First set the washer over the M30 hole. Then drop the M30 bolt through the washer into the bore. | no - needs parser change in lines 79-80 (same bug as stack_pack_03: "through the washer into the bore" emits a spurious 3rd washer goal)
stack_para_06 | Centre the washer over the M30 bore, then insert the M30 bolt through it. | yes
stack_para_07 | Lay the washer over the M24 hole, then insert the M24 bolt through the washer. | yes
stack_para_08 | After the washer is centred over the M30 hole, fit the M30 bolt through it. | yes
stack_para_09 | After centering the M33 washer over the M24 bore, slot the M24 bolt through the washer. | yes
stack_para_10 | Lay the washer over the M30 hole, then push the M30 bolt through it. | yes
stack_para_12 | Align the washer over the largest bore and then insert the largest bolt through it. | no - needs parser change: no relative seat size (hole_large); now non-empty with both goals right except hole_large
stack_para_14 | Center the washer over the M30 hole. Insert the longer bolt through the washer into the hole. | no - needs parser change in lines 79-80 (same bug as stack_pack_03: "through the washer into the hole" emits a spurious 3rd washer goal)
stack_para_15 | Put the washer over the middle bore first, then insert the middle bolt through it. | no - needs parser change: no middle size category and no relative seat size (hole_middle)
stack_para_16 | Place the M33 washer flat over the M30 bore, then seat the M30x100 bolt through it. | yes
stack_para_17 | Position the washer over the M24 bore, then insert the M24 bolt through the washer. | yes
stack_para_19 | The M33 washer is centered over the M24 hole, then slot the M24x70 bolt through the M33 washer. | yes
stack_para_20 | Put the bolt and washer together in the M30 hole. | no - ambiguous single-clause phrasing; needs parser/semantic handling to infer washer-first then bolt-through-washer
stack_para_21 | Set the M33 washer on top of the M30 hole, then drop the M30 bolt down through the washer. | yes
ring_pack_01 | Place the M33 washer around the standing M24 bolt. | no under check_parser.py - pack case unchanged; ref/instructions.py already extracts on_mm=24, but check_parser.py reads seat_mm instead of on_mm so formats on_bolt
ring_pack_02 | Place the M33 washer around the standing M30 bolt. | no under check_parser.py - pack case unchanged; ref/instructions.py already extracts on_mm=30, but check_parser.py reads seat_mm instead of on_mm so formats on_bolt
ring_para_01 | Slide the M33 washer over the upright M24 bolt. | no under check_parser.py - ref/instructions.py extracts on_mm=24, but check_parser.py reads seat_mm instead of on_mm so formats on_bolt
ring_para_02 | Slip the washer onto the standing M30 bolt. | no under check_parser.py - was []; ref/instructions.py now extracts exact dict with on_mm=30, but check_parser.py reads seat_mm instead of on_mm
ring_para_03 | Thread the washer down onto the upright bolt. | yes
ring_para_04 | Lower the M33 washer around the standing M24 bolt. | no under check_parser.py - ref/instructions.py now extracts exact dict with size_mm=33 and on_mm=24, but check_parser.py reads seat_mm instead of on_mm
ring_para_05 | Fit the m33 washer onto the standing m30 bolt. | no under check_parser.py - ref/instructions.py extracts exact dict with size_mm=33 and on_mm=30, but check_parser.py reads seat_mm instead of on_mm
ring_para_06 | Put the washer around the standing bolt. | yes
ring_para_07 | Drop the M33 washer onto the standing M24 bolt. | no under check_parser.py - ref/instructions.py now extracts exact dict with size_mm=33 and on_mm=24, but check_parser.py reads seat_mm instead of on_mm
ring_para_08 | Place the washer around the standing M30 bolt. | no under check_parser.py - ref/instructions.py now extracts exact dict with on_mm=30, but check_parser.py reads seat_mm instead of on_mm
ring_para_09 | Pick up the M33 washer and drop it over the standing M24 bolt. | no under check_parser.py - ref/instructions.py extracts exact dict with size_mm=33 and on_mm=24, but check_parser.py reads seat_mm instead of on_mm
ring_para_10 | Set the washer onto the upright M30x100 bolt. | no under check_parser.py - was []; ref/instructions.py now extracts exact dict with on_mm=30, but check_parser.py reads seat_mm instead of on_mm
ring_para_11 | Position the washer around the larger standing bolt. | no - needs parser change: parser has on_mm but no on_size field for relative base-bolt size (on_bolt_large)
ring_para_12 | Move the washer onto the shorter standing bolt. | no - was []; now produces on_bolt, but needs parser change: no on_size field for relative base-bolt size (on_bolt_small)
ring_para_13 | Centre the M33 washer over the standing M24 bolt and drop it down onto the head. | no under check_parser.py - ref/instructions.py extracts exact dict with size_mm=33 and on_mm=24, but check_parser.py reads seat_mm instead of on_mm
ring_para_15 | Put the washer onto the bolt. | yes
ring_para_16 | Drop the M33 washer around the standing bolt. | yes
ring_para_17 | Slide the washer onto the upright M24x70 bolt. | no under check_parser.py - ref/instructions.py extracts exact dict with on_mm=24, but check_parser.py reads seat_mm instead of on_mm
ring_para_18 | Place the M33 washer around the standing M30 bolt. | no under check_parser.py - was []; ref/instructions.py now extracts exact dict with size_mm=33 and on_mm=30, but check_parser.py reads seat_mm instead of on_mm
ring_para_19 | Place the M33 washer on top of the standing M24 bolt so it encircles the shank. | no under check_parser.py - ref/instructions.py extracts exact dict with size_mm=33 and on_mm=24, but check_parser.py reads seat_mm instead of on_mm
ring_para_20 | Fit the washer over the standing bolt nearest the tray. | no - was []; now non-empty, but needs parser change: line 50 near window (nxt + 40) bleeds "nearest the tray" from base bolt onto washer
ring_para_21 | Rest the M33 washer around the upright M30 bolt. | no under check_parser.py - was []; ref/instructions.py now extracts exact dict with size_mm=33 and on_mm=30, but check_parser.py reads seat_mm instead of on_mm
decoy_para_05 | Drop the smallest bolt into the tray. | yes
decoy_para_07 | Seat the middle nut in its matching hex pocket. | no - needs parser change: no middle size category (only SMALL_RE and LARGE_RE)
decoy_para_08 | Insert the medium bolt into its matching bore. | no - needs parser change: no middle/medium size category (only SMALL_RE and LARGE_RE)
decoy_para_12 | Put the bolt nearest the robot into the tray. | yes
decoy_para_13 | Insert the bolt further from the tray into its matching hole. | no - needs parser change: NEAR_RE has no further/farther support (far_tray) and fails to mask "tray", misbinding seat to tray
decoy_para_14 | Seat the nut farther from the robot in its hex pocket. | no - was []; now finds nut -> pocket, but needs parser change: NEAR_RE has no farther/further support (far_robot)
decoy_para_15 | Place the thinner bolt in its matching hole. | yes
decoy_para_16 | Slot the thicker bolt into its matching hole. | yes
decoy_para_17 | Place the M16 bolt in the tray. | yes
decoy_para_18 | Seat the larger nut in its hex pocket. | yes
decoy_para_19 | Pick up the smaller of the two nuts and place it in the tray. | yes
decoy_para_22 | Move the bolt next to the nut into the tray. | no - ambiguous relational modifier; needs parser change because "next to the nut" is treated as moving the nut instead of modifying the bolt
negative_para_02 |  | yes
negative_para_03 |  | yes
negative_para_04 |  | yes
negative_para_07 |  | yes
negative_para_10 |  | yes
negative_para_16 | Place the washer in the tray. | yes
negative_para_18 | Stand the M24 bolt on its head in the tray. | yes
negative_para_21 | Drop the M33 washer around the standing M30 bolt. | no under check_parser.py - was []; ref/instructions.py now extracts exact dict with size_mm=33 and on_mm=30, but check_parser.py reads seat_mm instead of on_mm
```
