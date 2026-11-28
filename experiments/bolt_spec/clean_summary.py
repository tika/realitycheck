"""Held-out summaries from train.py's per-row output, keeping only rows that cannot be training views.

The v1 run's in-job rendering reused Modal containers, so its val / practice folders also held leftover files
from earlier inputs (training views among them). Clean subsets: val rows from jobs >= 10000 (training used jobs
0-359) and practice rows from the practice task names.

  python -m experiments.bolt_spec.clean_summary v1-val.json v1-practice.json
"""
from __future__ import annotations

import json
import sys

from experiments.bolt_spec.train import summarize


def job(stem):
    name = stem.rsplit("-", 2)[0]
    return int(name.split("_")[1]) if name.startswith("bspec_") else None


if __name__ == "__main__":
    val = json.load(open(sys.argv[1]))["rows"]
    prac = json.load(open(sys.argv[2]))["rows"]
    seen = set()
    v = []
    for r in val:
        j = job(r["stem"])
        if j is not None and j >= 10000 and r["stem"] not in seen:
            seen.add(r["stem"])
            v.append(r)
    p = [r for r in prac if job(r["stem"]) is None]
    out = {"val_heldout": summarize(v), "practice_heldout": summarize(p),
           "practice_per_task": {t: summarize([r for r in p if r["stem"].rsplit("-", 2)[0] == t])
                                 for t in sorted({r["stem"].rsplit("-", 2)[0] for r in p})}}
    print(json.dumps(out, indent=1))
