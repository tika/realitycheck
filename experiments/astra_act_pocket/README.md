# Wrist-guided M36 nut placement

This specialist moves to a repeatable survey pose and estimates the M36 nut centre, face orientation, edge or flat pose, and hex pocket pose from one wrist JPEG. It ranks template matches with a learned patch classifier. A second network refines the pick position and orientation. A regression on the visible fixture outline estimates the pocket position and yaw. When the nut stands on an edge the controller tips it onto a flat, returns to the survey pose, and looks again. It then calls the existing team pick and seat stages.

The checkpoint contains the vision networks, a fixture regressor and template patches. At runtime it reads the instruction, wrist image and robot proprioception. Simulator object poses, orientations and fixture transforms label the training data and support offline diagnostics. Actions come from the team's feedback controller.

## Integration

The tested base is `natalie/cand-1948` commit `07c6646bf644ac14b48c8fea501fb747302f73b3`. Copy the code overlay into that checkout, keep its existing `rc_v1` weights, and add `m36_pose.pt` at the root of its weights directory. The manifest entry point is `experiments.astra_act_pocket.entry:PocketPolicy`. The overlay includes its nominal robot model and the original asset licenses. The frozen team detector snapshot is `nfc22/realitycheck-policy@9f4e5857b8bcb7ad0fa86a1a6640d11f6652060a`.

Only an explicitly identified M36 nut or pocket activates the specialist. When a pair instruction allows either order it attempts the nut first. Ordered instructions retain their original sequence. Other tasks follow the base policy. The public fixture task uses an M30 nut, so this checkpoint does not address its judged score.

## Reproduction

Use the published contestant engine, the contestant SDK, PyTorch, OpenCV, SciPy, Pillow and the team's YOLO runtime. The local experiment ran on the organizer pack `b19c5a62` with force stops enforced. The two practice task JSON files are provided by the team's synthetic-data suite. With that suite installed under `~/.local/share/realitycheck/synthetic-data/tasks`, run from the overlaid team checkout.

```sh
export RC_SAFETY_STOP=enforce
export RC_WEIGHTS_DIR=/path/to/combined/weights
python -m experiments.astra_act_pocket.compare team pocket_36 17400 16
python -m experiments.astra_act_pocket.compare specialist pocket_36 17400 16
python -m experiments.astra_act_pocket.compare team pair_24_36_any 920 4
python -m experiments.astra_act_pocket.compare specialist pair_24_36_any 920 4
```

`scenes.py` records labeled wrist views with the actual per-episode fixture pose copied into the scratch renderer. `vision.py` trains the landmark and pose model. `ranker.py` trains the discriminator on hard negatives, including distractor nuts and gripper features. `bench.py` compares perception with oracle inputs for isolated placement. `compare.py` drives normal policy entry points and sends their actions through the engine parser.

## Matched local rollouts

| Practice panel | Team mean | Specialist mean | Team completions | Specialist completions |
| --- | ---: | ---: | ---: | ---: |
| M36 nut, 16 held-out starts | 47.21 | 76.45 | 8/16 | 14/16 |
| M24 bolt and M36 nut, 4 development starts | 4.98 | 41.91 | 0/4 | 2/4 |
| Same pair, 4 fresh starts | 3.75 | 24.44 | 0/4 | 1/4 |

The exact scores, steps and protective-stop outcomes are in [rollouts.jsonl](rollouts.jsonl). The baseline had one force stop on the fresh paired panel. The specialist had zero protective stops across the 24 starts. The isolated candidate ran through the camera-only controller harness. Both paired variants ran through the normal policy entry point and action parser. The development panel informed a command-speed margin during descent for a lying bolt after a nut. The team controller with only the reordered goals completed 0/4 development starts. These synthetic tasks give no direct measurement of the official hidden score.

## Public fixture variant

The published fixture pairs an M16 bolt with an M30 nut. Two separate public-only entries use an M30 patch model and the published part dimensions. Their detector dependencies are the same as the M36 entry. Both pass other tasks to the frozen team policy. Each respects the order in the instruction. The gentle variant reduces commanded motion near a lying bolt during approach and descent.

Set the manifest entry point to `experiments.astra_act_pocket.entry:GentlePublicFixturePolicy` and place `m30_pose.pt` in the weights root for the gentle variant. `PublicFixturePolicy` is its faster comparison entry. To evaluate either entry use the official public task name.

```sh
python -m experiments.astra_act_pocket.compare team bolt_and_nut_to_fixture 19800 4
python -m experiments.astra_act_pocket.compare public-m30-gentle bolt_and_nut_to_fixture 19800 4
```

The M30 vision model located the nut centre to a median 0.55 mm and the pocket to 1.90 mm on 48 separately generated layouts. Rollout scores come from the organizer physics and scoring engine, with force stops enforced. The in-process harness measures robot outcomes and omits network and service response deadlines.

### Public fixture results

| Local panel | Team | Initial M30 | Gentle M30 |
| --- | --- | --- | --- |
| Development | 41.13 mean, 4/8 complete, 1 stops | 50.71 mean, 5/8 complete, 2 stops | 50.89 mean, 5/8 complete, 0 stops |
| Fresh | 25.76 mean, 1/4 complete, 0 stops | — | 42.52 mean, 2/4 complete, 0 stops |

The first eight starts exposed two bolt force stops in the initial M30 entry. The gentle variant was selected on those starts. Seeds 19800–19803 were reserved for its separate matched comparison. [Per-start scores](public-rollouts.jsonl) include completion, steps and the protective-stop readings.

## Combined candidate

`experiments.astra_act_pocket.combined:CombinedPolicy` runs the M30 public fixture controller, explicit M36 pocket controller and washer-on-bolt ACT student under one manifest. It shares the base detector between the nut controllers. The public washer-to-tray path releases with open fingers at 0.14 m. Final idle commands can be sent in groups of 16 once the controller has finished a task. The rest of the frozen team controller continues to use per-step feedback.

The bundle splits `code/` from `weights/`. Keep the two `rc_v1` detector files, both nut checkpoints and the six ring/tray student files. The contestant SDK local self-test is `python scripts/selftest.py --weights /path/to/weights` from `code/`. The offline benchmark entry point in the experiment checkout is `python -m experiments.astra_act_pocket.panel combined 20800 4`. The task files come from the team's synthetic practice suite. The package contains the deployed policy and its dependencies on team code.

## Combined policy evaluation

Both policies ran from the same starts, with force stops enforced on organizer pack `b19c5a62`. Each panel used four repetitions per task. We used the competition weighting. The two public tasks contribute 25% together. Four locally authored stand-ins contribute the other 75%.

| Panel | Weighted mean, team → combined | Completions | Protective stops | Policy calls |
| --- | ---: | ---: | ---: | ---: |
| Diagnostic | 20.31 → 45.72 | 5/24 → 13/24 | 4 → 1 | 20,094 → 9,862 |
| Confirmation | 38.35 → 65.00 | 10/24 → 18/24 | 3 → 0 | 18,038 → 10,556 |

The diagnostic panel (seeds 20800–20803) informed the washer release height. Confirmation used seeds 21020–21023, an M30 bolt for the washer and pair tasks, an M16 standing task and M30 stacking task. The packaged entry point passed ten local SDK checks. This evaluation exercised the actual camera-to-action policy and engine scoring in process. Organizer-only tasks and the official HTTP timing budget remain unmeasured.

[Scores by family](combined-results.json) · [Per-episode measurements](combined-rollouts.jsonl)

## Two-stage washer and bolt stacking

The packaged entry point is `experiments.astra_act_pocket.stackmotion:StackPolicy`. For explicit M24 and M30 assembly instructions, a wrist survey locates the washer and bore, a bounded motion seats the washer, and the large-bolt planner inserts the bolt through it. Other tasks pass to CombinedPolicy. The package includes the frozen team base and the planner change in `stack-insertion.patch`. The inference inputs are contestant-camera observations, instruction and joint positions. Training used simulator pose labels on 320 separate images. On 48 held-out wrist images, median localization error was 0.32 mm for the washer and 1.67 mm for the bore.

| Local evaluation | Previous combined | Updated policy | Full completions | Protective stops |
| --- | ---: | ---: | ---: | ---: |
| Development stacks, 8 episodes | 5.14 | 24.46 | 0 → 2 | 1 → 0 |
| Fresh stacks, 12 episodes | 4.49 | 36.30 | 0 → 5 | 1 → 0 |
| Six-family regression, 24 episodes, weighted | 65.00 | 68.28 | 18 → 19 | 0 → 0 |

Each comparison uses matched starts and enforced protective stops. Fresh stack seeds were 23800–23805 per size. The new policy completed three of six M24 assemblies and two of six M30 assemblies. Two of the previous misses and one previous success changed outcome on the four M30 mixed-panel starts. The five other task families reproduced their previous scores. The mixed panel uses the earlier regression scenes at 21020–21023. The official hidden-task score and service response timing remain unmeasured.

The private release includes code and weights. Set `RC_WEIGHTS_DIR` to the extracted weights directory. For local evaluation, make the extracted policy source, the contestant SDK, the organizer engine and this evaluation module available on the Python path. Run `python -m experiments.astra_act_pocket.panel stack 23800 6 --tasks stack_24 stack_30` with `RC_SAFETY_STOP=enforce`. To reproduce the vision fit, run `stack_data` for each size on 160 training seeds starting at 22300 and 24 validation seeds starting at 23200. Run `python -m experiments.astra_act_pocket.stack_train TRAIN_DIR VAL_DIR stack_pose.npz` with both sizes present in each directory. The rebuilt weight file matched the packaged weights byte for byte.

[Summary](stack-results.json) · [Paired episode results](stack-rollouts.jsonl) · [Private package](https://github.com/tika/realitycheck/releases/tag/jooncodex-stack-83e402b)

## Stacks with an unspecified bore size

When the instruction asks for the matching bore, the two side goal images show which bore receives the assembly. A 5 KB linear classifier reads neutral metal around the cyan fixture in those views. The controller uses the predicted size for washer placement and bolt selection. A single explicit diameter takes precedence, and conflicting diameters or low visual confidence leave the decision to the baseline controller. The weights were trained on 160 goal-image pairs. On 56 held-out pairs the classifier chose the right bore each time. It made the correct choice on all 56 tests when the goal was switched to the other size, and on 56 brightness-adjusted pairs.

Each episode below used the identical instruction “Centre the washer over the matching bore, then insert the matching bolt through it.” The practice evaluator supplied the actual goal images, camera observations and robot state for each layout. The comparison uses the previous stacking release, the same physical starts and enforced protective stops.

| Stack panel | Previous mean | New mean | Full completions | Protective stops |
| --- | ---: | ---: | ---: | ---: |
| Diagnostic, 8 starts | 11.81 | 32.25 | 1 → 3 | 1 → 1 |
| Fresh, 12 starts | 15.75 | 46.56 | 2 → 7 | 1 → 2 |

The six fresh M24 runs went from zero to three completions, and the six M30 runs went from two to four. These panels evaluate one wording and two assembly sizes. They do not measure the official task mix or HTTP deadline. The new package passed all ten contestant SDK checks.

Use the release entry point `experiments.astra_act_pocket.goal_stack_policy:GoalStackPolicy`. To reproduce the classifier, run `stack_goal_data` for each of `stack_24` and `stack_30` with the output directory, task, first seed 25100 and count 108. Run `python -m experiments.astra_act_pocket.stack_goal_train DIRECTORY stack_goal.npz 25100 80 28`. In the existing evaluation setup, run `python -m experiments.astra_act_pocket.panel goal-stack 26900 6 --tasks stack_24 stack_30 --unsized-stack` using the release weights and policy source. The baseline uses the same command with `stack` as the policy selector.

[Paired results](goal-stack-results.json) · [Per-episode records](goal-stack-rollouts.jsonl) · [Private package](https://github.com/tika/realitycheck/releases/tag/jooncodex-goal-stack-f215cd0)

## Leaning bolts in washer-and-bolt assemblies

Three reproduced force stops occurred while the gripper descended for the bolt. The simulator recorded a leaning bolt in all three scenes. The policy had selected a lying grasp. Reducing the approach speed prevented stops but lost one completion on a twelve-episode development panel.

The released policy registers the fixture from the wrist view used for washer pickup. It projects possible bolt head and tip positions along the fixture face and scores the corresponding image patches with a learned model for each diameter. A confident detection supplies a 3D leaning grasp. The policy uses the observed fixture pose again when inserting the bolt. A 320-image training set supplied the endpoint labels. On 48 held-out wrist images the model detected all 14 leaning bolts and produced one false positive. Median head-position error on the true detections was 4.2 mm, and the 90th percentile was 6.1 mm.

| Matched local panel | Previous mean | New mean | Assemblies or tasks completed | Protective stops |
| --- | ---: | ---: | ---: | ---: |
| Diagnostic stacks, 12 starts | 46.56 | 64.14 | 7 → 10 | 2 → 0 |
| Development stacks, 12 starts | 42.17 | 58.83 | 6 → 9 | 2 → 0 |
| Confirmation stacks, 12 starts | 53.41 | 60.55 | 8 → 9 | 3 → 0 |
| Fresh packaged stacks, 16 starts | 46.91 | 55.14 | 9 → 11 | 0 → 0 |
| Six-family regression, 24 starts, weighted | 68.28 | 71.09 | 19 → 20 | 0 → 0 |

The four stack panels use the generic matching-bore instruction and compare against `f215cd0`. Their starting seeds are 26900, 28100, 30300 and 31600 respectively, repeated for both diameters. The six-family comparison uses the earlier `83e402b` package and the previously evaluated regression layouts. All 20 non-stack episodes reproduced their earlier scores. The nine additional stack completions across 52 starts include development episodes. The sixteen fresh starts were run directly through the packaged implementation. The organizer engine enforced its protective stops. Official task composition and service timing remain unmeasured.

The private release includes the complete offline entry `experiments.astra_act_pocket.lean_stack:LeanStackPolicy`, its dependencies, and a separate copy of `face_scan.npz`. Rebuild the vision weights by recording the same datasets as `stack_data` above and running `python -m experiments.astra_act_pocket.lean_scan_train TRAIN_DIR VAL_DIR stack_pose.npz face_scan.npz`. The rebuilt weights matched the release byte for byte. Use `python -m experiments.astra_act_pocket.panel lean-stack 31600 8 --tasks stack_24 stack_30 --unsized-stack` for the fresh stack panel with the release code and weights. The package passed all ten contestant SDK checks.

[Scores](lean-stack-results.json) · [Matched episodes](lean-stack-rollouts.jsonl) · [Private package](https://github.com/tika/realitycheck/releases/tag/jooncodex-lean-stack-da1ca2d)

On the separately run team practice starts 900–907 per size, the packaged policy completed 11/16 explicitly sized stacks with mean 55.94 and 0 protective stops. The summary includes the per-start records.

## Standing the M16 bolt in the tray

The wrist silhouette distinguishes a short upright bolt from a lying one. The controller accepts a complete upright M16 silhouette at the selected bolt location, then holds the bolt vertically and releases it 44 mm higher after settling. On the investigated failure the shorter bolt brought the gripper into contact with the fixture as it descended. The new entry loads the previous release weights. It passed all ten contestant SDK checks.

| Matched practice starts | Previous mean | New mean | Completions | Protective stops |
| --- | ---: | ---: | ---: | ---: |
| M16 development, 4 | 47.12 | 71.96 | 2 → 3 | 0 → 0 |
| M16 confirmation, 8 | 23.71 | 60.83 | 2 → 5 | 1 → 0 |
| M16 fresh packaged evaluation, 12 | 23.84 | 57.03 | 3 → 7 | 1 → 0 |
| M16 team practice starts, 8 | 47.72 | 73.03 | 4 → 6 | 1 → 1 |
| Six-family regression, 24, weighted | 71.09 | 75.74 | 20 → 21 | 0 → 0 |

The development starts also appear in the six-family panel. Fresh M16 seeds were 37400–37411. Team seeds were 900–907. The protective stop on team seed 903 occurred on the same lying grasp in both versions. A separate leaning-grasp experiment completed zero of three diagnostic starts and was excluded from the package. The official score and inference timing on the judging machine are unmeasured.

To reproduce the fresh comparison, run the previous and new releases with their respective code and weights. Select `lean-stack` for the previous release and `stand-pose` for this one. For the new release use `python -m experiments.astra_act_pocket.panel stand-pose 37400 12 --tasks stand_16` with the repository evaluation module and `RC_SAFETY_STOP=enforce`.

[Private package](https://github.com/tika/realitycheck/releases/tag/jooncodex-stand-pose-3939e2d) · [Scores](stand-pose-results.json) · [Matched episodes](stand-pose-rollouts.jsonl)

## Wrist-guided M24 nut placement

The offline M24 specialist locates the nut and its matching hex pocket from the overhead wrist image. An image patch classifier distinguishes the requested nut from nearby parts. A second network estimates the pick location, orientation, and whether the nut is standing on edge. A regression model estimates the pocket position and orientation. The policy uses the existing feedback controller for tipping, picking and placement. It activates for an explicitly sized M24 nut or M24 pocket. Instructions with relative size or proximity qualifiers continue through the previous policy.

The training split contains 240 newly rendered wrist views of paired assemblies and 160 of single-nut placement. In 48 held-out paired images, the median errors were 0.72 mm at pickup and 2.66 mm at the pocket. The image classifier selected the correct nut within seven pixels in 44 of those 48 images, 47 of 48 independently rendered single-nut scenes, and 125 of 128 further mixed-bolt scenes. Simulator poses supplied training labels and isolated diagnostic measurements. The released policy receives contestant observations.

| Comparison with 3939e2d | Previous score | M24 specialist | Full completions | Protective stops |
| --- | ---: | ---: | ---: | ---: |
| M24 development, 12 episodes | 8.44 | 57.46 | 1 → 8 | 10 → 0 |
| Held-out M24, 18 episodes | 7.24 | 59.20 | 1 → 13 | 11 → 1 |
| Fresh packaged M24, 8 episodes | 1.49 | 45.04 | 0 → 4 | 6 → 0 |
| Cross-size practice, 72 episodes, weighted | 63.41 | 64.94 | 38 → 42 | 15 → 6 |

The 18 held-out episodes used six starts per task. Single-nut placement improved from 0 to 6 completions, nut-first M16-bolt/M24-nut pairs from 1 to 3, and bolt-first M30-bolt/M24-nut pairs from 0 to 4. The remaining stop occurred during lowering on the nut-first task. In the eight fresh packaged episodes, the new policy completed three of four single-nut placements and one of four two-part assemblies.

The cross-size panel covers four starts per configuration, all nine unordered bolt/nut size combinations, three standing-bolt sizes, two ring sizes, two stack sizes and both public tasks. Twelve M24 pair rows were measured for both policies. Sixty rows outside the route reuse their measured baseline scores. Each task family's mean receives the published public or hidden weight. Keanu separately reported 57.91 on a 136-start team benchmark for the preceding release 3939e2d. These two panels use different task mixes. The official score for this release is unknown.

On the two ordered pair variants Keanu identified, a separate packaged comparison on practice starts 900–907 improved the mean from 8.03 to 27.04. The M16-bolt/M24-nut, nut-first task went from 1/8 to 2/8 completions. The M24-bolt/M24-nut, bolt-first task went from 0/8 to 3/8. Protective stops fell from 13 to 2 across those 16 episodes. Both remaining stops were on practice start 906, one in each scene.

To reproduce the training data, run the repository's `scenes` module into the same `train` directory for `pair_24_24_any 41000 240` and `pocket_24 43000 160`. Run `python -m experiments.astra_act_pocket.vision ROOT base.pt --steps 900`, followed by `python -m experiments.astra_act_pocket.ranker ROOT base.pt m24_pose.pt`. Put the ranked checkpoint at the weights root. To run the packaged detector and controller, use `experiments.astra_act_pocket.small_nut:SmallNutPolicy`. The repository's panel command for the final holdout is `python -m experiments.astra_act_pocket.panel small-nut 48200 4 --tasks pair_24_24_any pocket_24` with force stops enforced. The package passed all ten contestant SDK checks.

[Private package](https://github.com/tika/realitycheck/releases/tag/jooncodex-m24-pocket-ae63018) · [Summary](small-nut-results.json) · [Paired episodes](small-nut-rollouts.jsonl)

### Independent team test and detection fix

Keanu's independent test on 136 starts reported a weighted 59.31 for ae63018, up from 57.91 for 3939e2d. It gained four pair completions and lost none (86/136 overall, compared with 82/136). Both had zero protective stops on that panel. The original ae63018 did trip protective stops on three of our separate practice cases: nut-first M16/M24 at 45702 and 906, and bolt-first M24/M24 at 906.

The standalone follow-up ZIP adds Natalie's one-line detection identity fix to ae63018. When a higher-confidence observation of the second nut arrived, the original chooser compared two NumPy arrays for equality and raised an exception. The regression check here supplies the packaged chooser with three detections of two physical nuts. It reproduced the exception on the old package and returned the higher-confidence detection on the fixed package. All ten contestant SDK checks passed. Only policy/rc_v1/policy.py changed in the archive. The 59.31 result belongs to the preceding ZIP. The team chose its goal-image-aware router for the upcoming judged submission.

[Detection-fix release](https://github.com/tika/realitycheck/releases/tag/jooncodex-m24-identity-b1c6158)

### M24 descent experiment

A separate 31-start test compared ae63018 with a 6 mm higher M24 release, with and without a 0.09 m/s limit on the commanded lead during final descent. On 23 diagnostic starts, raising the release alone removed three force stops and cost one assembly completion. Adding the descent limit removed the same three stops while preserving all 11 completions. On eight separate regression starts, both changes preserved the four baseline completions. Mean scores with the combined change moved from 41.61 to 41.70 on the diagnostic starts and from 45.04 to 44.87 on the regression starts. The public-facing score effect remains uncertain. The detection-fix release uses the original motion. [Matched results](m24-descent-results.json)

## M30 nut placement on the judged router

The M30 specialist identifies the nut and pocket from the wrist image. Its vision model used 320 wrist images from the public fixture task and 256 new images of M30 pockets and bolt-and-nut pairs. Target positions from the simulator provided training labels. At evaluation the policy follows the competition observation API. The goal-image reader on the team router still chooses the goals and their order. When it selects an explicitly sized M30 nut and matching pocket, the specialist takes over for that goal. It leaves an additional 20 mm of space before lowering the gripper to tip an edge-standing nut.

| Local simulator comparison | Previous mean | Candidate mean | Completions | Protective stops |
| --- | ---: | ---: | ---: | ---: |
| Standalone vs b1c6158, 16 development starts | 25.26 | 59.30 | 4 → 12 | 1 → 0 |
| Packaged standalone vs b1c6158, 24 held-out starts | 24.62 | 41.89 | 6 → 12 | 0 → 0 |
| Team router 7f926c0, 16 fresh starts | 41.18 | 50.79 | 8 → 10 | 0 → 0 |
| Same team router, 8 M16-bolt/M30-nut starts | 23.42 | 24.18 | 2 → 2 | 0 → 0 |

All comparisons use the same initial scene for each pair of policies, enforce force stops, and average task scores within the indicated panel. The fresh router panel consists of four starts each for M16/M30 nut first, M30/M30 bolt first, M24/M30 either order, and M30 nut alone. The M24/M30 variant lost one completion, and M30/M30 gained two. Across the 16 starts the candidate gained four successes and lost two. The eight additional M16/M30 starts used the either-order variant. These M30-specific panels do not estimate the full weighted leaderboard. Keanu reported the team's official judged result for the unmodified router, run 159, as 58.54.

Using exact part poses, the original controller seated all three flat nuts and missed all three edge-standing nuts. Moving the starting point 20 mm back solved all six diagnostic starts. With camera observations on the standalone development panel, using that adjustment with the old model cost one completion. Training the mixed-scene model as well raised completions to 12. Allowing a second push with the original geometry produced the same nine completions as the first wrist specialist. On 32 held-out paired wrist images, the new model located 32 nuts within 5 mm, up from 28. Pocket centres within 5 mm fell from 30 to 26.

The standalone release includes code and weights. To try the integration on the team router, apply m30-router-7f926c0.patch to 7f926c0 and place the separate m30_pair_pose.pt release asset at lean_stack/m30_pair_pose.pt in weights snapshot b8a4275. On the standalone release the checkpoint goes in the weights root. Both packages passed all ten contestant SDK checks. To regenerate the 256 additional images with the scenes module, use the four task names pair_16_30_nb, pair_24_30_bn, pair_30_30_any, and pocket_30, with 64 seeds per task starting at 54000. Train vision.py for 900 steps with the existing public M30 examples included, then run the ranker module for its 600 updates.

[Private release and checkpoint](https://github.com/tika/realitycheck/releases/tag/jooncodex-medium-pocket-12afec8) · [Practice scores and diagnostic results](medium-nut-results.json) · [Paired episode records](medium-nut-rollouts.jsonl) · [Router patch](m30-router-7f926c0.patch)

## Public fixture recovery on run 159

The first attempt uses the existing team policy. When that attempt finishes before step 880, the robot lets the parts settle, returns to its survey pose, and compares its wrist image with the target. It makes one further attempt if exactly one requested placement still looks open and that placement is the M30 nut. If the first attempt tipped the nut off an edge, the retry uses the wrist-trained M30 controller. Otherwise the retry uses the original camera controller. A training loss or a detector hit alone earns no credit in the evaluation.

Apply public-m30-retry.patch directly to keanucz/realitycheck-policy revision 7f926c0. The patch is self-contained. Use weights snapshot nfc22/realitycheck-policy at b8a4275 and add m30_pair_pose.pt from the private M30 release at lean_stack/m30_pair_pose.pt. This variant dedicates the learned M30 route to public fixture recovery. The private release's earlier m30-router-7f926c0.patch is a separate integration for other tasks.

With the patched policy and local engine on the Python path, run the evaluator below. The fixture simulator receives the public seed. The policy receives only the normal competition packet. When recovery is eligible, the evaluator replays every command up to the point where the base policy would hold, verifies the exact simulator state hash matches, and runs the original hold command to the same episode limit. This accounts for first-pass variation caused by the team's wall-clock perception budget.

```sh
RC_SAFETY_STOP=enforce RC_WEIGHTS_DIR=/path/to/weights python public_fixture_replay.py 900 20
```

[Public fixture patch](public-m30-retry.patch) · [Replay evaluator](public_fixture_replay.py) · [Required M30 checkpoint](https://github.com/tika/realitycheck/releases/tag/jooncodex-medium-pocket-12afec8)

### Recovery measurements

| Fixture comparison against the original terminal hold | Completions | Mean task score | Protective stops |
| --- | ---: | ---: | ---: |
| Public recovery patch, 28 practice starts | 21/28 → 23/28 | 60.58 → 65.33 | 0 → 0 |
| Same public recovery logic, 28 fresh starts | 21/28 → 21/28 | 59.80 → 59.80 | 1 → 1 |
| Model on every eligible retry, 36 other fresh starts | 23/36 → 24/36 | 52.21 → 54.08 | 0 → 0 |

The 28 practice starts include development examples. The 28 fresh starts ran the same public retry logic in two packages. Their one protective stop occurred in the first attempt, before the retry decision. In the other 36 fresh starts, the one rescue occurred after the first attempt had tipped an edge-standing nut. Across four separately selected diagnostic failures the pose-dependent retry completed three, including scores of 7.50 → 74.10 and 7.66 → 74.07. These diagnostics overlap the practice starts.

Replacing the entire first nut placement was level at 20/28 in a separate matched-start comparison. Giving the specialist control as soon as either camera detected an edge-standing nut was level at 4/7 on selected starts. The delivered patch passed all ten local SDK checks. Applying its diff to a clean copy of the team base reproduced the evaluated package exactly.

[Scores by panel](public-fixture-recovery-results.json) · [Individual runs and original-hold scores](public-fixture-recovery-rollouts.jsonl)
