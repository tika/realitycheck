# π0.7-style action expert on Reality Check

This experiment tests the public [Hanbin BEHAVIOR-1K low-level controller](https://huggingface.co/hanbin5/pi07-ll-b1k-200k), trained for 200,000 steps on an R1Pro robot with a frozen π0.5 vision-language backbone. The [author's inference code](https://github.com/inner-king/policy/tree/ec298b7ebe46880abe4264032db9c98b1988485c/pi07) loads the base, builds the image and text prefix, attends to goal images and samples five flow-matching steps. Physical Intelligence's [π0.7 paper](https://www.pi.website/download/pi07.pdf) describes a larger system. The experiment uses the contest's finished-scene images directly.

## Results

The reproduction scored zero on every episode of both public packs and touched no part at any measured control step. Each pack ran both public tasks on seeds 0–3 on one Modal H100.

| Event pack | Completed | Terminal outcome | Evidence |
| --- | ---: | --- | --- |
| `f864e36a` | 0/8 | Eight timeouts at 1,200 steps. The median of the eight per-episode median decoder and model call times was 175 ms. | [Scores](results.json) · [Modal run](https://modal.com/apps/likethemonth/main/ap-G3oqsypURHqH54JRWl2c2n) |
| `60b22aca` | 0/8 | Seven tool-speed protective stops and one timeout. | [Scores and stop reasons](results-60b22aca-osmesa.json) · [Modal run](https://modal.com/apps/likethemonth/main/ap-VCtACU6bzZXlSlkxkb9Z03) |

On the first pack, the team's separately recorded Qwen + wrist vision observation-only baseline completed 5/6 and averaged 78.32 points on seeds 0–2 of both tasks. The reproduction completed 0/6 and averaged 0.00 on those same six starts. The baseline scores come from the team evaluator's saved per-episode JSON under `~/.local/share/realitycheck/experiments/observation-only-final/`. This compares task outcomes across machines. The newer pack also changed spawn bounds and the goal-image pose. All scores are from public practice. [Paired scores](matched_scores.csv)

The completed newer-pack run used software rendering for the cameras and H100 inference. An earlier EGL attempt encountered a GPU graphics fault after three episodes and was discarded. To repeat the completed newer-pack run, point `RC_ENGINE_SRC` at that pack's engine and set `RC_RENDERER=osmesa` when invoking `modal run run_modal.py --output results-60b22aca-osmesa.json`.

## Method

The event-pack engine at revision `f864e36a1fd1d948222db176a43043a7e3b8db03` provides both public tasks. Each episode uses the simulator's normal final score and termination. Each call receives the public instruction, the JPEG-encoded current and goal images, joint angles and measured gripper opening. Scene objects and contacts are queried only by the scorer and diagnostic logger. The GPU processes one episode at a time.

The R1Pro and UR12e have different kinematics. The transfer adapter aligns the UR home angles with the source robot's mean right-arm pose, uses six right-arm coordinates, omits upper-arm twist and holds the unobserved body coordinates at their training means. The left-side, right-side and wrist cameras occupy the head, inactive wrist and active wrist slots respectively. The gripper action maps linearly from [-1, 1] to [0, 1]. These choices were made before scoring. No event data was used for fine-tuning. The measured result applies to this checkpoint and adapter together.

Each model call predicts 50 actions at 30 Hz. Every 16 engine steps the controller samples again, resampling the source trajectory at 20 Hz. It converts absolute targets to increments against its accumulated commands, with the contest's 0.05 radian per-joint limit. Model inference uses seed 2718 plus the episode seed. Timing covers image decoding and model inference through copying the output to CPU. It excludes engine rendering, transport and action remapping.

## Reproduce on Modal

Install the Modal CLI and select your authenticated profile. Set `RC_ENGINE_SRC` to the participant pack's `engine` directory. From this directory run the following commands.

```sh
modal run fetch_assets.py
modal run run_modal.py
```

The first command stages the pinned source code and safetensors in a Modal volume. The second writes `results.json`. The official reference weights and the public reproduction are documented in the [OpenPI catalogue](https://github.com/Physical-Intelligence/openpi) and [reproduction model card](https://huggingface.co/hanbin5/pi07-ll-b1k-200k). OpenTau also implements the Gemma 3 planner and controller and lists its own trained weights as forthcoming. [OpenTau documentation](https://opentau.readthedocs.io/en/latest/model.html#pi07)
