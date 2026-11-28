"""One-line result for the team's shared test (Keanu's format), from run_policy_local.py output.

successes / N; mean score with failures counted as 0; protective stops; median steps on successes;
split by start (lying / standing / leaning bolt, washer) using labels rendered from the same pack.

Usage:
  python3 tools/report_shared_test.py RESULTS.json LABELS.jsonl [name]
"""
import json
import statistics
import sys
from collections import defaultdict


def kind(label: dict) -> str:
    p = next(x for x in label["parts"] if x["role"] == "task")
    if p["shape"] != "bolt":
        return p["shape"]
    zx = abs(p["rot"][6])  # world z of the bolt's axis
    return "lying" if zx < 0.35 else "standing" if zx > 0.9 else "leaning"


def main() -> None:
    res = json.load(open(sys.argv[1]))["rows"]
    labels = {json.loads(l)["seed"]: json.loads(l) for l in open(sys.argv[2])}
    name = sys.argv[3] if len(sys.argv) > 3 else "policy"
    n = len(res)
    ok = [r for r in res if r["success"]]
    mean0 = sum(r["score"] for r in ok) / n if n else 0.0
    stops = sum(1 for r in res if r.get("protective_stop"))
    med = statistics.median(r["steps"] for r in ok) if ok else None
    split = defaultdict(lambda: [0, 0])
    for r in res:
        k = kind(labels[r["seed"]]) if r["seed"] in labels else "?"
        split[k][0] += r["success"]
        split[k][1] += 1
    order = ["lying", "standing", "leaning", "washer"]
    parts = ", ".join(f"{k} {split[k][0]}/{split[k][1]}" for k in order + sorted(set(split) - set(order)) if k in split)
    print(f"{name}: {len(ok)}/{n} successes; mean score {mean0:.1f} (failures as 0); {stops} protective stops; "
          f"median steps on successes {med}; by start: {parts}")


if __name__ == "__main__":
    main()
