"""Offline wording -> route check. Usage: route_check.py <tree> <label>. Prints per-family counts and every
wording that reaches a specialist it should not. No weights: uses router.family / specialist_evidence and the
specialists' own accept rules, exactly as RouterPolicy.owner() does at load with all specialists present."""
import json, sys, collections
tree, label = sys.argv[1], sys.argv[2]
sys.path.insert(0, tree)
sys.path.insert(0, tree + "/rc_sdk")
from policy import router
from policy.rc_v1.instructions import parse_goals
from policy.ring_act.astra_act_ring.instruction import is_ring
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from wordings import EXTRA

def stack_accepts(text):
    g = parse_goals(text)
    return (len(g) == 2 and g[0]["shape"] == "washer" and g[0].get("seat") == "hole"
            and g[1]["shape"] == "bolt" and g[1].get("on") == "washer")
ACCEPTS = {"ring_act": is_ring, "lean_stack": stack_accepts}
evidence = getattr(router, "specialist_evidence", None)

def owner(text):
    fam = router.family(text)
    for name in router.ROUTES.get(fam, ("rc_v1",)):
        if name == "rc_v1":
            return fam, "rc_v1"
        try:
            if (evidence is None or evidence(name, text) is None) and ACCEPTS[name](text):
                return fam, name
        except Exception:
            continue
    return fam, "rc_v1"

WANT = {"ring": "ring_act", "stack": "lean_stack"}
cases = json.load(open("/Users/keanu/hackathons/aienginerobot/experiments/parser_check/cases.json"))
def true_family(c):      # the team's expected goals decide (a "negative"/"decoy" case can still be a ring or a stack)
    seats = [str(g[3]) for g in c["expected"]]
    if len(seats) == 1 and seats[0].startswith("on_bolt"):
        return "ring" if c["family"] == "ring" else c["family"] + ">ring"
    if len(seats) == 2 and seats[0].startswith("hole") and seats[1] == "hole_through_washer":
        return "stack" if c["family"] == "stack" else c["family"] + ">stack"
    return c["family"]
rows = [(true_family(c), c["instruction"], "team") for c in cases] + [(f, t, "new") for f, ts in EXTRA.items() for t in ts]
tab = collections.defaultdict(collections.Counter)
wrong, missed = [], []
for fam, text, src in rows:
    got_fam, got = owner(text)
    want = WANT.get(fam.split(">")[-1], "rc_v1")
    tab[fam]["n"] += 1
    tab[fam][got] += 1
    if got != "rc_v1" and got != want:
        tab[fam]["WRONG"] += 1
        wrong.append((fam, src, got, text))
    elif got == "rc_v1" and want != "rc_v1":
        tab[fam]["to_rc_v1_safe"] += 1
        missed.append((fam, src, text))
print(f"== {label}: {len(rows)} wordings")
for fam in sorted(tab):
    c = tab[fam]
    print(f"{fam:14s} n={c['n']:3d} ring_act={c['ring_act']:3d} lean_stack={c['lean_stack']:3d} rc_v1={c['rc_v1']:3d} WRONG={c['WRONG']:3d} safe-miss={c['to_rc_v1_safe']:3d}")
print("-- to a specialist it should not:")
for w in wrong: print("  ", w)
print("-- specialist wordings that fall to rc_v1 (safe):")
for w in missed: print("  ", w)
json.dump({"label": label, "table": {k: dict(v) for k, v in tab.items()}, "wrong": wrong, "safe_miss": missed},
          open(__file__.rsplit("/", 1)[0] + f"/route_{label}.json", "w"), indent=1)
