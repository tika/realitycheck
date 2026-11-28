"""Part-size classifier on fixed-metric-scale crops (bolt and nut sizes the detector confuses).

Each detection is cropped as a square of SIDE_M metres at the part's depth, centred on its mask, and
resized to OUT pixels, so a part's size in metres is its size in crop pixels. Channels: RGB and the
instance mask. A small CNN (torchvision resnet18, 4 input channels) gives the 13 kit part ids; only the
sizes within the detection's own shape are compared. Training: perception/size_cls_train.py.
Weights: RC_WEIGHTS_DIR/rc_v1/size_cls.pt ({"state_dict", "classes", "side_m", "out", "mean", "std"}).
"""
from __future__ import annotations

import numpy as np

SIDE_M = 0.16       # metres covered by the crop side (an M30 x 100 bolt is 0.12 m long)
OUT = 96            # crop pixels
REST_Z = 0.012      # height of the plane the mask centre is cast onto (shape-independent: no size hint)
# Depths (m) the training views cover (home-pose wrist 0.53-0.70, side cameras 0.40-0.92): a closer look (the
# wrist re-look while approaching) is left to the detector's label.
DEPTH_RANGE = (0.38, 1.0)
CLASSES = ("bolt_m16x50", "bolt_m24x70", "bolt_m30x100", "nut_m12", "nut_m16", "nut_m20", "nut_m24",
           "nut_m30", "nut_m36", "washer_m12", "washer_m16", "washer_m20", "washer_m33")


def crop_depth(centroid, cam, z: float = REST_Z) -> float | None:
    p = cam.to_plane(centroid, z)
    if p is None:
        return None
    d = -float((np.asarray(p) - cam.pos) @ cam.rot[:, 2])
    return d if d > 0.05 else None


def metric_crop(img: np.ndarray, mask: np.ndarray, cam, side_m: float = SIDE_M, out: int = OUT,
                scale: float = 1.0, shift=(0.0, 0.0), depth_range=None) -> np.ndarray | None:
    """(4, out, out) uint8: RGB and mask*255 of a side_m square at the instance's depth, or None (also when
    the depth is outside `depth_range`). `scale` and `shift` (crop pixels) are training-time jitter."""
    import cv2
    ys, xs = np.nonzero(mask)
    if len(xs) < 8:
        return None
    cen = np.array([xs.mean(), ys.mean()])
    depth = crop_depth(cen, cam)
    if depth is None or (depth_range is not None and not depth_range[0] <= depth <= depth_range[1]):
        return None
    side_px = side_m * cam.f / depth
    s = out / side_px * scale
    M = np.array([[s, 0, out / 2 - s * cen[0] + shift[0]], [0, s, out / 2 - s * cen[1] + shift[1]]], np.float32)
    interp = cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR
    rgb = cv2.warpAffine(np.ascontiguousarray(img), M, (out, out), flags=interp, borderMode=cv2.BORDER_CONSTANT)
    m = cv2.warpAffine(mask.astype(np.uint8) * 255, M, (out, out), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return np.concatenate([rgb.transpose(2, 0, 1), m[None]], 0)


def build_net(n_classes: int = len(CLASSES)):
    import torch.nn as nn
    import torchvision
    net = torchvision.models.resnet18(weights=None)
    net.conv1 = nn.Conv2d(4, 64, 7, 2, 3, bias=False)
    net.maxpool = nn.Identity()     # keep 6x6 final features at 96 px: sizes differ by a few pixels
    net.fc = nn.Linear(net.fc.in_features, n_classes)
    return net


class SizeClassifier:
    def __init__(self, path: str, device: str | None = None):
        import torch
        ck = torch.load(path, map_location="cpu", weights_only=False)
        self.classes = tuple(ck["classes"])
        self.side_m, self.out = float(ck["side_m"]), int(ck["out"])
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.net = build_net(len(self.classes))
        self.net.load_state_dict(ck["state_dict"])
        self.net.eval().to(self.device)
        self.mean = torch.tensor(ck["mean"], dtype=torch.float32).view(1, 4, 1, 1).to(self.device)
        self.std = torch.tensor(ck["std"], dtype=torch.float32).view(1, 4, 1, 1).to(self.device)

    def crop(self, img, mask, cam):
        return metric_crop(img, mask, cam, self.side_m, self.out, depth_range=DEPTH_RANGE)

    def probs(self, crops: list[np.ndarray]) -> np.ndarray:
        """(N, n_classes) softmax over the kit part ids for (4, out, out) uint8 crops."""
        import torch
        if not crops:
            return np.zeros((0, len(self.classes)))
        x = torch.from_numpy(np.stack(crops)).to(self.device).float() / 255
        with torch.no_grad():
            p = torch.softmax(self.net((x - self.mean) / self.std), 1)
        return p.cpu().numpy()

    def within_shape(self, p: np.ndarray, part_id: str) -> tuple[str, float]:
        """Best size of the detection's own shape and its probability renormalised within that shape."""
        shape = part_id.split("_")[0]
        idx = [i for i, c in enumerate(self.classes) if c.startswith(shape + "_")]
        q = p[idx] / max(float(p[idx].sum()), 1e-9)
        j = int(np.argmax(q))
        return self.classes[idx[j]], float(q[j])
