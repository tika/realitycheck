#!/usr/bin/env python3
"""Evaluate an instructions.py parser against a benchmark JSON suite.

Usage:
    python3 check_parser.py PATH_TO_instructions.py cases.json

Standard library only. Always exits with code 0.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


# =============================================================================
# PARSER ADAPTER - edit this section if the parser entry point or output shape
# differs from ref/instructions.py (called as parse_goals(text) in ref/policy.py).
# =============================================================================

def _normalise_scalar(val: Any) -> Any:
    if isinstance(val, str):
        return val.strip().lower()
    return val


def _fmt_mm(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, str):
        s = val.strip().lower()
        if not s:
            return None
        return s if s.startswith("m") else f"m{s}"
    return f"m{int(val)}"


def _normalise_goal_item(item: Any) -> list[Any] | None:
    """Convert one goal dict (ref/instructions.py) or tuple/list into a canonical
    4-element list: [shape, size, near, seat]. Returns None for unseated dict
    mentions (shape is None, or both seat and on are None).
    """
    if isinstance(item, dict):
        shape = _normalise_scalar(item.get("shape"))
        raw_seat = _normalise_scalar(item.get("seat"))
        on = _normalise_scalar(item.get("on"))
        pose = _normalise_scalar(item.get("pose"))
        if shape is None or (raw_seat is None and on is None):
            return None

        size = _fmt_mm(item.get("size_mm")) or _normalise_scalar(item.get("size"))
        near = _normalise_scalar(item.get("near"))

        seat_size = _normalise_scalar(item.get("seat_size"))
        seat_qual = _fmt_mm(item.get("seat_mm")) or seat_size

        if raw_seat == "tray" and pose == "standing":
            seat = "tray_standing"
        elif on == "bolt":
            seat = f"on_bolt_{seat_qual}" if seat_qual else "on_bolt"
        elif on == "washer":
            seat = "hole_through_washer"
        elif raw_seat in ("hole", "pocket") and seat_qual:
            seat = f"{raw_seat}_{seat_qual}"
        else:
            seat = raw_seat

        return [shape, size, near, seat]

    if isinstance(item, (list, tuple)):
        return [_normalise_scalar(x) for x in item]

    return [_normalise_scalar(item)]


def call_parser(mod: Any, instruction: str) -> list[list[Any]]:
    """Invoke the parser module the way ref/policy.py calls it (parse_goals)
    and normalise tuples, lists, and goal dicts to list[list[Any]].
    """
    fn = (
        getattr(mod, "parse_goals", None)
        or getattr(mod, "parse_instruction", None)
        or getattr(mod, "parse", None)
    )
    if fn is None or not callable(fn):
        raise AttributeError(
            "Parser module has no callable parse_goals (or parse_instruction / parse). "
            "Update call_parser() at the top of check_parser.py."
        )

    raw = fn(instruction)
    if raw is None:
        return []
    if isinstance(raw, dict):
        items = [raw]
    elif isinstance(raw, tuple) and raw and not isinstance(raw[0], (list, tuple, dict)):
        items = [raw]
    elif isinstance(raw, (list, tuple)):
        items = list(raw)
    else:
        items = [raw]

    out: list[list[Any]] = []
    for item in items:
        norm = _normalise_goal_item(item)
        if norm is not None:
            out.append(norm)
    return out


# =============================================================================
# HARNESS IMPLEMENTATION
# =============================================================================

def load_parser_module(path_str: str) -> Any:
    path = Path(path_str).resolve()
    spec = importlib.util.spec_from_file_location("target_instructions", str(path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def normalise_expected(raw: Any) -> list[list[Any]]:
    if not raw:
        return []
    result: list[list[Any]] = []
    for item in raw:
        if isinstance(item, (list, tuple)):
            result.append([_normalise_scalar(x) for x in item])
        else:
            result.append([_normalise_scalar(item)])
    return result


def is_wrong_part(expected: list[list[Any]], got: list[list[Any]]) -> bool:
    """Return True if got emits any goal for a wrong, extra, or under-specified part.

    Compares the part-identifying prefix (shape, size, near) = goal[:3].
    Empty got is not counted as wrong-part (it is counted under empty-goal results).
    """
    if not got:
        return False
    if not expected:
        return True
    exp_parts = Counter(tuple(g[:3]) for g in expected)
    got_parts = Counter(tuple(g[:3]) for g in got)
    for part_key, count in got_parts.items():
        if count > exp_parts.get(part_key, 0):
            return True
    return False


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(
            "Usage: python3 check_parser.py PATH_TO_instructions.py cases.json",
            file=sys.stderr,
        )
        return 0

    parser_path, cases_path = argv[1], argv[2]
    try:
        mod = load_parser_module(parser_path)
    except Exception as exc:
        print(f"Failed to import parser from {parser_path}: {exc}", file=sys.stderr)
        return 0

    try:
        with open(cases_path, "r", encoding="utf-8") as fh:
            cases = json.load(fh)
    except Exception as exc:
        print(f"Failed to read cases from {cases_path}: {exc}", file=sys.stderr)
        return 0

    family_order: list[str] = []
    stats: dict[str, dict[str, int]] = {}
    failures: list[tuple[str, str, Any, Any]] = []

    for case in cases:
        cid = str(case.get("id", ""))
        family = str(case.get("family", "unknown"))
        instruction = str(case.get("instruction", ""))
        expected = normalise_expected(case.get("expected", []))

        if family not in stats:
            family_order.append(family)
            stats[family] = {"cases": 0, "exact": 0, "empty": 0, "wrong_part": 0}
        st = stats[family]
        st["cases"] += 1

        try:
            got = call_parser(mod, instruction)
        except Exception as exc:
            got_err = f"ERROR: {type(exc).__name__}: {exc}"
            failures.append((cid, instruction, expected, got_err))
            continue

        if got == expected:
            st["exact"] += 1
        else:
            if len(got) == 0 and len(expected) > 0:
                st["empty"] += 1
            if is_wrong_part(expected, got):
                st["wrong_part"] += 1
            failures.append((cid, instruction, expected, got))

    header = f"{'family':<16} {'cases':>6} {'exact':>6} {'empty':>6} {'wrong_part':>11}"
    print(header)
    print("-" * len(header))
    tot = {"cases": 0, "exact": 0, "empty": 0, "wrong_part": 0}
    for fam in family_order:
        st = stats[fam]
        for k in tot:
            tot[k] += st[k]
        print(
            f"{fam:<16} {st['cases']:>6} {st['exact']:>6} {st['empty']:>6} {st['wrong_part']:>11}"
        )
    print("-" * len(header))
    print(
        f"{'TOTAL':<16} {tot['cases']:>6} {tot['exact']:>6} {tot['empty']:>6} {tot['wrong_part']:>11}"
    )

    if failures:
        print()
        for cid, instruction, expected, got in failures:
            exp_s = json.dumps(expected)
            got_s = got if isinstance(got, str) else json.dumps(got)
            print(f"{cid} | {instruction} | {exp_s} | {got_s}")

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
