import json
from pathlib import Path
rows = json.loads((Path(__file__).resolve().parent / "results.json").read_text())
for variant in ("nominal", "relabel", "calibrated"):
    print("==", variant)
    for r in rows:
        if r["variant"] != variant or not r["detected"]: continue
        f = r["fits"]
        if r["truth"] == "lying" and r["2.5"]["pose"] != "lying":
            print("LYING->", r["2.5"]["pose"], r["task"], r["seed"], r["part_id"], {k: round(v*1000, 1) for k, v in f.items()}, "3.0:", r["3.0"]["pose"])
        if r["truth"] == "lying" and r["part_id"].endswith("100") and f["lying"] > 0.024:
            print("  lying m30 high", r["task"], r["seed"], variant, {k: round(v*1000, 1) for k, v in f.items()}, r["2.5"]["pose"], r["3.0"]["pose"], r["head_px"], r["tip_px"])
        if r["truth"] == "standing" and f["standing"] > 0.02:
            print("  standing high", r["task"], r["seed"], r["part_id"], {k: round(v*1000, 1) for k, v in f.items()}, r["2.5"]["pose"], r["3.0"]["pose"])
