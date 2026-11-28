"""Score table for a run pair next to the baseline, protective stops, and the starts whose outcome changed."""
import json, sys, collections
R = "/Users/keanu/hackathons/aienginerobot/runs/"
def load(prefix):
    rows = {}
    for half in ("public", "hidden"):
        try:
            for l in open(f"{R}{prefix}-{half}/results.jsonl"):
                r = json.loads(l); rows[(r["task"], r["seed"])] = r
        except FileNotFoundError:
            pass
    return rows
def fam(task):
    return {"bolt_to_tray": "tray", "bolt_and_nut_to_fixture": "fixture"}.get(task, task.split("_")[0])
def summary(rows):
    by_task = collections.defaultdict(list)
    for (t, s), r in rows.items(): by_task[t].append(r["score"])
    task_mean = {t: sum(v) / len(v) for t, v in by_task.items()}
    fams = collections.defaultdict(list)
    for t, m in task_mean.items(): fams[fam(t)].append(m)
    f = {k: sum(v) / len(v) for k, v in fams.items()}
    total = None
    if all(k in f for k in ("tray", "fixture", "stack", "ring", "stand", "pair")):
        total = (f["tray"] + f["fixture"] + 1.5 * (f["stack"] + f["ring"] + f["stand"] + f["pair"])) / 8
    stops = [(k, r["protective_stop"]) for k, r in rows.items() if r.get("protective_stop")]
    return task_mean, f, total, stops
base = load("auto-fde7e46-b8a4275")
names = sys.argv[1:]
runs = {n: load(n) for n in names}
bt, bf, btot, bstops = summary(base)
print(f"{'':26s}{'baseline':>10s}" + "".join(f"{n:>14s}" for n in names))
print(f"{'episodes':26s}{len(base):10d}" + "".join(f"{len(runs[n]):14d}" for n in names))
sums = {n: summary(runs[n]) for n in names}
for k in ("tray", "fixture", "stack", "ring", "stand", "pair"):
    print(f"{k:26s}{bf.get(k, float('nan')):10.1f}" + "".join(f"{sums[n][1].get(k, float('nan')):14.1f}" for n in names))
print(f"{'TOTAL':26s}{btot:10.2f}" + "".join((f"{sums[n][2]:14.2f}" if sums[n][2] is not None else f"{'partial':>14s}") for n in names))
print(f"{'protective stops':26s}{len(bstops):10d}" + "".join(f"{len(sums[n][3]):14d}" for n in names))
print(f"{'wins':26s}{sum(r['success'] for r in base.values()):10d}" + "".join(f"{sum(r['success'] for r in runs[n].values()):14d}" for n in names))
print("-- per task")
for t in sorted(bt):
    print(f"{t:26s}{bt[t]:10.1f}" + "".join(f"{sums[n][0].get(t, float('nan')):14.1f}" for n in names))
for n in names:
    print(f"-- {n}: stops {sums[n][3]}")
    ch = [(k, base[k], r) for k, r in sorted(runs[n].items()) if k in base and (base[k]["success"] != r["success"] or abs(base[k]["score"] - r["score"]) >= 5)]
    print(f"-- {n}: {len(ch)} starts changed (success flip or |score change| >= 5); up {sum(r['score'] > b['score'] for _, b, r in ch)}, down {sum(r['score'] < b['score'] for _, b, r in ch)}")
    for k, b, r in ch:
        print(f"   {k[0]}-{k[1]:<4d} {b['score']:5.1f} -> {r['score']:5.1f}  {'WIN' if r['success'] and not b['success'] else 'LOST' if b['success'] and not r['success'] else ''}")
    routes = collections.Counter((fam(k[0]), (r.get("notes") or "")[2:].split("'")[0][:70]) for k, r in runs[n].items())
    print("   routes:", sorted(routes.items()))
    print("   act_s max", max((r["act_s"] for r in runs[n].values()), default=0), "missing", sorted(set(base) - set(runs[n]))[:12])
