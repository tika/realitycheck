"""Report for tools/fixprec_modal.py rows: per episode score/steps/Q and, per goal, the split of the final position
error into seat perception, in-hand belief, servo residual and release motion (all mm, world xy).

  python3 tools/fixprec_report.py <run_dir>[,<run_dir2>] [--detail]

  pre-release error  true part - true seat (last step the policy still held the part over the seat)
                   = servo (believed part - believed seat) + seat (believed seat - true seat)
                     - hand (believed part - true part)
  release            final true part - pre-release true part
For a bolt the 'part' point is the body origin while held and the engine's measure (farther of tip and bearing
face off the hole axis) at the end.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

CLS2ENG = {"bolt_m16x50": "small_bolt", "nut_m30": "nut", "bolt_m24x70": "large_bolt"}
SEAT_OF = {"small_bolt": "bore_m16", "nut": "hex_m30"}


def load(d: str) -> list[dict]:
    rows = []
    for ln in (Path(d) / "rows.jsonl").read_text().splitlines():
        try:
            rows.append(json.loads(ln))
        except ValueError:
            pass
    return rows


def v2(a, b):
    return [a[0] - b[0], a[1] - b[1]]


def n2(v):
    return math.hypot(v[0], v[1])


def split(row: dict) -> dict:
    out = {}
    scene = row.get("scene") or {}
    tseats = row.get("true_seats") or {}
    truth = row.get("truth") or {}
    bel = row.get("beliefs") or []
    final = (row.get("truth_final") or {}).get("g") or []
    for g in final:
        part, seat = g["p"], g["s"]
        rec = {"q": g.get("q"), "met": g.get("met")}
        for m in g.get("m") or []:
            if m[0].endswith("position"):
                rec["final_err"], rec["tol"] = m[1], m[2]
            if m[0].endswith("height"):
                rec["height_err"] = m[1]
            if m[0].endswith("tilt"):
                rec["tilt_deg"] = m[1]
            if m[0].endswith("alignment"):
                rec["yaw_err_deg"] = m[1]
        bs = (scene.get("seats") or {}).get(seat)
        ts = tseats.get(seat)
        if bs and ts:
            rec["seat"] = v2(bs, ts)
        # survey part estimate vs truth at the scene step
        ts_t = str(scene.get("t"))
        if ts_t in truth:
            tp = next((x for x in truth[ts_t] if x["p"] == part), None)
            for k, p in (scene.get("parts") or {}).items():
                if CLS2ENG.get(p["cls"]) == part and tp:
                    rec["survey_part"] = v2(p["xyz"], tp["xyz"])
        # last held step of this part
        held = [b for b in bel if CLS2ENG.get(b.get("held_cls", "")) == part and str(b["t"]) in truth]
        if held:
            b = held[-1]
            tp = next(x for x in truth[str(b["t"])] if x["p"] == part)
            rec["hand"] = v2(b["held_xyz"], tp["xyz"])
            if bs:
                rec["servo"] = v2(b["held_xyz"], bs)
            if ts:
                rec["pre"] = v2(tp["xyz"], ts)
            rec["held_local"] = b.get("held_local")
            rec["release_t"] = b["t"]
            fp = next((x for x in final if x["p"] == part), None)
            if fp:
                rec["release"] = v2(fp["xyz"], tp["xyz"])
                if ts:
                    rec["final_xy"] = v2(fp["xyz"], ts)
            # first held step (latch)
            b0 = held[0]
            tp0 = next(x for x in truth[str(b0["t"])] if x["p"] == part)
            rec["hand_at_latch"] = v2(b0["held_xyz"], tp0["xyz"])
        out[part] = rec
    return out


def fmt(v):
    return "  -  " if v is None else f"{n2(v):4.1f}({v[0]:+.1f},{v[1]:+.1f})"


def main():
    dirs = sys.argv[1].split(",")
    detail = "--detail" in sys.argv
    rows = [r for d in dirs for r in load(d)]
    rows.sort(key=lambda r: (r.get("profile", ""), r.get("seed", 0)))
    print(f"{'key':40s} ok  score  steps   Q    limit                 stop  maxF   act_max")
    agg: dict = {}
    for r in rows:
        if "error" in r:
            print(r["key"], "ERROR", r["error"][:200])
            continue
        pk = r.get("profile", "public")
        a = agg.setdefault(pk, {"n": 0, "ok": 0, "score": 0.0, "steps": [], "q": [], "stops": 0, "f150": 0})
        a["n"] += 1
        a["ok"] += r["success"]
        a["score"] += r["score"]
        if r["success"]:
            a["steps"].append(r["steps"])
            a["q"].append(r.get("quality") or 0.0)
        a["stops"] += bool(r.get("protective_stop"))
        f = (r.get("safety_peaks") or {}).get("tcp_force_n", 0)
        a["f150"] += f > 150
        print(f"{r['key']:40s} {int(r['success'])}  {r['score']:6.2f} {r['steps']:5d}  {r.get('quality') or 0:.2f} "
              f"{str(r.get('quality_limit'))[:22]:22s} {int(bool(r.get('protective_stop')))}  {f:6.1f} {r.get('act_max_s', 0):.2f}")
        if detail:
            for part, rec in split(r).items():
                print(f"    {part:10s} q={rec.get('q')} final={rec.get('final_err')}/{rec.get('tol')} "
                      f"seat={fmt(rec.get('seat'))} survey={fmt(rec.get('survey_part'))} latch={fmt(rec.get('hand_at_latch'))} "
                      f"hand={fmt(rec.get('hand'))} servo={fmt(rec.get('servo'))} pre={fmt(rec.get('pre'))} "
                      f"rel={fmt(rec.get('release'))} fin={fmt(rec.get('final_xy'))} h={rec.get('height_err')} "
                      f"tilt={rec.get('tilt_deg')} yaw={rec.get('yaw_err_deg')}")
    print()
    for pk, a in agg.items():
        st = sum(a["steps"]) / max(1, len(a["steps"]))
        q = sum(a["q"]) / max(1, len(a["q"]))
        print(f"{pk:8s} {a['ok']}/{a['n']} mean score {a['score'] / max(1, a['n']):.2f}  mean steps(ok) {st:.0f}  "
              f"mean Q(ok) {q:.3f}  stops {a['stops']}  >150N {a['f150']}")


if __name__ == "__main__":
    main()
