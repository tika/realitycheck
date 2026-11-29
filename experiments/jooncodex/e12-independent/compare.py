"""Join two completed HTTP evaluations on task, reset seed, and reset profile."""
import argparse
import csv
import json
from itertools import groupby
from pathlib import Path
from statistics import mean

def read(path):
    records = [json.loads(line) for line in path.read_text().splitlines()]
    out = {}
    for row in records:
        k = row["task"], row["seed"], row["slice_profile"]
        if "score" not in row:
            raise ValueError(f"Missing score for {k}: {row.get('error')}")
        if k in out:
            raise ValueError(f"Duplicate start {k}")
        out[k] = row
    return out

def compare(jobfile, refpath, patchpath, folder):
    jobs = json.loads(jobfile.read_text())
    keys = {(j["task"], j["seed"], j["profile"]) for j in jobs}
    base, patch = read(refpath), read(patchpath)
    if set(base) != keys or set(patch) != keys:
        raise ValueError(f"Expected {len(keys)} unique starts, got {len(base)} base and {len(patch)} patch")
    rows = []
    for key in sorted(keys):
        a,b = base[key],patch[key]
        row = dict(task=key[0], seed=key[1], profile=key[2], family=a["family"])
        for name,r in (("base",a),("patch",b)):
            for field in ("score","success","steps","quality","max_act_s","backend"):
                row[name+"_"+field] = r[field]
            row[name+"_stop"] = bool(r["protective_stop"])
            row[name+"_stop_limit"] = (r["protective_stop"] or {}).get("limit")
            row[name+"_force_n"] = r["safety_peaks"]["tcp_force_n"]
        row["delta_score"] = round(b["score"]-a["score"], 3)
        rows.append(row)
    def summarize(group):
        x = {}
        for name in ("base","patch"):
            x[name] = {
                "successes":sum(r[name+"_success"] for r in group),
                "mean_score":mean(r[name+"_score"] for r in group),
                "mean_steps":mean(r[name+"_steps"] for r in group),
                "mean_quality":mean(r[name+"_quality"] for r in group),
                "max_force_n":max(r[name+"_force_n"] for r in group),
                "stops":sum(r[name+"_stop"] for r in group),
                "max_act_s":max(r[name+"_max_act_s"] for r in group)}
        changed = [r["delta_score"] for r in group if r["base_success"] and r["delta_score"]]
        return {"n":len(group), **x,"success_gains":sum(not r["base_success"] and r["patch_success"] for r in group),
                "success_losses":sum(r["base_success"] and not r["patch_success"] for r in group),
                "new_stop_keys":[[r["task"],r["seed"]] for r in group if r["patch_stop"] and not r["base_stop"]],
                "new_over_150n_keys":[[r["task"],r["seed"]] for r in group if r["patch_force_n"] > 150 >= r["base_force_n"]],
                "changed_score_base_success_count":len(changed), "changed_score_base_success_range": [min(changed),max(changed)] if changed else []}
    summary={"all":summarize(rows)}
    for family, group in groupby(sorted(rows,key=lambda r:r["family"]),key=lambda r:r["family"]):
        summary[family]=summarize(list(group))
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/"paired.csv").open("w", newline="") as f:
        w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
    (folder/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary))
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("jobs", "baseline", "candidate", "output"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    compare(args.jobs,args.baseline,args.candidate,args.output)
