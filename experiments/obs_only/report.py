"""Publish observation-only scores and selected full replays to the local gallery."""

import argparse, json, os, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def update(out, source, holdouts, render_videos):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for f in sorted(source.glob("*/result.json")):
        r = json.loads(f.read_text())
        key = f.parent.name
        r["group"] = (
            "Fresh starts" if r["seed"] in holdouts else "Previously used starts"
        )
        rows.append(r)
        dest = out / key
        dest.mkdir(exist_ok=True)
        for name in ["result.json", "start.jpg"]:
            shutil.copyfile(f.parent / name, dest / name)
    if render_videos:
        sys.path.insert(0, str(ROOT.parent / "astra_public"))
        import render

        render.ROOT = source / "replay_inputs"
        starts = render.ROOT / "starts"
        starts.mkdir(parents=True, exist_ok=True)
        for r in rows:
            scene = f"{r['task']}-{r['seed']}"
            folder = source / scene
            dest = out / scene / "replay.mp4"
            if dest.exists():
                continue
            shutil.copyfile(folder / "start.jpg", starts / (scene + "-right.jpg"))
            render.render(folder)
            shutil.copyfile(folder / "replay.mp4", dest)
        return update(out, source, holdouts, False)
    sections = []
    for kind in ["Previously used starts", "Fresh starts"]:
        rr = [r for r in rows if r["group"] == kind]
        if not rr:
            continue
        table = []
        for r in rr:
            key = f"{r['task']}-{r['seed']}"
            name = "Tray" if "tray" in r["task"] else "Fixture"
            link = (
                f"<a href='{key}/replay.mp4'>Watch replay</a>"
                if (out / key / "replay.mp4").is_file()
                else ""
            )
            goals = (
                ", ".join(
                    k.replace("_", " ") for k, v in r["goals"].items() if v["met"]
                )
                or "None"
            )
            table.append(
                f"<tr><th>{name} · {r['seed']}</th><td>{'Pass' if r['success'] else 'Incomplete'}</td><td>{goals}</td><td>{r['score']:.2f}</td><td>{r['seconds']:.1f} s</td><td>{r['policy_wall_seconds']:.1f} s{' (over 90 s)' if r['policy_wall_seconds'] > 90 else ''}</td><td><a href='{key}/result.json'>Record</a> {link}</td></tr>"
            )
        sections.append(
            f"<h2>{kind}</h2><p>{sum(r['success'] for r in rr)} completed out of {len(rr)} scored starts.</p><div><table><tr><th>Task · seed</th><th>Outcome</th><th>Seated parts</th><th>Score</th><th>Simulation</th><th>Policy time</th><th>Evidence</th></tr>{''.join(table)}</table></div>"
        )
    overview_rows = []
    for task, title in (
        ("bolt_to_tray", "Tray"),
        ("bolt_and_nut_to_fixture", "Fixture"),
    ):
        groups = []
        for kind in ("Previously used starts", "Fresh starts"):
            subset = [r for r in rows if r["task"] == task and r["group"] == kind]
            groups.append(
                f"{sum(r['success'] for r in subset)} / {len(subset)}"
                if subset
                else "Pending"
            )
        overview_rows.append(
            f"<tr><th>{title}</th><td>{groups[0]}</td><td>{groups[1]}</td></tr>"
        )
    overview = (
        "<h2>Completed placements</h2><div><table><tr><th>Task</th><th>Previously used starts</th><th>Fresh starts</th></tr>"
        + "".join(overview_rows)
        + "</table></div>"
    )
    runtime = ""
    receipt = source / "runtime-checks.json"
    if receipt.is_file():
        shutil.copyfile(receipt, out / receipt.name)
        checks = json.loads(receipt.read_text())
        details = []
        for r in checks["episodes"]:
            title = "Tray" if r["task"] == "bolt_to_tray" else "Fixture"
            details.append(
                f"<li>{title} · seed {r['seed']} · {'Pass' if r['success'] else 'Incomplete'} · {r['policy_calls']} HTTP calls in {r['policy_wall_seconds']:.1f} s · {r['cpu_threads']} CPU threads{' · over the 90 s budget' if r['policy_wall_seconds'] > 90 else ''}</li>"
            )
        runtime = (
            "<h2>Official Linux policy image</h2><p>These local CPU checks used the v13 policy image with external networking disabled. The public simulator sent observations to its HTTP endpoint.</p><ul>"
            + "".join(details)
            + "</ul><a href='runtime-checks.json'>Runtime records</a>"
        )
    spec_link = ""
    if (source / "run-spec.json").is_file():
        shutil.copyfile(source / "run-spec.json", out / "run-spec.json")
        spec_link = " · <a href='run-spec.json'>Seeds, weights and policy hashes</a>"
    if (source / "verification.txt").is_file():
        shutil.copyfile(source / "verification.txt", out / "verification.txt")
        spec_link += " · <a href='verification.txt'>Action replay verification</a>"
    text = (
        """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width, initial-scale=1'><title>Observation-only Qwen controller</title><style>*{box-sizing:border-box}body{margin:auto;max-width:1140px;padding:28px clamp(16px,4vw,54px) 60px;background:#f7f7f2;color:#182820;font:16px/1.5 system-ui}h1{letter-spacing:-.05em;font-size:clamp(32px,6vw,64px);line-height:1.06}h2{margin:30px 0 4px}p{max-width:80ch}a{color:#235c42}div{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:8px 5px;border-bottom:1px solid #cdd5ca;text-align:left}</style><a href='/'>Replay gallery</a><h1>Observation-only Qwen controller</h1><p>Qwen selects an object when there are multiple right-camera candidates. The controller takes a single candidate directly for a single requested part. The controller moves the wrist for a second look, fits the public part and fixture drawings to the pixels, and drives the six joints using measured palm and joint positions. The scorer runs in another process. Only the competition observation crosses into the policy. Development used labeled public practice scenes to check calibration. Fresh starts were held out while developing this controller.</p>"""
        + overview
        + "".join(sections)
        + runtime
        + "<p>These are local public-task simulations. Each row records one completed evaluation. Placement outcomes come from the simulator. Reported policy time includes the local observation and action round trips and excludes model loading. The judge allows 90 seconds of cumulative requests per episode. A placement above that limit is a simulation result only.</p><a href='scores.json'>Download all scored records</a>"
        + spec_link
        + "</html>"
    )
    for name, content in (
        ("scores.json", json.dumps(rows, indent=2)),
        ("index.html", text),
    ):
        temporary = out / f".{name}.{os.getpid()}.tmp"
        temporary.write_text(content)
        temporary.replace(out / name)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--holdouts", type=int, nargs="+", default=list(range(610, 614)))
    p.add_argument("--render", action="store_true")
    a = p.parse_args()
    update(a.out, a.source, a.holdouts, a.render)
