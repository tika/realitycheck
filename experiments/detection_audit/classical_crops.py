"""Image crops of the classical detector's worst failures in an audit run, and its runtime per camera.

  MUJOCO_GL=cgl VENV/bin/python classical_crops.py --run OUT --engine PACK/engine --policy POLICY_ROOT \
      --weights SNAPSHOT --matrix matrix.py --dest DIR [--count 20]

Worst = a task part (goal or decoy) that the classical detector missed or sized wrong in a camera where it
shows the most pixels. Each crop shows the true mask in green and every classical detection in red with
its label and confidence, cut around the part with a margin.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
import types
from pathlib import Path

import numpy as np

import audit


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for k in ("run", "engine", "policy", "weights", "matrix", "dest"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--count", type=int, default=20)
    a = ap.parse_args()
    run, dest = Path(a.run), Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    rows = [r for f in sorted(run.glob("parts-*.csv")) for r in csv.DictReader(open(f))]
    fails = []
    for r in rows:
        if r["role"] != "task" or (r["family"] == "pair" and not r["task"].endswith("_any")):
            continue
        for c in ("right", "wrist", "left"):
            if r[f"cl_{c}_outcome"] in ("miss", "confused"):
                fails.append((c != "right", -int(r[f"{c}_px"]), r["task"], int(r["seed"]), r["name"], c, r))
    # Practice tasks reuse a layout for the same seed: keep one crop per distinct failure.
    picked, layouts = [], set()
    for f in sorted(set((f[0], f[1], f[2], f[3], f[4], f[5]) for f in fails)):
        r = next(x[6] for x in fails if x[2:6] == f[2:6])
        key = (f[3], f[5], r["part_id"], r["pose"], f[1])
        if key not in layouts:
            layouts.add(key)
            picked.append(f)
    fails = picked[:a.count]
    A = audit.Auditor(types.SimpleNamespace(engine=a.engine, policy=a.policy, weights=a.weights, out=str(dest),
                                            device="cpu", classical="fallback", classical_flags="off"))
    fd = A.classical
    from PIL import Image, ImageDraw
    matrix_tasks = audit.load_matrix(a.matrix)
    index, times = [], {c: [] for c in audit.CAMERAS}
    for i, (_, _, task, seed, name, cam) in enumerate(fails):
        env = (A.tabletop.TabletopEnv(task) if task in audit.PUBLIC else
               A.tabletop.TabletopEnv(A.tabletop.TableTask.from_json(matrix_tasks[task], default_visibility="public")))
        try:
            obs, entries, views, masks, parts, _, _ = A.scene(env, task, seed)
            fixture, cams = A.look_context(obs, views)
            found = {}
            for c in audit.CAMERAS:
                t0 = time.perf_counter()
                found[c] = fd.find_parts(np.ascontiguousarray(views[c][..., ::-1]), cams[c], fixture, kit_only=False)
                times[c].append((time.perf_counter() - t0) * 1000)
            part = next(p for p in parts if p["name"] == name)
            truth = masks[cam] == part["inst"]
            ys, xs = np.nonzero(truth)
            img = views[cam].copy()
            img[truth] = (0.55 * img[truth] + 0.45 * np.array([0, 255, 0])).astype(np.uint8)
            for q in found[cam]:
                m = np.asarray(q.mask, bool)
                img[m] = (0.6 * img[m] + 0.4 * np.array([255, 0, 0])).astype(np.uint8)
            pil = Image.fromarray(img)
            draw = ImageDraw.Draw(pil)
            for q in found[cam]:
                u, v = q.centre_px
                draw.text((u + 6, v - 10), f"{q.part_id} {q.conf:.2f}", fill=(255, 255, 0))
            h, w = truth.shape
            x0, x1 = max(0, xs.min() - 60), min(w, xs.max() + 60)
            y0, y1 = max(0, ys.min() - 60), min(h, ys.max() + 60)
            crop = pil.crop((x0, y0, x1, y1)).resize((2 * (x1 - x0), 2 * (y1 - y0)), Image.Resampling.LANCZOS)
            ImageDraw.Draw(crop).text((4, 4), f"TRUE {part['part_id']} {part['pose']} ({cam}) -> "
                                              f"{part['classical'][cam]['outcome']}", fill=(255, 255, 255))
            fn = f"{i + 1:02d}-{task}-s{seed}-{cam}-{name}.png"
            crop.save(dest / fn)
            index.append({"file": fn, "task": task, "seed": seed, "camera": cam, "part": name,
                          "part_id": part["part_id"], "pose": part["pose"], "true_px": int(truth.sum()),
                          "outcome": part["classical"][cam]["outcome"], "pred": part["classical"][cam]["pred"],
                          "classical_parts": [(q.part_id, round(float(q.conf), 2)) for q in found[cam]]})
        finally:
            env.close()
    (dest / "index.json").write_text(json.dumps({"crops": index, "find_parts_ms": {
        c: {"n": len(v), "median": round(float(np.median(v)), 1), "p90": round(float(np.percentile(v, 90)), 1)}
        for c, v in times.items() if v}}, indent=1))
    print(f"{len(index)} crops -> {dest}")


if __name__ == "__main__":
    main()
