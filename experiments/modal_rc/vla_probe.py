"""Open-loop probe: SmolVLA checkpoint predictions vs recorded expert actions on training demos."""
from __future__ import annotations

import json
import os
from pathlib import Path

from modal_rc.benchmark6 import vla_bench_image
from modal_rc.common import HF_SECRET, WORKSPACE_DIR, app, volume


@app.function(image=vla_bench_image, gpu=["L40S", "A100-40GB", "L4"], volumes={WORKSPACE_DIR: volume},
              secrets=[HF_SECRET], timeout=1800)
def probe(weights_dir: str, n_eps: int = 6, frames: str = "0,40,120,250,400") -> None:
    import numpy as np
    import pyarrow.parquet as pq
    import torch

    os.environ["RC_WEIGHTS_DIR"] = weights_dir
    from modal_rc.point_vla import build_pi07_prompt, overlay_multiview_frames
    from modal_rc.train_vla import _decode_mp4_frames, _read_rgb_jpg
    from modal_rc.vla_policy import VLAPolicy, _hwc_u8_to_chw_f32

    pol = VLAPolicy()
    pol.load()
    root = Path(WORKSPACE_DIR) / "demos" / "pi07_v1"
    eps = json.loads((root / "manifest.json").read_text())["episodes"]
    step = max(1, len(eps) // n_eps)
    tot_p, tot_h, n = 0.0, 0.0, 0
    for ep in eps[::step][:n_eps]:
        tbl = pq.read_table(str(root / ep["parquet_path"])).to_pydict()
        nf = len(tbl["frame_index"])
        vids = {v: _decode_mp4_frames(root / ep["video_paths"][v]) for v in ("wrist", "left", "right")}
        goals = {v: _read_rgb_jpg(root / ep["goal_paths"][v]) for v in ("left", "right")}
        for f in [int(x) for x in frames.split(",")]:
            if f + 16 >= nf:
                continue
            live = {v: vids[v][min(f, len(vids[v]) - 1)] for v in vids}
            ov = overlay_multiview_frames(
                live,
                red_boxes={v: tbl[f"red_box_{v}"][f] for v in live},
                green_boxes={v: tbl[f"green_box_{v}"][f] for v in live},
            )
            prompt = build_pi07_prompt(tbl["instruction"][f], tbl["subtask"][f], 5, False, "fast")
            state = np.asarray(tbl["observation.state"][f], dtype=np.float32)
            frame = {
                **{f"observation.images.{v}": _hwc_u8_to_chw_f32(ov[v]) for v in ov},
                **{f"observation.images.goal_{v}": _hwc_u8_to_chw_f32(goals[v]) for v in goals},
                "observation.state": torch.tensor(state),
                "task": prompt,
            }
            batch = pol.preprocess(frame)
            pol.vla.reset()
            with torch.inference_mode(), torch.amp.autocast(device_type="cuda", dtype=torch.bfloat16):
                pred = pol._predict_action_chunk(batch)[:16]
            gt = np.asarray(tbl["action"][f:f + 16], dtype=np.float64)
            ep_p = float(np.abs(pred[:, :6] - gt[:, :6]).mean())
            ep_h = float(np.abs(state[None, :6] - gt[:, :6]).mean())
            tot_p += ep_p; tot_h += ep_h; n += 1
            print(f"{ep.get('task', ep['parquet_path'])[:40]:40s} f={f:4d} | MAE pred={ep_p:.4f} hold={ep_h:.4f} rad"
                  f" | grip pred={pred[0, 6]:.2f} gt={gt[0, 6]:.2f} | dq_gt16={np.abs(gt[-1, :6] - state[:6]).max():.3f}"
                  f" dq_pred16={np.abs(pred[-1, :6] - state[:6]).max():.3f}", flush=True)
            if n == 1:
                print("  state", np.round(state, 3).tolist(), "\n  pred0", np.round(pred[0], 3).tolist(),
                      "\n  gt0  ", np.round(gt[0], 3).tolist(), "\n  prompt:", prompt[:200], flush=True)
    print(f"MEAN over {n}: pred MAE={tot_p / max(n, 1):.4f} rad, hold-still MAE={tot_h / max(n, 1):.4f} rad")


@app.local_entrypoint()
def probe_main(weights_dir: str = "/workspace/models/smolvla_rc/eval_s3000") -> None:
    probe.remote(weights_dir=weights_dir)
