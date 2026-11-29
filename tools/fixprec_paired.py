"""Paired table for two tools/fixprec_modal.py runs on the same starts.

  python3 tools/fixprec_paired.py <base_run_dir> <cand_run_dir>

Per family (task:profile): completions, mean score, mean steps and mean Q over completions, protective stops,
episodes over 150 N, max /act; then every start whose score moved by more than 1 point. Only starts both runs
finished are counted (rows with an error are left out and listed).
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path


def load(d: str) -> dict:
    out: dict = {}
    p = Path(d) / "rows.jsonl"
    if not p.exists():
        return out
    for ln in p.read_text().splitlines():
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if "error" in r:
            out.setdefault("_errors", []).append(r["key"])
            continue
        out[r["key"]] = r
    return out


def fam(key: str) -> str:
    t, _s, p = key.split(":")
    return f"{t}:{p}"


def stats(rs: list) -> dict:
    ok = [r for r in rs if r["success"]]
    f = [(r.get("safety_peaks") or {}).get("tcp_force_n", 0.0) for r in rs]
    return {"n": len(rs), "ok": len(ok), "mean": sum(r["score"] for r in rs) / max(1, len(rs)),
            "steps": sum(r["steps"] for r in ok) / max(1, len(ok)),
            "q": sum((r.get("quality") or 0.0) for r in ok) / max(1, len(ok)),
            "stops": sum(bool(r.get("protective_stop")) for r in rs), "f150": sum(x > 150 for x in f),
            "fmax": max(f) if f else 0.0, "act": max((r.get("act_max_s") or 0.0) for r in rs) if rs else 0.0}


def row(name: str, n: int, sa: dict, sb: dict) -> str:
    return (f"| {name} | {n} | {sa['ok']} | {sb['ok']} | {sa['mean']:.2f} | {sb['mean']:.2f} | {sa['steps']:.0f} | "
            f"{sb['steps']:.0f} | {sa['q']:.3f} | {sb['q']:.3f} | {sa['stops']}/{sb['stops']} | {sa['f150']}/{sb['f150']} | "
            f"{sa['fmax']:.0f}/{sb['fmax']:.0f} | {sa['act']:.2f}/{sb['act']:.2f} |")


def main() -> None:
    a, b = load(sys.argv[1]), load(sys.argv[2])
    keys = sorted(k for k in a if k in b and not k.startswith("_"))
    fams: dict = defaultdict(list)
    for k in keys:
        fams[fam(k)].append(k)
    print("| family | n | base ok | cand ok | base mean | cand mean | base steps | cand steps | base Q | cand Q |"
          " stops b/c | >150N b/c | maxF b/c | max act s b/c |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    allb, allc = [], []
    for f, ks in sorted(fams.items()):
        allb += [a[k] for k in ks]
        allc += [b[k] for k in ks]
        print(row(f, len(ks), stats([a[k] for k in ks]), stats([b[k] for k in ks])))
    print(row("ALL", len(keys), stats(allb), stats(allc)))
    print()
    print("moved > 1 pt (base -> cand: score@steps Q limit):")
    for k in keys:
        x, y = a[k], b[k]
        if abs(x["score"] - y["score"]) > 1.0:
            print(f"  {k}: {x['score']:.2f}@{x['steps']} Q{(x.get('quality') or 0):.2f} {x.get('quality_limit')} -> "
                  f"{y['score']:.2f}@{y['steps']} Q{(y.get('quality') or 0):.2f} {y.get('quality_limit')}")
    only_a = sorted(set(a) - set(b) - {"_errors"})
    only_b = sorted(set(b) - set(a) - {"_errors"})
    if only_a or only_b or a.get("_errors") or b.get("_errors"):
        print("unpaired:", only_a, only_b, "errors:", a.get("_errors"), b.get("_errors"))


if __name__ == "__main__":
    main()
