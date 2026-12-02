"""How well Tika's Core-6 (origin/tikadevin/posefit-integrated da78b6f, hidden_proxies + P1/P2) tracks the judges,
run in our harness on the five judged trees (runs/c6-<tree>, manifest_core6.json: seeds 100-111 public as
modal_eval_suite.py, plus 6 eval-profile seeds).

    python3 core6_check.py [--profile c6pub|c6eval|all]

Tika's labels: H1 washer-bolt stack, H2 washer on standing bolt, H3 stand bolt in tray, H4 M24 bolt + M36 nut.
Judged columns are compared both under our family mapping (h2 stand, h3 ring) and Tika's (h2 ring, h3 stand).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calib  # noqa: E402

TREES = ("148", "159", "174", "187", "200")


def main(argv: list[str]) -> None:
    prof = argv[argv.index("--profile") + 1] if "--profile" in argv else "c6pub"
    rows = {}
    for t in TREES:
        got = calib.load_rows([calib.ROOT / "runs" / f"c6-{t}"])
        got = [r for r in got if prof == "all" or r.get("slice_profile") == prof]
        fam = {}
        for f in calib.FAMILIES:
            sc = [float(r["score"]) for r in got if r["family"] == f]
            fam[f] = (sum(sc) / len(sc), len(sc)) if sc else (None, 0)
        rows[t] = fam
    print(f"Core-6 ({prof}) per tree: family mean (n) vs judged [ours h2=stand,h3=ring | Tika h2=ring,h3=stand]")
    err_ours, err_tika, totals = [], [], {}
    for t in TREES:
        j = calib.judged_scores(t)
        p = {f: v[0] for f, v in rows[t].items()}
        if any(v is None for v in p.values()):
            print(t, "incomplete", {f: v[1] for f, v in rows[t].items()})
            continue
        totals[t] = calib.total_of(p)
        swap = dict(j, stand=j["ring"], ring=j["stand"])
        err_ours += [abs(p[f] - j[f]) for f in calib.FAMILIES]
        err_tika += [abs(p[f] - swap[f]) for f in calib.FAMILIES]
        print(f"#{t} " + " ".join(f"{f} {p[f]:5.1f}/{j[f]:5.1f}" for f in calib.FAMILIES)
              + f" | total {totals[t]:5.1f} judged {j['total']:5.1f}")
    if totals:
        judged = {t: calib.judged_scores(t)["total"] for t in totals}
        order = sorted(totals, key=lambda t: -totals[t])
        print("Core-6 order ", order, " judged order", sorted(judged, key=lambda t: -judged[t]))
        print(f"discordant total pairs {calib.discordant([totals[t] for t in totals], [judged[t] for t in totals])}"
              f" | per-task MAE ours-mapping {sum(err_ours) / len(err_ours):.1f}  Tika-mapping {sum(err_tika) / len(err_tika):.1f}"
              f" | total MAE {sum(abs(totals[t] - judged[t]) for t in totals) / len(totals):.1f}")


if __name__ == "__main__":
    main(sys.argv[1:])
