"""Usage-vs-model diagnosis for a VLA checkpoint: training-pipeline loss/MAE vs runtime pipeline."""
from __future__ import annotations

import os

from modal_rc.benchmark6 import vla_bench_image
from modal_rc.common import HF_SECRET, WORKSPACE_DIR, app, volume


@app.function(image=vla_bench_image, gpu=["H100", "A100-80GB", "L40S"], volumes={WORKSPACE_DIR: volume},
              secrets=[HF_SECRET], timeout=3600)
def diag(weights_dir: str, n: int = 48, seed: int = 0) -> None:
    import numpy as np
    import torch
    from torch.utils.data import default_collate

    os.environ["RC_WEIGHTS_DIR"] = weights_dir
    from modal_rc.train_vla import TrainConfig, _build_datasets, _build_policy_and_processors
    from modal_rc.vla_policy import VLAPolicy

    cfg = TrainConfig(backbone="smolvla", real_ratio=0.0, subtask_dropout=0.0, metadata_dropout=0.0,
                      goal_dropout=0.0, overlay_dropout=0.0)
    sim_ds, _, stats = _build_datasets(cfg)
    rng = np.random.default_rng(seed)
    idxs = rng.choice(len(sim_ds), size=n, replace=False)
    items = [sim_ds[int(i)] for i in idxs]
    print(f"[diag] {len(sim_ds)} sim frames, sampled {n}", flush=True)

    pol = VLAPolicy()
    pol.load()
    dev = pol.device

    # 1) Saved normaliser stats vs stats recomputed from the training data
    for name, proc in (("pre", pol.preprocess), ("post", pol.postprocess)):
        for st in getattr(proc, "steps", []):
            s = getattr(st, "stats", None)
            if s and "action" in s:
                m = np.asarray(s["action"].get("mean")).ravel()
                print(f"[diag] {name}:{type(st).__name__} norm={getattr(st, 'norm_map', '')}", flush=True)
                print(f"   saved action mean {np.round(m, 3).tolist()}  recomputed {np.round(stats['action']['mean'], 3).tolist()}")
                sd = np.asarray(s["action"].get("std")).ravel()
                print(f"   saved action std  {np.round(sd, 3).tolist()}  recomputed {np.round(stats['action']['std'], 3).tolist()}")

    def loss_of(model, pre, label):
        model.eval()
        torch.manual_seed(0)
        tot = []
        for b in range(0, n, 8):
            batch = pre(default_collate(items[b:b + 8]))
            with torch.no_grad(), torch.amp.autocast(device_type="cuda", dtype=torch.bfloat16):
                out = model(batch)
            tot.append(float((out[0] if isinstance(out, tuple) else out).item()))
        print(f"[diag] {label}: flow-matching loss on training batches = {np.mean(tot):.4f}", flush=True)

    def mae_of(model, pre, post, label):
        model.eval()
        ep, eh, e1 = [], [], []
        for it in items:
            frame = {k: v for k, v in it.items() if k.startswith("observation.") or k == "task"}
            batch = pre(frame)
            model.reset()
            with torch.inference_mode(), torch.amp.autocast(device_type="cuda", dtype=torch.bfloat16):
                raw = model.predict_action_chunk(batch)
                out = post(raw)
            pred = (out["action"] if isinstance(out, dict) else out).float().cpu().numpy()
            pred = pred[0] if pred.ndim == 3 else pred
            gt = it["action"].numpy()[:16]
            st = it["observation.state"].numpy()
            ep.append(np.abs(pred[:16, :6] - gt[:, :6]).mean())
            e1.append(np.abs(pred[0, :6] - gt[0, :6]).mean())
            eh.append(np.abs(st[None, :6] - gt[:, :6]).mean())
        print(f"[diag] {label}: MAE16 pred={np.mean(ep):.4f}  MAE first-step={np.mean(e1):.4f}  hold-still={np.mean(eh):.4f} rad",
              flush=True)

    loss_of(pol.vla, pol.preprocess, "checkpoint + runtime processors")
    mae_of(pol.vla, pol.preprocess, pol.postprocess, "checkpoint + runtime processors")

    base, bpre, bpost, _ = _build_policy_and_processors(cfg, stats, dev)
    loss_of(base, bpre, "untrained smolvla_base + training processors")
    mae_of(base, bpre, bpost, "untrained smolvla_base + training processors")
    loss_of(pol.vla, bpre, "checkpoint + freshly built training processors")


@app.local_entrypoint()
def diag_main(weights_dir: str = "/workspace/models/smolvla_rc/eval_s3000") -> None:
    diag.remote(weights_dir=weights_dir)
