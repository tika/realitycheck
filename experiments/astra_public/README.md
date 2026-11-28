# Astra on the public Reality Check challenges

The final hybrid controller completed **8 of 8 public practice starts**, using the event pack’s scorer. Astra selected 12 initial grasp points from camera images before seeing poses or scores. The gripper released both bolts and both washers into the tray, and seated the M16 bolt and M30 nut together on all four fixture starts.

The first pass completed 5 of 8. We used its three fixture failures to develop the recovery motions, then reran the same public starts with Astra’s original points. These results measure performance on those eight development starts. The four organizer-only tasks and real-arm runs have no results here.

[Image choices in native camera coordinates](choices.json) · [All recorded scores](scores.csv)

## How to read the replays

The gold circles in the opening camera image show Astra’s selections. Each replay then shows the side and wrist views, elapsed simulation time, goals seated and score. Videos sample the 20 Hz trajectory at 5 Hz and include the terminal state. The overview animations run faster and hold the last frame for starts that finish early.

## Bolt or washer to tray

![Four scored practice starts](bolt_to_tray-overview.gif)

| Seed | Final score | Simulated time | Original → final goals | Evidence |
| ---: | ---: | ---: | --- | --- |
| 0 | 111.74 | 4.70 s | 1/1 → 1/1 | [Replay](runs/astra/bolt_to_tray-0/replay.mp4) · [score](runs/astra/bolt_to_tray-0/result.json) · [camera input](starts/bolt_to_tray-0-right.jpg) |
| 1 | 110.42 | 5.15 s | 1/1 → 1/1 | [Replay](runs/astra/bolt_to_tray-1/replay.mp4) · [score](runs/astra/bolt_to_tray-1/result.json) · [camera input](starts/bolt_to_tray-1-right.jpg) |
| 2 | 110.56 | 5.10 s | 1/1 → 1/1 | [Replay](runs/astra/bolt_to_tray-2/replay.mp4) · [score](runs/astra/bolt_to_tray-2/result.json) · [camera input](starts/bolt_to_tray-2-right.jpg) |
| 3 | 111.29 | 4.85 s | 1/1 → 1/1 | [Replay](runs/astra/bolt_to_tray-3/replay.mp4) · [score](runs/astra/bolt_to_tray-3/result.json) · [camera input](starts/bolt_to_tray-3-right.jpg) |

Mean final score across these four starts: **111.00**.

## Bolt and nut to fixture

![Four scored practice starts](bolt_and_nut_to_fixture-overview.gif)

| Seed | Final score | Simulated time | Original → final goals | Evidence |
| ---: | ---: | ---: | --- | --- |
| 0 | 75.11 | 39.95 s | 2/2 → 2/2 | [Replay](runs/repaired/bolt_and_nut_to_fixture-0/replay.mp4) · [score](runs/repaired/bolt_and_nut_to_fixture-0/result.json) · [camera input](starts/bolt_and_nut_to_fixture-0-right.jpg) · [first pass](runs/astra/bolt_and_nut_to_fixture-0/replay.mp4) |
| 1 | 75.10 | 52.05 s | 0/2 → 2/2 | [Replay](runs/repaired/bolt_and_nut_to_fixture-1/replay.mp4) · [score](runs/repaired/bolt_and_nut_to_fixture-1/result.json) · [camera input](starts/bolt_and_nut_to_fixture-1-right.jpg) · [first pass](runs/astra/bolt_and_nut_to_fixture-1/replay.mp4) |
| 2 | 76.06 | 40.65 s | 1/2 → 2/2 | [Replay](runs/repaired/bolt_and_nut_to_fixture-2/replay.mp4) · [score](runs/repaired/bolt_and_nut_to_fixture-2/result.json) · [camera input](starts/bolt_and_nut_to_fixture-2-right.jpg) · [first pass](runs/astra/bolt_and_nut_to_fixture-2/replay.mp4) |
| 3 | 74.26 | 48.15 s | 1/2 → 2/2 | [Replay](runs/repaired/bolt_and_nut_to_fixture-3/replay.mp4) · [score](runs/repaired/bolt_and_nut_to_fixture-3/result.json) · [camera input](starts/bolt_and_nut_to_fixture-3-right.jpg) · [first pass](runs/astra/bolt_and_nut_to_fixture-3/replay.mp4) |

Mean final score across these four starts: **75.13**.

## What executed the placements

The model selected image coordinates once per initial part. Calibration and the simulator’s grasp height convert each camera ray to an x/y target. Tika’s pinned expert supplies grasp orientation, arm kinematics, part and fixture poses, and placement feedback. Recovery grasps use the current simulated part pose. This is a local hybrid controller using privileged state.

Leaning bolts needed a different approach from bolts lying flat. The recovery moves the held bolt clear of the fixture, lays it down, then regrasps it to turn the head upright before insertion. For edge-standing nuts, the closed fingertips tip the nut onto a face before picking it up. Returning the arm home after a bolt regrasp gave it a reachable approach to the flat nut on seed 3.

Each episode calls the event engine’s bounded joint-delta step and continues until its scorer declares completion or timeout. Independent validation replays the saved commands from reset and compares every joint configuration, terminal success, individual goals and exact score. The native engine here is participant pack revision `f864e36a1fd1d948222db176a43043a7e3b8db03`. These are local scores. A judged run requires an offline submission through the event runner.

## Reproduce

Use the participant pack’s engine environment with MuJoCo, NumPy and Pillow, plus FFmpeg for video. Set `RC_ENGINE_SRC` to its engine directory. From the repository root, check out the team expert revision alongside this checkout.

```sh
git fetch origin tikadevin/es-feasibility
git worktree add --detach ../rc-public-expert 9d544904f5b23d52c0f452f162fe42d6c37f555d
export RC_EXPERT_SRC="$(cd ../rc-public-expert/experiments/es && pwd)"
export RC_ENGINE_SRC="$HOME/.local/share/realitycheck/event-pack/engine"
py="$RC_ENGINE_SRC/.venv/bin/python"
trial=experiments/astra_public
out="$(mktemp -d)"
"$py" "$trial/run.py" astra bolt_to_tray 0 1 2 3 --out "$out"
"$py" "$trial/run.py" repaired bolt_and_nut_to_fixture 0 1 2 3 --out "$out"
"$py" "$trial/verify.py" "$out"/astra/* "$out"/repaired/*
"$py" "$trial/render.py" "$out"/astra/* "$out"/repaired/*
```

To reproduce the original fixture attempts, run `run.py astra bolt_and_nut_to_fixture` with the same four seeds. Mode `reference` uses the original expert and exact simulator positions for both tasks. Mode `repaired` uses the same saved Astra picks and adds the fixture recovery motions.
