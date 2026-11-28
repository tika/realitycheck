# MT3-style retrieval and trajectory transfer (arxiv 2511.10110)

Decomposition + retrieval for the hidden-shape families: each demo is split at every gripper close; the approach is stored in the part frame and the place in the target frame (seat, or the part it goes onto). At test time the nearest demo (same family, part id, target, start pose) is retrieved, transformed by the perceived poses, and replayed as `policy/rc_v1/strategy.Stage` objects, so natalie's Mover still applies the speed, J1/J3 and safety-box limits. Only the near-object motion is replayed; transit goes at a safe height.

Teacher: Tika's `PrivilegedExpert` (branch `tikadevin/modal-vla-ik`, `experiments/modal_rc/expert.py`), run in process on pack 60b22aca with true poses. 97 demos from training seeds 0-19 (stand 43, ring 39, stack 15). `mt3_library.json` is the library (no pickle at judging time).

Held-out seeds 904-911, pack 60b22aca, safety on, through natalie's Mover:

| Family | True poses | 5 mm / 3 deg pose noise |
|---|---|---|
| ring_24 (washer onto standing bolt) | 8/8, mean 96.9 | 8/8, mean 86.4 |
| ring_30 | 8/8, mean 89.9 | 7/8, mean 74.1 |
| stand_16/24/30 | 3/8, 3/8, 3-4/8 | 4/8, 3/8, 4/8 |
| stack_24/30 | 0/8, 0/8 | 0/8, 0/8 |

Not yet tested with camera perception. Ring needs perception to report the target bolt as `pose == "standing"` and `part_id` as the drawing name (`washer_m33`, `bolt_m24x70`).

Plug-in: copy `mt3_plan.py` into `policy/rc_v1/`, ship `mt3_library.json` in the weights repo, call `mt3_plan.load_library(...)` in `load()`, then `plan_mt3(kin, q, family, goals, locate=...)` with family `ring` for a washer-on-bolt goal. Recommendation: enable ring only; stand loses to J3-margin timeouts (expert uses -157..-33 deg, the Mover -152..-38), stack's washer is not counted over the bore.
