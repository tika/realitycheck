# Standing M16 Bore Insertion (`standing_m16.diff` on `fb2712a`)

Closes Keanu's 22:40 ask (B): `policy/rc_v1/insert_plan.py` previously declined every standing M16 bolt (`bolt.length <= 0.05` and `part.pose == "standing"` -> `ValueError("standing insertion requires tipping and reacquiring the bolt")`).

## Method (`_plan_standing_m16` in `policy/rc_v1/insert_plan.py`)

- **Scope:** Runs **only** when `part.pose == "standing"` and `bolt.length <= 0.05` (`bolt_m16x50`). Lying M16, leaning M16, M24, and M30 paths are untouched.
- **Tilted side grasp (`72 - 83 deg` from vertical, wrist-camera bracket kept on the upper side of `tool0`):**
  - Searches approach heading (`yaw_off`), pinch height (`z_grip = 28..40 mm`, compensated by `finger_reach(0.20) - finger_reach(1.0)` so the closed pad centre lands at `z_grip`), and jaw-closing sign so every arm/wrist/camera/pad collision geom stays `>= 4 mm` off the table and clear of the cyan fixture block (`_fixture_wrist_check`), routed through smooth FK joint waypoints (`stand16-mid`, `stand16-hov`, `stand16-desc`, `lift`) with `Mover.after_lift = bs.holding`.
- **Single-grasp 180-deg air flip & vertical bore alignment (`_standing_upright`):**
  - Reconstructs the held bolt's in-hand tip and vertical axis from `realised_grip` (`close` stage log, jaw-centered across `closing`), searches upright bore headings where all 18 turn waypoints and 5 descent waypoints stay inside `J1_RANGE`, `J3_RANGE`, `BOX_LO + 12 mm .. BOX_HI - 24 mm`, `|wrist_3| < 4.8 rad`, and `>= 12 mm` above the table, settles vertically over `bore_m16`, opens smoothly to `0.75`, backs fingers clear, and retreats.
- **Applies cleanly (`patch -p1`)** to `keanucz/realitycheck-policy` `fb2712a` (`cand-2249-router-fixes`) and `cand-2354-i` / `cand-2354-j` (`policy/rc_v1/insert_plan.py` only). `scripts/selftest.py --weights`: `10/10 ALL PASS`.

## Paired Modal GPU Results (`fb2712a` + `nfc22 b8a4275`, 88 episodes)

Reproducible via `standing_m16_modal.py`; full episode JSON in `standing-m16-results.json`.

| Task | Seeds | `fb2712a` Base | `+ standing_m16.diff` | Delta | Protective Stops | Over 150 N / 25 kg·m/s / 300 W |
|---|---:|---|---|---|---|---|
| `pair_16_24_nb` | `0:8` | 3/8 (**33.43**) | **5/8 (50.75)** | **+2/8 (+17.32)** | 0 -> 0 | 0/8 -> 0/8 (max 102.5 N) |
| `pair_16_30_any` | `0:8` | 2/8 (**25.03**) | **4/8 (41.55)** | **+2/8 (+16.52)** | 0 -> 0 | 0/8 -> 0/8 (max 122.1 N) |
| `bore_16` | `0:8` | 2/8 (**22.98**) | **4/8 (46.55)** | **+2/8 (+23.57)** | 0 -> 0 | 0/8 -> 0/8 (max 122.1 N) |
| `bolt_and_nut_to_fixture` | `900:920` | 14/20 (**56.91**) | **14/20 (56.64)** | 0/20 (-0.27 noise) | 0 -> 0 | 0/20 -> 0/20 (max 124.0 N) |

### Standing-M16 Seed Breakdown (`seeds 1, 3, 6` are the 3 standing-M16 starts per 8-seed practice task)

- **Seed 1 (`[0.604, -0.486]`):**
  - `bore_16`: `0.0 -> 92.73` (`351 steps`, peak force `32.9 N`)
  - `pair_16_24_nb`: `7.5 -> 76.41` (`882 steps`, peak force `12.0 N`)
  - `pair_16_30_any`: `7.5 -> 79.41` (`884 steps`, peak force `32.9 N`)
- **Seed 3 (`[0.590, -0.510]`):**
  - `bore_16`: `0.0 -> 92.65` (`353 steps`, peak force `0.6 N`)
  - `pair_16_24_nb`: `7.5 -> 75.45` (`632 steps`, peak force `13.8 N`)
  - `pair_16_30_any`: `7.5 -> 74.95` (`710 steps`, peak force `12.7 N`)
- **Seed 6 (`[0.625, -0.316]`):**
  - Uses the Pass-2 relaxed `wrist_3` fallback (`0.6 - 11.0 N`, 0 stops); on `pair_16_30_any-6`, the bolt attempt does not seat and Goal 1's plain nut approach misses (`7.5 -> 0.31`), while `pair_16_24_nb-6` (`7.5 -> 9.21`) and `bore_16-6` (`0.0 -> 3.18`) gain partial credit.
