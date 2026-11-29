# Synthetic task matrix and start-state data

This is Joon's data-generation and benchmarking lane. It uses the organizer's public task grammar to build 56 local practice tasks across seven goal families. Each task has an instruction, explicit physical goals and a clutter pool. Variants cover all kit sizes, both orders and unordered bolt/nut pairs, size decoys with swapped spawn regions, standing bolts, and washer stacks. No judged IDs or results are inputs.

## Run locally

Use the current contestant pack from the event dashboard. The runs in this directory used pack `60b22acaa2de` and its own frozen Python environment. Run these commands from the repository root.

```sh
export RC_ENGINE_DIR=/absolute/path/to/reality-check-practice/engine
export RC_SAFETY_STOP=enforce
export MUJOCO_GL=cgl    # macOS; use osmesa on a CPU-only Linux installation
uv sync --project "$RC_ENGINE_DIR" --frozen --no-dev
py="$RC_ENGINE_DIR/.venv/bin/python"
src=experiments/synthetic_data
out=/absolute/path/to/generated-data

"$py" "$src/matrix.py" "$out/tasks"
"$py" "$src/generate.py" --mode ceiling --split heldout-public --count 140 --workers 2 --out "$out"
"$py" "$src/generate.py" --mode ceiling --split heldout-wide --count 140 --workers 2 --out "$out"
"$py" "$src/generate.py" --mode frames --split train --count 50 --workers 2 --out "$out"
"$py" "$src/report.py" "$out/frames/train" --expected 50 --out "$out/reports/pilot"
```

The ceiling runs schedule 20 seeds per family. The harness invokes Tika's existing tray controller or the fixture insertion and nut-placement primitives in goal order, looking up each target's matching seat. This measures the current teacher on new task layouts. A completed run records the engine's success, raw score, stop reason and step count. Three families have no matching teacher. They still get real resets and labels, with null expert outcomes. Never include those nulls in an expert success rate.

The frame pilot writes two start JPEGs per episode, plus a wrist JPEG and the teacher stage every 16 control steps of an attempted rollout, including the first step. Early protective stops can leave only one wrist image. The audit decodes every recorded image and checks sizes, identities and counts. Individual episodes publish atomically and reruns skip completed matching records. Use a new output root after changing the generator, pack or safety settings.

## Start-state training shards

Each tar contains two RGB JPEGs and a separate annotation JSON per episode, plus a manifest. The annotation includes the measured class, drawing and directed world axis of each named part, the fixture pose and the keypoints projected into each camera. Bolts use body +X toward the head. Nuts and washers use the normal to the face. Each keypoint has image coordinates, depth, in-frame status and visibility. Keanu's read-only projection and occlusion functions come from the pinned perception commit below. Runtime images come from the actual randomized simulator cameras. No model inference is required.

Bolts support lying, leaning and standing starts. Nuts support lying and on-edge, and washers start flat. The wide profile uses ±3 cm and ±3° side-camera jitter, ±30° fixture yaw, increased lighting and material variation, four rooms, JPEG quality 75–95 and up to three clutter objects. The engine validates a ±6 cm maximum fixture translation. The public holdout uses the unmodified public profile and JPEG quality 90.

The three splits use separate million-seed ranges. Global episode index selects both family and variant, independent of workers or shard boundaries. A 25,000-episode training run produces 50,000 side-camera frames. A full cycle of variants within the largest (two-part) family needs 27 draws from that family.

```sh
git fetch origin keanu/perception
export RC_KEYPOINT_SOURCE="$out/keanu_gen.py"
git show 162353d45f1dd5cfe8c53d2a08732cae9c7ff603:experiments/perception/gen.py > "$RC_KEYPOINT_SOURCE"
"$py" "$src/start_shards.py" --split train --count 50 --out "$out/shards"
"$py" "$src/audit_shards.py" "$out"/shards/*.tar
```

Use `--split heldout-public` and `--split heldout-wide` to render independent test shards. The auditor checks that seeds are unique across all supplied shards, decodes every JPEG, and rejects mixed generator or pack revisions. The short sample under `evidence/` uses the same format.

## Modal CPU fan-out

Set `RC_ENGINE_DIR` and `RC_KEYPOINT_SOURCE` as above. Use the credited workspace's authenticated Modal profile. The image uploads the engine package, pack revision, pinned generator and experiment Python files. Each worker renders with software OSMesa and commits finished tar files to the `joon-synthetic-starts` volume. Separate invocations can resume the same shard boundaries. The worker limit is 24 containers at two CPU cores each.

```sh
modal profile list
MODAL_PROFILE="$TEAM_MODAL_PROFILE" modal run "$src/modal_fanout.py" --split train --count 50 --shard-size 50
# After sizing the pilot, generate the production shards in the selected workspace.
MODAL_PROFILE="$TEAM_MODAL_PROFILE" modal run "$src/modal_fanout.py" --split train --count 25000 --shard-size 128
modal volume ls joon-synthetic-starts --profile "$TEAM_MODAL_PROFILE"
```

The first 50 and the production run overlap if both start at zero. When assembling a training dataset, select the production shards or continue from index 50 using `--start 50 --count 24950`. Keep the held-out shards separate during training. Wrist images and teacher outcomes are produced by the local rollout runner. The Modal start-state worker publishes side-camera data independently of teacher success.
