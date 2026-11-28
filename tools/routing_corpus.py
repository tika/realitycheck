"""Offline routing test corpus for policy/router.py: instruction -> (family, owner), no simulator.

Sources, each instruction labelled with its TRUE family (fine labels: stack ring stand pair m36 tray fixture bore
pocket other):
  pack       every practice task instruction (~/Desktop/hackathons/rc-data/practice_tasks/*.json) and the
             engine's public tasks (bolt_to_tray variants, bolt_and_nut_to_fixture instructions)
  cases      keanu/perception 42fc623 parser_check paraphrases (rc-data/domain_sweep/cases_42fc623.json)
  gen        several hundred generated paraphrases per family (seeded, reproducible): synonyms, plurals, sizes
             as M24 / 24 mm / 24-millimetre, decoy side notes, negations, reordered clauses, politeness,
             pose descriptors of the part to pick, typos

Router variants scored (owner = who gets the episode; the stack plan runs only when lean_stack also accepts
the parse itself, i.e. its _act check and _stack_size pass, and its CombinedPolicy.act is_ring() is False):
  old        words-only router (48f4640 / #159): owner = ROUTES[family]; lean_stack's accepts() = parse shape
  buildA     #174's specialist_evidence() word filter on top (picture veto not simulated: needs the scene)
  new        this branch's router (policy.router as imported)

Expected-points cost of a misroute uses measured owner scores (Modal L40S, judged safety, practice starts):
stack lean_stack 44.1 vs rc_v1 7.8 (router report); a non-stack episode given to lean_stack's stack plan scores
about 0 against rc_v1's own score for that family (SCORE_RC below, rough, from recent practice runs).

Usage: ~/Desktop/hackathons/rc-venv/bin/python tools/routing_corpus.py [--dump out.json] [--show-misses N]
"""
from __future__ import annotations

import argparse
import collections
import glob
import importlib.util
import json
import os
import random
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
DATA = Path(os.path.expanduser("~/Desktop/hackathons/rc-data"))
ENGINE_TASKS = Path(os.path.expanduser(
    "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine/rc_engine/assets/tasks"))

# rc_v1's (router's) mean points per family on practice starts, rough: the cost of taking an episode away
SCORE_RC = {"stack": 7.8, "ring": 82.2, "stand": 44.3, "tray": 90.2, "m36": 40.0, "pair": 30.0,
            "fixture": 50.0, "bore": 50.0, "pocket": 40.0, "other": 0.0}
SCORE_SPECIALIST = {"stack": 44.1}          # lean_stack's stack plan on stack_24/30 0:8
COARSE = {"fixture": "other", "bore": "other", "pocket": "other"}


# ----------------------------------------------------------------------------------------------- the corpus
def pack_items() -> list[dict]:
    out = []
    for f in sorted(glob.glob(str(DATA / "practice_tasks" / "*.json"))):
        d = json.load(open(f))
        tid = Path(f).stem
        fam = tid.split("_")[0]
        if fam == "pair" or fam == "pocket":
            fam = "m36" if "_36" in tid else fam
        out.append({"text": d["instruction"], "family": fam, "src": f"pack:{tid}"})
    tray = json.load(open(ENGINE_TASKS / "bolt_to_tray.json"))
    for v in tray.get("variants", []):
        for t in v.get("instructions", []) if isinstance(v, dict) else []:
            out.append({"text": t if isinstance(t, str) else t["text"], "family": "tray", "src": "pack:bolt_to_tray"})
    fix = json.load(open(ENGINE_TASKS / "bolt_and_nut_to_fixture.json"))
    for t in fix.get("instructions", []):
        out.append({"text": t if isinstance(t, str) else t["text"], "family": "fixture",
                    "src": "pack:bolt_and_nut_to_fixture"})
    return out


def heldout_items() -> list[dict]:
    """Hand-written wordings kept out of the generator and of the rule tuning (tools/routing_heldout.json)."""
    path = REPO / "tools" / "routing_heldout.json"
    return [{"text": t, "family": f, "src": "heldout"} for f, t in json.load(open(path))] if path.exists() else []


def probe_items() -> list[dict]:
    """Wordings found while probing the rules (tools/routing_probes.json): the rules were fixed on these, so they
    are a regression set, not held out."""
    path = REPO / "tools" / "routing_probes.json"
    return [{"text": t, "family": f, "src": "probe"} for f, t in json.load(open(path))] if path.exists() else []


def _family_from_expected(exp: list) -> str:
    if not exp:
        return "other"
    seats = [e[3] for e in exp]
    if len(exp) == 1 and seats[0].startswith("on_bolt"):
        return "ring"
    if len(exp) == 1 and seats[0] == "tray_standing":
        return "stand"
    if len(exp) == 2 and exp[0][0] == "washer" and seats[1] == "hole_through_washer":
        return "stack"
    if any(e[0] == "nut" and e[3].startswith("pocket") and "m36" in (e[1], e[3][7:]) for e in exp):
        return "m36"
    if all(s == "tray" for s in seats):
        return "tray"
    if len(exp) == 2 and {e[0] for e in exp} == {"bolt", "nut"}:
        return "pair" if all(e[1] and e[1].startswith("m") for e in exp) else "fixture"
    if len(exp) == 1 and exp[0][0] == "bolt" and seats[0].startswith("hole"):
        return "bore"
    if len(exp) == 1 and exp[0][0] == "nut" and seats[0].startswith("pocket"):
        return "pocket"
    return "other"


def case_items() -> list[dict]:
    path = DATA / "domain_sweep" / "cases_42fc623.json"
    if not path.exists():
        return []
    return [{"text": c["instruction"], "family": _family_from_expected(c["expected"]), "src": f"cases:{c['id']}"}
            for c in json.load(open(path))]


# --- generated paraphrases
def _mm(s: int, rnd: random.Random) -> str:
    return rnd.choice([f"M{s}", f"M{s}", f"m{s}", f"{s} mm", f"{s}mm", f"{s}-millimetre", f"{s} millimeter",
                       f"{s} millimetre", f"{s}-mm"])


LEN = {16: 50, 24: 70, 30: 100}
WASHERS = ["the washer", "the M33 washer", "the flat washer", "the spacer", "the ring", "the M33 ring",
           "the 33 mm washer", "the washer m33", "the large washer", "a washer", "the M33 spacer", "the round washer",
           "the big washer", "the 33mm washer", "the steel washer"]
POLITE = ["", "", "", "Please ", "Kindly ", "Now ", "I need you to ", "Go ahead and ", "Your task: "]
DECOY_NOTES = ["", "", "", ", leaving the M16 bolt alone", " without touching the M16 bolt",
               ". Leave the other bolt where it is", " and leave the nut untouched", ". Ignore the M16 bolt",
               ", not the M16 bolt", ". Do not move the M16 nut", " while leaving the small nut on the table",
               ". The M16 bolt is a decoy", ", keeping the other parts where they lie", " but leave the M12 washer",
               ". Don't disturb the clutter", ", without knocking anything over"]


def _typo(text: str, rnd: random.Random, p: float) -> str:
    if rnd.random() > p:
        return text
    words = text.split(" ")
    idx = [i for i, w in enumerate(words) if len(w) > 4 and w.isalpha()]
    if not idx:
        return text
    i = rnd.choice(idx)
    w = words[i]
    j = rnd.randrange(1, len(w) - 2)
    words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:]
    return " ".join(words)


def _finish(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    s = s[0].upper() + s[1:]
    return s if s[-1] in ".?!" else s + "."


def gen_stack(rnd: random.Random) -> str:
    s = rnd.choice([24, 30])
    m = _mm(s, rnd)
    washer = rnd.choice(WASHERS)
    bore = rnd.choice([f"the {m} bore", f"the {m} hole", f"the {m} bore", f"the bore for the {m} bolt",
                       f"the {m} opening", f"the {m} socket", "its matching bore", "the matching bore",
                       f"the bore that fits the {m} bolt", f"the {m} bore hole", "the bore", "the hole",
                       f"the {m} hole in the fixture", f"the {m} bore on the block", f"the {m} borehole"])
    v1 = rnd.choice(["Centre", "Center", "Place", "Put", "Lay", "Set", "Position", "Align", "Drop", "Slide",
                     "Rest", "Seat", "Lower", "Move", "Settle"])
    p1 = rnd.choice(["over", "over", "on top of", "onto", "on", "above", "atop", "across", "centred on",
                     "centered over", "flat over", "directly over"])
    bolt = rnd.choice([f"the {m} bolt", "the bolt", f"the {m} screw", f"the M{s}x{LEN[s]} bolt", f"the {m} hex bolt",
                       f"the bolt m{s}x{LEN[s]}", "the matching bolt", f"the {m} fastener", f"the {m} cap screw",
                       f"the standing {m} bolt", f"the upright {m} bolt", f"the leaning {m} bolt",
                       f"the lying {m} bolt", f"the {m} bolt lying on the table", "the bolt standing on the table",
                       f"the {m} bolt leaning against the fixture", "the longer bolt" if s == 30 else "the shorter bolt",
                       f"the {m} bolt", "the bolt"])
    v2 = rnd.choice(["insert", "push", "drop", "slide", "thread", "put", "pass", "feed", "guide", "lower",
                     "slot", "fit", "place", "seat", "drive", "stand", "set"])
    thr = rnd.choice(["through it", "through the washer", "through the washer into the bore", "down through it",
                      "through its centre", "through the washer and into the bore", "through the hole in the washer",
                      "through the middle of the washer", "into the bore through the washer", "through the ring",
                      "through it into the bore", "through it", "through the spacer", "through the washer's hole"])
    tail = rnd.choice(["", "", "", " so it stands upright", " so the bolt stands upright in the bore", ", head up",
                       " until it is seated", ", keeping it vertical", " so that it is standing in the bore",
                       " until the head rests on the washer", " all the way down"])
    a = f"{v1.lower()} {washer} {p1} {bore}"
    b = f"{v2} {bolt} {thr}{tail}"
    form = rnd.randrange(9)
    if form == 0:
        core = f"{a}, then {b}"
    elif form == 1:
        core = f"{a}. Then {b}"
    elif form == 2:
        core = f"{a} and then {b}"
    elif form == 3:
        core = f"{a} and {b}"
    elif form == 4:
        core = f"first {a}, then {b}"
    elif form == 5:
        ing = {"insert": "inserting", "push": "pushing", "drop": "dropping", "slide": "sliding",
               "thread": "threading", "put": "putting", "pass": "passing", "feed": "feeding", "guide": "guiding",
               "lower": "lowering", "slot": "slotting", "fit": "fitting", "place": "placing", "seat": "seating",
               "drive": "driving", "stand": "standing", "set": "setting"}[v2]
        core = f"before {ing} {bolt} {thr}, {a}"
    elif form == 6:
        core = f"{a}; then {b}"
    elif form == 7:
        core = f"once {washer} is {p1} {bore}, {b}"
    else:
        core = f"{a}. Next, {b}"
    pol = rnd.choice(POLITE)
    text = pol + core + rnd.choice(DECOY_NOTES)
    if rnd.random() < 0.08:
        text = "Could you " + core + "?"
    return _typo(_finish(text), rnd, 0.12)


def gen_ring(rnd: random.Random) -> str:
    s = rnd.choice([24, 30])
    m = _mm(s, rnd)
    washer = rnd.choice(WASHERS)
    v = rnd.choice(["Place", "Put", "Drop", "Slide", "Slip", "Thread", "Lower", "Fit", "Set", "Move", "Hang",
                    "Loop", "Guide", "Seat"])
    p = rnd.choice(["around", "onto", "over", "on", "down onto", "down over", "on top of", "around", "onto"])
    bolt = rnd.choice([f"the standing {m} bolt", f"the upright {m} bolt", f"the vertical {m} bolt",
                       f"the {m} bolt standing in the fixture", f"the {m} bolt that stands upright",
                       "the standing bolt", f"the {m} bolt", f"the {m} bolt standing on its head",
                       f"the shank of the standing {m} bolt", f"the standing {m} screw", f"the upright {m} hex bolt",
                       f"the {m} bolt that is standing", f"the standing M{s}x{LEN[s]} bolt",
                       f"the {m} bolt standing on the table"])
    tail = rnd.choice(["", "", "", " so it rests on the head", " so it encircles the shank",
                       " and let it slide down", " until it sits on the head", " so that it slides down to the head"])
    form = rnd.randrange(4)
    if form == 0:
        core = f"{v.lower()} {washer} {p} {bolt}{tail}"
    elif form == 1:
        core = f"pick up {washer} and {v.lower()} it {p} {bolt}{tail}"
    elif form == 2:
        core = f"{rnd.choice(['around', 'onto', 'over', 'on'])} {bolt}, {v.lower()} {washer}"
    else:
        core = f"{v.lower()} {washer} {p} {bolt}{tail}"
    text = rnd.choice(POLITE) + core + rnd.choice(DECOY_NOTES)
    return _typo(_finish(text), rnd, 0.12)


def gen_stand(rnd: random.Random) -> str:
    s = rnd.choice([16, 24, 30])
    m = _mm(s, rnd)
    bolt = rnd.choice([f"the {m} bolt", f"the {m} screw", f"the M{s}x{LEN[s]} bolt", f"the bolt m{s}x{LEN[s]}",
                       f"the {m} hex bolt", f"the {m} fastener", f"the {m} bolt", "the bolt"])
    tray = rnd.choice(["the tray", "the tray", "the bin", "the box", "the container", "the parts tray",
                       "the catch tray", "the tray"])
    pose = rnd.choice(["on its head", "upright", "head down", "head-down", "vertically", "standing up",
                       "upright on its head", "on its head", "standing on its head", "head first", "upside down",
                       "with its head down", "with the head at the bottom", "shank up", "with its shank pointing up"])
    into = rnd.choice(["inside", "in", "into", "in", "within"])
    v = rnd.choice(["Stand", "Place", "Put", "Set", "Position", "Balance", "Rest", "Stand", "Leave", "Get"])
    form = rnd.randrange(7)
    if form == 0:
        core = f"{v.lower()} {bolt} {pose} {into} {tray}"
    elif form == 1:
        core = f"{v.lower()} {bolt} {into} {tray} {pose}"
    elif form == 2:
        core = f"{v.lower()} {bolt} {into} {tray} so it stands {rnd.choice(['on its head', 'upright'])}"
    elif form == 3:
        core = f"{into} {tray}, stand {bolt} {pose}"
    elif form == 4:
        core = f"move {bolt} to {tray} and stand it {pose}"
    elif form == 5:
        core = f"{bolt} should stand {pose} {into} {tray}"
    else:
        core = f"stand {bolt} up {into} {tray}"
    text = rnd.choice(POLITE) + core + rnd.choice(DECOY_NOTES)
    return _typo(_finish(text), rnd, 0.12)


def _bolt_hole(rnd, s):
    m = _mm(s, rnd)
    bolt = rnd.choice([f"the {m} bolt", f"the {m} screw", f"the {m} hex bolt", f"the M{s}x{LEN[s]} bolt",
                       f"the {m} fastener", f"the {m} bolt"])
    hole = rnd.choice(["its bore", "its matching bore", "its hole", "the matching hole", f"the {m} bore",
                       f"the {m} hole", "its matching hole", "the bore that matches it", f"the {m} opening",
                       "its socket", "its bore"])
    v = rnd.choice(["insert", "put", "push", "slide", "drop", "place", "fit", "seat", "slot", "lower"])
    return f"{v} {bolt} into {hole}", bolt


def _nut_pocket(rnd, n):
    m = _mm(n, rnd)
    nut = rnd.choice([f"the {m} nut", f"the {m} hex nut", f"the nut m{n}", f"the {m} nut"])
    pocket = rnd.choice(["its pocket", "its matching pocket", "its hex pocket", "the matching hex pocket",
                         f"the {m} pocket", "its recess", "the hex recess that fits it", "its matching hex recess",
                         "its pocket"])
    v = rnd.choice(["seat", "put", "place", "drop", "press", "set", "insert", "fit", "seat"])
    return f"{v} {nut} in {pocket}"


def gen_pair(rnd: random.Random, nut_sizes=(24, 30)) -> str:
    b, n = rnd.choice([16, 24, 30]), rnd.choice(nut_sizes)
    bh, _ = _bolt_hole(rnd, b)
    np_ = _nut_pocket(rnd, n)
    form = rnd.randrange(6)
    core = [f"{bh} and {np_}", f"{bh}, then {np_}", f"{np_}, then {bh}", f"first {np_}, then {bh}",
            f"{bh}. Then {np_}", f"{np_} and {bh}"][form]
    text = rnd.choice(POLITE) + core + rnd.choice(DECOY_NOTES[:6])
    return _typo(_finish(text), rnd, 0.1)


def gen_bore(rnd: random.Random) -> str:
    bh, _ = _bolt_hole(rnd, rnd.choice([16, 24, 30]))
    return _typo(_finish(rnd.choice(POLITE) + bh + rnd.choice(DECOY_NOTES)), rnd, 0.1)


def gen_pocket(rnd: random.Random, sizes=(24, 30)) -> str:
    return _typo(_finish(rnd.choice(POLITE) + _nut_pocket(rnd, rnd.choice(sizes)) + rnd.choice(DECOY_NOTES)), rnd, 0.1)


def gen_tray(rnd: random.Random) -> str:
    kind = rnd.choice(["bolt", "bolt", "nut", "washer"])
    if kind == "bolt":
        s = rnd.choice([16, 24, 30])
        part = rnd.choice([f"the bolt m{s}x{LEN[s]}", f"the M{s} bolt", f"the {_mm(s, rnd)} screw", "the bolt",
                           f"the standing M{s} bolt", f"the leaning M{s} bolt", f"the lying M{s} bolt",
                           f"the M{s} bolt lying on its side", f"the M{s} bolt that is leaning on the fixture",
                           f"the M{s} hex bolt"])
    elif kind == "nut":
        s = rnd.choice([24, 30, 36])
        part = rnd.choice([f"the nut m{s}", f"the M{s} nut", f"the {_mm(s, rnd)} hex nut",
                           f"the M{s} nut standing on its edge", f"the M{s} nut lying flat", "the nut"])
    else:
        part = rnd.choice(["the washer m33", "the M33 washer", "the washer", "the flat washer", "the 33 mm washer"])
    tray = rnd.choice(["the tray", "the tray", "the bin", "the box", "the container", "the parts tray"])
    v = rnd.choice(["Place", "Put", "Drop", "Move", "Transfer", "Deposit", "Pick up and place", "Set", "Lay"])
    prep = rnd.choice(["in", "into", "inside", "in", "to"])
    form = rnd.randrange(3)
    core = [f"{v.lower()} {part} {prep} {tray}", f"pick up {part} and put it {prep} {tray}",
            f"{part} goes {prep} {tray}"][form]
    return _typo(_finish(rnd.choice(POLITE) + core + rnd.choice(DECOY_NOTES)), rnd, 0.1)


def gen_fixture(rnd: random.Random) -> str:
    bolt = rnd.choice(["the smaller bolt", "the shorter bolt", "the smaller of the two bolts", "the bolt nearer the tray",
                       "the thinner bolt", "the small bolt"])
    hole = rnd.choice(["the hole that matches its size", "its matching hole", "its hole", "the matching bore",
                       "the bore that fits it"])
    nut = rnd.choice(["the nut", "the hex nut", "the nut"])
    pocket = rnd.choice(["the hex pocket that matches its size", "its matching hex pocket", "its hex pocket",
                         "its pocket", "the matching pocket"])
    form = rnd.randrange(3)
    core = [f"insert {bolt} into {hole}, then seat {nut} in {pocket}",
            f"put {bolt} in {hole} and {nut} in {pocket}",
            f"seat {nut} in {pocket} and {bolt} in {hole}"][form]
    return _typo(_finish(rnd.choice(POLITE) + core), rnd, 0.1)


GEN = {"stack": (gen_stack, 400), "ring": (gen_ring, 300), "stand": (gen_stand, 300),
       "pair": (gen_pair, 250), "m36": (lambda r: gen_pair(r, (36,)) if r.random() < 0.7 else gen_pocket(r, (36,)), 150),
       "bore": (gen_bore, 150), "pocket": (gen_pocket, 150), "tray": (gen_tray, 250), "fixture": (gen_fixture, 150)}


def gen_items(seed: int = 0) -> list[dict]:
    out, seen = [], set()
    for fam, (fn, n) in GEN.items():
        rnd = random.Random(f"{seed}:{fam}")
        tries = 0
        while sum(1 for x in out if x["family"] == fam) < n and tries < n * 20:
            tries += 1
            t = fn(rnd)
            if t in seen:
                continue
            seen.add(t)
            out.append({"text": t, "family": fam, "src": "gen"})
    return out


# ------------------------------------------------------------------------------------- router simulations
def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "policy"
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


PARSER = {}


def load_parser(folder: str):
    """parse_goals from another tree's policy/rc_v1/{instructions,instruction_words}.py (the base parser)."""
    spec = importlib.util.spec_from_file_location("policy._base_parser", Path(folder) / "__init__.py",
                                                  submodule_search_locations=[folder])
    pkg = importlib.util.module_from_spec(spec)
    sys.modules["policy._base_parser"] = pkg
    spec.loader.exec_module(pkg)
    import importlib as il
    return il.import_module("policy._base_parser.instructions").parse_goals


def lean_runs_stack(text: str, ring_branch: bool = True) -> tuple[bool, str]:
    """Whether lean_stack, given this instruction, runs its stack plan (else its inner rc_v1 path or a crash).
    Its CombinedPolicy.act sends is_ring() instructions to self.ring (None in the router: a crash, rc_v1 takes
    over); its _act runs the stack survey only for washer(hole) + bolt(on washer, hole) after supported() and a
    _stack_size in (24, 30) (unnamed sizes come from its goal-view model: counted as fine here)."""
    from policy.rc_v1.instructions import parse_goals
    from policy.rc_v1.policy import supported
    from policy.ring_act.astra_act_ring.instruction import is_ring
    parse_goals = PARSER.get("now") or parse_goals
    if ring_branch and is_ring(text):
        return False, "is_ring() true: CombinedPolicy hands it to a ring policy the router did not load"
    goals = [g for g in parse_goals(text) if supported(g)]
    if not (len(goals) == 2 and goals[0]["shape"] == "washer" and goals[0]["seat"] == "hole"
            and goals[1]["shape"] == "bolt" and goals[1].get("on") == "washer"):
        return False, "its own parse check fails"
    washer, bolt = goals
    sizes = {v for v in (washer.get("seat_mm"), bolt.get("seat_mm"), bolt.get("size_mm")) if v is not None}
    if len(sizes) > 1:
        return False, f"_stack_size: sizes disagree {sorted(sizes)}"
    if sizes and next(iter(sizes)) not in (24, 30):
        return False, f"_stack_size: {sizes}"
    return True, ""


class _Delegate:
    def __init__(self, accepts):
        self.accepts = accepts


def owner_fn(router_mod, use_evidence: bool):
    """owner(instruction) -> (family, owner) as RouterPolicy.owner does, with lean_stack loaded."""
    from policy.rc_v1.instructions import parse_goals
    parse_goals = PARSER.get("now") or parse_goals

    def lean_accepts(instruction):
        g = parse_goals(instruction)
        return (len(g) == 2 and g[0]["shape"] == "washer" and g[0].get("seat") == "hole"
                and g[1]["shape"] == "bolt" and g[1].get("on") == "washer")

    class Fake:
        routes = router_mod.routes()
        delegates = {"lean_stack": _Delegate(lean_accepts), "ring_act": _Delegate(None),
                     "pocket_act": _Delegate(None), "stack_goal": _Delegate(lean_accepts)}

    fake = Fake()
    if hasattr(router_mod.RouterPolicy, "owner") and not use_evidence and router_mod.__name__ == "policy.router":
        return lambda text: router_mod.RouterPolicy.owner(fake, text)

    def owner(text):
        fam = router_mod.family(text)
        for name in fake.routes.get(fam, ("rc_v1",)):
            if name == "rc_v1":
                return fam, "rc_v1"
            d = fake.delegates.get(name)
            if d is None:
                continue
            if use_evidence and router_mod.specialist_evidence(name, text) is not None:
                continue
            if d.accepts is None or d.accepts(text):
                return fam, name
        return fam, "rc_v1"
    return owner


def evaluate(items, owner, family_fn, fine: bool, ring_branch: bool = True):
    rows = []
    for it in items:
        fam, own = owner(it["text"])
        true = it["family"]
        true_cmp = true if fine else COARSE.get(true, true)
        runs_stack = own == "lean_stack" and lean_runs_stack(it["text"], ring_branch)[0]
        want_spec = true == "stack"
        got_spec = runs_stack
        cost = 0.0
        if want_spec and not got_spec:
            cost = SCORE_SPECIALIST["stack"] - SCORE_RC["stack"]
        elif got_spec and not want_spec:
            cost = SCORE_RC.get(true, 0.0)
        rows.append({**it, "pred": fam, "owner": own, "stack_plan": runs_stack,
                     "fam_ok": fam == true_cmp, "owner_ok": want_spec == got_spec, "cost": cost})
    return rows


def table(rows, title):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["family"]].append(r)
    print(f"\n{title}")
    print(f"  {'family':8s} {'n':>5s} {'family acc':>10s} {'owner acc':>10s} {'misroutes':>9s} {'pts/ep lost':>11s}")
    tot = [0, 0, 0, 0, 0.0]
    for fam in sorted(by):
        rs = by[fam]
        n, fa, oa = len(rs), sum(r["fam_ok"] for r in rs), sum(r["owner_ok"] for r in rs)
        cost = sum(r["cost"] for r in rs)
        tot[0] += n; tot[1] += fa; tot[2] += oa; tot[3] += n - oa; tot[4] += cost
        print(f"  {fam:8s} {n:5d} {100 * fa / n:9.1f}% {100 * oa / n:9.1f}% {n - oa:9d} {cost / n:11.2f}")
    print(f"  {'all':8s} {tot[0]:5d} {100 * tot[1] / tot[0]:9.1f}% {100 * tot[2] / tot[0]:9.1f}% {tot[3]:9d} "
          f"{tot[4] / tot[0]:11.2f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", default="")
    ap.add_argument("--show-misses", type=int, default=0)
    ap.add_argument("--variants", default="old,buildA,new")
    ap.add_argument("--sources", default="pack,cases,gen,heldout,probe")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    items = []
    if "pack" in args.sources:
        items += pack_items()
    if "cases" in args.sources:
        items += case_items()
    if "gen" in args.sources:
        items += gen_items(args.seed)
    if "heldout" in args.sources:
        items += heldout_items()
    if "probe" in args.sources:
        items += probe_items()
    print(f"{len(items)} instructions: " + ", ".join(f"{k} {v}" for k, v in
                                                    sorted(collections.Counter(i['family'] for i in items).items())))
    import policy.router as new_router
    variants = {}
    for v in args.variants.split(","):
        if v == "new":
            variants[v] = (new_router, False, hasattr(new_router, "FINE_FAMILIES"))
        elif v == "buildA":
            variants[v] = (_load_module("policy._router_buildA", Path(os.environ.get(
                "RC_BUILDA_ROUTER", "/private/tmp/router_buildA.py"))), True, False)
        elif v == "old":
            variants[v] = (_load_module("policy._router_old", Path(os.environ.get(
                "RC_OLD_ROUTER", "/private/tmp/router_old.py"))), False, False)
    base_parser = load_parser(os.environ["RC_BASE_PARSER"]) if os.environ.get("RC_BASE_PARSER") else None
    if base_parser is not None:   # the routers as they were, with the base tree's parser
        for v in list(variants):
            if v != "new":
                variants[v + "+baseparser"] = variants[v] + (base_parser,)
    dump = {}
    for v, spec in variants.items():
        mod, ev, fine = spec[:3]
        PARSER["now"] = spec[3] if len(spec) > 3 else None
        own_parse = getattr(mod, "parse_goals", None)
        if PARSER["now"] is not None:
            mod.parse_goals = PARSER["now"]
        ring_branch = "CombinedPolicy.act without its is_ring" not in Path(mod.__file__).read_text()
        rows = evaluate(items, owner_fn(mod, ev), mod.family, fine, ring_branch)
        for src in ("pack", "cases", "gen", "heldout", "probe"):
            sub = [r for r in rows if r["src"].startswith(src)]
            if sub:
                table(sub, f"[{v}] source={src}")
        table(rows, f"[{v}] ALL sources")
        dump[v] = rows
        if own_parse is not None:
            mod.parse_goals = own_parse
        if args.show_misses:
            miss = [r for r in rows if not r["owner_ok"]]
            print(f"  owner misses ({len(miss)}):")
            for r in miss[:args.show_misses]:
                why = lean_runs_stack(r["text"], ring_branch)[1] if r["owner"] == "lean_stack" else ""
                print(f"    [{r['family']}->{r['pred']}/{r['owner']}] {r['text']}  {why}")
            fmiss = [r for r in rows if not r["fam_ok"] and r["owner_ok"]]
            print(f"  family-only misses ({len(fmiss)}), first {args.show_misses}:")
            for r in fmiss[:args.show_misses]:
                print(f"    [{r['family']}->{r['pred']}] {r['text']}")
    if args.dump:
        Path(args.dump).write_text(json.dumps(dump, indent=1))


if __name__ == "__main__":
    main()
