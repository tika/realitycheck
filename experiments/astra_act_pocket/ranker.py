"""Learn to distinguish the M36 nut from similar parts, shadows and the gripper."""

import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from torch.nn import functional as F

from .vision import NutVision, PartScore, channel, region


def train(root, source, target):
    torch.set_num_threads(2)
    torch.manual_seed(140)
    rng = np.random.default_rng(140)
    model = NutVision(source)
    x = []
    y = []
    files = sorted((root / "train").glob("*.npz"))
    for i in rng.permutation(len(files))[:450]:
        f = files[i]
        with np.load(f) as z:
            gt = z["px"][0]
        im = channel(cv2.imread(str(f.with_suffix(".jpg"))))
        candidates = model.peaks(im)
        for _ in range(4):
            x.append(region(im, gt + rng.uniform(-3, 3, 2), 39))
            y.append(1.0)
        for uv, _ in candidates:
            err = np.linalg.norm(uv - gt)
            if err < 6 or err > 17:
                x.append(region(im, uv, 39))
                y.append(float(err < 6))
    x = torch.from_numpy(np.stack(x)).float()[:, None] / 128 - 1
    y = torch.tensor(y)[:, None]
    net = PartScore()
    opt = torch.optim.AdamW(net.parameters(), lr=0.001)
    for step in range(600):
        ids = rng.integers(len(x), size=64)
        pred = net(x[ids] * torch.empty(64, 1, 1, 1).uniform_(0.9, 1.1))
        loss = F.binary_cross_entropy_with_logits(pred, y[ids])
        opt.zero_grad()
        loss.backward()
        opt.step()
    model.ck["discriminator"] = net.state_dict()
    torch.save(model.ck, target)


if __name__ == "__main__":
    train(*(Path(v) for v in sys.argv[1:]))
