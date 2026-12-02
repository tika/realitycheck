"""Train the keypoint model on Modal from the shards gen.py writes.

    modal volume create rc-perception
    modal volume put rc-perception runs/perception-data /data
    modal run experiments/perception/train_modal.py --epochs 14

Writes /out/<run>/keypoints.safetensors and metrics.json to the volume, and prints the metrics.
Fetch the weights with: modal volume get rc-perception /out/<run> runs/perception-out
"""

from __future__ import annotations

import json
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
app = modal.App("rc-perception-train")
volume = modal.Volume.from_name("rc-perception", create_if_missing=True)
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.8.0", "torchvision==0.23.0", "numpy", "pillow", "safetensors")
    .add_local_file(str(HERE / "model.py"), "/root/model.py")
)

CAMERA = "right"
SIGMA_CELLS = 1.6          # width of the target blob, in heatmap cells
FOUND = 0.3                # a peak above this counts as "the model says it is there"
CLOSE_PX = 5.0             # and within this many pixels of the truth counts as right
HELD_OUT_FRACTION = 0.08   # of shards, by seed range, never trained on


@app.function(image=image, gpu="L40S", volumes={"/vol": volume}, timeout=3 * 3600, cpu=8, memory=32768)
def train(epochs: int = 14, batch: int = 24, lr: float = 1e-4, run: str = "v2") -> dict:
    import io
    import math
    import random
    import sys
    import time

    import numpy as np
    import torch
    from PIL import Image
    from safetensors.torch import save_file

    sys.path.insert(0, "/root")
    from model import HEIGHT, WIDTH, KeypointNet, decode, pixel_to_cell

    torch.manual_seed(0)
    random.seed(0)
    shards = sorted(Path("/vol/data").rglob("*.npz"))
    if not shards:
        raise RuntimeError("no shards under /vol/data: run `modal volume put rc-perception <folder> /data` first")
    channels: list[str] = []
    jpegs, labels, shard_of = [], [], []
    for index, path in enumerate(shards):
        data = np.load(path, allow_pickle=False)   # shards hold plain arrays only (see gen.pack)
        channels = [str(c) for c in data["channels"]]
        blob, offsets = data[f"jpeg_{CAMERA}_bytes"], data[f"jpeg_{CAMERA}_offsets"]
        for k, text in enumerate(data["labels"]):
            jpegs.append(blob[offsets[k]:offsets[k + 1]].tobytes())
            labels.append(json.loads(str(text)))
            shard_of.append(index)
    held = set(random.Random(0).sample(range(len(shards)), max(2, round(len(shards) * HELD_OUT_FRACTION))))
    train_ids = [i for i, s in enumerate(shard_of) if s not in held]
    test_ids = [i for i, s in enumerate(shard_of) if s in held]
    print(f"{len(shards)} shards, {len(train_ids)} train frames, {len(test_ids)} held-out frames, {len(channels)} channels", flush=True)

    def truth(label: dict) -> tuple[np.ndarray, np.ndarray]:
        """(pixel uv per channel, visible flag per channel); invisible or absent channels are flagged off."""
        uv, seen = np.zeros((len(channels), 2), np.float32), np.zeros(len(channels), bool)
        for c, name in enumerate(channels):
            mark = label["keypoints"].get(name, {}).get(CAMERA)
            if mark and mark["visible"]:
                uv[c], seen[c] = mark["uv"], True
        return uv, seen

    class Frames(torch.utils.data.Dataset):
        def __init__(self, ids: list[int], augment: bool) -> None:
            self.ids, self.augment = ids, augment

        def __len__(self) -> int:
            return len(self.ids)

        def __getitem__(self, item: int):
            index = self.ids[item]
            with Image.open(io.BytesIO(jpegs[index])) as frame:
                pixels = np.asarray(frame.convert("RGB"), dtype=np.float32) / 255.0
            uv, seen = truth(labels[index])
            if self.augment:
                # shift the frame a few pixels (edge-padded) and nudge brightness, contrast and colour balance
                dx, dy = random.randint(-10, 10), random.randint(-8, 8)
                pixels = np.roll(pixels, (dy, dx), axis=(0, 1))
                uv = uv + np.array([dx, dy], np.float32)
                seen = seen & (uv[:, 0] >= 0) & (uv[:, 0] < WIDTH) & (uv[:, 1] >= 0) & (uv[:, 1] < HEIGHT)
                gain = np.random.uniform(0.8, 1.2) * np.random.uniform(0.92, 1.08, size=3).astype(np.float32)
                pixels = np.clip((pixels - 0.5) * np.random.uniform(0.85, 1.15) + 0.5, 0, 1) * gain
                pixels = np.clip(pixels, 0, 1).astype(np.float32)
            return torch.from_numpy(np.ascontiguousarray(pixels.transpose(2, 0, 1))), torch.from_numpy(uv), torch.from_numpy(seen)

    loader = torch.utils.data.DataLoader(Frames(train_ids, True), batch_size=batch, shuffle=True, num_workers=8,
                                         drop_last=True, persistent_workers=True)
    tester = torch.utils.data.DataLoader(Frames(test_ids, False), batch_size=batch, num_workers=4)

    device = "cuda"
    net = KeypointNet(len(channels), pretrained=True).to(device).to(memory_format=torch.channels_last)
    optimiser = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-4)
    steps = epochs * len(loader)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, max_lr=lr, total_steps=steps, pct_start=0.05)
    scaler = torch.amp.GradScaler("cuda")

    def targets(uv: torch.Tensor, seen: torch.Tensor, shape: tuple[int, int]) -> torch.Tensor:
        h, w = shape
        cells = pixel_to_cell(uv)                                              # (N, C, 2)
        ys = torch.arange(h, device=uv.device).view(1, 1, h, 1)
        xs = torch.arange(w, device=uv.device).view(1, 1, 1, w)
        d2 = (xs - cells[..., 0, None, None]) ** 2 + (ys - cells[..., 1, None, None]) ** 2
        return torch.exp(-d2 / (2 * SIGMA_CELLS ** 2)) * seen[..., None, None]

    def focal(logits: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
        """CenterNet's penalty-reduced focal loss: cells near a true point are punished less for firing."""
        prob = logits.sigmoid().clamp(1e-5, 1 - 1e-5)
        positive = target > 0.98
        pos = -((1 - prob) ** 2 * prob.log())[positive].sum()
        neg = -((1 - target) ** 4 * prob ** 2 * (1 - prob).log())[~positive].sum()
        return (pos + neg) / positive.sum().clamp_min(1)

    def evaluate() -> dict:
        net.eval()
        per_channel = {name: {"present": 0, "found": 0, "right": 0, "error_px": [], "absent": 0, "false_alarm": 0}
                       for name in channels}
        with torch.no_grad():
            for frames, uv, seen in tester:
                frames = frames.to(device, non_blocking=True).to(memory_format=torch.channels_last)
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    logits = net(frames)
                pixels, scores = decode(logits.float())
                pixels, scores = pixels.cpu(), scores.cpu()
                error = (pixels - uv).norm(dim=-1)
                for c, name in enumerate(channels):
                    stats = per_channel[name]
                    there = seen[:, c]
                    fired = scores[:, c] > FOUND
                    stats["present"] += int(there.sum())
                    stats["found"] += int((there & fired).sum())
                    stats["right"] += int((there & fired & (error[:, c] < CLOSE_PX)).sum())
                    stats["error_px"] += error[:, c][there & fired].tolist()
                    stats["absent"] += int((~there).sum())
                    stats["false_alarm"] += int((~there & fired).sum())
        report = {}
        for name, s in per_channel.items():
            errors = sorted(s["error_px"])
            report[name] = {
                "present": s["present"],
                "right_within_5px": round(s["right"] / s["present"], 4) if s["present"] else None,
                "found": round(s["found"] / s["present"], 4) if s["present"] else None,
                "median_error_px": round(errors[len(errors) // 2], 2) if errors else None,
                "p95_error_px": round(errors[min(len(errors) - 1, math.floor(len(errors) * 0.95))], 2) if errors else None,
                "false_alarm_when_absent": round(s["false_alarm"] / s["absent"], 4) if s["absent"] else None,
            }
        net.train()
        return report

    out = Path("/vol/out") / run
    out.mkdir(parents=True, exist_ok=True)
    started, step = time.monotonic(), 0
    history, best, best_report = [], -1.0, {}
    for epoch in range(epochs):
        running = 0.0
        for frames, uv, seen in loader:
            frames = frames.to(device, non_blocking=True).to(memory_format=torch.channels_last)
            uv, seen = uv.to(device), seen.to(device)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                logits = net(frames)
            loss = focal(logits.float(), targets(uv, seen, logits.shape[-2:]))
            optimiser.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.unscale_(optimiser)
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)   # run v1 blew up in epoch 3 without this
            scaler.step(optimiser)
            scaler.update()
            schedule.step()
            running += float(loss)
            step += 1
        report = evaluate()
        scored = [r["right_within_5px"] for r in report.values() if r["right_within_5px"] is not None]
        mean_right = sum(scored) / len(scored)
        history.append({"epoch": epoch + 1, "loss": round(running / len(loader), 4), "mean_right_within_5px": round(mean_right, 4)})
        kept = ""
        if mean_right > best:   # keep the best epoch, not the last: a late wobble must not cost the good weights
            best, best_report = mean_right, report
            save_file({k: v.detach().float().cpu().contiguous() for k, v in net.state_dict().items()}, str(out / "keypoints.safetensors"))
            kept = "  (saved)"
        print(f"epoch {epoch + 1}/{epochs}  loss {running / len(loader):.4f}  right within 5 px {mean_right:.3f}  "
              f"{time.monotonic() - started:.0f} s{kept}", flush=True)

    metrics = {"run": run, "camera": CAMERA, "channels": channels, "train_frames": len(train_ids), "held_out_frames": len(test_ids),
               "held_out_shards": sorted(str(shards[i].name) for i in held), "epochs": epochs, "lr": lr, "history": history,
               "best_mean_right_within_5px": round(best, 4), "per_channel": best_report, "seconds": round(time.monotonic() - started)}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    volume.commit()
    return metrics


@app.local_entrypoint()
def main(epochs: int = 14, batch: int = 24, lr: float = 1e-4, run: str = "v2") -> None:
    metrics = train.remote(epochs=epochs, batch=batch, lr=lr, run=run)
    print(json.dumps({k: metrics[k] for k in ("run", "train_frames", "held_out_frames", "best_mean_right_within_5px", "seconds")}))
    for name, row in metrics["per_channel"].items():
        print(f"{name:22s} present {row['present']:5d}  right<5px {row['right_within_5px']}  median {row['median_error_px']} px  "
              f"p95 {row['p95_error_px']} px  false alarm {row['false_alarm_when_absent']}")
