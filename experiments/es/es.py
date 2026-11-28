"""OpenAI-style evolution strategies over the scripted controller's parameters, fitness = engine points.

python es.py --gens 30 --pop 12 --seeds 12 --workers 8 --out runs/es1
Antithetic sampling, centred-rank fitness shaping, Adam on the mean. Parameters are searched in units of
controller.SCALE around controller.INIT. Train seeds are drawn per generation from [0, train_pool);
held-out seeds [10000, 10000 + eval_seeds) are scored at the start and the end.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from multiprocessing import Pool

import numpy as np

from controller import INIT, NAMES, SCALE


def _work(args):
    import rollout
    x, seed, task = args
    return rollout.episode(INIT + SCALE * np.asarray(x), seed, task)


def evaluate(pool, xs, seeds, task):
    jobs = [(x, s, task) for x in xs for s in seeds]
    res = pool.map(_work, jobs, chunksize=1)
    n = len(seeds)
    return [res[i * n:(i + 1) * n] for i in range(len(xs))]


EVAL_SEED0 = 10000  # held-out seeds start here; training seeds are drawn from [0, train_pool)


def summary(rows):
    return {"mean": float(np.mean([r["score"] for r in rows])),
            "success": float(np.mean([r["success"] for r in rows]))}


def centred_ranks(f):
    """Centred ranks in [-0.5, 0.5]; tied scores share their average rank."""
    f = np.asarray(f)
    r = np.empty(len(f))
    r[np.argsort(f, kind="stable")] = np.arange(len(f))
    for v in np.unique(f):
        r[f == v] = r[f == v].mean()
    return r / (len(f) - 1) - 0.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="bolt_to_tray", choices=["bolt_to_tray"], help="the tray controller only")
    ap.add_argument("--gens", type=int, default=30)
    ap.add_argument("--pop", type=int, default=12, help="antithetic pairs per generation")
    ap.add_argument("--seeds", type=int, default=12, help="train seeds per candidate per generation")
    ap.add_argument("--train-pool", type=int, default=500)
    ap.add_argument("--eval-seeds", type=int, default=48)
    ap.add_argument("--sigma", type=float, default=0.5)
    ap.add_argument("--lr", type=float, default=0.15)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--out", default="runs/es")
    ap.add_argument("--rng", type=int, default=0)
    ap.add_argument("--set", nargs="*", default=[], help="start from name=value overrides, e.g. lift=0.20")
    a = ap.parse_args()
    if a.train_pool > EVAL_SEED0:
        ap.error(f"--train-pool must be <= {EVAL_SEED0} so training never samples held-out seeds")
    os.makedirs(a.out, exist_ok=True)
    rng = np.random.default_rng(a.rng)
    mu = np.zeros(len(NAMES))
    for kv in a.set:
        k, v = kv.split("=")
        i = NAMES.index(k)
        mu[i] = (float(v) - INIT[i]) / SCALE[i]
    m_t, v_t = np.zeros_like(mu), np.zeros_like(mu)
    eval_seeds = list(range(EVAL_SEED0, EVAL_SEED0 + a.eval_seeds))
    log = open(os.path.join(a.out, "log.jsonl"), "a")
    episodes = 0
    with Pool(a.workers) as pool:
        t0 = time.time()
        base = summary(evaluate(pool, [mu], eval_seeds, a.task)[0])
        episodes += len(eval_seeds)
        print(f"held-out start: {base}", flush=True)
        log.write(json.dumps({"gen": -1, "heldout": base}) + "\n")
        for gen in range(a.gens):
            seeds = rng.choice(a.train_pool, a.seeds, replace=False).tolist()
            eps = rng.standard_normal((a.pop, len(mu)))
            xs = [mu] + [mu + a.sigma * e for e in eps] + [mu - a.sigma * e for e in eps]
            rows = evaluate(pool, xs, seeds, a.task)
            episodes += len(xs) * len(seeds)
            f = np.array([summary(r)["mean"] for r in rows])
            evaluated = dict(zip(NAMES, (INIT + SCALE * mu).round(4).tolist()))  # the theta that produced rows[0]
            ranks = centred_ranks(f[1:])
            w = ranks[:a.pop] - ranks[a.pop:]
            g = (w @ eps) / (a.pop * a.sigma)
            m_t = 0.9 * m_t + 0.1 * g
            v_t = 0.999 * v_t + 0.001 * g * g
            mu = mu + a.lr * (m_t / (1 - 0.9 ** (gen + 1))) / (np.sqrt(v_t / (1 - 0.999 ** (gen + 1))) + 1e-8)
            rec = {"gen": gen, "mean_theta_score": float(f[0]), "pop_mean": float(f[1:].mean()),
                   "pop_best": float(f[1:].max()), "success_mean_theta": summary(rows[0])["success"],
                   "episodes": episodes, "elapsed_s": round(time.time() - t0, 1),
                   "theta": evaluated}
            log.write(json.dumps(rec) + "\n")
            log.flush()
            print(f"gen {gen:3d}  mu {f[0]:6.2f}  pop mean {f[1:].mean():6.2f}  best {f[1:].max():6.2f}  "
                  f"succ {rec['success_mean_theta']:.2f}  eps {episodes}  {rec['elapsed_s']}s", flush=True)
        final = summary(evaluate(pool, [mu], eval_seeds, a.task)[0])
        episodes += len(eval_seeds)
        print(f"held-out end: {final}  (start {base})  total episodes {episodes}", flush=True)
        log.write(json.dumps({"gen": a.gens, "heldout": final, "episodes": episodes,
                              "theta": dict(zip(NAMES, (INIT + SCALE * mu).round(4).tolist()))}) + "\n")
        np.save(os.path.join(a.out, "mu.npy"), mu)


if __name__ == "__main__":
    main()
