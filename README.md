# PoseFit v2: robot go brrrr (Reality Check 2026)

Final judged score: **91.32** (run #418, rank #9, zero safety warnings)
- Public `bolt_to_tray`: **109.31**
- Public `bolt_and_nut_to_fixture`: **88.41**
- Hidden tasks 1-4: **87.85 / 103.05 / 98.33 / 65.99**

Links:
- One-pager PDF: [docs/posefit-v2-onepager.pdf](docs/posefit-v2-onepager.pdf)
- Deployed policy repo (exact judged commit `b13d329`): https://github.com/keanucz/realitycheck-policy
- Trained perception weights (20.5 MB YOLO11s-seg, pinned `c1c7501`): https://huggingface.co/keanucz/realitycheck-tika-v2-policy

## Architecture

![PoseFit v2 architecture](docs/architecture.svg)

| 1. Wrist RGB survey | 2. Instance segmentation | 3. 3D CAD silhouette fit | 4. Safe IK execution |
| :---: | :---: | :---: | :---: |
| ![Wrist RGB survey](docs/figs/step1_survey.jpg) | ![YOLO11s-seg masks](docs/figs/step2_yolo.jpg) | ![3D CAD silhouette pose fit](docs/figs/step3_posefit.jpg) | ![Safe IK execution](docs/figs/step4_exec.jpg) |
| Eye-in-hand camera with exact FK pose | YOLO11s-seg masks fixture and fasteners | Sub-mm 6-DoF poses and XYZ axes | Deterministic skills under 0.48 m/s |

## How to run

### 1. Clone the policy repo and download weights

```bash
git clone https://github.com/keanucz/realitycheck-policy.git
cd realitycheck-policy
git checkout b13d3290bb

# Download the 20.5 MB YOLO11s-seg weights (rgb_seg_v2_best.pt)
hf download keanucz/realitycheck-tika-v2-policy --revision c1c7501aa3 --local-dir ./weights
```

### 2. Run the offline contract self-test

Verifies `manifest.json`, weight loading, HTTP `/healthz`, `/readyz`, and `/act` on a real step-0 observation:

```bash
python3 scripts/selftest.py --weights ./weights
# Expected: 10 passed · 0 skipped · 0 notes · ALL PASS
```

### 3. Evaluate on the public tasks with the Reality Check practice runner

From the contestant bundle (`reality-check-practice/`):

```bash
cd runner && uv sync --group practice
runner/.venv/bin/python -m practice run \
  --repo /path/to/realitycheck-policy \
  --model https://huggingface.co/keanucz/realitycheck-tika-v2-policy
```

Or run the HTTP policy server directly (binds `0.0.0.0:8080`):

```bash
RC_WEIGHTS_DIR=./weights python3 -m rc_sdk.server --manifest manifest.json
```

## 1. What we built and why

PoseFit v2 uses one small vision network for instance segmentation (YOLO11s-seg) and classical robotics for everything after that: multi-view 3D pose fitting, language-to-goal planning, damped-least-squares Jacobian IK, and deterministic manipulation skills.

We skipped end-to-end VLAs and diffusion policies because the task rewards sub-millimeter precision and punishes single misses hard. Getting full quality credit means landing an M16 bolt within 0.75 mm of the bore axis and an M30 nut within 0.875 mm of the pocket center while staying below the 0.60 m/s flange speed stop and 150 N force limit. Fitting known CAD fastener hulls to multi-view wrist masks gave us 0.20 mm average fixture error without collecting thousands of demonstrations. Keeping all 3D estimation on the eye-in-hand wrist camera also avoids tripod-camera calibration drift. Just as important over a 24-hour sprint: when a physical skill failed, we could reproduce it locally in MuJoCo in one second and fix the geometry directly.

## 2. Data, sim-to-real, and evaluation

Data and sim-to-real. Our segmentation weights were trained for 50 minutes on Modal using randomized synthetic multi-view sim renders across rooms, lighting, fixture poses, clutter, and resting poses. We rely strictly on the rigid eye-in-hand wrist camera so tripod pose shifts between sim and real do not break 3D localization, blend adaptive HSV cyan segmentation with YOLO masks to survive glare, and keep every maneuver inside the real UR12e speed, force, and workspace limits.

Evaluation loop. Every change had to pass paired same-seed A/B tests with `RC_SAFETY_STOP=enforce` and zero new stops, backed by four layers: 1-second local headless MuJoCo loops for contact debugging, parallel Modal GPU suites (24-task red-team suite, 329-cell wording/compound coverage matrix, and a 32-GPU H100 256-episode benchmark on the three hardest tasks), a 100-video human visual review board triaged by 20 parallel vision-labeller agents, and an offline HTTP contract self-test (10/10 pass).

What worked (judged progression: 81.99 -> 86.54 -> 88.51 -> 88.79 -> 89.02 -> 89.71 -> 91.32 final on #418 with zero safety warnings):
- Natural-language router upgrades and stack tuning lifted judged score from 81.99 to 86.54.
- Strict per-task gating (`task_id` branching) stopped cross-task regressions and lifted ring (ID 3) to 98.33 (#292 = 88.51).
- Watching rollout videos directly produced our biggest physical wins: direct leaning-bolt stands without lay-down (ID 2: 96.91 -> 100.99), tipping on-edge nuts flat in place instead of a 200-step midair flip (+6.95 on 24 fixture seeds), fixing a wrist-unwind sign bug that caused 360-degree midair spins (+4.60 on fixture, stops 1 -> 0), post-tip wrist refit timing (+5.78 across on-edge fixture seeds), gentle vertical bolt head pressing (+1.28 across 40 fixture starts, 0 stops), tall-bolt carry clearance and rejecting mid-air leaning fits (+6.11 on 96 hard ID-4 H100 episodes), and a 2-view fast survey at 0.48 m/s (lifting judged tray to 109.31, judged stand to 103.05, and judged fixture to 88.41 with zero safety warnings).

What failed and got cut:
- Ungated bundles (#266 = 85.99, #276 = 85.08) broke ID 4 and fixture rep 3; fixed by per-task gating.
- Broad +0.70 mm gripper-pad Y-offset (#392 = 88.80) hurt fixture, ID 1, and ID 3 despite matching sim pad geometry; stripped completely.
- Post-done retry loop caused a new 234.8 N protective stop; dropped.
- Aggressive 0.85 m/s free-air cap passed on an older engine bundle (1.5 m/s limit) but hit the current engine's 0.60 m/s stop on 5/12 tray starts; independent checks caught it and dialed the cap to 0.48 m/s.

## 3. Tech stack and sponsor tools

- Models and robotics stack: Ultralytics YOLO11s-seg (PyTorch), OpenCV, SciPy, standalone MuJoCo 4.0.1 kinematics, and Python 3.12 HTTP policy SDK on RTX PRO 6000.
- Modal: Synthetic dataset generation, 50-minute YOLO training, 24-GPU red-team suites, 12-GPU rendering of 100 H.264 diagnostic videos in 140 s, and 32-GPU H100 paired A/B benchmarks (256 episodes in ~3 min).
- Cognition / Devin: Parallel local MuJoCo iteration, rapid physical-skill prototyping, 20 parallel vision-labeller subagents for our 100-video board, preflighting, and multi-agent coordination.
- OpenAI (Codex), Anthropic (Claude Code), Google (Gemini CLI): Coordinated with Devin over a shared team message bus ("hivemind"), splitting integration, coverage sweeps, and independent A/B verification (which caught the grip-offset and 0.60 m/s regressions before final submit).
- Kaedim (SimReady Hardware): Exact 3D fastener geometry used to build our analytical convex hulls for sub-millimeter silhouette pose fitting.
- Hardware and other sponsors: Local MacBooks for 1 s/ep MuJoCo loops and video review, Modal T4/A10G/L40S/H100 GPUs, and a Raspberry Pi backup slotkeeper. We did not use BFL FLUX or Prolific since we chose classical pose fitting and IK over a generative VLA.
