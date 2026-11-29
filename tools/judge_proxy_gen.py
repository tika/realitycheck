"""Judge-proxy suite: generate the episode list (one engine task JSON per episode) for tools/judge_proxy_modal.py.

    ~/Desktop/hackathons/rc-venv/bin/python tools/judge_proxy_gen.py [--check-only]

Writes tools/judge_proxy/tasks/<task_id>.json and tools/judge_proxy/episodes.json, then validates every file
with the engine's own loader (rc_engine.tasks.tabletop.load_task_file; a parse, no simulation).

Six proxy tasks, one per judged task (judged total = (tray + fixture + 1.5 x (h1 + h2 + h3 + h4)) / 8):

  tray     bolt_to_tray (engine JSON as is; even seeds the M30 bolt, odd the M33 washer)
  fixture  bolt_and_nut_to_fixture (engine JSON as is)
  stack    h1 (inferred): washer over a hole, then a bolt through it
  stand    h2 (inferred): a bolt standing on its head in the tray
  ring     h3 (inferred): the washer onto a bolt standing on its head
  pair     h4 (inferred): a bolt into its hole and a nut into its hex pocket

Every episode is played on the wide eval profile (rc-data/wide_profile/profiles/eval.json: fixture +-6 cm / +-35
deg, camera +-5 cm / +-3 deg, light, 4 rooms, up to 3 clutter parts touching), as the judge varies the public
tasks' scenes too. Every episode carries ONE phrasing, fixed in its own task JSON (so the played wording is the
same for every tree): for the public tasks a mix of the engine's public pool and novel organiser-style
phrasings; for the hidden-type tasks phrasings drawn from the blind wording set (scratchpad
blind_wordings.json; not committed: the generator reads RC_JP_BLIND, default ~/Desktop/hackathons/rc-data/judge_proxy/; blind_wordings_2.json is held out and
never read). Each blind phrasing gets a scene it is unambiguous in: a size named -> that bolt / nut, with a
second one of another size; a size rule (larger / longer / smaller / shorter) -> two of a kind with the target
on the right side of the rule; a pose ('the leaning bolt', 'lying on its side', 'standing on a flat') -> that
part in that pose and the other one not; a bare 'the bolt' / 'the nut' -> only one of its kind. Phrasings that
name a position ('nearer the tray / robot') or describe a different task (stand-then-ring, two standing bolts)
are skipped. Layouts alternate between the team's practice pads (rc-data/practice_tasks: R1-R4, jitter
1.7 cm, spawn_swap) and off-pad layouts from the domain sweep designs (origin/natalie/domain-sweep
reports/domain_sweep/designs/design_v1.json, engine-run there): ring and stack mostly off-pad (the judges'
ring scenes defeat the pad-trained ring ACT, #148 hidden 3 = 0.07).

Pools (episode field 'pool'; 101 episodes): 'core' (68: tray 8, fixture 12, 12 per hidden-type task), 'direct'
(10 more stack episodes: every direct washer-first phrasing the core draw left out) and 'pad2' (23 more scenes
on the practice pads: 5 stack, 6 each stand / ring / pair). Keys of earlier pools never change when a pool is
added, so finished runs stay comparable (add a pool to a finished run with RC_JP_KEYS).
Designs (tools/judge_proxy_report.py DESIGNS): 'core' = the core pool, plain means; 'judge' = the design
calibrated on the judged #148 / #159 / #174 / #187 rows: stack = the routed phrasings on the pads, ring = the
core pool (mostly off-pad), stand = every stand episode, pair = the pads with nut poses weighted to P2's 7:3 (the
reasons are in DESIGNS; tools/judge_proxy_calibrate.py scores the alternatives).

Episode row: {key, task (tray|fixture|stack|stand|ring|pair), task_id, seed, instruction, layout (pad|offpad),
wording_kind (+direct/complex for stack, +1nut/2nuts for pair), source (public|novel|blind), pool}.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE / "judge_proxy"
TASK_DIR = ROOT / "tasks"
ENGINE = Path("~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine").expanduser()
ENGINE_TASKS = ENGINE / "rc_engine" / "assets" / "tasks"
# The blind wording set is NOT in the repo (kept blind): a local copy, RC_JP_BLIND to point elsewhere.
BLIND = Path(os.path.expanduser(os.environ.get("RC_JP_BLIND", "~/Desktop/hackathons/rc-data/judge_proxy/blind_wordings.json")))
DESIGN = ROOT / "design_v1_layouts.json"

N = {"tray": 8, "fixture": 12, "stack": 12, "stand": 12, "ring": 12, "pair": 12}
SEED0 = {"tray": 41000, "fixture": 42000, "stack": 43000, "stand": 44000, "ring": 45000, "pair": 46000}
OFFPAD_SHARE = {"stack": 0.75, "ring": 0.83, "stand": 0.5, "pair": 0.5}

BOLTS = {16: "bolt_m16x50", 24: "bolt_m24x70", 30: "bolt_m30x100"}
BOLT_LEN = {16: "M16x50", 24: "M24x70", 30: "M30×100"}
NUTS = {24: "nut_m24", 30: "nut_m30", 36: "nut_m36"}
BORES = ["bore_m16", "bore_m24", "bore_m30"]
HEXES = ["hex_m24", "hex_m30", "hex_m36"]
R1, R2, R3, R4 = [0.69, -0.17], [0.67, -0.36], [0.88, -0.16], [0.88, -0.36]
JIT = [0.017, 0.017]
CL_MIXED = [{"part": "washer_m12"}, {"part": "nut_m16"}, {"part": "washer_m20"}]
CL_NUTS = [{"part": "nut_m12"}, {"part": "nut_m16"}, {"part": "nut_m20"}]
CL_WASHERS = [{"part": "washer_m12"}, {"part": "washer_m16"}, {"part": "washer_m20"}]

# ------------------------------------------------------------------ public tasks: phrasings
TRAY_BOLT_NOVEL = [
    "Put the M30×100 bolt in the tray. It can lie on its side.",
    "Carry the M30 bolt over to the tray. Leave the other parts where they are.",
    "Set the 30 mm bolt down in the tray.",
    "Move the bolt into the tray. Ignore the small nuts.",
]
TRAY_WASHER_NOVEL = [
    "Put the M33 washer in the tray.",
    "Drop the washer into the tray. Ignore the small nuts.",
    "Carry the washer over to the tray and let go of it there.",
    "Set the M33 washer down in the tray. Leave the other parts where they are.",
]
FIXTURE_NOVEL = [   # blind 'pair' templates rewritten for P2's parts (M16 bolt, M24 decoy bolt, M30 nut)
    "Insert the M16 bolt into its matching hole, then seat the M30 nut in its matching hex pocket.",
    "Put the smaller bolt in the hole that matches its size and the nut in the hex pocket that matches its size.",
    "Place the 16 mm bolt in the 16 mm hole and the 30 mm nut in the 30 mm hex pocket.",
    "Seat the nut in its matching hex pocket and the shorter bolt in its matching hole.",
    "Seat the M30 nut in its hex pocket, then insert the M16 bolt into its hole.",
    "Insert the smaller of the two bolts into the hole that fits it, and seat the nut flat in the pocket that fits it. Leave the other bolt on the table.",
    "Put the M16x50 bolt into its hole and the M30 nut into its hex pocket.",
    "Insert the smaller bolt into its matching hole, then seat the nut in its matching hex pocket. Ignore the small washers.",
]


# Stack phrasings in the direct washer-first form (washer over a named hole first, then the bolt 'through the
# washer / through it'; no 'the hole that matches / fits / for the bolt'). The judged #159 stack (77.92 under a
# words-only router whose rc_v1 fallback scored 19.8 on the same starts in #148) needs >= 3 of 4 judged stack
# phrasings to reach the stack specialist, which only 8 of the 30 blind stack phrasings do; the direct ones
# are the closer style (pool 'direct': all of them, on top of the core 12).
STACK_DIRECT = re.compile(r"^(?:first |washer first, then bolt: )?\w+ the washer\b(?!.*\b(?:matches|fits|for) the\b)"
                          r"[^.;:]*\bhole\b.*\bbolt\b.*\bthrough (?:the washer|it)\b", re.I)


# The 8 blind stack phrasings that the judged trees' words-only router (family() in 58fc8df / 7f926c0 / 267b447 /
# fa7a341, identical there) sends to the stack family: `python3 tools/judge_proxy_routes.py <7f926c0 tree>
# --all-blind`. Tagged '+routed': the judged #159 stack needs the judges' own stack phrasings to route like these.
STACK_ROUTED_JUDGED = (
    "Place the washer over the M30 hole, then insert the M30 bolt through the washer into the h",
    "Set the washer down over the 30 mm hole. Then insert the 30 mm bolt through the washer.",
    "First place the washer flat over the bolt's matching hole, then insert the bolt through th",
    "Drop the washer over the 24 mm hole, then fit the 24 mm bolt through the washer into the h",
    "Put the washer flat on the fixture over the M30 hole. Then stand the M30 bolt in that hole",
    "Put the washer over the M30 hole first. Next, insert the M30 bolt through the washer so it",
    "Place the washer flat over the M24 hole and insert the M24 bolt through it. The washer sho",
    "Place the washer over the 30 mm hole and then the 30 mm bolt through the washer into the s",
)


def h(s: str) -> int:
    return zlib.crc32(s.encode())


def pick(seq, key: str):
    return seq[h(key) % len(seq)]


# ------------------------------------------------------------------ blind phrasing -> scene constraints
SIZE_TOK = r"(?:M(?P<m>16|24|30|33|36)(?:\s*(?:x|×)\s*\d+)?|(?P<mm>16|24|30|33|36)\s*mm)"


def refs(text: str, kind: str) -> list[dict]:
    """Every reference to a part of `kind` (bolt|nut|washer) in the phrasing: {size, rule, pose, pos, bare}."""
    t = text.replace("’", "'")
    out = []
    for m in re.finditer(rf"\b(?:the|a|its|that|both)\s+((?:[\w×-]+\s+){{0,4}}?)({kind}s?)\b(?P<tail>[^.,;:]*)", t, re.I):
        pre, tail = m.group(1).lower(), m.group("tail").lower()
        r = {"text": m.group(0)}
        sm = re.search(SIZE_TOK, m.group(1), re.I)
        if sm:
            r["size"] = int(sm.group("m") or sm.group("mm"))
        two = re.match(r"(larger|smaller|longer|shorter) of the two\s+$", pre)
        if two:   # 'the smaller of the two bolts': one part of a pair, by a size rule
            r["rule"] = "large" if two.group(1) in ("larger", "longer") else "small"
            out.append(r)
            continue
        if re.search(r"\b(larger|largest|longer|longest|bigger)\b", pre):
            r["rule"] = "large"
        if re.search(r"\b(smaller|smallest|shorter|shortest)\b", pre):
            r["rule"] = "small"
        if "leaning" in pre:
            r["pose"] = "leaning"
        if re.match(r"\s*(?:that is |that's )?lying on its side", tail):
            r["pose"] = "lying"
        if re.match(r"\s*standing on a flat", tail):
            r["pose"] = "on_edge"
        elif re.match(r"\s*(?:that is |that's |which is |, which is )?(?:standing|that stands)", tail) or re.search(r"\b(standing|upright)\b", pre):
            r["pose"] = "standing"
        if re.search(r"(nearer|closer to|nearest) the (tray|robot)", tail):
            r["pos"] = True
        if m.group(2).lower().endswith("s"):
            r["plural"] = True
        out.append(r)
    return out


def classify(fam: str, text: str) -> dict | None:
    """The scene a blind phrasing of family `fam` needs, or None (skipped: position words, another task)."""
    low = text.lower()
    if re.search(r"nearer|closer to|nearest", low):
        return None
    if fam == "ring" and re.search(r"\bstand (the|it)\b|first stand|stand the", low):
        return None   # stand-then-ring: a different (two-goal) task
    if "both" in low or "two nuts" in low and fam != "pair":
        return None
    b = [r for r in refs(text, "bolt") if not r.get("plural")]
    n = [r for r in refs(text, "nut") if not r.get("plural")]
    if "leave the other bolt" in low or "leave the other bolts" in low or "leave the bolts" in low:
        need_two_bolts = True
    else:
        need_two_bolts = False

    def merge(rs):
        c = {}
        for r in rs:
            for k in ("size", "rule", "pose"):
                if k in r:
                    c[k] = r[k]
        return c

    bc, nc = merge(b), merge(n)
    if bc.get("size") in (33, 36):
        return None
    if nc.get("size") in (16, 33):
        return None
    return {"bolt": bc, "nut": nc, "two_bolts": need_two_bolts or bool(bc.get("size") or bc.get("rule") or bc.get("pose")),
            "two_nuts": bool(nc.get("rule")) or ("of the two nuts" in low),
            "kind": wording_kind(bc, nc)}


def wording_kind(bc: dict, nc: dict) -> str:
    ks = []
    for c in (bc, nc):
        if c.get("rule"):
            ks.append("rule")
        elif c.get("size"):
            ks.append("size")
        elif c.get("pose"):
            ks.append("pose")
        elif c:
            ks.append("bare")
    return "+".join(ks) if ks else "bare"


def bolt_sizes(c: dict, fam: str, key: str, two: bool) -> tuple[int, int | None]:
    """(target size, other bolt size or None) satisfying constraints c."""
    allowed = (24, 30) if fam in ("stack", "ring") else (16, 24, 30)
    rule = c.get("rule")
    if c.get("size"):
        s = c["size"]
        others = [o for o in (16, 24, 30) if o != s]
        return s, (pick(others, key + "o") if two else None)
    if rule == "large":
        opts = [(s, o) for s in allowed for o in (16, 24, 30) if o < s]
        return pick(opts, key + "r")
    if rule == "small":
        opts = [(s, o) for s in allowed for o in (16, 24, 30) if o > s]
        return pick(opts, key + "r")
    s = pick(list(allowed), key + "s")
    return s, (pick([o for o in (16, 24, 30) if o != s], key + "o") if two else None)


def nut_sizes(c: dict, key: str, two: bool) -> tuple[int, int | None]:
    rule = c.get("rule")
    if c.get("size"):
        s = c["size"]
        return s, (pick([o for o in (24, 30, 36) if o != s], key + "no") if two else None)
    if rule == "large":
        return pick([(30, 24), (36, 24), (36, 30)], key + "nr")
    if rule == "small":
        return pick([(24, 30), (24, 36), (30, 36)], key + "nr")
    s = pick([24, 30, 36], key + "ns")
    return s, (pick([o for o in (24, 30, 36) if o != s], key + "no") if two else None)


def spawn(pid, kit, xy, pose, jit=JIT, yaw=90):
    return {"id": pid, "part": kit, "spawn": {"xy": [round(float(v), 4) for v in xy], "jitter": list(jit),
                                               "yaw_jitter_deg": yaw, "pose": pose}}


def bolt_pose(c: dict, key: str, fam: str):
    if c.get("pose"):
        return c["pose"]
    if fam == "ring":
        return "standing"
    return {"lying": 2, "leaning": 1, "standing": 1}


def other_pose(target_pose):
    if target_pose == "lying":
        return "standing"
    return "lying"


# ------------------------------------------------------------------ hidden-type scenes
def design_layouts() -> dict[str, list[list]]:
    """Off-pad xy sets per family from the domain sweep design: lists of [xy_part0, xy_part1, xy_part2]."""
    d = json.loads(DESIGN.read_text())
    out: dict[str, list] = {}
    for e in d["episodes"]:
        fam = {"pair_any": "pair", "pair_bn": "pair", "pair_nb": "pair"}.get(e["family"], e["family"])
        if fam in ("stack", "stand", "ring", "pair") and e["zone"] != "nominal":
            xy = {p["id"]: p["spawn"]["xy"] for p in e["task"]["parts"]}
            kit = {p["id"]: p["part"] for p in e["task"]["parts"]}
            out.setdefault(fam, []).append({"zone": e["zone"], "xy": xy, "kit": kit})
    return out


def scene(fam: str, text: str, c: dict, key: str, offpad: dict | None) -> dict:
    """Task JSON body (no task_id / instruction) for one blind phrasing."""
    ts, os_ = bolt_sizes(c["bolt"], fam, key, c["two_bolts"])   # a bare 'the bolt': the only bolt on the table
    tpose = bolt_pose(c["bolt"], key, fam)
    opose = other_pose(tpose) if isinstance(tpose, str) and c["bolt"].get("pose") else "lying"
    xy = (offpad or {}).get("xy", {})
    jit = [0.01, 0.01] if offpad else JIT
    parts, goals, decoys = [], [], []
    a = xy.get("small_bolt", R1)
    b = xy.get("other_bolt", R2)
    w = xy.get("washer", R3)
    nxy = xy.get("nut", R3)
    parts.append(spawn("small_bolt", BOLTS[ts], a, tpose, jit))
    if os_:
        parts.append(spawn("other_bolt", BOLTS[os_], b, opose, jit))
    if fam == "stand":
        goals = [{"part": "small_bolt", "seat": "tray", "pose": "standing"}]
        if os_:
            decoys = [{"part": "other_bolt", "not_in": ["tray"]}]
        clutter = CL_MIXED
    elif fam == "stack":
        parts.append(spawn("washer", "washer_m33", w, {"lying": 1}, jit))
        goals = [{"part": "washer", "seat": f"bore_m{ts}"}, {"part": "small_bolt", "seat": f"bore_m{ts}", "on": "washer"}]
        if os_:
            decoys = [{"part": "other_bolt", "not_in": BORES}]
        clutter = CL_NUTS
    elif fam == "ring":
        parts.append(spawn("washer", "washer_m33", w, {"lying": 1}, jit))
        goals = [{"part": "washer", "on": "small_bolt"}]
        if os_:
            decoys = [{"part": "other_bolt", "not_in": ["tray"]}]
        clutter = CL_NUTS
    else:  # pair
        ns, on = nut_sizes(c["nut"], key, c["two_nuts"])
        npose = c["nut"].get("pose") or {"lying": 1, "on_edge": 1}
        parts.append(spawn("nut", NUTS[ns], nxy, npose, jit))
        goals = [{"part": "small_bolt", "seat": f"bore_m{ts}"}, {"part": "nut", "seat": f"hex_m{ns}"}]
        if os_:
            decoys.append({"part": "other_bolt", "not_in": BORES})
        if on:
            parts.append(spawn("other_nut", NUTS[on], R4 if not offpad else [0.5, -0.3] if nxy != [0.5, -0.3] else [0.55, -0.4],
                               "lying" if npose == "on_edge" else "lying", jit))
            decoys.append({"part": "other_nut", "not_in": HEXES})
        clutter = CL_WASHERS
    body = {"kind": "tabletop", "visibility": "public", "parts": parts, "goals": goals, "ordered": fam == "stack",
            "clutter": clutter}
    if decoys:
        body["decoys"] = decoys
    if not offpad and len(parts) >= 2:   # spawn_swap needs two parts
        body["spawn_swap"] = True
    return body


def loads(doc: dict) -> bool:
    """True when the engine's loader accepts the task document (spawn regions clear of the fixture etc.)."""
    import tempfile
    sys.path.insert(0, str(ENGINE))
    from rc_engine.tasks.tabletop import load_task_file
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / f"{doc['task_id']}.json"
        f.write_text(json.dumps(doc))
        try:
            load_task_file(f, default_visibility="public")
            return True
        except Exception:  # noqa: BLE001
            return False


def blind_pool(fam: str) -> list[tuple[str, dict]]:
    rows = json.loads(BLIND.read_text())
    out = []
    for f, text in rows:
        if f != fam:
            continue
        c = classify(fam, text)
        if c is not None:
            out.append((text, c))
    return out


def build() -> list[dict]:
    eps: list[dict] = []
    # ---- public tasks: the engine JSONs as they are, one phrasing each
    tray = json.loads((ENGINE_TASKS / "bolt_to_tray.json").read_text())
    for i in range(N["tray"]):
        seed = SEED0["tray"] + i
        variant = seed % 2
        pub = tray["variants"][variant]["instructions"]
        novel = TRAY_BOLT_NOVEL if variant == 0 else TRAY_WASHER_NOVEL
        k = i // 2
        text, src = (pub[(3 * k + 1) % len(pub)], "public") if k % 2 == 0 else (novel[k // 2 % len(novel)], "novel")
        t = json.loads(json.dumps(tray))
        tid = f"jp_tray_{i:02d}"
        t["task_id"] = tid
        t.pop("wire_id", None)
        t["visibility"] = "public"
        t["variants"][variant]["instructions"] = [text]
        eps.append({"task": "tray", "task_id": tid, "seed": seed, "instruction": text, "layout": "engine",
                    "wording_kind": "bolt" if variant == 0 else "washer", "source": src, "doc": t})
    fx = json.loads((ENGINE_TASKS / "bolt_and_nut_to_fixture.json").read_text())
    pub = [p for p in fx["instructions"] if isinstance(p, str)]
    for i in range(N["fixture"]):
        seed = SEED0["fixture"] + i
        text, src = (pub[i // 2 % len(pub)], "public") if i % 2 == 0 else (FIXTURE_NOVEL[i // 2 % len(FIXTURE_NOVEL)], "novel")
        t = json.loads(json.dumps(fx))
        tid = f"jp_fixture_{i:02d}"
        t["task_id"] = tid
        t.pop("wire_id", None)
        t["visibility"] = "public"
        t.pop("instructions")
        t["instruction"] = text
        eps.append({"task": "fixture", "task_id": tid, "seed": seed, "instruction": text, "layout": "engine",
                    "wording_kind": "rule" if re.search(r"smaller|shorter", text) else "size", "source": src, "doc": t})
    # ---- hidden-type tasks: blind phrasings, each with a scene it is unambiguous in
    lay = design_layouts()
    for fam in ("stack", "stand", "ring", "pair"):
        pool = blind_pool(fam)
        # spread over wording kinds: round-robin over kinds, in a fixed shuffled order
        by_kind: dict[str, list] = {}
        for text, c in sorted(pool, key=lambda x: h(fam + x[0])):
            by_kind.setdefault(c["kind"], []).append((text, c))
        order = []
        while any(by_kind.values()):
            for k in sorted(by_kind, key=lambda k: -len(by_kind[k])):
                if by_kind[k]:
                    order.append(by_kind[k].pop(0))
        n_off = round(N[fam] * OFFPAD_SHARE[fam])
        offs = sorted(lay.get(fam, []), key=lambda e: h(fam + e["zone"] + json.dumps(e["xy"])))
        used_zones: list[str] = []
        core = [order[i % len(order)] for i in range(N[fam])]
        ext = []
        if fam == "stack":   # + every direct washer-first phrasing the core draw left out (pool 'direct')
            ext = [(t, c) for t, c in pool if STACK_DIRECT.search(t) and t not in {x[0] for x in core}]
        # pool 'pad2': more practice-pad scenes (the calibrated design scores the hidden-type tasks on the pads):
        # stack = the direct phrasings 'direct' put off the pads, now on them; the others = 6 phrasings the core
        # draw left out (round-robin over kinds), all on the pads
        if fam == "stack":
            pad2 = [x for j, x in enumerate(ext) if j % 2 == 1]
        else:
            rest = [x for x in order if x[0] not in {y[0] for y in core}] or order
            pad2 = [rest[j % len(rest)] for j in range(6)]
        n_core_ext = len(core) + len(ext)
        for i, (text, c) in enumerate(core + ext + pad2):
            key = f"{fam}{i}"
            off = None
            offpad = ((i * n_off) // N[fam] != ((i + 1) * n_off) // N[fam]) if i < N[fam] else \
                (i % 2 == 1 if i < n_core_ext else False)
            if offpad:
                # an off-pad layout whose fixture-hugging spots were sized for the same parts (the design moved
                # near_fixture / fixture_front spots per part size); least-used zone first
                for cand in sorted(offs, key=lambda e: used_zones.count(e["zone"])):
                    body = scene(fam, text, c, key, cand)
                    if cand["zone"] in ("near_fixture", "fixture_front") and any(
                            cand["kit"].get(p["id"]) not in (None, p["part"]) for p in body["parts"]):
                        continue
                    if not loads({"task_id": "jp_probe", **body, "instruction": text}):
                        continue   # e.g. a spot sized for a lying part, given a standing one
                    off = cand
                    break
                used_zones.append(off["zone"])
            body = scene(fam, text, c, key, off)
            tid = f"jp_{fam}_{i:02d}"
            t = {"task_id": tid, **body, "instruction": text}
            t = {k: t[k] for k in ("task_id", "kind", "visibility", "instruction", "parts", "goals", "ordered", "clutter")
                 + tuple(k for k in ("decoys", "spawn_swap") if k in t)}
            style = ("direct" if STACK_DIRECT.search(text) else "complex") if fam == "stack" else ""
            if fam == "stack" and text.startswith(STACK_ROUTED_JUDGED):
                style += "+routed"
            if fam == "pair":
                style = "2nuts" if any(p["id"] == "other_nut" for p in body["parts"]) else "1nut"
            eps.append({"task": fam, "task_id": tid, "seed": SEED0[fam] + i, "instruction": text,
                        "layout": f"offpad:{off['zone']}" if off else "pad",
                        "wording_kind": c["kind"] + (f"+{style}" if style else ""), "source": "blind",
                        "pool": "core" if i < N[fam] else "direct" if i < n_core_ext else "pad2", "doc": t})
    for e in eps:
        e["key"] = f"{e['task_id']}:{e['seed']}"
    return eps


def validate(eps: list[dict]) -> None:
    sys.path.insert(0, str(ENGINE))
    from rc_engine.tasks.tabletop import load_task_file  # the engine's own loader and checks
    bad = []
    for e in eps:
        try:
            t = load_task_file(TASK_DIR / f"{e['task_id']}.json", default_visibility="public")
            assert t.task_id == e["task_id"]
        except Exception as exc:  # noqa: BLE001
            bad.append(f"{e['task_id']}: {exc}")
    if bad:
        raise SystemExit("invalid tasks:\n  " + "\n  ".join(bad))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    eps = build()
    if not a.check_only:
        TASK_DIR.mkdir(parents=True, exist_ok=True)
        keep = {f"{e['task_id']}.json" for e in eps}
        for old in TASK_DIR.glob("jp_*.json"):
            if old.name not in keep:
                old.unlink()

        def put(path: Path, text: str) -> None:   # rewrite only on change (a synced Desktop copies rewritten files)
            if not path.exists() or path.read_text() != text:
                path.write_text(text)

        for e in eps:
            put(TASK_DIR / f"{e['task_id']}.json", json.dumps(e["doc"], indent=1) + "\n")
        put(ROOT / "episodes.json", json.dumps([{k: v for k, v in e.items() if k != "doc"} for e in eps], indent=1) + "\n")
    validate(eps)
    by: dict = {}
    for e in eps:
        by.setdefault(e["task"], []).append(e)
    for t, es in by.items():
        print(f"{t:8s} {len(es):3d} eps; layouts {sorted({x['layout'].split(':')[0] for x in es})}; "
              f"kinds {sorted({x['wording_kind'] for x in es})}")
    print(f"{len(eps)} episodes valid (engine loader)")


if __name__ == "__main__":
    main()
