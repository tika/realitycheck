"""GR00T N1.7-3B fine-tune for the Reality Check cell, all on Modal, all inside the judged image.

Steps (one Modal app, one volume `rc-groot`):
  fetch_base   download nvidia/GR00T-N1.7-3B and the Cosmos-Reason2-2B processor files (secret `huggingface`)
  fetch_demos  download tikadevin's demo set keanucz/realitycheck-demos (secret `rc-demos-hf`, read token)
  convert      tikadevin's pi07_point_vla_v1 shards (parquet + 20 Hz mp4) -> our episode pickles
  record       fallback / extra data: tikadevin's PrivilegedExpert in the NEW engine (judged protective stop),
               every action passed through policy-v1's safety filter, written straight as episode pickles
  train        GR00T fine-tune on H100 (backbone frozen, new_embodiment), checkpoints to the volume
  evaluate     the organisers' engine + tools/run_policy_local.worker with policy.groot_v1 (L40S)

Episode pickle: {"instruction", "task_id", "seed", "success", "score", "state" (T,7) f32 = 6 measured
joints + measured gripper, "action" (T,7) f32 = absolute commanded joint target after the step + gripper
command, "frames": {"wrist"|"left"|"right": [JPEG bytes at 320x180] * T}}.

Usage (repo root):
  ~/Desktop/hackathons/rc-venv/bin/modal run tools/groot/modal_groot.py --step fetch_base
  ~/Desktop/hackathons/rc-venv/bin/modal run tools/groot/modal_groot.py --step fetch_demos
  ~/Desktop/hackathons/rc-venv/bin/modal run tools/groot/modal_groot.py --step record --seeds 0:2 --out rec_smoke
  ~/Desktop/hackathons/rc-venv/bin/modal run tools/groot/modal_groot.py --step train --data rec_smoke --steps 200 --run smoke
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import modal

REPO = Path(__file__).resolve().parents[2] if modal.is_local() else Path("/repo")
ENGINE = Path(os.path.expanduser(os.environ.get(
    "RC_ENGINE_SRC", "~/Desktop/hackathons/rc-pack-new/reality-check-practice/engine")))
TIKA_PKG = Path(os.environ.get("TIKA_RC_PKG", "/private/tmp/claude-501/-Users-nataliechan-Desktop-hackathons-"
                               "realitycheck/01f8cc88-4cd6-4f2f-8e3b-00e70961ce1c/scratchpad/tika_rc"))
PRACTICE = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/practice_tasks"))  # matrix.py output (PR #20)
JUDGED = "ghcr.io/lucasucal/rc-policy@sha256:35798e9e7beb1bad67e375b3b8b6ad4173672dd4bd72c33e182bfba9ea3850f4"

image = (
    modal.Image.from_registry(JUDGED)
    .dockerfile_commands("USER root")
    .entrypoint([])
    .apt_install("libegl1", "libgl1", "libglvnd0", "libosmesa6")
    .run_commands("mkdir -p /scratch && chmod 777 /scratch")
    .env({"PYTHONPATH": "/repo:/engine:/opt/tika", "PYTHONUNBUFFERED": "1", "TOKENIZERS_PARALLELISM": "false",
          "HF_HOME": "/vol/hf", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "YOLO_OFFLINE": "1",
          "NVIDIA_DRIVER_CAPABILITIES": "all"})
    .add_local_dir(str(ENGINE / "rc_engine"), "/engine/rc_engine", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "policy"), "/repo/policy", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "rc_sdk" / "rc_sdk"), "/repo/rc_sdk", ignore=["__pycache__"])
    .add_local_dir(str(REPO / "tools"), "/repo/tools", ignore=["__pycache__"])
    .add_local_dir(str(TIKA_PKG / "modal_rc"), "/opt/tika/modal_rc", ignore=["__pycache__"])
    .add_local_dir(str(PRACTICE), "/practice")
)
vol = modal.Volume.from_name("rc-groot", create_if_missing=True)
app = modal.App("rc-groot", image=image)

VIEWS = ("wrist", "left", "right")
SMALL = (320, 180)  # frames are stored and fed at this size (the processor resizes to 256x256 anyway)
CHUNK = 16


def _online():
    """The judged image bakes HF_HUB_OFFLINE=1 in; downloads need it off before huggingface_hub is imported."""
    os.environ["HF_HUB_OFFLINE"] = "0"
    os.environ["TRANSFORMERS_OFFLINE"] = "0"
    import huggingface_hub.constants as c
    c.HF_HUB_OFFLINE = False


def _jpeg(rgb, q: int = 90) -> bytes:
    import cv2
    small = cv2.resize(rgb, SMALL, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(small, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), q])
    return buf.tobytes()


# ----------------------------------------------------------------------------------------------- downloads
@app.function(cpu=4, memory=8192, timeout=3600, volumes={"/vol": vol},
              secrets=[modal.Secret.from_name("huggingface")])
def fetch_base() -> dict:
    _online()
    from huggingface_hub import snapshot_download
    t = time.time()
    snapshot_download("nvidia/GR00T-N1.7-3B", local_dir="/vol/base/GR00T-N1.7-3B",
                      allow_patterns=["*.json", "*.safetensors", "experiment_cfg/*", "LICENSE*", "NOTICE*", "README.md"])
    out = {"groot_s": round(time.time() - t, 1)}
    try:
        snapshot_download("nvidia/Cosmos-Reason2-2B", local_dir="/vol/base/cosmos_proc",
                          allow_patterns=["*.json", "*.txt", "*.jinja", "*.model", "LICENSE*", "NOTICE*", "README.md"],
                          ignore_patterns=["model*.safetensors*"])
        out["processor"] = "nvidia/Cosmos-Reason2-2B"
    except Exception as exc:  # gate not accepted for this token: the Apache-2.0 Qwen3-VL processor works too
        out["cosmos_error"] = repr(exc)[:200]
        snapshot_download("Qwen/Qwen3-VL-2B-Instruct", local_dir="/vol/base/cosmos_proc",
                          allow_patterns=["*.json", "*.txt", "*.jinja", "LICENSE*", "README.md"],
                          ignore_patterns=["model*.safetensors*"])
        out["processor"] = "Qwen/Qwen3-VL-2B-Instruct"
    out["files"] = sorted(os.listdir("/vol/base/cosmos_proc"))
    vol.commit()
    return out


# Read token for keanucz/realitycheck-demos: Modal secret rc-demos-hf, created by natalie by hand.
@app.function(cpu=4, memory=8192, timeout=3600, volumes={"/vol": vol},
              secrets=[modal.Secret.from_name("rc-demos-hf")])
def fetch_demos() -> dict:
    _online()
    from huggingface_hub import snapshot_download
    t = time.time()
    snapshot_download("keanucz/realitycheck-demos", repo_type="dataset", local_dir="/vol/demos/pi07_v1")
    vol.commit()
    m = json.loads(Path("/vol/demos/pi07_v1/manifest.json").read_text())
    return {"s": round(time.time() - t, 1), "episodes": m.get("num_episodes"), "frames": m.get("total_frames")}


# ----------------------------------------------------------------------------------------------- convert
@app.function(cpu=8, memory=32768, timeout=3600, volumes={"/vol": vol})
def convert_shard(shard: str, src: str = "/vol/demos/pi07_v1", out: str = "tika_v1") -> dict:
    import pickle

    import av
    import numpy as np
    import pyarrow.parquet as pq
    root = Path(src)
    m = json.loads((root / "manifest.json").read_text())
    eps = [e for e in m["episodes"] if f"shard_{int(e['shard_id']):03d}" == shard]
    dst = Path("/vol/conv") / out
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for e in eps:
        tbl = pq.read_table(str(root / e["parquet_path"]), columns=["observation.state", "action"]).to_pydict()
        state = np.asarray(tbl["observation.state"], np.float32)
        action = np.asarray(tbl["action"], np.float32)
        frames = {}
        for v in VIEWS:
            c = av.open(str(root / e["video_paths"][v]))
            frames[v] = [_jpeg(f.to_ndarray(format="rgb24")) for f in c.decode(video=0)]
            c.close()
        T = min(len(state), *(len(frames[v]) for v in VIEWS))
        rec = {"instruction": e["instruction"], "task_id": e["task_id"], "seed": e["seed"],
               "success": bool(e["success"]), "score": float(e.get("score") or 0), "mistake": bool(e.get("mistake")),
               "state": state[:T], "action": action[:T], "frames": {v: frames[v][:T] for v in VIEWS}}
        (dst / f"ep_{int(e['episode_index']):07d}.pkl").write_bytes(pickle.dumps(rec, protocol=5))
        n += 1
    vol.commit()
    return {"shard": shard, "episodes": n}


# ----------------------------------------------------------------------------------------------- record
@app.function(gpu="L4", cpu=4, memory=16384, timeout=3600, volumes={"/vol": vol})
def record_shard(jobs: list, out: str) -> list[dict]:
    """tikadevin's PrivilegedExpert (true state) in the new engine; actions pass policy-v1's safety filter."""
    os.environ["MUJOCO_GL"] = "egl"
    os.environ["PYOPENGL_PLATFORM"] = "egl"
    import pickle

    import numpy as np
    from rc_engine.embodiment import HOME_Q
    from rc_engine.schema import JointDelta
    from rc_engine.tasks.tabletop import PUBLIC_IDS, TableTask, TabletopEnv

    from modal_rc.expert import HIDDEN_PATTERN_SPECS, PrivilegedExpert
    from modal_rc.vision_ik_policy import ArmKinematics
    from policy.rc_v1.kinematics import Kinematics
    from policy.rc_v1.strategy import Mover

    specs = {tid: tid for tid in PUBLIC_IDS}
    specs.update({tid: TableTask.from_json(s) for tid, s in HIDDEN_PATTERN_SPECS.items()})
    tkin, kin = ArmKinematics(), Kinematics()
    safe = Mover(kin)
    dst = Path("/vol/conv") / out
    dst.mkdir(parents=True, exist_ok=True)
    rows = []
    envs = {}
    for task_id, seed in jobs:
        env = envs.get(task_id) or envs.setdefault(task_id, TabletopEnv(specs[task_id]))
        expert = PrivilegedExpert()
        if hasattr(expert, "load"):
            expert.load()
        raw = env.reset(int(seed))
        expert.reset(env)
        instruction = env.episode.instruction if env.episode else env.task.instruction
        q_cmd = np.array(HOME_Q, float)
        states, actions, frames = [], [], {v: [] for v in VIEWS}
        last, steps, t0 = None, 0, time.time()
        while steps < 1200:
            res = expert.act(env, raw)
            items = ([(np.asarray(res.values, float), float(res.gripper))] if hasattr(res, "values") else
                     [(np.asarray(a["values"], float), float(a["gripper"]))
                      for a in (res["actions"] if res.get("type") == "action_chunk" else [res])])
            done = False
            for dq_raw, g in items:
                q_meas = np.asarray(raw.joint_pos, float)
                dq = tkin.clamp_and_scale_step(q_cmd, dq_raw)
                dq = safe._safe(q_meas, dq.copy(), q_cmd)   # judged limits: 0.45 m/s lead cap, J1/J3, box
                g = float(np.clip(g, 0.0, 1.0))
                for v in VIEWS:
                    frames[v].append(_jpeg(raw.images[v]))
                states.append(list(map(float, raw.joint_pos)) + [float(raw.gripper)])
                q_cmd = q_cmd + dq
                actions.append(list(map(float, q_cmd)) + [g])
                last = env.step(JointDelta(values=tuple(float(x) for x in dq), gripper=g))
                raw, steps = last.obs, steps + 1
                if last.done or steps >= 1200:
                    done = True
                    break
            if done:
                break
        stop = (last.limits or {}).get("protective_stop") if last is not None and hasattr(last, "limits") else None
        rec = {"instruction": instruction, "task_id": task_id, "seed": int(seed),
               "success": bool(last.success), "score": float(last.score or 0), "mistake": stop is not None,
               "state": np.asarray(states, np.float32), "action": np.asarray(actions, np.float32), "frames": frames}
        (dst / f"{task_id}_s{int(seed):04d}.pkl").write_bytes(pickle.dumps(rec, protocol=5))
        rows.append({"task": task_id, "seed": int(seed), "success": rec["success"], "score": round(rec["score"], 1),
                     "steps": steps, "stop": stop, "s": round(time.time() - t0, 1)})
        print(json.dumps(rows[-1]), flush=True)
    vol.commit()
    return rows


# ----------------------------------------------------------------------------------------------- train
@app.function(gpu="H100", cpu=16, memory=131072, timeout=6 * 3600, volumes={"/vol": vol})
def train(data: str = "tika_v1", run: str = "v1", steps: int = 6000, batch: int = 32, lr: float = 1e-4,
          save_every: int = 2000, success_only: bool = True, workers: int = 12, init: str = "") -> dict:
    os.environ.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    import math
    import pickle

    import cv2
    import numpy as np
    import torch
    from safetensors.torch import save_file
    from torch.utils.data import DataLoader, Dataset

    eps = []
    for d in data.split(","):
        for p in sorted((Path("/vol/conv") / d).glob("*.pkl")):
            e = pickle.loads(p.read_bytes())
            if len(e["state"]) < 2 or (success_only and not e["success"]):
                continue
            eps.append(e)
    print(f"[train] {len(eps)} episodes, {sum(len(e['state']) for e in eps)} frames from {data}", flush=True)

    def rel_chunk(e, t):
        T = len(e["state"])
        idx = np.minimum(np.arange(t, t + CHUNK), T - 1)
        a = e["action"][idx].copy()
        a[:, :6] -= e["state"][t, :6]          # joints relative to the measured state; gripper stays absolute
        return a

    # normalisation statistics over states and relative chunks (every 7th frame is plenty)
    S = np.concatenate([e["state"] for e in eps])
    A = np.concatenate([rel_chunk(e, t) for e in eps for t in range(0, len(e["state"]), 7)])

    def st(x):
        return {"min": x.min(0), "max": x.max(0), "mean": x.mean(0), "std": np.maximum(x.std(0), 1e-6),
                "q01": np.quantile(x, 0.01, 0), "q99": np.quantile(x, 0.99, 0), "count": np.array([len(x)])}
    stats_np = {"observation.state": st(S), "action": st(A)}

    index = [(i, t) for i, e in enumerate(eps) for t in range(len(e["state"]))]

    class DS(Dataset):
        def __len__(self):
            return len(index)

        def __getitem__(self, k):
            i, t = index[k]
            e = eps[i]
            item = {}
            for v in VIEWS:
                rgb = cv2.cvtColor(cv2.imdecode(np.frombuffer(e["frames"][v][t], np.uint8), cv2.IMREAD_COLOR),
                                   cv2.COLOR_BGR2RGB)
                item[f"observation.images.{v}"] = torch.from_numpy(rgb).permute(2, 0, 1).float() / 255.0
            item["observation.state"] = torch.from_numpy(e["state"][t].astype(np.float32))
            item["action"] = torch.from_numpy(rel_chunk(e, t).astype(np.float32))
            item["task"] = e["instruction"]
            return item

    from policy.groot_v1.model import build_policy, build_processors
    policy = build_policy("/vol/base/GR00T-N1.7-3B", "cuda")
    policy.to("cuda")
    pre, post = build_processors(policy, {k: {s: v.tolist() for s, v in d.items()} for k, d in stats_np.items()},
                                 "/vol/base/cosmos_proc", training=True)
    if init:  # continue from a checkpoint's fine-tuned weights (fresh optimizer and schedule)
        from safetensors.torch import load_file
        own = dict(policy.named_parameters())
        with torch.no_grad():
            for k, v in load_file(str(Path(init) / "finetune.safetensors")).items():
                own[k].copy_(v.to(own[k].dtype))
        print(f"[train] initialised from {init}", flush=True)
    policy.train()
    params = [p for p in policy.parameters() if p.requires_grad]
    names = [n for n, p in policy.named_parameters() if p.requires_grad]
    print(f"[train] trainable {sum(p.numel() for p in params) / 1e9:.3f}B params", flush=True)
    opt = torch.optim.AdamW(params, lr=lr, betas=(0.9, 0.999), eps=1e-8, weight_decay=1e-5)
    warm = max(1, int(0.05 * steps))
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: (s + 1) / warm if s < warm else 0.5 * (1 + math.cos(math.pi * (s - warm) / max(1, steps - warm))))
    sampler = torch.utils.data.RandomSampler(DS(), replacement=True, num_samples=steps * batch)
    loader = DataLoader(DS(), batch_size=batch, sampler=sampler, num_workers=workers, persistent_workers=True,
                        prefetch_factor=4, drop_last=True)
    out_root = Path("/vol/ckpt") / run
    out_root.mkdir(parents=True, exist_ok=True)
    meta = {"data": data, "episodes": len(eps), "chunk": CHUNK, "views": VIEWS, "small": SMALL, "state_dim": 7,
            "action": "joints relative to measured state + absolute gripper", "lr": lr, "batch": batch,
            "stats": {k: {s: v.tolist() for s, v in d.items()} for k, d in stats_np.items()}}

    def save(step):
        d = out_root / f"step_{step:06d}"
        d.mkdir(parents=True, exist_ok=True)
        sd = {n: p.detach().to(torch.bfloat16).contiguous().cpu() for n, p in zip(names, params)}
        save_file(sd, str(d / "finetune.safetensors"))
        (d / "groot_v1.json").write_text(json.dumps({**meta, "step": step}, indent=1))
        vol.commit()
        print(f"[train] saved {d}", flush=True)

    t0, run_loss, curve = time.time(), 0.0, []
    for step, raw in enumerate(loader, 1):
        b = pre(raw)
        loss, _ = policy.forward(b)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        sched.step()
        opt.zero_grad(set_to_none=True)
        run_loss += float(loss)
        if step % 50 == 0 or step == 1:
            n = 1 if step == 1 else 50
            curve.append((step, round(run_loss / n, 4)))
            print(f"[train] step {step}/{steps} loss {run_loss / n:.4f} lr {sched.get_last_lr()[0]:.2e} "
                  f"{(time.time() - t0) / step:.2f}s/step", flush=True)
            run_loss = 0.0
        if step % save_every == 0 or step == steps:
            save(step)
        if step >= steps:
            break
    (out_root / "curve.json").write_text(json.dumps(curve))
    vol.commit()
    return {"run": run, "steps": steps, "minutes": round((time.time() - t0) / 60, 1), "curve_tail": curve[-6:]}


# ----------------------------------------------------------------------------------------------- evaluate
@app.function(gpu=["L40S", "A100", "A10G", "L4"], cpu=4, memory=32768, timeout=3600, volumes={"/vol": vol})
def evaluate(jobs: list, ckpt: str, practice: bool = False, record: int = 0) -> list[dict]:
    import subprocess
    import sys
    import urllib.request
    os.environ.update({"MUJOCO_GL": "egl", "PYOPENGL_PLATFORM": "egl", "HF_HUB_OFFLINE": "1",
                       "TRANSFORMERS_OFFLINE": "1", "RC_GROOT_CKPT": ckpt, "RC_GROOT_BASE": "/vol/base"})
    packs = []
    if practice:
        import shutil
        os.makedirs("/tmp/pack", exist_ok=True)
        for t in {j[0] for j in jobs}:
            src = f"/practice/{t}.json"
            if os.path.exists(src):
                shutil.copy(src, f"/tmp/pack/{t}.json")
        packs = ["--task-packs", "/tmp/pack"]
    eng = subprocess.Popen([sys.executable, "-m", "rc_engine", "--port", "8090", *packs], cwd="/engine",
                           stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, env={**os.environ})
    for _ in range(180):
        try:
            req = urllib.request.Request("http://127.0.0.1:8090/reset",
                                         json.dumps({"task_id": jobs[0][0], "seed": 0}).encode(),
                                         {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=60)
            break
        except Exception:
            time.sleep(2)
    sys.path.insert(0, "/repo")
    from tools.run_policy_local import worker
    try:
        return worker((8090, [tuple(j) for j in jobs], "policy.groot_v1.policy:GrootPolicyV1", "", 1200, record))
    finally:
        eng.terminate()


@app.function(cpu=1, memory=2048, timeout=4 * 3600, volumes={"/vol": vol})
def eval_job(chunks: list, ckpt: str, practice: bool, name: str, record: int = 0) -> dict:
    """Server-side fan-out, so a dropped laptop connection cannot cancel it (launch with spawn + --detach)."""
    rows, failed = [], 0
    for r in evaluate.map(chunks, kwargs={"ckpt": ckpt, "practice": practice, "record": record},
                          return_exceptions=True):
        if isinstance(r, Exception):
            failed += 1
            print("container failed:", repr(r)[:400], flush=True)
            continue
        rows += r
    rows.sort(key=lambda r: (r["task"], r["seed"]))
    d = Path("/vol/evals") / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "results.json").write_text(json.dumps({"ckpt": ckpt, "rows": rows, "failed_containers": failed},
                                               indent=1, default=str))
    vol.commit()
    return {"name": name, "episodes": len(rows), "failed": failed}


@app.function(cpu=1, memory=2048, timeout=6 * 3600, volumes={"/vol": vol})
def train_job(**kw) -> dict:
    return train.remote(**kw)


@app.local_entrypoint()
def main(step: str = "fetch_base", seeds: str = "0:2", tasks: str = "", out: str = "rec_smoke",
         data: str = "tika_v1", run: str = "smoke", steps: int = 200, batch: int = 32, ckpt: str = "",
         per_container: int = 4, name: str = "", save_every: int = 2000, lr: float = 1e-4, record: int = 0):
    if step == "fetch_base":
        print(fetch_base.remote())
    elif step == "fetch_demos":
        print(fetch_demos.remote())
    elif step == "convert":
        shards = [f"shard_{i:03d}" for i in range(8)]
        for r in convert_shard.map(shards, kwargs={"out": data}, return_exceptions=True):
            print(r)
    elif step == "record":
        lo, hi = (int(v) for v in seeds.split(":"))
        tl = tasks.split(",") if tasks else ["bolt_to_tray", "bolt_and_nut_to_fixture", "hidden_washer_bolt_stack",
                                             "hidden_washer_on_standing_bolt", "hidden_stand_bolt_tray",
                                             "hidden_m24_m36_match"]
        jobs = [(t, s) for t in tl for s in range(lo, hi)]
        chunks = [jobs[i:i + per_container] for i in range(0, len(jobs), per_container)]
        rows = []
        for r in record_shard.map(chunks, kwargs={"out": out}, return_exceptions=True):
            if isinstance(r, Exception):
                print("shard failed:", repr(r)[:400])
                continue
            rows += r
        ok = sum(r["success"] for r in rows)
        print(json.dumps({"episodes": len(rows), "success": ok, "stops": sum(1 for r in rows if r["stop"]),
                          "frames": sum(r["steps"] for r in rows)}))
    elif step == "train":
        print(train.remote(data=data, run=run, steps=steps, batch=batch, save_every=save_every))
    elif step == "train_bg":   # with --detach: survives the laptop going offline
        c = train_job.spawn(data=data, run=run, steps=steps, batch=batch, save_every=save_every, init=ckpt, lr=lr)
        print("spawned train", c.object_id)
    elif step == "evaluate_bg":
        lo, hi = (int(v) for v in seeds.split(":"))
        tl = tasks.split(",") if tasks else ["bolt_to_tray", "bolt_and_nut_to_fixture"]
        jobs = [(t, s) for t in tl for s in range(lo, hi)]
        chunks = [jobs[i:i + per_container] for i in range(0, len(jobs), per_container)]
        practice = any(not t.startswith(("bolt_to_tray", "bolt_and_nut")) for t in tl)
        c = eval_job.spawn(chunks, ckpt, practice, name, record)
        print("spawned eval", name, c.object_id)
    elif step == "evaluate":
        lo, hi = (int(v) for v in seeds.split(":"))
        tl = tasks.split(",") if tasks else ["bolt_to_tray", "bolt_and_nut_to_fixture"]
        jobs = [(t, s) for t in tl for s in range(lo, hi)]
        chunks = [jobs[i:i + per_container] for i in range(0, len(jobs), per_container)]
        practice = any(not t.startswith(("bolt_to_tray", "bolt_and_nut")) for t in tl)
        rows = []
        for r in evaluate.map(chunks, kwargs={"ckpt": ckpt, "practice": practice}, return_exceptions=True):
            if isinstance(r, Exception):
                print("container failed:", repr(r)[:400])
                continue
            rows += r
        rows.sort(key=lambda r: (r["task"], r["seed"]))
        d = Path(os.path.expanduser("~/Desktop/hackathons/rc-data/modal_eval")) / (name or f"groot_{run}")
        d.mkdir(parents=True, exist_ok=True)
        (d / "results.json").write_text(json.dumps({"rows": rows}, indent=1, default=str))
        by = {}
        for r in rows:
            b = by.setdefault(r["task"], [0, 0, 0.0, 0])
            b[0] += r["success"]; b[1] += 1; b[2] += r["score"]; b[3] += bool(r.get("protective_stop"))
        for t, (ok, n, sc, stops) in sorted(by.items()):
            print(f"  {t:26s} {ok}/{n}  mean {sc / max(1, n):.1f}  stops {stops}")
        print("->", d / "results.json")
