"""Talk to the Reality Check dashboard from a terminal: check a run, the cooldown, the rank; submit.

    python rc.py status            # our latest submissions and their state
    python rc.py cooldown          # seconds until the team may submit again
    python rc.py rank
    python rc.py rules             # the run rules the dashboard is enforcing right now
    python rc.py watch 49          # poll one submission until it is scored or fails
    python rc.py submit --repo https://github.com/<you>/<repo> --weights https://huggingface.co/<you>/<repo> --ref main

How it logs in: the dashboard has no API key. It uses your browser's login cookie
(`__Secure-authjs.session-token`). Put that cookie's value, alone, in ~/.config/rc-submit/cookie
(mode 600) or in the RC_SESSION_COOKIE variable. It is your personal login: never send it over the
bus, never commit it. `python rc.py login-from-har <file.har>` copies it out of a browser capture
without printing it.

`submit` spends the team's one submission per hour, so it refuses unless the cooldown is zero and
you pass --yes, and it prints exactly what it will send first.

Standard library only. Endpoints were read from a browser capture of the dashboard on 28 Nov 2026;
they are not a documented API and may change.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SITE = "https://www.aiengine.exchange"
EVENT = os.environ.get("RC_EVENT_SESSION", "045d4495-f69a-4c4a-bd6c-91b3394e84c3")   # the hackathon, not a login
COOKIE_NAME = "__Secure-authjs.session-token"
COOKIE_FILE = Path.home() / ".config" / "rc-submit" / "cookie"
FINAL_STATES = {"scored", "failed", "rejected", "cancelled", "error", "completed"}
TIMEOUT = 30


def cookie() -> str:
    value = os.environ.get("RC_SESSION_COOKIE", "").strip()
    if not value and COOKIE_FILE.is_file():
        value = COOKIE_FILE.read_text(encoding="utf-8").strip()
    if not value:
        sys.exit(f"no login: put your dashboard session cookie in {COOKIE_FILE} (see the top of this file)")
    return value


def call(path: str, body: dict | None = None) -> object:
    request = urllib.request.Request(
        f"{SITE}/api/sessions/{EVENT}/rc/{path}",
        data=json.dumps(body).encode() if body is not None else None,
        method="POST" if body is not None else "GET",
        headers={"Cookie": f"{COOKIE_NAME}={cookie()}", "Origin": SITE, "Accept": "application/json",
                 "Content-Type": "application/json", "User-Agent": "rc-submit-cli"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.loads(response.read().decode() or "null")
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")[:400]
        hint = "  (login cookie missing or expired: log in again in the browser and refresh it)" if error.code in (401, 403) else ""
        sys.exit(f"dashboard answered {error.code} for {path}: {detail}{hint}")
    except urllib.error.URLError as error:
        sys.exit(f"could not reach the dashboard: {error.reason}")


def line(row: dict) -> str:
    sha = (row.get("resolved_commit_sha") or "")[:7]
    extra = row.get("queue_status") or ""
    progress = row.get("progress")
    if progress:
        extra = json.dumps(progress)[:160]
    return (f"#{row['id']}  {row['state']:10s} {row.get('created_at', '')[:19]}  {row.get('repo_url', '').split('github.com/')[-1]}@{sha}"
            f"  by {row.get('submitted_by')}  {extra}")


def show(row: dict) -> None:
    print(line(row))
    for key in ("score", "result", "results", "log", "requeue_notice", "completed_at"):
        if row.get(key) not in (None, "", [], {}):
            print(f"  {key}: {json.dumps(row[key])[:1500]}")


def login_from_har(path: str) -> None:
    with open(path, encoding="utf-8") as handle:
        entries = json.load(handle)["log"]["entries"]
    values = [c["value"] for e in entries for c in e["request"].get("cookies", []) if c["name"] == COOKIE_NAME]
    if not values:
        sys.exit(f"no {COOKIE_NAME} cookie in that capture (some browsers leave cookies out: export 'with sensitive data')")
    COOKIE_FILE.parent.mkdir(parents=True, exist_ok=True)
    COOKIE_FILE.write_text(values[-1] + "\n", encoding="utf-8")
    COOKIE_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)
    print(f"saved your login cookie to {COOKIE_FILE} (mode 600), not shown. The capture file still holds it: delete the capture.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("status", "cooldown", "rank", "rules", "me"):
        commands.add_parser(name)
    watch = commands.add_parser("watch")
    watch.add_argument("id", type=int)
    watch.add_argument("--every", type=int, default=60)
    har = commands.add_parser("login-from-har")
    har.add_argument("path")
    submit = commands.add_parser("submit")
    submit.add_argument("--repo", required=True, help="public GitHub repository URL")
    submit.add_argument("--weights", required=True, help="public Hugging Face model URL")
    submit.add_argument("--ref", default="main")
    submit.add_argument("--yes", action="store_true", help="really submit: spends the team's hourly submission")
    args = parser.parse_args()

    if args.command == "login-from-har":
        login_from_har(args.path)
    elif args.command == "status":
        for row in call("submissions?limit=10"):
            show(row)
    elif args.command == "cooldown":
        print(json.dumps(call("submission-cooldown")))
    elif args.command in ("rank", "rules"):
        print(json.dumps(call(args.command), indent=1))
    elif args.command == "me":
        answer = call("me")
        print(f"team: {answer['team']['name']} (id {answer['team']['id']}), logged in as {answer['user']['name']}")
    elif args.command == "watch":
        last = ""
        while True:
            rows = [row for row in call("submissions?limit=20") if row["id"] == args.id]
            if not rows:
                sys.exit(f"submission {args.id} is not in the team's latest 20")
            if line(rows[0]) != last:
                last = line(rows[0])
                show(rows[0])
                sys.stdout.flush()
            if rows[0]["state"] in FINAL_STATES:
                return
            time.sleep(args.every)
    elif args.command == "submit":
        body = {"ref": args.ref, "repo_url": args.repo, "weights_repo": args.weights}
        wait = call("submission-cooldown").get("remaining_seconds", 0)
        print("would send:", json.dumps(body))
        if wait:
            sys.exit(f"cooldown: {wait} s until the team may submit again. Nothing sent.")
        if not args.yes:
            sys.exit("dry run: nothing sent. Add --yes to submit (this spends the team's submission for the hour).")
        answer = call("submissions", body)
        print(json.dumps(answer, indent=1)[:1500])


if __name__ == "__main__":
    main()
