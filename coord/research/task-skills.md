# Recipes for the six task skills, from the literature

Collected 28 Nov by a Parallel web search run by Keanu's agent. **Read search excerpts, not full papers**, except
the two ManiSkill scripts, which were read in full. Lines marked *Inference* are the searcher's, not a
source's. No source covers a 140 mm Robotiq with no force sensing, so every "without a force sensor" line
is inference. Treat this as a list of things to try in the simulator, not as settled fact.

Our constraints: joint position control at 20 Hz, 0.05 rad per step, flange under 0.6 m/s, no force sensor
(a stalled gripper width is the only contact signal), colour cameras only.

| Skill | Simplest approach likely to work in a day | Main risk |
|---|---|---|
| 1. Bolt (lying, standing, leaning) to tray | Top-down grasp across the shank from the part's long axis; topple standing or leaning bolts first, or pinch a standing one from above | Misjudged grasp on a leaning bolt |
| 2. Bolt into a chamfered hole, shank down | Grasp near the head, lift so it droops to vertical, re-measure by vision, tip into the chamfer, then open | Wedging at 2 mm clearance |
| 3. Hex nut flat in a hex pocket | Pinch across two flats (aligns its yaw to the jaws), turn to the pocket yaw modulo 60 degrees, release 1 mm above, small wiggle | A nut standing on a side flat |
| 4. Washer over a hole, then bolt through | Push the washer to an edge, pinch the rim, release 1 to 2 mm above the face; then skill 2 | The 5 mm washer slipping at the pick |
| 5. Washer onto a free-standing bolt | Centre on the bolt tip with the wrist camera, slow level descent, release 5 mm or less above the head | 2 mm clearance on the M30; toppling the bolt |
| 6. Bolt standing on its head in the tray | Pivot to vertical in the grasp, lower until the head is about 1 mm above the floor, open fully, retreat straight up | Tipping at release |

## Sources and details

**1. Pick and tray.** ManiSkill scripted solutions (github.com/haosulab/ManiSkill, `examples/motionplanning/panda/solutions`):
grasp built from the oriented bounding box, jaws closing across the long axis, approach from 5 cm above.
Dafle et al., "Extrinsic Dexterity", ICRA 2014: a loosely held cylinder can be rolled on the ground.
*Inference:* confirm the grasp by the stalled gripper width against the shank diameter (16, 24, 30 mm).

**2. Insertion.** ManiSkill `lift_peg_upright.py`: grasp 0.10 m from the centre of a 0.24 m peg, close only
partway, lift 0.30 m, tilt the wrist, lower. `peg_insertion_side.py` (3 mm clearance): stop one half-length
plus 1 cm short, re-measure and correct three times, then push in. "Droop in fingers" (Extrinsic Dexterity):
hold one end loosely and lift slowly; the part swings to vertical under gravity. "Blind Precise Assembly"
(arXiv 2610.23849, 2026, excerpts only): press, sweep, let the part drop when the hole is under it; 73% of
237 real trials at 0.5 to 1.5 mm clearance. *Inference:* do not release from a height; a bolt falling 50 mm
or more can wedge diagonally (IndustReal names wedging as its main failure).

**3. Nut seating.** "Autonomous Industrial Assembly using Force, Torque, and RGB-D sensing" (arXiv 2002.02580):
grip with two flats parallel to the fingers, seat with a spiral. Hi-Lok nut end-effector paper (Coatings
12(7):904, 2022): hex to hex needs at most 60 degrees of rotation. *Inference:* for a nut on its side flat,
no source found: topple it with a push, or pinch it with the bore horizontal and roll the wrist 90 degrees.

**4. Washer over a hole.** Team O2AS, WRS 2018 task board (Advanced Robotics, 2020, excerpts only): set the
washer just above the peg, release, then a small spiral about the peg's diameter. Seo, "tilt-and-pivot" for
thin objects (Sensors 25(20):6496, 2025): slide a fingernail under the edge; needs a force sensor and a
custom fingertip. `JS-RML/Scooping-Manipulation` (GitHub): UR10 with a Robotiq 140, needs a custom thumb.

**5. Washer onto a standing bolt.** Same O2AS sequence. Takahashi et al., IEEE/ASME Trans. Mechatronics 21(1),
2016 (abstract only): ring on shaft with a loose grip, uses force feedback. Radial clearance of the 34 mm bore:
9 mm on M16, 5 mm on M24, 2 mm on M30. *Inference:* skip the spiral on a free-standing bolt, it can topple it.

**6. Bolt upright.** Chavan-Dafle et al., "A two-phase gripper to reorient and grasp", CASE 2015 (Robotiq
2F-85): grasp 10 to 40 mm from the centre of mass and lift slowly so gravity swings the part vertical; grip
force just above weight over friction. *Inference:* we can only set the closing width, so choose the grasp
offset and width by trying them in the simulator.

## Also relevant, from the earlier library search

Our 2 to 2.5 mm hole clearance is about 100 times looser than the clearances in the insertion literature, so
blind search strategies are unnecessary. Camera calibration error (up to 15 mm on the side cameras) is the
larger risk: finish alignment with the wrist camera, which is exact.
