"""GPU Weight-Space Programming (WSP) Harness for fine-tuned VLAs (SmolVLA / pi0.5).

Implements the diagnose -> write -> verify loop from:
- Geeksongs/Weight-Space-Programming-VLA (output-projection bias edits on SmolVLA)
- arXiv:2611.31715 "Sparks of Weight-Space Programming for Robot Foundation Models"
  (repurposing near-silent neurons in the action expert to trigger corrective motions
   on recurring stuck/failure states without gradient updates or new data)

Runs on Modal GPU (L4/A10G) inside the exact judged `rc-policy:v13` image.
"""
from __future__ import annotations

import base64
import io
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

import modal
import numpy as np

from modal_rc.common import HF_SECRET, ROOT, WORKSPACE_DIR, app, volume
from modal_rc.train_vla import vla_image

# Add rc_engine onto the judged vla_image so WSP runs live MuJoCo rollouts + hooks on GPU
wsp_image = vla_image.add_local_dir(
    str(ROOT / "engine" / "rc_engine"), remote_path="/opt/rc/rc_engine"
)

WSP_DIR = Path(WORKSPACE_DIR) / "wsp"


def _encode_jpeg_b64(rgb: np.ndarray, quality: int = 90) -> str:
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _find_action_out_proj(model: Any) -> tuple[str, Any] | None:
    """Locate the final linear projection to action space (e.g. action_out_proj)."""
    import torch.nn as nn

    for name, mod in model.named_modules():
        if isinstance(mod, nn.Linear) and ("action_out_proj" in name or name.endswith("action_out")):
            return name, mod
    return None


def _find_expert_mlp_down(model: Any) -> tuple[str, Any] | None:
    """Locate the last MLP down_proj in the action expert for near-silent neuron edits."""
    import torch.nn as nn

    candidates = []
    for name, mod in model.named_modules():
        if isinstance(mod, nn.Linear) and ("expert" in name or "action" in name) and "down_proj" in name:
            candidates.append((name, mod))
    return candidates[-1] if candidates else None


@app.function(
    image=wsp_image,
    gpu="L4",
    volumes={WORKSPACE_DIR: volume},
    secrets=[HF_SECRET],
    timeout=1800,
)
def wsp_diagnose_remote(
    weights_dir: str,
    tasks: list[str],
    seeds: list[int],
    max_steps: int = 400,
    run_name: str = "diag_v1",
) -> dict[str, Any]:
    """Roll out VLAPolicy with forward hooks on action_out_proj + expert MLP down_proj.
    Logs recurring stuck states, near-silent neuron indices, and mean VLA-vs-Expert action residual."""
    import torch
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TabletopEnv
    from modal_rc.expert import PrivilegedExpert
    from modal_rc.vla_policy import VLAPolicy

    # Stage a clean self-contained bundle (yolo/best.pt + smolvla/ + paligemma_tokenizer/) if needed
    wroot = Path(weights_dir)
    if not (wroot / "yolo" / "best.pt").is_file() and not (wroot / "best.pt").is_file():
        staged = Path("/tmp/vla_eval_bundle")
        if staged.exists():
            shutil.rmtree(staged)
        (staged / "yolo").mkdir(parents=True, exist_ok=True)
        shutil.copy2(
            f"{WORKSPACE_DIR}/models/rc_yolo_seg/rc_yolo11s_seg/weights/best.pt",
            staged / "yolo" / "best.pt",
        )
        shutil.copytree(wroot, staged / "smolvla")
        tok_src = wroot.parent / "paligemma_tokenizer"
        if tok_src.is_dir():
            shutil.copytree(tok_src, staged / "paligemma_tokenizer")
        weights_dir = str(staged)

    os.environ["RC_WEIGHTS_DIR"] = weights_dir
    policy = VLAPolicy()
    policy.load()

    vla = policy.vla
    out_proj = _find_action_out_proj(vla)
    mlp_down = _find_expert_mlp_down(vla)

    # Activation collectors on the action expert's last MLP down_proj input
    act_ok: list[np.ndarray] = []
    act_stuck: list[np.ndarray] = []
    current_is_stuck = {"flag": False}
    hook_handles = []

    if mlp_down is not None:
        _, down_mod = mlp_down

        def _hook(_mod, inp, _out):
            x = inp[0].detach().float().mean(dim=tuple(range(inp[0].ndim - 1))).cpu().numpy()
            if current_is_stuck["flag"]:
                act_stuck.append(x)
            else:
                act_ok.append(x)

        hook_handles.append(down_mod.register_forward_hook(_hook))

    residuals_stuck: list[np.ndarray] = []
    residuals_all: list[np.ndarray] = []
    ep_rows: list[dict[str, Any]] = []

    try:
        for task_id in tasks:
            env = TabletopEnv(task_id)
            expert = PrivilegedExpert()
            try:
                for seed in seeds:
                    raw = env.reset(seed)
                    expert.reset(env)
                    goal_views = env.episode_goal.frames()
                    goal_b64 = {k: _encode_jpeg_b64(v) for k, v in goal_views.items()}
                    ep_id = f"{task_id}-s{seed}"
                    steps = 0
                    done = False
                    still_streak = 0
                    stuck_steps = 0
                    last_res = None

                    while steps < max_steps and not done:
                        obs = {
                            "schema_version": 3,
                            "episode_id": ep_id,
                            "step": steps,
                            "task_id": task_id,
                            "instruction": env.episode.instruction if env.episode else env.task.instruction,
                            "images": {k: _encode_jpeg_b64(v) for k, v in raw.images.items()},
                            "goal": goal_b64,
                            "proprio": {
                                "joint_pos": [float(x) for x in raw.joint_pos],
                                "joint_vel": [float(x) for x in raw.joint_vel],
                                "gripper": float(raw.gripper),
                                "ee_pos": [float(x) for x in raw.ee_pos],
                                "ee_quat": [float(x) for x in raw.ee_quat],
                            },
                        }
                        v_norm = float(np.linalg.norm(raw.joint_vel))
                        still_streak = still_streak + 1 if v_norm < 0.015 else 0
                        is_stuck = still_streak >= 16 and (not env.last_eval or env.last_eval.goals_met < len(env.last_eval.goals))
                        current_is_stuck["flag"] = is_stuck
                        if is_stuck:
                            stuck_steps += 1

                        # Compare VLA action vs PrivilegedExpert target delta
                        exp_act = expert.act(env, raw)
                        exp_vec = np.array([*exp_act.values, exp_act.gripper], dtype=np.float32)

                        action = policy.act(obs)
                        actions = action["actions"] if action.get("type") == "action_chunk" else [action]
                        vla_vec = np.array([*actions[0]["values"], actions[0]["gripper"]], dtype=np.float32)
                        res_vec = exp_vec - vla_vec
                        residuals_all.append(res_vec)
                        if is_stuck:
                            residuals_stuck.append(res_vec)

                        for item in actions:
                            if steps >= max_steps or done:
                                break
                            r = env.step(JointDelta(tuple(float(v) for v in item["values"]), float(item["gripper"])))
                            last_res = r
                            raw = r.obs
                            done = bool(r.done)
                            steps += 1

                    ep_rows.append(
                        {
                            "task_id": task_id,
                            "seed": seed,
                            "success": bool(last_res.success) if last_res else False,
                            "score": round(float(last_res.score), 2) if last_res else 0.0,
                            "steps": steps,
                            "stuck_steps": stuck_steps,
                        }
                    )
            finally:
                env.close()
    finally:
        for h in hook_handles:
            h.remove()

    # Identify near-silent neurons (lowest 95th-percentile |activation| on normal steps)
    silent_neurons: list[int] = []
    if act_ok:
        A_ok = np.stack(act_ok, axis=0)
        p95 = np.percentile(np.abs(A_ok), 95, axis=0)
        silent_neurons = [int(i) for i in np.argsort(p95)[:16]]

    mean_res_all = np.mean(residuals_all, axis=0).tolist() if residuals_all else [0.0] * 7
    mean_res_stuck = np.mean(residuals_stuck, axis=0).tolist() if residuals_stuck else mean_res_all

    out_dir = WSP_DIR / run_name
    out_dir.mkdir(parents=True, exist_ok=True)
    # Save probe arrays for closed-form silent-neuron weight synthesis
    if act_ok and act_stuck:
        np.savez(
            str(out_dir / "activations.npz"),
            act_ok=np.stack(act_ok, axis=0),
            act_stuck=np.stack(act_stuck, axis=0),
            mean_res_stuck=np.asarray(mean_res_stuck, dtype=np.float32),
            silent_neurons=np.asarray(silent_neurons, dtype=np.int64),
        )

    report = {
        "weights_dir": weights_dir,
        "action_out_proj": out_proj[0] if out_proj else None,
        "expert_mlp_down": mlp_down[0] if mlp_down else None,
        "silent_neurons_top16": silent_neurons,
        "mean_residual_all_7d": [round(float(x), 5) for x in mean_res_all],
        "mean_residual_stuck_7d": [round(float(x), 5) for x in mean_res_stuck],
        "episodes": ep_rows,
    }
    (out_dir / "diagnose.json").write_text(json.dumps(report, indent=2))
    volume.commit()
    return report


@app.function(
    image=wsp_image,
    gpu="L4",
    volumes={WORKSPACE_DIR: volume},
    secrets=[HF_SECRET],
    timeout=1800,
)
def wsp_patch_and_verify_remote(
    src_weights_dir: str,
    out_weights_dir: str,
    bias_delta_7d: list[float],
    tasks: list[str],
    seeds: list[int],
    max_steps: int = 600,
) -> dict[str, Any]:
    """Apply a surgical bias edit to action_out_proj.bias (0 gradient steps), save a patched
    safetensors copy, and run a 3-way A/B/C verification: Original vs Edited vs Reversed."""
    import torch
    from safetensors.torch import load_file, save_file
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import TabletopEnv
    from modal_rc.vla_policy import VLAPolicy

    src = Path(src_weights_dir)
    dst = Path(out_weights_dir)
    rev_dst = Path(out_weights_dir + "_reversed")

    def _write_patched_copy(target: Path, sign: float) -> str:
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(src, target)
        # Find model.safetensors inside pi05/ or root
        st_candidates = list(target.rglob("model.safetensors"))
        if not st_candidates:
            raise FileNotFoundError(f"No model.safetensors found under {target}")
        st_path = st_candidates[0]
        tensors = load_file(str(st_path))
        bias_key = next((k for k in tensors if "action_out_proj.bias" in k), None)
        if bias_key is None:
            raise KeyError(f"No action_out_proj.bias tensor in {st_path}")
        delta = torch.tensor(bias_delta_7d, dtype=tensors[bias_key].dtype) * sign
        if tensors[bias_key].numel() >= 7:
            patched = tensors[bias_key].clone()
            patched[:7] = patched[:7] + delta
            tensors[bias_key] = patched
        save_file(tensors, str(st_path))
        np.savez(str(target / "edit.npz"), key=bias_key, delta=(np.asarray(bias_delta_7d) * sign))
        return bias_key

    bias_key = _write_patched_copy(dst, +1.0)
    _write_patched_copy(rev_dst, -1.0)

    def _eval_dir(wdir: str) -> dict[str, Any]:
        os.environ["RC_WEIGHTS_DIR"] = wdir
        pol = VLAPolicy()
        pol.load()
        scores = []
        ok_count = 0
        for tid in tasks:
            env = TabletopEnv(tid)
            try:
                for seed in seeds:
                    raw = env.reset(seed)
                    g_b64 = {k: _encode_jpeg_b64(v) for k, v in env.episode_goal.frames().items()}
                    steps = 0
                    done = False
                    last_res = None
                    while steps < max_steps and not done:
                        obs = {
                            "schema_version": 3,
                            "episode_id": f"{tid}-s{seed}",
                            "step": steps,
                            "task_id": tid,
                            "instruction": env.episode.instruction if env.episode else env.task.instruction,
                            "images": {k: _encode_jpeg_b64(v) for k, v in raw.images.items()},
                            "goal": g_b64,
                            "proprio": {
                                "joint_pos": [float(x) for x in raw.joint_pos],
                                "joint_vel": [float(x) for x in raw.joint_vel],
                                "gripper": float(raw.gripper),
                                "ee_pos": [float(x) for x in raw.ee_pos],
                                "ee_quat": [float(x) for x in raw.ee_quat],
                            },
                        }
                        act = pol.act(obs)
                        acts = act["actions"] if act.get("type") == "action_chunk" else [act]
                        for item in acts:
                            if steps >= max_steps or done:
                                break
                            r = env.step(JointDelta(tuple(float(v) for v in item["values"]), float(item["gripper"])))
                            last_res = r
                            raw = r.obs
                            done = bool(r.done)
                            steps += 1
                    scores.append(float(last_res.score) if last_res else 0.0)
                    ok_count += int(bool(last_res.success) if last_res else False)
            finally:
                env.close()
        return {"successes": f"{ok_count}/{len(scores)}", "mean_score": round(sum(scores) / max(1, len(scores)), 2)}

    res_orig = _eval_dir(str(src))
    res_edit = _eval_dir(str(dst))
    res_rev = _eval_dir(str(rev_dst))
    volume.commit()
    return {
        "bias_key": bias_key,
        "bias_delta_7d": bias_delta_7d,
        "original": res_orig,
        "edited": res_edit,
        "reversed_control": res_rev,
        "patched_weights_dir": str(dst),
    }


@app.local_entrypoint()
def wsp_diagnose_main(
    weights_dir: str = "/workspace/models/smolvla_rc",
    tasks: str = "bolt_to_tray,bolt_and_nut_to_fixture",
    seeds: str = "200,201,202,203",
    run_name: str = "diag_smolvla_v1",
) -> None:
    res = wsp_diagnose_remote.remote(
        weights_dir=weights_dir,
        tasks=[t.strip() for t in tasks.split(",") if t.strip()],
        seeds=[int(s.strip()) for s in seeds.split(",") if s.strip()],
        run_name=run_name,
    )
    print(json.dumps(res, indent=2))


@app.local_entrypoint()
def wsp_patch_main(
    src_weights_dir: str = "/workspace/models/smolvla_rc",
    out_weights_dir: str = "/workspace/models/smolvla_rc_wsp",
    bias_delta: str = "0,0,0,0,0,0,0",
    tasks: str = "bolt_to_tray,bolt_and_nut_to_fixture",
    seeds: str = "210,211,212,213",
) -> None:
    delta = [float(x.strip()) for x in bias_delta.split(",")]
    res = wsp_patch_and_verify_remote.remote(
        src_weights_dir=src_weights_dir,
        out_weights_dir=out_weights_dir,
        bias_delta_7d=delta,
        tasks=[t.strip() for t in tasks.split(",") if t.strip()],
        seeds=[int(s.strip()) for s in seeds.split(",") if s.strip()],
    )
    print(json.dumps(res, indent=2))
