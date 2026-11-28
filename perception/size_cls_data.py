"""Fixed-metric-scale crops for the size classifier (policy/rc_v1/size_cls.py), from gen_data renders.

train: true instance masks (augmented at train time) from v1 (seed < 900), v2_wide, v3_practice even seeds.
heldout: the part detector's own masks on v3_practice odd seeds and newpack_test, each detection matched to
the true instance it overlaps most (IoU >= 0.5), with the detector's label and the geometric bolt check.

  ~/Desktop/hackathons/rc-venv/bin/python perception/size_cls_data.py train --out <dir>
  ~/Desktop/hackathons/rc-venv/bin/python perception/size_cls_data.py heldout --out <dir> --weights <part_seg.pt>
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "policy"))
from rc_v1.geometry import Camera  # noqa: E402
from rc_v1.size_cls import CLASSES, metric_crop  # noqa: E402

DATA = Path(os.path.expanduser("~/Desktop/hackathons/rc-data"))
CAMS = ("wrist", "left", "right")


def rows_of(name: str, keep) -> list[dict]:
    out = []
    for line in open(DATA / name / "labels.jsonl"):
        r = json.loads(line)
        if "error" not in r and keep(r["seed"]):
            r["_ds"] = name
            out.append(r)
    return out


def train_rows():
    return (rows_of("v1", lambda s: s < 900) + rows_of("v2_wide", lambda s: True)
            + rows_of("v3_practice", lambda s: s % 2 == 0))


def heldout_rows():
    return rows_of("v3_practice", lambda s: s % 2 == 1) + rows_of("newpack_test", lambda s: True)


def cam_of(r, c):
    k = r["cameras"][c]
    return Camera(k["pos"], k["xmat"], k["fovy"], k.get("width", 640), k.get("height", 360))


def _train_one(r):
    out = []
    root = DATA / r["_ds"]
    for c in CAMS:
        vis = [(i, p) for i, p in enumerate(r["parts"]) if p["views"][c]["px"] >= 40]
        if not vis:
            continue
        img = np.asarray(Image.open(root / "images" / f"{r['id']}__{c}.jpg").convert("RGB"))
        ids = np.asarray(Image.open(root / "masks" / f"{r['id']}__{c}.png"))
        cam = cam_of(r, c)
        for i, p in vis:
            x = metric_crop(img, ids == i + 2, cam)
            if x is not None:
                out.append((x, CLASSES.index(p["part_id"]), r["_ds"], r["seed"], c, r["task"]))
    return out


def build_train(out_dir: Path, cap: int = 4000, workers: int = 8):
    rows = train_rows()
    with mp.Pool(workers) as pool:
        items = [it for res in pool.imap_unordered(_train_one, rows, chunksize=8) for it in res]
    rng = np.random.default_rng(0)
    y = np.array([it[1] for it in items])
    keep = []
    for k in range(len(CLASSES)):
        idx = np.nonzero(y == k)[0]
        keep += list(rng.permutation(idx)[:cap])
    keep = sorted(keep)
    X = np.stack([items[i][0] for i in keep])
    y = y[keep]
    meta = [items[i][2:] for i in keep]
    np.save(out_dir / "train_X.npy", X)
    np.save(out_dir / "train_y.npy", y)
    json.dump(meta, open(out_dir / "train_meta.json", "w"))
    print("train", X.shape, {CLASSES[k]: int((y == k).sum()) for k in range(len(CLASSES))})


def build_heldout(out_dir: Path, weights: str):
    from ultralytics import YOLO
    from rc_v1.perception import Instance, checked_size, load_size_model
    det = YOLO(weights)
    size_model = load_size_model(weights)
    rows = heldout_rows()
    X, recs = [], []
    for n, r in enumerate(rows):
        root = DATA / r["_ds"]
        for c in CAMS:
            img = np.asarray(Image.open(root / "images" / f"{r['id']}__{c}.jpg").convert("RGB"))
            ids = np.asarray(Image.open(root / "masks" / f"{r['id']}__{c}.png"))
            cam = cam_of(r, c)
            res = det.predict(img, imgsz=640, conf=0.25, retina_masks=True, verbose=False, device=os.environ.get("RC_DET_DEVICE") or None)[0]
            if res.masks is None:
                continue
            true = {i + 2: p for i, p in enumerate(r["parts"]) if p["views"][c]["px"] >= 20}
            tmasks = {k: ids == k for k in true}
            for j, (cl, cf) in enumerate(zip(res.boxes.cls.tolist(), res.boxes.conf.tolist())):
                name = res.names[int(cl)]
                if name == "fixture":
                    continue
                m = res.masks.data[j].cpu().numpy() > 0.5
                if m.sum() < 8:
                    continue
                best, biou = None, 0.0
                for k, tm in tmasks.items():
                    inter = np.logical_and(m, tm).sum()
                    if inter == 0:
                        continue
                    iou = inter / np.logical_or(m, tm).sum()
                    if iou > biou:
                        best, biou = k, iou
                if best is None or biou < 0.5:
                    continue
                x = metric_crop(img, m, cam)
                if x is None:
                    continue
                ys, xs = np.nonzero(m)
                pts = np.stack([xs, ys], 1).astype(float)
                cen = pts.mean(0)
                _, _, vt = np.linalg.svd(pts - cen, full_matrices=False)
                inst = Instance(c, name, float(cf), m, cen, vt[0], float(np.ptp(pts @ vt[0])), int(len(xs)))
                geo = checked_size(inst, cam, size_model)
                X.append(x)
                recs.append({"ds": r["_ds"], "seed": r["seed"], "task": r["task"], "cam": c, "det": name,
                             "conf": float(cf), "true": true[best]["part_id"], "iou": float(biou), "geo": geo})
        if n % 100 == 0:
            print(n, len(rows), len(recs), flush=True)
    np.save(out_dir / "heldout_X.npy", np.stack(X))
    json.dump(recs, open(out_dir / "heldout_meta.json", "w"))
    print("heldout", len(recs))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["train", "heldout"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--weights", default=os.path.expanduser("~/Desktop/hackathons/rc-weights-tika/rc_v1/part_seg.pt"))
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    o = Path(a.out)
    o.mkdir(parents=True, exist_ok=True)
    build_train(o, workers=a.workers) if a.what == "train" else build_heldout(o, a.weights)
