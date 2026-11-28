"""Reload the trained parameter and reproduce the first free-running test decision path."""

import argparse
import hashlib
import json
from pathlib import Path

import mlx.core as mx
import numpy as np
from PIL import Image

from qwen import FULL, LETTERS, Qwen, subcell


def check(data, fit):
    q = Qwen()
    weights = mx.load(str(fit / "rmsnorm.npz"))["weight"]
    original = np.asarray(q.initial.astype(mx.float32))
    selected = np.asarray(weights.astype(mx.float32))
    row = json.loads((data / "test/inputs.json").read_text())[0]
    tests = {}
    with Image.open(data / "test" / row["image"]) as image:
        for variant in ("base", "dust"):
            if variant == "dust":
                q.tap.norm.weight = weights
            path = json.loads((fit / variant / "decoding.json").read_text())[row["id"]]
            box = FULL
            letters = []
            for record in path:
                actual, _ = q.forward(image, box, row["part"])
                index = int(np.argmax(actual))
                letters.append(LETTERS[index])
                assert letters[-1] == record["letter"] and list(box) == record["crop"]
                box = subcell(box, index)
            tests[variant] = "".join(letters)
    result = {
        "parameter": "language_model.model.norm.weight",
        "elements": int(original.size),
        "changed_after_bfloat16_rounding": int(np.count_nonzero(original != selected)),
        "rms_change": float(np.sqrt(((selected - original) ** 2).mean())),
        "sha256": hashlib.sha256((fit / "rmsnorm.npz").read_bytes()).hexdigest(),
        "replayed_target": row["id"],
        "replayed_paths": tests,
    }
    (fit / "checkpoint_check.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("fit", type=Path)
    a = p.parse_args()
    check(a.data, a.fit)
