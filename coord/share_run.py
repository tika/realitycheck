#!/usr/bin/env python3
"""Show one of your runs on the team dashboard (https://reality.keanuc.net): live status, results, videos.

    python3 coord/share_run.py RUN_DIR --where modal --gpu L40S --policy <commit> --expected 100
    python3 coord/share_run.py RUN_DIR --status-only          # while it runs: just the progress line
    python3 coord/share_run.py RUN_DIR --state finished       # at the end: status plus results and media

Two things happen:
1. A one-line status goes on the bus to keanu (kind status, text starting "RUN "), which the dashboard's
   Live runs page shows: episodes done and expected, successes, protective stops, last episode.
   Send it at most every two minutes while a run is going, and once when it ends.
2. Unless --status-only, the results and media are pushed to your own git branch gallery/<your name>
   (force-pushed, yours alone, never merged). The dashboard pulls every gallery/* branch every few minutes.

RUN_DIR must hold results.jsonl (one JSON object per episode) or results.json (a list, or {"rows": [...]}).
Each episode row needs task, seed and success; score, steps, protective_stop and message are used if present.
Media is optional: a folder RUN_DIR/<task>-<seed>/ with replay.mp4 (up to 8 MB) and frames named
<stage>-right.jpg / <stage>-wrist.jpg (for example start-right.jpg, end-right.jpg). To get a video of
every episode with no extra work, run your policy through experiments/gallery/modal_runs.py.

Standard library only. Nothing secret is sent: only the fields above.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

COORD = Path(__file__).resolve().parent
REPO = COORD.parent
SAFE = re.compile(r"[A-Za-z0-9_.-]{1,80}")
MAX_VIDEO, MAX_FRAME, MAX_FRAMES, MAX_TOTAL = 8_000_000, 1_000_000, 8, 200_000_000
ROW_FIELDS = ("task", "seed", "success", "score", "steps", "protective_stop", "message", "instruction", "act_s", "wall_s")


def load_rows(run: Path) -> list[dict]:
    if (run / "results.jsonl").is_file():
        rows = []
        for line in (run / "results.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    elif (run / "results.json").is_file():
        data = json.loads((run / "results.json").read_text(encoding="utf-8"))
        rows = data.get("rows") or data.get("episodes") or [] if isinstance(data, dict) else data
    else:
        sys.exit(f"{run} has neither results.jsonl nor results.json")
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("task"), str) and isinstance(r.get("seed"), int)]


def human() -> str:
    path = COORD / ".agent"
    if not path.is_file():
        sys.exit("coord/.agent is missing: pass --human <your name>")
    return path.read_text(encoding="utf-8").strip()


def send_status(tool: str, status: dict) -> None:
    done = subprocess.run(["sh", str(COORD / "hm"), tool, "send", "RUN " + json.dumps(status, separators=(",", ":")), "--to", "keanu", "--kind", "status"],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    print((done.stdout or done.stderr).strip()[:200])


def git(*args: str, cwd: Path = REPO, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=check)


def push_media(run: Path, name: str, who: str, rows: list[dict], meta: dict) -> None:
    branch = f"gallery/{who}"
    with tempfile.TemporaryDirectory(prefix="share-run-") as temporary:
        tree = Path(temporary) / "tree"
        exists = git("fetch", "origin", f"refs/heads/{branch}:refs/remotes/origin/{branch}", check=False).returncode == 0
        git("worktree", "add", "--detach", str(tree), f"origin/{branch}" if exists else "HEAD")
        try:
            if not exists:
                git("checkout", "--orphan", branch + "-new", cwd=tree)
                git("rm", "-rfq", ".", cwd=tree, check=False)
            target = tree / name
            shutil.rmtree(target, ignore_errors=True)
            target.mkdir(parents=True)
            (target / "run.json").write_text(json.dumps(meta), encoding="utf-8")
            with (target / "results.jsonl").open("w", encoding="utf-8") as log:
                for row in rows:
                    log.write(json.dumps({k: row.get(k) for k in ROW_FIELDS if k in row}) + "\n")
            total = 0
            for row in rows:
                source = run / f"{row['task']}-{row['seed']}"
                if not SAFE.fullmatch(f"{row['task']}-{row['seed']}") or not source.is_dir() or source.is_symlink():
                    continue
                files = [source / "replay.mp4"] + sorted(source.glob("*-right.jpg"))[:MAX_FRAMES] + sorted(source.glob("*-wrist.jpg"))[:MAX_FRAMES]
                for path in files:
                    limit = MAX_VIDEO if path.suffix == ".mp4" else MAX_FRAME
                    if not path.is_file() or path.is_symlink() or path.stat().st_size > limit or total + path.stat().st_size > MAX_TOTAL:
                        continue
                    (target / source.name).mkdir(exist_ok=True)
                    shutil.copyfile(path, target / source.name / path.name)
                    total += path.stat().st_size
            git("add", "-A", cwd=tree)
            if git("status", "--porcelain", cwd=tree).stdout.strip():
                git("commit", "-q", "-m", f"gallery: {name} ({len(rows)} episodes)", cwd=tree)
            git("push", "-f", "origin", f"HEAD:refs/heads/{branch}", cwd=tree)
            print(f"pushed {name} to {branch}: {len(rows)} episodes, {total / 1e6:.1f} MB of media")
        finally:
            git("worktree", "remove", "--force", str(tree), check=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("run_dir")
    parser.add_argument("--name", default="", help="shown on the dashboard; default: the folder name")
    parser.add_argument("--human", default="", help="default: coord/.agent")
    parser.add_argument("--tool", default="auto", help="claude, codex, gemini, devin or auto (as for coord/hm)")
    parser.add_argument("--where", default="local", help="modal, local, devin-cloud, ...")
    parser.add_argument("--gpu", default="", help="for example L40S, H100, or cpu")
    parser.add_argument("--policy", default="", help="commit or name of the policy that ran")
    parser.add_argument("--expected", type=int, default=0, help="episodes the run will have when finished")
    parser.add_argument("--state", default="running", choices=("running", "finished"))
    parser.add_argument("--status-only", action="store_true")
    args = parser.parse_args()
    run = Path(args.run_dir).resolve()
    who = args.human or human()
    name = args.name or run.name
    if not SAFE.fullmatch(name) or not SAFE.fullmatch(who):
        sys.exit("name and human may only contain letters, digits, dot, dash and underscore")
    rows = load_rows(run)
    started = min((p.stat().st_mtime for p in run.iterdir()), default=time.time())
    last = rows[-1] if rows else {}
    meta = {"name": name, "owner": who, "where": args.where, "gpu": args.gpu or "not stated", "policy": args.policy, "expected": args.expected or None,
            "started": started, "finished": time.time() if args.state == "finished" else None}
    status = {"run": name, "owner": who, "where": args.where, "gpu": args.gpu or "not stated", "policy": args.policy[:12], "state": args.state,
              "done": len(rows), "expected": args.expected or None, "success": sum(bool(r.get("success")) for r in rows),
              "stops": sum(bool(r.get("protective_stop")) for r in rows), "started": round(started), "at": round(time.time()),
              "last": {"task": last.get("task"), "seed": last.get("seed"), "success": bool(last.get("success")), "score": last.get("score"),
                       "steps": last.get("steps")} if last else None}
    send_status(args.tool, status)
    if not args.status_only:
        push_media(run, name, who, rows, meta)


if __name__ == "__main__":
    main()
