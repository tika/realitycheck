# Washer placement with ACT

This specialist takes the current and goal images, the instruction and the measured robot state. It estimates the washer and standing bolt locations from three reset views, moves to a survey pose and refines both targets in the wrist image. The student predicts eight joint and gripper waypoints from those landmarks. A low-order regression predicts most of the joint motion. A compact ACT transformer predicts residual joint angles and gripper commands. A controller tracks the waypoints using joint feedback and the nominal arm model.

The teacher is an analytical controller adapted from the Astra tray experiment, with a washer-specific grasp, release clearance and offset. The training set contains 192 simulated layouts and two coordinate perturbations per layout, yielding 576 waypoint sequences. The wrist model trained on 224 images. Simulator object poses supply training labels and post-episode diagnostics. The deployed student receives camera images and proprioception. Its tests cover two synthetic washer-on-standing-bolt tasks in a fixed workcell.

## Using the candidate

The binary bundle contains a standalone code directory with a manifest, a separate weights directory, the SDK self-test output and episode-level benchmark results. The standalone entry point is `experiments.astra_act_ring.entry:RingACTPolicy`. All other instructions use the original tray ACT student. The bundle assumes Python 3.11, NumPy, PyTorch, SciPy, Pillow, MuJoCo and the contestant SDK. The nominal robot XML and its licenses are included.

For the optional team adapter, overlay the two experiment packages on the existing team policy checkout and add the six weight files alongside its existing weights. Select `experiments.astra_act_ring.entry:TeamRingACTPolicy` in that copy's manifest. The adapter calls the team's original NataliePolicyV1 on other instructions. The published numerical projection for that combination uses the team's reported scores for those other tasks.

## Reproducing a local evaluation

Run from the branch root with the practice engine and contestant SDK on the Python import path. The evaluator uses the team's synthetic `ring_24.json` and `ring_30.json` task files under `~/.local/share/realitycheck/synthetic-data/tasks`. The example below runs both models on the same ten starts. For the second bolt size, use `ring_30`.

```sh
export RC_WEIGHTS_DIR=/path/to/extracted/weights
python -m experiments.astra_act_ring.bench tray ring_24 7300 10
python -m experiments.astra_act_ring.bench act ring_24 7300 10
RC_SAFETY_STOP=enforce python -m experiments.astra_act_ring.bench act ring_24 8400 4 --generic
```

`scenes.py` and `survey.py` generate training images. `fit.py`, `refine.py` and `size.py` estimate the camera landmarks and size. `chunks.py` distills the motion teacher. `bench.py` runs the action chunks to the simulator's terminal result. Seeds 5500–5611 were reserved for training and 6500–6507 for development. The archived results identify the exact tests and checkpoint hashes.

## M24 release calibration and instruction routing

The revised policy holds the trained weights fixed and offsets the M24 release target by 2.5 mm laterally. Three inspected failed placements had reached the bolt axis but settled below the bearing face. On the 24 fresh matched M24 starts 8800–8823 in organizer pack b19c5a62 with protective stops enforced, completion increased from 19 to 22 and mean score increased from 70.93 to 76.21. Four previous misses succeeded and one previous success failed. On the team's 900–907 starts the revised policy completed 8/8 on both sizes, averaging 80.46 on M24 and 99.75 on M30. The explicit instruction router recognized all 26 washer-on-bolt requests and routed all 245 other requests to the fallback in the team's wording suite. Six further M30 rollouts exercised the SDK adapter on alternate instructions. [Episode results](release_comparison.json)
