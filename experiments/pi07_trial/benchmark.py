"""Cross-embodiment transfer of Hanbin's public low-level action expert."""

import base64
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import sentencepiece as spm
import torch
from rc_engine.embodiment import HOME_Q
from rc_engine.schema import JointDelta, encode_obs
from rc_engine.tasks.tabletop import TabletopEnv
from safetensors.torch import load_file

CACHE = Path("/cache")
# R1Pro shoulder pair, elbow, and three wrist axes. Omit upper-arm twist.
JOINTS = np.array([0, 1, 3, 4, 5, 6])
STATE = 16 + JOINTS
ACTION = 15 + JOINTS
HOME = np.asarray(HOME_Q)


class Tokenizer:
    def __init__(self):
        self.sp = spm.SentencePieceProcessor(model_file=str(CACHE / "tokenizer.model"))

    def __call__(self, texts, max_length, **kwargs):
        assert len(texts) == 1
        ids = [self.sp.bos_id(), *self.sp.encode(texts[0])]
        if len(ids) > max_length:
            raise ValueError("Prompt exceeds the checkpoint context")
        tensor = torch.tensor([ids], dtype=torch.long)
        return {"input_ids": tensor, "attention_mask": torch.ones_like(tensor)}


def decode_views(views):
    frames = []
    for role in ("left", "right", "wrist"):
        jpg = np.frombuffer(base64.b64decode(views[role]), dtype=np.uint8)
        bgr = cv2.imdecode(jpg, cv2.IMREAD_COLOR)
        if bgr is None or bgr.std() < 1:
            raise RuntimeError(f"Missing or blank camera image: {role}")
        frames.append(
            cv2.cvtColor(
                cv2.resize(bgr, (224, 224), interpolation=cv2.INTER_AREA),
                cv2.COLOR_BGR2RGB,
            )
        )
    return torch.from_numpy(np.stack(frames)[None])


def load_controller():
    sys.path.insert(0, str(CACHE))
    import models

    models.PI05_WEIGHTS = str(CACHE / "base/model.safetensors")
    models.load_tokenizer = Tokenizer
    policy = models.LLPolicy(torch.device("cuda:0")).eval()
    weights = load_file(str(CACHE / "expert/model.safetensors"))
    assert len(weights) == 208
    missing, unexpected = policy.model.load_state_dict(weights, strict=False)
    assert not unexpected and all(
        "paligemma_with_expert.paligemma." in k for k in missing
    ), missing[:5]
    stats = json.loads((CACHE / "expert/stats.json").read_text())
    return policy, {
        group: {
            key: np.array(val) for key, val in values.items() if isinstance(val, list)
        }
        for group, values in stats.items()
        if isinstance(values, dict)
    }


def episode(policy, stats, task, seed):
    env = TabletopEnv(task)
    env.render = False
    try:
        raw = env.reset(seed)
        command = HOME.copy()
        ss, aa = stats["state"], stats["action"]
        center = ss["mean"].copy()
        generator = torch.Generator(device="cuda:0").manual_seed(2718 + seed)
        goals = None
        times = []
        contacted = set()
        effective_goals = set()
        max_travel = 0.0
        first_chunk = None
        while True:
            env.render = True
            raw = env._obs()
            env.render = False
            obs = encode_obs(env.spec, env.step_count, raw, jpeg_quality=90)
            start = time.perf_counter()
            images = decode_views(obs["images"])
            if goals is None:
                goals = decode_views(obs["goal"])
            state = center.copy()
            state[STATE] += np.array(obs["proprio"]["joint_pos"]) - HOME
            state[-2:] = 0.05 * obs["proprio"]["gripper"]
            norm = np.clip(
                2 * (state - ss["q01"]) / np.maximum(ss["q99"] - ss["q01"], 1e-6) - 1,
                -1.5,
                1.5,
            )
            instruction = obs["instruction"].rstrip(".")
            prompt = f"Task: {instruction}. Speed: 5000. Quality: 5. Mistake: false. Control Mode: joint."
            sampled = policy.sample_actions(
                images, [prompt], norm[None], goals, generator=generator
            )
            chunk = sampled[0].float().cpu().numpy()
            assert chunk.shape == (50, 23) and np.isfinite(chunk).all()
            desired = (chunk + 1) * 0.5 * (aa["q99"] - aa["q01"]) + aa["q01"]
            if first_chunk is None:
                first_chunk = desired[0].tolist()
            times.append(time.perf_counter() - start)
            # Resample the 30 Hz predictions at the engine's 20 Hz control ticks.
            for idx in np.rint(np.arange(1, 17) * 1.5).astype(int) - 1:
                target = HOME + desired[idx, ACTION] - center[STATE]
                dq = np.clip(target - command, -0.05, 0.05)
                command += dq
                grip = float(np.clip((desired[idx, 22] + 1) / 2, 0, 1))
                result = env.step(JointDelta(tuple(dq), grip))
                max_travel = max(
                    max_travel, float(np.max(np.abs(result.obs.joint_pos - HOME)))
                )
                contacted.update(env._contact_parts())
                effective_goals.update(
                    g.goal.part for g in env.last_eval.goals if g.met
                )
                if result.done:
                    return {
                        "task": task,
                        "seed": seed,
                        "success": bool(result.success),
                        "score": float(result.score),
                        "steps": env.step_count,
                        "protective_stop": env.protective_stop,
                        "goals_ever_met": sorted(effective_goals),
                        "contacts": sorted(contacted),
                        "max_joint_excursion_rad": max_travel,
                        "calls": len(times),
                        "model_and_decode_s": sum(times),
                        "median_ms": 1000 * float(np.median(times)),
                        "p95_ms": 1000 * float(np.quantile(times, 0.95)),
                        "first_predicted_action": first_chunk,
                    }
    finally:
        env.close()


def run_episodes(tasks):
    started = time.perf_counter()
    policy, stats = load_controller()
    print("Loaded complete base and all 208 expert tensors", flush=True)
    results = {
        "gpu": torch.cuda.get_device_name(),
        "load_s": time.perf_counter() - started,
        "episodes": [],
    }
    for task, seed in tasks:
        result = episode(policy, stats, task, seed)
        print(
            task,
            seed,
            result["score"],
            result["steps"],
            result["median_ms"],
            flush=True,
        )
        results["episodes"].append(result)
    return results
