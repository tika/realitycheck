"""Comparison table for tools/leaning_bench.sh: python3 tools/leaning_report.py <cand_dir> <base_dir> [--labels cand,base]

Each dir holds rows.jsonl from tools/leaning_modal.py. Per start: completion (OK / -), score (0 unless completed),
steps, protective stop (limit name), max TCP force over the episode (N; '!' = over the 150 N team rule), and the
engine's realised start pose of the goal bolt(s). Then totals per group (leaning / control) x source (practice / sweep).
Standard library only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

FORCE_RULE = 150.0


def load(d: Path) -> dict[str, dict]:
    rows = {}
    p = d / "rows.jsonl"
    if p.exists():
        for line in p.open():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            rows[r.get("key")] = r
    return rows


def cell(r: dict | None) -> tuple[str, dict]:
    if r is None:
        return f"{'(missing)':<33}", {}
    if r.get("error"):
        return f"{'ERR ' + r['error'][:29]:<33}", {"err": 1}
    ok = bool(r.get("success"))
    score = float(r.get("score") or 0) if ok else 0.0
    stop = r.get("protective_stop") or {}
    stop_s = (stop.get("limit") or "stop")[:9] if stop else "-"
    f = (r.get("safety_peaks") or {}).get("tcp_force_n")
    over = f is not None and f > FORCE_RULE
    f_s = "?" if f is None else f"{f:.0f}{'!' if over else ''}"
    txt = f"{'OK' if ok else '-':<3}{score:>6.1f}{int(r.get('steps') or 0):>6} {stop_s:<9} {f_s:>6}"
    return f"{txt:<33}", {"n": 1, "ok": int(ok), "score": score, "stop": int(bool(stop)), "over": int(over),
                          "fmax": f or 0.0}


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    labels = ["cand", "base"]
    if "--labels" in sys.argv:
        labels = sys.argv[sys.argv.index("--labels") + 1].split(",")
        args = [a for a in args if a != sys.argv[sys.argv.index("--labels") + 1]]
    cand_d, base_d = Path(args[0]), Path(args[1])
    cand, base = load(cand_d), load(base_d)
    keys = list(dict.fromkeys([*cand, *base]))
    if cand and base:   # compare like with like: a subset run (RC_BENCH_ONLY) against a full reused base
        only_one = [k for k in keys if (k in cand) != (k in base)]
        keys = [k for k in keys if k in cand and k in base]
        if only_one:
            print(f"({len(only_one)} starts in one arm only, left out: {', '.join(sorted(only_one)[:6])}"
                  f"{' ...' if len(only_one) > 6 else ''})")
    order = {"leaning": 0, "control": 1}
    src_order = {"practice": 0, "sweep": 1}

    def meta(k):
        return cand.get(k) or base.get(k) or {}
    keys.sort(key=lambda k: (order.get(meta(k).get("group"), 2), src_order.get(meta(k).get("src"), 2), k))
    hdr = f"{'start':<30} {'grp':<4} {'true pose':<16}| {labels[0] + ': ok score steps stop Fmax':<33}| {labels[1] + ': ok score steps stop Fmax':<33}| d"
    print(hdr)
    print("-" * len(hdr))
    tot: dict = {}
    for k in keys:
        m = meta(k)
        c_txt, c_t = cell(cand.get(k))
        b_txt, b_t = cell(base.get(k))
        tp = m.get("true_pose") or "?"
        if m.get("design_pose") and m.get("src") == "sweep" and tp != "?" and m["design_pose"] not in tp.split("/"):
            tp += "*"
        diff = ""
        if c_t.get("ok", 0) != b_t.get("ok", 0):
            diff = "+" if c_t.get("ok", 0) > b_t.get("ok", 0) else "LOST"
        elif c_t.get("over", 0) > b_t.get("over", 0):
            diff = ">150N"
        print(f"{k:<30} {m.get('group', '?')[:4]:<4} {tp[:16]:<16}| {c_txt}| {b_txt}| {diff}")
        for grp in ((m.get("group"), m.get("src")), (m.get("group"), "all"), ("all", "all")):
            for arm, t in ((0, c_t), (1, b_t)):
                acc = tot.setdefault(grp, [{}, {}])[arm]
                for kk, v in t.items():
                    acc[kk] = max(acc.get(kk, 0), v) if kk == "fmax" else acc.get(kk, 0) + v
    print()
    print(f"{'totals':<22}| {labels[0] + ': ok/n  score  stops  >150N  maxF':<38}| {labels[1] + ': ok/n  score  stops  >150N  maxF':<38}")
    for grp in sorted(tot, key=lambda g: (order.get(g[0], 2), src_order.get(g[1], 2))):
        cells = []
        for acc in tot[grp]:
            cells.append(f"{acc.get('ok', 0):>3}/{acc.get('n', 0):<3}{acc.get('score', 0):>7.1f}{acc.get('stop', 0):>7}"
                         f"{acc.get('over', 0):>7}{acc.get('fmax', 0):>6.0f}{('  err ' + str(acc['err'])) if acc.get('err') else '':<6}")
        print(f"{grp[0] + ' / ' + grp[1]:<22}| {cells[0]:<38}| {cells[1]:<38}")
    print("\nok = completed; score counts completions only (step-based quality); stop = protective stop that ended the"
          " repetition; Fmax = max TCP force over the episode (measured only); '!' / >150N = over the team's 150 N rule;"
          " d: + gained / LOST vs base; '*' after a sweep pose = engine pose differs from the design's.")


if __name__ == "__main__":
    main()
