# autoresearch for the Reality Check policy

Adapted from karpathy/autoresearch (cloned for reference at /Users/keanu/hackathons/autoresearch). Same idea:
one agent, a small set of files it may edit, a fixed evaluation it may not touch, one number, keep or discard,
repeat. Here the number is a prediction of the judged score, not val_bpb.

## Setup (once per run)

1. Pick a lane and a tag, e.g. `speed-nov29`. Work on a git branch `autoresearch/<tag>` of a COPY of the base
   tree (never edit the base in place): `S=<scratchpad>; cp -R <base tree> $S/ar-<tag>/tree`, then
   `git -C $S/ar-<tag>/tree init` and commit the baseline.
2. Read the files in scope for your lane (below) and `experiments/calibrated_eval/README.md`.
3. Create `$S/ar-<tag>/results.tsv` with the header
   `commit	predicted_total	stack	stand	ring	pair	tray	fixture	stops	over150	max_call_s	status	description`.
4. Run the evaluation once on the unchanged tree: that row is the baseline.

## The evaluation (read-only: do not edit it)

`experiments/calibrated_eval/run.sh <tree> <weights> <entry> <name>`: runs the calibrated pool on Modal
(about 15 minutes) and prints predicted judged per-task scores and the total. It is calibrated against the
team's judged runs; trust its ranking more than its absolute numbers. Never edit `experiments/calibrated_eval/`,
the engine, the task files, or `experiments/gallery/modal_runs.py`.

Until `run.sh` has been proven end to end, use this pair instead, both read-only:
- the judge-like suite (144 starts): `R/experiments/judgelike/run_judgelike.py --name <n> --out R/runs`, scored with
  `python3 R/experiments/judgelike/score.py R/runs/<base> R/runs/<n>`: its TOTAL is the number to raise;
- the practice 136 (`R/experiments/gallery/modal_runs.py`, public seeds 900:920 + the 12 hidden stand-ins seeds 0:8):
  a no-regression gate only (no family down more than 2 points, 0 stops, no new over-150 N, slowest call < 2 s).
A change that only helps the practice 136 is a discard.

## Lanes (edit only your lane's files; one lane per agent)

| lane | files you may edit | goal |
|---|---|---|
| speed | `policy/rc_v1/strategy.py`, `policy/rc_v1/kinematics.py`, `policy/rc_v1/insert_plan.py` (motion only) | fewer steps per completion |
| pair | `policy/rc_v1/insert_plan.py`, `policy/rc_v1/fixture.py`, `policy/rc_v1/hidden_pair*.py` | more pair and fixture completions |
| stand | `policy/rc_v1/hidden_stand.py`, `policy/rc_v1/lay_flat.py` | more stand completions |
| perception | `policy/rc_v1/perception.py`, `policy/rc_v1/fallback_detect.py`, `policy/rc_v1/fixture_refine.py` | fewer "not found" / "look failed" / wrong pose |

The parser (`instructions.py`, `instruction_words.py`) and `policy/router.py` belong to a teammate: do not edit.

## Keep or discard

Keep a change only if ALL hold, else `git reset --hard` to the last kept commit and log `discard`:
- predicted total is higher than the last kept row;
- no family drops by more than 2 points;
- zero protective stops; no new repetitions over 150 N; slowest single call under 2.0 s.
Log every experiment (keep, discard, crash) in results.tsv with a one-line description.

## Rules

- Never submit to the dashboard, never push, never upload, never post on the team bus. A human picks what ships.
- Never branch on task_id or try to learn hidden task contents (RULES.md:66-67).
- Simpler is better: an equal score with less code is a keep.
- macOS zsh; never `cd` (absolute paths, `git -C`); `ls`/`grep` are aliased: use /bin/ls, /usr/bin/grep.
- Never write an em dash in any file. Never print tokens.
- At most 30 Modal containers at a time per agent.
- Every hour, write a 5-line summary at the top of `$S/ar-<tag>/SUMMARY.md`: best kept commit, its
  predicted total, what worked, what did not.
