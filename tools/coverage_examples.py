#!/usr/bin/env python3
"""Example rows per failure category, with the policy's stage trace, for the fix queue.

  python3 tools/coverage_examples.py <results dir with table.csv> [--per 3] [--md out.md]

Reads the table.csv tools/coverage_report.py wrote; for each failure category (most weighted points lost first)
prints up to --per example rows: cell:seed:profile, score, steps, detail, the instruction played, and the stage
trace (PoseFit: 'posefit final stage ...; stages <step>:<phase>/<stage> ...'; rc_v1: its last notes).
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--per", type=int, default=3)
    ap.add_argument("--md", default="")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(Path(a.results).expanduser() / "table.csv")))
    cats = defaultdict(list)
    for t in rows:
        if t["ok"] != "True":
            cats[t["category"]].append(t)
    out = [f"# Failure examples with stage traces ({a.results})", ""]
    for cat, ts in sorted(cats.items(), key=lambda kv: -sum(float(t["pts_lost"]) for t in kv[1])):
        out.append(f"## {cat} ({len(ts)} rows, {sum(float(t['pts_lost']) for t in ts):.1f} weighted points)")
        seen = set()
        for t in sorted(ts, key=lambda t: -float(t["pts_lost"])):
            if t["cell"] in seen:
                continue
            seen.add(t["cell"])
            notes = t["notes"].split(" | ")
            trace = next((n for n in notes if n.startswith("posefit final stage")), " | ".join(notes[-3:]))
            out.append(f"- `{t['cell']}:{t['seed']}:{t['profile']}` score {t['score']}, {t['steps']} steps: {t['detail'][:160]}")
            out.append(f"  - instruction: {t['instruction']}")
            out.append(f"  - trace: {trace[:300]}")
            if len(seen) >= a.per:
                break
        out.append("")
    txt = "\n".join(out) + "\n"
    if a.md:
        Path(a.md).expanduser().write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
