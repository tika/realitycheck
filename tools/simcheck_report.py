"""Agreement of the internal sim with the engine, from tools/modal_simcheck.py results.

  python3 tools/simcheck_report.py ~/Desktop/hackathons/rc-data/simcheck/<name>/results.json [...]

For every recorded table pick: the engine's outcome (held after the lift for a pick-only plan, the goal met
at the end for a whole plan) against the sim's prediction from the TRUE poses (physics-only) and from the
perceived poses (end-to-end). Precision/recall are for the prediction "will succeed".
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict


def prf(pairs):
    tp = sum(1 for p, r in pairs if p and r)
    fp = sum(1 for p, r in pairs if p and not r)
    fn = sum(1 for p, r in pairs if not p and r)
    tn = sum(1 for p, r in pairs if not p and not r)
    n = len(pairs)
    return {"n": n, "agree": round((tp + tn) / n, 3) if n else None, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None}


def main(paths):
    rows = [r for p in paths for r in json.load(open(p))]
    eps = {"starts": len(rows), "success": sum(r["success"] for r in rows),
           "points": round(sum(r["score"] for r in rows) / max(1, len(rows)), 2),
           "stops": sum(1 for r in rows if r.get("protective_stop")),
           "act_s_mean": round(sum(r["act_s"] for r in rows) / max(1, len(rows)), 2),
           "act_max_s": max((r.get("act_max_s", 0) for r in rows), default=0),
           "steps_mean": round(sum(r["steps"] for r in rows) / max(1, len(rows)))}
    print("episodes", json.dumps(eps))
    pairs = defaultdict(list)
    lift_pairs = defaultdict(list)
    walls = []
    for r in rows:
        for p in r["plans"]:
            real = p.get("real_ok")
            if real is None:
                continue
            fam = f"{p['kind']}:{p.get('pose_est') or '?'}"
            for label in ("true", "est"):
                s = p.get(f"sim_{label}") or {}
                if "ok" not in s:
                    continue
                pairs[(label, "all")].append((bool(s["ok"]), bool(real)))
                pairs[(label, fam)].append((bool(s["ok"]), bool(real)))
                if p.get("real_lifted") is not None and s.get("lifted_after_lift") is not None:
                    lift_pairs[label].append((bool(s["lifted_after_lift"]), bool(p["real_lifted"])))
                if label == "true":
                    walls.append((s.get("wall_s", 0), s.get("sim_s", 0), s.get("steps", 0)))
    for key in sorted(pairs, key=lambda k: (k[0], k[1] != "all", k[1])):
        print(key[0], key[1], json.dumps(prf(pairs[key])))
    for label, v in lift_pairs.items():
        print("lifted", label, json.dumps(prf(v)))
    if walls:
        w = sorted(x[0] for x in walls)
        print("sim wall per plan: median", w[len(w) // 2], "max", w[-1], "sim s / wall s",
              round(sum(x[1] for x in walls) / max(1e-9, sum(x[0] for x in walls)), 1))
    print("\nper plan (task seed kind pose | real | sim_true sim_est | real final pos vs sim_true final pos)")
    for r in rows:
        for p in r["plans"]:
            st, se = p.get("sim_true") or {}, p.get("sim_est") or {}
            rf = (p.get("real_final") or {}).get("pos")
            print(r["task"], r["seed"], p["kind"], p.get("pose_est"), p["names"][:2], "| real", p.get("real_ok"),
                  "lift", p.get("real_lifted"), "| sim", st.get("ok", st.get("error")), se.get("ok", se.get("error")),
                  "lift", st.get("lifted_after_lift"), se.get("lifted_after_lift"),
                  "|", [round(v, 3) for v in rf] if rf else None, st.get("final_pos"), "ep", r["success"])


if __name__ == "__main__":
    main(sys.argv[1:])
