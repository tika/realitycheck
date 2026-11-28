"""Train the bolt specialist (policy/rc_v1/bolt_specialist.BoltNet) on scenes.py views.

  python -m experiments.bolt_spec.train TRAIN_DIR VAL_DIR OUT.pt [--epochs 14]
Run on Modal through tools/modal_bolt_train.py.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import time
from pathlib import Path

import numpy as np

from policy.rc_v1 import bolt_specialist as B


def load_rows(d: Path):
    rows = []
    for f in sorted(d.glob("labels-*.jsonl")):
        for line in f.read_text().splitlines():
            r = json.loads(line)
            if (d / f"{r['stem']}.jpg").exists():
                rows.append(r)
    return rows


def label(r, off):
    """(valid, size, pose, kp (2,2) crop px, z (2,) dm) for a row and crop offset."""
    if r.get("target") is None:
        return 0.0, 0, 0, np.zeros((2, 2), np.float32), np.zeros(2, np.float32)
    kp = np.array([r["head_px"], r["tip_px"]], np.float32) - off[None].astype(np.float32)
    inside = np.all(np.isfinite(kp)) and np.all(kp > 3) and np.all(kp < B.CROP - 4)
    img_in = all(0 <= p[0] < 640 and 0 <= p[1] < 360 for p in (r["head_px"], r["tip_px"]))
    valid = 1.0 if (inside and img_in) else 0.0
    z = np.array([r["head"][2], r["tip"][2]], np.float32) * 10
    return valid, B.SIZES.index(r["size"]), B.POSES.index(r["pose"]), np.nan_to_num(kp), z


class DS:
    def __init__(self, d: Path, rows, train: bool):
        self.d, self.rows, self.train = d, rows, train
        self.blobs = [(d / f"{r['stem']}.jpg").read_bytes() for r in rows]

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        from PIL import Image, ImageEnhance, ImageFilter
        r = self.rows[i]
        rng = np.random.default_rng() if self.train else np.random.default_rng(i)
        img = Image.open(io.BytesIO(self.blobs[i])).convert("RGB")
        if self.train:
            if rng.random() < 0.8:
                img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.65, 1.35))
                img = ImageEnhance.Contrast(img).enhance(rng.uniform(0.7, 1.3))
                img = ImageEnhance.Color(img).enhance(rng.uniform(0.6, 1.4))
            if rng.random() < 0.2:
                img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 1.0)))
        a = np.asarray(img)
        rot = np.array(r["cam_rot"])
        cam_pos = np.array(r["cam_pos"])
        from policy.rc_v1.geometry import Camera
        cam = Camera(cam_pos, rot, r["fovy"])
        centre = cam.project(np.array(r["aim"]))
        if self.train:
            centre = centre + rng.normal(0, 10, 2)
        crop, off = B.crop_at(a, centre)
        if self.train and rng.random() < 0.3:
            crop = np.clip(crop.astype(np.int16) + rng.normal(0, 4, crop.shape), 0, 255).astype(np.uint8)
        valid, size, pose, kp, z = label(r, off)
        x = ((crop.astype(np.float32) / 255.0 - B.MEAN) / B.STD).transpose(2, 0, 1)
        meta = B.view_meta(cam_pos, rot, r["aim"])
        return (x.astype(np.float32), meta, np.float32(valid), size, pose, kp, z)


def evaluate(net, rows, d: Path, device, torch):
    """Per-row predictions on the val rows: size / pose accuracy and 3D errors with the exact camera."""
    from policy.rc_v1.geometry import Camera
    ds = DS(d, rows, False)
    loader = torch.utils.data.DataLoader(ds, batch_size=128, shuffle=False, num_workers=8)
    outs = []
    net.eval()
    with torch.no_grad():
        for x, meta, *_ in loader:
            o = net(x.to(device), meta.to(device))
            outs.append({k: v.float().cpu().numpy() for k, v in o.items()})
    o = {k: np.concatenate([b[k] for b in outs]) for k in outs[0]}
    res = []
    for i, r in enumerate(rows):
        cam = Camera(np.array(r["cam_pos"]), np.array(r["cam_rot"]), r["fovy"])
        centre = cam.project(np.array(r["aim"]))
        _, off = B.crop_at(np.zeros((360, 640, 3), np.uint8), centre)
        valid, size, pose, kp, z = label(r, off)
        sp = np.exp(o["size"][i]) / np.exp(o["size"][i]).sum()
        pp = np.exp(o["pose"][i]) / np.exp(o["pose"][i]).sum()
        pv = 1 / (1 + math.exp(-o["valid"][i]))
        row = {"stem": r["stem"], "room": r.get("room"), "profile": r.get("profile"), "valid": valid,
               "p_valid": pv, "size": r.get("size"), "pose": r.get("pose")}
        if valid:
            head_px, tip_px = o["kp"][i][0] + off, o["kp"][i][1] + off
            ps, pz = B.SIZES[int(sp.argmax())], B.POSES[int(pp.argmax())]
            h, t, resid = B.reconstruct(cam, head_px, tip_px, r["size"], pz, o["z"][i] / 10)
            # also with the predicted size's drawing (what the runtime does when the goal gives no size)
            h2, t2, _ = B.reconstruct(cam, head_px, tip_px, ps, pz, o["z"][i] / 10)
            gt_h, gt_t = np.array(r["head"]), np.array(r["tip"])
            row.update(pred_size=ps, pred_pose=pz, pose_p=float(pp.max()), size_p=float(sp.max()),
                       head_px_err=float(np.linalg.norm(head_px - np.array(r["head_px"]))),
                       tip_px_err=float(np.linalg.norm(tip_px - np.array(r["tip_px"]))),
                       head_mm=float(np.linalg.norm(h - gt_h) * 1000) if h is not None else None,
                       tip_mm=float(np.linalg.norm(t - gt_t) * 1000) if t is not None else None,
                       mid_xy_mm=float(np.linalg.norm(((h + t) / 2 - (gt_h + gt_t) / 2)[:2]) * 1000) if h is not None else None,
                       head_mm_predsize=float(np.linalg.norm(h2 - gt_h) * 1000) if h2 is not None else None,
                       resid=resid)
        res.append(row)
    return res


def summarize(res):
    v = [r for r in res if r["valid"]]
    s = {"n": len(res), "n_valid": len(v)}
    if not v:
        return s
    s["size_acc"] = float(np.mean([r["pred_size"] == r["size"] for r in v]))
    s["pose_acc"] = float(np.mean([r["pred_pose"] == r["pose"] for r in v]))
    for k in ("head_mm", "tip_mm", "mid_xy_mm", "head_px_err", "tip_px_err"):
        a = np.array([r[k] for r in v if r.get(k) is not None])
        s[k] = {"median": float(np.median(a)), "p90": float(np.percentile(a, 90))}
    s["per_size"] = {z: float(np.mean([r["pred_size"] == z for r in v if r["size"] == z])) for z in B.SIZES}
    s["per_pose"] = {p: {"acc": float(np.mean([r["pred_pose"] == p for r in v if r["pose"] == p])),
                         "n": sum(r["pose"] == p for r in v)} for p in B.POSES}
    s["per_room"] = {}
    for room in sorted({r["room"] for r in v}):
        rv = [r for r in v if r["room"] == room]
        s["per_room"][room] = {"n": len(rv), "size_acc": float(np.mean([r["pred_size"] == r["size"] for r in rv])),
                               "pose_acc": float(np.mean([r["pred_pose"] == r["pose"] for r in rv])),
                               "head_mm_median": float(np.median([r["head_mm"] for r in rv if r["head_mm"] is not None]))}
    inv = [r for r in res if not r["valid"]]
    s["abstain"] = {"neg_n": len(inv), "neg_rejected@0.6": float(np.mean([r["p_valid"] < 0.6 for r in inv])) if inv else None,
                    "pos_accepted@0.6": float(np.mean([r["p_valid"] >= 0.6 for r in v]))}
    return s


def main(train_dir: Path, val_dir: Path, out: Path, epochs: int = 14, batch: int = 128, device: str = "cuda"):
    import torch
    import torch.nn.functional as F
    t0 = time.time()
    tr_rows, va_rows = load_rows(train_dir), load_rows(val_dir)
    print(f"train {len(tr_rows)} val {len(va_rows)} rows ({time.time() - t0:.0f}s)", flush=True)
    ds = DS(train_dir, tr_rows, True)
    loader = torch.utils.data.DataLoader(ds, batch_size=batch, shuffle=True, num_workers=8, drop_last=True,
                                         persistent_workers=True)
    net = B.build_net(pretrained=True).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
    steps = epochs * len(loader)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-3, total_steps=steps, pct_start=0.1)
    it = 0
    for ep in range(epochs):
        net.train()
        tot = []
        for x, meta, valid, size, pose, kp, z in loader:
            x, meta, valid = x.to(device, non_blocking=True), meta.to(device), valid.to(device)
            size, pose, kp, z = size.to(device), pose.to(device), kp.to(device), z.to(device)
            with torch.autocast(device.split(":")[0], dtype=torch.bfloat16):
                o = net(x, meta)
            o = {k: v.float() for k, v in o.items()}
            lv = F.binary_cross_entropy_with_logits(o["valid"], valid)
            m = valid > 0.5
            if m.any():
                ls = F.cross_entropy(o["size"][m], size[m])
                lp = F.cross_entropy(o["pose"][m], pose[m])
                lk = F.smooth_l1_loss(o["kp"][m] / B.STRIDE, kp[m] / B.STRIDE, beta=0.5)
                lz = F.smooth_l1_loss(o["z"][m] * 10, z[m] * 10, beta=0.5)   # cm
                loss = lv + ls + lp + 2.0 * lk + 0.5 * lz
            else:
                loss = lv
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
            it += 1
            tot.append(float(loss))
        print(f"epoch {ep} loss {np.mean(tot):.4f} ({time.time() - t0:.0f}s)", flush=True)
    torch.save({"model": net.state_dict(), "sizes": B.SIZES, "poses": B.POSES, "crop": B.CROP}, out)
    res = evaluate(net, va_rows, val_dir, device, torch)
    summ = summarize(res)
    print(json.dumps(summ, indent=1), flush=True)
    return summ, res


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("train_dir", type=Path)
    p.add_argument("val_dir", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--epochs", type=int, default=14)
    p.add_argument("--device", default="cuda")
    p.add_argument("--batch", type=int, default=128)
    a = p.parse_args()
    main(a.train_dir, a.val_dir, a.out, a.epochs, a.batch, a.device)
