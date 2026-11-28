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
import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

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
        rows = []
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
        rows = [r for r in rows if isinstance(r, dict)]
        meta = {}
        if (folder / "run.json").is_file():
            try:
                meta = json.loads((folder / "run.json").read_text(encoding="utf-8"))
            except ValueError:
                meta = {}
        updated = log.stat().st_mtime
        started = meta.get("started") or min((f.stat().st_mtime for f in folder.iterdir()), default=updated)
        finished = meta.get("finished")
        expected = meta.get("expected")
        done = len(rows)
        state = "finished" if finished or (expected and done >= expected) else ("running" if now - updated < STALE_SECONDS else ("stalled" if meta else "finished"))
        if state != "running" and now - updated > 3600:
            continue
        rate = done / max(1.0, updated - started) if done else 0.0
        remaining = (expected - done) / rate if expected and rate and state == "running" else None
        last = rows[-1] if rows else {}
        preview = None
        if last:
            frame = folder / f"{last.get('task')}-{last.get('seed')}" / "end-right.jpg"
            if not frame.is_file():
                candidates = sorted((folder / f"{last.get('task')}-{last.get('seed')}").glob("*-right.jpg"), key=lambda p: p.stat().st_mtime)
                frame = candidates[-1] if candidates else frame
            if frame.is_file() and not frame.is_symlink() and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", folder.name):
                live.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(frame, live / f"{folder.name}.jpg")
                preview = f"live/{folder.name}.jpg?t={int(updated)}"
        wins = sum(bool(r.get("success")) for r in rows)
        out.append({"name": folder.name, "where": meta.get("where", "this Mac"), "gpu": meta.get("gpu", "none (CPU, local)"), "policy": meta.get("policy", ""),
                    "state": state, "done": done, "expected": expected, "success": wins, "stops": sum(bool(r.get("protective_stop")) for r in rows),
                    "started": started, "updated": updated, "elapsed_s": round((finished or (now if state == "running" else updated)) - started),
                    "remaining_s": round(remaining) if remaining is not None else None,
                    "seconds_per_episode": round((updated - started) / done, 1) if done else None,
                    "last": {"task": last.get("task"), "seed": last.get("seed"), "success": bool(last.get("success")), "score": last.get("score"),
                             "steps": last.get("steps")} if last else None, "preview": preview})
    return out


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
    args = parser.parse_args()
    root = Path(args.runs).resolve()
    out = root / "gallery"
    out.mkdir(parents=True, exist_ok=True)
    while True:
        status = {"at": time.time(), "machines": [{**machine(), "processes": local_processes()}], "modal": modal_apps(),
                  "runs": runs(root, out / "live"), "submission": submission(root)}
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
