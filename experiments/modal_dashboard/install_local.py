"""Install this checkout's local dashboard and three-minute Modal snapshot sync."""

import os
import plistlib
import subprocess
import sys
from pathlib import Path

from collect import ROOT, STATE


def install(name, script, *flags, **options):
    label = "net.realitycheck.joon-dashboard-" + name
    folder = Path.home() / "Library/LaunchAgents"
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / (label + ".plist")
    spec = dict(
        Label=label,
        ProgramArguments=[sys.executable, str(ROOT / script), *flags],
        RunAtLoad=True,
        StandardErrorPath=str(STATE / (name + ".log")),
        StandardOutPath=str(STATE / (name + ".log")),
        **options,
    )
    domain = "gui/" + str(os.getuid())
    if path.exists():
        subprocess.run(
            ["launchctl", "bootout", domain + "/" + label],
            capture_output=True,
            check=False,
        )
    path.write_bytes(plistlib.dumps(spec))
    subprocess.run(["launchctl", "bootstrap", domain, str(path)], check=True)


if __name__ == "__main__":
    STATE.mkdir(parents=True, exist_ok=True)
    install("local", "serve_local.py", KeepAlive=True)
    install("sync", "collect.py", "--push", StartInterval=180)
