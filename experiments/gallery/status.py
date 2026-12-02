"""Collect what is running right now (this machine and our Modal workspace) and publish it for the live page.

    python3 experiments/gallery/status.py --runs runs --every 30 --push keanu-rpi

Writes <runs>/gallery/status.json and <runs>/gallery/live/<run>.jpg (the newest frame of each active run),
and with --push copies just those to the web server. The page experiments/gallery/runs.html polls
status.json. Only whitelisted facts are published: never a command line, a path outside the repo, or
an environment value.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import socket
import sys
import subprocess
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import SAFE_NAME, copy_frame, read_log  # noqa: E402  (the gallery builder's safe copy)
from shared import task_scores  # noqa: E402

STALE_SECONDS = 180          # a run with no new episode for this long and no finish mark counts as stalled
KINDS = (                    # (label, pattern on the command line): what a local process is
    ("simulator engine", r"-m rc_engine"),
    ("Codex task", r"codex exec -s workspace-write"),
    ("Codex review", r"codex exec .* -s read-only"),
    ("Modal run (client)", r"bin/modal run"),
    ("submission queue", r"fire\.py"),
    ("leaderboard logger", r"boardlog\.py"),
    ("bus monitor", r"bus\.py watch"),
    ("pull request watcher", r"prwatch\.py watch"),
    ("strategy check", r"sim_check\.py"),
    ("insertion benchmark", r"insert_(camera|plan)\.py|experiments/insertion"),
    ("policy server", r"-m rc_sdk|serve\.py"),
)


def number(value: object) -> float | None:
    """A value from someone's results file as a real number, or None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None       # NaN or infinity would break the page


def sh(command: list[str], timeout: int = 20) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def megabytes(text: str) -> float:
    match = re.fullmatch(r"([0-9.]+)([KMG])[+-]?", text)
    if not match:
        return 0.0
    return float(match.group(1)) * {"K": 1 / 1024, "M": 1.0, "G": 1024.0}[match.group(2)]


def local_processes() -> list[dict]:
    memory = {}
    for line in sh(["top", "-l", "1", "-stats", "pid,mem"]).splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit():
            memory[int(parts[0])] = megabytes(parts[1])
    out = []
    for line in sh(["ps", "-axo", "pid=,etime=,command="]).splitlines():
        parts = line.split(None, 2)
        if len(parts) < 3 or not parts[0].isdigit():
            continue
        pid, elapsed, command = int(parts[0]), parts[1], parts[2]
        for label, pattern in KINDS:
            if re.search(pattern, command):
                detail = ""
                if label == "simulator engine":
                    port = re.search(r"--port (\d+)", command)
                    tasks = re.search(r"--tasks (\S+)", command)
                    detail = f"port {port.group(1) if port else '8090'}" + (f", {len(tasks.group(1).split(','))} tasks" if tasks else "")
                out.append({"kind": label, "detail": detail, "elapsed": elapsed, "memory_mb": round(memory.get(pid, 0))})
                break
    return sorted(out, key=lambda row: (row["kind"], row["detail"]))


def machine() -> dict:
    total = int(sh(["sysctl", "-n", "hw.memsize"]) or 0) / 1e9
    pages = {m.group(1): int(m.group(2)) for m in re.finditer(r"Pages (free|inactive|speculative):\s+(\d+)", sh(["vm_stat"]))}
    swap = re.search(r"used = ([0-9.]+)M", sh(["sysctl", "-n", "vm.swapusage"]))
    load = os.getloadavg()[0]
    return {"name": socket.gethostname().split(".")[0], "cpus": os.cpu_count(), "load_1m": round(load, 1), "memory_gb": round(total),
            "memory_available_gb": round(sum(pages.values()) * 16384 / 1e9, 1), "swap_used_gb": round(float(swap.group(1)) / 1024, 1) if swap else None}


def modal_apps() -> list[dict]:
    text = sh([str(Path.home() / ".local/bin/modal"), "app", "list", "--json"], timeout=40)
    try:
        apps = json.loads(text)
    except ValueError:
        return []
    out = []
    for app in apps:
        state = str(app.get("State") or app.get("state") or "")
        if "stopped" in state.lower():
            continue
        out.append({"name": app.get("Description") or app.get("Name") or app.get("name"), "state": state,
                    "containers": app.get("Tasks") or app.get("tasks"), "created": app.get("Created at") or app.get("created_at")})
    return out


def runs(root: Path, live: Path) -> list[dict]:
    now, out = time.time(), []
    for folder in sorted((p for p in root.iterdir() if p.is_dir() and not p.is_symlink() and (p / "results.jsonl").is_file()),
                         key=lambda p: -(p / "results.jsonl").stat().st_mtime)[:12]:
        log = folder / "results.jsonl"
        text = read_log(log)
        if text is None:
            continue
        rows = []
        for line in text.splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
        rows = [r for r in rows if isinstance(r, dict)]
        meta = {}
        meta_path = folder / "run.json"
        if meta_path.is_file() and not meta_path.is_symlink():
            meta_text = read_log(meta_path)
            if meta_text is not None:
                try:
                    loaded = json.loads(meta_text)
                    meta = loaded if isinstance(loaded, dict) else {}
                except ValueError:
                    meta = {}
        updated = log.stat().st_mtime
        # run.json can come from a teammate's branch: only numbers and short text leave this function
        started = number(meta.get("started")) or min((f.stat().st_mtime for f in folder.iterdir()), default=updated)
        finished = number(meta.get("finished"))
        expected = number(meta.get("expected"))
        expected = int(expected) if expected and 0 < expected <= 100_000 else None
        done = len(rows)
        state = "finished" if finished or (expected and done >= expected) else ("running" if now - updated < STALE_SECONDS else ("stalled" if meta else "finished"))
        if state != "running" and now - updated > 3600:
            continue
        rate = done / max(1.0, updated - started) if done else 0.0
        remaining = (expected - done) / rate if expected and rate and state == "running" else None
        last = rows[-1] if rows else {}
        preview = None
        task, seed = last.get("task"), last.get("seed")
        plain = (isinstance(task, str) and SAFE_NAME.fullmatch(task) and ".." not in task and isinstance(seed, int)
                 and not isinstance(seed, bool) and SAFE_NAME.fullmatch(folder.name))
        if last and plain:      # results may come from other people: only plain names, real folders inside the runs tree, no links
            episode = folder / f"{task}-{seed}"
            if not episode.is_symlink() and episode.is_dir() and episode.resolve().is_relative_to(root):
                frame = episode / "end-right.jpg"
                if not frame.exists():
                    candidates = sorted((p for p in episode.glob("*-right.jpg") if SAFE_NAME.fullmatch(p.name)), key=lambda p: p.lstat().st_mtime)
                    frame = candidates[-1] if candidates else frame
                if not frame.is_symlink() and frame.exists() and frame.resolve().is_relative_to(root):
                    live.mkdir(parents=True, exist_ok=True)
                    if copy_frame(frame, live / f"{folder.name}.jpg") is not None:
                        preview = f"live/{folder.name}.jpg?t={int(updated)}"
        wins = sum(bool(r.get("success")) for r in rows)
        out.append({"name": folder.name, "where": str(meta.get("where", "this Mac"))[:40], "gpu": str(meta.get("gpu", "none (CPU, local)"))[:40], "policy": str(meta.get("policy", ""))[:40],
                    "state": state, "done": done, "expected": expected, "success": wins, "stops": sum(bool(r.get("protective_stop")) for r in rows),
                    "started": started, "updated": updated, "elapsed_s": round((finished or (now if state == "running" else updated)) - started),
                    "remaining_s": round(remaining) if remaining is not None else None,
                    "seconds_per_episode": round((updated - started) / done, 1) if done else None,
                    "last": {"task": str(task)[:80], "seed": seed if isinstance(seed, int) else None, "success": bool(last.get("success")),
                             "score": number(last.get("score")), "steps": number(last.get("steps"))} if last else None, "preview": preview,
                    "scores": task_scores(rows)})
    return out


RUN_LINE = re.compile(r"\[([a-z]{2,24})->[a-z]+\] status: RUN (\{.*\})\s*$")
MACHINE_LINE = re.compile(r"\[([a-z]{2,24})->[a-z]+\] status: MACHINE (\{.*\})\s*$")
MACHINE_STALE_SECONDS = 600  # a machine not heard from for this long leaves the page
MAX_REMOTE_MACHINES = 40
MAX_MACHINE_TEXT = 120


def bus_log(repo: Path) -> str:
    """The last few minutes of the team bus, read once per loop and shared by remote_runs and remote_machines."""
    return sh(["sh", str(repo / "coord" / "hm"), "claude", "log", "--since", "8m"], timeout=40)


def unescape(text: str) -> str:
    """Undo the escaping the bus log applies (coord/bus.py clean), in one pass so "&amp;lt;" comes back as "&lt;"."""
    return re.sub(r"&(lt|gt|amp|quot);", lambda match: {"lt": "<", "gt": ">", "amp": "&", "quot": '"'}[match.group(1)], text)


def clamped(value: object, low: float, high: float) -> float | None:
    """A finite number pulled into [low, high], or None when it is not a number at all."""
    real = number(value)
    return min(high, max(low, real)) if real is not None and math.isfinite(real) else None


def parse_machines(text: str, now: float, known: dict | None = None) -> dict:
    """Bus log text plus the earlier store, as a new store {owner/name: machine}. Pure: no files, no clock.

    Every field comes from someone else's machine, so only checked names, clamped numbers and short text get out.
    """
    store = {key: entry for key, entry in (known or {}).items()
             if isinstance(key, str) and isinstance(entry, dict) and number(entry.get("updated")) is not None}
    for line in text.splitlines():
        match = MACHINE_LINE.search(line)
        if not match:
            continue
        try:
            body = json.loads(unescape(match.group(2)))
        except ValueError:
            continue
        if not isinstance(body, dict):
            continue
        name, owner = body.get("name"), body.get("owner")
        if not isinstance(name, str) or not isinstance(owner, str) or not SAFE_NAME.fullmatch(name) or not SAFE_NAME.fullmatch(owner):
            continue
        owner = match.group(1)       # the sender is checked by the bus server; the body's own claim is not trusted
        cpus, load = clamped(body.get("cpus"), 1, 4096), clamped(body.get("load_1m"), 0, 10000)
        memory, available = clamped(body.get("memory_gb"), 0, 100000), clamped(body.get("memory_available_gb"), 0, 100000)
        at = clamped(body.get("at"), 0, now)          # a clock ahead of ours counts as now, so it still ages out
        if None in (cpus, load, memory, available, at):
            continue
        entry = {"name": f"{owner}: {name}", "cpus": int(cpus), "load_1m": round(load, 1), "memory_gb": round(memory, 1),
                 "memory_available_gb": round(available, 1), "swap_used_gb": None, "gpus": str(body.get("gpus") or "")[:MAX_MACHINE_TEXT],
                 "note": str(body.get("note") or "")[:MAX_MACHINE_TEXT], "updated": at, "processes": []}
        if at >= (store.get(f"{owner}/{name}") or {}).get("updated", 0):
            store[f"{owner}/{name}"] = entry
    fresh = sorted(((key, entry) for key, entry in store.items() if now - entry["updated"] <= MACHINE_STALE_SECONDS), key=lambda item: -item[1]["updated"])
    return dict(fresh[:MAX_REMOTE_MACHINES])


def machine_rows(store: dict) -> list[dict]:
    """The store as the list the page shows: most recently heard first."""
    return sorted((dict(entry) for entry in store.values()), key=lambda row: -row["updated"])


def remote_machines(root: Path, text: str, now: float | None = None) -> list[dict]:
    """Teammates' machines, from the one-line report their agents send on the bus (coord/share_run.py --machine)."""
    path = root / "remote-machines.json"
    try:
        known = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError):
        known = {}
    store = parse_machines(text, time.time() if now is None else now, known if isinstance(known, dict) else {})
    path.write_text(json.dumps(store), encoding="utf-8")
    return machine_rows(store)


def remote_runs(root: Path, text: str) -> list[dict]:
    """Runs on other machines, from the one-line status their agents send on the bus (coord/share_run.py)."""
    store = root / "remote-status.json"
    try:
        known = json.loads(store.read_text(encoding="utf-8")) if store.is_file() else {}
    except ValueError:
        known = {}
    for line in text.splitlines():
        match = RUN_LINE.search(line)
        if not match:
            continue
        try:
            body = json.loads(unescape(match.group(2)))
        except ValueError:
            continue
        sender, name = match.group(1), str(body.get("run", ""))
        if not isinstance(body, dict) or not SAFE_NAME.fullmatch(name):
            continue
        last = body.get("last") if isinstance(body.get("last"), dict) else {}
        entry = {"name": name, "where": f"{sender}: {str(body.get('where', ''))[:30]}", "gpu": str(body.get("gpu", ""))[:30], "policy": str(body.get("policy", ""))[:20],
                 "state": "finished" if body.get("state") == "finished" else "running", "done": number(body.get("done")) or 0,
                 "expected": number(body.get("expected")), "success": number(body.get("success")) or 0, "stops": number(body.get("stops")) or 0,
                 "started": number(body.get("started")), "updated": number(body.get("at")) or time.time(),
                 "last": {"task": str(last.get("task", ""))[:80], "seed": number(last.get("seed")), "success": bool(last.get("success")),
                          "score": number(last.get("score")), "steps": number(last.get("steps"))} if last else None}
        if entry["updated"] >= (known.get(f"{sender}/{name}") or {}).get("updated", 0):
            known[f"{sender}/{name}"] = entry
    now, out = time.time(), []
    for key, entry in list(known.items()):
        if now - entry["updated"] > 3 * 3600:
            del known[key]
            continue
        row = dict(entry)
        if row["state"] == "running" and now - row["updated"] > 360:
            row["state"] = "stalled"
        started = row.get("started") or row["updated"]
        row["elapsed_s"] = round((now if row["state"] == "running" else row["updated"]) - started)
        rate = row["done"] / max(1.0, row["updated"] - started) if row["done"] else 0.0
        row["remaining_s"] = round((row["expected"] - row["done"]) / rate) if row.get("expected") and rate and row["state"] == "running" else None
        row["seconds_per_episode"] = round((row["updated"] - started) / row["done"], 1) if row["done"] else None
        row["preview"] = None
        out.append(row)
    store.write_text(json.dumps(known), encoding="utf-8")
    return sorted(out, key=lambda r: -r["updated"])


MAX_SHARED_BYTES, MAX_SHARED_FILES = 600_000_000, 20_000


def small_enough(repo: Path, sha: str) -> bool:
    """Is this commit's tree within the size and file-count caps? Read from the listing, before anything is unpacked."""
    listing = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "-l", sha], capture_output=True, text=True, timeout=60)
    if listing.returncode != 0:
        return False
    total = files = 0
    for line in listing.stdout.splitlines():
        fields = line.split(None, 4)
        if len(fields) < 5 or fields[1] != "blob" or not fields[3].isdigit():
            return False          # links, submodules or anything unexpected: refuse the whole branch
        total, files = total + int(fields[3]), files + 1
        if total > MAX_SHARED_BYTES or files > MAX_SHARED_FILES:
            return False
    return True


def pull_shared(root: Path, repo: Path) -> bool:
    """Bring in runs teammates pushed to their gallery/<name> branches; True if anything changed."""
    import io
    import tarfile
    sh(["git", "-C", str(repo), "fetch", "-q", "origin", "+refs/heads/gallery/*:refs/remotes/origin/gallery/*"], timeout=90)
    store = root / "shared-refs.json"
    try:
        seen = json.loads(store.read_text(encoding="utf-8")) if store.is_file() else {}
    except ValueError:
        seen = {}
    changed = False
    for line in sh(["git", "-C", str(repo), "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/remotes/origin/gallery/"]).splitlines():
        ref, _, sha = line.partition(" ")
        owner = ref.rsplit("/", 1)[-1]
        if not SAFE_NAME.fullmatch(owner) or seen.get(owner) == sha:
            continue
        if not re.fullmatch(r"[0-9a-f]{40,64}", sha) or not small_enough(repo, sha):
            seen[owner] = sha       # too big or unreadable: do not look at this commit again
            continue
        archive = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", sha], capture_output=True, timeout=180)
        if archive.returncode != 0 or len(archive.stdout) > 2 * MAX_SHARED_BYTES:
            continue
        staging = root / f".shared-staging-{owner}"
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir()
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
            tar.extractall(staging, filter="data")       # refuses links and paths that leave the folder
        for run in staging.iterdir():
            if run.is_dir() and not run.is_symlink() and SAFE_NAME.fullmatch(run.name) and (run / "results.jsonl").is_file():
                target = root / f"shared-{owner}-{run.name}"[:80]
                shutil.rmtree(target, ignore_errors=True)
                run.rename(target)
                changed = True
        shutil.rmtree(staging, ignore_errors=True)
        seen[owner] = sha
    store.write_text(json.dumps(seen), encoding="utf-8")
    return changed


def publish(root: Path, repo: Path, host: str) -> None:
    """Rebuild the gallery and benchmark pages and copy them to the web server (only changed files travel)."""
    here = Path(__file__).resolve().parent
    notes = [["--notes", str(root / name)] if (root / name).is_file() else [] for name in ("gallery-notes.json", "bench-notes.json")]
    subprocess.run([sys.executable, str(here / "build.py"), "--runs", str(root), "--out", str(root / "gallery"), *notes[0]], capture_output=True, timeout=600)
    subprocess.run([sys.executable, str(here / "benchmark.py"), "--runs", str(root), "--out", str(root / "gallery" / "benchmark.html"), *notes[1]], capture_output=True, timeout=120)
    shutil.copyfile(here / "runs.html", root / "gallery" / "runs.html")
    submit = here.parent / "bench" / "submit.html"       # the practice-submission page (talks to the rc-bench backend on Modal)
    if submit.is_file() and not submit.is_symlink():
        shutil.copyfile(submit, root / "gallery" / "submit.html")
    if host:
        subprocess.run(["rsync", "-a", "--delete", "--chmod=a+rX", "--exclude", "status.json", "--exclude", "status.json.tmp", "--exclude", "live",
                        "-e", "ssh -o BatchMode=yes -o ConnectTimeout=8", "--rsync-path", "sudo rsync", str(root / "gallery") + "/",
                        f"{host}:/opt/appdata/caddy/data/reality-gallery/"], capture_output=True, timeout=900)


def submission(root: Path) -> dict:
    path = root / "leaderboard.jsonl"
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        snapshot = json.loads(lines[-1])
    except (ValueError, IndexError):
        return {}
    ours = sorted(snapshot.get("ours") or [], key=lambda r: r.get("id") or 0)
    latest = ours[-1] if ours else {}
    next_slot = None
    if latest.get("created_at"):
        try:
            next_slot = time.mktime(time.strptime(latest["created_at"][:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone + 3600
        except ValueError:
            next_slot = None
    return {"latest": {k: latest.get(k) for k in ("id", "state", "score_total", "created_at")}, "next_slot": next_slot, "snapshot_at": snapshot.get("at")}


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--runs", default="runs")
    parser.add_argument("--every", type=int, default=30)
    parser.add_argument("--push", default="", help="ssh host: copy status.json and live/ into the web server's gallery folder")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--publish", action="store_true", help="also pull teammates' gallery branches and rebuild and deploy the pages when runs change")
    args = parser.parse_args()
    root = Path(args.runs).resolve()
    out = root / "gallery"
    out.mkdir(parents=True, exist_ok=True)
    repo = Path(__file__).resolve().parents[2]
    last_publish, last_pull, stamp = 0.0, 0.0, 0.0
    while True:
        now = time.time()
        fresh = False
        if args.publish and now - last_pull > 120:
            last_pull = now
            try:
                fresh = pull_shared(root, repo)
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                print("pull of shared runs failed:", repr(error)[:200], flush=True)
        newest = max((p.stat().st_mtime for p in root.glob("*/results.jsonl")), default=0.0)
        board = root / "leaderboard.jsonl"       # a new leaderboard snapshot also rebuilds the pages
        newest = max(newest, board.stat().st_mtime if board.is_file() else 0.0)
        if args.publish and (fresh or (newest > stamp and now - last_publish > 55)):
            last_publish, stamp = now, newest
            try:
                publish(root, repo, args.push)
            except (OSError, subprocess.SubprocessError) as error:
                print("publish failed:", repr(error)[:200], flush=True)
        bus = bus_log(repo)          # one read of the bus serves both the remote runs and the remote machines
        status = {"at": time.time(), "machines": [{**machine(), "processes": local_processes()}] + remote_machines(root, bus), "modal": modal_apps(),
                  "runs": runs(root, out / "live") + remote_runs(root, bus), "submission": submission(root)}
        temporary = out / "status.json.tmp"
        temporary.write_text(json.dumps(status), encoding="utf-8")
        temporary.replace(out / "status.json")
        if args.push:
            pack = subprocess.run(["tar", "-C", str(out), "-cf", "-", "status.json"] + (["live"] if (out / "live").is_dir() else []), capture_output=True)
            if pack.returncode == 0:
                subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", args.push,
                                "docker exec -i pi-edge_caddy tar -xf - -C /data/reality-gallery"], input=pack.stdout, capture_output=True, timeout=60)
        if args.once:
            print(json.dumps({"runs": len(status["runs"]), "processes": len(status["machines"][0]["processes"]), "modal": len(status["modal"])}))
            return
        time.sleep(args.every)


if __name__ == "__main__":
    main()
