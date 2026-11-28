"""Matched-start table of two modal_eval runs (tools/modal_eval.py results.json): per task successes, mean score
(failures count their partial score as the engine gives it), protective stops, and the starts that changed.

  python -m experiments.bolt_spec.pair_runs BASE.json[,BASE2.json] NEW.json[,NEW2.json] [--notes]
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict


def load(paths):
    rows = {}
    for p in paths.split(","):
        for r in json.load(open(p))["rows"]:
            rows[(r["task"], r["seed"])] = r
    return rows


def main(base, new, notes=False):
    b, n = load(base), load(new)
    keys = sorted(set(b) & set(n))
    by = defaultdict(list)
    for k in keys:
        by[k[0]].append(k)
    tot = [0, 0, 0.0, 0.0, 0, 0, 0]
    print(f"{'task':26s} {'starts':>6s} {'base ok':>8s} {'new ok':>7s} {'base mean':>10s} {'new mean':>9s} {'stops b/n':>10s}")
    for t, ks in sorted(by.items()):
        bo = sum(b[k]["success"] for k in ks)
        no = sum(n[k]["success"] for k in ks)
        bm = sum(b[k]["score"] for k in ks) / len(ks)
        nm = sum(n[k]["score"] for k in ks) / len(ks)
        bs = sum(1 for k in ks if b[k].get("protective_stop"))
        ns = sum(1 for k in ks if n[k].get("protective_stop"))
        print(f"{t:26s} {len(ks):6d} {bo:8d} {no:7d} {bm:10.1f} {nm:9.1f} {bs:5d}/{ns}")
        tot[0] += len(ks); tot[1] += bo; tot[2] += bm * len(ks); tot[3] += nm * len(ks); tot[4] += no
        tot[5] += bs; tot[6] += ns
    print(f"{'all':26s} {tot[0]:6d} {tot[1]:8d} {tot[4]:7d} {tot[2] / tot[0]:10.1f} {tot[3] / tot[0]:9.1f} {tot[5]:5d}/{tot[6]}")
    print("changed starts:")
    for k in keys:
        if b[k]["success"] != n[k]["success"] or abs(b[k]["score"] - n[k]["score"]) > 15:
            print(f"  {k[0]} {k[1]}: base {b[k]['success']} {b[k]['score']:.1f} -> new {n[k]['success']} {n[k]['score']:.1f}")
            if notes:
                for line in n[k].get("notes", [])[-8:]:
                    print("      new:", line[:220])
                for line in b[k].get("notes", [])[-4:]:
                    print("      base:", line[:220])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--notes" in sys.argv)
