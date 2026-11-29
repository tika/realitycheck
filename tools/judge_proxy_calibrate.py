#!/usr/bin/env python3
"""Judge-proxy calibration: score proxy DESIGNS (which episodes count per task) against the judged rows.

  python3 tools/judge_proxy_calibrate.py 148=<out> 159=<out>[+<out2>] 174=<out> 187=<out> [--top 12]

A design picks, per hidden-type task, one subset of its episodes (tools/judge_proxy_report.py --subset terms,
e.g. 'pad', 'offpad', 'direct', '!pose'); the public tasks always use all their episodes. For every design the
script reports the mean absolute per-task error over the trees, the mean absolute error of the total, how many
judged between-submission changes (each consecutive pair, per task and total) have the proxy's sign (a judged
change under 2 points counts as flat and is right when the proxy moves under 5), and whether the proxy orders
the submissions as the judge did. Designs are ranked by direction first, then by total error.

This is calibration on 3-4 judged submissions with 4 judged starts per task: the candidate set is small and
named in advance (CANDIDATES), and the result says which mechanisms the judged rows need, not a fitted model.
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import judge_proxy_report as R

CANDIDATES = {   # per task: name -> subset term ('' = every episode of the task, both pools); '+mix' = pose-weighted
    "stack": {"core": "stack:core", "direct": "stack:direct", "all": "", "direct_pad": "stack:direct,stack:pad",
              "core_pad": "stack:core,stack:pad", "direct_pad+mix": "stack:direct,stack:pad",
              "routed": "stack:routed", "routed_pad": "stack:routed,stack:pad"},
    "stand": {"all": "", "pad": "stand:pad", "all+mix": "", "pad+mix": "stand:pad"},
    "ring": {"all": "", "core": "ring:core", "offpad": "ring:offpad", "pad": "ring:pad"},
    "pair": {"all": "", "pad": "pair:pad", "1nut": "pair:1nut", "all+mix": "", "pad+mix": "pair:pad"},
}
# '+mix': post-stratify by the REALISED start pose of the goal part (scene log) to the organisers' public mixes:
# a target bolt lying / leaning / standing 2:1:1 (bolt_to_tray), a nut lying / on edge 7:3 (P2).
MIX = {"stack": ("small_bolt", {"lying": 0.5, "leaning": 0.25, "standing": 0.25}),
       "stand": ("small_bolt", {"lying": 0.5, "leaning": 0.25, "standing": 0.25}),
       "pair": ("nut", {"lying": 0.7, "on_edge": 0.3})}


def task_mean(by: dict, keys: list, task: str, mix: bool, poses: dict) -> float:
    sc = {k: float(by[k].get("score") or 0) if k in by else 0.0 for k in keys}
    if not keys:
        return float("nan")
    if not mix or task not in MIX:
        return sum(sc.values()) / len(keys)
    part, want = MIX[task]
    cells: dict = {}
    for k in keys:
        cells.setdefault(poses.get(k, {}).get(part), []).append(sc[k])
    have = {p: w for p, w in want.items() if cells.get(p)}
    tot = sum(have.values())
    return sum(w / tot * sum(cells[p]) / len(cells[p]) for p, w in have.items()) if tot else sum(sc.values()) / len(keys)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--design", action="append", default=[],
                    help="score only these designs, e.g. stack=direct_pad,stand=all,ring=all,pair=pad+mix (repeatable)")
    a = ap.parse_args()
    eps = json.loads(R.EPISODES.read_text())
    for e in eps:   # a term no episode carries, so '' selects every episode of the task (both pools)
        e.setdefault("pool", "core")
    runs = []
    for p in a.runs:
        lab, out = p.split("=", 1)
        runs.append((lab, {r["key"]: r for r in R.load(out)}))
    labels = [lab for lab, _ in runs]
    judged = {lab: R.JUDGED[lab] for lab in labels}
    poses: dict = {}   # realised start poses: the same seeded scene for every tree, so any run's log will do
    for _lab, by in runs:
        for k, r in by.items():
            if (r.get("real") or {}).get("parts") and k not in poses:
                poses[k] = {pid: v.get("pose") for pid, v in r["real"]["parts"].items()}

    def every(task):
        return [e["key"] for e in eps if e["task"] == task]

    results = []
    names = {t: list(CANDIDATES[t]) for t in CANDIDATES}
    combos = list(itertools.product(*[names[t] for t in CANDIDATES]))
    if a.design:
        combos = [tuple(dict(kv.split("=", 1) for kv in d.split(","))[t] for t in CANDIDATES) for d in a.design]
        combos += [tuple("core" if t == "stack" else "all" for t in CANDIDATES)]
    for combo in combos:
        design = dict(zip(CANDIDATES, combo))
        m = {}
        for lab, by in runs:
            mm = {}
            for t in R.TASKS:
                if t in CANDIDATES and CANDIDATES[t][design[t]]:
                    sub = CANDIDATES[t][design[t]]
                    ks = [e["key"] for e in eps if e["task"] == t and R.match(e, sub)]
                else:
                    ks = every(t)
                mm[t] = task_mean(by, ks, t, t in CANDIDATES and design[t].endswith("+mix"), poses)
            mm["total"] = R.total(mm)
            m[lab] = mm
        err = sum(abs(m[l][t] - judged[l][t]) for l in labels for t in R.TASKS) / (len(labels) * len(R.TASKS))
        terr = sum(abs(m[l]["total"] - judged[l]["total"]) for l in labels) / len(labels)
        ok = n = 0
        for la, lb in zip(labels, labels[1:]):
            for t in R.TASKS + ["total"]:
                dp, dj = m[lb][t] - m[la][t], judged[lb][t] - judged[la][t]
                ok += (abs(dp) < 5) if abs(dj) < 2 else (dp * dj > 0)
                n += 1
        order_ok = sorted(labels, key=lambda l: -m[l]["total"]) == sorted(labels, key=lambda l: -judged[l]["total"])
        results.append((ok, order_ok, -terr, -err, design, m))
    results.sort(key=lambda r: (r[0], r[1], r[2], r[3]), reverse=True)
    print(f"{len(results)} designs over {labels}; ranked by direction, order, |total error|, |task error|\n")
    for ok, order_ok, terr, err, design, m in results[:a.top]:
        print(f"direction {ok}/{len(labels) * 7 - 7}  order {'OK' if order_ok else '--'}  |total err| {-terr:5.1f}  "
              f"|task err| {-err:5.1f}  {design}")
        print("    totals: " + "  ".join(f"{l} {m[l]['total']:.1f} (j {judged[l]['total']:.1f})" for l in labels))
    base = next(r for r in results if all(r[4][t] == ("core" if t == "stack" else "all") for t in CANDIDATES))
    print("\nper-task proxy / judged, top design and core design:")
    for tag, r in ([(f"d{i}", r) for i, r in enumerate(results)] if a.design else [("top", results[0]), ("core", base)]):
        for l in labels:
            print(f"  {tag:4s} {l}: " + "  ".join(f"{t} {r[5][l][t]:.1f}/{judged[l][t]:.1f}" for t in R.TASKS + ["total"]) + f"  {r[4]}")
    print(f"\nuncalibrated core design: direction {base[0]}/{len(labels) * 7 - 7}  order {'OK' if base[1] else '--'}  "
          f"|total err| {-base[2]:.1f}  |task err| {-base[3]:.1f}")


if __name__ == "__main__":
    main()
