"""Recompute descriptive measurements from one trace per unique start."""
import csv
import json
import math
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).parent
SEATS_MM = {"bore_m16": (7.2, 3.5), "hex_m30": (77.35, 77.5)}

def world_mm(pose, local):
    x, y, angle = pose
    u, v = local
    return (1000*x + math.cos(angle)*u - math.sin(angle)*v,
            1000*y + math.sin(angle)*u + math.cos(angle)*v)

def stats(values):
    values = list(values)
    return {"n": len(values), "mean": mean(values), "median": median(values),
            "min": min(values), "max": max(values)} if values else {"n": 0}

rows = sorted(map(json.loads, (ROOT/"aligned.jsonl").read_text().splitlines()), key=lambda r: r["seed"])
if len(rows) != 16 or {r["seed"] for r in rows} != set(range(900, 916)):
    raise ValueError("Expected the complete 16-start diagnostic")
episodes = []
for row in rows:
    pose, *trace = row["trace"]
    e = {k: row[k] for k in ("seed", "profile", "success", "quality", "steps")}
    e.update(fixture_xy_mm=pose["xy_mm"], fixture_yaw_deg_abs=abs(pose["yaw_deg"]),
             peak_n=row["safety_peaks"]["tcp_force_n"])
    for name, xy in SEATS_MM.items():
        e[name+"_xy_mm"] = math.dist(world_mm(pose["fixture_est"], xy), world_mm(pose["fixture_true"], xy))
    for stage in ("turn", "insert", "place"):
        samples = [s for s in trace if s["stage"].endswith("_"+stage)]
        if not samples:
            continue
        for name, key in (("xy", "xy_mm"), ("tip3d", "tip_mm")):
            vals = [s[key] for s in samples if s[key] is not None]
            if vals:
                e[f"{stage}_{name}_median_mm"] = median(vals)
                e[f"{stage}_{name}_last_mm"] = vals[-1]
        for index, axis in enumerate("xyz"):
            e[f"{stage}_hand_{axis}_truth_minus_est_mm"] = median(
                s["hand_truth_minus_est_mm"][index] for s in samples)
        e[f"{stage}_z_median_signed_mm"] = median(s["delta_mm"][2] for s in samples)
    episodes.append(e)

keys = list(dict.fromkeys(k for e in episodes for k in e))
with (ROOT/"per_episode.csv").open("w", newline="") as f:
    writer = csv.DictWriter(f, keys)
    writer.writeheader()
    writer.writerows(episodes)
summary = {k: stats(e[k] for e in episodes if k in e) for k in keys if k.endswith(("_mm", "_abs", "_n"))}
(ROOT/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
for k, s in summary.items():
    print(k, "n", s["n"], "median", round(s["median"], 3), "max", round(s["max"], 3))
