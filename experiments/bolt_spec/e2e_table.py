"""Per-episode matched table (e2e-rollouts.jsonl) and survey statistics from the modal_eval runs.

  python experiments/bolt_spec/e2e_table.py
"""
from __future__ import annotations

import json
import os
import re
import statistics
from pathlib import Path

E = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval"))
BASE = ("h2_fix_hidden", "bspec_base_bore", "bspec_base_public")
SPEC = ("bspec_v1_prac", "bspec_v1_public")


def load(names):
    rows = {}
    for n in names:
        for r in json.load(open(E / n / "results.json"))["rows"]:
            rows[(r["task"], r["seed"])] = r
    return rows


def main():
    b, n = load(BASE), load(SPEC)
    out = []
    for k in sorted(set(b) & set(n)):
        notes = [x for x in n[k].get("notes", []) if "bolt survey" in x or "bolt specialist" in x]
        out.append({"task": k[0], "seed": k[1], "base_success": b[k]["success"], "base_score": b[k]["score"],
                    "base_steps": b[k]["steps"], "base_stop": bool(b[k].get("protective_stop")),
                    "spec_success": n[k]["success"], "spec_score": n[k]["score"], "spec_steps": n[k]["steps"],
                    "spec_stop": bool(n[k].get("protective_stop")), "spec_survey_notes": notes})
    dest = Path(__file__).with_name("e2e-rollouts.jsonl")
    dest.write_text("".join(json.dumps(r) + "\n" for r in out))
    answers = [x for r in out for x in r["spec_survey_notes"] if "(bolt specialist)" in x]
    p1 = [x for r in out for x in r["spec_survey_notes"] if "survey (" in x and "(bolt specialist)" not in x]
    other = [x for r in out for x in r["spec_survey_notes"]
             if any(w in x for w in ("abstained", "found nothing", "unreachable", "no bolt survey", "kept"))]
    flips = []
    for x in answers:
        m = re.search(r"\(bolt specialist\) (\w+) \(was (\w+)\)", x)
        if m and m.group(1) != m.group(2):
            flips.append(x)
    print(f"{len(out)} matched episodes; specialist answers {len(answers)}, P1 fallback answers {len(p1)}, "
          f"rest-pose changes {len(flips)}, abstain / skip notes {len(other)}")
    for x in flips + other:
        print("  ", x[:200])
    ms = [float(re.search(r"(\d+) ms", x).group(1)) for x in answers]
    mv = [float(re.search(r"moved (\d+) mm", x).group(1)) for x in answers]
    if ms:
        print(f"call ms median {statistics.median(ms)}, moved mm median {statistics.median(mv)}, max {max(mv)}")


if __name__ == "__main__":
    main()
