"""Tables from results.json: misfit distributions per (true pose, part) and confusion matrices per LOOSE_FIT."""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

rows = json.loads((Path(__file__).resolve().parent / "results.json").read_text())
LOOSE = ("1.0", "1.5", "2.0", "2.5", "3.0", "4.0")
POSES = ("lying", "leaning", "standing")
for variant in ("relabel", "calibrated", "nominal"):
    rs = [r for r in rows if r["variant"] == variant]
    scenes = {(r["task"], r["seed"]) for r in rs}
    print(f"\n===== variant {variant}: {len(scenes)} scenes, {len(rs)} bolts; calibrated camera ok in "
          f"{sum(1 for r in rs if r.get('calibrated_camera'))} bolts =====")
    miss = Counter((r["truth"], r["miss"]) for r in rs if not r["detected"])
    print("not detected:", dict(miss), " total", sum(miss.values()), " by truth", dict(Counter(r["truth"] for r in rs if not r["detected"])))
    print("truth counts (all bolts):", dict(Counter(r["truth"] for r in rs)), " by part", dict(Counter((r["truth"], r["part_id"][5:8]) for r in rs)))
    det = [r for r in rs if r["detected"]]
    print("\ntruth     part  n   lying-misfit mm (min/med/p90/max)   standing-misfit mm (min/med/p90/max)  (fits missing: n)")
    groups = defaultdict(list)
    for r in det:
        groups[(r["truth"], r["part_id"][5:8])].append(r)
    for key in sorted(groups, key=lambda k: (POSES.index(k[0]), k[1])):
        g = groups[key]
        fl = [r["fits"]["lying"] * 1000 for r in g if r["fits"]]
        fs = [r["fits"]["standing"] * 1000 for r in g if r["fits"]]
        f = lambda a: "/".join(f"{x:6.1f}" for x in (np.min(a), np.median(a), np.percentile(a, 90), np.max(a))) if a else "-"
        print(f"{key[0]:9s} {key[1]}  {len(g):3d}   {f(fl)}      {f(fs)}   ({len(g) - len(fl)})")
    print("\nconfusion (rows truth, cols predicted), detected bolts only")
    for L in LOOSE:
        c = Counter((r["truth"], r[L]["pose"]) for r in det)
        print(f" LOOSE_FIT {L}:")
        for t in POSES:
            print("   ", f"{t:9s}", {p: c[(t, p)] for p in ("lying", "leaning", "standing", "error") if c[(t, p)]})
        bad = sum(v for (t, p), v in c.items() if t != p)
        ly_st = c[("lying", "standing")]
        print(f"    wrong {bad}/{len(det)}  (lying called standing: {ly_st}; lying called error {c[('lying','error')]}; standing called error {c[('standing','error')]})")
    # scenes changed vs 2.5
    base = {(r["task"], r["seed"], r["name"]): r["2.5"]["pose"] for r in det}
    for L in LOOSE:
        ch = [(r["task"], r["seed"], r["name"], r["truth"], base[(r["task"], r["seed"], r["name"])], r[L]["pose"]) for r in det
              if r[L]["pose"] != base[(r["task"], r["seed"], r["name"])]]
        print(f" vs 2.5, L={L}: {len(ch)} bolts change in {len({(c[0], c[1]) for c in ch})} scenes", [c[3:] for c in ch][:6])
