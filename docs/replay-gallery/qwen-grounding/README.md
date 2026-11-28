# Qwen grasp selection

All three methods used the same local Qwen2.5-VL 3B weights and the same motion controller. The raw-image baseline requested a pixel. The first assisted method showed the camera image and numbered crops. The second showed only crops, pruning dark regions and regions above the main cyan fixture. Both used current and goal RGB images to find changed regions and used the selected region’s median pixel as the grasp point. Models chose their IDs before the corresponding rollouts. The segmentation in these tests used OpenCV.

The simulator supplied grasp height, orientation and placement feedback to the motion controller. The eight paired scenes are development starts. The two extra tray scenes were run after fixing the second method. An abstention counts as an incomplete task. Scores below are local engine points.

| Task | Seed | Raw image | Image + crops | Tabletop crops |
|---|---:|---:|---:|---:|
| bolt_to_tray | 0 | Incomplete · 0.00 | Incomplete · 0.00 | Completed · 111.14 |
| bolt_to_tray | 1 | Incomplete · 0.00 | Completed · 110.42 | Completed · 110.42 |
| bolt_to_tray | 2 | Incomplete · 0.00 | Incomplete · 0.00 | Completed · 110.42 |
| bolt_to_tray | 3 | Incomplete · 0.00 | Completed · 111.44 | Completed · 111.44 |
| bolt_to_tray | 4 | Unrun | Unrun | Completed · 110.28 |
| bolt_to_tray | 5 | Unrun | Unrun | Completed · 111.59 |
| bolt_and_nut_to_fixture | 0 | Incomplete · 0.00 | Completed · 76.82 | Completed · 76.82 |
| bolt_and_nut_to_fixture | 1 | Incomplete · 0.00 | Incomplete · 0.00 | Incomplete · 0.00 |
| bolt_and_nut_to_fixture | 2 | Incomplete · 2.01 | Incomplete · 2.01 | Completed · 75.18 |
| bolt_and_nut_to_fixture | 3 | Incomplete · 0.00 | Incomplete · 0.00 | Completed · 75.70 |

[Camera and numbered crops](qwen-candidates.jpg) · [Tabletop crops](qwen-crops.jpg) · [First run data](qwen-candidates.json) · [Second run data](qwen-crops.json)
