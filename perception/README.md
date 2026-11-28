# Perception (natalie's lane)

Labelled simulator data and detectors for finding parts and the fixture from the three cameras.
Data and weights are not in git: they live on natalie's Mac (`~/Desktop/hackathons/rc-data/`) and her
Modal volume `rc-data`.

| File | What it does |
|---|---|
| `gen_data.py` | Renders labelled starts in-process with the organisers' engine: per camera a JPEG and an exact instance mask, plus a `labels.jsonl` row (instruction, fixture x/y/yaw, every part's type and pose, camera poses after jitter, proprio) |
| `dataset.py` | Loads that data. Split by seed: train < 800, val 800-899, test >= 900 |
| `bench_sam3.py` | Scores SAM 3 text prompts (bolt / hex nut / washer) against the exact masks: precision, recall on task parts and clutter, false positives on the fixture and elsewhere, speed |
| `modal_sam3.py` | Runs `bench_sam3.py` on a Modal GPU in fp32, bf16 and int8 |
| `export_yolo.py` | Writes an Ultralytics YOLO segmentation dataset (14 classes: fixture + every package part) |
| `modal_yolo.py` | Trains YOLO-seg models on a Modal GPU and scores the sealed test split |

Facts found so far:
- At step 0 the arm is always at home, so the wrist camera's pose is identical in every repetition: an
  exactly calibrated view. The side cameras jitter by about 9 mm per axis.
- Fixture pose across public starts: x 0.554-0.634 m, y -0.031-0.049 m, yaw -105 to -75 deg.
- Policy proprio `ee_pos` is in the robot base frame = world - [0, 0, base_z]; labels are world frame.
- SAM 3 on an RTX PRO 6000 (judged GPU type), 120 test frames: bf16 0.08 s per frame for three prompts,
  1.7 GB; finds 96-100% of task bolts and nuts but only ~30% of its detections are right (gripper fingers,
  fixture pockets, bolt/nut confusion).
