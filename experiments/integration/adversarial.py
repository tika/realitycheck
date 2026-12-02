"""Second, adversarial batch: wordings of NON-specialist tasks that use ring/stack prepositions. All must reach rc_v1."""
import sys
tree = sys.argv[1]; sys.path.insert(0, tree); sys.path.insert(0, tree + "/rc_sdk")
from policy import router
from policy.rc_v1.instructions import parse_goals
from policy.ring_act.astra_act_ring.instruction import is_ring
ev = getattr(router, "specialist_evidence", None)
def stack_ok(t):
    g = parse_goals(t)
    return len(g) == 2 and g[0]["shape"] == "washer" and g[0].get("seat") == "hole" and g[1]["shape"] == "bolt" and g[1].get("on") == "washer"
def owner(t):
    fam = router.family(t)
    if fam == "ring" and (ev is None or ev("ring_act", t) is None) and is_ring(t): return fam, "ring_act"
    if fam == "stack" and (ev is None or ev("lean_stack", t) is None) and stack_ok(t): return fam, "lean_stack"
    return fam, "rc_v1"
ADV = {
 "stand": ["Stand the bolt on its head on the tray.", "Set the bolt upright onto the tray.", "Put the bolt on its head, over in the tray.",
   "Stand the bolt up on the tray next to the washer.", "Stand the bolt on top of the tray, head down.", "Place the bolt on its head on the washer side of the tray.",
   "Up-end the bolt in the tray.", "Turn the bolt onto its head and leave it in the tray.", "Stand the bolt, head down, on the tray floor.",
   "Stand the M24 bolt on its head in the tray; the washer stays on the other bolt.", "Rest the bolt on its head in the tray, with the washer left alone.",
   "Stand the bolt on its head in the tray. The washer is around the other bolt and stays there.", "Put the bolt onto its head in the tray.",
   "Get the bolt standing on its head over in the tray.", "Stand the bolt that the washer was on in the tray, on its head."],
 "pair": ["Put the M16 bolt onto its bore and the M30 nut onto its pocket.", "Bolt M24 over to its bore, nut M36 over to its pocket.",
   "Slide the M16 bolt down through its bore and set the M24 nut over its pocket.", "Place the nut over its pocket and the bolt over its bore, then push both in.",
   "Seat the M30 nut and the M16 bolt on the fixture.", "Mount the M24 bolt and the M36 nut on the block.", "Fit the bolt through its hole and the nut onto its hex.",
   "Insert the M16 bolt into its bore; the washer stays on the table. Seat the M30 nut in its pocket.", "Put the nut on the pocket and the bolt on the bore.",
   "Drop the M24 nut onto its hex pocket, then the M24 bolt through the M24 bore.", "Assemble the fixture: bolt through its bore, nut on its pocket.",
   "Install the M30 bolt and the M36 nut around the fixture in their seats."],
 "tray": ["Put the washer on the tray.", "Place the washer onto the tray, off the bolt.", "Lift the washer off the standing bolt, over to the tray.",
   "Move the washer from around the bolt to the tray.", "Take the washer from the bolt and drop it onto the tray.", "The washer on the bolt goes to the tray.",
   "Washer onto the tray, bolt stays.", "Place the washer and bolt onto the tray.", "Put the bolt and its washer over in the tray.",
   "Slide the washer over to the tray.", "Put the washer on the bolt's side of the tray.", "Set the washer on the tray near the standing bolt.",
   "Place the washer around the tray's centre.", "Put the bolt on the tray, then the washer on the tray.", "Drop the washer over the tray."],
 "fixture": ["Place the washer over the M24 bore.", "Lay the washer on the bore and leave the bolt standing.", "Set the washer over the hole next to the standing bolt.",
   "Put the washer onto the fixture.", "Put the washer on the block, over the M30 hole.", "Place the washer over the nut.", "Put the washer on the bolt's hole.",
   "Place the washer over the bore where the bolt goes.", "Place the washer onto the bolt hole.", "Place the washer on the bolt bore.",
   "Put the washer around the bolt hole.", "Place the nut onto the standing bolt.", "Drop the nut over the bolt.", "Put the bolt onto the washer.",
   "Stand the bolt on the washer.", "Put the bolt through the washer on the bore.", "Insert the bolt through the washer.", "Push the bolt through the washer and into the M24 bore.",
   "Drop the bolt through the washer sitting on the M30 hole.", "Place the washer around the M16 bolt.", "Put the washer over the M36 bolt.",
   "Put the washer on the lying bolt.", "Place the washer over the bolt lying on the table.", "Lean the washer on the bolt.", "Put the washer beside the bolt.",
   "Put the washer under the standing bolt.", "Slide the washer off the bolt.", "Take the washer off the bolt.", "Remove the washer from around the bolt.",
   "Pull the washer up over the bolt and set it on the table."],
}
bad = 0; n = 0
for fam, ts in ADV.items():
    for t in ts:
        n += 1
        f, o = owner(t)
        if o != "rc_v1":
            bad += 1
            print("TO SPECIALIST:", fam, "|", t, "->", f, o, "|", parse_goals(t)[:1] and {k: v for k, v in parse_goals(t)[0].items() if v})
print(f"{sys.argv[2]}: {bad} of {n} adversarial non-specialist wordings reach a specialist")
