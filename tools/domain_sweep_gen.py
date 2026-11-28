"""Domain-randomised stress design for the policy: one task JSON + scene overrides per episode.

Every episode is drawn along explicit FACTORS (stratified: each factor's levels are dealt out in balanced
cycles and shuffled independently, a Latin-hypercube-style design; family-specific factors are balanced
within each family):

  family        pub_tray (bolt_to_tray replica), pub_fixture (bolt_and_nut replica), tray_bolt, tray_nut,
                stand, ring, stack, pair_any, pair_bn, pair_nb, bore, pocket
  size          the primary part's size (and the pair's nut size)
  pose          the primary part's start pose (bolt lying/standing/leaning, nut lying/on_edge, washer lying);
                pose2 = the second task part's (pair nut, public-fixture nut)
  zone          where the primary part starts (task-JSON frame, engine LAYOUT_SHIFT applies):
                nominal, near_fixture, near_robot, far_front, right_edge, corner_near, corner_far,
                fixture_front (a leaning part always leans on the fixture's -y face: zone n/a)
  fix_xy        fixture offset level: centre (<1 cm), mid (2-4 cm), edge (4.5-6 cm on an axis, the engine cap)
  fix_yaw       fixture turn level: small (<5 deg), public (8-15), wide (20-35, the engine cap)
  clutter       extra parts 0..4 (forced count; the engine places them, fewer if no room), touching yes/no
  camera        tripod camera jitter: public (1.5 cm / 1.5 deg), mid (3 cm / 2.25 deg), cap (5 cm / 3 deg)
  light         public ranges or wide (intensity 0.6-1.4, elevation 40-85, kelvin 3500-7500, ambient 0.7-1.3,
                azimuth +-70)
  phrasing      canonical (matrix / public pool) or paraphrase (keanu/perception 42fc623
                experiments/parser_check/cases.json, sizes substituted to the scene)

The fixture pose, camera/light ranges and clutter count are applied in the engine by
tools/domain_sweep_engine.py (per-seed overrides on top of an eval profile at the engine's caps); every
realised value is logged by the engine and stored with the row.

Usage:  python tools/domain_sweep_gen.py --n 360 --seed 7 --out ~/Desktop/hackathons/rc-data/domain_sweep/design_v1
        (--cases path/to/cases.json; validates every task with the engine's TableTask.from_pack when the
         engine is importable, RC_ENGINE_SRC or ~/Desktop/hackathons/rc-pack-new/.../engine)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import sys
from pathlib import Path

BOLT = {16: "bolt_m16x50", 24: "bolt_m24x70", 30: "bolt_m30x100"}
BOLT_LEN = {16: 50, 24: 70, 30: 100}
NUT = {24: "nut_m24", 30: "nut_m30", 36: "nut_m36"}
# top-view radius (engine Part.footprint): bolt (length + head)/2, nut AF/sqrt3, washer OD/2
FP = {"bolt_m16x50": 0.030, "bolt_m24x70": 0.0425, "bolt_m30x100": 0.0595, "nut_m24": 0.021, "nut_m30": 0.0266,
      "nut_m36": 0.0318, "washer_m33": 0.030, "washer_m12": 0.012, "washer_m16": 0.015, "washer_m20": 0.019,
      "nut_m12": 0.011, "nut_m16": 0.014, "nut_m20": 0.018}
SHIFT = (-0.066, -0.141)          # tabletop.LAYOUT_SHIFT: world = json + SHIFT
SPAWN_X = (0.334, 0.95)           # world
SPAWN_Y = (-0.561, 0.279)
REACH = 1.05
FIX_X, FIX_Y = (0.479, 0.709), (-0.116, 0.134)   # nominal fixture footprint, world
JIT = 0.01

FAMILIES = ("pub_tray", "pub_fixture", "tray_bolt", "tray_nut", "stand", "ring", "stack",
            "pair_any", "pair_bn", "pair_nb", "bore", "pocket")
PUBLIC_FAMILIES = ("pub_tray", "pub_fixture")
ZONES = ("nominal", "near_fixture", "near_robot", "far_front", "right_edge", "corner_near", "corner_far",
         "fixture_front")
FIX_XY = ("centre", "mid", "edge")
FIX_YAW = ("small", "public", "wide")
CLUTTER = (0, 1, 2, 3, 4)
TOUCH = (False, True)
CAMERA = {"public": (0.015, 1.5), "mid": (0.03, 2.25), "cap": (0.05, 3.0)}
LIGHT = {"public": {"azimuth_deg": 35, "elevation_deg": [55, 78], "intensity": [0.85, 1.15],
                    "kelvin": [4800, 6800], "ambient": [0.9, 1.1]},
         "wide": {"azimuth_deg": 70, "elevation_deg": [40, 85], "intensity": [0.6, 1.4],
                  "kelvin": [3500, 7500], "ambient": [0.7, 1.3]}}
PHRASING = ("canonical", "paraphrase")

PUB_TRAY_BOLT = ["Pick up the bolt and place it in the tray.", "Put the bolt in the tray.", "Drop the bolt into the tray.",
                 "Move the bolt to the tray.", "Place the bolt in the tray.", "Pick up the bolt and put it in the tray.",
                 "Set the bolt down in the tray.", "Carry the bolt over to the tray."]
PUB_TRAY_WASHER = [s.replace("bolt", "washer") for s in PUB_TRAY_BOLT]
PUB_FIXTURE = [
    "Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size.",
    "Put the smaller bolt in the hole that matches its size and the nut in the hex pocket that matches its size.",
    "Seat the smaller bolt in its matching hole and the nut in its matching hex pocket.",
    "Insert the smaller bolt into its hole and seat the nut in its hex pocket.",
    "Place the nut in the hex pocket that matches its size and the smaller bolt in the hole that matches its size.",
    "Put the smaller of the two bolts in its matching hole, then the nut in its matching hex pocket.",
    "Insert the shorter bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size.",
    "Seat the nut in its hex pocket and the smaller bolt in its hole."]
NUT_CLUTTER = ["nut_m12", "nut_m16", "nut_m20", "nut_m24"]
WASHER_CLUTTER = ["washer_m12", "washer_m16", "washer_m20", "nut_m12"]
MIXED_CLUTTER = ["washer_m12", "nut_m16", "washer_m20", "nut_m12"]


def world(xy):
    return (xy[0] + SHIFT[0], xy[1] + SHIFT[1])


def to_json(w):
    return [round(w[0] - SHIFT[0], 4), round(w[1] - SHIFT[1], 4)]


def zone_world(zone: str, part: str):
    """World xy for the primary part's spawn centre in `zone` (inside the engine's spawn checks)."""
    fp, j = FP[part], JIT
    m = fp + 0.015 + j + 0.004          # fixture margin used by tabletop._check_spawn_layout, + 4 mm
    if zone == "nominal":
        return world((0.69, -0.17))
    if zone == "near_fixture":
        return (0.60, FIX_Y[0] - m)
    if zone == "near_robot":
        return (SPAWN_X[0] + j + 0.006, -0.30)
    if zone == "far_front":
        y = -0.29
        x = min(SPAWN_X[1] - j - 0.006, math.sqrt((REACH - 0.006) ** 2 - (abs(y) + j) ** 2) - j)
        return (x, y)
    if zone == "right_edge":
        return (0.62, SPAWN_Y[0] + j + 0.006)
    if zone == "corner_near":
        return (SPAWN_X[0] + j + 0.006, SPAWN_Y[0] + j + 0.006)
    if zone == "corner_far":
        y = SPAWN_Y[0] + j + 0.006
        x = min(SPAWN_X[1] - j - 0.006, math.sqrt((REACH - 0.008) ** 2 - (abs(y) + j) ** 2) - j)
        return (x, y)
    if zone == "fixture_front":
        return (FIX_X[1] + m, 0.009)
    raise KeyError(zone)


CANDIDATES = [world(p) for p in ([0.69, -0.17], [0.67, -0.36], [0.88, -0.16], [0.88, -0.36], [0.50, -0.30],
                                  [0.52, -0.08], [0.80, -0.05], [0.55, -0.40], [0.95, -0.26], [0.75, -0.26],
                                  [0.60, -0.25], [0.45, -0.18])]


def _ok(w, part, placed) -> bool:
    fp, j = FP[part], JIT
    x, y = w
    if not (SPAWN_X[0] <= x - j and x + j <= SPAWN_X[1] and SPAWN_Y[0] <= y - j and y + j <= SPAWN_Y[1]):
        return False
    if math.hypot(abs(x) + j, abs(y) + j) > REACH:
        return False
    m = fp + 0.015
    if FIX_X[0] - m < x + j and x - j < FIX_X[1] + m and FIX_Y[0] - m < y + j and y - j < FIX_Y[1] + m:
        return False
    for (ox, oy), op in placed:
        need = fp + FP[op] + 2 * math.hypot(j, j) + 0.01 + 0.012
        if math.hypot(x - ox, y - oy) < need:
            return False
    return True


def place(parts, primary_zone, rng):
    """parts: [(id, drawing)], the first is the primary -> {id: json xy}. None if the layout does not fit."""
    out, placed = {}, []
    pid, pdraw = parts[0]
    w = zone_world(primary_zone, pdraw)
    if not _ok(w, pdraw, []):
        return None
    out[pid] = to_json(w)
    placed.append((w, pdraw))
    cands = CANDIDATES[:]
    rng.shuffle(cands)
    for oid, odraw in parts[1:]:
        for c in cands:
            if _ok(c, odraw, placed):
                out[oid] = to_json(c)
                placed.append((c, odraw))
                cands.remove(c)
                break
        else:
            return None
    return out


def piece(pid, drawing, xy, pose):
    return {"id": pid, "part": drawing, "spawn": {"xy": xy, "jitter": [JIT, JIT], "yaw_jitter_deg": 90 if
                                                    not drawing.startswith("washer") else 30, "pose": pose}}


# ------------------------------------------------------------------ paraphrases (cases.json)

def _sizes(expected):
    b = n = None
    for shape, size, _near, _seat in expected:
        m = re.fullmatch(r"m(\d+)", size or "")
        if m and shape == "bolt":
            b = int(m.group(1))
        if m and shape == "nut":
            n = int(m.group(1))
    return b, n


def substitute(text, b0, b1, n0=None, n1=None):
    """Swap the bolt size b0 -> b1 (and its length) and the nut size n0 -> n1 in a phrasing."""
    if n0 is not None and b0 is not None and n0 == b0 and n1 != b1:
        return None
    t = text
    if b0 is not None:
        t = re.sub(rf"(?<!\d){b0}\s*[x×]\s*{BOLT_LEN[b0]}(?!\d)", "\x01BL\x01", t)
    if b0 is not None:
        t = re.sub(rf"(?<!\d){b0}(?!\d)", "\x01B\x01", t)
    if n0 is not None:
        t = re.sub(rf"(?<!\d){n0}(?!\d)", "\x01N\x01", t)
    if re.search(r"(?<![\d.])(16|24|30|36)(?!\d)", t):
        return None   # another size number we cannot map
    if b1 is not None:
        t = t.replace("\x01BL\x01", f"{b1}x{BOLT_LEN[b1]}").replace("\x01B\x01", str(b1))
    if n1 is not None:
        t = t.replace("\x01N\x01", str(n1))
    return None if "\x01" in t else t


def load_paraphrases(path):
    cases = json.loads(Path(path).read_text())
    pp = {}
    seq = re.compile(r"\b(then|after|before|first|once|followed|next|afterwards|and then)\b", re.I)
    for c in cases:
        fam, exp, text = c["family"], c["expected"], c["instruction"]
        if c["source"] != "paraphrase" or not exp:
            continue
        shapes = [e[0] for e in exp]
        sizes = [e[1] for e in exp]
        if any(e[2] for e in exp):      # 'nearer the robot' etc.: scene-dependent, skip
            continue
        if fam == "tray" and len(exp) == 1:
            if sizes[0] is None:
                pp.setdefault(f"pub_tray_{shapes[0]}", []).append((text, None, None))
            elif re.fullmatch(r"m\d+", sizes[0]):
                key = {"bolt": "tray_bolt", "nut": "tray_nut"}.get(shapes[0])
                if key:
                    pp.setdefault(key, []).append((text,) + _sizes(exp))
        elif fam == "tray_standing" and sizes[0] and re.fullmatch(r"m\d+", sizes[0]):
            pp.setdefault("stand", []).append((text,) + _sizes(exp))
        elif fam == "ring":
            b, _ = _sizes(exp)
            if not re.search(r"(?<!\d)(16|24|30|36)(?!\d)", text) or b:
                pp.setdefault("ring", []).append((text, b, None))
        elif fam == "stack" and all(s is None or re.fullmatch(r"m\d+", s) for s in sizes):
            m = re.fullmatch(r"hole_m(\d+)", exp[0][3] or "")
            if m:
                pp.setdefault("stack", []).append((text, int(m.group(1)), None))
        elif fam == "bore" and sizes[0] and re.fullmatch(r"m\d+", sizes[0]):
            pp.setdefault("bore", []).append((text,) + _sizes(exp))
        elif fam == "pocket" and sizes[0] and re.fullmatch(r"m\d+", sizes[0]):
            pp.setdefault("pocket", []).append((text,) + _sizes(exp))
        elif fam == "pair" and len(exp) == 2 and set(shapes) == {"bolt", "nut"}:
            b, n = _sizes(exp)
            if b and n:
                order = "any" if not seq.search(text) else ("bn" if shapes[0] == "bolt" else "nb")
                pp.setdefault(f"pair_{order}", []).append((text, b, n))
            elif sizes == ["small", None] or (shapes[0] == "nut" and sizes == [None, "small"]):
                pp.setdefault("pub_fixture", []).append((text, None, None))
        elif fam == "decoy" and len(exp) == 2:
            pass
    return pp


# ------------------------------------------------------------------ the design

def balanced(levels, n, rng):
    out = [levels[i % len(levels)] for i in range(n)]
    rng.shuffle(out)
    return out


def family_spec(fam):
    """(size levels, primary pose levels, pose2 levels or None)"""
    if fam == "pub_tray":
        return (["bolt_m30x100", "washer_m33"], None, None)
    if fam == "pub_fixture":
        return ([16], ["lying", "leaning"], ["lying", "on_edge"])
    if fam == "tray_bolt":
        return ([16, 24, 30], ["lying", "standing", "leaning"], None)
    if fam == "tray_nut":
        return ([24, 30, 36], ["lying", "on_edge"], None)
    if fam == "stand":
        return ([16, 24, 30], ["lying", "standing", "leaning"], None)
    if fam == "ring":
        return ([24, 30], ["lying"], None)
    if fam == "stack":
        return ([24, 30], ["lying", "standing", "leaning"], None)
    if fam.startswith("pair"):
        return ([(b, n) for b in (16, 24, 30) for n in (24, 30, 36)], ["lying", "standing", "leaning"],
                ["lying", "on_edge"])
    if fam == "bore":
        return ([16, 24, 30], ["lying", "standing", "leaning"], None)
    if fam == "pocket":
        return ([24, 30, 36], ["lying", "on_edge"], None)
    raise KeyError(fam)


def other_bolt(b, rng):
    return rng.choice([x for x in BOLT if x != b])


def other_nut(n, rng):
    return rng.choice([x for x in NUT if x != n])


def build_task(ep, rng, pp):
    """ep: the factor dict -> (task json, instruction, phrasing actually used) or None."""
    fam, size, pose, pose2, zone = ep["family"], ep["size"], ep["pose"], ep.get("pose2"), ep["zone"]
    tid = ep["task_id"]
    canon, para_key, b0n0 = None, fam, (None, None)
    parts, goals, decoys, ordered, clutter = [], [], [], False, MIXED_CLUTTER
    if fam == "pub_tray":
        if size == "bolt_m30x100":
            parts = [("bolt", "bolt_m30x100", pose)]
            canon, para_key, clutter = rng.choice(PUB_TRAY_BOLT), "pub_tray_bolt", NUT_CLUTTER
        else:
            parts = [("washer", "washer_m33", "lying")]
            canon, para_key, clutter = rng.choice(PUB_TRAY_WASHER), "pub_tray_washer", NUT_CLUTTER
        goals = [{"part": parts[0][0], "seat": "tray"}]
    elif fam == "pub_fixture":
        parts = [("small_bolt", "bolt_m16x50", pose), ("large_bolt", "bolt_m24x70", "lying"), ("nut", "nut_m30", pose2)]
        goals = [{"part": "small_bolt", "seat": "bore_m16"}, {"part": "nut", "seat": "hex_m30"}]
        decoys = [{"part": "large_bolt", "not_in": ["bore_m16", "bore_m24", "bore_m30"]}]
        canon, clutter = rng.choice(PUB_FIXTURE), ["washer_m12", "washer_m16", "washer_m20"]
    elif fam == "tray_bolt":
        o = other_bolt(size, rng)
        parts = [("target", BOLT[size], pose), ("other", BOLT[o], "lying")]
        goals, decoys = [{"part": "target", "seat": "tray"}], [{"part": "other", "not_in": ["tray"]}]
        canon, b0n0 = f"Place the {BOLT[size].replace('_', ' ')} in the tray.", (size, None)
    elif fam == "tray_nut":
        o = other_nut(size, rng)
        parts = [("target", NUT[size], pose), ("other", NUT[o], "lying")]
        goals, decoys = [{"part": "target", "seat": "tray"}], [{"part": "other", "not_in": ["tray"]}]
        canon, b0n0, clutter = f"Place the {NUT[size].replace('_', ' ')} in the tray.", (None, size), WASHER_CLUTTER
    elif fam == "stand":
        o = other_bolt(size, rng)
        parts = [("small_bolt", BOLT[size], pose), ("other_bolt", BOLT[o], "lying")]
        goals = [{"part": "small_bolt", "seat": "tray", "pose": "standing"}]
        decoys = [{"part": "other_bolt", "not_in": ["tray"]}]
        canon, b0n0 = f"Stand the M{size} bolt on its head inside the tray.", (size, None)
    elif fam == "ring":
        o = other_bolt(size, rng)
        parts = [("washer", "washer_m33", "lying"), ("small_bolt", BOLT[size], "standing"), ("other_bolt", BOLT[o], "lying")]
        goals = [{"part": "washer", "on": "small_bolt"}]
        decoys = [{"part": "other_bolt", "not_in": ["tray"]}]
        canon, b0n0, clutter = f"Place the M33 washer around the standing M{size} bolt.", (size, None), NUT_CLUTTER
    elif fam == "stack":
        o = other_bolt(size, rng)
        parts = [("small_bolt", BOLT[size], pose), ("washer", "washer_m33", "lying"), ("other_bolt", BOLT[o], "lying")]
        bore = f"bore_m{size}"
        goals = [{"part": "washer", "seat": bore}, {"part": "small_bolt", "seat": bore, "on": "washer"}]
        decoys = [{"part": "other_bolt", "not_in": [f"bore_m{k}" for k in BOLT]}]
        ordered = True
        canon = f"Centre the washer over the M{size} bore, then insert the M{size} bolt through it."
        b0n0, clutter = (size, None), NUT_CLUTTER
    elif fam.startswith("pair"):
        b, n = size
        order = fam.split("_")[1]
        o = other_bolt(b, rng)
        parts = [("small_bolt", BOLT[b], pose), ("nut", NUT[n], pose2), ("other_bolt", BOLT[o], "lying")]
        bore, pocket = {"part": "small_bolt", "seat": f"bore_m{b}"}, {"part": "nut", "seat": f"hex_m{n}"}
        goals = [pocket, bore] if order == "nb" else [bore, pocket]
        decoys = [{"part": "other_bolt", "not_in": [f"bore_m{k}" for k in BOLT]}]
        ordered = order != "any"
        first, second = f"insert the M{b} bolt into its bore", f"seat the M{n} nut in its pocket"
        if order == "nb":
            first, second = second, first
        canon = (first[0].upper() + first[1:]) + (" and " if order == "any" else ", then ") + second + "."
        b0n0, clutter = (b, n), WASHER_CLUTTER
    elif fam == "bore":
        o = other_bolt(size, rng)
        parts = [("small_bolt", BOLT[size], pose), ("other_bolt", BOLT[o], "lying")]
        goals = [{"part": "small_bolt", "seat": f"bore_m{size}"}]
        decoys = [{"part": "other_bolt", "not_in": [f"bore_m{k}" for k in BOLT]}]
        canon, b0n0 = f"Insert the M{size} bolt into its matching bore.", (size, None)
    elif fam == "pocket":
        o = other_nut(size, rng)
        parts = [("nut", NUT[size], pose), ("other_nut", NUT[o], "lying")]
        goals = [{"part": "nut", "seat": f"hex_m{size}"}]
        decoys = [{"part": "other_nut", "not_in": [f"hex_m{k}" for k in NUT]}]
        canon, b0n0, clutter = f"Seat the M{size} nut in its matching pocket.", (None, size), WASHER_CLUTTER
    instruction, used = canon, "canonical"
    if ep["phrasing"] == "paraphrase":
        cands = list(pp.get(para_key, []))
        rng.shuffle(cands)
        for text, b, n in cands:
            if b0n0 == (None, None) or para_key in ("pub_fixture",):
                instruction, used = text, "paraphrase"
                break
            if fam == "ring" and b is None:
                instruction, used = text, "paraphrase"   # 'the standing bolt': no size to swap
                break
            t = substitute(text, b, b0n0[0], n, b0n0[1]) if (b is not None or n is not None) else None
            if t:
                instruction, used = t, "paraphrase"
                break
    xy = place([(p[0], p[1]) for p in parts], zone, rng)
    if xy is None:
        return None
    doc = {"task_id": tid, "kind": "tabletop", "visibility": "public", "instruction": instruction,
           "parts": [piece(pid, d, xy[pid], pz) for pid, d, pz in parts], "goals": goals, "ordered": ordered,
           "clutter": [{"part": c} for c in clutter[:4]]}
    if decoys:
        doc["decoys"] = decoys
    return doc, instruction, used


def fixture_offset(ep, rng):
    lvl, ylvl = ep["fix_xy"], ep["fix_yaw"]
    if lvl == "centre":
        r = rng.uniform(0, 0.01)
        a = rng.uniform(-math.pi, math.pi)
        dx, dy = r * math.cos(a), r * math.sin(a)
    elif lvl == "mid":
        r = rng.uniform(0.02, 0.04)
        a = rng.uniform(-math.pi, math.pi)
        dx, dy = r * math.cos(a), r * math.sin(a)
    else:
        big = rng.choice([-1, 1]) * rng.uniform(0.045, 0.06)
        small = rng.uniform(-0.06, 0.06)
        dx, dy = (big, small) if rng.random() < 0.5 else (small, big)
    y = {"small": (0, 5), "public": (8, 15), "wide": (20, 35)}[ylvl]
    yaw = rng.choice([-1, 1]) * rng.uniform(*y)
    return round(dx, 4), round(dy, 4), round(yaw, 2)


def design(n, seed, pp, seed0=20000, families=FAMILIES, prefix="ds"):
    rng = random.Random(seed)
    per_fam = balanced(list(families), n, rng)
    cols = {"zone": balanced(list(ZONES), n, rng), "fix_xy": balanced(list(FIX_XY), n, rng),
            "fix_yaw": balanced(list(FIX_YAW), n, rng), "clutter": balanced(list(CLUTTER), n, rng),
            "touching": balanced(list(TOUCH), n, rng), "camera": balanced(list(CAMERA), n, rng),
            "light": balanced(list(LIGHT), n, rng), "phrasing": balanced(list(PHRASING), n, rng)}
    # family-specific levels balanced within each family
    fam_idx = {f: [i for i, x in enumerate(per_fam) if x == f] for f in families}
    size_of, pose_of, pose2_of = {}, {}, {}
    for f, idx in fam_idx.items():
        sizes, poses, poses2 = family_spec(f)
        for i, s in zip(idx, balanced(sizes, len(idx), rng)):
            size_of[i] = s
        if f == "pub_tray":
            # the public 2:1:1 bolt pose mix is not the point here: balance bolt poses over the bolt episodes
            bolt_idx = [i for i in idx if size_of[i] == "bolt_m30x100"]
            for i, p in zip(bolt_idx, balanced(["lying", "standing", "leaning"], len(bolt_idx), rng)):
                pose_of[i] = p
            for i in idx:
                pose_of.setdefault(i, "lying")
        else:
            for i, p in zip(idx, balanced(poses, len(idx), rng)):
                pose_of[i] = p
        if poses2:
            for i, p in zip(idx, balanced(poses2, len(idx), rng)):
                pose2_of[i] = p
    eps = []
    for i in range(n):
        ep = {"idx": i, "seed": seed0 + i, "task_id": f"{prefix}_{i:04d}", "family": per_fam[i], "size": size_of[i],
              "pose": pose_of[i], "pose2": pose2_of.get(i)}
        ep.update({k: v[i] for k, v in cols.items()})
        eps.append(ep)
    out = []
    for ep in eps:
        built = None
        for attempt in range(8):
            r = random.Random(seed * 100003 + ep["idx"] * 31 + attempt)
            built = build_task(ep, r, pp)
            if built:
                break
            # zone does not fit this part set (e.g. a long bolt on an edge): keep the zone, reshuffle the others
        if not built:
            ep["zone"] = "nominal"
            built = build_task(ep, random.Random(ep["idx"]), pp)
            ep["zone_fallback"] = True
        doc, instruction, used = built
        ep["instruction"], ep["phrasing_used"] = instruction, used
        r = random.Random(seed * 7 + ep["idx"])
        dx, dy, dyaw = fixture_offset(ep, r)
        cam = CAMERA[ep["camera"]]
        ep["override"] = {"fixture": [dx, dy, dyaw], "clutter": ep["clutter"], "touching": ep["touching"],
                          "camera": list(cam), "light": LIGHT[ep["light"]]}
        ep["task"] = doc
        if isinstance(ep["size"], tuple):
            ep["size"] = f"b{ep['size'][0]}_n{ep['size'][1]}"
        out.append(ep)
    return out


def eval_profile():
    """The pack's eval profile: everything at the engine's caps; per-seed overrides narrow it."""
    return {"profile": "eval", "light": LIGHT["public"], "table_tint": 0.06, "fixture_shade": 0.06, "part_shade": 0.04,
            "camera_jitter": {"pos_m": 0.05, "rot_deg": 3.0}, "sky_rotation": True,
            "rooms": ["workshop", "office", "industrial_bay", "real_cell"],
            "fixture_pose": {"xy_m": 0.06, "yaw_deg": 35}, "clutter": {"max": 4, "touching": True},
            "notes": "domain_sweep: caps; tools/domain_sweep_engine.py overrides fixture pose, camera, light, clutter per seed"}


def validate(eps):
    eng = Path(os.path.expanduser(os.environ.get("RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
    sys.path.insert(0, str(eng))
    try:
        from rc_engine.tasks.tabletop import TableTask
    except Exception as exc:  # pragma: no cover
        print("engine not importable, skipping validation:", exc)
        return []
    bad = []
    for ep in eps:
        try:
            TableTask.from_pack(ep["task"], None)
        except Exception as exc:
            bad.append((ep["task_id"], ep["family"], ep["zone"], str(exc)[:200]))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=360)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--seed0", type=int, default=20000)
    ap.add_argument("--cases", default=os.path.expanduser("~/Desktop/hackathons/rc-data/domain_sweep/cases_42fc623.json"))
    ap.add_argument("--families", default=",".join(FAMILIES), help="comma list (e.g. ring for a ring-only design)")
    ap.add_argument("--prefix", default="ds", help="task id prefix (keep designs' ids and seeds apart)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pp = load_paraphrases(a.cases)
    eps = design(a.n, a.seed, pp, a.seed0, tuple(a.families.split(",")), a.prefix)
    bad = validate(eps)
    for b in bad:
        print("INVALID", b)
    out = Path(os.path.expanduser(a.out))
    out.mkdir(parents=True, exist_ok=True)
    (out / "design.json").write_text(json.dumps({"n": len(eps), "seed": a.seed, "eval_profile": eval_profile(),
                                                 "episodes": eps}, indent=1))
    from collections import Counter
    for k in ("family", "zone", "pose", "fix_xy", "fix_yaw", "clutter", "camera", "light", "phrasing_used"):
        print(k, dict(Counter(str(e[k]) for e in eps)))
    print("paraphrase pools:", {k: len(v) for k, v in pp.items()})
    print("invalid:", len(bad), "->", out / "design.json")


if __name__ == "__main__":
    main()
