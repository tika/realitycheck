#!/usr/bin/env python3
"""Two candidates on the coverage matrix, side by side: only the (cell, profile, seed) starts both ran.

  python3 tools/coverage_compare.py --a "<name A>" <A out dir> [<A out dir> ...] --b "<name B>" <B out dir> [...] \
      [--cells tools/coverage/cells.json] [--only-goal stand] [--md out.md]

Prints per cell x profile: A ok/n mean | B ok/n mean | delta, the categories of each, then totals per goal type and
wording kind. Rows are read with tools/coverage_report.py's classifier (same categories as its tables).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coverage_report as cr  # noqa: E402


def table(outs, cells_path):
    rows = []
    for o in outs:
        cells, tasks, rs = cr.load(Path(o).expanduser(), Path(cells_path))
        rows += rs
    out = {}
    for r in rows:
        cid = r.get("task")
        if cid not in cells or cid not in tasks:
            continue
        prof = (r.get("key") or "::?").split(":")[2]
        ok = bool(r.get("success"))
        cat, detail = ("ok", "") if ok else cr.classify(r, cells[cid], tasks[cid])
        out[(cid, prof, r.get("seed"))] = {"ok": ok, "score": float(r.get("score") or 0), "cat": cat, "detail": detail,
                                           "fmax": (r.get("safety_peaks") or {}).get("tcp_force_n") or 0,
                                           "instruction": (r.get("real") or {}).get("instruction", "")}
    return cells, out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", nargs="+", required=True, help="name, then out dirs")
    ap.add_argument("--b", nargs="+", required=True, help="name, then out dirs")
    ap.add_argument("--cells", default=str(Path(__file__).resolve().parent / "coverage" / "cells.json"))
    ap.add_argument("--only-goal", default="")
    ap.add_argument("--md", default="")
    a = ap.parse_args()
    cr.OWNER_OF.update({"ring": "rc_v1", "stand": "rc_v1", "stack": "lean_stack", "tray": "rc_v1", "m36": "rc_v1",
                        "pair": "rc_v1", "other": "rc_v1"})
    na, nb = a.a[0], a.b[0]
    cells, A = table(a.a[1:], a.cells)
    _, B = table(a.b[1:], a.cells)
    keys = sorted(set(A) & set(B))
    if a.only_goal:
        keys = [k for k in keys if cells[k[0]]["goal_type"] == a.only_goal]
    by = defaultdict(list)
    for k in keys:
        by[(k[0], k[1])].append(k)
    L = [f"# Coverage: {na} vs {nb} ({len(keys)} common starts)", "",
         "| cell | start pose | wording | prof | " + f"{na} ok/n | mean | {nb} ok/n | mean | d mean | {na} failures | {nb} failures |",
         "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for (cid, prof), ks in sorted(by.items()):
        c = cells[cid]
        ra, rb = [A[k] for k in ks], [B[k] for k in ks]
        ma, mb = sum(x["score"] for x in ra) / len(ra), sum(x["score"] for x in rb) / len(rb)
        fa = "; ".join(f"s{k[2]}: {A[k]['cat']}" + (f" ({A[k]['detail'][:70]})" if A[k]["detail"] else "") for k in ks if not A[k]["ok"]) or "-"
        fb = "; ".join(f"s{k[2]}: {B[k]['cat']}" + (f" ({B[k]['detail'][:70]})" if B[k]["detail"] else "") for k in ks if not B[k]["ok"]) or "-"
        L.append(f"| {cid} | {c['start_pose']} | {c['wording']} | {prof} | {sum(x['ok'] for x in ra)}/{len(ra)} | {ma:.1f} | "
                 f"{sum(x['ok'] for x in rb)}/{len(rb)} | {mb:.1f} | {mb - ma:+.1f} | {fa.replace('|', '/')} | {fb.replace('|', '/')} |")
    for title, key in (("goal type", lambda k: cells[k[0]]["goal_type"]), ("goal type x start pose",
                       lambda k: f"{cells[k[0]]['goal_type']} / {cells[k[0]]['start_pose']}"),
                       ("wording kind", lambda k: cells[k[0]]["wording"]), ("profile", lambda k: k[1])):
        L += ["", f"## Totals by {title}", "", f"| {title} | n | {na} ok | {na} mean | {nb} ok | {nb} mean | d mean |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
        g = defaultdict(list)
        for k in keys:
            g[key(k)].append(k)
        for name, ks in sorted(g.items()):
            ma = sum(A[k]["score"] for k in ks) / len(ks)
            mb = sum(B[k]["score"] for k in ks) / len(ks)
            L.append(f"| {name} | {len(ks)} | {sum(A[k]['ok'] for k in ks)} | {ma:.1f} | {sum(B[k]['ok'] for k in ks)} | {mb:.1f} | {mb - ma:+.1f} |")
    n = len(keys)
    if n:
        L += ["", f"all: {na} {sum(A[k]['ok'] for k in keys)}/{n} mean {sum(A[k]['score'] for k in keys) / n:.1f}, "
              f">150 N {sum(1 for k in keys if A[k]['fmax'] > 150)}; {nb} {sum(B[k]['ok'] for k in keys)}/{n} mean "
              f"{sum(B[k]['score'] for k in keys) / n:.1f}, >150 N {sum(1 for k in keys if B[k]['fmax'] > 150)}"]
    txt = "\n".join(L) + "\n"
    if a.md:
        Path(a.md).expanduser().write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
