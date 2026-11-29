# Observation-only Qwen controller

The policy consumes the schema-v3 observation. Qwen3-VL 2B with the trained Dust normalization weights selects a right-camera object crop from RGB and the goal image. A single candidate for a single requested part is a forced choice. The robot takes two wrist photographs from known arm poses and registers public part and fixture dimensions against the photographed edges. Grasp, insertion, release and correction use the measured wrist, joint and palm observations.

During development we checked camera estimates against labeled public practice scenes. At evaluation time the separate policy process gets only the official observation.

The fixed axes, home-pose transforms, camera intrinsics, wrist mount and nominal fixture drawing in `robot.json` describe the public apparatus. A fresh wrist image determines the fixture translation and yaw. The policy receives no episode layout, seat pose, randomized camera extrinsics, contact labels, rewards or score. The episode token is used to reset the controller and deduplicate repeated requests. The robot kinematics are implemented with NumPy and SciPy.

## Run a local isolated evaluation

Use the event pack engine Python and a separate policy Python. For the MLX option, set `QWEN_PYTHON` to the Python containing mlx-vlm, OpenCV, SciPy, Pillow and rc_sdk, `QWEN_BACKEND=mlx`, `QWEN_MODEL` to the locally cached Qwen3-VL snapshot and `QWEN_NORM` to the trained tensor in a weights directory. Run from the repository root.

```sh
engine="$HOME/.local/share/realitycheck/event-pack/engine/.venv/bin/python"
MUJOCO_GL=cgl "$engine" experiments/obs_only/evaluate.py /path/to/results 0 1 2 3
"$engine" experiments/astra_public/verify.py /path/to/results/*/ 
```

The worker runs in another process, with offline model loading. On macOS the sandbox denies network access and reading the engine, other experiment directories, evaluation results and the team coordination directory. The engine independently creates the public JSON observations and scores the decoded joint actions. The evaluator retains the action trace, joint positions and exact engine outcome including partial goals. Policy time includes serialization and local transport. The practice starts are development tests. Separately reported fresh seeds were excluded from tuning.

## Official runtime

`submission.py NEW_DIRECTORY` builds a clean policy tree and manifest. `export_weights.py MLX_SNAPSHOT DUST_NORM WEIGHTS/qwen` dequantizes the same checkpoint and writes it with the trained normalization layer in the Transformers layout. The Linux path reads the local model from `/weights/qwen`. The MLX backend can be selected explicitly on Apple Silicon. Build the files outside the policy repository.

The official container entrypoint serves the policy over HTTP. Mount the clean tree and weights read-only and disable external networking. Pass `--container NAME` to the evaluator to call the real container's loopback-only `/readyz` and `/act` routes.

## Report

Generate the report with `report.py RESULTS GALLERY_DIRECTORY`. Running it with `--render` renders saved trajectories with the event pack. The ordinary Qwen/Astra gallery benchmarks use a separate simulator-assisted controller.
