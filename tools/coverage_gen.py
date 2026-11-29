"""Coverage test matrix: every kind of task the judges could set, as engine task JSONs, one cell each.

Re-run the whole matrix against any candidate (a branch of this repo = its pushed tip, a commit, or a checkout dir
holding policy/) with one command, from the repo root, Modal CLI logged in (136 cells, 329 episodes; on L40S with
8 containers about 15-20 min wall and ~1.3 GPU-hours; on CPU containers the same scores, ~5 min per episode):

    tools/coverage_run.sh natalie/cand-0157                  # GPU (L40S), at most 8 containers at once
    RC_EVAL_GPU= RC_COV_MAX_CONTAINERS=30 RC_COV_PER=8 tools/coverage_run.sh <ref>   # CPU containers, no GPU quota
    RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-bolt tools/coverage_run.sh <ref>  # trees with the bolt specialist
    RC_COV_ONLY=stack_24_lying_size,ring_30_standing_bare tools/coverage_run.sh <ref>   # a subset of cells
    RC_COV_KEYS=p1_washer_lying:50:eval,... tools/coverage_run.sh <ref>               # exact starts
    RC_COV_PROFILES=eval tools/coverage_run.sh <ref>         # skip the public-profile subset
    tools/coverage_report.py <run>/out [<run2>/out ...] [--dest DIR]   # tables + aggregates (several runs merged)
    tools/coverage_compare.py --a NAME <outs...> --b NAME <outs...>    # two candidates on their common starts

What runs (tools/coverage_run.sh): this script regenerates and validates the cells (tools/coverage/tasks/*.json,
tools/coverage/cells.json), snapshots the candidate's policy/ (+ rc_sdk/) next to this branch's tools/, runs
tools/coverage_modal.py on Modal (one client, policy loaded once per container, entry policy.router:RouterPolicy,
judged safety settings, 2 seeds per cell (3 for the stand rule/position cells) on
rc-data/wide_profile/profiles/eval.json + 1 seed on the public profile for the cells marked `public`; the engine
runs through tools/coverage_engine.py, which logs each episode's realised scene and final evaluation), then
tools/coverage_report.py writes table.md (per episode), cells.md (per cell x profile), table.csv and summary.md
(rates per goal type / start pose / wording / owner, failure categories by weighted points, decline reasons, zero
cells, force peaks with the policy stage at the peak) in <run>/out. Results kept on this branch:
tools/coverage/results/<candidate>/ (runs/*/rows.jsonl + the tables).
Knobs: RC_WEIGHTS_DIR (~/Desktop/hackathons/rc-weights-2148), RC_EVAL_GPU (L40S; "" = CPU), RC_COV_MAX_CONTAINERS
(8), RC_COV_PER (24 episodes per container), RC_COV_MAX_TASKS (9 cells per container), RC_COV_ENTRY,
RC_COV_SEED_OFFSET / RC_COV_MIN_WEIGHT (more starts of the likely-hidden cells), RC_COV_DIR
(~/Desktop/hackathons/rc-data/coverage), RC_BENCH_ENV (policy env flags), MODAL, PY.

    ~/Desktop/hackathons/rc-venv/bin/python tools/coverage_gen.py [--check-only]   # regenerate + validate

A cell = (goal type, start pose of each goal part, sizes, wording kind, decoy/clutter variant). Its task JSON has
the same schema as engine/rc_engine/assets/tasks/*.json and rc-data/practice_tasks/*.json, a fixed start pose per
part (no pose mix, so a row's pose is the cell's pose), an instruction pool of 2-3 organiser-style phrasings of
the cell's wording kind (the seed picks one; the played phrasing is logged per row), decoys as the organisers'
tasks set them, and a clutter pool of kinds the instruction does not name. Every file is validated by the
engine's own loader (rc_engine.tasks.tabletop.load_task_file), so a cell that loads here loads on Modal.

Goal types (the engine's Goal forms, tabletop.py): tray (part -> tray), stand (bolt on its head in the tray),
bore (bolt -> its hole), washer_hole (washer flat over a hole), stack (washer over a hole, bolt through it),
ring (washer onto a bolt standing on its head; the bolt starts standing), pocket (nut -> its hex pocket), and
2-placement tasks: pair (bolt + nut, by size), fixture (the public P2 task shape: rule / bare / position refs),
tray2 (two parts to the tray), bolts2 / nuts2 (two bolts into holes, two nuts into pockets), mixed (two
different goal types). Wording kinds: size ('the M24 bolt'), rule ('smaller / shorter / larger / longer'),
pos ('nearer the tray / robot'; spawn_swap off and the target in the region nearer both), bare ('the bolt' when
only one part of its kind is on the table).
"""
from __future__ import annotations

import argparse
import json
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "coverage"
TASK_DIR = ROOT / "tasks"
ENGINE = Path("~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine").expanduser()

BOLTS = {16: "bolt_m16x50", 24: "bolt_m24x70", 30: "bolt_m30x100"}
NUTS = {24: "nut_m24", 30: "nut_m30", 36: "nut_m36"}
BORE = {16: "bore_m16", 24: "bore_m24", 30: "bore_m30"}
HEX = {24: "hex_m24", 30: "hex_m30", 36: "hex_m36"}
ALL_BORES = list(BORE.values())
ALL_HEX = list(HEX.values())
# Spawn regions in the task files' reference layout (as the practice tasks): R1 target, R2 decoy / second bolt,
# R3 nut or washer, R4 a fourth part. R1 is nearer both the tray and the robot base than R2 by >= 9 cm.
R1, R2, R3, R4 = [0.69, -0.17], [0.67, -0.36], [0.88, -0.16], [0.88, -0.36]
JIT = [0.017, 0.017]
BOLT_DECOY = {16: 24, 24: 16, 30: 16}
NUT_DECOY = {24: 30, 30: 24, 36: 24}
CLUTTER_MIXED = ["washer_m12", "nut_m16", "washer_m20", "nut_m12"]
CLUTTER_WASHERS = ["washer_m12", "washer_m16", "washer_m20"]
CLUTTER_NUTS = ["nut_m12", "nut_m16", "nut_m20"]
# Likely hidden families (tools/predict_score.py mapping h1=stack h2=stand h3=ring|bore h4=pair) weigh 1.5, as a
# hidden task does in the judged total; public-task look-alikes 1.0; the rest 0.5 (possible but less likely).
WEIGHT = {"stack": 1.5, "stand": 1.5, "ring": 1.5, "pair": 1.5, "bore": 1.5, "public": 1.0}


def part(pid: str, kit: str, xy, pose: str = "lying") -> dict:
    return {"id": pid, "part": kit, "spawn": {"xy": list(xy), "jitter": JIT, "yaw_jitter_deg": 90, "pose": pose}}


def bolt_ref(kind: str, size: int, rule: str = "", i: int = 0) -> str:
    """The bolt's name in phrasing i of a pool."""
    if kind == "size":
        return f"the M{size} bolt"
    if kind == "rule":
        return f"the {rule} bolt" if i != 1 else f"the {rule} of the two bolts"
    if kind == "pos":
        return "the bolt nearer the tray" if i != 1 else "the bolt nearer the robot"
    return "the bolt"


def nut_ref(kind: str, size: int, rule: str = "", i: int = 0) -> str:
    if kind == "size":
        return f"the M{size} nut"
    if kind == "rule":
        return f"the {rule} nut" if i != 1 else f"the {rule} of the two nuts"
    if kind == "pos":
        return "the nut nearer the tray" if i != 1 else "the nut nearer the robot"
    return "the nut"


TRAY_T = ["Put {X} in the tray.", "Pick up {X} and place it in the tray.", "Set {X} down in the tray."]
STAND_T = ["Stand {X} on its head in the tray.", "Place {X} in the tray, standing on its head.",
           "Set {X} upright on its head inside the tray."]
BORE_T = ["Insert {X} into the hole that matches its size.", "Put {X} in its matching hole.", "Seat {X} in its hole."]
POCKET_T = ["Seat {X} in the hex pocket that matches its size.", "Put {X} in its matching hex pocket.",
            "Place {X} in its hex pocket."]


def cap(s: str) -> str:
    return s[0].upper() + s[1:]


def pool(templates, ref) -> list[str]:
    return [cap(t.format(X=ref(i))) for i, t in enumerate(templates)]


class Cells:
    def __init__(self):
        self.cells: list[dict] = []

    def add(self, cid: str, *, goal_type: str, family: str, poses: dict, sizes: str, wording: str, variant: str,
            parts: list, goals: list, instructions: list[str], decoys: list | None = None, ordered: bool = False,
            clutter: list[str] | None = None, swap: bool = True, public: bool = False, weight: float | None = None,
            note: str = "", n_eval: int = 2, n_public: int = 1, suite: str = "core"):
        task = {"task_id": cid, "kind": "tabletop", "visibility": "public",
                "description": f"coverage cell: {goal_type} / {sizes} / start {poses} / {wording} wording / {variant}",
                "instructions": instructions, "parts": parts, "goals": goals, "ordered": ordered,
                "clutter": [{"part": p} for p in (CLUTTER_MIXED if clutter is None else clutter)]}
        if decoys:
            task["decoys"] = decoys
        if swap and len(parts) >= 2:
            task["spawn_swap"] = True
        if weight is None:
            weight = WEIGHT.get(family if family in WEIGHT else goal_type, 0.5)
            if public:
                weight = max(weight, 1.0)
        h = zlib.crc32(cid.encode()) % 40
        self.cells.append({"cell": cid, "goal_type": goal_type, "family": family, "n_place": len(goals),
                           "start_pose": "+".join(f"{k}:{v}" for k, v in poses.items()), "sizes": sizes,
                           "wording": wording, "variant": variant, "ordered": ordered, "weight": weight,
                           "public": public, "seeds_eval": [2 * h + i for i in range(n_eval)],
                           "seeds_public": [2 * h + n_eval + i for i in range(n_public)] if public else [], "suite": suite,
                           "note": note, "task": task})


def expected_family(goals: list, parts: list, wording: str) -> str:
    """The router family (policy/router.py family()) the cell's true goals belong to."""
    kit = {p["id"]: p["part"] for p in parts}
    shape = {k: v.split("_")[0] for k, v in kit.items()}
    if len(goals) == 1:
        g = goals[0]
        if shape[g["part"]] == "washer" and g.get("on") and "seat" not in g:
            return "ring"
        if shape[g["part"]] == "bolt" and g.get("pose") == "standing":
            return "stand"
    if len(goals) == 2 and shape[goals[0]["part"]] == "washer" and goals[1].get("on"):
        return "stack"
    if any(g.get("seat") == "hex_m36" for g in goals):
        return "m36"
    if (len(goals) == 2 and {shape[g["part"]] for g in goals} == {"bolt", "nut"}
            and all(g.get("seat", "").startswith("bore" if shape[g["part"]] == "bolt" else "hex") for g in goals)
            and wording == "size"):
        return "pair"
    if all(g.get("seat") == "tray" and not g.get("pose") for g in goals):
        return "tray"
    return "other"


def build() -> list[dict]:
    C = Cells()
    poses_bolt = ("lying", "standing", "leaning")

    # ---- single placements: bolt -> tray (size), the public P1 shape (bare 'the bolt', M30 alone), rule
    for s in (16, 24, 30):
        for p in poses_bolt:
            d = BOLT_DECOY[s]
            C.add(f"tray_b{s}_{p}_size", goal_type="tray", family="tray", poses={"bolt": p}, sizes=f"M{s}", wording="size",
                  variant="decoy bolt", parts=[part("bolt", BOLTS[s], R1, p), part("decoy", BOLTS[d], R2)],
                  goals=[{"part": "bolt", "seat": "tray"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
                  instructions=pool(TRAY_T, lambda i: bolt_ref("size", s, i=i)), public=(p == "leaning" and s == 16))
    for p in poses_bolt:
        C.add(f"p1_bolt_{p}", goal_type="tray", family="tray", poses={"bolt": p}, sizes="M30", wording="bare",
              variant="P1 public shape, no decoy", parts=[part("bolt", BOLTS[30], [0.72, -0.22], p)],
              goals=[{"part": "bolt", "seat": "tray"}], clutter=["nut_m12", "nut_m16", "nut_m20", "nut_m24"],
              instructions=["Pick up the bolt and place it in the tray.", "Drop the bolt into the tray.",
                            "Carry the bolt over to the tray."], public=True, weight=1.0)
    C.add("p1_washer_lying", goal_type="tray", family="tray", poses={"washer": "lying"}, sizes="M33", wording="bare",
          variant="P1 public shape, no decoy", parts=[part("washer", "washer_m33", [0.72, -0.22])],
          goals=[{"part": "washer", "seat": "tray"}], clutter=["nut_m12", "nut_m16", "nut_m20", "nut_m24"],
          instructions=["Pick up the washer and place it in the tray.", "Move the washer to the tray.",
                        "Set the washer down in the tray."], public=True, weight=1.0)
    for rule, s, d in (("larger", 30, 16), ("shorter", 16, 24)):
        C.add(f"tray_b{s}_lying_rule_{rule}", goal_type="tray", family="tray", poses={"bolt": "lying"}, sizes=f"M{s} vs M{d}",
              wording="rule", variant=f"'{rule}'", parts=[part("bolt", BOLTS[s], R1), part("decoy", BOLTS[d], R2)],
              goals=[{"part": "bolt", "seat": "tray"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
              instructions=pool(TRAY_T, lambda i: bolt_ref("rule", s, rule, i)))
    # nut -> tray, washer -> tray with a small-washer decoy
    for n in (24, 30, 36):
        for p in ("lying", "on_edge"):
            C.add(f"tray_n{n}_{p}_size", goal_type="tray", family="tray", poses={"nut": p}, sizes=f"M{n} nut", wording="size",
                  variant="decoy nut", parts=[part("nut", NUTS[n], R1, p), part("decoy", NUTS[NUT_DECOY[n]], R2)],
                  goals=[{"part": "nut", "seat": "tray"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
                  clutter=CLUTTER_WASHERS, instructions=pool(TRAY_T, lambda i: nut_ref("size", n, i=i)))
    C.add("tray_w33_lying_rule", goal_type="tray", family="tray", poses={"washer": "lying"}, sizes="M33 vs M20 washer",
          wording="rule", variant="decoy M20 washer", parts=[part("washer", "washer_m33", R1), part("decoy", "washer_m20", R2)],
          goals=[{"part": "washer", "seat": "tray"}], decoys=[{"part": "decoy", "not_in": ["tray"]}], clutter=CLUTTER_NUTS,
          instructions=["Put the larger washer in the tray.", "Pick up the larger of the two washers and place it in the tray.",
                        "Set the M33 washer down in the tray."])

    # ---- stand (likely hidden h2): every size x pose, size wording; rule, position, no-decoy variants
    for s in (16, 24, 30):
        for p in poses_bolt:
            d = BOLT_DECOY[s]
            C.add(f"stand_{s}_{p}_size", goal_type="stand", family="stand", poses={"bolt": p}, sizes=f"M{s}", wording="size",
                  variant="decoy bolt", parts=[part("bolt", BOLTS[s], R1, p), part("decoy", BOLTS[d], R2)],
                  goals=[{"part": "bolt", "seat": "tray", "pose": "standing"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
                  instructions=pool(STAND_T, lambda i: bolt_ref("size", s, i=i)), public=(p != "standing" or s == 24))
    for rule, s, d, p in (("smaller", 16, 30, "lying"), ("longer", 30, 24, "lying"), ("larger", 24, 16, "leaning")):
        C.add(f"stand_{s}_{p}_rule_{rule}", goal_type="stand", family="stand", poses={"bolt": p}, sizes=f"M{s} vs M{d}",
              wording="rule", variant=f"'{rule}'", parts=[part("bolt", BOLTS[s], R1, p), part("decoy", BOLTS[d], R2)],
              goals=[{"part": "bolt", "seat": "tray", "pose": "standing"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
              instructions=pool(STAND_T, lambda i: bolt_ref("rule", s, rule, i)), n_eval=3)
    C.add("stand_24_lying_pos", goal_type="stand", family="stand", poses={"bolt": "lying"}, sizes="M24 vs M16", wording="pos",
          variant="'nearer the tray/robot'", parts=[part("bolt", BOLTS[24], R1), part("decoy", BOLTS[16], R2)],
          goals=[{"part": "bolt", "seat": "tray", "pose": "standing"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
          instructions=pool(STAND_T, lambda i: bolt_ref("pos", 24, i=i)), swap=False, n_eval=3)
    # Two bolts of different sizes told apart by a size rule or a position only (the probable hidden-2 wording:
    # 'Stand the larger bolt on its head in the tray'): the full rule x start-pose grid and nearer-robot/-tray, 3 seeds.
    for rule, s, d, p in (("larger", 30, 16, "lying"), ("larger", 24, 16, "standing"), ("smaller", 16, 24, "standing"),
                          ("smaller", 16, 30, "leaning"), ("shorter", 16, 24, "lying"), ("shorter", 24, 30, "standing"),
                          ("shorter", 24, 30, "leaning"), ("longer", 30, 16, "standing"), ("longer", 30, 24, "leaning")):
        C.add(f"stand_{s}_{p}_rule_{rule}", goal_type="stand", family="stand", poses={"bolt": p}, sizes=f"M{s} vs M{d}",
              wording="rule", variant=f"'{rule}'", parts=[part("bolt", BOLTS[s], R1, p), part("decoy", BOLTS[d], R2)],
              goals=[{"part": "bolt", "seat": "tray", "pose": "standing"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
              instructions=pool(STAND_T, lambda i: bolt_ref("rule", s, rule, i)), n_eval=3)
    for where, s, d, p in (("robot", 30, 16, "lying"), ("robot", 16, 30, "standing"), ("robot", 24, 30, "leaning"),
                           ("tray", 16, 24, "standing"), ("tray", 30, 24, "leaning")):
        C.add(f"stand_{s}_{p}_pos_{where}", goal_type="stand", family="stand", poses={"bolt": p}, sizes=f"M{s} vs M{d}",
              wording="pos", variant=f"'nearer the {where}'", parts=[part("bolt", BOLTS[s], R1, p), part("decoy", BOLTS[d], R2)],
              goals=[{"part": "bolt", "seat": "tray", "pose": "standing"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
              instructions=pool(STAND_T, lambda i: f"the bolt nearer the {where}"), swap=False, n_eval=3)
    for s, p in ((30, "lying"), (16, "standing")):
        C.add(f"stand_{s}_{p}_bare", goal_type="stand", family="stand", poses={"bolt": p}, sizes=f"M{s}", wording="bare",
              variant="no decoy", parts=[part("bolt", BOLTS[s], R1, p)],
              goals=[{"part": "bolt", "seat": "tray", "pose": "standing"}], clutter=CLUTTER_MIXED,
              instructions=pool(STAND_T, lambda i: "the bolt"))

    # ---- bore (likely hidden h3 alternative)
    for s in (16, 24, 30):
        for p in poses_bolt:
            d = BOLT_DECOY[s]
            C.add(f"bore_{s}_{p}_size", goal_type="bore", family="other", poses={"bolt": p}, sizes=f"M{s}", wording="size",
                  variant="decoy bolt", parts=[part("bolt", BOLTS[s], R1, p), part("decoy", BOLTS[d], R2)],
                  goals=[{"part": "bolt", "seat": BORE[s]}], decoys=[{"part": "decoy", "not_in": ALL_BORES}],
                  instructions=pool(BORE_T, lambda i: bolt_ref("size", s, i=i)), public=(p == "lying"))
    for rule, s, d, p in (("smaller", 16, 24, "lying"), ("larger", 30, 24, "lying"), ("longer", 24, 16, "standing"),
                          ("shorter", 24, 30, "leaning")):
        C.add(f"bore_{s}_{p}_rule_{rule}", goal_type="bore", family="other", poses={"bolt": p}, sizes=f"M{s} vs M{d}",
              wording="rule", variant=f"'{rule}'", parts=[part("bolt", BOLTS[s], R1, p), part("decoy", BOLTS[d], R2)],
              goals=[{"part": "bolt", "seat": BORE[s]}], decoys=[{"part": "decoy", "not_in": ALL_BORES}],
              instructions=pool(BORE_T, lambda i: bolt_ref("rule", s, rule, i)))
    for s, d in ((24, 30), (16, 24)):
        C.add(f"bore_{s}_lying_pos", goal_type="bore", family="other", poses={"bolt": "lying"}, sizes=f"M{s} vs M{d}",
              wording="pos", variant="'nearer the tray/robot'", parts=[part("bolt", BOLTS[s], R1), part("decoy", BOLTS[d], R2)],
              goals=[{"part": "bolt", "seat": BORE[s]}], decoys=[{"part": "decoy", "not_in": ALL_BORES}],
              instructions=pool(BORE_T, lambda i: bolt_ref("pos", s, i=i)), swap=False)
    C.add("bore_30_lying_bare", goal_type="bore", family="other", poses={"bolt": "lying"}, sizes="M30", wording="bare",
          variant="no decoy", parts=[part("bolt", BOLTS[30], R1)], goals=[{"part": "bolt", "seat": BORE[30]}],
          instructions=pool(BORE_T, lambda i: "the bolt"))

    # ---- washer flat over a hole (alone), plus a small-washer decoy
    WH_T = ["Place the washer flat over the M{h} hole.", "Centre the washer over the M{h} hole.",
            "Lay the washer flat on top of the hole for the M{h} bolt."]
    for h in (16, 24, 30):
        C.add(f"washer_hole_{h}", goal_type="washer_hole", family="other", poses={"washer": "lying"}, sizes=f"M33 over M{h} hole",
              wording="size", variant="no decoy", parts=[part("washer", "washer_m33", R1)],
              goals=[{"part": "washer", "seat": BORE[h]}], clutter=CLUTTER_NUTS,
              instructions=[t.format(h=h) for t in WH_T], public=(h == 24))
    C.add("washer_hole_30_rule", goal_type="washer_hole", family="other", poses={"washer": "lying"}, sizes="M33 vs M20 washer",
          wording="rule", variant="decoy M20 washer", parts=[part("washer", "washer_m33", R1), part("decoy", "washer_m20", R2)],
          goals=[{"part": "washer", "seat": BORE[30]}], decoys=[{"part": "decoy", "not_in": ALL_BORES}], clutter=CLUTTER_NUTS,
          instructions=["Place the larger washer flat over the M30 hole.", "Centre the larger of the two washers over the M30 hole."])

    # ---- stack (likely hidden h1): M24/M30 x bolt pose, ordered; rule wording, unordered, no decoy
    def stack_cell(cid, s, p, wording, insts, *, d=None, ordered=True, public=False, variant="decoy bolt"):
        parts = [part("bolt", BOLTS[s], R1, p), part("washer", "washer_m33", R3)]
        dec = None
        if d:
            parts.insert(1, part("decoy", BOLTS[d], R2))
            dec = [{"part": "decoy", "not_in": ALL_BORES}]
        C.add(cid, goal_type="stack", family="stack", poses={"bolt": p, "washer": "lying"}, sizes=f"M{s}" + (f" vs M{d}" if d else ""),
              wording=wording, variant=variant + ("" if ordered else ", unordered"), parts=parts,
              goals=[{"part": "washer", "seat": BORE[s]}, {"part": "bolt", "seat": BORE[s], "on": "washer"}], decoys=dec,
              ordered=ordered, clutter=CLUTTER_NUTS, instructions=insts, public=public)

    for s in (24, 30):
        for p in poses_bolt:
            stack_cell(f"stack_{s}_{p}_size", s, p, "size",
                       [f"Centre the washer over the M{s} hole, then insert the M{s} bolt through it.",
                        f"Place the washer flat over the M{s} hole, then insert the M{s} bolt through the washer into the hole.",
                        f"Put the washer over the hole that matches the M{s} bolt and insert the bolt through it."],
                       d=16, public=(p != "standing" or s == 24))
    stack_cell("stack_30_lying_rule_larger", 30, "lying", "rule",
               ["Centre the washer over the hole that matches the larger bolt, then insert the larger bolt through it.",
                "Place the washer flat over the larger bolt's hole, then insert that bolt through the washer."], d=24,
               variant="'larger', decoy M24")
    stack_cell("stack_24_lying_rule_smaller", 24, "lying", "rule",
               ["Centre the washer over the hole that matches the smaller bolt, then insert the smaller bolt through it.",
                "Place the washer flat over the smaller bolt's hole, then insert that bolt through the washer."], d=30,
               variant="'smaller', decoy M30")
    stack_cell("stack_24_lying_unordered", 24, "lying", "size",
               ["Insert the M24 bolt into its hole through the washer, with the washer lying flat under its head.",
                "Seat the M24 bolt in its matching hole with the washer between its head and the fixture."], d=16, ordered=False)
    stack_cell("stack_30_standing_bare", 30, "standing", "bare",
               ["Centre the washer over the hole that matches the bolt, then insert the bolt through it.",
                "Place the washer flat over the bolt's matching hole, then insert the bolt through the washer."],
               variant="no decoy")

    # ---- ring (likely hidden h3): bolt must start standing; size / bare / rule, decoy lying or none
    RING_S = ["Place the washer around the standing M{s} bolt.", "Put the washer onto the M{s} bolt standing on its head.",
              "Slide the washer over the standing M{s} bolt so it rests on the head."]
    for s in (24, 30):
        C.add(f"ring_{s}_standing_size", goal_type="ring", family="ring", poses={"bolt": "standing", "washer": "lying"},
              sizes=f"M{s} vs M16", wording="size", variant="decoy bolt lying",
              parts=[part("bolt", BOLTS[s], R1, "standing"), part("decoy", BOLTS[16], R2), part("washer", "washer_m33", R3)],
              goals=[{"part": "washer", "on": "bolt"}], decoys=[{"part": "decoy", "not_in": ["tray"]}], clutter=CLUTTER_NUTS,
              instructions=[t.format(s=s) for t in RING_S], public=True)
        C.add(f"ring_{s}_standing_bare", goal_type="ring", family="ring", poses={"bolt": "standing", "washer": "lying"},
              sizes=f"M{s}", wording="bare", variant="no decoy",
              parts=[part("bolt", BOLTS[s], R1, "standing"), part("washer", "washer_m33", R3)],
              goals=[{"part": "washer", "on": "bolt"}], clutter=CLUTTER_NUTS,
              instructions=["Place the washer around the standing bolt.", "Put the washer on the bolt standing on its head.",
                            "Slide the washer down over the standing bolt."])
    C.add("ring_30_standing_rule_larger", goal_type="ring", family="ring", poses={"bolt": "standing", "washer": "lying"},
          sizes="M30 vs M24", wording="rule", variant="'larger', decoy M24 lying",
          parts=[part("bolt", BOLTS[30], R1, "standing"), part("decoy", BOLTS[24], R2), part("washer", "washer_m33", R3)],
          goals=[{"part": "washer", "on": "bolt"}], decoys=[{"part": "decoy", "not_in": ["tray"]}], clutter=CLUTTER_NUTS,
          instructions=["Place the washer around the larger bolt.", "Put the washer onto the larger of the two bolts.",
                        "Slide the washer over the longer bolt so it rests on its head."])
    C.add("ring_24_standing_decoy_standing", goal_type="ring", family="ring", poses={"bolt": "standing", "washer": "lying", "decoy": "standing"},
          sizes="M24 vs M30 (both standing)", wording="size", variant="decoy bolt also standing",
          parts=[part("bolt", BOLTS[24], R1, "standing"), part("decoy", BOLTS[30], R2, "standing"), part("washer", "washer_m33", R3)],
          goals=[{"part": "washer", "on": "bolt"}], decoys=[{"part": "decoy", "not_in": ["tray"]}], clutter=CLUTTER_NUTS,
          instructions=[t.format(s=24) for t in RING_S])
    C.add("ring_30_standing_nut_decoy", goal_type="ring", family="ring", poses={"bolt": "standing", "washer": "lying"},
          sizes="M30 + M30 nut", wording="size", variant="nut on the table (decoy)",
          parts=[part("bolt", BOLTS[30], R1, "standing"), part("decoy", NUTS[30], R2), part("washer", "washer_m33", R3)],
          goals=[{"part": "washer", "on": "bolt"}], decoys=[{"part": "decoy", "not_in": ALL_HEX + ["tray"]}],
          clutter=["washer_m12", "washer_m20"], instructions=[t.format(s=30) for t in RING_S])

    # ---- pocket (nut -> its hex pocket)
    for n in (24, 30, 36):
        for p in ("lying", "on_edge"):
            C.add(f"pocket_{n}_{p}_size", goal_type="pocket", family="m36" if n == 36 else "other", poses={"nut": p},
                  sizes=f"M{n} nut", wording="size", variant="decoy nut",
                  parts=[part("nut", NUTS[n], R1, p), part("decoy", NUTS[NUT_DECOY[n]], R2)],
                  goals=[{"part": "nut", "seat": HEX[n]}], decoys=[{"part": "decoy", "not_in": ALL_HEX}],
                  clutter=CLUTTER_WASHERS, instructions=pool(POCKET_T, lambda i: nut_ref("size", n, i=i)), public=(p == "lying"))
    for rule, n, d in (("larger", 36, 30), ("smaller", 24, 36)):
        C.add(f"pocket_{n}_lying_rule_{rule}", goal_type="pocket", family="m36" if n == 36 else "other", poses={"nut": "lying"},
              sizes=f"M{n} vs M{d} nut", wording="rule", variant=f"'{rule}'",
              parts=[part("nut", NUTS[n], R1), part("decoy", NUTS[d], R2)], goals=[{"part": "nut", "seat": HEX[n]}],
              decoys=[{"part": "decoy", "not_in": ALL_HEX}], clutter=CLUTTER_WASHERS,
              instructions=pool(POCKET_T, lambda i: nut_ref("rule", n, rule, i)))
    C.add("pocket_30_lying_pos", goal_type="pocket", family="other", poses={"nut": "lying"}, sizes="M30 vs M24 nut",
          wording="pos", variant="'nearer the tray/robot'", parts=[part("nut", NUTS[30], R1), part("decoy", NUTS[24], R2)],
          goals=[{"part": "nut", "seat": HEX[30]}], decoys=[{"part": "decoy", "not_in": ALL_HEX}], clutter=CLUTTER_WASHERS,
          instructions=pool(POCKET_T, lambda i: nut_ref("pos", 30, i=i)), swap=False)
    C.add("pocket_30_on_edge_bare", goal_type="pocket", family="other", poses={"nut": "on_edge"}, sizes="M30 nut", wording="bare",
          variant="no decoy", parts=[part("nut", NUTS[30], R1, "on_edge")], goals=[{"part": "nut", "seat": HEX[30]}],
          clutter=CLUTTER_WASHERS, instructions=pool(POCKET_T, lambda i: "the nut"))

    # ---- pair (likely hidden h4): bolt + nut by size, every size combo lying; poses on some; order on some
    PAIR_T = ["Insert the M{b} bolt into the hole that matches its size, then seat the M{n} nut in the hex pocket that matches its size.",
              "Put the M{b} bolt in its matching hole and the M{n} nut in its matching hex pocket.",
              "Seat the M{n} nut in its hex pocket and the M{b} bolt in its hole."]
    PAIR_NB = ["Seat the M{n} nut in its hex pocket, then insert the M{b} bolt into its hole.",
               "First put the M{n} nut in the hex pocket that matches its size, then the M{b} bolt in the hole that matches its size."]

    def pair_cell(b, n, bp="lying", np_="lying", ordered=False, nut_first=False, public=False):
        d = BOLT_DECOY[b]
        tag = f"pair_{b}_{n}_{bp}_{np_}" + ("_nb" if nut_first else ("_ord" if ordered else ""))
        goals = [{"part": "bolt", "seat": BORE[b]}, {"part": "nut", "seat": HEX[n]}]
        if nut_first:
            goals = goals[::-1]
        C.add(tag, goal_type="pair", family=expected_family(goals, [{"id": "bolt", "part": BOLTS[b]}, {"id": "nut", "part": NUTS[n]}], "size"),
              poses={"bolt": bp, "nut": np_}, sizes=f"M{b} bolt + M{n} nut (decoy M{d})", wording="size",
              variant="decoy bolt" + (", ordered" if ordered or nut_first else ""),
              parts=[part("bolt", BOLTS[b], R1, bp), part("decoy", BOLTS[d], R2), part("nut", NUTS[n], R3, np_)],
              goals=goals, decoys=[{"part": "decoy", "not_in": ALL_BORES}], ordered=ordered or nut_first,
              clutter=CLUTTER_WASHERS, instructions=[t.format(b=b, n=n) for t in (PAIR_NB if nut_first else PAIR_T)],
              public=public)

    for b in (16, 24, 30):
        for n in (24, 30, 36):
            pair_cell(b, n, public=(b, n) in ((16, 30), (24, 36), (30, 24)))
    for b, n, bp, np_ in ((16, 24, "leaning", "lying"), (24, 30, "standing", "lying"), (30, 36, "leaning", "lying"),
                          (24, 24, "lying", "on_edge"), (16, 36, "lying", "on_edge"), (30, 30, "standing", "on_edge"),
                          (24, 30, "leaning", "on_edge")):
        pair_cell(b, n, bp, np_, public=(b, n, bp) in ((16, 24, "leaning"), (24, 30, "leaning")))
    pair_cell(24, 30, ordered=True)
    pair_cell(16, 36, nut_first=True)

    # ---- the public P2 shape (bolt_and_nut_to_fixture): rule / bare / position refs, M16 + M30 nut, M24 decoy
    def fixture_cell(cid, insts, bp, np_, wording, *, b=16, d=24, n=30, swap=True, public=True, variant="P2 public shape"):
        C.add(cid, goal_type="fixture", family="m36" if n == 36 else "other", poses={"bolt": bp, "nut": np_},
              sizes=f"M{b} bolt + M{n} nut (decoy M{d})", wording=wording, variant=variant,
              parts=[part("bolt", BOLTS[b], [0.70, -0.15], bp), part("decoy", BOLTS[d], [0.70, -0.34]),
                     part("nut", NUTS[n], [0.87, -0.07], np_)],
              goals=[{"part": "bolt", "seat": BORE[b]}, {"part": "nut", "seat": HEX[n]}],
              decoys=[{"part": "decoy", "not_in": ALL_BORES}], clutter=CLUTTER_WASHERS, instructions=insts, swap=swap,
              public=public, weight=1.0)

    P2_RULE = ["Insert the smaller bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size.",
               "Put the smaller of the two bolts in its matching hole, then the nut in its matching hex pocket.",
               "Seat the nut in its hex pocket and the smaller bolt in its hole."]
    for bp in ("lying", "leaning"):
        for np_ in ("lying", "on_edge"):
            fixture_cell(f"p2_{bp}_{np_}_rule", P2_RULE, bp, np_, "rule")
    fixture_cell("p2_lying_lying_shorter", ["Insert the shorter bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size.",
                                            "Put the shorter bolt in its matching hole and the nut in its matching hex pocket."],
                 "lying", "lying", "rule")
    fixture_cell("p2_lying_lying_pos", ["Insert the bolt nearer the tray into the hole that matches its size, then seat the nut in the hex pocket that matches its size.",
                                        "Put the bolt nearer the tray in its matching hole and the nut in its matching hex pocket."],
                 "lying", "lying", "pos", swap=False)
    fixture_cell("p2like_30_36_larger", ["Insert the larger bolt into the hole that matches its size, then seat the nut in the hex pocket that matches its size.",
                                         "Put the longer of the two bolts in its matching hole and the nut in its matching hex pocket."],
                 "lying", "lying", "rule", b=30, d=16, n=36, public=False, variant="P2 shape, 'larger', M36 nut")
    fixture_cell("p2like_24_24_larger_standing", ["Insert the larger bolt into its matching hole and seat the nut in its matching hex pocket.",
                                                  "Put the larger bolt in the hole that matches its size, then the nut in the hex pocket that matches its size."],
                 "standing", "on_edge", "rule", b=24, d=16, n=24, public=False, variant="P2 shape, 'larger', standing bolt")

    # ---- two placements of one kind, and mixed goal types
    C.add("tray2_b24_n30", goal_type="tray2", family="tray", poses={"bolt": "lying", "nut": "lying"}, sizes="M24 bolt + M30 nut",
          wording="size", variant="decoy bolt", parts=[part("bolt", BOLTS[24], R1), part("decoy", BOLTS[16], R2), part("nut", NUTS[30], R3)],
          goals=[{"part": "bolt", "seat": "tray"}, {"part": "nut", "seat": "tray"}], decoys=[{"part": "decoy", "not_in": ["tray"]}],
          clutter=CLUTTER_WASHERS, instructions=["Put the M24 bolt and the M30 nut in the tray.",
                                                 "Place the M24 bolt in the tray, then the M30 nut.",
                                                 "Move the M30 nut and the M24 bolt to the tray."], public=True, weight=1.0)
    C.add("tray2_b30_w33_standing", goal_type="tray2", family="tray", poses={"bolt": "standing", "washer": "lying"}, sizes="M30 bolt + M33 washer",
          wording="bare", variant="no decoy", parts=[part("bolt", BOLTS[30], R1, "standing"), part("washer", "washer_m33", R3)],
          goals=[{"part": "bolt", "seat": "tray"}, {"part": "washer", "seat": "tray"}], clutter=CLUTTER_NUTS,
          instructions=["Put the bolt and the washer in the tray.", "Place the washer in the tray, then the bolt."])
    C.add("tray2_n24_n36", goal_type="tray2", family="tray", poses={"nut_a": "on_edge", "nut_b": "lying"}, sizes="M24 + M36 nut",
          wording="size", variant="two nuts", parts=[part("nut_a", NUTS[24], R1, "on_edge"), part("nut_b", NUTS[36], R2)],
          goals=[{"part": "nut_a", "seat": "tray"}, {"part": "nut_b", "seat": "tray"}], clutter=CLUTTER_WASHERS,
          instructions=["Put the M24 nut and the M36 nut in the tray.", "Place both nuts in the tray."])
    for a, b, pa, pb in ((16, 30, "lying", "lying"), (24, 30, "standing", "lying"), (16, 24, "leaning", "lying")):
        C.add(f"bolts2_{a}_{b}_{pa}_{pb}", goal_type="bolts2", family="other", poses={f"bolt{a}": pa, f"bolt{b}": pb},
              sizes=f"M{a} + M{b} bolts", wording="size", variant="two bolts, no decoy",
              parts=[part("bolt_a", BOLTS[a], R1, pa), part("bolt_b", BOLTS[b], R2, pb)],
              goals=[{"part": "bolt_a", "seat": BORE[a]}, {"part": "bolt_b", "seat": BORE[b]}],
              instructions=[f"Insert the M{a} bolt and the M{b} bolt into the holes that match their sizes.",
                            f"Put the M{a} bolt in its matching hole, then the M{b} bolt in its matching hole.",
                            f"Seat the M{b} bolt and the M{a} bolt in their holes."], public=(a == 16 and b == 30))
    for a, b, pa, pb in ((24, 36, "lying", "lying"), (30, 36, "on_edge", "lying")):
        C.add(f"nuts2_{a}_{b}_{pa}_{pb}", goal_type="nuts2", family="m36", poses={f"nut{a}": pa, f"nut{b}": pb},
              sizes=f"M{a} + M{b} nuts", wording="size", variant="two nuts, no decoy",
              parts=[part("nut_a", NUTS[a], R1, pa), part("nut_b", NUTS[b], R2, pb)],
              goals=[{"part": "nut_a", "seat": HEX[a]}, {"part": "nut_b", "seat": HEX[b]}], clutter=CLUTTER_WASHERS,
              instructions=[f"Seat the M{a} nut and the M{b} nut in the hex pockets that match their sizes.",
                            f"Put the M{a} nut in its matching hex pocket, then the M{b} nut in its matching hex pocket.",
                            f"Place the M{b} nut and the M{a} nut in their hex pockets."])
    C.add("mixed_bore24_washer16", goal_type="mixed", family="other", poses={"bolt": "lying", "washer": "lying"},
          sizes="M24 bolt + washer over M16 hole", wording="size", variant="bore + washer over another hole",
          parts=[part("bolt", BOLTS[24], R1), part("decoy", BOLTS[30], R2), part("washer", "washer_m33", R3)],
          goals=[{"part": "bolt", "seat": BORE[24]}, {"part": "washer", "seat": BORE[16]}], decoys=[{"part": "decoy", "not_in": ALL_BORES}],
          clutter=CLUTTER_NUTS, instructions=["Insert the M24 bolt into its matching hole, then place the washer flat over the M16 hole.",
                                              "Place the washer flat over the M16 hole and put the M24 bolt in its matching hole."])
    C.add("mixed_stand24_pocket30", goal_type="mixed", family="other", poses={"bolt": "lying", "nut": "lying"},
          sizes="M24 bolt stand + M30 nut pocket", wording="size", variant="stand + pocket",
          parts=[part("bolt", BOLTS[24], R1), part("decoy", BOLTS[16], R2), part("nut", NUTS[30], R3)],
          goals=[{"part": "bolt", "seat": "tray", "pose": "standing"}, {"part": "nut", "seat": HEX[30]}],
          decoys=[{"part": "decoy", "not_in": ["tray"] + ALL_BORES}], clutter=CLUTTER_WASHERS,
          instructions=["Stand the M24 bolt on its head in the tray, then seat the M30 nut in its hex pocket.",
                        "Seat the M30 nut in its matching hex pocket and stand the M24 bolt on its head in the tray."])
    C.add("mixed_bore30_nut24tray", goal_type="mixed", family="other", poses={"bolt": "standing", "nut": "on_edge"},
          sizes="M30 bolt hole + M24 nut tray", wording="size", variant="bore + nut to tray",
          parts=[part("bolt", BOLTS[30], R1, "standing"), part("nut", NUTS[24], R3, "on_edge")],
          goals=[{"part": "bolt", "seat": BORE[30]}, {"part": "nut", "seat": "tray"}], clutter=CLUTTER_WASHERS,
          instructions=["Insert the M30 bolt into its matching hole and put the M24 nut in the tray.",
                        "Put the M24 nut in the tray, then insert the M30 bolt into the hole that matches its size."])
    C.add("mixed_pocket36_washer_tray", goal_type="mixed", family="m36", poses={"nut": "lying", "washer": "lying"},
          sizes="M36 nut pocket + washer tray", wording="size", variant="pocket + washer to tray",
          parts=[part("nut", NUTS[36], R1), part("washer", "washer_m33", R3)],
          goals=[{"part": "nut", "seat": HEX[36]}, {"part": "washer", "seat": "tray"}], clutter=["nut_m12", "nut_m16"],
          instructions=["Seat the M36 nut in its hex pocket, then put the washer in the tray.",
                        "Put the washer in the tray and the M36 nut in its matching hex pocket."])

    # ---- suite "ring2": a washer onto a standing bolt PLUS a second goal (none of the cells above pairs them).
    # Engine rules (tabletop._parse_goal / _check_stacks): the washer goal is {washer, on: bolt}; that bolt must start
    # 'standing' (no pose mix) and have NO goal of its own, and the M33 washer fits only over the M24 / M30 shank (an
    # M16 head is 24 mm across, under the 34 mm bore). So "stand the bolt in the tray, then put the washer on it" is
    # NOT expressible; the second goal is on another part: a second bolt into its hole, to the tray, or stood in the
    # tray (lying / leaning / standing start), or a nut into its pocket; ordered or not; size / rule / position names;
    # with or without a decoy bolt (4 parts max). 4 eval + 2 public seeds per cell, 3-4 phrasings each, the last a
    # novel paraphrase.
    R4 = [0.88, -0.36]
    RING_W = {  # ref -> phrasings of the washer goal alone (lower-case start, no full stop), for joining
        "size": ["place the washer around the standing M{b} bolt", "put the washer onto the M{b} bolt standing on its head",
                 "slide the washer over the standing M{b} bolt", "drop the washer over the shank of the upright M{b} bolt"],
        "rule": ["place the washer around the {r} bolt", "put the washer onto the {r} bolt",
                 "slide the washer over the {r} of the two bolts", "drop the washer over the shank of the {r} bolt"],
        "pos": ["place the washer around the bolt nearer the {w}", "put the washer onto the bolt nearer the {w}",
                "slide the washer over the bolt nearer the {w}", "drop the washer over the shank of the bolt nearer the {w}"],
    }
    SECOND_W = {  # second goal phrasings; {X} = the other part's name
        "hole": ["insert {X} into the hole that matches its size", "put {X} in its matching hole", "seat {X} in its hole",
                 "push {X} home in the hole sized for it"],
        "tray": ["put {X} in the tray", "set {X} down in the tray", "place {X} in the tray", "drop {X} into the tray"],
        "stand": ["stand {X} on its head in the tray", "set {X} upright on its head inside the tray",
                  "place {X} in the tray, standing on its head", "leave {X} in the tray resting on its head, shank up"],
        "pocket": ["seat {X} in the hex pocket that matches its size", "put {X} in its matching hex pocket",
                   "place {X} in its hex pocket", "drop {X} into the hex pocket cut for it"],
    }
    JOIN = [("{a}, then {b}.", True), ("{a} and {b}.", False), ("{a}, then {b}.", True), ("First {a}; after that, {b}.", True)]

    def ring2(cid, *, b, other, okind, ogoal, opose="lying", ref="size", rule="", where="tray", oref=None, ordered=False,
              first="ring", decoy=None, swap=True, variant=""):
        """b: ring bolt size; other: second part size (bolt mm or 'n24' style nut); ogoal hole/tray/stand/pocket."""
        parts = [part("bolt", BOLTS[b], R1, "standing"), part("washer", "washer_m33", R3)]
        if okind == "bolt":
            parts.insert(1, part("other", BOLTS[other], R2, opose))
            oname = oref or f"the M{other} bolt"
            oseat = {"hole": BORE[other], "tray": "tray", "stand": "tray"}[ogoal]
            ogoal_d = {"part": "other", "seat": oseat} | ({"pose": "standing"} if ogoal == "stand" else {})
        else:
            parts.insert(1, part("other", NUTS[other], R2, opose))
            oname = oref or f"the M{other} nut"
            ogoal_d = {"part": "other", "seat": HEX[other] if ogoal == "pocket" else "tray"}
        dec = []
        if decoy:
            parts.append(part("decoy", BOLTS[decoy], R4))
            dec = [{"part": "decoy", "not_in": ALL_BORES + ["tray"]}]
        wgoal = {"part": "washer", "on": "bolt"}
        goals = [wgoal, ogoal_d] if first == "ring" else [ogoal_d, wgoal]
        insts = []
        for i in range(4):
            a = RING_W[ref][i].format(b=b, r=rule, w=where)
            o = SECOND_W[ogoal][i].format(X=oname)
            tmpl, _ = JOIN[i] if ordered else (["{a} and {b}.", "{a}, and {b}.", "{a}; also {b}.", "{a} and {b}."][i], False)
            x, y = (a, o) if first == "ring" else (o, a)
            t = tmpl.format(a=x, b=y)
            insts.append(t[0].upper() + t[1:])
        poses = {"bolt": "standing", "other": opose}
        C.add(cid, goal_type="ring2", family="other", poses=poses, sizes=f"ring M{b} + {okind} {other} -> {ogoal}",
              wording=ref, variant=variant or f"{ogoal}{', ordered ' + first + ' first' if ordered else ''}"
              + (f", decoy M{decoy}" if decoy else ""), parts=parts, goals=goals, decoys=dec or None, ordered=ordered,
              clutter=CLUTTER_NUTS if okind == "bolt" else ["washer_m12", "washer_m20"], instructions=insts, swap=swap,
              public=True, weight=1.5, n_eval=4, n_public=2, suite="ring2")

    # a second bolt into its hole
    ring2("r2_30_h16_lying", b=30, other=16, okind="bolt", ogoal="hole")
    ring2("r2_30_h16_leaning", b=30, other=16, okind="bolt", ogoal="hole", opose="leaning")
    ring2("r2_30_h16_standing", b=30, other=16, okind="bolt", ogoal="hole", opose="standing")
    ring2("r2_24_h16_lying", b=24, other=16, okind="bolt", ogoal="hole")
    ring2("r2_24_h30_lying", b=24, other=30, okind="bolt", ogoal="hole")
    ring2("r2_30_h24_lying_ord", b=30, other=24, okind="bolt", ogoal="hole", ordered=True)
    ring2("r2_30_h16_lying_boltfirst", b=30, other=16, okind="bolt", ogoal="hole", ordered=True, first="other")
    ring2("r2_30_h16_rule", b=30, other=16, okind="bolt", ogoal="hole", ref="rule", rule="larger", oref="the smaller bolt")
    ring2("r2_24_h16_rule_leaning", b=24, other=16, okind="bolt", ogoal="hole", opose="leaning", ref="rule", rule="longer",
          oref="the shorter bolt")
    ring2("r2_30_h16_pos", b=30, other=16, okind="bolt", ogoal="hole", ref="pos", where="tray", swap=False)
    ring2("r2_30_h16_decoy24", b=30, other=16, okind="bolt", ogoal="hole", decoy=24)
    # a second bolt to the tray / stood in the tray
    ring2("r2_30_t16_lying", b=30, other=16, okind="bolt", ogoal="tray")
    ring2("r2_24_t30_leaning", b=24, other=30, okind="bolt", ogoal="tray", opose="leaning")
    ring2("r2_30_t24_standing", b=30, other=24, okind="bolt", ogoal="tray", opose="standing")
    ring2("r2_30_t16_ord_trayfirst", b=30, other=16, okind="bolt", ogoal="tray", ordered=True, first="other")
    ring2("r2_24_t16_rule", b=24, other=16, okind="bolt", ogoal="tray", ref="rule", rule="larger", oref="the smaller bolt")
    ring2("r2_30_s16_lying", b=30, other=16, okind="bolt", ogoal="stand")
    ring2("r2_24_s16_leaning", b=24, other=16, okind="bolt", ogoal="stand", opose="leaning")
    ring2("r2_30_s24_standing", b=30, other=24, okind="bolt", ogoal="stand", opose="standing")
    # a nut into its pocket
    ring2("r2_30_p24_lying", b=30, other=24, okind="nut", ogoal="pocket")
    ring2("r2_24_p36_on_edge", b=24, other=36, okind="nut", ogoal="pocket", opose="on_edge")

    for c in C.cells:   # the router family of the true goals (policy/router.py family() on a correct parse)
        t = c["task"]
        c["family"] = expected_family(t["goals"], t["parts"], c["wording"])
    return C.cells


def validate(cells: list[dict]) -> None:
    sys.path.insert(0, str(ENGINE))
    from rc_engine.tasks.tabletop import load_task_file  # the engine's own loader and checks
    ids = [c["cell"] for c in cells]
    assert len(set(ids)) == len(ids), "duplicate cell ids"
    bad = []
    for c in cells:
        path = TASK_DIR / f"{c['cell']}.json"
        try:
            t = load_task_file(path, default_visibility="public")
            assert t.task_id == c["cell"]
        except Exception as exc:  # noqa: BLE001
            bad.append(f"{c['cell']}: {exc}")
    if bad:
        raise SystemExit("invalid cells:\n  " + "\n  ".join(bad))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-only", action="store_true", help="validate the files on disk, do not rewrite them")
    a = ap.parse_args()
    cells = build()
    if not a.check_only:
        TASK_DIR.mkdir(parents=True, exist_ok=True)
        for old in TASK_DIR.glob("*.json"):
            old.unlink()
        for c in cells:
            (TASK_DIR / f"{c['cell']}.json").write_text(json.dumps(c["task"], indent=1) + "\n")
        meta = [{k: v for k, v in c.items() if k != "task"} for c in cells]
        (ROOT / "cells.json").write_text(json.dumps(meta, indent=1) + "\n")
    validate(cells)
    n_eval = sum(len(c["seeds_eval"]) for c in cells)
    n_pub = sum(len(c["seeds_public"]) for c in cells)
    by = {}
    for c in cells:
        by[c["goal_type"]] = by.get(c["goal_type"], 0) + 1
    print(f"{len(cells)} cells valid (engine loader); {n_eval} eval + {n_pub} public episodes; by goal type {by}")


if __name__ == "__main__":
    main()
