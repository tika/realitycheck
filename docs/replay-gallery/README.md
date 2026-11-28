# Reality Check replay gallery

37 simulator videos. Open a replay below to watch it on GitHub. To use the filters and keyboard-accessible player, open [index.html](index.html) from a local checkout with the adjacent media directory.

[Qwen grasp selection experiment](qwen-grounding/README.md)

Qwen and Astra selected initial grasp points from camera images. Their motion controller also used simulator state. Noise / Dust predicted joint commands from observations. The loose-screw trials measure retained lift.

| Scene | Policy | Outcome | Measurement | Video |
|---|---|---|---:|---|
| Tray placement · seed 0 | Qwen · Qwen2.5-VL 3B | Incomplete | 0.00 pts | [Watch](media/qwen-bolt_to_tray-0.mp4) |
| Tray placement · seed 0 | Qwen · Tabletop-only crops | Completed | 111.14 pts | [Watch](media/qwen-crops-bolt_to_tray-0.mp4) |
| Tray placement · seed 0 | Astra · Original controller | Completed | 111.74 pts | [Watch](media/astra-bolt_to_tray-0.mp4) |
| Tray placement · seed 0 | Noise · Dust action policy | Incomplete | 0.00 pts | [Watch](media/noise-bolt_to_tray-0.mp4) |
| Tray placement · seed 1 | Qwen · Qwen2.5-VL 3B | Incomplete | 0.00 pts | [Watch](media/qwen-bolt_to_tray-1.mp4) |
| Tray placement · seed 1 | Qwen · Numbered object crops | Completed | 110.42 pts | [Watch](media/qwen-candidates-bolt_to_tray-1.mp4) |
| Tray placement · seed 1 | Astra · Original controller | Completed | 110.42 pts | [Watch](media/astra-bolt_to_tray-1.mp4) |
| Tray placement · seed 1 | Noise · Dust action policy | Incomplete | 0.00 pts | [Watch](media/noise-bolt_to_tray-1.mp4) |
| Tray placement · seed 2 | Qwen · Qwen2.5-VL 3B | Incomplete | 0.00 pts | [Watch](media/qwen-bolt_to_tray-2.mp4) |
| Tray placement · seed 2 | Astra · Original controller | Completed | 110.56 pts | [Watch](media/astra-bolt_to_tray-2.mp4) |
| Tray placement · seed 2 | Noise · Dust action policy | Incomplete | 0.00 pts | [Watch](media/noise-bolt_to_tray-2.mp4) |
| Tray placement · seed 3 | Qwen · Qwen2.5-VL 3B | Incomplete | 0.00 pts | [Watch](media/qwen-bolt_to_tray-3.mp4) |
| Tray placement · seed 3 | Astra · Original controller | Completed | 111.29 pts | [Watch](media/astra-bolt_to_tray-3.mp4) |
| Tray placement · seed 3 | Noise · Dust action policy | Incomplete | 0.00 pts | [Watch](media/noise-bolt_to_tray-3.mp4) |
| Fixture assembly · seed 0 | Qwen · Qwen2.5-VL 3B | Incomplete | 0.00 pts | [Watch](media/qwen-bolt_and_nut_to_fixture-0.mp4) |
| Fixture assembly · seed 0 | Qwen · Numbered object crops | Completed | 76.82 pts | [Watch](media/qwen-candidates-bolt_and_nut_to_fixture-0.mp4) |
| Fixture assembly · seed 0 | Astra · Recovery controller | Completed | 75.11 pts | [Watch](media/repaired-bolt_and_nut_to_fixture-0.mp4) |
| Fixture assembly · seed 0 | Astra · Original controller | Completed | 75.11 pts | [Watch](media/astra-bolt_and_nut_to_fixture-0.mp4) |
| Fixture assembly · seed 0 | Noise · Dust action policy | Incomplete | 0.00 pts | [Watch](media/noise-bolt_and_nut_to_fixture-0.mp4) |
| Fixture assembly · seed 1 | Qwen · Qwen2.5-VL 3B | Incomplete | 0.00 pts | [Watch](media/qwen-bolt_and_nut_to_fixture-1.mp4) |
| Fixture assembly · seed 1 | Astra · Recovery controller | Completed | 75.10 pts | [Watch](media/repaired-bolt_and_nut_to_fixture-1.mp4) |
| Fixture assembly · seed 1 | Astra · Original controller | Incomplete | 1.29 pts | [Watch](media/astra-bolt_and_nut_to_fixture-1.mp4) |
| Fixture assembly · seed 1 | Noise · Dust action policy | Incomplete | 0.00 pts | [Watch](media/noise-bolt_and_nut_to_fixture-1.mp4) |
| Fixture assembly · seed 2 | Qwen · Qwen2.5-VL 3B | Incomplete | 2.01 pts | [Watch](media/qwen-bolt_and_nut_to_fixture-2.mp4) |
| Fixture assembly · seed 2 | Qwen · Tabletop-only crops | Completed | 75.18 pts | [Watch](media/qwen-crops-bolt_and_nut_to_fixture-2.mp4) |
| Fixture assembly · seed 2 | Astra · Recovery controller | Completed | 76.06 pts | [Watch](media/repaired-bolt_and_nut_to_fixture-2.mp4) |
| Fixture assembly · seed 2 | Astra · Original controller | Incomplete | 9.51 pts | [Watch](media/astra-bolt_and_nut_to_fixture-2.mp4) |
| Fixture assembly · seed 2 | Noise · Dust action policy | Incomplete | 0.00 pts | [Watch](media/noise-bolt_and_nut_to_fixture-2.mp4) |
| Fixture assembly · seed 3 | Qwen · Qwen2.5-VL 3B | Incomplete | 0.00 pts | [Watch](media/qwen-bolt_and_nut_to_fixture-3.mp4) |
| Fixture assembly · seed 3 | Astra · Recovery controller | Completed | 74.26 pts | [Watch](media/repaired-bolt_and_nut_to_fixture-3.mp4) |
| Fixture assembly · seed 3 | Astra · Original controller | Incomplete | 9.14 pts | [Watch](media/astra-bolt_and_nut_to_fixture-3.mp4) |
| Fixture assembly · seed 3 | Noise · Dust action policy | Incomplete | 0.00 pts | [Watch](media/noise-bolt_and_nut_to_fixture-3.mp4) |
| Tray placement · seed 0 | Noise · Four-second preview | Incomplete | 0.00 pts | [Watch](media/dust-preview.mp4) |
| Loose screw | Astra · Image-selected grasp | Retained | 5.79 s hold | [Watch](media/astra-direct-grasp.mp4) |
| Loose screw | Reference · Camera-guided grasp | Retained | 5.79 s hold | [Watch](media/camera-original.mp4) |
| Loose screw | Reference · Rotated screw | Retained | 5.79 s hold | [Watch](media/camera-rotated.mp4) |
| Loose screw | Reference · Exact-pose grasp | Retained | 5.79 s hold | [Watch](media/exact-pose.mp4) |
