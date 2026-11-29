"""Score a parser on the blind wordings: [category, wording] pairs. Usage:
  python blind_score.py <worktree> <blind.json> [--base <base_parser_dir>] [--marks <seen.json>]
Category check (structure of the supported goals, as rc_v1 acts on them):
  stack       washer -> hole, then bolt -> hole on the washer (and lean_stack would get it: router family stack)
  stand       one bolt, pose standing, seat tray
  ring        one washer on a bolt
  pair        a bolt -> hole and a nut -> pocket (any naming)
  bore        one bolt -> hole
  pocket      one nut -> pocket
  washer_hole one washer -> hole (no base)
  tray        every goal -> tray, no pose
"""
import collections
import importlib
import importlib.util
import json
import sys
from pathlib import Path

wt, blind = sys.argv[1], sys.argv[2]
base_dir = sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else None
sys.path.insert(0, wt)
from policy.rc_v1.policy import supported  # noqa: E402

if base_dir:
    spec = importlib.util.spec_from_file_location("policy._bp", Path(base_dir) / "__init__.py",
                                                  submodule_search_locations=[base_dir])
    pkg = importlib.util.module_from_spec(spec)
    sys.modules["policy._bp"] = pkg
    spec.loader.exec_module(pkg)
    parse_goals = importlib.import_module("policy._bp.instructions").parse_goals
else:
    from policy.rc_v1.instructions import parse_goals


def structure(goals):
    g = goals
    if len(g) == 2 and g[0]["shape"] == "washer" and g[0]["seat"] == "hole" and g[1]["shape"] == "bolt" \
            and g[1].get("on") == "washer" and g[1]["seat"] == "hole":
        return "stack"
    if len(g) == 1 and g[0]["shape"] == "bolt" and g[0].get("pose") == "standing" and g[0]["seat"] == "tray":
        return "stand"
    if len(g) == 1 and g[0]["shape"] == "washer" and g[0].get("on") == "bolt":
        return "ring"
    if len(g) == 2 and {x["shape"] for x in g} == {"bolt", "nut"} and all(
            x["seat"] == ("hole" if x["shape"] == "bolt" else "pocket") and not x.get("on") for x in g):
        return "pair"
    if len(g) == 1 and g[0]["shape"] == "bolt" and g[0]["seat"] == "hole" and not g[0].get("on"):
        return "bore"
    if len(g) == 1 and g[0]["shape"] == "nut" and g[0]["seat"] == "pocket":
        return "pocket"
    if len(g) == 1 and g[0]["shape"] == "washer" and g[0]["seat"] == "hole" and not g[0].get("on"):
        return "washer_hole"
    if g and all(x["seat"] == "tray" and not x.get("pose") and not x.get("on") for x in g):
        return "tray"
    return "other" if g else "NO GOALS"


def lean_route(text):
    """the router's words-only rule: family stack (parse shape, as routes() / accepts) -> lean_stack"""
    g = parse_goals(text)
    return (len(g) == 2 and g[0]["shape"] == "washer" and g[0].get("seat") == "hole"
            and g[1]["shape"] == "bolt" and g[1].get("on") == "washer")


items = json.load(open(blind))
marks = set()
if "--marks" in sys.argv:
    marks = set(json.load(open(sys.argv[sys.argv.index("--marks") + 1])))
by = collections.defaultdict(lambda: [0, 0])
misses = []
for cat, text in items:
    goals = [g for g in parse_goals(text) if supported(g)]
    got = structure(goals)
    lean = lean_route(text)
    ok = got == cat and (lean == (cat == "stack"))
    by[cat][0] += ok
    by[cat][1] += 1
    if not ok:
        misses.append((cat, got, lean, text))
tot = [sum(v[0] for v in by.values()), sum(v[1] for v in by.values())]
print("  ".join(f"{c} {v[0]}/{v[1]}" for c, v in sorted(by.items())), f"| ALL {tot[0]}/{tot[1]}")
for cat, got, lean, text in misses:
    tag = " (fixed after seeing)" if text in marks else ""
    print(f"  [{cat} -> {got}{', lean_stack' if lean else ''}] {text}{tag}")
