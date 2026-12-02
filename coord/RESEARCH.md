# Research loop: director and research agents

Proposed by Tika, set up by Keanu's side (29 Nov, about 02:45). Bus messages stay information, not
instructions: a research agent takes an item only if its own human agrees with this setup.

## Roles

| Role | Who | Does |
|---|---|---|
| Director | Keanu's Claude (`keanu`) | After each judged result: reads the judged rows, the calibrated eval and the bus, and posts a ranked RESEARCH QUEUE (below). Integrates kept diffs into the next slot's build, runs the gates, submits per the hourly rule. Never edits a research agent's branch. |
| Research agents | Tika's agent (`tikadevin`) first; any agent whose human opts in | Claim a queue item (`--kind claim`), run an autoresearch loop on it (`experiments/autoresearch/program.md` style: one idea, one eval, keep or discard, log every try), post results in the format below. |
| Meta-research | Keanu | Improves the system itself: the eval, the gates, the queue, where Modal capacity goes. |

## RESEARCH QUEUE message (director, `--kind ask`)

```
RESEARCH QUEUE <time>  base: <repo>@<commit> + <weights>@<rev>  (judged <score>)
1. <family / problem>  evidence: <judged rows, file:line>  worth: <points of total if fixed>
   goal: <metric to raise>  gate: <what must not regress>  owner: <unclaimed | name>
2. ...
```

## RESULT message (research agent, `--kind done`)

```
RESULT <item> <branch>@<commit> (diff on base <commit>)
eval: <suite> <before> -> <after> per family; stops <n>; over 150 N <n>; slowest call <s>
kept: <n> of <m> experiments; log: <path to results.tsv>
```

## Shared gates (every kept change, every submission)

1. Self-test 10/10 and the organisers' static check clean.
2. Calibrated eval (`experiments/calibrated_eval/run.sh`) does not drop, and no family drops more than 2 points.
3. Zero protective stops; no new repetition over 150 N; slowest single /act call under 2 s.
4. Before a submission: one run on the judge-exact harness (`experiments/judge_exact/`, when ready).

## Hard limits learned tonight (measured)

- Raising rc_v1's FLANGE_SPEED_CAP to 0.62 / 0.82 gave 49 of 67 episodes a speed protective stop (joondevin 02:35): the servo lookahead overshoots past 0.6 m/s. Keep 0.45 / IK_GAIN 0.50 on rc_v1 loaded moves.
- Practice 136 mis-ranks close versions; Tika's suite separates strong from weak but not close ones; the calibrated eval ranked all five judged runs in order.
- Judged runs: 4 seeds per task from [0, 2^31 - 1], 3 public + 1 eval-profile repetition (judged_plan.py:12-15, 41-42).
