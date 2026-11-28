"""Keypoint heatmap model for the side-camera frames: torch and torchvision only.

One 640x360 frame in; one heatmap per keypoint out (bolt heads and tips, nut and washer centres,
fixture holes, hex pockets and tray). Everything here loads in the judged image as it is: no
package outside torch and torchvision, and weights come from a safetensors file.
"""

from __future__ import annotations

import torch
import torch.nn.functional as F
import torchvision
from torch import nn

WIDTH, HEIGHT = 640, 360
INPUT_SCALE = 1.5            # frames are enlarged before the network: the smallest bolt is about 25 px long
STRIDE = 4                   # heatmap cells are STRIDE network-input pixels wide
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


class KeypointNet(nn.Module):
    """ResNet-34 trunk with a small top-down decoder; heatmap logits at 1/4 of the enlarged input."""

    def __init__(self, channels: int, pretrained: bool = False) -> None:
        super().__init__()
        trunk = torchvision.models.resnet34(weights="IMAGENET1K_V1" if pretrained else None)
        self.stem = nn.Sequential(trunk.conv1, trunk.bn1, trunk.relu, trunk.maxpool)
        self.layers = nn.ModuleList([trunk.layer1, trunk.layer2, trunk.layer3, trunk.layer4])
        widths, dim = (64, 128, 256, 512), 128
        self.lateral = nn.ModuleList([nn.Conv2d(width, dim, 1) for width in widths])
        self.smooth = nn.Sequential(nn.Conv2d(dim, dim, 3, padding=1), nn.BatchNorm2d(dim), nn.ReLU(inplace=True))
        self.head = nn.Sequential(nn.Conv2d(dim, dim, 3, padding=1), nn.ReLU(inplace=True), nn.Conv2d(dim, channels, 1))
        nn.init.constant_(self.head[-1].bias, -4.0)   # start by predicting "nothing here" everywhere
        self.register_buffer("mean", torch.tensor(MEAN).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(STD).view(1, 3, 1, 1))

    def forward(self, frames: torch.Tensor) -> torch.Tensor:
        """frames: (N, 3, 360, 640) in 0..1. Returns heatmap logits (N, channels, h, w)."""
        x = F.interpolate(frames, scale_factor=INPUT_SCALE, mode="bilinear", align_corners=False)
        x = self.stem((x - self.mean) / self.std)
        features = []
        for layer in self.layers:
            x = layer(x)
            features.append(x)
        top = self.lateral[3](features[3])
        for level in (2, 1, 0):
            top = self.lateral[level](features[level]) + F.interpolate(top, size=features[level].shape[-2:], mode="nearest")
        return self.head(self.smooth(top))


def cell_to_pixel(cells: torch.Tensor) -> torch.Tensor:
    """Heatmap cell coordinates (x, y) -> pixel coordinates in the original 640x360 frame."""
    return (cells + 0.5) * STRIDE / INPUT_SCALE - 0.5


def pixel_to_cell(pixels: torch.Tensor) -> torch.Tensor:
    return (pixels + 0.5) * INPUT_SCALE / STRIDE - 0.5


@torch.no_grad()
def decode(logits: torch.Tensor, window: int = 2) -> tuple[torch.Tensor, torch.Tensor]:
    """Best location per channel.

    Returns (pixels (N, C, 2) as u, v in the original frame, scores (N, C) in 0..1). The location is the
    probability-weighted centre of the cells around the peak, which is finer than one cell.
    """
    probs = logits.sigmoid()
    n, c, h, w = probs.shape
    scores, flat = probs.flatten(2).max(dim=2)
    peak_y, peak_x = flat // w, flat % w
    offsets = torch.arange(-window, window + 1, device=logits.device)
    ys = (peak_y.unsqueeze(-1) + offsets).clamp(0, h - 1)                 # (N, C, k)
    xs = (peak_x.unsqueeze(-1) + offsets).clamp(0, w - 1)
    rows = probs.gather(2, ys.unsqueeze(-1).expand(n, c, len(offsets), w))  # (N, C, k, w)
    patch = rows.gather(3, xs.unsqueeze(2).expand(n, c, len(offsets), len(offsets)))
    weight = patch / patch.sum(dim=(2, 3), keepdim=True).clamp_min(1e-9)
    cell_x = (weight.sum(dim=2) * xs).sum(dim=2)
    cell_y = (weight.sum(dim=3) * ys).sum(dim=2)
    return cell_to_pixel(torch.stack((cell_x, cell_y), dim=-1)), scores
