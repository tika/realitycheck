"""Train the size classifier (policy/rc_v1/size_cls.py) on Modal from crops built by size_cls_data.py.

  ~/Desktop/hackathons/rc-venv/bin/modal volume create rc-sizecls   (once)
  ~/Desktop/hackathons/rc-venv/bin/modal volume put rc-sizecls <dir>/train_X.npy /train_X.npy   (and train_y.npy)
  ~/Desktop/hackathons/rc-venv/bin/modal run perception/size_cls_train.py --out <dir>/size_cls.pt [--epochs 20]

True masks are augmented on the GPU (blur + random threshold = dilate/erode/smooth, a mask shift against the
RGB, missing chunks) since at run time the mask comes from the detector; plus rotation, flips, scale +-7 %
(depth and side-camera pose error), shifts and photometric jitter. Classes are sampled ~ count^-0.7.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import modal

REPO = Path(__file__).resolve().parents[1]
image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install("torch==2.14.1", "torchvision==0.29.1", "numpy==2.2.6", "opencv-python-headless==4.13.0.92")
         .add_local_dir(str(REPO / "policy" / "rc_v1"), "/repo/rc_v1", ignore=["__pycache__", "assets"]))
vol = modal.Volume.from_name("rc-sizecls", create_if_missing=True)
app = modal.App("rc-size-cls", image=image)


def augment(x, gen_scale=0.07):
    import math
    import torch
    import torch.nn.functional as F
    n, dev = x.shape[0], x.device
    rgb, m = x[:, :3], x[:, 3:]
    # mask: smooth then threshold anywhere in [0.15, 0.85] (dilates or erodes by up to ~2 px)
    k = int(torch.randint(1, 4, ()).item()) * 2 - 1
    if k > 1:
        m = F.avg_pool2d(m, k, 1, k // 2)
    t = torch.empty(n, 1, 1, 1, device=dev).uniform_(0.15, 0.85)
    m = (m > t).float()
    drop = torch.rand(n, device=dev) < 0.15     # a missing chunk of mask
    if drop.any():
        cy, cx = torch.randint(20, 76, (2, n), device=dev)
        yy, xx = torch.meshgrid(torch.arange(96, device=dev), torch.arange(96, device=dev), indexing="ij")
        hole = ((yy[None] - cy[:, None, None]).abs() < 10) & ((xx[None] - cx[:, None, None]).abs() < 10)
        m = torch.where((drop[:, None, None] & hole)[:, None], torch.zeros_like(m), m)
    # photometric
    g = torch.empty(n, 1, 1, 1, device=dev).uniform_(0.7, 1.3) * torch.empty(n, 3, 1, 1, device=dev).uniform_(0.93, 1.07)
    b = torch.empty(n, 1, 1, 1, device=dev).uniform_(-0.08, 0.08)
    rgb = (rgb * g + b + 0.012 * torch.randn_like(rgb)).clamp(0, 1)
    x = torch.cat([rgb, m], 1)
    # geometry: rotation, flip, scale, shift (one affine for all channels)
    a = torch.rand(n, device=dev) * 2 * math.pi
    s = 1 + (torch.rand(n, device=dev) * 2 - 1) * gen_scale
    fl = torch.where(torch.rand(n, device=dev) < 0.5, -1.0, 1.0)
    tx, ty = (torch.rand(2, n, device=dev) * 2 - 1) * (4 / 48)
    cos, sin = torch.cos(a) / s, torch.sin(a) / s
    theta = torch.stack([torch.stack([cos * fl, -sin, tx], 1), torch.stack([sin * fl, cos, ty], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    out = F.grid_sample(x, grid, mode="bilinear", padding_mode="zeros", align_corners=False)
    # the mask sampled again with up to +-2 px of extra shift against the RGB
    theta_m = theta.clone()
    theta_m[:, :, 2] += (torch.rand(n, 2, device=dev) * 2 - 1) * (2 / 48)
    grid_m = F.affine_grid(theta_m, m.shape, align_corners=False)
    out[:, 3:] = F.grid_sample(x[:, 3:], grid_m, mode="bilinear", padding_mode="zeros", align_corners=False)
    return out


@app.function(gpu=["L40S", "L4", "A10G"], timeout=1800, volumes={"/data": vol})
def train(epochs: int = 20, bs: int = 256, lr: float = 2e-3, seed: int = 0, data: str = "/data", dev: str = "cuda") -> bytes:
    import time
    import numpy as np
    import torch
    import torch.nn as nn
    import torchvision
    sys.path.insert(0, "/repo" if dev == "cuda" else str(REPO / "policy"))
    from rc_v1.size_cls import CLASSES, OUT, SIDE_M, build_net
    torch.manual_seed(seed)
    X = torch.from_numpy(np.load(f"{data}/train_X.npy")).to(dev)
    y = torch.from_numpy(np.load(f"{data}/train_y.npy")).long().to(dev)
    n = len(y)
    counts = torch.bincount(y, minlength=len(CLASSES)).float()
    w = counts[y] ** -0.7
    xf = X[::7].float() / 255
    mean = xf.mean((0, 2, 3)).tolist()
    std = xf.std((0, 2, 3)).tolist()
    del xf
    net = build_net(len(CLASSES))
    ref = torchvision.models.resnet18(weights="IMAGENET1K_V1")
    sd = ref.state_dict()
    c1 = sd["conv1.weight"]
    sd["conv1.weight"] = torch.cat([c1, c1.mean(1, keepdim=True)], 1)
    sd = {k: v for k, v in sd.items() if not k.startswith("fc.")}
    print(net.load_state_dict(sd, strict=False))
    net = net.to(dev).to(memory_format=torch.channels_last)
    mu = torch.tensor(mean, device=dev).view(1, 4, 1, 1)
    sg = torch.tensor(std, device=dev).view(1, 4, 1, 1)
    steps = epochs * (n // bs)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=0.05)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, lr, total_steps=steps, pct_start=0.1)
    crit = nn.CrossEntropyLoss(label_smoothing=0.05)
    t0 = time.time()
    net.train()
    for step in range(steps):
        idx = torch.multinomial(w, bs, replacement=True)
        xb = augment(X[idx].float() / 255)
        with torch.autocast(dev, dtype=torch.bfloat16, enabled=dev == "cuda"):
            loss = crit(net(((xb - mu) / sg).contiguous(memory_format=torch.channels_last)), y[idx])
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        sched.step()
        if step % 200 == 0 or step == steps - 1:
            print(f"step {step}/{steps} loss {loss.item():.3f} {time.time() - t0:.0f}s", flush=True)
    net.eval()
    # training-set accuracy without augmentation (sanity)
    with torch.no_grad():
        pr = torch.cat([net((X[i:i + 1024].float() / 255 - mu) / sg).argmax(1) for i in range(0, n, 1024)])
    print("train acc", (pr == y).float().mean().item())
    buf = io.BytesIO()
    torch.save({"state_dict": {k: v.cpu() for k, v in net.state_dict().items()}, "classes": list(CLASSES),
                "side_m": SIDE_M, "out": OUT, "mean": mean, "std": std, "epochs": epochs}, buf)
    return buf.getvalue()


@app.local_entrypoint()
def main(out: str, epochs: int = 20, lr: float = 2e-3, local_data: str = ""):
    # --local-data <dir>: train on this machine (Apple MPS) instead, if no GPU container is available
    b = train.local(epochs=epochs, lr=lr, data=local_data, dev="mps") if local_data else train.remote(epochs=epochs, lr=lr)
    Path(out).write_bytes(b)
    print("->", out, len(b))
