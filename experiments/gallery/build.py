"""Build a static gallery of simulator runs: one page, every episode's frames, filter by run and outcome.

    python3 experiments/gallery/build.py --runs runs --out runs/gallery

Reads every folder under --runs that has a results.jsonl (written by experiments/pixel_pick/offline_batch.py)
and copies the right-camera and wrist-camera frames of each episode. Standard library only. The output is
plain files: open index.html, or serve the folder with any web server.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import stat
import time
from pathlib import Path

VIEWS = ("right", "wrist")
MAX_FRAME_BYTES = 5_000_000      # a 640x360 JPEG is about 40 kB: anything huge is not a camera frame
MAX_LOG_BYTES = 50_000_000
MAX_VIDEO_BYTES = 40_000_000      # a 15 s side-by-side replay is 1 to 3 MB
VIDEO_NAME = "replay.mp4"
SAFE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,80}")     # a task id or run folder name: no path separators
STAGE_ORDER = ("start", "after-approach", "after-descend", "after-close", "after-lift", "after-carry", "after-lower",
               "after-release", "after-retreat", "after-wait", "goal")

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>robot go brrrr: run gallery</title>
<style>
:root { color-scheme: dark; --bg:#101418; --card:#1a2028; --line:#2c3642; --text:#e6ebf0; --dim:#93a1b0; --ok:#3fb27f; --bad:#e0605a; --warn:#d9a441; }
* { box-sizing: border-box; }
body { margin:0; font:14px/1.45 -apple-system, "Segoe UI", Roboto, sans-serif; background:var(--bg); color:var(--text); }
header { padding:14px 18px; border-bottom:1px solid var(--line); position:sticky; top:0; background:var(--bg); z-index:5; }
h1 { font-size:17px; margin:0 0 4px; } .sub { color:var(--dim); font-size:12px; }
nav a { color:var(--text); margin-right:14px; text-decoration:none; border-bottom:2px solid transparent; padding-bottom:2px; } nav a.on { border-color:#338ced; }
.bar { display:flex; gap:8px; flex-wrap:wrap; margin-top:10px; }
button, select { background:var(--card); color:var(--text); border:1px solid var(--line); border-radius:6px; padding:5px 10px; font:inherit; cursor:pointer; }
button.on { border-color:var(--text); }
main { padding:14px 18px 60px; }
.run { margin:0 0 22px; } .run h2 { font-size:15px; margin:0 0 2px; } .tally { color:var(--dim); font-size:12px; margin-bottom:8px; }
.grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(230px, 1fr)); gap:10px; }
.ep { background:var(--card); border:1px solid var(--line); border-radius:8px; overflow:hidden; cursor:pointer; }
.ep img { width:100%; display:block; aspect-ratio:16/9; object-fit:cover; background:#000; }
.ep .meta { padding:6px 8px; font-size:12px; } .ep .why { color:var(--dim); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.when { color:var(--dim); font-size:11px; font-weight:400; font-variant-numeric:tabular-nums; }
.tag { display:inline-block; padding:0 6px; border-radius:4px; font-weight:600; }
.ok { background:var(--ok); color:#06261a; } .bad { background:var(--bad); color:#2b0705; } .warn { background:var(--warn); color:#2b1c00; }
dialog { width:min(1180px, 96vw); max-height:94vh; background:var(--bg); color:var(--text); border:1px solid var(--line); border-radius:10px; padding:0; }
dialog::backdrop { background:rgba(0,0,0,.7); }
.dh { padding:10px 14px; border-bottom:1px solid var(--line); display:flex; justify-content:space-between; gap:12px; align-items:start; position:sticky; top:0; background:var(--bg); }
.frames { padding:12px 14px; display:grid; grid-template-columns:repeat(auto-fill, minmax(330px, 1fr)); gap:10px; }
.frames figure { margin:0; } .frames img { width:100%; border-radius:6px; display:block; } .frames figcaption { font-size:12px; color:var(--dim); padding-top:2px; }
.video { padding:12px 14px 0; } .video video { width:100%; border-radius:6px; background:#000; display:block; }
pre { margin:0 14px 14px; padding:10px; background:var(--card); border-radius:6px; font-size:12px; white-space:pre-wrap; word-break:break-word; }
</style></head><body>
<header><h1>robot go brrrr: run gallery</h1>
<nav><a class="on" href="index.html">Run gallery</a><a href="benchmark.html">Benchmark</a><a href="runs.html">Live runs</a></nav>
<div class="sub">Built __BUILT__. __COUNT__ episodes in __RUNS__ runs. Simulator frames, right and wrist cameras; runs marked with a play sign have a sped-up video. Team only: do not share the link.</div>
<div class="bar"><select id="run"></select>
<button data-f="all" class="on">All</button><button data-f="ok">Success</button><button data-f="bad">Failed</button><button data-f="stop">Protective stop</button>
<select id="order"><option value="new">Newest first</option><option value="old">Oldest first</option><option value="seed">By seed</option></select></div></header>
<main id="main"></main>
<dialog id="dlg"><div class="dh"><div id="dt"></div><button id="close">Close</button></div><div class="video" id="dv"></div><div class="frames" id="df"></div><pre id="dj"></pre></dialog>
<script>
const DATA = __DATA__;
let filter = "all", run = "all", order = "new";
const el = (t, c, h) => { const e = document.createElement(t); if (c) e.className = c; if (h !== undefined) e.innerHTML = h; return e; };
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const kind = e => e.success ? "ok" : (e.stop ? "stop" : "bad");
function tag(e) { return e.success ? `<span class="tag ok">${typeof e.score === "number" ? e.score.toFixed(1) : "ok"}</span>` : e.stop ? '<span class="tag warn">stop</span>' : '<span class="tag bad">fail</span>'; }
function draw() {
  const main = document.getElementById("main"); main.innerHTML = "";
  for (const r of DATA) {
    if (run !== "all" && run !== r.name) continue;
    const eps = r.episodes.filter(e => filter === "all" || kind(e) === filter || (filter === "bad" && kind(e) === "stop"));
    eps.sort(order === "seed" ? (a, b) => (a.seed ?? 0) - (b.seed ?? 0) : order === "old" ? (a, b) => a.at - b.at : (a, b) => b.at - a.at);
    const box = el("section", "run");
    box.append(el("h2", "", esc(r.name) + ' <span class="when">' + esc(r.span) + '</span>'), el("div", "tally", esc(r.tally)));
    const grid = el("div", "grid");
    for (const e of eps) {
      const card = el("div", "ep");
      card.innerHTML = `<img loading="lazy" src="${esc(e.thumb)}" alt=""><div class="meta">${tag(e)} seed ${esc(e.seed)} · ${esc(e.kind || e.task)}${e.steps ? " · " + esc(e.steps) + " steps" : ""}<div class="why">${esc(e.why)}</div><div class="when">${e.video ? "&#9654; video · " : ""}${esc(e.when)}</div></div>`;
      card.onclick = () => open(r, e); grid.append(card);
    }
    box.append(grid); main.append(box);
  }
}
function open(r, e) {
  document.getElementById("dt").innerHTML = `<b>${esc(r.name)} · seed ${esc(e.seed)}</b> ${tag(e)}<div class="sub">${esc(e.when)} · ${esc(e.instruction)}</div><div class="sub">${esc(e.why)}</div>`;
  const f = document.getElementById("df"); f.innerHTML = "";
  const v = document.getElementById("dv"); v.innerHTML = "";
  if (e.video) { v.innerHTML = `<video src="${esc(e.video)}" controls autoplay muted loop playsinline></video><div class="sub">Right camera and wrist camera, 4 times real speed. Use the player menu for other speeds.</div>`; }
  for (const [label, src] of e.frames) { const fig = el("figure"); fig.innerHTML = `<img loading="lazy" src="${esc(src)}" alt=""><figcaption>${esc(label)}</figcaption>`; f.append(fig); }
  document.getElementById("dj").textContent = JSON.stringify(e.row, null, 1);
  document.getElementById("dlg").showModal();
}
const closeDialog = () => { document.getElementById("dv").innerHTML = ""; document.getElementById("dlg").close(); };
document.getElementById("close").onclick = closeDialog;
document.getElementById("dlg").addEventListener("cancel", () => { document.getElementById("dv").innerHTML = ""; });
const sel = document.getElementById("run"); sel.innerHTML = '<option value="all">All runs</option>' + DATA.map(r => `<option>${esc(r.name)}</option>`).join("");
sel.onchange = () => { run = sel.value; draw(); };
const ord = document.getElementById("order"); ord.onchange = () => { order = ord.value; draw(); };
for (const b of document.querySelectorAll("button[data-f]")) b.onclick = () => { filter = b.dataset.f; document.querySelectorAll("button[data-f]").forEach(x => x.classList.toggle("on", x === b)); draw(); };
draw();
</script></body></html>
"""


def number(value: object, kind: type) -> int | float | None:
    """A value from a results file as a real number, or None: run files may come from other people."""
    try:
        return kind(value) if value is not None and not isinstance(value, bool) else None
    except (TypeError, ValueError):
        return None


def stage_key(path: Path) -> tuple[int, str]:
    stem = path.stem.rsplit("-", 1)[0]
    return (STAGE_ORDER.index(stem) if stem in STAGE_ORDER else len(STAGE_ORDER), stem)


def read_log(path: Path) -> str | None:
    """The text of a results file, read through one descriptor that refuses links; None if it is not a plain, modest file."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_LOG_BYTES:
            return None
        return handle.read(MAX_LOG_BYTES).decode("utf-8", errors="replace")


def copy_frame(source: Path, target: Path, limit: int = 0) -> float | None:
    """Copy one frame without following a link at the last step; returns its modification time, or None if refused."""
    try:
        descriptor = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    with os.fdopen(descriptor, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > (limit or MAX_FRAME_BYTES):
            return None
        with open(target, "wb") as out:
            shutil.copyfileobj(handle, out)
    return info.st_mtime


def episode(row: dict, source: Path, target: Path, prefix: str, runs: Path) -> dict | None:
    """Copy one episode's frames and return what the page needs."""
    # the episode folder must be a real folder inside the runs tree: a link could point anywhere on this machine
    if source.is_symlink() or not source.is_dir() or not source.resolve().is_relative_to(runs):
        return None
    frames, newest = [], 0.0
    for view in VIEWS:
        for path in sorted(source.glob(f"*-{view}.jpg"), key=stage_key):
            if path.is_symlink() or not SAFE_NAME.fullmatch(path.name) or not path.resolve().is_relative_to(runs):
                continue      # run folders may come from other people: never follow a link out of the run
            target.mkdir(parents=True, exist_ok=True)
            modified = copy_frame(path, target / path.name)
            if modified is None:
                continue
            newest = max(newest, modified)
            frames.append([f"{path.stem.rsplit('-', 1)[0]} · {view}", f"{prefix}/{path.name}"])
    if not frames:
        return None
    video = None
    clip = source / VIDEO_NAME
    if not clip.is_symlink() and clip.exists() and clip.resolve().is_relative_to(runs):
        modified = copy_frame(clip, target / VIDEO_NAME, MAX_VIDEO_BYTES)
        if modified is not None:
            video, newest = f"{prefix}/{VIDEO_NAME}", max(newest, modified)
    right = [src for label, src in frames if label.endswith("right")]
    stop = row.get("protective_stop") or ("protective" in str(row.get("message", "")).lower() and "stop" in str(row.get("message", "")).lower())
    why = row.get("message") or row.get("failed_stage") or ""
    return {"seed": number(row.get("seed"), int), "task": str(row.get("task")), "kind": row.get("start_kind") or row.get("kind") or row.get("grasp"),
            "success": bool(row.get("success")), "score": number(row.get("score"), float), "steps": number(row.get("steps"), int), "stop": bool(stop),
            "instruction": row.get("instruction", ""), "why": str(why)[:240], "thumb": right[-1] if right else frames[-1][1],
            "frames": frames, "video": video, "at": newest, "when": time.strftime("%d %b %H:%M:%S", time.localtime(newest)),
            "row": {k: v for k, v in row.items() if k != "choice"}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--runs", default="runs")
    parser.add_argument("--out", default="runs/gallery")
    parser.add_argument("--notes", default="", help="JSON file mapping run folder name to a one-line note shown in its tally")
    args = parser.parse_args()
    runs, out = Path(args.runs).resolve(), Path(args.out).resolve()
    notes = json.loads(Path(args.notes).read_text(encoding="utf-8")) if args.notes else {}
    if out == runs or out in runs.parents or (out / "results.jsonl").exists():
        raise SystemExit(f"refusing to write the gallery to {out}: it is, or contains, the runs it reads")
    if out.exists():
        if not (out / "index.html").is_file():
            raise SystemExit(f"refusing to replace {out}: it exists and is not a gallery built by this script")
        shutil.rmtree(out)
    data, total = [], 0
    def is_run(p: Path) -> bool:
        return not p.is_symlink() and p.is_dir() and p.resolve().is_relative_to(runs) and (p / "results.jsonl").exists()

    for folder in sorted((p for p in runs.iterdir() if is_run(p)), key=lambda p: -p.stat().st_mtime):
        rows = {}
        log = read_log(folder / "results.jsonl")      # checked and read through the same descriptor
        if log is None:
            continue
        for line in log.splitlines():
            if line.strip():
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                rows[(row.get("task"), row.get("seed"))] = row      # a rerun of a seed replaces the earlier row
        episodes = []
        for (task, seed), row in sorted(rows.items(), key=lambda item: (str(item[0][0]), str(item[0][1]))):
            if not (isinstance(task, str) and SAFE_NAME.fullmatch(task) and isinstance(seed, int) and not isinstance(seed, bool)
                    and SAFE_NAME.fullmatch(folder.name)) or ".." in task:
                continue      # a task or seed that is not a plain name and a whole number could point outside the run
            entry = episode(row, folder / f"{task}-{seed}", out / "img" / folder.name / f"{task}-{seed}", f"img/{folder.name}/{task}-{seed}", runs)
            if entry:
                episodes.append(entry)
        if not episodes:
            continue
        wins, stops = sum(e["success"] for e in episodes), sum(e["stop"] for e in episodes)
        first, last = min(e["at"] for e in episodes), max(e["at"] for e in episodes)
        span = time.strftime("%d %b %H:%M", time.localtime(first)) + " to " + time.strftime("%H:%M", time.localtime(last))
        tally = f"{wins}/{len(episodes)} success, {stops} protective stops"
        if folder.name in notes:
            tally += f". {notes[folder.name]}"
        data.append({"name": folder.name, "tally": tally, "span": span, "last": last, "episodes": episodes})
        total += len(episodes)
    data.sort(key=lambda run: -run["last"])
    page = (PAGE.replace("__DATA__", json.dumps(data).replace("</", "<\\/")).replace("__BUILT__", html.escape(time.strftime("%d %b %H:%M")))
            .replace("__COUNT__", str(total)).replace("__RUNS__", str(len(data))))
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{total} episodes in {len(data)} runs -> {out / 'index.html'} ({size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
