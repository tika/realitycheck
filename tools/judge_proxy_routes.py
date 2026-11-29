#!/usr/bin/env python3
"""Offline: which family a tree's router gives each judge-proxy phrasing (no engine, no policy load, no GPU).

  python3 tools/judge_proxy_routes.py <tree_dir_with_policy/> [--all-blind]

Loads the tree's policy/rc_v1/instructions.py and the module-level family() (and family_of(), if any) of its
policy/router.py, and prints per proxy episode (or, with --all-blind, per phrasing of the blind set) the family
and whether it is the intended one (stack / stand / ring / pair; the public tasks: tray / other). Only the
words-only family is shown: later routers add specialist_evidence() / picture vetoes on top (see the run's
'route:' notes for the real route).
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import json
import os
from collections import Counter
from pathlib import Path

JP = Path(__file__).resolve().parent / "judge_proxy"
WANT = {"stack": {"stack"}, "stand": {"stand"}, "ring": {"ring"}, "pair": {"pair", "m36"}, "tray": {"tray"},
        "fixture": {"other", "pair", "fixture"}}


def load_family(tree: Path):
    spec = importlib.util.spec_from_file_location("jp_instructions", tree / "policy" / "rc_v1" / "instructions.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    mod = ast.parse((tree / "policy" / "router.py").read_text())
    fns = [n for n in mod.body if isinstance(n, ast.FunctionDef) and n.name in ("family", "family_of")]
    ns = {"parse_goals": m.parse_goals}
    exec(compile(ast.Module(fns, []), "router_family", "exec"), ns)
    return ns["family"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("tree")
    ap.add_argument("--all-blind", action="store_true")
    a = ap.parse_args()
    fam = load_family(Path(a.tree).expanduser())
    if a.all_blind:
        items = [(f"blind:{f}", f, t) for f, t in json.loads(Path(os.path.expanduser(os.environ.get("RC_JP_BLIND", "~/Desktop/hackathons/rc-data/judge_proxy/blind_wordings.json"))).read_text())
                 if f in ("stack", "stand", "ring", "pair")]
    else:
        items = [(e["key"], e["task"], e["instruction"]) for e in json.loads((JP / "episodes.json").read_text())]
    hit: Counter = Counter()
    tot: Counter = Counter()
    for key, task, text in items:
        try:
            f = fam(text)
        except Exception as exc:  # noqa: BLE001
            f = f"error:{type(exc).__name__}"
        ok = f in WANT.get(task, set())
        hit[task] += ok
        tot[task] += 1
        print(f"{key:22s} {task:8s} {f:8s} {'ok' if ok else '--'}  {text[:90]}")
    print("intended family: " + ", ".join(f"{t} {hit[t]}/{tot[t]}" for t in tot))


if __name__ == "__main__":
    main()
