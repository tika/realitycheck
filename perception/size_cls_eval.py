"""Held-out accuracy of the size classifier on the detector's own masks (crops from size_cls_data.py heldout).

Per true bolt/nut class: the detector's label, the geometric bolt check (perception.checked_size), the
classifier's best size within the detection's shape, and "relabel only when the classifier's in-shape
probability >= t" applied after the detector (and after the geometric check, for bolts).

  ~/Desktop/hackathons/rc-venv/bin/python perception/size_cls_eval.py --data <dir> --weights <size_cls.pt>
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "policy"))
from rc_v1.size_cls import SizeClassifier  # noqa: E402

TS = (0.5, 0.7, 0.8, 0.9, 0.95, 0.98)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--device", default=None)
    a = ap.parse_args()
    d = Path(a.data)
    X = np.load(d / "heldout_X.npy")
    meta = json.load(open(d / "heldout_meta.json"))
    cls = SizeClassifier(a.weights, a.device)
    P = np.concatenate([cls.probs(list(X[i:i + 512])) for i in range(0, len(X), 512)])
    np.save(d / "heldout_P.npy", P)
    rows = defaultdict(lambda: defaultdict(int))
    for m, p in zip(meta, P):
        if m["true"].split("_")[0] not in ("bolt", "nut"):
            continue
        for split in ("all", m["ds"]):
            r = rows[(split, m["true"])]
            best, q = cls.within_shape(p, m["det"])
            r["n"] += 1
            r["det"] += m["det"] == m["true"]
            r["geo"] += m["geo"] == m["true"]
            r["cls"] += best == m["true"]
            k = int(np.argmax(p))
            r["cls13"] += cls.classes[k] == m["true"]
            for t in TS:
                r[f"det+t{t}"] += (best if q >= t else m["det"]) == m["true"]
                r[f"geo+t{t}"] += (best if q >= t else m["geo"]) == m["true"]
                r[f"geo+any{t}"] += (cls.classes[k] if p[k] >= t else m["geo"]) == m["true"]
    cols = (["n", "det", "geo", "cls", "cls13"] + [f"det+t{t}" for t in TS] + [f"geo+t{t}" for t in TS]
            + [f"geo+any{t}" for t in TS])
    for split in ("all", "v3_practice", "newpack_test"):
        print(f"\n== {split} (detector masks, IoU>=0.5 matches; accuracy %)")
        print(f"{'true':14s}" + "".join(f"{c:>9s}" for c in cols))
        tot = defaultdict(int)
        for (s, t), r in sorted(rows.items()):
            if s != split:
                continue
            print(f"{t:14s}" + "".join(f"{r[c]:9d}" if c == "n" else f"{100 * r[c] / r['n']:9.1f}" for c in cols))
            for c in cols:
                tot[c] += r[c]
        if tot["n"]:
            print(f"{'ALL':14s}" + "".join(f"{tot[c]:9d}" if c == "n" else f"{100 * tot[c] / tot['n']:9.1f}" for c in cols))


if __name__ == "__main__":
    main()
