"""Calibrate the pool against judged results, and predict judged scores for a new run.

    python3 calib.py fit  [--runs 148=runs/cal1-148,159=...]   -> calibration.json + the calibration table
    python3 calib.py predict runs/cal1-<name> [more run folders of the same tree, pooled]

Model, per family: the prediction is a weighted mean of the pool's slice means,
    pred = sum over cells c of w(c) * mean(c),  w(c) = wL[layout] * wW[wording] * wP[profile]
(tray and fixture: profile only). Weights are on a 0.25 grid. Selection is lexicographic: fewest discordant
tree pairs against the judged order (judged ties ignored), then the smallest mean absolute error. An optional
per-family offset (mean residual) is kept only if it lowers the leave-one-tree-out error.
Built only from our own runs and the public judged totals (RULES.md:66-67).
"""
from __future__ import annotations

import itertools
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FAMILIES = ("tray", "fixture", "stack", "stand", "ring", "pair")
HIDDEN = ("stack", "stand", "ring", "pair")
JUDGED_KEY = {"tray": ("public", "bolt_to_tray"), "fixture": ("public", "bolt_and_nut_to_fixture"),
              "stack": ("hidden", "1"), "stand": ("hidden", "2"), "ring": ("hidden", "3"), "pair": ("hidden", "4")}
LEVELS = {"layout": ("pad", "off"), "wording": ("canon", "para", "blind", "neg"),
          "profile": ("pub", "eval", "wide", "harsh")}
LEVELS_USED = {k: len(v) for k, v in LEVELS.items()}  # set by fit() to the levels present in every tree
DEFAULT_RUNS = {t: [f"runs/cal1-{t}", f"runs/ch-{t}"] for t in ("148", "159", "174", "187", "200", "216")}
GRID = 4  # quarters
NEFF_MIN = 1  # a family's prediction must rest on at least this many starts' worth of rows
OUTFILE = "calibration.json"
MODE = "per-family"  # or "shared": one weight set for the four hidden families, one for tray + fixture


def simplex(k: int) -> list[tuple[float, ...]]:
    return [tuple(c / GRID for c in combo) for combo in itertools.product(range(GRID + 1), repeat=k)
            if sum(combo) == GRID]


def load_rows(folders: list[Path]) -> list[dict]:
    last = {}
    for folder in folders:
        path = folder / "results.jsonl"
        if not path.is_file():
            continue
        for line in path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                last[(r["task"], r["seed"], r.get("slice_profile"))] = r
    return [r for r in last.values() if "score" in r]


def cell_of(r: dict) -> tuple:
    if r["family"] in ("tray", "fixture"):
        return (r["slice_profile"],)
    return (r["layout"], r["wording"], r["slice_profile"])


def cell_means(rows: list[dict]) -> dict[str, dict[tuple, list[float]]]:
    out: dict[str, dict[tuple, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r.get("layout") != "core6":
            out[r["family"]][cell_of(r)].append(float(r["score"]))
    return out


def core6_means(rows: list[dict]) -> dict[str, float]:
    """Family means of Tika's Core-6 rows (runs/c6-*), both profiles pooled."""
    by = defaultdict(list)
    for r in rows:
        if r.get("layout") == "core6":
            by[r["family"]].append(float(r["score"]))
    return {f: sum(v) / len(v) for f, v in by.items() if v}


def weight_sets(family: str) -> list[dict]:
    prof = simplex(LEVELS_USED["profile"])
    if family in ("tray", "fixture"):
        return [{"profile": p} for p in prof]
    return [{"layout": l, "wording": w, "profile": p} for l in simplex(2) for w in simplex(LEVELS_USED["wording"])
            for p in prof]


def _w(ws: dict, factor: str, level: str) -> float:
    i = LEVELS[factor].index(level)
    return ws[factor][i] if i < len(ws[factor]) else 0.0   # a calibration without that level gives it no weight


def predict_family(family: str, cells: dict[tuple, list[float]], ws: dict) -> float | None:
    total, mass = 0.0, 0.0
    for cell, scores in cells.items():
        if family in ("tray", "fixture"):
            w = _w(ws, "profile", cell[0])
        else:
            w = _w(ws, "layout", cell[0]) * _w(ws, "wording", cell[1]) * _w(ws, "profile", cell[2])
        if w > 0 and scores:
            total += w * sum(scores) / len(scores)
            mass += w
    return total / mass if mass > 0 else None


def n_eff(family: str, cells: dict, ws: dict) -> float:
    """Effective number of starts behind a weighted prediction (Kish): small = a few starts carry it."""
    num = den = 0.0
    for cell, scores in cells.items():
        if family in ("tray", "fixture"):
            w = _w(ws, "profile", cell[0])
        else:
            w = _w(ws, "layout", cell[0]) * _w(ws, "wording", cell[1]) * _w(ws, "profile", cell[2])
        n = len(scores)
        if w > 0 and n:
            per = w / n       # each start of the cell carries w / n
            num += per * n
            den += per * per * n
    return num * num / den if den else 0.0


def discordant(pred: list[float], truth: list[float]) -> int:
    bad = 0
    for i, j in itertools.combinations(range(len(pred)), 2):
        if abs(truth[i] - truth[j]) < 1.0:
            continue
        if (pred[i] - pred[j]) * (truth[i] - truth[j]) <= 0:
            bad += 1
    return bad


def fit_family(family, trees: list[str], means: dict, judged: dict) -> tuple[dict, list[float]]:
    """family: one family name, or a tuple of families that share one weight set (shared mode).
    Returns the weights and, for a single family, its per-tree predictions (a dict per family if shared)."""
    group = (family,) if isinstance(family, str) else tuple(family)
    best, best_key, best_pred = None, None, None
    for ws in weight_sets(group[0]):
        if any(n_eff(f, means[t][f], ws) < NEFF_MIN for f in group for t in trees[:1]):
            continue
        preds, key_d, key_e = {}, 0, 0.0
        for fam in group:
            pred = [predict_family(fam, means[t][fam], ws) for t in trees]
            if any(p is None for p in pred):
                break
            truth = [judged[t][fam] for t in trees]
            preds[fam] = pred
            key_d += discordant(pred, truth)
            key_e += sum(abs(p - y) for p, y in zip(pred, truth)) / len(pred)
        else:
            key = (key_d, key_e)
            if best_key is None or key < best_key:
                best, best_key, best_pred = ws, key, preds
    if best is None:
        return None, None
    return best, (best_pred[group[0]] if isinstance(family, str) else best_pred)


def judged_scores(tree: str) -> dict[str, float]:
    d = json.loads((ROOT / "runs/judged" / f"{tree}.json").read_text())
    out = {}
    for fam, (side, key) in JUDGED_KEY.items():
        out[fam] = float(d["public_task_scores" if side == "public" else "hidden_task_scores"][key])
    out["total"] = float(d["score_total"])
    return out


def total_of(p: dict) -> float:
    return (p["tray"] + p["fixture"] + 1.5 * sum(p[f] for f in HIDDEN)) / 8


def raw_slices(means_tree: dict) -> dict:
    """Marginal slice means per family (each factor level averaged over the other factors' cells)."""
    out = {}
    for fam, cells in means_tree.items():
        rows = {}
        all_scores = [s for v in cells.values() for s in v]
        rows["all"] = (sum(all_scores) / len(all_scores), len(all_scores))
        for factor, levels in LEVELS.items():
            idx = 0 if fam in ("tray", "fixture") else list(LEVELS).index(factor)
            if fam in ("tray", "fixture") and factor != "profile":
                continue
            for lev in levels:
                got = [s for c, v in cells.items() if c[idx] == lev for s in v]
                if got:
                    rows[f"{factor}={lev}"] = (sum(got) / len(got), len(got))
        out[fam] = rows
    return out


def fit(runs: dict[str, list[str]]) -> None:
    trees = sorted(runs, key=int)
    means = {t: cell_means(load_rows([ROOT / p if not Path(p).is_absolute() else Path(p) for p in runs[t]]))
             for t in trees}
    judged = {t: judged_scores(t) for t in trees}
    # use the 4th wording / profile level (neg, harsh) only if every tree has rows for it
    for factor, idx in (("wording", 1), ("profile", 2)):
        top = LEVELS[factor][-1]
        have = all(any(c[idx] == top for c in means[t][f]) for t in trees for f in HIDDEN)
        LEVELS_USED[factor] = len(LEVELS[factor]) if have else len(LEVELS[factor]) - 1
    c6 = {t: core6_means(load_rows([ROOT / "runs" / f"c6-{t}", ROOT / "runs" / f"cal1-{t}"])) for t in trees}
    calib = {"trees": trees, "runs": runs, "families": {}}
    table = {t: {} for t in trees}
    loo = {t: {} for t in trees}
    uniform = {t: {} for t in trees}
    groups = [(f,) for f in FAMILIES] if MODE == "per-family" else [("tray", "fixture"), HIDDEN]
    fitted, fitted_loo = {}, {}
    for group in groups:
        ws, preds = fit_family(group, trees, means, judged)
        for k, t in enumerate(trees):
            rest = [x for x in trees if x != t]
            fitted_loo[(group, t)] = fit_family(group, rest, means, judged)
        for fam in group:
            fitted[fam] = (ws, preds[fam], group)
    calib["mode"] = MODE
    for fam in FAMILIES:
        ws, pred, group = fitted[fam]
        resid = [y - p for p, y in zip(pred, [judged[t][fam] for t in trees])]
        # leave one tree out: refit without it, predict it (with and without an offset)
        loo_plain, loo_off = [], []
        for k, t in enumerate(trees):
            rest = [x for x in trees if x != t]
            ws_k, preds_k = fitted_loo[(group, t)]
            pred_k = preds_k[fam]
            p = predict_family(fam, means[t][fam], ws_k)
            if p is None:  # held-out tree lacks the chosen cells: fall back to its plain family mean
                sc = [s for v in means[t][fam].values() for s in v]
                p = sum(sc) / len(sc)
            off = sum(judged[x][fam] - q for x, q in zip(rest, pred_k)) / len(rest)
            loo_plain.append(p)
            loo_off.append(p + off)
        err_plain = sum(abs(p - judged[t][fam]) for p, t in zip(loo_plain, trees)) / len(trees)
        err_off = sum(abs(p - judged[t][fam]) for p, t in zip(loo_off, trees)) / len(trees)
        use_off = err_off < err_plain
        offset = sum(resid) / len(resid) if use_off else 0.0
        loo_pred = loo_off if use_off else loo_plain
        loo_err = min(err_plain, err_off)
        loo_rmse = math.sqrt(sum((p - judged[t][fam]) ** 2 for p, t in zip(loo_pred, trees)) / len(trees))
        calib["families"][fam] = {"weights": ws, "offset": round(offset, 2), "fit_mae": round(
            sum(abs(r - offset) for r in resid) / len(resid), 2), "loo_mae": round(loo_err, 2),
            "loo_rmse": round(loo_rmse, 2), "loo_discordant": discordant(loo_pred, [judged[t][fam] for t in trees])}
        # blend with Tika's Core-6 family mean: a chosen on the leave-one-out predictions (slightly optimistic)
        a_best, key_best = 0.0, None
        if all(fam in c6[t] for t in trees):
            truth = [judged[t][fam] for t in trees]
            for a in (0.0, 0.25, 0.5, 0.75, 1.0):
                bl = [(1 - a) * p + a * c6[t][fam] for p, t in zip(loo_pred, trees)]
                key = (discordant(bl, truth), sum(abs(b - y) for b, y in zip(bl, truth)) / len(bl))
                if key_best is None or key < key_best:
                    a_best, key_best = a, key
        if a_best > 0:
            loo_pred = [(1 - a_best) * p + a_best * c6[t][fam] for p, t in zip(loo_pred, trees)]
            loo_rmse = math.sqrt(sum((p - judged[t][fam]) ** 2 for p, t in zip(loo_pred, trees)) / len(trees))
            calib["families"][fam].update(loo_mae=round(key_best[1], 2), loo_rmse=round(loo_rmse, 2),
                                          loo_discordant=key_best[0])
        calib["families"][fam]["core6_blend"] = a_best
        if all(fam in c6[t] for t in trees):
            truth = [judged[t][fam] for t in trees]
            calib["families"][fam]["core6_alone_mae"] = round(sum(abs(c6[t][fam] - y) for t, y in zip(trees, truth)) / len(trees), 2)
            calib["families"][fam]["core6_alone_discordant"] = discordant([c6[t][fam] for t in trees], truth)
        for k, t in enumerate(trees):
            table[t][fam] = (1 - a_best) * (pred[k] + offset) + (a_best * c6[t][fam] if a_best > 0 else 0.0)
            loo[t][fam] = loo_pred[k]
            cells = means[t][fam]
            sc = [s for v in cells.values() for s in v]
            uniform[t][fam] = sum(sc) / len(sc)
    for t in trees:
        for d in (table[t], loo[t], uniform[t]):
            d["total"] = total_of(d)
    tot_truth = [judged[t]["total"] for t in trees]
    calib["total"] = {
        "fit_mae": round(sum(abs(table[t]["total"] - judged[t]["total"]) for t in trees) / len(trees), 2),
        "loo_mae": round(sum(abs(loo[t]["total"] - judged[t]["total"]) for t in trees) / len(trees), 2),
        "loo_rmse": round(math.sqrt(sum((loo[t]["total"] - judged[t]["total"]) ** 2 for t in trees) / len(trees)), 2),
        "fit_discordant": discordant([table[t]["total"] for t in trees], tot_truth),
        "loo_discordant": discordant([loo[t]["total"] for t in trees], tot_truth),
        "uniform_discordant": discordant([uniform[t]["total"] for t in trees], tot_truth)}
    calib["table"] = {t: {"judged": judged[t], "fit": {k: round(v, 1) for k, v in table[t].items()},
                          "loo": {k: round(v, 1) for k, v in loo[t].items()},
                          "uniform": {k: round(v, 1) for k, v in uniform[t].items()}} for t in trees}
    (HERE / OUTFILE).write_text(json.dumps(calib, indent=1))
    print_table(calib)


def print_table(calib: dict) -> None:
    trees = calib["trees"]
    print("family    " + "".join(f"  #{t}: judged  fit   loo  unif" for t in trees))
    for fam in (*FAMILIES, "total"):
        line = f"{fam:9s} "
        for t in trees:
            c = calib["table"][t]
            line += f"  {'':5s}{c['judged'][fam]:6.1f} {c['fit'][fam]:5.1f} {c['loo'][fam]:5.1f} {c['uniform'][fam]:5.1f}"
        print(line)
    for fam, f in calib["families"].items():
        print(f"{fam:8s} weights {f['weights']} offset {f['offset']:+.1f}  fit MAE {f['fit_mae']}  "
              f"LOO MAE {f['loo_mae']} RMSE {f['loo_rmse']} discordant {f['loo_discordant']}  core6 blend {f.get('core6_blend')} "
              f"(Core-6 alone MAE {f.get('core6_alone_mae')} discordant {f.get('core6_alone_discordant')})")
    print("total", calib["total"])
    order = lambda key: sorted(trees, key=lambda t: -calib["table"][t][key]["total"])  # noqa: E731
    print("judged order ", order("judged"), "\nfit order    ", order("fit"), "\nLOO order    ", order("loo"),
          "\nuniform order", order("uniform"))


def bootstrap(fam: str, cells: dict, ws: dict, n: int = 400) -> tuple[float, float]:
    rng = random.Random(0)
    vals = []
    for _ in range(n):
        res = {c: [rng.choice(v) for _ in v] for c, v in cells.items() if v}
        p = predict_family(fam, res, ws)
        if p is not None:
            vals.append(p)
    vals.sort()
    return vals[int(0.1 * len(vals))], vals[int(0.9 * len(vals)) - 1]


def predict(folders: list[str]) -> None:
    calib = json.loads((HERE / OUTFILE).read_text())
    rows = load_rows([Path(f) for f in folders])
    means, c6 = cell_means(rows), core6_means(rows)
    pred, lo, hi = {}, {}, {}
    print(f"calibrated on judged trees {calib['trees']}; range = pool sampling 80% band widened by the "
          "leave-one-tree-out RMSE")
    for fam in FAMILIES:
        f = calib["families"][fam]
        p = predict_family(fam, means.get(fam, {}), f["weights"])
        if p is None:
            print(f"{fam:8s} no rows")
            continue
        b_lo, b_hi = bootstrap(fam, means[fam], f["weights"])
        a = f.get("core6_blend", 0.0)
        if a > 0 and fam not in c6:
            print(f"{fam:8s} (no Core-6 rows: blend {a} skipped)")
            a = 0.0
        p_cal = p + f["offset"]
        pred[fam] = min(max((1 - a) * p_cal + (a * c6[fam] if a > 0 else 0.0), 0.0), 100.0)
        lo[fam] = max(pred[fam] - math.hypot(p - b_lo, f["loo_rmse"]), 0.0)
        hi[fam] = min(pred[fam] + math.hypot(b_hi - p, f["loo_rmse"]), 100.0)
        n = sum(len(v) for v in means[fam].values())
        print(f"{fam:8s} predicted judged {pred[fam]:6.1f}  range {lo[fam]:5.1f} - {hi[fam]:5.1f}   (n={n})")
    if len(pred) == len(FAMILIES):
        t = total_of(pred)
        spread = math.sqrt(sum(((hi[f] - lo[f]) / 2 * (1.5 if f in HIDDEN else 1.0) / 8) ** 2 for f in FAMILIES))
        print(f"TOTAL    predicted judged {t:6.2f}  range {t - spread:5.1f} - {t + spread:5.1f} "
              f"(calibration LOO MAE on the total {calib['total']['loo_mae']})")
    print("\nraw slices (mean score, n):")
    for fam, rows in raw_slices(means).items():
        print(f"  {fam:8s} " + "  ".join(f"{k} {v[0]:.1f} ({v[1]})" for k, v in rows.items()))


def needed_jobs(manifests: list[str], out: str) -> None:
    """Write the jobs the calibration gives weight to (the rest cannot move the prediction) to `out`."""
    calib = json.loads((HERE / OUTFILE).read_text())
    keep = []
    for m in manifests:
        for j in json.loads(Path(m).read_text())["jobs"]:
            f = calib["families"][j["family"]]
            if j.get("layout") == "core6":
                ok = f.get("core6_blend", 0) > 0
            elif j["family"] in ("tray", "fixture"):
                ok = _w(f["weights"], "profile", j["profile"]) > 0
            else:
                ws = f["weights"]
                ok = (_w(ws, "layout", j["layout"]) * _w(ws, "wording", j["wording"]) * _w(ws, "profile", j["profile"])) > 0
            if ok:
                keep.append(j)
    Path(out).write_text(json.dumps({"jobs": keep}))
    print(len(keep))


def crosspool(trees: list[str], a: str, b: str) -> None:
    """Fit on pool prefix `a` (runs/<a>-<tree>), predict from pool `b` with the same weights (new starts)."""
    global LEVELS_USED
    for name, fit_on, test_on in ((f"fit {a} -> test {b}", a, b), (f"fit {b} -> test {a}", b, a)):
        LEVELS_USED = {"layout": 2, "wording": 3, "profile": 3}
        m_fit = {t: cell_means(load_rows([ROOT / "runs" / f"{fit_on}-{t}"])) for t in trees}
        m_test = {t: cell_means(load_rows([ROOT / "runs" / f"{test_on}-{t}"])) for t in trees}
        judged = {t: judged_scores(t) for t in trees}
        pred_fit, pred_test, pred_raw = {t: {} for t in trees}, {t: {} for t in trees}, {t: {} for t in trees}
        for fam in FAMILIES:
            ws, _ = fit_family(fam, trees, m_fit, judged)
            for t in trees:
                pred_fit[t][fam] = predict_family(fam, m_fit[t][fam], ws)
                pred_test[t][fam] = predict_family(fam, m_test[t][fam], ws)
                sc = [x for v in m_test[t][fam].values() for x in v]
                pred_raw[t][fam] = sum(sc) / len(sc)
        print(name)
        for label, pr in (("in-sample", pred_fit), ("other pool", pred_test), ("other pool raw", pred_raw)):
            tot = {t: total_of(pr[t]) for t in trees}
            mae = {f: sum(abs(pr[t][f] - judged[t][f]) for t in trees) / len(trees) for f in FAMILIES}
            print(f"  {label:15s} totals " + " ".join(f"#{t} {tot[t]:5.1f}/{judged[t]['total']:5.1f}" for t in trees)
                  + f" | total MAE {sum(abs(tot[t] - judged[t]['total']) for t in trees) / len(trees):5.2f}"
                  + f" swapped {discordant([tot[t] for t in trees], [judged[t]['total'] for t in trees])}"
                  + " | family MAE " + " ".join(f"{f} {v:.1f}" for f, v in mae.items()))


def main(argv: list[str]) -> None:
    global MODE, OUTFILE
    if "--out" in argv:
        i = argv.index("--out")
        OUTFILE, argv = argv[i + 1], argv[:i] + argv[i + 2:]
    global NEFF_MIN
    if "--neff" in argv:
        i = argv.index("--neff")
        NEFF_MIN, argv = float(argv[i + 1]), argv[:i] + argv[i + 2:]
    if "--shared" in argv:
        MODE = "shared"
        argv = [a for a in argv if a != "--shared"]
    if argv[:1] == ["fit"]:
        runs = DEFAULT_RUNS
        if "--runs" in argv:
            spec = argv[argv.index("--runs") + 1]
            runs = defaultdict(list)
            for item in spec.split(","):
                t, p = item.split("=")
                runs[t].append(p)
        fit(dict(runs))
    elif argv[:1] == ["predict"]:
        predict(argv[1:])
    elif argv[:1] == ["crosspool"]:
        crosspool(argv[1].split(","), argv[2], argv[3])
    elif argv[:1] == ["jobs"]:
        needed_jobs(argv[2:], argv[1])
    elif argv[:1] == ["table"]:
        print_table(json.loads((HERE / OUTFILE).read_text()))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
