# Copying an Astra teacher with ACT

This experiment trains an offline Action Chunking Transformer for the two variants of the public tray task. The Astra-authored simulator teacher adapts the team's ES grasp and placement controller from commit `faa9956`. It uses true object and tray poses, inverse kinematics and a 0.32 m/s commanded speed envelope. It generates the commands for each new scene. The student never calls the teacher.

The compact conditional VAE transformer has 16 learned action queries, two decoder layers and a zero latent at inference. The input describes the requested part and the shape and position of the part and fixture in the two starting side views. These descriptors come from the current and goal JPEGs. The robot-state variant also receives joint positions, velocities, gripper opening, palm pose and elapsed steps. The clock variant uses the starting views and a Fourier encoding of elapsed steps. It can follow a different trajectory for each scene, but has no visual feedback after reset. The student outputs predicted joint commands and gripper targets. A separate nominal arm model applies the speed envelope. The included robot XML and its licenses come from the team's `policy/rc_v1/assets` export.

## What transferred

The selected clock-conditioned checkpoint completed 11 of 12 development starts. The absolute-joint student completed 5 of 12, increasing to 7 of 12 after the 71 successful recovery demonstrations were included. The relative-command student completed 4 of 12. All final evaluations used the selected checkpoint without further training.

| Same 16 held-out tray scenes | Astra teacher | ACT student |
| --- | ---: | ---: |
| Force measured, completions | 16/16 | 10/16 |
| Force measured, mean score | 105.71 | 66.49 |
| Force enforced, completions | 6/16 | 5/16 |
| Force enforced, mean score | 41.04 | 34.53 |
| Force-enforced protective stops | 10/16 | 8/16 |

On complete teacher trajectories, mean per-joint target error across predicted chunks was 0.0428 rad and gripper agreement was 95.9%. Predicted raw increments had 0.0081 rad mean error against 0.0071 for a stationary predictor. The student completed five of eight trials for each object type in the standard setting. [Per-episode results](results.json)

## Reproduce locally

The experiment used the participant pack at `60b22acaa2deda6b93b18d8af04e178f62a7c561`, Python 3.11, PyTorch, Pillow, SciPy, NumPy and MuJoCo. Run these commands from the repository root. The paths below use Joon's installed environments. Use a new output directory for a fresh run.

```sh
p="$HOME/.local/share/realitycheck"
d="$p/runs/astra-act-tray"
py="$p/policy-venv/bin/python"
export PYTHONPATH="$p/pack-60b22acaa2de/engine:$p/event-pack/engine/.venv/lib/python3.11/site-packages"
export MUJOCO_GL=cgl
export RC_SAFETY_STOP=measure

"$py" -m experiments.astra_act.record "$d/train" 1100 128
"$py" -m experiments.astra_act.record "$d/dev" 2100 12
"$py" -m experiments.astra_act.record "$d/test" 3100 16
"$py" -m experiments.astra_act.train "$d" "$d/clock.pt" --steps 2200 --clock
"$py" -m experiments.astra_act.evaluate "$d/clock.pt" "$d/dev" "$d/clock-dev.json" --stride 12 --cap .05 --gain 1
```

Only successful teacher episodes train the student. Each split contains distinct episode seeds. Training fits the observation and target normalizers to the training split. Checkpoint selection uses action error and gripper agreement on development data. Variant selection uses mean closed-loop development score. The final evaluation uses the same public engine and starting scenes for teacher and student, sends the student's action chunks through the simulator's protocol parser, and runs each episode to a terminal result. Force measurement and force enforcement are different pack settings. Paired evaluation uses the same setting for both policies.

`recover.py` lets the student move the arm twice during a training episode, then gives control back to the teacher. The recovery training loss includes only contiguous teacher commands on successful episodes. `train.py --relative` predicts future displacement relative to the preceding command. `train.py --recovery` trains an absolute-command student on clean demonstrations and the recoveries.

For the RC SDK, the tray specialist entry point is `experiments.astra_act.policy:TrayACTPolicy`. It reads `act.pt` and `inference.json` from `RC_WEIGHTS_DIR`. The training checkpoint contains the network weights, normalization statistics and training/development seed lists. It excludes teacher geometry and demonstration trajectories. The artifact directory also holds matched action logs for replay.
