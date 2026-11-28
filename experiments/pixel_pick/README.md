# Pixel pick: a model chooses pixels, IK does the rest

A model looks at one right-camera frame of an episode and returns four pixels: where to pinch the
part, two points along its axis, and the two outer round holes on the fixture block's top face. The
script turns those into a pick and place through the engine's own `/reset` and `/step`.

## Result (28 Nov, `bolt_to_tray`, seed 2, engine `f864e36a`)

| Model | How it saw the frame | Success | Score | Steps | Precision |
|---|---|---|---|---|---|
| Claude Fable 5.2 | 2x frame with pixel grid, plus magnified crops it asked for | yes | 110.4 | 103 | 1.0 |
| Gemini 4 Neon | the 2x grid frame only, in an empty folder | yes | 110.4 | 103 | 1.0 |

The two models' pixels differed by 1 px at the pinch point, 2 px at each hole, and up to 6.4 px at the
axis points (derived axis angles: see `chosen_world_xy` in each record). Full records: `results/`.

One start, one task, one seed: this shows the pipeline works end to end, not a success rate.

## What it uses, and what it does not

- Uses: the nominal camera calibration and the arm model from the pack, the fixture drawing, and the
  joint positions in each observation. A judged policy has all of these.
- Does not use: the simulator's part poses or the per-episode camera pose.
- Not usable in a judged run as it stands: the pixel chooser is a hosted model, and judged runs are
  offline. The chooser has to become a model we ship in `/weights`.

## Three things it found

1. **The 2F-140's fingertips travel about 23 mm towards the table as they close.** Closing with the
   pads just above the table drives them into it, the fingers stall at about 0.89 open, and the part is
   left behind. `Arm._finger_reach` measures the travel once and the controller backs the wrist off.
2. **From the right camera the block hides most of the tray floor.** A pixel "in the tray" lands on its
   far wall, 6 cm out. `tray_from_bores` finds the tray from the two outer holes on the block top,
   which are always in view and at a known height.
3. **Wait for the fingers.** They start slowly; a fixed step count lifts before they have closed.

## Run it

Start an engine (`MUJOCO_GL=cgl .venv/bin/python -m rc_engine --port 8090` in the pack's `engine/`),
then, with the pack's engine Python:

```sh
python experiments/pixel_pick/pixel_pick.py observe --port 8090 --seed 2 --out runs/demo
# a model reads runs/demo/right-grid.png and writes runs/demo/decision.json
python experiments/pixel_pick/pixel_pick.py pick --port 8090 --out runs/demo
# optional calibration look: mark the held part between the fingers in runs/demo/lift-grid.png
python experiments/pixel_pick/pixel_pick.py place --port 8090 --out runs/demo --fingers U V
```

The engine is found at `pack/reality-check-practice/engine`, or set `RC_ENGINE_DIR`.

## Not done

Lying bolts only: no strategy yet for standing or leaning bolts, the washer, or the fixture task. No
tests. The calibration look was used in Fable's run (3 px correction) and skipped in Gemini's.
