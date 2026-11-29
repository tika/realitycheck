#!/usr/bin/env python3
"""Judge-proxy report: per-task means, judged-weighted total, per-episode notes; calibration vs judged rows.

  tools/judge_proxy_report.py <run>/out [--judged 174] [--episodes]       one run
  tools/judge_proxy_report.py --compare 148=<out> 159=<out> 174=<out> 187=<out> [--subset NAME]   calibration

Total = (tray + fixture + 1.5 x (stack + stand + ring + pair)) / 8 (RULES.md; hidden 1-4 inferred as stack,
stand, ring, pair). A missing or errored episode counts 0 (as a judged repetition would). --compare prints, per
task and in total, proxy vs judged, the absolute error, and for each consecutive pair of submissions whether the
proxy's change has the judged change's sign (|judged delta| < 2 counts as 'flat': right when |proxy delta| < 5).
--subset filters episodes by layout/wording before scoring (pad, offpad, blind, public, novel, rule, size, ...),
for the proxy-design iterations.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

TASKS = ["tray", "fixture", "stack", "stand", "ring", "pair"]
WEIGHT = {"tray": 1.0, "fixture": 1.0, "stack": 1.5, "stand": 1.5, "ring": 1.5, "pair": 1.5}
# Judged rows (dashboard): public tasks by name, hidden 1-4 = stack, stand, ring, pair (inferred).
JUDGED = {
    "148": {"tray": 99.68, "fixture": 60.73, "stack": 19.80, "stand": 93.57, "ring": 0.07, "pair": 3.75, "total": 42.03},
    "159": {"tray": 99.76, "fixture": 60.96, "stack": 77.92, "stand": 46.82, "ring": 22.03, "pair": 58.28, "total": 58.54},
    "174": {"tray": 99.91, "fixture": 59.80, "stack": 57.86, "stand": 46.82, "ring": 67.63, "pair": 58.28, "total": 63.20},
    "187": {"tray": 99.91, "fixture": 43.38, "stack": 56.19, "stand": 46.82, "ring": 67.63, "pair": 58.34, "total": 60.84},
    # PoseFit: v1 = keanucz/realitycheck-policy 9c71fbc (tika 22fa952), v2 = tika/realitycheck tikadevin/posefit-integrated 08e022b
    "200": {"tray": 78.24, "fixture": 42.86, "stack": 79.83, "stand": 72.73, "ring": 39.67, "pair": 3.75, "total": 51.88},
    "231": {"tray": 105.99, "fixture": 80.33, "stack": 82.03, "stand": 96.91, "ring": 70.01, "pair": 64.11, "total": 81.99},
}
EPISODES = Path(__file__).resolve().parent / "judge_proxy" / "episodes.json"


# Proxy designs: per hidden-type task the episodes that count (a --subset term) and whether the task mean is
# post-stratified ('mix') by the realised start pose of its goal part to the organisers' public pose mixes.
# 'core' = every core-pool episode, plain means. 'judge' = the design calibrated on the judged rows of #148 /
# #159 / #174 / #187 (tools/judge_proxy_calibrate.py):
#   stack: the phrasings the judged trees route to the stack family (+routed), on the pads. The judged #159 stack (77.92) needs >= 3 of 4
#          judged phrasings routed to lean_stack (only 8 of 30 blind ones are, under those trees' parser) and a
#          scene lean_stack can do: on #187 it completes 6 of 8 pad scenes routed to it, 1 of 3 off-pad.
#   ring:  the core pool (10 of 12 off the pads). The ring ACT completes 7 of 8 pad scenes but 0 of 10 off-pad
#          ones, and was judged 0.07 (#148) / 22.03 (#159): the judges' ring scenes are not pad-like.
#   stand: every stand episode (core + pad2).
#   pair:  the pads, nut start poses weighted lying / on edge 7:3 (P2's public mix; the proxy draws 1:1).
DESIGNS = {
    "core": {},
    "judge": {"stack": ("stack:routed,stack:pad", False), "ring": ("ring:core", False), "stand": ("stand:blind", False),
              "pair": ("pair:pad", True)},
}
MIX = {"stack": ("small_bolt", {"lying": 0.5, "leaning": 0.25, "standing": 0.25}),
       "stand": ("small_bolt", {"lying": 0.5, "leaning": 0.25, "standing": 0.25}),
       "pair": ("nut", {"lying": 0.7, "on_edge": 0.3})}


def task_mean(by: dict, keys: list, task: str, mix: bool, poses: dict) -> float:
    """Mean score of `keys` (missing = 0); with mix, post-stratified by the goal part's realised start pose."""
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


def design_means(rows: list[dict], design: str) -> dict:
    """Per-task means of one run under a named design (DESIGNS)."""
    eps = json.loads(EPISODES.read_text())
    by = {r["key"]: r for r in rows}
    poses = {k: {pid: v.get("pose") for pid, v in ((r.get("real") or {}).get("parts") or {}).items()} for k, r in by.items()}
    d = DESIGNS[design]
    m = {}
    for t in TASKS:
        sub, mix = d.get(t, ("", False))
        ks = [e["key"] for e in eps if e["task"] == t and (match(e, sub) if sub else e.get("pool", "core") == "core")]
        if ks:
            m[t] = task_mean(by, ks, t, mix, poses)
    return m


def total(m: dict) -> float:
    return sum(WEIGHT[t] * m.get(t, 0.0) for t in TASKS) / 8.0


def load(out: str) -> list[dict]:
    """Rows of one run, or of several runs of the same tree joined with '+' (a later file's key replaces)."""
    rows = {}
    for part in out.split("+"):
        p = Path(part).expanduser()
        p = p / "rows.jsonl" if p.is_dir() else p
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if not r.get("error") or r["key"] not in rows:
                    rows[r["key"]] = r
    return list(rows.values())


def match(e: dict, subset: str) -> bool:
    """subset: comma-separated terms, all must hold. 'term' applies to the hidden-type tasks only (the public tasks
    are kept), 'task:term' to that task only; '!term' negates. A term matches the layout (pad, offpad, a zone),
    the source (blind, public, novel), a wording kind (size, rule, pose, bare) or an episode key."""
    if not subset:
        return e.get("pool", "core") == "core"   # the default proxy: the core pool
    for term in subset.split(","):
        t = term.lstrip("!")
        neg = term.startswith("!")
        scope, _, t = t.partition(":") if ":" in t and t.split(":")[0] in TASKS else ("", "", t)
        neg = neg or t.startswith("!")   # '!stand:pose' and 'stand:!pose' both negate
        t = t.lstrip("!")
        if scope and e.get("task") != scope:
            continue
        if not scope and e.get("task") in ("tray", "fixture"):
            continue
        hit = (t in (e.get("layout") or "").split(":") or t == e.get("source") or t == e.get("pool", "core")
               or t in (e.get("wording_kind") or "").split("+") or t == e.get("key"))
        if hit == neg:
            return False
    return True


def means(rows: list[dict], subset: str = "") -> tuple[dict, dict]:
    eps = json.loads(EPISODES.read_text())
    want = {e["key"]: e for e in eps if match(e, subset)}
    by = {r["key"]: r for r in rows}
    m, n = {}, {}
    for t in TASKS:
        ks = [k for k, e in want.items() if e["task"] == t]
        if not ks:
            continue
        sc = [float(by[k].get("score") or 0.0) if k in by else 0.0 for k in ks]
        m[t] = sum(sc) / len(sc)
        n[t] = (sum(1 for k in ks if k in by), len(ks))
    return m, n


def risk(r: dict) -> bool:
    """The judged #187 policy_timeout pattern: a 'hold' answered one step per /act call (a filter unwrapping the
    hold chunk), i.e. ~1,000 instant new connections to the judged runtime. The harness stops a hold after 60
    steps, so >= 50 one-step answers in 'hold' marks it (a normal hold is 16-step chunks: 1-4 calls)."""
    return (r.get("single_calls_hold") or 0) >= 50


def route(r: dict) -> str:
    for x in r.get("notes") or []:
        if isinstance(x, str) and x.startswith("route:"):
            return x[6:].strip()
    return "-"


def one(out: str, judged: str, show_eps: bool) -> None:
    rows = load(out)
    m, n = means(rows)
    j = JUDGED.get(str(judged))
    print(f"run {out}: {len(rows)} episodes")
    print(f"{'task':8s} {'n':>6s} {'proxy':>7s}" + (f" {'judged':>7s} {'err':>6s}" if j else ""))
    for t in TASKS:
        if t in m:
            print(f"{t:8s} {n[t][0]:>2d}/{n[t][1]:<3d} {m[t]:7.2f}" + (f" {j[t]:7.2f} {m[t] - j[t]:+6.1f}" if j else ""))
    tot = total(m)
    print(f"{'TOTAL':8s} {'':6s} {tot:7.2f}" + (f" {j['total']:7.2f} {tot - j['total']:+6.1f}" if j else ""))
    mj = design_means(rows, "judge")
    print("judge-calibrated design (stack: routed phrasings on the pads; ring: core; stand: all; pair: pads, nut 7:3): "
          + "  ".join(f"{t} {mj[t]:.1f}" for t in TASKS if t in mj) + f"  TOTAL {total(mj):.2f}"
          + (f" (judged {j['total']:.2f}, err {total(mj) - j['total']:+.1f})" if j else ""))
    stops = sum(1 for r in rows if r.get("protective_stop") or r.get("end_reason") == "protective_stop")
    errs = [r["key"] for r in rows if r.get("error")]
    f150 = sum(1 for r in rows if (r.get("safety_peaks") or {}).get("tcp_force_n", 0) > 150)
    amax = max((r.get("act_max_s") or 0 for r in rows), default=0)
    acts = max((r.get("act_s") or 0 for r in rows), default=0)
    calls = max((r.get("est_calls_1200") or 0 for r in rows), default=0)
    print(f"protective stops {stops}; errors {len(errs)} {errs[:6]}; episodes over 150 N {f150}; slowest /act call "
          f"{amax:.2f} s; most /act time in one episode {acts:.1f} s; most /act calls (est. at 1,200 steps) {calls}; "
          f"policy_timeout-risk episodes {[r['key'] for r in rows if risk(r)][:8]}")
    if show_eps:
        print(f"\n{'key':22s} {'score':>6s} {'steps':>5s} {'end':10s} {'route':22s} {'actmax':>6s} {'calls':>5s} {'est1200':>7s} "
              f"{'F_N':>5s} layout / wording")
        for r in sorted(rows, key=lambda r: (TASKS.index(r.get("task", "tray")) if r.get("task") in TASKS else 9, r["key"])):
            f = (r.get("safety_peaks") or {}).get("tcp_force_n", 0)
            print(f"{r['key']:22s} {float(r.get('score') or 0):6.1f} {r.get('steps') or 0:5d} {str(r.get('end_reason') or r.get('error', '')[:10] or '-'):10s} "
                  f"{route(r)[:22]:22s} {r.get('act_max_s') or 0:6.2f} {r.get('calls') or 0:5d} {r.get('est_calls_1200') or 0:7d} "
                  f"{f:5.0f} {r.get('layout', '')} / {r.get('wording_kind', '')}: {(r.get('instruction') or '')[:70]}")


def per_episode(pairs: list[str], subset: str) -> None:
    """One line per episode: score (route) in every run, so a task's change can be traced to its episodes."""
    eps = [e for e in json.loads(EPISODES.read_text()) if match(e, subset)]
    runs = []
    for p in pairs:
        label, out = p.split("=", 1)
        runs.append((label, {r["key"]: r for r in load(out)}))
    print(f"{'key':20s} " + " ".join(f"{lab:>16s}" for lab, _ in runs) + "  layout / kind: instruction")
    for e in eps:
        cells = []
        for _lab, by in runs:
            r = by.get(e["key"])
            if r is None:
                cells.append(f"{'-':>16s}")
                continue
            flag = "T" if risk(r) else ""
            flag += "F" if (r.get("safety_peaks") or {}).get("tcp_force_n", 0) > 150 else ""
            flag += "E" if r.get("error") else ""
            cells.append(f"{float(r.get('score') or 0):5.1f} {route(r).split('->')[-1].strip()[:7]:>7s}{flag:>3s}")
        print(f"{e['key']:20s} " + " ".join(cells) + f"  {e['layout']} / {e['wording_kind']}: {e['instruction'][:60]}")
    print("flags: T = policy_timeout risk (the hold answered one step per /act call: ~1,000 new connections to the "
          "judged runtime by step 1,200), "
          "F = over 150 N, E = error")


def compare(pairs: list[str], subset: str, design: str = "") -> None:
    runs = []
    for p in pairs:
        label, out = p.split("=", 1)
        runs.append((label, design_means(load(out), design), {}) if design else (label, *means(load(out), subset)))
    if design:
        print(f"design: {design}")
    print(f"subset: {subset or 'all'}")
    hdr = f"{'task':8s}" + "".join(f" {lab + ' proxy':>10s} {'judged':>7s} {'err':>6s}" for lab, _m, _n in runs)
    print(hdr)
    errs = {lab: [] for lab, _m, _n in runs}
    for t in TASKS + ["total"]:
        line = f"{t:8s}"
        for lab, m, _n in runs:
            pv = total(m) if t == "total" else m.get(t, float("nan"))
            jv = JUDGED.get(lab, {}).get(t, float("nan"))
            line += f" {pv:10.2f} {jv:7.2f} {pv - jv:+6.1f}"
            if t != "total" and not math.isnan(jv):
                errs[lab].append(abs(pv - jv))
        print(line)
    print("mean |task error|: " + ", ".join(f"{lab} {sum(e) / len(e):.1f}" for lab, e in errs.items() if e))
    print("\ndeltas between consecutive submissions (proxy vs judged; sign agreement):")
    ok = n = 0
    for (la, ma, _), (lb, mb, _) in zip(runs, runs[1:]):
        line = f"{la}->{lb}: "
        for t in TASKS + ["total"]:
            pa, pb = (total(ma), total(mb)) if t == "total" else (ma.get(t, 0), mb.get(t, 0))
            ja, jb = JUDGED.get(la, {}).get(t), JUDGED.get(lb, {}).get(t)
            if ja is None or jb is None:
                continue
            dp, dj = pb - pa, jb - ja
            good = (abs(dp) < 5) if abs(dj) < 2 else (dp * dj > 0)
            ok += good
            n += 1
            line += f"{t} {dp:+.1f}/{dj:+.1f}{'' if good else ' X'}  "
        print(line)
    order_p = [lab for lab, m, _ in sorted(runs, key=lambda x: -total(x[1]))]
    order_j = sorted([lab for lab, _m, _n in runs], key=lambda lab: -JUDGED.get(lab, {}).get("total", 0))
    print(f"\ndirection right {ok}/{n}; proxy order {' > '.join(order_p)}; judged order {' > '.join(order_j)}")
    import itertools as _it
    judged_runs = [(lab, m) for lab, m, _n in runs if lab in JUDGED]
    line = "pairwise order vs judged (pairs of judged submissions the proxy orders the same way; |judged gap| < 2 = tie, skipped):"
    for t in TASKS + ["total"]:
        ok = n = 0
        for (la, ma), (lb, mb) in _it.combinations(judged_runs, 2):
            pa, pb = (total(ma), total(mb)) if t == "total" else (ma.get(t, 0), mb.get(t, 0))
            dj = JUDGED[lb][t] - JUDGED[la][t]
            if abs(dj) < 2:
                continue
            n += 1
            ok += (pb - pa) * dj > 0
        line += f"  {t} {ok}/{n}"
    print(line)
    sampling_noise(pairs, subset)


def sampling_noise(pairs: list[str], subset: str, draws: int = 2000) -> None:
    """What 4 judged starts per task do to these numbers: draw 4 of the proxy's episodes per task (the same 4
    for every tree, as the judge uses the same starts for every submission) and report the spread of each
    tree's total and of each consecutive change."""
    import random
    rng = random.Random(7)
    eps = [e for e in json.loads(EPISODES.read_text()) if match(e, subset)]
    by_task = {t: [e["key"] for e in eps if e["task"] == t] for t in TASKS}
    runs = [(p.split("=", 1)[0], {r["key"]: float(r.get("score") or 0) for r in load(p.split("=", 1)[1])}) for p in pairs]
    tots = {lab: [] for lab, _ in runs}
    for _ in range(draws):
        pick = {t: [rng.choice(ks) for _ in range(4)] for t, ks in by_task.items() if ks}
        for lab, sc in runs:
            tots[lab].append(sum(WEIGHT[t] * sum(sc.get(k, 0.0) for k in ks) / 4 for t, ks in pick.items()) / 8)

    def sd(xs):
        mu = sum(xs) / len(xs)
        return (sum((x - mu) ** 2 for x in xs) / len(xs)) ** 0.5

    print("judge-like sampling (4 starts per task, the same for every tree): total SD "
          + ", ".join(f"{lab} {sd(v):.1f}" for lab, v in tots.items()) + "; change SD "
          + ", ".join(f"{a}->{b} {sd([y - x for x, y in zip(tots[a], tots[b])]):.1f}"
                      for (a, _), (b, _) in zip(runs, runs[1:])))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?")
    ap.add_argument("--judged", default="")
    ap.add_argument("--episodes", action="store_true", default=True)
    ap.add_argument("--compare", nargs="+")
    ap.add_argument("--subset", default="")
    ap.add_argument("--per-episode", action="store_true")
    ap.add_argument("--design", default="", help="score the runs under a named design (core, judge) instead of --subset")
    a = ap.parse_args()
    if a.compare:
        compare(a.compare, a.subset, a.design)
        if a.per_episode:
            print()
            per_episode(a.compare, a.subset)
    else:
        one(a.out, a.judged, a.episodes)


if __name__ == "__main__":
    main()
