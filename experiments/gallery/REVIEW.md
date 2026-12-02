# Gallery Dashboard Review and Redesign Notes

## Blunt review of the app before these changes

1. **Three disconnected mini-apps instead of one dashboard.** `index.html`, `benchmark.html`, and `runs.html` each rolled their own palette (even the dark theme CSS variables differed between `build.py` and `benchmark.py`), their own header layout, and zero cross-links between a run in one page and the same run in another.
2. **No unified concept of a "Policy run".** Judged submissions lived in a cramped table halfway down `benchmark.html`, finished practice runs lived as raw thumbnail walls on `index.html`, and in-progress runs lived on `runs.html`. You could not look at one chronological list of runs to see what was tested and how well it scored.
3. **`runs.html` buried the score completely.** The live runs page showed episode counts, protective stops, and a 9-field grid of plumbing stats, with no aggregated contest score, no per-task breakdown, and no indication of how a running policy compared against judged submissions.
4. **Machine telemetry hijacked the live runs view.** Local macOS processes (`bus monitor`, `pull request watcher`, `simulator engine` ports) and Modal ephemeral apps sat right under active runs at equal visual weight, cluttering the page when someone just wanted to see policy performance.
5. **No run detail view matching the hackathon dashboard.** Clicking an episode in `index.html` showed one episode's frames, but there was no page for a run as a whole: no big headline score, no lifecycle status strip, no public vs hidden task breakdown, no grouped repetitions table, and no "What was run" summary.
6. **Raw `index.html` dumped every episode of every run onto one page.** With 232-episode Modal runs, landing on a flat grid of hundreds of thumbnails made it hard to orient yourself or compare runs at a glance.
7. **Media-less episodes disappeared from `index.html`.** `build.py` dropped any `results.jsonl` row whose episode folder had no JPEG frames, creating silent discrepancies between episode counts in `index.html` and `benchmark.html`.
8. **Progress and time remaining were easy to misread.** `runs.html` split episode count, elapsed time, and remaining time across separate small grid cells instead of stating progress plainly (such as "37 of 232 episodes, about 4 min left"), and `modal[0].name` rendered blank when Modal returned `null`.
9. **No guidance on how to start or share a practice run.** Teammates looking at the dashboard had no way to see the exact `modal_runs.py` command, required `RC_*` environment variables, or `coord/share_run.py` workflow.
10. **Security checks were inconsistent across scripts.** `build.py` carefully used `read_log()` (`O_NOFOLLOW`, `S_ISREG`, size cap), whereas `benchmark.py` and `status.py` called `.read_text()` directly on `results.jsonl`, `run.json`, and `leaderboard.jsonl`.

## What was changed

- **Added `experiments/gallery/shared.py`**: single source of truth for the dark theme tokens (`#101418`, `#1a2028`, `#2c3642`, `#efefef`, `#9c9c9c`, chart series `#338ced` / `#e76624` / `#00a888`, status `#0aac23` / `#dc3c3d` / `#fbb315`), sticky 4-tab header (`Policy runs`, `Leaderboard`, `Capabilities`, `System`), single-column `<640px` mobile rules, ISO timestamp parsing, and the contest `project()` / `task_scores()` aggregation helpers.
- **Redesigned `experiments/gallery/build.py` (`index.html`)**:
  - New **Policy runs** home page combining judged submissions (from `runs/leaderboard.jsonl`) and practice runs (from `runs/<name>/` plus live-only runs from `status.json`), sorted newest first with running runs surfaced at the top.
  - Each run card shows its headline score (judged total or projected total), clear badge (`Judged`, `Practice (Modal L40S)`, `Practice (local)`), state pill, commit SHA, timestamp, live progress bar and plain-English ETA ("37 of 232 episodes, about 4 min left"), and 6 per-task score chips (`Tray`, `Fixture`, plus `H1..H4` or `Stack`/`Ring`/`Stand`/`Pair`).
  - Polls `status.json` every 10 s to update running practice runs and judged submission status live without reloading, while guarding against older `status.json` overwriting newer static builds.
  - Added in-page **Run detail** view (`#run=judged-<id>` / `#run=practice-<name>`) modeled on the hackathon dashboard: big score, status strip (`Received -> Validating -> Queued -> Starting -> Running -> Scored` for judged; `Started -> Running -> Scored` for practice), Public tasks and Hidden tasks / stand-ins cards, the weighted-mean sentence, grouped repetitions table (with precision, steps, points, protective stops), episode videos and frames grid + modal dialog, and Resources / "What was run" cards.
  - Added an honest collapsible **Start a practice run** panel with the exact `modal_runs.py` environment variables, copyable command, and a note about `coord/share_run.py`.
  - Preserved all CLI arguments, `SAFE_NAME`, `read_log()`, `copy_frame()`, `episode()`, symlink refusal, `--out` safety guards, and HTML escaping. Added `sanitize_json()` so non-finite floats cannot break embedded JSON.
- **Restyled `experiments/gallery/benchmark.py` (`benchmark.html`)**:
  - Adopted the shared dark theme and 4-tab navigation, splitting **Leaderboard** (`#leaderboard`) and **Capabilities** (`#capabilities`) cleanly via hash tabs.
  - Preserved all chart calculations (leaderboard bar chart, score vs top 3 over time, scoring curve, projected practice totals, capability matrix) while restyling to thin marks, labelled values, fixed colour order (`#338ced`, `#e76624`, `#00a888`), legends on all multi-series charts, and hover tooltips.
  - Made run names and judged IDs link straight into `index.html#run=...`.
  - Switched `load_snapshots()` and `load_runs()` to read through `read_log()` and validate names with `SAFE_NAME`.
- **Rebuilt `experiments/gallery/runs.html` as the secondary System tab**:
  - Shares the exact look and top navigation (`System` active), putting local machines, processes, Modal apps, and collector health here as secondary operational details, with obvious offline/stale banners and links from live runs into `index.html#run=practice-<name>`.
- **Minimally updated `experiments/gallery/status.py`**:
  - Kept all existing collected fields and CLI behavior intact; added only `"scores": task_scores(rows)` to local run entries in `status.json` so live running practice runs update their projected score and per-task chips in real time, and switched `results.jsonl`/`run.json` reads to `read_log()`.

## What could not be run or verified (test checklist)

No shell commands, Python runs, or browser checks were executed during this redesign (file tools only). A human or another agent should verify:

1. **Python syntax and imports**: run `python3 -m py_compile experiments/gallery/shared.py experiments/gallery/build.py experiments/gallery/benchmark.py experiments/gallery/status.py` to confirm zero syntax errors or circular imports.
2. **End-to-end build against real runs and `sample/` data**:
   - Run `python3 experiments/gallery/build.py --runs <runs> --out <tmp_out>` and `python3 experiments/gallery/benchmark.py --runs <runs> --out <tmp_out>/benchmark.html`, copy `runs.html` and `sample/status.json` into `<tmp_out>`, and serve over HTTP.
   - Verify no JS console errors on `index.html`, `index.html#run=judged-102`, `index.html#run=practice-...`, `benchmark.html`, `benchmark.html#capabilities`, and `runs.html`.
3. **Live polling merge edge cases**:
   - Test with `status.json` missing (404), stale (`at` older than 120 s), and fresh with a `running` run whose `done` increases every 10 s.
   - Confirm that watching a `replay.mp4` inside the episode `<dialog>` on a Run detail view is not interrupted when the 10 s `status.json` poll fires.
   - Confirm that a `status.json` older than `build.py` does not revert a newly finished run back to `running`.
4. **Charts and responsive layout**:
   - Inspect all four SVG charts in `benchmark.html` for label overlap (especially long run names in Projected totals and crowded endpoints on the trend chart) and confirm hover tooltips stay inside the viewport.
   - Resize browser width under `640 px` on all four tabs and inside a Run detail page to verify single-column layout with no unwanted horizontal page overflow.
5. **Security regression tests**:
   - Confirm symlinks in a fake run folder (symlinked folder, symlinked `results.jsonl`, symlinked `run.json`, symlinked `.jpg` / `replay.mp4`), invalid task names (`../escape`), and HTML payloads (`<img src=x onerror=alert(1)>`) in `message`, `notes`, or `repo_url` are safely refused or escaped.
