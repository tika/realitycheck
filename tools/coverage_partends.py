#!/usr/bin/env python3
"""Per-cell table with where every goal part ends (engine truth), from a report's table.csv + the run's rows.

  python3 tools/coverage_partends.py <results dir with table.csv and runs/*/rows.jsonl> [--suite ring2] [--md out.md]

Per cell x profile: completions, mean score, mean steps, mean Q (completions), failure categories, each goal part's
final distance from its seated pose (mm, per seed), protective stops, rows over 150 N, and one stage trace.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--suite", default="")
    ap.add_argument("--md", default="")
    a = ap.parse_args()
    res = Path(a.results).expanduser()
    cells = {c["cell"]: c for c in json.loads((Path(__file__).resolve().parent / "coverage" / "cells.json").read_text())}
    rows = {}
    for f in sorted(res.glob("runs/*/rows.jsonl")):
        for ln in f.read_text().splitlines():
            r = json.loads(ln)
            rows[r["key"]] = r
    table = list(csv.DictReader(open(res / "table.csv")))
    grp = defaultdict(list)
    for t in table:
        if a.suite and cells.get(t["cell"], {}).get("suite") != a.suite:
            continue
        grp[(t["cell"], t["profile"])].append(t)
    L = ["| cell | prof | ok/n | mean | steps | Q (ok) | failure categories | part ends (mm from seat, per seed) | stops | >150 N | stage trace (one failing row, else first) |",
         "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for (cid, prof), ts in sorted(grp.items()):
        ok = [t for t in ts if t["ok"] == "True"]
        qs = []
        ends = defaultdict(list)
        for t in ts:
            r = rows.get(f"{cid}:{t['seed']}:{prof}") or {}
            if t["ok"] == "True" and r.get("quality") is not None:
                qs.append(float(r["quality"]))
            for g in (r.get("final_eval") or {}).get("goals", []):
                ends[g["part"] + ("->" + (g["seat"] or "on " + g["on"]))].append(
                    f"{g['dist_mm']:.0f}{'' if g['met'] else '*'}")
        cats = defaultdict(int)
        for t in ts:
            if t["ok"] != "True":
                cats[t["category"]] += 1
        tr_row = next((t for t in ts if t["ok"] != "True"), ts[0])
        trace = next((n for n in tr_row["notes"].split(" | ") if n.startswith("posefit final stage")), "")
        trace = trace.replace("posefit final stage ", "end ")
        f150 = sum(1 for t in ts if t["fmax"] and float(t["fmax"]) > 150)
        L.append(f"| {cid} | {prof} | {len(ok)}/{len(ts)} | {sum(float(t['score']) for t in ts) / len(ts):.1f} | "
                 f"{sum(int(t['steps'] or 0) for t in ts) / len(ts):.0f} | {(sum(qs) / len(qs)) if qs else 0:.2f} | "
                 f"{', '.join(f'{k} {v}' for k, v in cats.items()) or '-'} | "
                 f"{'; '.join(f'{k}: ' + ' '.join(v) for k, v in ends.items())} | {sum(1 for t in ts if t['stop'])} | "
                 f"{f150} | s{tr_row['seed']}: {trace[:230]} |")
    txt = ("Part ends: final distance of each goal part from its seated pose in mm, one value per seed; '*' = that goal "
           "not met.\n\n" + "\n".join(L) + "\n")
    if a.md:
        Path(a.md).expanduser().write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
