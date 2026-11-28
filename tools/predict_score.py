"""Predict the JUDGED total of a submission from local Modal evaluation rows.

Judged total = (tray + fixture + 1.5 * (h1 + h2 + h3 + h4)) / 8, each task the mean of 4 repetitions,
every rep scored by the engine (completed: 70 + Q * (5 + B); not completed: partial credit; decoy: 0).
The judge plays the SAME 4 starts per task on every submission; we cannot replay them (below), so the
prediction is a bootstrap: per judged task, draw 4 reps from the local rows for that task (a hidden task:
one practice task of the family mapped to it, then 4 of its reps), each rep from the eval-profile rows
with probability --wide, else the public ones; average; combine with the judged weights.

Usage (repo root; folders are names under ~/Desktop/hackathons/rc-data/modal_eval or paths):
  python3 tools/predict_score.py ROWS_DIR [ROWS_DIR ...] [--map h1=stack,h2=stand,h3=ring|bore,h4=pair]
  python3 tools/predict_score.py --calibrate      # mapping fit, --wide fit, #117 and #129 predicted vs judged
  python3 tools/predict_score.py --suite NAME     # print the standard suite's modal commands
  python3 tools/predict_score.py --run NAME [--entry module:Class]   # run the suite from the candidate's
                                                  # checkout (env passes through), then predict

Rows from every folder are pooled by task and profile (each folder's summary names its profile). Practice
tasks map to families by prefix (stand_, ring_, stack_, pair_, bore_, pocket_, tray_); within a family
each practice task has equal weight. A judged task with no rows is reported missing and left out.
--judged-starts FILE (JSON {"bolt_to_tray": [s, s, s, s], ...}) prints the exact score on those seeds.

CALIBRATION (2026-11-28, see --calibrate; judged #117 = 1268acd + rc-weights-v2, #129 = 727a7cf +
rc-weights-tika, RC_SIZE_CHECK=1 RC_CLASSICAL_VETO=0):
* The judged starts are NOT reproducible. RULES.md: the 4 judged starts "are not your practice starts";
  judging uses the organiser-private eval profile (variation.py: <task-packs>/profiles/eval.json), and every
  draw scales with the profile's ranges, so even the right seed gives another scene without that file.
  #129's config on seeds 0-59 (judgedfind_tray/_fixture) has no row matching #129's (steps, score): tray
  successes cluster at ~163 steps / 103.8 and ~321 / 94.0 on many seeds (the policy's timing is quantised by
  start type), so (steps, score) is not a fingerprint anyway; fixture partials are 2.0 / 7.5 / 9.5 on every
  seed and nothing gives #129's clamped 1.23.
* Hidden mapping: h2 = stand (1268acd scores 0 on bore, 16 on stand; #117's h2 = one ~94 completion);
  h3 = ring or bore (both ~0 under 1268acd and ~22-31 under 727a7cf; judged 0.23 -> 22.78);
  h1, h4 = stack and pair (judged values are exact partial-credit sums of a 2-placement task: h4 1.88 =
  7.5/4, one part of two placed once, in both runs; h1 #129 2.10 = 4 x ~2.1, the stack 'washer centred,
  bolt declined' partial; #117 3.45 = 7.5 + 3 x 2.1). h1/h4 order does not change the total.
* Profile: our eval profile (wide_profile, the engine's caps) is much harsher than the judge (hidden
  stand-ins under #129: 92 public, 29 eval, judged 74), so the judge is modelled as a mix: each rep is an
  eval-profile rep with probability WIDE, fitted on the two totals -> 0.30 (rmse 5.0 at 0, 4.2 at 0.30).
  Standard suite (--suite), wide 0.30: #117 predicted 15.42, 80% [9.69, 21.90], 95% [6.99, 26.01], judged
  20.62; #129 predicted 26.78, 80% [18.08, 35.88], 95% [14.06, 40.69], judged 23.96 (public profile only:
  17.38 and 30.27). Both judged totals fall inside the 80% intervals; the residuals have opposite signs
  (#117's judged tray starts were easy: 98.75 vs 76-81 locally; #129's judged fixture 5.07 vs 27), which
  is 4-rep sampling noise no global correction removes. Expect about +-4 on the total from that alone.
* Not modelled by default: policy_timeout losses (judged: 5 of 64 hidden reps across #84 #102 #117 #129;
  local runs never time out): --timeout-rate 0.08 applies them.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import random
import shlex
import statistics as st
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

RESULTS = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval"))
FAMILIES = ("stand", "ring", "stack", "pair", "bore", "pocket", "tray")
# Best fit to judged #117 and #129 (see --calibrate): h2 = stand and h3 = ring are clear; h1 and h4 both
# score ~2 in both runs, which pair and pocket reproduce (stack does not: it completes 1 in 4 under #129).
DEFAULT_MAP = {"h1": "stack", "h2": "stand", "h3": "ring|bore", "h4": "pair"}
TIMEOUT_RATE = 0.0
WIDE = 0.30  # share of judged reps drawn from eval-profile (wide_profile) rows; fitted by --calibrate
HIDDEN_TASKS = ("stand_16,stand_24,stand_30,stack_24,stack_30,ring_24,ring_30,pocket_24,pocket_30,"
                "bore_16,bore_24,pair_16_30_any,pair_16_24_bn")
HIDDEN_EVAL_TASKS = "stand_24,stand_30,ring_24,ring_30,stack_24,stack_30,pair_16_30_any,bore_24"

# Judged rows we know (per-rep public rows; hidden only as task means). Configs as run locally.
JUDGED = {
    "117": {
        "code": "1268acd", "weights": "~/Desktop/hackathons/rc-weights-v2", "env": {},
        "tray": [103.54, 103.54, 94.07, 93.85], "fixture": [75.60, 7.50, 7.50, 0.00],
        "hidden": {"h1": 3.45, "h2": 23.46, "h3": 0.23, "h4": 1.88}, "total": 20.62,
    },
    "129": {
        "code": "727a7cf", "weights": "~/Desktop/hackathons/rc-weights-tika",
        "env": {"RC_SIZE_CHECK": "1", "RC_CLASSICAL_VETO": "0", "RC_WRIST_CLASSICAL": "0"},
        "tray": [103.71, 103.37, 3.53, 94.02], "fixture": [7.50, 2.03, 1.23, 9.52],
        "hidden": {"h1": 2.10, "h2": 46.86, "h3": 22.78, "h4": 1.88}, "total": 23.96,
    },
}


def judged_total(tray: float, fixture: float, hidden: dict) -> float:
    return (tray + fixture + 1.5 * sum(hidden.values())) / 8


def load_rows(names: list[str]) -> list[dict]:
    """Rows of every folder, each tagged with its folder's profile (public or eval)."""
    rows = []
    for n in names:
        p = Path(n)
        if not p.exists():
            p = RESULTS / n
        if p.is_dir():
            p = p / "results.json"
        if not p.is_file():
            print(f"  (missing: {n})", file=sys.stderr)
            continue
        doc = json.loads(p.read_text())
        prof = doc.get("summary", {}).get("profile", "public")
        rows += [{**r, "profile": prof} for r in doc["rows"]]
    return rows


def family(task: str) -> str | None:
    for f in FAMILIES:
        if task.startswith(f + "_"):
            return f
    return None


def pools(rows: list[dict], mapping: dict) -> dict[str, dict[str, list[float]]]:
    """judged task -> {practice task -> [scores]}; eval-profile rows are kept under '<task>@eval'."""
    by_task = defaultdict(list)
    for r in rows:
        by_task[r["task"] + ("@eval" if r.get("profile") == "eval" else "")].append(float(r["score"]))
    out = {"tray": {}, "fixture": {}}
    for t, v in by_task.items():
        base = t.split("@")[0]
        if base == "bolt_to_tray":
            out["tray"][t] = v
        elif base == "bolt_and_nut_to_fixture":
            out["fixture"][t] = v
    for h, fams in mapping.items():  # "ring|bore": either family, equally likely
        out[h] = {t: v for t, v in by_task.items() if family(t) in fams.split("|")}
    return out


def _pick(pool: dict[str, list[float]], base: str, wide: float, rng: random.Random | None = None):
    """The rows a rep is drawn from: the eval-profile rows with probability `wide`, else the public ones."""
    pub, ev = pool.get(base), pool.get(base + "@eval")
    if pub is None or ev is None:
        return pub or ev
    if rng is None:
        return None
    return ev if rng.random() < wide else pub


def task_mean(pool: dict[str, list[float]], base: str, wide: float) -> float:
    pub, ev = pool.get(base), pool.get(base + "@eval")
    if pub is None or ev is None:
        return st.mean(pub or ev)
    return (1 - wide) * st.mean(pub) + wide * st.mean(ev)


def _bases(pool: dict[str, list[float]]) -> dict[str, list[str]]:
    by_fam = defaultdict(set)
    for t in pool:
        by_fam[family(t)].add(t.split("@")[0])
    return {f: sorted(v) for f, v in by_fam.items()}


def pool_mean(pool: dict[str, list[float]], wide: float = 0.0) -> float:
    """Mean over families, each the mean over its practice tasks (each task the mean of its rows)."""
    return st.mean(st.mean(task_mean(pool, b, wide) for b in bs) for bs in _bases(pool).values())


def draw(pool: dict[str, list[float]], rng: random.Random, k: int = 4, timeout: float = 0.0,
         wide: float = 0.0) -> float:
    """One judged task's 4-rep mean: a judged hidden task is ONE task, so one practice task of the family is
    drawn, then 4 of its reps (each from the eval-profile rows with probability `wide`); each rep is lost
    (0, a policy_timeout) with probability `timeout`."""
    bases = _bases(pool)
    base = rng.choice(bases[rng.choice(sorted(bases, key=str))])
    tot = 0.0
    for _ in range(k):
        v = _pick(pool, base, wide, rng)
        tot += 0.0 if timeout and rng.random() < timeout else rng.choice(v)
    return tot / k


def predict(rows: list[dict], mapping: dict, n_boot: int = 20000, seed: int = 0, quiet: bool = False,
            timeout: float = 0.0, wide: float = 0.0) -> dict:
    P = pools(rows, mapping)
    present = [t for t in ("tray", "fixture", "h1", "h2", "h3", "h4") if P.get(t)]
    weight = {"tray": 1.0, "fixture": 1.0, "h1": 1.5, "h2": 1.5, "h3": 1.5, "h4": 1.5}
    rng = random.Random(seed)
    totals, per = [], defaultdict(list)
    for _ in range(n_boot):
        s = 0.0
        for t in present:
            m = draw(P[t], rng, timeout=timeout if t.startswith("h") else 0.0, wide=wide)
            per[t].append(m)
            s += weight[t] * m
        totals.append(s / 8)
    totals.sort()

    def q(xs, p):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(p * len(xs)))]

    keep = {t: (1 - timeout) if t.startswith("h") else 1.0 for t in present}
    res = {"expected": sum(weight[t] * keep[t] * pool_mean(P[t], wide) for t in present) / 8,
           "p10": q(totals, 0.10), "p90": q(totals, 0.90), "p025": q(totals, 0.025), "p975": q(totals, 0.975),
           "tasks": {}}
    for t in present:
        res["tasks"][t] = {"mean": keep[t] * pool_mean(P[t], wide), "n": sum(len(v) for v in P[t].values()),
                           "p10": q(per[t], 0.10), "p90": q(per[t], 0.90),
                           "p025": q(per[t], 0.025), "p975": q(per[t], 0.975),
                           "source": ",".join(sorted(P[t]))}
    res["missing"] = [t for t in ("tray", "fixture", "h1", "h2", "h3", "h4") if t not in present]
    if not quiet:
        print(f"{'task':8s} {'mean':>7s} {'80% (4 reps)':>16s} {'95% (4 reps)':>16s}  n   from")
        for t in present:
            d = res["tasks"][t]
            label = t if t in ("tray", "fixture") else f"{t}={mapping[t]}"
            print(f"{label:12s} {d['mean']:7.2f} [{d['p10']:6.2f},{d['p90']:6.2f}] [{d['p025']:6.2f},{d['p975']:6.2f}] "
                  f"{d['n']:3d}  {d['source'][:60]}")
        if res["missing"]:
            print("missing (left out of the total):", ", ".join(res["missing"]))
        print(f"JUDGED TOTAL expected {res['expected']:.2f}   80% [{res['p10']:.2f}, {res['p90']:.2f}]   "
              f"95% [{res['p025']:.2f}, {res['p975']:.2f}]")
    return res


def exact_on_starts(rows: list[dict], starts: dict) -> None:
    idx = {(r["task"], int(r["seed"])): float(r["score"]) for r in rows}
    out = {}
    for task, seeds in starts.items():
        if task == "profile":
            continue
        got = [idx.get((task, int(s))) for s in seeds]
        if None in got:
            print(f"  {task}: rows missing for seeds {[s for s, g in zip(seeds, got) if g is None]}")
            continue
        out[task] = st.mean(got)
        print(f"  {task}: {got} -> {out[task]:.2f}")
    if {"bolt_to_tray", "bolt_and_nut_to_fixture"} <= set(out):
        print(f"  public part of the total on the judged starts: {(out['bolt_to_tray'] + out['bolt_and_nut_to_fixture']) / 8:.2f}")


def lik(pool: dict[str, list[float]], observed: float, rng: random.Random, n: int = 4000, wide: float = 0.0) -> float:
    """P(a judged 4-rep mean lands within tol of `observed` | this family's local rows), floored."""
    tol = 0.5 + 0.1 * observed
    hits = sum(abs(draw(pool, rng, wide=wide) - observed) <= tol for _ in range(n))
    return max(hits / n, 1e-3)


def fit_mapping(local: dict[str, list[dict]], wide: float = 0.0) -> list[tuple[float, float, dict]]:
    """Every assignment of distinct families to h1..h4, scored against both judged runs' hidden means:
    log-likelihood of the judged 4-rep means under the local rows (bootstrap), and the RMSE of the means."""
    import math
    fams = [f for f in FAMILIES if f != "tray"]
    rng = random.Random(1)
    cache: dict[tuple[str, str, str], float] = {}
    scored = []
    for combo in itertools.permutations(fams, 4):
        mapping = dict(zip(("h1", "h2", "h3", "h4"), combo))
        ll, se, ok = 0.0, 0.0, True
        for run, rows in local.items():
            P = pools(rows, mapping)
            for h, fam in mapping.items():
                if not P[h]:
                    ok = False
                    break
                key = (run, h, fam)
                if key not in cache:
                    cache[key] = math.log(lik(P[h], JUDGED[run]["hidden"][h], rng, wide=wide))
                ll += cache[key]
                se += (pool_mean(P[h], wide) - JUDGED[run]["hidden"][h]) ** 2
            if not ok:
                break
        if ok:
            scored.append((ll, (se / (4 * len(local))) ** 0.5, mapping))
    scored.sort(key=lambda x: -x[0])
    return scored


# Local result folders per judged run and suite (all on Modal L40S, judged code + weights + env above).
SUITES = {
    "public": {  # public profile; tray/fixture seeds 900-939 (+ 0-59 for #129), hidden 13 stand-ins x seeds 0-7
        "117": ["head1268_tray_40", "head1268_fixture_40", "pred117_hidden"],
        "129": ["noveto_tika_tray_40", "noveto_tika_fixture_40", "judgedfind_tray", "judgedfind_fixture",
                "hidden_noveto_tika", "pred129_hidden_s4"],
    },
    "eval": {  # wide_profile eval (judging-limit ranges); tray/fixture seeds 900-939, hidden 8 stand-ins x 0-3
        "117": ["pred117_public_eval", "pred117_hidden_eval"],
        "129": ["pred129_public_eval", "pred129_hidden_eval"],
    },
}


def calibrate(mapping: dict, timeout: float) -> float:
    """Fit the eval-profile share `wide` of judged reps on #117 and #129; print the fit and both runs."""
    local = {run: load_rows(SUITES["public"][run] + SUITES["eval"][run]) for run in JUDGED}
    for w in (0.0, 1.0):
        print(f"== hidden mapping with wide={w:.0f} (log-likelihood of both judged runs' hidden means; RMSE of means)")
        for ll, rmse, m in fit_mapping(local, w)[:5]:
            print(f"  loglik {ll:7.2f}  rmse {rmse:6.2f}  {m}")
    print("== per-family local means, public / eval profile, vs judged")
    for run, rows in local.items():
        line = []
        for f in FAMILIES[:-1]:
            P = pools(rows, {"x": f})["x"]
            if P:
                line.append(f"{f} {pool_mean(P, 0.0):5.1f}/{pool_mean(P, 1.0):4.1f}")
        print(f"  #{run}: " + "  ".join(line) + "   judged " +
              "  ".join(f"{h} {v:.2f}" for h, v in JUDGED[run]["hidden"].items()))
    print("== share of judged reps played as eval-profile (wide) reps, fitted on the two judged totals")
    best, best_err = 0.0, float("inf")
    for i in range(21):
        w = i / 20
        exp = {run: predict(rows, mapping, n_boot=1, quiet=True, timeout=timeout, wide=w)["expected"]
               for run, rows in local.items()}
        err = sum((exp[r] - JUDGED[r]["total"]) ** 2 for r in exp)
        if i % 4 == 0 or err < best_err:
            print(f"  wide {w:.2f}: " + "  ".join(f"#{r} {exp[r]:6.2f} (judged {JUDGED[r]['total']:.2f})" for r in exp)
                  + f"   rmse {(err / len(exp)) ** 0.5:5.2f}")
        if err < best_err:
            best, best_err = w, err
    print(f"  -> wide = {best:.2f}")
    for run, rows in local.items():
        j = JUDGED[run]
        print(f"== #{run} (code {j['code']}, weights {j['weights']}, env {j['env']}): JUDGED TOTAL {j['total']:.2f}")
        print(f"   judged tray {st.mean(j['tray']):.2f}  fixture {st.mean(j['fixture']):.2f}  "
              + "  ".join(f"{h} {v:.2f}" for h, v in j["hidden"].items()))
        predict(rows, mapping, timeout=timeout, wide=best)
    return best


def suite_commands(name: str, entry: str) -> list[str]:
    """The standard suite (about 15 L40S-minutes plus container start-up): both public tasks x 40 seeds under
    each profile, the 13 hidden stand-ins x 8 seeds public, 8 of them x 4 seeds under the eval profile."""
    m = "~/Desktop/hackathons/rc-venv/bin/modal run tools/{} "
    e = f"--entry {entry} " if entry else ""
    pub = "--task bolt_to_tray,bolt_and_nut_to_fixture --seeds 900:940 --per-container 8 "
    return [m.format("modal_eval.py") + e + pub + f"--name {name}_public",
            m.format("modal_eval.py") + e + pub + f"--profile eval --name {name}_public_eval",
            m.format("modal_eval.py") + e + f"--task {HIDDEN_TASKS} --seeds 0:8 --per-container 8 --name {name}_hidden",
            m.format("modal_eval_judged.py") + e + f"--task {HIDDEN_EVAL_TASKS} --seeds 0:4 --profile eval "
            f"--per-container 4 --name {name}_hidden_eval"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folders", nargs="*")
    ap.add_argument("--map", default="", help="h1=pair,h2=stand,h3=ring,h4=pocket (default: the calibrated fit)")
    ap.add_argument("--boot", type=int, default=20000)
    ap.add_argument("--timeout-rate", type=float, default=TIMEOUT_RATE,
                    help="chance a hidden rep is lost to policy_timeout (judged: 5 of 64 hidden reps, #84 #102 #117 #129)")
    ap.add_argument("--wide", type=float, default=WIDE,
                    help="share of judged reps drawn from eval-profile rows (needs eval folders; else public only)")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--judged-starts", default="")
    ap.add_argument("--suite", default="", help="print the standard suite's commands for this run name")
    ap.add_argument("--run", default="", help="run the standard suite under this name, then predict")
    ap.add_argument("--entry", default="", help="policy entry for --suite/--run (default: modal_eval's)")
    a = ap.parse_args()
    mapping = dict(DEFAULT_MAP)
    if a.map:
        mapping.update(dict(kv.split("=") for kv in a.map.split(",")))
    if a.calibrate:
        calibrate(mapping, a.timeout_rate)
        return
    if a.suite or a.run:
        cmds = suite_commands(a.suite or a.run, a.entry)
        if a.suite:
            print("From the candidate's checkout (copy tools/modal_eval_judged.py into it if missing), with")
            print("RC_EVAL_GPU=L40S, RC_WEIGHTS_DIR and the policy's env set:")
            print("\n".join(cmds))
            return
        env = {**os.environ, "RC_EVAL_GPU": os.environ.get("RC_EVAL_GPU", "L40S")}
        procs = [subprocess.Popen(os.path.expanduser(c), shell=True, env=env) for c in cmds]
        if any(p.wait() for p in procs):
            print("a suite run failed; predicting from what exists", file=sys.stderr)
        a.folders = [f"{a.run}_public", f"{a.run}_public_eval", f"{a.run}_hidden", f"{a.run}_hidden_eval"]
    if not a.folders:
        ap.error("give result folders, or --calibrate / --suite / --run")
    rows = load_rows(a.folders)
    predict(rows, mapping, a.boot, timeout=a.timeout_rate, wide=a.wide)
    if a.judged_starts:
        exact_on_starts(rows, json.loads(Path(a.judged_starts).read_text()))


if __name__ == "__main__":
    main()
