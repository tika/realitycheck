"""Analyse domain-sweep runs (tools/domain_sweep.py rows.jsonl) -> HTML coverage map + summary JSON.

  python tools/domain_sweep_report.py --run router2148 [--ring-alt router2148_ring_rcv1 --ring-extra router2148_ring]
      [--baseline baseline_58fc] [--gifs gifs_router2148] --out reports/domain_sweep

Per row: the design factors, realised scene (engine log), outcome, a failure category from the policy's own notes
plus the engine's goal_first_met, and the expected judged points lost:
  loss(e) = w_f / 8 * (R_f - score_e) / n_f    (w = 1 public family, 1.5 hidden family; R_f = the family's mean
  successful score, 80 if none; n_f = the family's episodes) - what the episode's failure costs the judged total if
  family f were a judged task and its starts were drawn like this design.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

RUNS = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/domain_sweep/runs"))
PUBLIC = ("pub_tray", "pub_fixture")
EXPECTED_ROUTE = {"pub_tray": {"tray"}, "pub_fixture": {"other"}, "tray_bolt": {"tray"}, "tray_nut": {"tray"},
                  "stand": {"stand"}, "ring": {"ring"}, "stack": {"stack"}, "pair_any": {"pair", "m36"},
                  "pair_bn": {"pair", "m36"}, "pair_nb": {"pair", "m36"}, "bore": {"other"}, "pocket": {"other", "m36"}}
CATS = ["error", "protective_stop", "misroute", "wrong_part", "fixture_not_found", "part_not_found", "pose_unclear", "pose_misread",
        "policy_exception", "plan_declined", "grasp_missed", "timeout", "placed_then_lost", "seat_test_failed", "other"]
CAT_TEXT = {
    "error": "worker / container error", "protective_stop": "protective stop (safety box / speed)",
    "misroute": "instruction parsed to the wrong family", "wrong_part": "wrong part or seat chosen (goal reader / detector)",
    "fixture_not_found": "fixture not found", "part_not_found": "target part not found (look failed)",
    "pose_misread": "bolt planned in the wrong start pose (e.g. a standing or leaning bolt planned as lying)",
    "pose_unclear": "start pose misread", "policy_exception": "policy exception mid-plan",
    "plan_declined": "plan declined (no safe approach / insertion)", "grasp_missed": "grasp missed",
    "timeout": "ran out of time (1200 steps)", "placed_then_lost": "every goal registered at some step, then lost before the 0.5 s hold (knocked out, decoy, order)",
    "seat_test_failed": "finished its plan(s) with no failure note, a goal never registered as placed (seat test failed; "
                        "for ring_act / lean_stack: the delegate stopped short)",
    "other": "other"}
# Judge plausibility of the primary part's start zone: within ~5 cm of a public / matrix spawn pad (in_dist), next
# to the fixture face (edge), or a table edge / corner / beside the fixture the published tasks never use (ood).
ZONE_CLASS = {"nominal": "in_dist", "right_edge": "in_dist", "lean_face": "in_dist", "near_fixture": "edge",
              "near_robot": "ood", "far_front": "ood", "corner_near": "ood", "corner_far": "ood", "fixture_front": "ood"}
FACTORS = ["family", "zone_class", "goal_view", "size", "pose", "pose2", "zone_eff", "fix_xy", "fix_yaw", "clutter", "touching", "camera", "light",
           "phrasing_used", "room", "cam_real", "fix_shrunk"]
PAIRS = [("pose", "family"), ("zone_class", "family"), ("goal_view", "family"), ("zone_eff", "family"), ("zone_eff", "camera"), ("fix_xy", "fix_yaw"),
         ("clutter", "family"), ("camera", "light"), ("phrasing_used", "family"), ("zone_eff", "pose"),
         ("fix_yaw", "family"), ("camera", "family")]


def load(name):
    p = RUNS / name / "rows.jsonl"
    rows, bad = {}, 0
    if not p.exists():
        return [], 0
    for line in p.open():
        try:
            r = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if r.get("error") and r["seed"] in rows:
            continue
        rows[r["seed"]] = r
    return list(rows.values()), bad


def notes_of(r):
    return [n for n in (r.get("notes") or []) if isinstance(n, str)]


def route_of(r):
    for n in notes_of(r):
        m = re.match(r"route: (\w+) -> (\w+)", n)
        if m:
            return m.group(1), m.group(2)
    return None, None


def goal_parts(task):
    drawing = {p["id"]: p["part"] for p in task["parts"]}
    return {drawing[g["part"]] for g in task["goals"]}


def categorize(r, task):
    if r.get("success"):
        return "success"
    if r.get("error"):
        return "error"
    if r.get("protective_stop"):
        return "protective_stop"
    d = r["design"]
    fam_r, owner = route_of(r)
    if fam_r and fam_r not in EXPECTED_ROUTE[d["family"]]:
        return "misroute"
    text = " ## ".join(notes_of(r))
    want = goal_parts(task)
    m = re.search(r"goals from goal images: ([^(#]*)", text)
    m2 = re.search(r"pictures ([^;#]*)", text)
    for mm in (m, m2):
        if mm:
            read = set(re.findall(r"((?:bolt|nut|washer)_m\d+(?:x\d+)?)\s*->", mm.group(1)))
            if read and not read <= want:
                return "wrong_part"
    planned = set(re.findall(r"goal \d+: (?:lying|standing|leaning|on_edge)?\s*((?:bolt|nut|washer)_m\d+(?:x\d+)?) "
                             r"(?:insertion|stand-in-tray|tray|pocket|ring|\w+) plan", text))
    if planned and not planned <= want:
        return "wrong_part"
    if "fixture=False" in text:
        return "fixture_not_found"
    if "target=False" in text or "not found" in text:
        return "part_not_found"
    if "pose unclear" in text:
        return "pose_unclear"
    # the plan's start pose for each bolt vs the pose the engine actually spawned it in
    real_parts = (r.get("real") or {}).get("parts") or {}
    drawing = {p["id"]: p["part"] for p in task["parts"]}
    for pid, info in real_parts.items():
        d_ = drawing.get(pid, "")
        if not d_.startswith("bolt") or d_ not in want:
            continue
        plans = re.findall(rf"goal \d+: (lying|standing|leaning) {d_} \S+", text)
        if plans and plans[0] != info.get("pose"):
            return "pose_misread"
    if re.search(r"step \d+: \w+(Error|Exception)", text):
        return "policy_exception"
    if "declined" in text or "no safe" in text:
        return "plan_declined"
    if "grasp missed" in text:
        return "grasp_missed"
    gfm = (((r.get("final") or {}).get("simulator_state") or {}).get("goal_first_met")) or []
    if r.get("steps", 0) >= 1200:
        return "timeout"
    if gfm and all(g >= 0 for g in gfm):
        return "placed_then_lost"
    return "seat_test_failed"


def derive(rows, design_eps):
    by_seed = {e["seed"]: e for e in design_eps}
    out = []
    for r in rows:
        ep = by_seed.get(r["seed"])
        if ep is None:
            continue
        d = dict(r.get("design") or {k: v for k, v in ep.items() if k != "task"})
        r["design"] = d
        real = r.get("real") or {}
        x = {k: d.get(k) for k in ("family", "size", "pose", "pose2", "zone", "fix_xy", "fix_yaw", "clutter",
                                     "touching", "camera", "light", "phrasing_used", "instruction", "idx", "task_id")}
        x["seed"] = r["seed"]
        x["pose2"] = x["pose2"] or "-"
        x["zone_eff"] = "lean_face" if d.get("pose") == "leaning" and d["family"] not in ("ring",) else d.get("zone")
        x["zone_class"] = ZONE_CLASS.get(x["zone_eff"], "ood")
        # Any goal part (primary or secondary) starting where the side cameras barely see it (the far / far-right
        # table: world x > 0.85, or x > 0.78 with y < -0.45; measured: nuts there were never found)
        gp = {g["part"] for g in ep["task"]["goals"]} | {g["on"] for g in ep["task"]["goals"] if g.get("on")}
        xy = [v["xy"] for n_, v in (real.get("parts") or {}).items() if n_ in gp and v.get("pose") != "leaning"]
        x["goal_view"] = ("edge_of_view" if any(p[0] > 0.85 or (p[0] > 0.78 and p[1] < -0.45) for p in xy)
                          else "in_view")
        x["plausible"] = x["zone_class"] != "ood" and x["goal_view"] == "in_view"
        x["room"] = real.get("room", "?")
        cams = real.get("camera") or {}
        pos = max((v[0] for v in cams.values()), default=0.0)
        x["cam_real"] = "<2cm" if pos < 0.02 else ("2-4cm" if pos < 0.04 else ">=4cm")
        x["cam_pos_max_m"] = pos
        fs = real.get("fixture_scale", 1.0)
        x["fix_shrunk"] = "exact" if fs == 1.0 else ("shrunk" if fs and fs > 0 else "nominal")
        x["fixture_real"] = real.get("fixture")
        x["clutter_real"] = real.get("clutter_n")
        x["success"] = bool(r.get("success"))
        x["score"] = float(r.get("score") or 0.0)
        x["steps"] = r.get("steps")
        x["act_s"] = float(r.get("act_s") or 0.0)
        x["wall_s"] = r.get("wall_s")
        x["protective_stop"] = r.get("protective_stop")
        x["phase"] = r.get("phase")
        x["route"] = "%s -> %s" % route_of(r)
        x["category"] = categorize(r, ep["task"])
        x["notes"] = [n for n in notes_of(r) if not n.startswith(("right camera refined", "fixture refined"))]
        gfm = (((r.get("final") or {}).get("simulator_state") or {}).get("goal_first_met")) or []
        x["goal_first_met"] = gfm
        x["quality_limit"] = (r.get("final") or {}).get("quality_limit")
        x["gif"] = r.get("gif")
        x["w"] = 1.0 if d["family"] in PUBLIC else 1.5
        out.append(x)
    fam = defaultdict(list)
    for x in out:
        fam[x["family"]].append(x)
    for f, xs in fam.items():
        ok = [x["score"] for x in xs if x["success"]]
        ref = sum(ok) / len(ok) if ok else 80.0
        mean = sum(x["score"] for x in xs) / len(xs)
        p = sum(x["success"] for x in xs) / len(xs)
        for x in xs:
            x["loss"] = x["w"] / 8 * max(0.0, ref - x["score"]) / len(xs) if not x["success"] else 0.0
            x["fam_mean"], x["fam_p"], x["fam_ref"] = mean, p, ref
    return out


def wilson(k, n, z=1.64):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def table(xs, key):
    g = defaultdict(list)
    for x in xs:
        g[str(x[key])].append(x)
    res = {}
    for lvl, ys in g.items():
        k, n = sum(y["success"] for y in ys), len(ys)
        exp = sum(y["fam_p"] for y in ys)
        res[lvl] = {"n": n, "success": k, "rate": round(k / n, 3), "ci90": [round(v, 2) for v in wilson(k, n)],
                    "mean_score": round(sum(y["score"] for y in ys) / n, 1),
                    "delta_vs_family": round((k - exp) / n, 3),
                    "loss": round(sum(y["loss"] for y in ys), 3),
                    "excess_loss": round(sum(y["w"] / 8 * (y["fam_mean"] - y["score"]) / len([z for z in xs if z["family"] == y["family"]]) for y in ys), 3),
                    "protective_stops": sum(1 for y in ys if y["protective_stop"]),
                    "act_s_max": round(max(y["act_s"] for y in ys), 1)}
    return res


def order_levels(key, levels):
    pref = {"zone_eff": ["nominal", "near_fixture", "fixture_front", "near_robot", "far_front", "right_edge",
                         "corner_near", "corner_far", "lean_face"],
            "fix_xy": ["centre", "mid", "edge"], "fix_yaw": ["small", "public", "wide"],
            "camera": ["public", "mid", "cap"], "light": ["public", "wide"], "cam_real": ["<2cm", "2-4cm", ">=4cm"],
            "pose": ["lying", "standing", "leaning", "on_edge"], "pose2": ["-", "lying", "on_edge"],
            "family": ["pub_tray", "pub_fixture", "tray_bolt", "tray_nut", "stand", "ring", "stack", "pair_any",
                       "pair_bn", "pair_nb", "bore", "pocket"]}
    p = pref.get(key)
    if p:
        return [l for l in p if l in levels] + sorted(l for l in levels if l not in p)
    return sorted(levels, key=lambda s: (len(s), s))


def color(rate):
    # red (0) -> amber (0.5) -> green (1), light backgrounds
    r = int(235 - 120 * rate) if rate > 0.5 else 235
    g = int(110 + 140 * min(1.0, rate * 2)) if rate <= 0.5 else 225
    b = 120
    return f"rgb({r},{g},{b})"


def cell(stats):
    if not stats:
        return "<td class=e></td>"
    return (f"<td style='background:{color(stats['rate'])}' title='n={stats['n']} mean {stats['mean_score']}'>"
            f"{stats['success']}/{stats['n']}<br><small>{stats['mean_score']:.0f} pts</small></td>")


def interaction(xs, a, b):
    la = order_levels(a, {str(x[a]) for x in xs})
    lb = order_levels(b, {str(x[b]) for x in xs})
    g = defaultdict(list)
    for x in xs:
        g[(str(x[a]), str(x[b]))].append(x)
    st = {k: {"n": len(v), "success": sum(y["success"] for y in v), "rate": sum(y["success"] for y in v) / len(v),
              "mean_score": sum(y["score"] for y in v) / len(v)} for k, v in g.items()}
    h = [f"<table class=hm><tr><th>{html.escape(a)} \\ {html.escape(b)}</th>" + "".join(f"<th>{html.escape(l)}</th>" for l in lb) + "</tr>"]
    for i in la:
        h.append(f"<tr><th>{html.escape(i)}</th>" + "".join(cell(st.get((i, j))) for j in lb) + "</tr>")
    h.append("</table>")
    return "\n".join(h), {f"{i}|{j}": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}
                         for (i, j), s in st.items()}


def lifts(members, pool, factors=("zone_eff", "zone_class", "goal_view", "pose", "pose2", "fix_xy", "fix_yaw", "clutter", "camera", "light",
                                     "phrasing_used", "size", "cam_real", "touching")):
    out = []
    for f in factors:
        cm = Counter(str(x[f]) for x in members)
        cp = Counter(str(x[f]) for x in pool)
        for lvl, k in cm.items():
            share_c, share_p = k / len(members), cp[lvl] / len(pool)
            if k >= 2 and share_p > 0 and share_c / share_p >= 1.5:
                out.append((round(share_c / share_p, 2), f, lvl, k))
    return sorted(out, reverse=True)[:5]


def digest(x):
    keep = [n for n in x["notes"] if not n.startswith(("goals: [", "goal images re-check"))]
    return " | ".join(keep)[:420]


def clusters(xs):
    fails = [x for x in xs if not x["success"]]
    by = defaultdict(list)
    for x in fails:
        by[(x["family"], x["category"])].append(x)
    fam_pool = defaultdict(list)
    for x in xs:
        fam_pool[x["family"]].append(x)
    out = []
    for (f, c), ms in by.items():
        loss = sum(m["loss"] for m in ms)
        ex = sorted(ms, key=lambda m: -m["loss"])
        out.append({"family": f, "category": c, "n": len(ms), "of": len(fam_pool[f]), "points_lost": round(loss, 3),
                    "seeds": [m["seed"] for m in ex],
                    "lifts": [{"lift": l, "factor": fa, "level": lv, "count": k} for l, fa, lv, k in lifts(ms, fam_pool[f])],
                    "examples": [{"task_id": m["task_id"], "idx": m["idx"], "seed": m["seed"], "score": m["score"],
                                  "steps": m["steps"], "zone": m["zone_eff"], "pose": m["pose"], "size": m["size"],
                                  "camera": m["camera"], "fix": m["fixture_real"], "clutter": m["clutter_real"],
                                  "instruction": m["instruction"], "notes": digest(m), "gif": m.get("gif")}
                                 for m in ex[:4]]})
    out.sort(key=lambda c: -c["points_lost"])
    # cross-family view: one row per category
    cats = defaultdict(list)
    for x in fails:
        cats[x["category"]].append(x)
    cross = [{"category": c, "n": len(ms), "points_lost": round(sum(m["loss"] for m in ms), 3),
              "families": dict(Counter(m["family"] for m in ms).most_common()),
              "lifts": [{"lift": l, "factor": fa, "level": lv, "count": k} for l, fa, lv, k in
                        lifts(ms, xs, ("zone_eff", "goal_view", "pose", "fix_xy", "fix_yaw", "clutter", "camera", "light",
                                       "phrasing_used", "cam_real", "touching"))]}
             for c, ms in cats.items()]
    cross.sort(key=lambda c: -c["points_lost"])
    return out, cross


CSS = """
:root{--bg:#fbfbf9;--fg:#1d1d1b;--mut:#66665f;--line:#deded6;--card:#fff;--acc:#2f5d8a}
@media (prefers-color-scheme: dark){:root:not([data-theme=light]){--bg:#17181a;--fg:#e8e8e3;--mut:#a3a39b;--line:#34353a;--card:#1f2023;--acc:#8fb6dd}}
:root[data-theme=dark]{--bg:#17181a;--fg:#e8e8e3;--mut:#a3a39b;--line:#34353a;--card:#1f2023;--acc:#8fb6dd}
body{background:var(--bg);color:var(--fg);font:14px/1.45 -apple-system,system-ui,Segoe UI,sans-serif;margin:0;padding:16px;max-width:1280px;margin:auto}
h1{font-size:22px;margin:8px 0} h2{font-size:17px;margin:28px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}
h3{font-size:14px;margin:16px 0 6px} small,.mut{color:var(--mut)}
table{border-collapse:collapse;margin:6px 0 12px;font-size:12.5px} th,td{border:1px solid var(--line);padding:3px 6px;text-align:center;vertical-align:top}
th{background:var(--card)} td.e{background:transparent}
table.hm td{color:#1d1d1b;min-width:46px}
.grid{display:flex;flex-wrap:wrap;gap:18px} .card{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:10px 12px;margin:8px 0}
.l{text-align:left} code{font-size:12px} .wrap{overflow-x:auto}
.kpi{display:inline-block;margin-right:22px} .kpi b{font-size:20px;display:block}
"""


def factor_table(name, st):
    levels = order_levels(name, list(st))
    h = [f"<table><tr><th class=l>{html.escape(name)}</th><th>n</th><th>success</th><th>90% CI</th><th>mean pts</th>"
         f"<th>Δ vs family</th><th>pts lost</th><th>stops</th></tr>"]
    for l in levels:
        s = st[l]
        h.append(f"<tr><th class=l>{html.escape(l)}</th><td>{s['n']}</td><td style='background:{color(s['rate'])};color:#1d1d1b'>"
                 f"{100 * s['rate']:.0f}%</td><td>{s['ci90'][0]:.2f}-{s['ci90'][1]:.2f}</td><td>{s['mean_score']}</td>"
                 f"<td>{100 * s['delta_vs_family']:+.0f}pp</td><td>{s['loss']:.2f}</td><td>{s['protective_stops']}</td></tr>")
    h.append("</table>")
    return "\n".join(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="router2148")
    ap.add_argument("--design", default=os.path.expanduser("~/Desktop/hackathons/rc-data/domain_sweep/design_v1/design.json"))
    ap.add_argument("--ring-design", default=os.path.expanduser("~/Desktop/hackathons/rc-data/domain_sweep/design_ring_all/design.json"))
    ap.add_argument("--ring-alt", default="router2148_ring_rcv1")
    ap.add_argument("--ring-extra", default="router2148_ring")
    ap.add_argument("--baseline", default="baseline_58fc")
    ap.add_argument("--gifs", default="gifs_router2148")
    ap.add_argument("--findings", default="", help="an HTML fragment (hand-written key findings) shown at the top")
    ap.add_argument("--out", default="reports/domain_sweep")
    a = ap.parse_args()
    design = json.loads(Path(a.design).read_text())
    eps = design["episodes"]
    rows, bad = load(a.run)
    xs = derive(rows, eps)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    gif_rows, _ = load(a.gifs)
    gif_of = {r["seed"]: (RUNS / a.gifs / r["gif"]) for r in gif_rows if r.get("gif")}

    n, k = len(xs), sum(x["success"] for x in xs)
    stops = sum(1 for x in xs if x["protective_stop"])
    cov = {f: table(xs, f) for f in FACTORS}
    inter = {}
    inter_html = []
    for a_, b_ in PAIRS:
        h, st = interaction(xs, a_, b_)
        inter[f"{a_} x {b_}"] = st
        inter_html.append(f"<div><h3>{html.escape(a_)} × {html.escape(b_)}</h3><div class=wrap>{h}</div></div>")
    cl, cross = clusters(xs)
    plaus = [x for x in xs if x["plausible"]]
    if plaus:   # same loss formula, families re-normalised over the judge-plausible subset
        fam_n = Counter(x["family"] for x in plaus)
        saved = [(x, x["loss"]) for x in plaus]
        for x in plaus:
            x["loss"] = x["loss"] * sum(1 for y in xs if y["family"] == x["family"]) / fam_n[x["family"]]
        cl_p, cross_p = clusters(plaus)
        for x, l in saved:
            x["loss"] = l
    else:
        cl_p, cross_p = [], []
    cat_fam = defaultdict(Counter)
    for x in xs:
        cat_fam[x["family"]][x["category"]] += 1
    act = sorted(xs, key=lambda x: -x["act_s"])
    act_out = [x for x in xs if x["act_s"] > 20]

    # ring: ring_act (router default) vs rc_v1 (RC_ROUTER_TABLE=ring=rc_v1), matched seeds
    ring_eps = json.loads(Path(a.ring_design).read_text())["episodes"] if Path(a.ring_design).exists() else []
    ra_rows = [r for r in rows if (r.get("design") or {}).get("family") == "ring"] + load(a.ring_extra)[0]
    ra = {x["seed"]: x for x in derive(ra_rows, ring_eps)}
    rv = {x["seed"]: x for x in derive(load(a.ring_alt)[0], ring_eps)}
    both = sorted(set(ra) & set(rv))
    ring = None
    if both:
        def summ(d):
            ys = [d[s] for s in both]
            return {"n": len(ys), "success": sum(y["success"] for y in ys), "mean_score": round(sum(y["score"] for y in ys) / len(ys), 1),
                    "timeouts": sum(1 for y in ys if (y["steps"] or 0) >= 1200), "stops": sum(1 for y in ys if y["protective_stop"]),
                    "categories": dict(Counter(y["category"] for y in ys))}
        per = {}
        for f in ("zone_eff", "camera", "fix_xy", "fix_yaw", "clutter", "light", "phrasing_used", "size"):
            g = defaultdict(lambda: [0, 0, 0, 0.0, 0.0])
            for s in both:
                lv = str(ra[s][f])
                g[lv][0] += 1
                g[lv][1] += ra[s]["success"]
                g[lv][2] += rv[s]["success"]
                g[lv][3] += ra[s]["score"]
                g[lv][4] += rv[s]["score"]
            per[f] = {lv: {"n": v[0], "ring_act": v[1], "rc_v1": v[2], "ring_act_pts": round(v[3] / v[0], 1),
                           "rc_v1_pts": round(v[4] / v[0], 1)} for lv, v in g.items()}
        ring = {"seeds": len(both), "ring_act": summ(ra), "rc_v1": summ(rv), "by_factor": per,
                "disagree": [{"seed": s, "task_id": ra[s]["task_id"], "zone": ra[s]["zone_eff"], "camera": ra[s]["camera"],
                              "ring_act": ra[s]["score"], "rc_v1": rv[s]["score"], "rc_v1_notes": digest(rv[s])}
                             for s in both if ra[s]["success"] != rv[s]["success"]][:20]}

    # ring on the PR #20 matrix layout (practice ring_24/30 pads) with eval-scale scene overrides + a public-profile control
    rm = None
    rmd = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/domain_sweep/design_ring_matrix/design.json"))
    if rmd.exists():
        rm_eps = json.loads(rmd.read_text())["episodes"]
        A = {r["seed"]: r for r in load("ringmatrix_ring_act")[0]}
        B = {r["seed"]: r for r in load("ringmatrix_rcv1")[0]}
        rm_rows = []
        for e in rm_eps:
            ra_, rb_ = A.get(e["seed"]), B.get(e["seed"])
            rm_rows.append({"seed": e["seed"], "task": e["task_id"], "profile": e.get("profile"), "camera": e["camera"],
                            "fix_xy": e["fix_xy"], "fix_yaw": e["fix_yaw"], "clutter": e["clutter"],
                            "ring_act": None if ra_ is None else (bool(ra_.get("success")), ra_.get("score"), ra_.get("steps")),
                            "rc_v1": None if rb_ is None else (bool(rb_.get("success")), rb_.get("score"), rb_.get("steps"),
                                                                " | ".join(n for n in (rb_.get("notes") or []) if n.startswith("goal"))[:160])})
        def agg(key, prof):
            ys = [r[key] for r in rm_rows if r[key] is not None and (r["profile"] == prof)]
            return {"n": len(ys), "success": sum(1 for y in ys if y[0]), "mean_score": round(sum(y[1] or 0 for y in ys) / max(1, len(ys)), 1)}
        probe = [{"task": r["task"], "seed": r["seed"], "moved": (r.get("design") or {}).get("zone"),
                  "success": bool(r.get("success")), "score": r.get("score"), "steps": r.get("steps")}
                 for r in sorted(load("ringprobe_ring_act")[0], key=lambda r: r["seed"])]
        rm = {"probe_ring_act_one_part_moved": probe, "rows": rm_rows, "eval_scale": {"ring_act": agg("ring_act", "eval"), "rc_v1": agg("rc_v1", "eval")},
              "public_profile": {"ring_act": agg("ring_act", "public"), "rc_v1": agg("rc_v1", "public")}}

    base_rows, _ = load(a.baseline)
    base = {x["seed"]: x for x in derive(base_rows, eps)}
    cur = {x["seed"]: x for x in xs}
    shared = sorted(set(base) & set(cur))
    baseline = None
    if shared:
        fams = defaultdict(lambda: [0, 0, 0, 0.0, 0.0])
        for s in shared:
            f = cur[s]["family"]
            fams[f][0] += 1
            fams[f][1] += cur[s]["success"]
            fams[f][2] += base[s]["success"]
            fams[f][3] += cur[s]["score"]
            fams[f][4] += base[s]["score"]
        baseline = {"n": len(shared), "router2148": sum(cur[s]["success"] for s in shared),
                    "baseline": sum(base[s]["success"] for s in shared),
                    "router2148_pts": round(sum(cur[s]["score"] for s in shared) / len(shared), 1),
                    "baseline_pts": round(sum(base[s]["score"] for s in shared) / len(shared), 1),
                    "by_family": {f: {"n": v[0], "router2148": v[1], "baseline": v[2], "router2148_pts": round(v[3] / v[0], 1),
                                      "baseline_pts": round(v[4] / v[0], 1)} for f, v in fams.items()}}

    calib = {}
    for run, ref, task in (("r2148_calib_fixture", "r2148_fixture16", "bolt_and_nut_to_fixture"),
                           ("r2148_calib_tray", "r2148_tray16", "bolt_to_tray")):
        mine, _ = load(run)
        refp = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval")) / ref / "results.json"
        if not mine or not refp.exists():
            continue
        refrows = {r["seed"]: r for r in json.loads(refp.read_text())["rows"]}
        pairs = [(r["seed"], r.get("score"), refrows[r["seed"]]["score"]) for r in sorted(mine, key=lambda r: r["seed"])
                 if r["seed"] in refrows]
        calib[task] = {"replica_run": run, "reference": ref, "pairs": pairs,
                       "replica_success": sum(1 for r in mine if r.get("success")), "n": len(mine),
                       "reference_success": sum(1 for sd, _, _ in pairs if refrows[sd]["success"]),
                       "identical_scores": sum(1 for _, a_, b_ in pairs if a_ is not None and abs(a_ - b_) < 0.05)}
    summary = {"run": a.run, "episodes": n, "success": k, "success_rate": round(k / max(1, n), 3),
               "mean_score": round(sum(x["score"] for x in xs) / max(1, n), 1), "protective_stops": stops,
               "corrupt_lines": bad, "act_time_over_20s": len(act_out), "act_s_max": round(act[0]["act_s"], 1) if act else 0,
               "loss_definition": "w_f/8*(R_f-score)/n_f, w=1 public family, 1.5 hidden family; R_f = family mean successful score",
               "total_points_lost_all_families": round(sum(x["loss"] for x in xs), 2),
               "coverage": cov, "interactions": inter, "clusters": cl[:25], "categories": cross,
               "clusters_judge_plausible_zones": cl_p[:25], "categories_judge_plausible_zones": cross_p,
               "calibration": calib,
               "category_by_family": {f: dict(c) for f, c in cat_fam.items()},
               "gifs": {str(k_): str(v) for k_, v in gif_of.items()},
               "ring_act_vs_rc_v1": ring, "ring_matrix_layout": rm, "baseline": baseline,
               "act_time_top": [{"task_id": x["task_id"], "seed": x["seed"], "family": x["family"], "act_s": x["act_s"],
                                 "steps": x["steps"]} for x in act[:10]]}
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    plaus_x = [x for x in xs if x["plausible"]]
    short = {"run": a.run, "policy": "natalie/router-2148 @3edd06e, rc-weights-2148, policy.router:RouterPolicy",
             "episodes": n, "success": k, "mean_score": summary["mean_score"], "protective_stops": stops,
             "act_s_max": summary["act_s_max"], "act_time_over_20s": len(act_out),
             "judge_plausible": {"episodes": len(plaus_x), "success": sum(x["success"] for x in plaus_x),
                                 "mean_score": round(sum(x["score"] for x in plaus_x) / max(1, len(plaus_x)), 1)},
             "loss_definition": summary["loss_definition"],
             "factor_success": {f: {l: [v["success"], v["n"], v["delta_vs_family"]] for l, v in cov[f].items()}
                                for f in ("family", "pose", "zone_eff", "goal_view", "fix_xy", "fix_yaw", "clutter", "camera",
                                          "light", "phrasing_used", "room")},
             "top_clusters_all": [{k_: c[k_] for k_ in ("family", "category", "n", "of", "points_lost")} |
                                  {"examples": [(e["task_id"], e["seed"]) for e in c["examples"][:3]]} for c in cl[:10]],
             "top_clusters_judge_plausible": [{k_: c[k_] for k_ in ("family", "category", "n", "of", "points_lost")} |
                                              {"examples": [(e["task_id"], e["seed"]) for e in c["examples"][:3]]} for c in cl_p[:10]],
             "mechanisms_judge_plausible": [{k_: c[k_] for k_ in ("category", "n", "points_lost", "families")} for c in cross_p],
             "ring": {"off_matrix": None if not ring else {"seeds": ring["seeds"], "ring_act": ring["ring_act"], "rc_v1": ring["rc_v1"]},
                      "matrix_layout": None if not rm else {"eval_scale": rm["eval_scale"], "public_profile": rm["public_profile"],
                                                            "probe_ring_act_one_part_moved": rm.get("probe_ring_act_one_part_moved")}},
             "calibration": {t: {k_: c[k_] for k_ in ("replica_success", "reference_success", "identical_scores", "n")} for t, c in calib.items()},
             "gifs": summary["gifs"]}
    (out / "summary_short.json").write_text(json.dumps(short, indent=1, default=str))
    (out / "episodes.json").write_text(json.dumps([{k_: v for k_, v in x.items()} for x in xs], indent=0, default=str))

    # ------------------------------------------------------------------ HTML
    H = [f"<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
         f"<title>Domain Sweep Report</title><style>{CSS}</style></head><body>"]
    H.append(f"<h1>Domain-randomised stress sweep: {html.escape(a.run)}</h1>")
    H.append("<p class=mut>Policy natalie/router-2148 @3edd06e (policy.router:RouterPolicy), weights rc-weights-2148; "
             "organisers' engine, judged safety stop, Modal L40S. Stratified design over 12 task families and 10 scene "
             "factors (tools/domain_sweep_gen.py), scene overrides applied in the engine (tools/domain_sweep_engine.py).</p>")
    H.append(f"<div class=card><span class=kpi><b>{n}</b>episodes</span><span class=kpi><b>{100 * k / max(1, n):.0f}%</b>success ({k})</span>"
             f"<span class=kpi><b>{summary['mean_score']}</b>mean pts</span><span class=kpi><b>{stops}</b>protective stops</span>"
             f"<span class=kpi><b>{summary['act_s_max']} s</b>max act time</span>"
             f"<span class=kpi><b>{summary['total_points_lost_all_families']:.1f}</b>pts lost (sum over families)</span></div>")

    if a.findings and Path(a.findings).exists():
        H.append("<h2>Key findings</h2><div class=card>" + Path(a.findings).read_text() + "</div>")
    H.append("<h2>Ranked failure clusters (family × failure category)</h2><p class=mut>points lost = Σ w_f/8 × (R_f − score)/n_f "
             "(w = 1 public, 1.5 hidden; R_f = family mean successful score). Over-represented factor levels: lift = share in "
             "cluster / share in the family's episodes.</p>")
    H.append("<table><tr><th>#</th><th class=l>family</th><th class=l>category</th><th>n / family</th><th>pts lost</th>"
             "<th class=l>over-represented levels</th><th class=l>examples (task, seed: notes)</th></tr>")
    for i, c in enumerate(cl[:15], 1):
        lv = ", ".join(f"{l['factor']}={l['level']} ×{l['lift']} ({l['count']})" for l in c["lifts"]) or "-"
        exs = []
        for e in c["examples"][:3]:
            g = gif_of.get(e["seed"])
            link = f" <a href='file://{html.escape(str(g))}'>gif</a>" if g else ""
            exs.append(f"<div><code>{e['task_id']} s{e['seed']}</code> {html.escape(str(e['size']))} {e['pose']} {e['zone']} "
                       f"cam {e['camera']} → {e['score']}{link}<br><small>{html.escape(e['instruction'] or '')}</small><br>"
                       f"<small>{html.escape(e['notes'])}</small></div>")
        gl = [f"<a href='file://{html.escape(str(gif_of[sd]))}'>gif s{sd}</a>" for sd in c["seeds"] if sd in gif_of][:3]
        H.append(f"<tr><td>{i}</td><td class=l>{c['family']}</td><td class=l>{html.escape(CAT_TEXT.get(c['category'], c['category']))}</td>"
                 f"<td>{c['n']}/{c['of']}</td><td>{c['points_lost']:.2f}</td><td class=l>{html.escape(lv)}"
                 f"{'<br>' + ' '.join(gl) if gl else ''}</td><td class=l>{''.join(exs)}</td></tr>")
    H.append("</table>")

    H.append("<h3>Failure categories across families</h3><table><tr><th class=l>category</th><th>n</th><th>pts lost</th>"
             "<th class=l>families</th><th class=l>over-represented levels (vs all episodes)</th></tr>")
    for c in cross:
        lv = ", ".join(f"{l['factor']}={l['level']} ×{l['lift']} ({l['count']})" for l in c["lifts"]) or "-"
        H.append(f"<tr><td class=l>{html.escape(CAT_TEXT.get(c['category'], c['category']))}</td><td>{c['n']}</td>"
                 f"<td>{c['points_lost']:.2f}</td><td class=l>{html.escape(', '.join(f'{f} {v}' for f, v in c['families'].items()))}</td>"
                 f"<td class=l>{html.escape(lv)}</td></tr>")
    H.append("</table>")
    cats_used = [c for c in ["success"] + CATS if any(cat_fam[f][c] for f in cat_fam)]
    H.append("<h3>Outcome by family</h3><div class=wrap><table><tr><th class=l>family</th>" + "".join(
        f"<th>{html.escape(c)}</th>" for c in cats_used) + "</tr>")
    for f in order_levels("family", list(cat_fam)):
        H.append(f"<tr><th class=l>{f}</th>" + "".join(f"<td>{cat_fam[f][c] or ''}</td>" for c in cats_used) + "</tr>")
    H.append("</table></div>")

    H.append("<h2>Judge-plausible starts only (primary part on a public/matrix pad, leaning on the fixture, or next to "
             "the fixture face, and no goal part on the far / far-right table the side cameras barely see)</h2><p class=mut>Same formula with each family re-normalised over these episodes: the "
             "ranking to trust if the hidden tasks keep the published spawn pads and only the scene profile is harder.</p>")
    H.append("<table><tr><th>#</th><th class=l>family</th><th class=l>category</th><th>n / family</th><th>pts lost</th>"
             "<th class=l>over-represented levels</th><th class=l>examples</th></tr>")
    for i, c in enumerate(cl_p[:10], 1):
        lv = ", ".join(f"{l['factor']}={l['level']} ×{l['lift']} ({l['count']})" for l in c["lifts"]) or "-"
        exs = " ".join(f"<code>{e['task_id']} s{e['seed']}</code>" for e in c["examples"][:3])
        gl = [f"<a href='file://{html.escape(str(gif_of[sd]))}'>gif s{sd}</a>" for sd in c["seeds"] if sd in gif_of][:3]
        exs += ("<br>" + " ".join(gl)) if gl else ""
        H.append(f"<tr><td>{i}</td><td class=l>{c['family']}</td><td class=l>{html.escape(CAT_TEXT.get(c['category'], c['category']))}</td>"
                 f"<td>{c['n']}/{c['of']}</td><td>{c['points_lost']:.2f}</td><td class=l>{html.escape(lv)}</td><td class=l>{exs}</td></tr>")
    H.append("</table>")
    if calib:
        H.append("<h2>Calibration: the public tasks re-mounted as pack tasks through this pipeline</h2><p class=mut>The "
                 "engine's own bolt_and_nut_to_fixture / bolt_to_tray JSON with a new task id, public profile, no overrides, "
                 "seeds 900-907, against tools/modal_eval.py rows of the same seeds (r2148_*16). Identical scores mean the "
                 "sweep's engine wrapper, pack mounting and worker reproduce the standard evaluation exactly.</p><table><tr>"
                 "<th class=l>task</th><th>replica success</th><th>reference success</th><th>identical scores</th><th class=l>(seed, replica, reference)</th></tr>")
        for t, c in calib.items():
            H.append(f"<tr><td class=l>{t}</td><td>{c['replica_success']}/{c['n']}</td><td>{c['reference_success']}/{len(c['pairs'])}</td>"
                     f"<td>{c['identical_scores']}/{len(c['pairs'])}</td><td class=l><small>{html.escape(str(c['pairs']))}</small></td></tr>")
        H.append("</table>")

    if ring:
        H.append("<h2>Ring off the matrix layout (the sweep's ring starts): ring_act (judged route) vs rc_v1 "
                 "(RC_ROUTER_TABLE=ring=rc_v1), same starts, eval-scale scenes</h2>")
        H.append(f"<div class=card>ring_act {ring['ring_act']['success']}/{ring['seeds']} ({ring['ring_act']['mean_score']} pts, "
                 f"{ring['ring_act']['timeouts']} timeouts) &nbsp; vs &nbsp; rc_v1 {ring['rc_v1']['success']}/{ring['seeds']} "
                 f"({ring['rc_v1']['mean_score']} pts, {ring['rc_v1']['timeouts']} timeouts)<br><small>ring_act categories "
                 f"{html.escape(json.dumps(ring['ring_act']['categories']))}; rc_v1 {html.escape(json.dumps(ring['rc_v1']['categories']))}</small></div>")
        H.append("<div class=grid>")
        for f, st in ring["by_factor"].items():
            H.append(f"<div><h3>{f}</h3><table><tr><th class=l>level</th><th>n</th><th>ring_act</th><th>rc_v1</th></tr>")
            for lv in order_levels(f, list(st)):
                s = st[lv]
                H.append(f"<tr><th class=l>{html.escape(lv)}</th><td>{s['n']}</td>"
                         f"<td style='background:{color(s['ring_act'] / s['n'])};color:#1d1d1b'>{s['ring_act']} <small>{s['ring_act_pts']}</small></td>"
                         f"<td style='background:{color(s['rc_v1'] / s['n'])};color:#1d1d1b'>{s['rc_v1']} <small>{s['rc_v1_pts']}</small></td></tr>")
            H.append("</table></div>")
        H.append("</div>")

    if rm and (rm["eval_scale"]["ring_act"]["n"] or rm["eval_scale"]["rc_v1"]["n"]):
        H.append("<h2>Ring on the PR #20 matrix layout (practice ring_24 / ring_30 pads), eval-scale scenes</h2>"
                 "<p class=mut>The sweep's ring episodes move the washer and the standing bolt off the matrix pads; these "
                 "keep the practice layout and vary only the scene (fixture, camera, light, clutter overrides as in the "
                 "sweep), plus 4 public-profile controls.</p>")
        es, pp = rm["eval_scale"], rm["public_profile"]
        H.append(f"<div class=card>eval-scale: ring_act {es['ring_act']['success']}/{es['ring_act']['n']} ({es['ring_act']['mean_score']} pts) vs "
                 f"rc_v1 {es['rc_v1']['success']}/{es['rc_v1']['n']} ({es['rc_v1']['mean_score']} pts) &nbsp;|&nbsp; public profile: "
                 f"ring_act {pp['ring_act']['success']}/{pp['ring_act']['n']} vs rc_v1 {pp['rc_v1']['success']}/{pp['rc_v1']['n']}</div>")
        if rm.get("probe_ring_act_one_part_moved"):
            H.append("<h3>ring_act layout probe: the matrix ring task with ONE part moved off its pad (public-level scene)</h3>"
                     "<table><tr><th>task</th><th>seed</th><th class=l>moved part → task-JSON xy</th><th>ok</th><th>pts</th><th>steps</th></tr>")
            for r in rm["probe_ring_act_one_part_moved"]:
                H.append(f"<tr><td>{r['task']}</td><td>{r['seed']}</td><td class=l>{html.escape(str(r['moved']))}</td>"
                         f"<td>{r['success']}</td><td>{r['score']}</td><td>{r['steps']}</td></tr>")
            H.append("</table>")
        H.append("<table><tr><th>seed</th><th>task</th><th>profile</th><th>camera</th><th>fixture xy / yaw</th><th>clutter</th>"
                 "<th>ring_act (ok, pts, steps)</th><th>rc_v1 (ok, pts, steps)</th><th class=l>rc_v1 notes</th></tr>")
        for r in rm["rows"]:
            fa = r["ring_act"] or ("-",) * 3
            fb = r["rc_v1"] or ("-",) * 4
            H.append(f"<tr><td>{r['seed']}</td><td>{r['task']}</td><td>{r['profile']}</td><td>{r['camera']}</td><td>{r['fix_xy']} / {r['fix_yaw']}</td>"
                     f"<td>{r['clutter']}</td><td>{fa[0]}, {fa[1]}, {fa[2]}</td><td>{fb[0]}, {fb[1]}, {fb[2]}</td>"
                     f"<td class=l><small>{html.escape(str(fb[3]) if len(fb) > 3 else '')}</small></td></tr>")
        H.append("</table>")

    if baseline:
        H.append(f"<h2>Sanity baseline: previous judged tree (58fc8df = natalie/router 4ccdfc4, rc-weights-final), same {baseline['n']} starts</h2>")
        H.append(f"<div class=card>router-2148 {baseline['router2148']}/{baseline['n']} ({baseline['router2148_pts']} pts) vs "
                 f"baseline {baseline['baseline']}/{baseline['n']} ({baseline['baseline_pts']} pts)</div><table><tr><th class=l>family</th>"
                 "<th>n</th><th>router-2148</th><th>baseline</th></tr>")
        for f in order_levels("family", list(baseline["by_family"])):
            s = baseline["by_family"][f]
            H.append(f"<tr><th class=l>{f}</th><td>{s['n']}</td><td>{s['router2148']} <small>{s['router2148_pts']}</small></td>"
                     f"<td>{s['baseline']} <small>{s['baseline_pts']}</small></td></tr>")
        H.append("</table>")

    H.append("<h2>Coverage map: success per factor level</h2><p class=mut>Δ vs family = observed success minus the success "
             "expected from each episode's family rate (family-adjusted effect of the level). zone_eff: a leaning part always "
             "leans on the fixture's -y face, so its zone is 'lean_face'. cam_real = the larger tripod-camera offset actually "
             "drawn; fix_shrunk = the fixture offset was scaled down to keep the parts clear.</p><div class=grid>")
    for f in FACTORS:
        H.append(f"<div>{factor_table(f, cov[f])}</div>")
    H.append("</div><h2>Interactions</h2><p class=mut>cell = successes / episodes, mean points.</p><div class=grid>")
    H.extend(inter_html)
    H.append("</div>")

    H.append("<h2>Act time</h2>")
    H.append(f"<p>{len(act_out)} episodes over 20 s cumulative policy time (timeout risk). Slowest:</p><table><tr><th>task</th>"
             "<th>seed</th><th>family</th><th>act s</th><th>steps</th><th>wall s</th></tr>")
    for x in act[:10]:
        H.append(f"<tr><td>{x['task_id']}</td><td>{x['seed']}</td><td>{x['family']}</td><td>{x['act_s']}</td><td>{x['steps']}</td><td>{x['wall_s']}</td></tr>")
    H.append("</table>")
    H.append("<h2>Design</h2><div class=card><small>Factors and levels: family (12); size; start pose of the primary part "
             "(bolt lying/standing/leaning, nut lying/on_edge); pose2 (pair / public-fixture nut); zone (8 table zones incl. "
             "edges, corners, next to the fixture, close to the robot base); fixture offset (centre &lt;1 cm, mid 2-4 cm, "
             "edge 4.5-6 cm on an axis = the engine cap) × yaw (small &lt;5°, public 8-15°, wide 20-35° = cap); clutter "
             "0-4 forced, touching on/off; tripod-camera jitter public 1.5 cm/1.5°, mid 3 cm/2.25°, cap 5 cm/3°; light public "
             "or wide (intensity 0.6-1.4, elevation 40-85°, 3500-7500 K, ambient 0.7-1.3, azimuth ±70°); phrasing canonical "
             "or a paraphrase from keanu/perception 42fc623 parser_check cases (sizes substituted). Episode seeds 20000+idx, "
             "eval profile at the engine caps + per-seed overrides. Rerun one: <code>modal run tools/domain_sweep.py --design "
             "…/design_v1/design.json --name x --only IDX [--record 12]</code>.</small></div>")
    H.append("</body></html>")
    (out / "index.html").write_text("\n".join(H))
    print(json.dumps({k_: summary[k_] for k_ in ("episodes", "success", "success_rate", "mean_score", "protective_stops",
                                                 "corrupt_lines", "act_time_over_20s", "total_points_lost_all_families")}))
    for c in cl[:8]:
        print(f"{c['points_lost']:.2f}  {c['family']:12s} {c['category']:20s} {c['n']}/{c['of']}  "
              + ", ".join(f"{l['factor']}={l['level']}x{l['lift']}" for l in c["lifts"][:3]))
    print("->", out / "index.html")


if __name__ == "__main__":
    main()
