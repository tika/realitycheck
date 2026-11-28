"""Engine-side scorer. The policy is a separate process receiving only public JSON."""

import argparse, json, os, subprocess, time, uuid
from pathlib import Path
import sys
import numpy as np
from PIL import Image

PACK = Path(os.environ.get("RC_PACK_ENGINE", str(Path.home() / ".local/share/realitycheck/event-pack/engine")))
sys.path.insert(0, str(PACK))
from rc_engine.tasks.tabletop import TabletopEnv
from rc_engine.schema import JointDelta, encode_obs

ROOT = Path(__file__).resolve().parent


def run(worker, out, task, seed):
    env = TabletopEnv(task)
    env.render = True
    raw = env.reset(seed)
    ident = uuid.uuid4().hex
    poses = [env.data.qpos.copy()]
    actions = []
    calls = 0
    elapsed = 0.0
    timeline = []
    folder = out / f"{task}-{seed}"
    folder.mkdir(parents=True, exist_ok=True)
    Image.fromarray(raw.images["right"]).save(folder / "start.jpg")
    try:
        while True:
            obs = encode_obs(env.spec, env.step_count, raw, 90)
            obs["episode_id"] = ident
            start = time.perf_counter()
            worker.stdin.write(json.dumps(obs) + "\n")
            worker.stdin.flush()
            answer = worker.stdout.readline()
            if not answer:
                raise RuntimeError(
                    f"Policy process closed its response stream at step {env.step_count}"
                )
            msg = json.loads(answer)
            elapsed += time.perf_counter() - start
            assert (msg["episode_id"], msg["step"]) == (ident, env.step_count)
            chunk = msg["action"]["actions"]
            assert 1 <= len(chunk) <= 16
            calls += 1
            for i, a in enumerate(chunk):
                assert (
                    a["type"] == "joint_delta"
                    and len(a["values"]) == 6
                    and max(abs(x) for x in a["values"]) <= 0.05000001
                    and 0 <= a["gripper"] <= 1
                )
                env.render = i == len(chunk) - 1
                res = env.step(
                    JointDelta(values=tuple(a["values"]), gripper=a["gripper"])
                )
                poses.append(env.data.qpos.copy())
                actions.append(a["values"] + [a["gripper"]])
                ev = env.last_eval or env.evaluate()
                timeline.append(["observation-only", ev.counted, float(res.score)])
                if res.done:
                    break
            if res.done:
                break
            raw = res.obs
        row = dict(
            task=task,
            seed=seed,
            mode="observation_only",
            selector="Qwen + wrist vision",
            pixels={},
            steps=env.step_count,
            seconds=env.step_count / 20,
            success=bool(res.success),
            score=float(res.score),
            goals={g.goal.part: {"met": bool(g.met)} for g in ev.goals},
            policy_calls=calls,
            policy_wall_seconds=elapsed,
            protective_stop=getattr(env, 'protective_stop', None),
        )
        (folder / "result.json").write_text(json.dumps(row, indent=2) + "\n")
        np.savez_compressed(folder / "trajectory.npz", qpos=poses, actions=actions)
        (folder / "timeline.json").write_text(json.dumps(timeline))
        print(task, seed, row, flush=True)
    finally:
        env.close()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--container")
    a.add_argument("out", type=Path)
    a.add_argument("seeds", nargs="+", type=int)
    a.add_argument(
        "--task",
        choices=["bolt_to_tray", "bolt_and_nut_to_fixture", "both"],
        default="both",
    )
    args = a.parse_args()
    env = {
        k: os.environ[k]
        for k in (
            "HOME",
            "PATH",
            "QWEN_MODEL",
            "QWEN_NORM",
            "QWEN_BACKEND",
            "QWEN_DEVICE",
            "RC_FLANGE_CAP",
            "TMPDIR",
        )
        if k in os.environ
    }
    env.update(
        HF_HUB_OFFLINE="1",
        OPENBLAS_NUM_THREADS="1",
        VECLIB_MAXIMUM_THREADS="1",
        TOKENIZERS_PARALLELISM="false",
    )
    launch = [
        os.environ.get("QWEN_PYTHON", sys.executable),
        "-I",
        "-u",
        str(ROOT / "worker.py"),
    ]
    if args.container:
        launch = [
            "docker",
            "exec",
            "-i",
            args.container,
            "python",
            "-I",
            "-u",
            "-c",
            (ROOT / "http_client.py").read_text(),
        ]
    elif sys.platform == "darwin":
        blocked = [
            str(Path.home() / ".local/share/realitycheck" / name)
            for name in (
                "event-pack",
                "experiments",
                "data",
                "viewer-runs",
                "replay-gallery",
            )
        ]
        blocked.extend([str(args.out.resolve()), str(ROOT.parent.parent / "coord")])
        sexp = (
            "(version 1)(allow default)(deny network*)(deny file-read* "
            + " ".join("(subpath " + json.dumps(x) + ")" for x in blocked)
            + " (require-all (subpath "
            + json.dumps(str(ROOT.parent))
            + ") (require-not (subpath "
            + json.dumps(str(ROOT))
            + "))))"
        )
        launch = ["/usr/bin/sandbox-exec", "-p", sexp] + launch
    with subprocess.Popen(
        launch,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
        cwd=ROOT,
    ) as w:
        while (line := w.stdout.readline()) and line.strip() != "READY":
            print(line, file=sys.stderr)
        if not line:
            raise RuntimeError("policy failed to load")
        try:
            for seed in args.seeds:
                for task in (
                    ["bolt_to_tray", "bolt_and_nut_to_fixture"]
                    if args.task == "both"
                    else [args.task]
                ):
                    run(w, args.out, task, seed)
        finally:
            w.stdin.close()
            w.wait()
