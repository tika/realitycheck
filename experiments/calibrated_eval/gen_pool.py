"""Build the calibration pool: many slices per family, every start frozen (fixed generator seed and episode seeds).

    RC_ENGINE_SRC=$R/pack-new/reality-check-practice/engine $R/pack-new/reality-check-practice/engine/.venv/bin/python \
        $R/experiments/calibrated_eval/gen_pool.py [--reps 3]

Slices of a hidden-family start (stack / stand / ring / pair, our inference of hidden 1-4):
  layout  pad   = the practice matrix pads (0.69,-0.17 / 0.67,-0.36 / 0.88,-0.16, 1.7 cm jitter, spawn swap)
          off   = uniform over the table, accepted by the engine's own loader (as judgelike/gen.py)
  wording canon = the practice wording for that family
          para  = our paraphrase pools (judgelike/gen.py)
          blind = organiser-style wordings written by teammates without our parser in view
                  (natalie's routing_heldout.json + experiments/integration/wordings.py EXTRA), sizes and
                  poses in the scene made to match the words
  profile pub   = public ranges, eval = our eval guess (judgelike), wide = engine caps / Joon's WIDE
Tray and fixture are the pack's own tasks under the three profiles (their wording pool is drawn by seed).

Writes pool/<profile>/<task>.json + pool/<profile>/profiles/eval.json (each start is run with reset option
{"profile": "eval"}; the directory decides which ranges "eval" means) and manifest.json (one job per start).
Built from public material and our own inference only (RULES.md:66-67).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "judgelike"))
import gen as jl  # noqa: E402  (judgelike generator: pools, place(), spawn(), engine imports)
from rc_engine.tasks import variation  # noqa: E402
from rc_engine.tasks.tabletop import TableTask  # noqa: E402

GEN_SEED = 20261129
SEED0 = 11000
POOL = HERE / "pool"
PUBLIC = json.loads((jl.ENGINE / "rc_engine/assets/variation/public.json").read_text())
PROFILES = {
    "pub": {**PUBLIC, "profile": "eval", "notes": "public ranges under the name eval"},
    "eval": jl.EVAL,
    "wide": {"profile": "eval",
             "light": {"azimuth_deg": 70, "elevation_deg": [43, 89], "intensity": [0.7, 1.3], "kelvin": [3500, 8000],
                       "ambient": [0.8, 1.2]},
             "table_tint": 0.12, "fixture_shade": 0.12, "part_shade": 0.08,
             "camera_jitter": {"pos_m": 0.04, "rot_deg": 3.0}, "sky_rotation": True, "rooms": list(jl.ROOMS),
             "fixture_pose": {"xy_m": 0.06, "yaw_deg": 32}, "clutter": {"max": 4, "touching": True},
             "notes": "wide: Joon's WIDE ranges, fixture and clutter near the engine caps (our guess)"},
}
# harsh: the coordinator's harsher scene (extreme light, fixture and camera wide, touching clutter); the engine
# caps fixture at 6 cm / 35 deg, so +-8 cm is clipped to 6 cm.
PROFILES["harsh"] = {"profile": "eval",
                     "light": {"azimuth_deg": 90, "elevation_deg": [35, 89], "intensity": [0.5, 1.5],
                               "kelvin": [3000, 9000], "ambient": [0.6, 1.4]},
                     "table_tint": 0.15, "fixture_shade": 0.15, "part_shade": 0.1,
                     "camera_jitter": {"pos_m": 0.03, "rot_deg": 3.0}, "sky_rotation": True, "rooms": list(jl.ROOMS),
                     "fixture_pose": {"xy_m": 0.06, "yaw_deg": 30}, "clutter": {"max": 4, "touching": True},
                     "notes": "harsh: extreme light, fixture 6 cm / 30 deg (engine cap), camera 3 cm / 3 deg, 4 touching clutter"}
# neg: negated and plural phrasings around the practice wording ({o} = the decoy bolt's size)
NEG = {
    "stack": ["Centre the washer over the M{b} bore, then insert the M{b} bolt through it. Do not touch the M{o} bolt.",
              "Leave the M{o} bolt where it is; put the washer over the M{b} bore and then the M{b} bolt through it.",
              "Without moving the M{o} bolt, centre the washer on the M{b} bore and insert the M{b} bolt through the washer.",
              "Put the washer over the M{b} bore, not the M{o} one, then insert the M{b} bolt through it."],
    "stand": ["Stand the M{b} bolt on its head inside the tray. Do not move the M{o} bolt.",
              "Leave the M{o} bolt alone and stand the M{b} bolt on its head in the tray.",
              "Stand the M{b} bolt, not the M{o} bolt, on its head inside the tray.",
              "Put the M{b} bolt in the tray standing on its head; the M{o} bolt stays on the table."],
    "ring": ["Place the M33 washer around the standing M{b} bolt. Do not touch the M{o} bolt.",
             "Without knocking it over, drop the washer around the standing M{b} bolt.",
             "Put the washer over the standing M{b} bolt, not over the M{o} bolt.",
             "Leave the M{o} bolt where it is and slide the washer down over the standing M{b} bolt."],
    "pair": {"any": ["Seat both parts: the M{b} bolt in its bore and the M{n} nut in its pocket. Leave the M{o} bolt alone.",
                     "Put the M{b} bolt and the M{n} nut into their matching bore and pocket; do not move the M{o} bolt."],
             "bn": ["Insert the M{b} bolt into its bore, not the M{o} bolt, then seat the M{n} nut in its pocket.",
                    "First the M{b} bolt into its bore, then the M{n} nut into its pocket; the M{o} bolt stays put."],
             "nb": ["Seat the M{n} nut in its pocket first, then insert the M{b} bolt into its bore. Do not touch the M{o} bolt.",
                    "Leave the M{o} bolt alone: seat the M{n} nut in its pocket, then insert the M{b} bolt into its bore."]},
}
PADS = ([0.69, -0.17], [0.67, -0.36], [0.88, -0.16])
PAD_JIT = 0.017

CANON = {
    "stack": "Centre the washer over the M{b} bore, then insert the M{b} bolt through it.",
    "stand": "Stand the M{b} bolt on its head inside the tray.",
    "ring": "Place the M33 washer around the standing M{b} bolt.",
    "pair": {"any": "Insert the M{b} bolt into its bore and seat the M{n} nut in its pocket.",
             "bn": "Insert the M{b} bolt into its bore, then seat the M{n} nut in its pocket.",
             "nb": "Seat the M{n} nut in its pocket, then insert the M{b} bolt into its bore."},
}
PARA = {"stack": jl.STACK, "stand": jl.STAND, "ring": jl.RING, "pair": jl.PAIR}
SIZE = re.compile(r"\bM(\d\d)\b|\b(\d\d)[ -]?(?:mm|millimetre)", re.I)


def blind_pool() -> dict[str, list[str]]:
    sys.path.insert(0, str(HERE.parent / "integration"))
    import wordings  # experiments/integration/wordings.py
    out: dict[str, list[str]] = {f: [] for f in ("stack", "stand", "ring", "pair")}
    held = HERE / "routing_heldout.json"
    for fam, text in json.loads(held.read_text()):
        if fam in out:
            out[fam].append(text)
    for fam in out:
        out[fam] += [t for t in wordings.EXTRA.get(fam, []) if t not in out[fam]]
    return out


def sizes_in(text: str) -> list[int]:
    found = []
    for m in SIZE.finditer(text):
        k = int(m.group(1) or m.group(2))
        if k != 33 and k not in found:
            found.append(k)
    return found


def blind_spec(fam: str, text: str, spec: dict, rng: random.Random) -> dict | None:
    """Make the scene match the words: sizes named in the text, decoy bolt only if the bolt is named by size."""
    s = dict(spec, text=text)
    low = text.lower()
    if fam == "pair":
        bm = re.search(r"\bM(16|24|30)(?:x\d+)? bolt", text, re.I)
        nm = re.search(r"\bM(24|30|36) nut", text, re.I)
        s["b"] = int(bm.group(1)) if bm else rng.choice([16, 24, 30])
        s["n"] = int(nm.group(1)) if nm else rng.choice([24, 30, 36])
        s["decoy_bolt"] = bool(bm)
        s["order"] = "bn" if re.search(r"then (seat|place|put).*nut", low) else (
            "nb" if re.search(r"nut.*then (insert|put).*bolt", low) or "nut first" in low else "any")
    else:
        allowed = {"stack": (24, 30), "ring": (24, 30), "stand": (16, 24, 30)}[fam]
        named = [k for k in sizes_in(text) if k in (16, 24, 30)]
        if named and named[0] not in allowed:
            return None
        s["b"] = named[0] if named else rng.choice(allowed)
        s["o"] = named[1] if len(named) > 1 and named[1] != s["b"] else None
        s["decoy_bolt"] = bool(named)
        if fam == "stack":
            if re.search(r"(standing|upright) m\d+ bolt", low):
                s["pose"] = "standing"
            elif "leaning" in low:
                s["pose"] = "leaning"
            elif "lying" in low:
                s["pose"] = "lying"
    s["washer_decoy"] = fam in ("pair", "stand") and "washer" in low
    return s


def place_pads(doc: dict, rng: random.Random) -> dict | None:
    order = list(range(len(doc["parts"])))
    for _ in range(40):
        for i, p in zip(order, doc["parts"]):
            p["spawn"]["xy"] = list(PADS[i % 3]) if i < 3 else [round(rng.uniform(0.5, 0.9), 3), round(rng.uniform(-0.4, 0.0), 3)]
            p["spawn"]["jitter"] = [PAD_JIT, PAD_JIT]
        doc["spawn_swap"] = True
        try:
            TableTask.from_pack(json.loads(json.dumps(doc)), None)
            return doc
        except ValueError:
            rng.shuffle(order)
    return None


def build(fam: str, tid: str, s: dict, layout: str, rng: random.Random) -> dict | None:
    b, pose = s["b"], s["pose"]
    o = s.get("o") or jl.other_bolt(b, rng)
    text = s["text"]
    parts, decoys = [], []
    if fam == "stack":
        parts = [jl.spawn("small_bolt", jl.BOLT[b], [0, 0], pose), jl.spawn("washer", "washer_m33", [0, 0], "lying")]
        goals = [{"part": "washer", "seat": f"bore_m{b}"}, {"part": "small_bolt", "seat": f"bore_m{b}", "on": "washer"}]
        ordered, clutter = True, jl.NUT_CLUTTER
        if s["decoy_bolt"]:
            parts.append(jl.spawn("other_bolt", jl.BOLT[o], [0, 0], "lying"))
            decoys.append({"part": "other_bolt", "not_in": [f"bore_m{k}" for k in jl.BOLT]})
    elif fam == "stand":
        parts = [jl.spawn("small_bolt", jl.BOLT[b], [0, 0], pose)]
        goals = [{"part": "small_bolt", "seat": "tray", "pose": "standing"}]
        ordered, clutter = False, jl.WASHER_CLUTTER
        if s["decoy_bolt"]:
            parts.append(jl.spawn("other_bolt", jl.BOLT[o], [0, 0], "lying"))
            decoys.append({"part": "other_bolt", "not_in": ["tray"]})
    elif fam == "ring":
        parts = [jl.spawn("small_bolt", jl.BOLT[b], [0, 0], "standing"), jl.spawn("washer", "washer_m33", [0, 0], "lying")]
        goals = [{"part": "washer", "on": "small_bolt"}]
        ordered, clutter = False, jl.NUT_CLUTTER
        if s["decoy_bolt"]:
            parts.append(jl.spawn("other_bolt", jl.BOLT[o], [0, 0], pose))
            decoys.append({"part": "other_bolt", "not_in": ["tray"]})
    else:
        n, order = s["n"], s["order"]
        parts = [jl.spawn("small_bolt", jl.BOLT[b], [0, 0], pose), jl.spawn("nut", jl.NUT[n], [0, 0], s["pose2"])]
        bore, pocket = {"part": "small_bolt", "seat": f"bore_m{b}"}, {"part": "nut", "seat": f"hex_m{n}"}
        goals = [pocket, bore] if order == "nb" else [bore, pocket]
        ordered, clutter = order != "any", jl.WASHER_CLUTTER
        if s["decoy_bolt"]:
            parts.append(jl.spawn("other_bolt", jl.BOLT[o], [0, 0], "lying"))
            decoys.append({"part": "other_bolt", "not_in": [f"bore_m{k}" for k in jl.BOLT]})
    if s.get("washer_decoy"):
        parts.append(jl.spawn("washer", "washer_m33", [0, 0], "lying"))
        decoys.append({"part": "washer", "not_in": ["tray"] if fam == "stand" else [f"bore_m{k}" for k in jl.BOLT]})
        clutter = jl.NUT_CLUTTER if fam == "stand" else ["nut_m12", "nut_m16", "nut_m20"]
    instr = s.get("pool") or [text]
    doc = {"task_id": tid, "kind": "tabletop", "visibility": "public", "instructions": instr, "parts": parts,
           "goals": goals, "ordered": ordered, "decoys": decoys, "clutter": [{"part": c} for c in clutter]}
    return place_pads(doc, rng) if layout == "pad" else jl.place(doc, rng)


def wording(fam: str, kind: str, s: dict, blind: list[str], rng: random.Random) -> dict | None:
    b = s["b"]
    o = jl.other_bolt(b, rng)
    if kind == "blind":
        return blind_spec(fam, rng.choice(blind), s, rng)
    s = dict(s, o=o, decoy_bolt=True)
    if kind == "neg":
        pool = NEG[fam][s["order"]] if fam == "pair" else NEG[fam]
        s["text"] = rng.choice(pool).format(b=b, o=o, n=s.get("n"))
        return s
    if kind == "canon":
        tmpl = CANON[fam][s["order"]] if fam == "pair" else CANON[fam]
        s["text"] = tmpl.format(b=b, n=s.get("n"))
        return s
    pool = PARA[fam][s["order"]] if fam == "pair" else PARA[fam]
    tmpl = rng.choice(pool)
    fb = jl.FALLBACK[s["order"] if fam == "pair" else fam]
    s["pool"] = jl.pool(tmpl, fb, b, o, s.get("n"), "small_bolt", rng)
    s["text"] = s["pool"][-1]["text"] if isinstance(s["pool"][-1], dict) else s["pool"][0]
    return s


def base_spec(fam: str, i: int, rng: random.Random) -> dict:
    poses = ["lying", "standing", "leaning"]
    if fam == "stack":
        return {"b": (24, 30)[i % 2], "pose": poses[i % 3]}
    if fam == "stand":
        return {"b": (16, 24, 30)[i % 3], "pose": poses[(i // 3) % 3]}
    if fam == "ring":
        return {"b": (24, 30)[i % 2], "pose": ["lying", "lying", "standing", "leaning"][i % 4]}
    combos = [(b, k) for b in jl.BOLT for k in jl.NUT]
    b, k = combos[i % 9]
    return {"b": b, "n": k, "order": ("any", "bn", "nb")[(i // 9) % 3] if i >= 9 else ("any", "bn", "nb")[i % 3],
            "pose": poses[i % 3], "pose2": ("lying", "on_edge")[(i // 2) % 2]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=3, help="starts per (layout, wording, profile) cell")
    ap.add_argument("--public-seeds", type=int, default=12, help="tray/fixture starts per profile")
    ap.add_argument("--tag", default="cal", help="task-id prefix; 'cal' writes manifest.json, others manifest_<tag>.json")
    ap.add_argument("--gen-seed", type=int, default=GEN_SEED)
    ap.add_argument("--seed0", type=int, default=SEED0)
    ap.add_argument("--profiles", default="pub,eval,wide", help="profiles to draw starts for")
    ap.add_argument("--wordings", default="canon,para,blind", help="wording kinds (also: neg)")
    ap.add_argument("--extra", default="", help="profile:wording cells added on top, e.g. pub:neg,eval:neg")
    args = ap.parse_args()
    rng = random.Random(args.gen_seed)
    blind = blind_pool()
    for prof, doc in PROFILES.items():
        d = POOL / prof
        (d / "profiles").mkdir(parents=True, exist_ok=True)
        for old in d.glob(f"{args.tag}_*.json"):
            old.unlink()
        (d / "profiles" / "eval.json").write_text(json.dumps(doc, indent=1))
    room_profile = variation.Profile.from_json(jl.EVAL)
    jobs, seed = [], args.seed0
    for task, fam in (("bolt_to_tray", "tray"), ("bolt_and_nut_to_fixture", "fixture")):
        for prof in args.profiles.split(","):
            seeds, seed = jl.room_seeds(args.public_seeds, seed, room_profile)
            jobs += [{"task": task, "seed": x, "family": fam, "profile": prof, "layout": "pack", "wording": "pack",
                      "room": variation.draw_room(x, room_profile)} for x in seeds]
    for fam in ("stack", "stand", "ring", "pair"):
        i = 0
        cells = [(k, p) for k in args.wordings.split(",") for p in args.profiles.split(",")]
        cells += [tuple(c.split(":")[::-1]) for c in args.extra.split(",") if c]
        for layout in ("pad", "off"):
            for kind, prof in cells:
                if True:
                    seeds, seed = jl.room_seeds(args.reps, seed, room_profile)
                    for x in seeds:
                        for _ in range(30):
                            s = wording(fam, kind, base_spec(fam, i, rng), blind[fam], rng)
                            tid = f"{args.tag}_{fam}_{i:03d}"
                            doc = build(fam, tid, s, layout, rng) if s else None
                            if doc:
                                break
                        if not doc:
                            raise RuntimeError(f"{tid}: no valid start")
                        (POOL / prof / f"{tid}.json").write_text(json.dumps(doc, indent=1))
                        jobs.append({"task": tid, "seed": x, "family": fam, "profile": prof, "layout": layout,
                                     "wording": kind, "room": variation.draw_room(x, room_profile), "b": s["b"],
                                     "n": s.get("n"), "order": s.get("order"), "pose": s["pose"], "text": s["text"]})
                        i += 1
    name = "manifest.json" if args.tag == "cal" else f"manifest_{args.tag}.json"
    (HERE / name).write_text(json.dumps({"generator_seed": args.gen_seed, "profiles": PROFILES, "jobs": jobs},
                                                   indent=1))
    print(len(jobs), "jobs", Counter((j["family"]) for j in jobs))
    print(Counter((j["family"], j["wording"]) for j in jobs))


if __name__ == "__main__":
    main()
