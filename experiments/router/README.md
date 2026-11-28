# Router: two policies in one submission

`router.py` (class `RouterPolicy`, entry point `policy.router:RouterPolicy`) loads the scripted shared policy
(`policy/rc_v1`) and Tika's VisionIKPolicyV3 (`policy/tika_v3`) and hands each episode to one of them, chosen
from the instruction text on the first observation. The routing table is a dict at the top of the file.
A sub-policy that raises in `act` yields a zero action for that step; one that fails to load is skipped and
the scripted policy runs everything.

`tika_v3_shim/`: what makes Tika's package import inside a judged image with no `rc_engine`: a stand-in
`rc_engine.embodiment` backed by the shared policy's `robot.xml` (checked identical to the engine's robot),
and a detector lookup that links `$RC_WEIGHTS_DIR/rc_v1/part_seg.pt` (byte-identical to his `best.pt`) so no
second copy of the weights is needed.

`tika_safety.py`: passes his joint deltas through the same checks as the shared Mover (workspace box and
J1/J3 margins, flange speed). On 96 hidden-type episodes it removed every workspace stop (6 to 0) with scores
the same or better; speed stops are not fully fixed (one remained).

Measured 28 Nov, Modal, current pack, protective stops on, 136 episodes each (public x 20 held-out starts,
12 hidden stand-ins x 8), scripted side = export e058d1d + pair_skills.diff, Tika side = 67360b0:
scripted alone 32.21; ring to Tika 32.55; tray and ring to Tika 33.23; Tika alone 18.62 (7 stops).
At that commit his parser did not recognise "around the standing M24 bolt", so a wording guard keeps
unrecognised ring instructions on the scripted side.
