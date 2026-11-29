"""Paired comparison of two tools/modal_simcheck.py runs over the starts both contain (base vs candidate).

  python3 tools/simcheck_compare.py BASE.json[,BASE2.json] CAND.json[,CAND2.json]
"""
from __future__ import annotations

import json
import os
import sys


def load(arg):
    rows = {}
    for path in arg.split(","):
        for r in json.load(open(os.path.expanduser(path))):
            rows[(r["task"], r["seed"])] = r
    return rows


def stats(rows):
    n = max(1, len(rows))
    return {"starts": len(rows), "completions": sum(r["success"] for r in rows),
            "points": round(sum(r["score"] for r in rows) / n, 2),
            "steps_mean": round(sum(r["steps"] for r in rows) / n),
            "act_s_episode_mean": round(sum(r["act_s"] for r in rows) / n, 2),
            "act_s_episode_max": max((r["act_s"] for r in rows), default=0),
            "act_s_call_max": max((r.get("act_max_s", 0) for r in rows), default=0),
            "protective_stops": sum(1 for r in rows if r.get("protective_stop")),
            "peak_tcp_force_n": round(max(((r.get("peaks") or {}).get("tcp_force_n", 0) for r in rows), default=0), 1)}


def main(base_arg, cand_arg):
    base, cand = load(base_arg), load(cand_arg)
    keys = sorted(set(base) & set(cand))
    b, c = [base[k] for k in keys], [cand[k] for k in keys]
    print("base", json.dumps(stats(b)))
    print("cand", json.dumps(stats(c)))
    for k in keys:
        rb, rc = base[k], cand[k]
        chose = [n for n in (rc.get("notes") or []) if "sim chose" in n]
        if rb["success"] != rc["success"] or abs(rb["score"] - rc["score"]) > 5 or chose:
            print(f"{k[0]} {k[1]}: base {int(rb['success'])} {rb['score']:.1f} -> cand {int(rc['success'])} {rc['score']:.1f}"
                  f" | stop {bool(rc.get('protective_stop'))} | {chose}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
