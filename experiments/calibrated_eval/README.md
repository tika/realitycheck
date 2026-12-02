# Calibrated eval: predict the judged score of a tree

One command runs a fixed pool of 396 starts on Modal and prints the predicted judged per-task scores and total,
with a range, plus the raw slices it came from:

```
R=/Users/keanu/hackathons/aienginerobot
$R/experiments/calibrated_eval/run.sh <tree> <weights> <entry> <name> [containers=120]
# e.g. run.sh <scratch>/cand-2355r <scratch>/auto/weights-b8a4275fd1 policy.router:RouterPolicy try-2355r
# PoseFit trees: entry policy.posefit_policy:PoseFitPolicy (a nested rc_sdk/rc_sdk is flattened for you)
```

By default it runs only the starts the calibration gives weight to (about 90 now; the others cannot move the
prediction); `ALL=1 run.sh ...` runs every pool start (about 590) so the run can also be used to refit.
Rows land in `runs/cal1-<name>/results.jsonl`; rerun the prediction alone with
`python3 calib.py predict runs/cal1-<name>`. An episode takes about 16 s on a GPU container and about 270 s on
a CPU one (osmesa). Modal GPUs were scarce tonight (our apps sat at 0-1 GPU tasks while other agents ran);
`RC_MODAL_GPU=""` gives CPU containers, which schedule at once: about 5 minutes for the default job list at
120 containers, about 25 for ALL=1.

Nothing here comes from the judges' starts or hidden packs (RULES.md:66-67). The pool is built from public
material, our own inference of the hidden families, randomisation and teammates' blind wordings. The calibration
uses only the judged per-task totals of our own submissions.

## The pool (gen_pool.py, manifest.json: 288 starts; manifest_core6.json: 108)

| family (judged column) | starts | slices |
|---|---:|---|
| tray (public 1)    | 36 | the pack's `bolt_to_tray` x profile {pub, eval, wide}, 12 seeds each |
| fixture (public 2) | 36 | the pack's `bolt_and_nut_to_fixture`, same |
| stack (hidden 1)   | 54 | layout {pad, off} x wording {canon, para, blind} x profile {pub, eval, wide}, 3 starts per cell |
| stand (hidden 2)   | 54 | same |
| ring (hidden 3)    | 54 | same |
| pair (hidden 4)    | 54 | same, all 9 bolt x nut sizes, orders any / bolt first / nut first |
| harsh / negated (manifest_ch.json) | 192 | profile `harsh` (extreme light, fixture 6 cm / 30 deg, the engine cap, camera 3 cm / 3 deg, 4 touching clutter) x all wordings, and wording `neg` (negated / plural phrasings) x every profile; not yet in the fit (runs in progress at 02:00) |
| Tika Core-6        | 108 | P1, P2 and Tika's 4 hidden proxies (da78b6f), seeds 100-111 public + 6 eval seeds |

- layout `pad` = the practice matrix pads with 1.7 cm jitter and spawn swap; `off` = uniform over the table,
  accepted by the engine's own loader.
- wording `canon` = the practice wording; `para` = our paraphrase pools (judgelike/gen.py); `blind` =
  organiser-style wordings our teammates wrote without our parser in view (natalie's `routing_heldout.json`, the
  committed 78 of her blind sets, plus `experiments/integration/wordings.py` EXTRA). The scene is made to match the
  words (sizes, the named pose, a decoy bolt only when the bolt is named by size).
- profile: every start resets with `{"profile": "eval"}` and its pack folder `pool/<pub|eval|wide>/profiles/eval.json`
  decides what that means: public ranges, our eval guess (judgelike), or wide (Joon's WIDE ranges, fixture and
  clutter near the engine caps).

## Calibration (calib.py, calibration.json)

Per family, the prediction is a weighted mean of the cell means with product weights
w(layout) x w(wording) x w(profile) on a 0.25 grid, chosen to get the five judged trees in the judged order
first (fewest discordant pairs), then the smallest mean absolute error. An offset and a blend with the Core-6
family mean are kept only where they lower the leave-one-tree-out (LOO) error. LOO = refit on four trees and
predict the fifth.

Calibrated on #148 (policy-58fc8dfa6d), #159 (cand-2200b), #174 (cand-2249f), #187 (cand-2355r), all
policy.router:RouterPolicy, and #200 (tika 22fa952, PoseFit). Values are judged / LOO prediction / raw pool mean:

| family | #148 | #159 | #174 | #187 | #200 | LOO MAE |
|---|---|---|---|---|---|---:|
| tray    | 99.7 / 91.2 / 74.1 | 99.8 / 98.8 / 76.2 | 99.9 / 99.3 / 82.2 | 99.9 / 99.3 / 82.2 | 78.2 / 95.4 / 94.4 | 5.6 |
| fixture | 60.7 / 59.4 / 53.5 | 61.0 / 60.8 / 57.6 | 59.8 / 58.7 / 55.5 | 43.4 / 66.9 / 59.4 | 42.9 / 34.5 / 42.6 | 6.9 |
| stack   | 19.8 / 5.3 / 6.8   | 77.9 / 59.7 / 35.2 | 57.9 / 53.8 / 39.4 | 56.2 / 47.9 / 40.5 | 79.8 / 68.4 / 34.6 | 11.3 |
| stand   | 93.6 / 47.1 / 33.9 | 46.8 / 47.0 / 41.3 | 46.8 / 74.3 / 37.3 | 46.8 / 52.9 / 52.4 | 72.7 / 73.1 / 58.4 | 16.1 |
| ring    | 0.1 / 9.7 / 7.5    | 22.0 / 0.1 / 6.2   | 67.6 / 68.4 / 81.4 | 67.6 / 68.5 / 81.4 | 39.7 / 36.7 / 51.1 | 7.2 |
| pair    | 3.8 / 8.2 / 13.8   | 58.3 / 53.8 / 20.0 | 58.3 / 53.5 / 29.4 | 58.3 / 52.7 / 33.0 | 3.8 / 5.2 / 27.9   | 4.1 |
| total   | 42.0 / 32.0 / 27.6 | 58.5 / 50.1 / 36.0 | 63.2 / 66.6 / 52.4 | 60.8 / 62.4 / 56.5 | 51.9 / 50.7 / 49.4 | 4.95 |

Ranking of the five totals (judged: 174 > 187 > 159 > 200 > 148):
- in-sample fit: 174 > 187 > 159 > 200 > 148, the judged order exactly (fit MAE on the total 3.6);
- leave-one-tree-out: 174 > 187 > 200 > 159 > 148, one swapped pair (159 vs 200: 50.1 vs 50.7, judged 58.5 vs 51.9);
- raw pool, no calibration: 187 > 174 > 200 > 159 > 148, two swapped pairs;
- the practice 136 had #187 (76.6) over #174 (66.9), and Tika's Core-6 in our harness gives
  200 > 187 > 174 > 159 > 148, four swapped pairs of ten (total MAE 9.6).

Chosen weights (calibration.json): tray = public profile; fixture = 0.75 eval + 0.25 wide; stack = pad, blind,
wide, blended 50/50 with Core-6 stack; stand = 0.75 off-pad, paraphrase, public; ring = 0.75 off-pad, 0.75 blind,
public/eval; pair = pad, blind, public. A shared-weights variant (one weight set for all hidden families,
`calib.py fit --shared`, calibration_shared.json) did worse: LOO total MAE 7.4, three swapped pairs.

## Tika's material (origin/tikadevin/posefit-integrated da78b6f, read only)

- Core-6 in our harness (core6_check.py, runs/c6-*): PoseFit #200 scores 75.6 weighted (public seeds 77.6),
  not the 56.26 Tika reports from their own harness and weights path. Against the judges it tracks worse than our
  pool: per-task MAE about 21 under our family mapping and 20 under Tika's (their H2 = washer on bolt, H3 = stand),
  total ranking four discordant pairs. It only earned weight on stack (blend 0.5).
- Router stress test, 66 cases (router_stress.py binds rc_v1's words to the scene the way rc_v1 does from words
  alone; PoseFit uses Tika's own route_task_detailed): #148, #159, #174, #187 all 35/66 (they share the rc_v1
  parser; stack synonyms 0/4, seat-first 1/4, sizing 2/7), natalie cand-0157 (3a7df4c) 48/66, PoseFit #200 and
  da78b6f 33/66 (ring synonyms 0/4). It does not separate the four router trees, whose judged totals span 42-63,
  so it is a parser coverage check, not a predictor.

## Robustness of the chosen weights

The fit is free to put all of a family's weight on one cell of 3 frozen starts (pair: pad / blind / public;
stack: pad / blind / wide). With a floor on the effective number of starts behind each family
(`calib.py fit --neff N`), the leave-one-tree-out result degrades:

| floor (starts) | LOO total MAE | LOO swapped pairs (of 10) |
|---:|---:|---:|
| 1 (shipped, calibration.json) | 4.95 | 1 |
| 6  | 6.33 | 2 |
| 12 (calibration_neff12.json) | 6.21 | 2 |
| 27 | 6.76 | 2 |
| raw pool mean, no weights | - | 2 |

So the ranking gain over the raw pool rests on a few small cells. They are refitted inside each LOO fold, so the
LOO numbers do account for that choice, but only five trees stand behind it. The next check, once the second
independent pool (manifest_cb.json, same design, new starts) has run on all five trees: fit on cal1, score on cb.

## Honest limits

- Five judged trees, about 5 to 20 free weights per family: the in-sample table is overfitted by construction.
  Trust the LOO column, and even that is slightly optimistic: the offset, the Core-6 blend and the per-family
  (rather than shared) mode were chosen by looking at LOO errors.
- Judged per-task scores are 4 repetitions on fixed starts; the public rows show they are near binary
  (fixture reps are about 78 or 8). One repetition moves a hidden task by about 25 points, so no pool can get
  below roughly 10 points per hidden task. The predicted ranges (pool sampling band widened by the LOO RMSE) are
  wide for that reason: stand about +-34, stack and pair about +-25.
- Four of the five trees share most of their code, so the calibration learns mostly the router family; a tree
  that fails in a new way (a new parser, a new controller) may be mispredicted. PoseFit is the one outsider.
- Judged tray 78.2 for #200 comes from one repetition at 3 points; nothing in the pool predicts it.
- Hidden 1-4 = stack, stand, ring, pair is our inference. Core-6 #148 fits Tika's swapped mapping (H2 ring) better
  on h2/h3; we did not change the mapping, it is one tree.
- GPU availability varies; run.sh falls back on whatever Modal schedules.

Files: gen_pool.py (pool), run_pool.py (Modal runner), calib.py (fit / predict / table), core6_check.py,
router_stress.py, run.sh, routing_heldout.json (natalie's held-out wordings, copied from
origin/natalie/router-robust-routing), tika_core6/ (Tika's 4 proxies), manifest_cb.json (a second independent
pool, same design, different generator seed, for re-fitting with more data).
