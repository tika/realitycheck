# FLUX fixture-edit pilot

Eight independent BFL FLUX 3 Image edits from two real fixture frames, at the `768sq` tier. The pilot cost $0.37. Six edits passed manual review of the intended layout; the two wrist exclusions below must not be used as verified examples.

**Single-camera perception examples only.** These edits have no actions, do not establish multi-view consistency, and do not validate pickup, placement, or physical seating. Never join them to demo trajectories. Visual approval is recorded in `verification.status`; Captika confirmed the team's training rights; all rows still default to `usable_for_training: false` here because no licence is documented for other recipients of this repo. [BFL's developer terms](https://bfl.ai/legal/developer-terms-of-service) prohibit using outputs to train other AI models without such a licence.

## Source and labels

The archive identifies the sources as episode 0, right and wrist cameras, from [`w3joe/reality-check-dataset` at `39a058fa`](https://huggingface.co/datasets/w3joe/reality-check-dataset/blob/39a058fa0a71ab0ae60dbdc14a83bab9e4964551/README.md). The source image names and SHA-256 hashes are in `labels.jsonl`. The archive does not specify the two exact frame indices. The pinned dataset card says no dataset licence was specified; the archive notes Captika's confirmation of training rights, not permission to redistribute. This directory therefore contains metadata and code only: no original frames, crops, or generated images.

Authorized teammates who need the reviewed images (8 edits, with the two wrist exclusions marked) can request the corrected private bundle from Tika. Don't rehost it publicly.

Verify the unpacked private bundle against the checked-in hashes before using it:
`python experiments/flux_edit/flux3_edit.py --verify-bundle /path/to/unpacked/pilot`.

`targeted_config` records what was requested; `verified_counts` records what was seen. Three total bores is the known fixture design; the visibly open count is recorded separately. The right and wrist edits for the same target are independent, not views of one synthetic scene.

| Output ID | Review | Observation |
|---|---|---|
| `ep0_right_l1_s0_h3.jpg` | Pass | One loose bolt; three visibly open bores. |
| `ep0_right_l1_s1_h3.jpg` | Pass | A shank visibly enters the top bore; two visibly open. |
| `ep0_right_l2_s0_h3.jpg` | Pass | Two loose bolts; three visibly open. |
| `ep0_right_l2_s1_h3.jpg` | Pass | A shank visibly enters the top bore; two visibly open. |
| `ep0_wrist_l1_s0_h3.jpg` | Pass | One loose bolt; three visibly open; nearly unchanged. |
| `ep0_wrist_l1_s1_h3.jpg` | **Exclude: fail** | The bolt stands on the fixture face; all three bores remain visibly open. |
| `ep0_wrist_l2_s0_h3.jpg` | Pass | Two loose bolts; three visibly open. |
| `ep0_wrist_l2_s1_h3.jpg` | **Exclude: ambiguous** | The head obscures a bore; no entering shank is visible. The other two bores are visibly open. |

## Dry run

```sh
python experiments/flux_edit/flux3_edit.py right.jpg wrist.jpg --loose 1 2 --seated 0 1 --holes 3
```

This prints an upper-bound estimate without reading the images or contacting BFL. A paid run requires `--run`, `BFL_API_KEY` in the execution environment, and permission to send the inputs. It applies `--max-usd` only to jobs without a matching generated label and image in the output folder. Generated labels are unverified until reviewed; the archived labels record the exact prompts and verified layouts from the pilot.

Only the fixed-price `768sq` and `1k` resolutions are supported. `match_input` is not available because its variable price prevents enforcing the budget cap before submission. Install Pillow (`python -m pip install 'Pillow>=10,<13'`) for paid runs to validate downloaded images. Runs lock the output directory and resume accepted tasks without resubmitting. Confirmed terminal failures are skipped unless you pass `--retry-failed`; replacement submissions count toward the cap. An explicit `--source-license` updates matching labels without regenerating images.
