"""rc-bench: our own copy of the hackathon's "submit a policy, get a scored run" flow, on Modal.

Submit a public GitHub repo (ref) and a public Hugging Face model repo (revision); every task of the
suite is played in its own GPU container with the organisers' engine; rows and a 4x-speed video of every
episode land on the `rc-bench` volume while the run is going; a small web API serves them.

    modal deploy experiments/bench/app.py

Volume layout, under /data/runs/<run_id>/:
    run.json                        the request, its state and, once scored, the totals
    rows/<task>.jsonl               one row per episode, appended live (one writer per file, see below)
    results.jsonl                   every row, written once when the run is scored
    <task>-<seed>/replay.mp4, start-right.jpg, end-right.jpg, start-wrist.jpg, end-wrist.jpg

Rows are written per task while a run is going because containers on a Modal volume do not see each
other's writes: several containers appending to one results.jsonl would overwrite each other.

The episode loop, the engine start and the video encoding come from experiments/gallery/modal_runs.py.
"""
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import modal

# Local sources. Inside the container this file is /root/app.py and none of these exist: only use them when local.
HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
ENGINE_SRC = REPO / "pack-new" / "reality-check-practice" / "engine" / "rc_engine"
SDK_SRC = REPO / "pack-1521" / "x" / "reality-check-practice" / "starter" / "rc_sdk" / "rc_sdk"
TASKS_SRC = HERE / "practice_tasks"

RUNS = Path("/data/runs")
SUBMISSION = Path("/tmp/submission")
WEIGHTS = Path("/tmp/weights")
GPU = "L40S"
EVERY = 4                   # keep one frame per this many control steps
FPS = 20                    # played back at the control rate, so EVERY times real speed
MAX_STEPS = 1200            # 60 simulated seconds at 20 Hz, the judged repetition length
HOLD_STEPS = 60             # the harness shortcut: stop once the policy has held still this long
FIRST_SEED = 900            # held-out starts
MAX_SEEDS = 20
MAX_RUNNING = 3
STALE_AFTER = 45 * 60       # a "running" run older than this is shown as stalled and no longer counts
BACKENDS = ("egl", "osmesa")

PUBLIC = ("bolt_to_tray", "bolt_and_nut_to_fixture")
STAND_INS = ("stack_24", "stack_30", "ring_24", "ring_30", "stand_16", "stand_24", "stand_30",
             "pair_16_30_any", "pair_24_24_bn", "pair_30_36_nb",
             "bore_16", "bore_24", "bore_30", "pocket_24", "pocket_30", "pocket_36")
SUITES = {"public": PUBLIC, "full": PUBLIC + STAND_INS}
HIDDEN_FAMILIES = ("stack", "ring", "stand", "pair")     # h1..h4 of the organisers' total
EXTRA_FAMILIES = ("bore", "pocket")                      # played and shown, not part of the total
HIDDEN_WEIGHT = 1.5
TOTAL_DIVISOR = 8

GITHUB = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+", re.ASCII)
HF_REPO = re.compile(r"[\w.-]+/[\w.-]+", re.ASCII)
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,99}")
FULL_SHA = re.compile(r"[0-9a-f]{40}")
SEGMENT = re.compile(r"[A-Za-z0-9_.-]{1,80}")
ENTRY = re.compile(r"[A-Za-z_][\w.]*:[A-Za-z_]\w*", re.ASCII)
MEDIA_TYPES = {".mp4": "video/mp4", ".jpg": "image/jpeg"}
ORIGINS = ["https://reality.keanuc.net", "http://localhost:8765"]
REQUEST_KEYS = {"repo_url", "ref", "weights_repo", "weights_revision", "suite", "seeds", "submitted_by"}

# The first three layers are the ones experiments/gallery/modal_runs.py builds, so Modal reuses them.
sim_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libosmesa6", "libgl1", "libglib2.0-0", "libegl1", "libgles2", "ffmpeg")
    .pip_install("torch==2.14.1", "torchvision==0.29.1", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install("mujoco==4.0.1", "numpy==2.2.6", "pillow==13.0.0", "ultralytics==8.4.216",
                 "opencv-python-headless==4.13.0.92", "scipy==1.18.1")
    .apt_install("git")
    .pip_install("huggingface_hub")
    .env({"YOLO_OFFLINE": "1", "YOLO_CONFIG_DIR": "/tmp/ultralytics", "OMP_NUM_THREADS": "2",
          "NVIDIA_DRIVER_CAPABILITIES": "all"})
)
web_image = modal.Image.debian_slim(python_version="3.12").pip_install("fastapi[standard]")
if modal.is_local():
    sim_image = (sim_image.add_local_dir(str(ENGINE_SRC), "/engine/rc_engine", ignore=["__pycache__"])
                 .add_local_dir(str(SDK_SRC), "/sdk/rc_sdk", ignore=["__pycache__"])
                 .add_local_dir(str(TASKS_SRC), "/practice"))

app = modal.App("rc-bench")
volume = modal.Volume.from_name("rc-bench", create_if_missing=True)


# ---------------------------------------------------------------- validation (web side, and again in the container)

def clean_repo_url(value: Any) -> str:
    if not isinstance(value, str) or not GITHUB.fullmatch(value) or ".." in value:
        raise ValueError("repo_url must look like https://github.com/<owner>/<repo>")
    return value


def clean_ref(value: Any, what: str = "ref") -> str:
    """A 7 to 40 character commit hash, or a plain branch or tag name."""
    bad = not isinstance(value, str) or not REF.fullmatch(value) or ".." in value or "//" in value
    if bad or value.endswith(("/", ".", ".lock")):
        raise ValueError(f"{what} must be a commit hash or a plain branch or tag name")
    return value


def clean_weights_repo(value: Any) -> str:
    """Accepts https://huggingface.co/<org>/<name> or <org>/<name>; returns <org>/<name>."""
    if not isinstance(value, str):
        raise ValueError("weights_repo must be text")
    name = value.removeprefix("https://huggingface.co/")
    if not HF_REPO.fullmatch(name) or ".." in name:
        raise ValueError("weights_repo must be https://huggingface.co/<org>/<name> or <org>/<name>")
    return name


def clean_seed_count(value: Any) -> int:
    if value is None:
        return 4
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_SEEDS:
        raise ValueError(f"seeds must be a whole number from 1 to {MAX_SEEDS}")
    return value


def clean_name(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > 40 or not value.isprintable():
        raise ValueError("submitted_by must be at most 40 printable characters")
    return value.strip()


def validate_request(body: Any) -> dict[str, Any]:
    """The POST body, checked strictly and normalised. Raises ValueError with a message for the caller."""
    if not isinstance(body, dict):
        raise ValueError("the body must be a JSON object")
    unknown = sorted(set(body) - REQUEST_KEYS)
    if unknown:
        raise ValueError(f"unknown fields: {', '.join(str(key)[:40] for key in unknown)}")
    suite = body.get("suite", "public")
    if not isinstance(suite, str) or suite not in SUITES:
        raise ValueError('suite must be "public" or "full"')
    count = clean_seed_count(body.get("seeds"))
    revision = body.get("weights_revision")
    return {
        "repo_url": clean_repo_url(body.get("repo_url")),
        "ref": clean_ref(body.get("ref")),
        "weights_repo": clean_weights_repo(body.get("weights_repo")),
        "weights_revision": clean_ref(revision, "weights_revision") if revision not in (None, "") else "main",
        "suite": suite,
        "tasks": list(SUITES[suite]),
        "seeds": list(range(FIRST_SEED, FIRST_SEED + count)),
        "submitted_by": clean_name(body.get("submitted_by")),
    }


def safe_segment(value: str) -> str:
    if not SEGMENT.fullmatch(value) or value in (".", ".."):
        raise ValueError("bad path segment")
    return value


# ---------------------------------------------------------------- scoring

def round2(value: float) -> float:
    """Half up to two decimals, as the organisers round (83.785 -> 83.79)."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def task_scores(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per task: the mean of its episodes' points, how many succeeded, how many were played."""
    by_task: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_task.setdefault(str(row.get("task")), []).append(row)
    return {task: {"score": round2(mean([float(r.get("score") or 0) for r in played])),
                   "successes": sum(1 for r in played if r.get("success")), "n": len(played)}
            for task, played in by_task.items()}


def family_score(family: str, suite_tasks: list[str], tasks: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The mean of a stand-in family's task scores. A family that is not in the suite counts 0, 'not run'."""
    members = [task for task in suite_tasks if task.startswith(family + "_")]
    if not members:
        return {"score": 0.0, "state": "not run", "tasks": [], "played": 0}
    played = [task for task in members if task in tasks]
    return {"score": round2(mean([tasks.get(task, {}).get("score", 0.0) for task in members])),
            "state": "run", "tasks": members, "played": len(played)}


def summarise(suite_tasks: list[str], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """total = (tray + fixture + 1.5 x (h1 + h2 + h3 + h4)) / 8, h1..h4 being the stand-in family means."""
    tasks = task_scores(rows)
    tray, fixture = (tasks.get(name, {}).get("score", 0.0) for name in PUBLIC)
    families = {family: family_score(family, suite_tasks, tasks) for family in HIDDEN_FAMILIES}
    hidden_run = any(entry["state"] == "run" for entry in families.values())
    hidden = sum(entry["score"] for entry in families.values())
    return {
        "tasks": tasks,
        "tray": tray,
        "fixture": fixture,
        "families": families,
        "extras": {family: family_score(family, suite_tasks, tasks) for family in EXTRA_FAMILIES},
        "hidden_run": hidden_run,
        "public_only": round2((tray + fixture) / TOTAL_DIVISOR),
        "total": round2((tray + fixture + HIDDEN_WEIGHT * hidden) / TOTAL_DIVISOR) if hidden_run else None,
        "note": "" if hidden_run else "hidden tasks were not run: public_only is (tray + fixture) / 8",
    }


# ---------------------------------------------------------------- files on the volume

def read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def read_rows(path: Path) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def run_rows(run_id: str) -> list[dict[str, Any]]:
    """Every row of a run: the final file once it is scored, the per-task files while it is going."""
    folder = RUNS / run_id
    if (folder / "results.jsonl").is_file():
        return read_rows(folder / "results.jsonl")
    parts = sorted((folder / "rows").glob("*.jsonl")) if (folder / "rows").is_dir() else []
    return [row for part in parts for row in read_rows(part)]


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def failure_row(task: str, seed: int, message: str, backend: str | None = None) -> dict[str, Any]:
    return {"task": task, "seed": seed, "success": False, "score": 0.0, "steps": 0, "done": False, "act_s": 0.0,
            "wall_s": 0.0, "protective_stop": None, "instruction": "", "message": message[:300], "backend": backend,
            "has_video": False}


def append_row(run_id: str, row: dict[str, Any]) -> None:
    """One row into this task's own file, then a commit so the web side can see it."""
    path = RUNS / run_id / "rows" / f"{row['task']}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as log:
        log.write(json.dumps(row) + "\n")
    volume.commit()


def write_failures(run_id: str, task: str, seeds: list[int], message: str, backend: str | None = None) -> None:
    for seed in seeds:
        append_row(run_id, failure_row(task, seed, message, backend))


def save_episode(run_id: str, episode: dict[str, Any], backend: str) -> None:
    import base64
    row = episode["row"]
    folder = RUNS / run_id / f"{row['task']}-{row['seed']}"
    folder.mkdir(parents=True, exist_ok=True)
    for label, data in episode["stills"].items():
        (folder / f"{label}.jpg").write_bytes(base64.b64decode(data))
    if episode["video"]:
        (folder / "replay.mp4").write_bytes(episode["video"])
    append_row(run_id, {**row, "backend": backend, "has_video": bool(episode["video"])})


# ---------------------------------------------------------------- the submission, inside the GPU container

def git(*arguments: str) -> str:
    done = subprocess.run(["git", "-C", str(SUBMISSION), *arguments], capture_output=True, text=True, timeout=300,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if done.returncode != 0:
        raise RuntimeError(f"git {arguments[0]} failed: {done.stderr.strip()[-200:]}")
    return done.stdout.strip()


def fetch_submission(repo_url: str, commit: str) -> str:
    """That commit of the public repo, shallow, into /tmp/submission. Returns the full hash."""
    import shutil
    repo_url, commit = clean_repo_url(repo_url), clean_ref(commit, "commit")
    shutil.rmtree(SUBMISSION, ignore_errors=True)
    SUBMISSION.mkdir(parents=True)
    git("init", "--quiet")
    git("remote", "add", "origin", repo_url)
    try:
        git("fetch", "--quiet", "--depth", "1", "origin", commit)
        git("checkout", "--quiet", "--detach", "FETCH_HEAD")
    except RuntimeError:      # a shortened hash cannot be fetched by name: take the history without files, then check it out
        git("fetch", "--quiet", "--filter=blob:none", "--tags", "origin", "+refs/heads/*:refs/remotes/origin/*")
        git("checkout", "--quiet", "--detach", commit)
    return git("rev-parse", "HEAD")


def read_entry_point() -> str:
    """manifest.json's entry_point, 'package.module:Class', as the judged class runtime reads it."""
    manifest = json.loads((SUBMISSION / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be a JSON object")
    entry = manifest.get("entry_point")
    if not isinstance(entry, str) or not ENTRY.fullmatch(entry):
        raise ValueError(f"manifest entry_point must be 'package.module:Class', got {entry!r}")
    return entry


def fetch_weights(weights_repo: str, revision: str) -> None:
    """The model snapshot into /tmp/weights (also reachable as /weights, where the judged runner mounts it)."""
    import shutil
    from huggingface_hub import snapshot_download
    shutil.rmtree(WEIGHTS, ignore_errors=True)
    snapshot_download(repo_id=clean_weights_repo(weights_repo), revision=clean_ref(revision, "weights_revision"),
                      local_dir=str(WEIGHTS))
    if not os.path.lexists("/weights"):
        os.symlink(str(WEIGHTS), "/weights")
    os.environ.update({"RC_WEIGHTS_DIR": str(WEIGHTS), "HF_HUB_OFFLINE": "1", "YOLO_OFFLINE": "1",
                       "YOLO_CONFIG_DIR": "/tmp/ultralytics"})


def load_policy(entry: str) -> Any:
    """The pack's own rc_sdk first on the path, the submission last, then the policy class, loaded."""
    import importlib
    if "/sdk" not in sys.path:
        sys.path.insert(0, "/sdk")
    if str(SUBMISSION) not in sys.path:
        sys.path.append(str(SUBMISSION))
    module_name, class_name = entry.split(":")
    stale = [name for name, loaded in sys.modules.items() if str(getattr(loaded, "__file__", "") or "").startswith(str(SUBMISSION))]
    for name in stale:      # containers are single use, so this should find nothing: never play an earlier commit's code
        del sys.modules[name]
    importlib.invalidate_caches()
    module = importlib.import_module(module_name)
    if not str(getattr(module, "__file__", "")).startswith(str(SUBMISSION)):
        raise ImportError(f"{module_name} is shadowed by a module of the image: {getattr(module, '__file__', None)}")
    policy = getattr(module, class_name)()
    policy.load()
    return policy


# ---------------------------------------------------------------- the engine and one episode (from modal_runs.py)

class PolicyError(Exception):
    """The policy raised in act(): that episode fails, the next one still plays."""


def start_engine(task: str, backend: str) -> subprocess.Popen:
    """The organisers' engine with this ONE task (a whole pack costs about 1 GB per task), ready to reset."""
    import urllib.request
    command = [sys.executable, "-m", "rc_engine", "--port", "8090", "--tasks", task]
    if task not in PUBLIC:
        command += ["--task-packs", "/practice"]
    engine = subprocess.Popen(command, cwd="/engine", env={**os.environ, "MUJOCO_GL": backend, "PYOPENGL_PLATFORM": backend},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(180):
        if engine.poll() is not None:
            raise RuntimeError(f"engine exited with {backend}: {(engine.stdout.read() if engine.stdout else '')[-400:]}")
        try:      # healthz answers before the tasks are loaded: only readyz says that /reset will work
            with urllib.request.urlopen("http://127.0.0.1:8090/readyz", timeout=2) as response:
                if json.load(response).get("ready"):
                    return engine
        except Exception:
            pass
        time.sleep(1)
    engine.terminate()
    raise RuntimeError(f"engine did not come up with {backend}")


def post(path: str, body: dict[str, Any]) -> dict[str, Any]:
    import urllib.request
    request = urllib.request.Request(f"http://127.0.0.1:8090{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def encode(folder: Path, count: int) -> bytes | None:
    """Right and wrist frames side by side as an H.264 mp4 that browsers play."""
    if count < 2:
        return None
    done = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(folder / "right-%05d.jpg"),
         "-framerate", str(FPS), "-i", str(folder / "wrist-%05d.jpg"), "-filter_complex", "hstack=inputs=2",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
         str(folder / "replay.mp4")], capture_output=True, text=True)
    path = folder / "replay.mp4"
    return path.read_bytes() if done.returncode == 0 and path.is_file() else None


def keep_frame(folder: Path, images: dict[str, str], index: int) -> None:
    import base64
    for view in ("right", "wrist"):
        (folder / f"{view}-{index:05d}.jpg").write_bytes(base64.b64decode(images[view]))


def act(policy: Any, envelope: dict[str, Any]) -> tuple[Any, float]:
    tick = time.time()
    try:
        return policy.act(envelope), time.time() - tick
    except Exception as failure:
        raise PolicyError(f"act() raised at step {envelope.get('step')}: {failure!r}") from failure


def roll(policy: Any, task: str, reset: dict[str, Any], folder: Path) -> dict[str, Any]:
    """The control loop of the team's harness: up to 1,200 steps, stopping early once the policy has held for 60."""
    episode, obs = reset["episode_id"], reset["observation"]
    act_seconds, last, steps, held, kept = 0.0, {}, 0, 0, 0
    for _ in range(MAX_STEPS):
        if steps % EVERY == 0:
            keep_frame(folder, obs["images"], kept)
            kept += 1
        envelope = {**obs, "episode_id": episode, "step": obs.get("step", steps), "task_id": obs.get("task_id", task)}
        action, spent = act(policy, envelope)
        act_seconds += spent
        last = post("/step", {"episode_id": episode, "step": envelope["step"], "action": action})
        steps += 1
        if last.get("done"):
            break
        obs = last["observation"]
        state = getattr(policy, "episodes", {}).get(str(episode))
        held = held + 1 if getattr(state, "phase", None) == "hold" else 0
        if held >= HOLD_STEPS:
            break
    state = getattr(policy, "episodes", {}).get(str(episode))
    notes = getattr(state, "notes", None)
    return {"last": last, "obs": obs, "steps": steps, "kept": kept, "act_s": act_seconds,
            "phase": getattr(state, "phase", None), "notes": "; ".join(str(note) for note in notes) if isinstance(notes, list) else ""}


def outcome(last: dict[str, Any], out: dict[str, Any]) -> str:
    """Why the episode ended. A failure carries the end of the policy's own notes, if it keeps any."""
    if last.get("success"):
        return "success"
    stop = (last.get("info") or {}).get("protective_stop")
    why = f"protective stop: {stop}" if stop else f"not completed, policy phase {out['phase']}"
    return (why + (f"; policy notes: {out['notes'][-180:]}" if out["notes"] else ""))[:300]


def play(policy: Any, task: str, seed: int) -> dict[str, Any]:
    """One episode: the row, the video and the four stills."""
    import shutil
    folder = Path(f"/tmp/episode-{task}-{seed}")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    started = time.time()
    reset = post("/reset", {"task_id": task, "seed": seed})
    first = reset["observation"]["images"]
    out = roll(policy, task, reset, folder)
    last, obs = out["last"], out["obs"]
    final = (last.get("observation") or obs)["images"]
    keep_frame(folder, final, out["kept"])
    stills = {"start-right": first["right"], "start-wrist": first["wrist"], "end-right": final["right"], "end-wrist": final["wrist"]}
    row = {"task": task, "seed": seed, "success": bool(last.get("success")), "score": round2(float(last.get("score") or 0)),
           "steps": out["steps"], "done": bool(last.get("done")), "act_s": round(out["act_s"], 1),
           "wall_s": round(time.time() - started, 1), "protective_stop": (last.get("info") or {}).get("protective_stop"),
           "instruction": obs.get("instruction", ""), "message": outcome(last, out)}
    return {"row": row, "video": encode(folder, out["kept"] + 1), "stills": stills}


def play_seeds(run_id: str, policy: Any, task: str, seeds: list[int]) -> None:
    """Every seed, a row after each. GPU rendering first; if that engine fails, the rest on CPU rendering."""
    remaining, error = list(seeds), "no rendering backend worked"
    for backend in BACKENDS:
        try:
            engine = start_engine(task, backend)
        except RuntimeError as failure:
            error = str(failure)
            continue
        try:
            while remaining:
                try:
                    save_episode(run_id, play(policy, task, remaining[0]), backend)
                except PolicyError as failure:
                    write_failures(run_id, task, remaining[:1], str(failure), backend)
                remaining = remaining[1:]
            return
        except Exception as failure:      # the engine or the renderer failed: try the next backend for what is left
            error = f"{backend}: {failure!r}"
        finally:
            engine.terminate()
    write_failures(run_id, task, remaining, error)


@app.function(image=sim_image, gpu=GPU, cpu=4, memory=12288, timeout=1800, volumes={"/data": volume},
              single_use_containers=True)
def play_task(run_id: str, task: str, seeds: list[int], repo_url: str, commit: str, weights_repo: str,
              weights_revision: str) -> dict[str, Any]:
    """One task of one run: fetch the submission and its weights, load the policy, play the seeds.

    A fresh container every time: a reused one would still hold the previous submission's imported modules."""
    safe_segment(run_id)
    safe_segment(task)
    started = time.time()
    try:
        sha = fetch_submission(repo_url, commit)
        entry = read_entry_point()
        fetch_weights(weights_repo, weights_revision)
        policy = load_policy(entry)
    except Exception as failure:      # visible in the run, one row per seed
        write_failures(run_id, task, seeds, f"policy could not be loaded: {failure!r}")
        return {"task": task, "commit": None, "error": repr(failure)[:300]}
    setup = round(time.time() - started, 1)
    play_seeds(run_id, policy, task, seeds)
    return {"task": task, "commit": sha, "entry": entry, "setup_s": setup, "wall_s": round(time.time() - started, 1)}


# ---------------------------------------------------------------- one run

def resolve_commit(repo_url: str, ref: str) -> str:
    """The full hash behind a ref, asked of GitHub once. On any failure the ref itself is returned."""
    import urllib.request
    if FULL_SHA.fullmatch(ref):
        return ref
    path = repo_url.removeprefix("https://github.com/").removesuffix(".git")
    request = urllib.request.Request(f"https://api.github.com/repos/{path}/commits/{ref}",
                                     headers={"Accept": "application/vnd.github.sha", "User-Agent": "rc-bench"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            sha = response.read(64).decode("ascii", "replace").strip()
    except Exception:
        return ref
    return sha if FULL_SHA.fullmatch(sha) else ref


def new_run(request: dict[str, Any], run_id: str) -> dict[str, Any]:
    return {"id": run_id, "state": "running", "submitted": time.time(), "finished": None,
            "repo_url": request["repo_url"], "ref": request["ref"], "commit": request["ref"],
            "weights_repo": request["weights_repo"], "weights_revision": request["weights_revision"],
            "suite": request["suite"], "tasks": request["tasks"], "seeds": request["seeds"],
            "expected": len(request["tasks"]) * len(request["seeds"]), "submitted_by": request["submitted_by"], "gpu": GPU}


def complete_rows(run: dict[str, Any], outcomes: list[Any]) -> list[dict[str, Any]]:
    """Every row the containers wrote, plus a failed row for each episode a container never reported."""
    rows = run_rows(run["id"])
    seen = {(row.get("task"), row.get("seed")) for row in rows}
    missing = []
    for task, outcome in zip(run["tasks"], outcomes):
        why = f"container failed: {outcome!r}" if isinstance(outcome, Exception) else "no result was written for this episode"
        missing += [failure_row(task, seed, why) for seed in run["seeds"] if (task, seed) not in seen]
    order = {task: index for index, task in enumerate(run["tasks"])}
    return sorted(rows + missing, key=lambda row: (order.get(row.get("task"), 999), row.get("seed") or 0))


def finish_run(run: dict[str, Any], outcomes: list[Any]) -> dict[str, Any]:
    volume.reload()
    rows = complete_rows(run, outcomes)
    folder = RUNS / run["id"]
    (folder / "results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    shas = [o.get("commit") for o in outcomes if isinstance(o, dict) and o.get("commit")]
    errors = [repr(o)[:200] for o in outcomes if isinstance(o, Exception)]
    totals = {key: value for key, value in summarise(run["tasks"], rows).items() if key != "tasks"}
    done = {**run, "state": "scored", "finished": time.time(), "commit": shas[0] if shas else run["commit"],
            "totals": totals, "container_errors": errors}
    write_json(folder / "run.json", done)
    volume.commit()
    return done


@app.function(image=web_image, cpu=1, timeout=2700, volumes={"/data": volume})
def orchestrate(request: dict[str, Any]) -> dict[str, Any]:
    """Write run.json, play every task of the suite in its own container, then score the run."""
    volume.reload()
    run = {**new_run(request, safe_segment(request["id"])), "submitted": request.get("submitted") or time.time()}
    run = {**run, "commit": resolve_commit(run["repo_url"], run["ref"])}
    path = RUNS / run["id"] / "run.json"
    write_json(path, run)
    volume.commit()
    try:
        calls = [(run["id"], task, run["seeds"], run["repo_url"], run["commit"], run["weights_repo"], run["weights_revision"])
                 for task in run["tasks"]]
        outcomes = list(play_task.starmap(calls, return_exceptions=True))
        return finish_run(run, outcomes)
    except Exception as failure:      # never leave a run "running" for ever
        failed = {**run, "state": "failed", "finished": time.time(), "error": repr(failure)[:300]}
        write_json(path, failed)
        volume.commit()
        return failed


# ---------------------------------------------------------------- the web API

IO = threading.Lock()       # one reader at a time: a volume reload fails while a file is open
RELOADED = {"at": 0.0}


def refresh() -> None:
    """Pick up what the other containers committed, at most every 2 seconds. Call with IO held."""
    if time.time() - RELOADED["at"] < 2:
        return
    try:
        volume.reload()
        RELOADED["at"] = time.time()
    except Exception as failure:
        print(f"volume reload failed: {failure!r}", flush=True)


def shown_state(run: dict[str, Any]) -> str:
    stale = run.get("state") == "running" and time.time() - float(run.get("submitted") or 0) > STALE_AFTER
    return "stalled" if stale else str(run.get("state"))


def progress(run: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Done, expected, elapsed and a rough estimate of the seconds left."""
    expected, done = int(run.get("expected") or 0), len(rows)
    end = run.get("finished") or time.time()
    elapsed = max(0.0, float(end) - float(run.get("submitted") or end))
    if shown_state(run) != "running":
        remaining = 0.0 if run.get("finished") else None
    elif done:
        remaining = elapsed / done * max(0, expected - done)
    else:      # nothing yet: containers start, fetch and load for about 100 s, then about 10 s per episode
        remaining = max(10.0, 100 + 10 * len(run.get("seeds") or []) - elapsed)
    return {"done": done, "expected": expected, "elapsed": round(elapsed), "remaining": None if remaining is None else round(remaining)}


def list_entry(run: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    summary = summarise(run.get("tasks") or [], rows)
    scored = run.get("state") == "scored"
    return {
        "id": run.get("id"), "state": shown_state(run), "submitted": run.get("submitted"), "finished": run.get("finished"),
        "repo": str(run.get("repo_url", "")).removeprefix("https://github.com/"), "commit": str(run.get("commit", ""))[:7],
        "weights": run.get("weights_repo"), "suite": run.get("suite"), "submitted_by": run.get("submitted_by"),
        **progress(run, rows),
        "successes": sum(1 for row in rows if row.get("success")),
        "protective_stops": sum(1 for row in rows if row.get("protective_stop")),
        "total": summary["total"] if scored else None,
        "public_only": summary["public_only"] if scored else None,
        "tray": summary["tasks"].get(PUBLIC[0], {}).get("score"),
        "fixture": summary["tasks"].get(PUBLIC[1], {}).get("score"),
    }


def all_runs() -> list[dict[str, Any]]:
    if not RUNS.is_dir():
        return []
    found = (read_json(folder / "run.json") for folder in RUNS.iterdir() if folder.is_dir())
    return sorted((run for run in found if run and run.get("id")), key=lambda run: run.get("submitted") or 0, reverse=True)


def run_detail(run: dict[str, Any]) -> dict[str, Any]:
    rows = run_rows(run["id"])
    summary = summarise(run.get("tasks") or [], rows)
    return {**run, "state": shown_state(run), **progress(run, rows), "final": run.get("state") == "scored",
            "task_scores": summary["tasks"], "families": summary["families"], "extras": summary["extras"],
            "tray": summary["tray"], "fixture": summary["fixture"], "hidden_run": summary["hidden_run"],
            "total": summary["total"], "public_only": summary["public_only"], "note": summary["note"], "rows": rows}


def token_ok(supplied: str | None) -> bool:
    expected = os.environ.get("TEAM_TOKEN", "")
    return bool(expected) and hmac.compare_digest((supplied or "").encode(), expected.encode())


def create_run(request: dict[str, Any]) -> str:
    """Refuse a fourth running run, write the first run.json so the run shows at once, start the orchestrator."""
    with IO:
        RELOADED["at"] = 0.0
        refresh()
        if sum(1 for run in all_runs() if shown_state(run) == "running") >= MAX_RUNNING:
            raise RuntimeError(f"{MAX_RUNNING} runs are already running: wait for one to finish")
        run_id = time.strftime("r-%Y%m%d-%H%M%S-", time.gmtime()) + secrets.token_hex(2)
        run = new_run(request, run_id)
        write_json(RUNS / run_id / "run.json", run)
        volume.commit()
    orchestrate.spawn({**request, "id": run_id, "submitted": run["submitted"]})
    return run_id


def media_bytes(run_id: str, episode: str, name: str) -> tuple[bytes, str] | None:
    try:
        parts = [safe_segment(part) for part in (run_id, episode, name)]
    except ValueError:
        return None
    kind = MEDIA_TYPES.get(Path(name).suffix.lower())
    path = RUNS.joinpath(*parts).resolve()
    if kind is None or RUNS.resolve() not in path.parents:
        return None
    with IO:
        refresh()
        return (path.read_bytes(), kind) if path.is_file() else None


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """'bytes=a-b' as inclusive offsets inside the file, or None to send it whole."""
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header or "")
    if not match or not (match.group(1) or match.group(2)) or size == 0:
        return None
    if not match.group(1):
        return max(0, size - int(match.group(2))), size - 1
    start, end = int(match.group(1)), int(match.group(2)) if match.group(2) else size - 1
    return (start, min(end, size - 1)) if start <= min(end, size - 1) else None


def build_api() -> Any:
    from fastapi import Body, FastAPI, Header, HTTPException, Response
    from fastapi.middleware.cors import CORSMiddleware
    api = FastAPI(title="rc-bench", docs_url=None, redoc_url=None, openapi_url=None)
    api.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST"],
                       allow_headers=["content-type", "x-team-token"])

    @api.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "app": "rc-bench", "time": time.time(), "suites": {name: len(tasks) for name, tasks in SUITES.items()}}

    @api.post("/api/runs")
    def submit(payload: Any = Body(None), x_team_token: str | None = Header(None)) -> dict[str, str]:
        if not token_ok(x_team_token):
            raise HTTPException(401, "the team token is missing or wrong")
        try:
            request = validate_request(payload)
        except ValueError as failure:
            raise HTTPException(422, str(failure)) from failure
        try:
            return {"id": create_run(request)}
        except RuntimeError as failure:
            raise HTTPException(429, str(failure)) from failure

    @api.get("/api/runs")
    def runs() -> list[dict[str, Any]]:
        with IO:
            refresh()
            return [list_entry(run, run_rows(run["id"])) for run in all_runs()[:60]]

    @api.get("/api/runs/{run_id}")
    def one(run_id: str) -> dict[str, Any]:
        if not SEGMENT.fullmatch(run_id) or run_id in (".", ".."):
            raise HTTPException(404, "no such run")
        with IO:
            refresh()
            run = read_json(RUNS / run_id / "run.json")
            if not run or not run.get("id"):
                raise HTTPException(404, "no such run")
            return run_detail(run)

    @api.get("/api/media/{run_id}/{episode}/{name}")
    def media(run_id: str, episode: str, name: str, range: str | None = Header(None)) -> Response:
        found = media_bytes(run_id, episode, name)
        if found is None:
            raise HTTPException(404, "no such file")
        data, kind = found
        headers = {"Accept-Ranges": "bytes", "Cache-Control": "public, max-age=3600"}
        span = byte_range(range, len(data))
        if span is None:
            return Response(data, media_type=kind, headers=headers)
        headers["Content-Range"] = f"bytes {span[0]}-{span[1]}/{len(data)}"
        return Response(data[span[0]:span[1] + 1], status_code=206, media_type=kind, headers=headers)

    return api


@app.function(image=web_image, cpu=1, volumes={"/data": volume}, secrets=[modal.Secret.from_name("rc-bench-token")])
@modal.concurrent(max_inputs=40)
@modal.asgi_app()
def web() -> Any:
    return build_api()
