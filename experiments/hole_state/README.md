# Real-footage bore visibility pilot

Local, single-camera perception examples from `w3joe/reality-check-dataset` at `39a058fa0a71ab0ae60dbdc14a83bab9e4964551`. The default samples ten evenly spaced frames (including the endpoints) from each of train episodes 0, 3, 5, 6, 7 and 8, with wrist, left and right views at the same row. The samples span the episode, but are not labeled as approach, grasp or insertion. No new demonstrations are generated. No actions, policies, external generation services, or paid calls are involved. Keep images and manifests private and outside Git.

## Run

Until the augmentation helpers are on main, point at a separate checkout of PR #13 (e.g. commit `1a1e287`), not the root of this checkout. This reuses its fixture mask, train split, source shard hashes and frame decoder. Install its `requirements.txt` and make an FFmpeg with `-fps_mode` available on PATH.

```sh
python experiments/hole_state/extract.py \
  --augment-dir /path/to/augment-checkout/experiments/augment \
  --source /path/to/pinned/real-demos \
  --out "$HOME/repos/notes/hole_state/batch"
python -m unittest discover -s experiments/hole_state
```

The output directory must be new. It contains `manifest.jsonl`, `crops/` and `examples.png`. Each row follows `manifest.schema.json`, including unlocalized slots; in that case the box and crop are null. `bore` indexes the three calibrated positions in episode 0 frame 0, not a measured diameter or a sim seat ID. Boxes are half-open pixel bounds; `frame_index` and `timestamp_ms` are episode-local.

## Prelabels, not training targets

Fixture-masked visual features transfer reference bore centers via a robust similarity fit. If registration fails, a fixed side camera can use the reference projection if blue fixture pixels are still nearby; that fallback does not apply to the moving wrist camera. Positions can drift if the fixture moves or wrist perspective changes. The left view is too shallow for the open heuristic.

| State | Meaning and automatic evidence |
| --- | --- |
| `open` | Bore appears visible and empty: a blue rim surrounds a darker blue interior. Shadows or misregistration can produce a false candidate. |
| `occluded` | A dark non-blue region spans the center and rim, with blue fixture still nearby. This flags possible gripper/arm occlusion; the heuristic does not identify the occluder or say what's behind it. |
| `seated` | A bolt visibly in the bore. Reserved for subsequent review; this extractor has no reliable seating cue and never auto-assigns it. A head over the bore or a hidden shank is not sufficient. |
| `unknown` | Insufficient evidence, or no defensible localization/crop. Never substitute it for open, seated, or occluded. |

Treat all rows as proposals (`auto_prelabel`, `human_verified: false`). Crop counts measure coverage, not accuracy. Before using the images, review an episode- and camera-stratified subset using adjacent frames and other views as context; keep unverifiable states unknown. For the next batch, prioritize before/during/after occlusion triplets, and hard negatives (rim shadows, specular glare, and a bolt head over a hole without a visible shank). If the sim group has compatible renders, compare per-bore visibility on its existing starts rather than generating a second trajectory set.

## Focused visual review

`review.py --augment-dir ... --source ... --recipe private-recipe.json --out /private/new-directory`
renders explicit before/during/after triplets from the fixed side cameras. Each recipe group has
`name`, `category`, `episode`, `camera`, `bore`, and three ordered `items` with `frame` and
`phase`. Optionally provide `evidence_camera` and a `correspondence` note when the same bore can
be matched in both views. Optional per-item `visual`, `evidence_visual`, and `note` record direct
visual inspection separately from the untouched heuristic. A grazing side view can make a
gripper's occlusion clear without making the exposed bore state clear; an empty call requires
seeing the opening in either the primary crop or a credible same-time companion crop. No
script assigns seated occupancy. Numbered crops, the contact sheet, recipe and review manifest
are private artifacts; the manifest records the pinned video shard hash and both episode-local
and source-shard frame indices for each view.
