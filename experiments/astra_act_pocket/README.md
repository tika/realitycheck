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
