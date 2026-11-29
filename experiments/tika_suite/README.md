# Tika's eval suite on any policy tree

Tika's 24-task suite (`experiments/posefit/eval_suite/` on `origin/tikadevin/posefit-integrated`, task list
unchanged from da78b6f to c5fc123) run through our Modal harness against any tree, scored his way.

## One command

```zsh
experiments/tika_suite/run.sh <name> <policy-tree> <weights-dir> [entry] [seeds]
# e.g.
experiments/tika_suite/run.sh 174 .../cand-2249f .../auto/weights-b8a4275fd1
```

- `entry` defaults to the tree's `manifest.json` `entry_point`. `seeds` defaults to `100:104`, his 4 seeds.
  His newest ledger entry (iter 5, c5fc123) used 8 seeds, which is `100:108`. Run a second name with
  `104:108` and pass both folders to `score.py` to pool them.
- The results go to `runs/tsuite-<name>/results.jsonl` (one row per episode, gallery format, with videos).
  The script prints the score at the end. To score again or pool runs:
  `python3 experiments/tika_suite/score.py runs/tsuite-174 runs/tsuite-174-s2`.
- 24 containers per run, one per suite task (P1 and P2 are the builtin public tasks `bolt_to_tray` and
  `bolt_and_nut_to_fixture`, the other 22 are pack folders). Keep at most 3 runs going at once (80 containers).
- A tree whose `rc_sdk/` is a packaged layout (`rc_sdk/pyproject.toml` + `rc_sdk/rc_sdk/`) is unwrapped
  automatically, and a tree's `experiments/` is mounted when present (Tika's 22fa952 imports it).

To rebuild the task packs from a newer suite commit:

```zsh
W=$(mktemp -d); git archive <commit> experiments/posefit/eval_suite experiments/posefit/hidden_proxies | tar -x -C $W
rm -rf experiments/tika_suite/tasks && python3 -I experiments/tika_suite/build_tasks.py $W experiments/tika_suite/tasks
```

## Why the first attempt failed

`runs/tsuite-174` and `runs/tsuite-B` printed the engine's argparse usage because the engine refused the
pack: `ts_h1.json: bad task 'h1_washer_bolt_stack': unknown fields`. That had three causes:

1. The converted files carried an extra `id` key. `TableTask.from_json` rejects unknown fields.
2. `--tasks ts_h1` names a task that does not exist. The engine registers a pack task under its `task_id`
   (`h1_washer_bolt_stack`), not under the file name.
3. All 22 files were mounted as one `--task-packs` folder. His hidden tasks reuse wire ids 1 to 4 (H1 and H4
   are both wire 1), and the engine refuses duplicate wire ids within one catalog.

The fix: `build_tasks.py` writes each task unchanged (his `task_id`, `wire_id` and `visibility`) to its own
folder, `tasks/<task_id>/<task_id>.json`. `modal_suite.py` gives each container only its own task's folder.

## How faithful it is to his `modal_eval_suite.py`

`modal_suite.py` is a copy of `experiments/gallery/modal_runs.py` with these changes, to match his runner:

| His runner | Here |
|---|---|
| `RC_SAFETY_STOP=enforce` (default) | `RC_SAFETY_STOP=enforce` by default (override with `RC_SAFETY_STOP=measure`) |
| loop to `done` or 1200 steps | same; the gallery's 60-step hold shortcut is removed |
| obs `task_id` = `env.task.task_id`, hidden visibility | same: the engine serves his `task_id`, hidden packs |
| score = final step score, seeds 100.. | same (rounded to 0.1 rather than 0.01) |
| Core-6 = (P1 + P2 + 1.5 x (H1+H2+H3+H4)) / 8 | `score.py`, same formula over per-task means |
| pstops = episodes with a protective stop; >150 N = peak TCP force over 150 | same, from the engine's `info` |

Remaining differences: the policy runs over the engine's HTTP API (as the judges run it), not in-process; the
engine is our `pack-new/reality-check-practice/engine`, not his local `reality-check-env` checkout; GPUs are
L40S/A10G/L4 rather than T4; and his weights come from his Modal volume (`models_v2/yolo11s-seg_img960_mr4_ep60`)
while we use the `rgb_seg_best.pt` judged in #200.

## Results, 29 Nov 02:25, seeds 100..103, RC_SAFETY_STOP=enforce

Rebuild with `python3 <scratchpad>/tsuite_table.py` (add `--8` once the `runs/tsuite-<n>-s2` runs, seeds 104..107, are in).

| version | P1 | P2 | H1 | H2 | H3 | H4 | Core-6 | RT mean | RT pass | eps | pstops | >150N | P1 measure | Core-6 w/ P1 measure | judged |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tika 22fa952 (#200) | 28.0 | 61.7 | 2.1 | 85.9 | 92.3 | 62.9 | 56.8 | 32.1 | 23/68 | 92 | 21 | 21 | 101.6 | 66.0 | 51.88 |
| Tika da78b6f (his baseline code) | 28.0 | 61.7 | 2.1 | 85.9 | 92.3 | 62.9 | 56.8 | 32.2 | 23/68 | 92 | 21 | 21 | not run | not run |  |
| Tika c5fc123 | 78.6 | 62.6 | 84.2 | 86.2 | 92.3 | 41.1 | 74.6 | 77.4 | 60/68 | 92 | 5 | 5 | 104.5 | 77.8 |  |
| #148 | 2.5 | 25.7 | 2.7 | 95.9 | 47.6 | 5.2 | 31.9 | 33.1 | 26/72 | 96 | 10 | 10 | 48.8 | 37.7 | 42.03 |
| #174 | 3.1 | 60.1 | 21.8 | 93.8 | 47.6 | 60.6 | 49.9 | 60.7 | 50/72 | 96 | 6 | 6 | 97.7 | 61.7 | 63.2 |
| #187 | 3.1 | 60.3 | 23.9 | 93.8 | 89.0 | 61.5 | 58.2 | 60.6 | 50/72 | 96 | 6 | 6 | 97.7 | 70.0 | 60.84 |
| natalie final (0157nf) | 3.1 | 75.6 | 77.4 | 88.8 | 67.6 | 77.3 | 68.2 | 58.5 | 49/72 | 96 | 7 | 7 | 97.6 | 80.0 |  |
| Joon e191ef4 | 75.7 | 60.8 | 78.6 | 93.8 | 47.6 | 60.6 | 69.7 | 58.8 | 49/72 | 96 | 1 | 1 | 75.7 | 69.7 |  |
| variant B (combo/treeB) | 3.1 | 60.1 | 21.8 | 93.8 | 47.6 | 59.8 | 49.7 | 58.9 | 48/72 | 96 | 10 | 10 | 97.7 | 61.5 |  |

- Validation: Tika's 22fa952 tree scores 56.8 here against the 56.26 baseline in his ledger. His da78b6f tree
  (the code his baseline ran) gives the same score on every task, so the runs are deterministic.
- His c5fc123 crashes on rt17_ring_toss_m24 here (`KeyError('bolt')`, both seed runs): a standing bolt that
  perception never finds falls through to `g.on` in `general_controller.py:432`. 22fa952 crashes the same way.
  Those tasks are missing from their red-team counts (68 episodes, not 72). His 81.39 used 8 seeds and his own
  weights. We have not reproduced it yet: we get 74.6 on 4 seeds, and H4 loses 2 of 4 to 155 N stops.
- Enforce mode decides P1: every router tree (#148, #174, #187, natalie, B) hits 165 to 264 N on bolt_to_tray
  and is stopped at about step 200 (score 3). In measure mode (how judged runs count it, `runs/tsm-*`), #174
  #174, #187 and B score 97.7 on P1, which gives Core-6 61.7, 70.0 and 61.5. Joon's tree never goes over 150 N there.
- Ranking against judged: judged order is #174 > #187 > #200 > #148. Enforce Core-6 gives #187 > #200 > #174 > #148.
  With P1 in measure mode the order is #187 70.0 > #200 66.0 > #174 61.7 > #148 37.7: the judged top two are still swapped, and #200 still ranks above #174.
