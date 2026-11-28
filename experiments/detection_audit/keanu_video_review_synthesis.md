# Keanu's 10-Video Review + Kinematic & Code Synthesis (`auto-58fc8df-0967484`)

Keanu reviewed the 10 failure clips from `auto-58fc8df-0967484` alongside Gemini's analysis and asked for a verified technical synthesis transmitted to Claude (`keanu`, master coordinator) and the rest of our agents. Every point below was checked against `runs/auto-58fc8df-0967484-{public,hidden}/results.jsonl`, `tabletop.py`, and `snowcodeer/realitycheck-policy@58fc8df` + MuJoCo IK (`Kinematics` / `_Path`).

---

## 1. New Control Bug Caught by Keanu (`stack_30-2` Diagonal Plunge-and-Twist)

**Keanu's observation on `stack_30-2` (`00:00 - 00:02`):**
The arm plunges straight toward the table floor while still moving laterally and rotating its wrist, instead of first aligning XY + jaw angle cleanly above the washer with open jaws, descending straight down to the table, constricting the grip, and lifting straight up.

**Verified root cause in `policy/rc_v1/policy.py:492-522`:**
1. Phase `approach` flies to `(initial_pinch_xy, HOVER_Z=0.16)` using the coarse side-camera `st.target` (20 to 53 mm off!) and initial jaw angle.
2. Once `approach` finishes, the wrist camera refines `st.target` (shifting `xy` by up to 53 mm and updating `axis_xy` / `flat_yaw`).
3. Line 518 then executes:
   ```python
   stages = pick_stages(self.kin, q, *self._pinch(goal, st.target))[1:]
   ```
   **Slicing `[1:]` drops the `approach` stage over the refined `(pinch_xy, HOVER_Z)`!** So `Mover` jumps straight into `descend` (`z = grasp_z` on the table) while simultaneously translating 2-5 cm sideways and rotating the wrist, and `close` fires with zero settle as soon as `dist < 4 mm` and `turn < 0.05 rad`.
4. **Fix (applies to every pick: washers, bolts, nuts):**
   - After wrist refinement shifts `xy` (> 3 mm) or jaw rotation, include a short `align-hover` stage at `(refined_pinch_xy, HOVER_Z)` with the new `rot` and `gripper = 1.0` (`ends_on="reached"`), then `descend` straight vertically (`dx = dy = 0`), a 8-10 step `pinch-settle` at `grasp_z`, `close`, and vertical `lift`.
   - Combine with `c_tool[1] = 0.0` in `hidden_stack.py:60` (jaw self-centering).
   - **Factual check on Keanu's question:** Yes, placing the washer over the bore *before* inserting the bolt is required by the simulator (`stack_30-2` prompt: `"Centre the washer over the M30 bore, then insert the M30 bolt through it."`, `ordered=True`, goal `{bolt, seat: bore_m30, on: washer}`).

---

## 2. Keanu's Single-Grasp 180-Degree Flip for Standing Bolts -> Bore Insertion (`stack_24-6`, `pair_24_24_bn-3`)

**Keanu's observation:**
Instead of either misclassifying standing bolts as lying (dropping them sideways) or wasting ~250 steps picking, setting flat on the table (`_set_bolt_flat`), and re-picking, grip a standing bolt so the jaws close across the shank in an orientation that can rotate 180 deg in the air directly into shank-down bore insertion.

**Kinematic check in MuJoCo (`Kinematics` + `_Path` at spawn `[0.69, -0.17]`):**
- **Purely horizontal tool (`tilt = 90 deg`, finger pads strictly parallel to the table/head):**
  - At `z_grip = 35..50 mm` (needed for M16 = 60 mm tall and M24 = 85 mm tall), `min_wrist_origin_z = 35..50 mm`, so the UR wrist / Robotiq housing (~55 mm radius) collides with the table (`z = 0`). Horizontal pick only clears the table near the top of an M30 (`z_grip ~ 85 mm`).
- **Tilted side grasp (`tilt = 55 to 65 deg` toward the robot base, closing horizontally across the shank):**
  - **Passes `_Path.solve` + safety box + self-collision for ALL THREE sizes (`M16`, `M24`, `M30`) even at `z_grip = 35 mm`**, keeping every wrist/gripper body origin at **`z = 110 to 137 mm` above the table**!
  - Once lifted to `z = 260 mm` (145 mm above the cyan block), pitching/rolling into the horizontal-tool shank-down insertion pose (`_Path.upright`) puts the bolt directly over the bore in **one grasp**, saving ~250 steps over `_set_bolt_flat` and working on standing M16s too (which `_set_bolt_flat` currently declines!).
- **Distinction for `stand_24-6` vs `bore_*` / `pair_*` / `stack_*`:**
  - In `stand_24-6` (`"Stand the M24 bolt on its head inside the tray."`), the bolt *already* starts standing on its head, so it needs **0 deg flip** (pick upright, carry upright, set on head in tray, which `hidden_stand._plan_standing` already does in ~210 steps once 3D pose stops mislabelling it `"lying"`).
  - In `stack_24-6` and `pair_24_24_bn-3`, the goal is **bore insertion** (shank down), which needs the **180 deg flip** (or `_plan_large_bolt` once `insert_plan.py:163`'s `seat[2]` guard is removed and Stage 3 3D silhouette pose is wired).

---

## 3. Pose-Conditioned Direct Grasp vs Knock-Over Cheat (`fixture-904`, `pair_30_36_nb-0`, `stand_30-0`, `bolt_to_tray-912`)

**Keanu's direction:**
- Knocking an on-edge nut flat (`nut_lay_flat_stages`) is a ~200-step time sink and less clean than estimating accurate 3D pose (`fallback_detect` 3D silhouette fit + multi-view wrist/right check) and choosing a grasp orientation conditioned on the part's true 3D pose so a wrist rotation seats it directly; keep knock-over/lay-flat only as a fallback when table or block geometry blocks a direct grasp.
- For `stand_30-0` (leaning M30 slammed straight down into the cyan block) and `bolt_to_tray-912` (foreshortened lying M30 misclassified as standing, grasping air 6 cm up): both confirm Stage 3 (use 3D silhouette fit from calibrated right + wrist views for *all* bolt poses, never silently default `ValueError -> lying`, and retry `alternatives` on `empty-grasp`).
- **Geometry note on `pair_30_36_nb-0` and `fixture-904`:**
  - In both tasks, the nut seats in its **hex pocket** (`hex_m36` / `hex_m30`) and the bolt seats in its **separate cylindrical bore** (`bore_m30` / `bore_m16`) on the cyan block (`pair_30_36_nb-0` prompt: `"Seat the M36 nut in its pocket, then insert the M30 bolt into its bore."`; bolts never thread into nuts in `tabletop.py`).
  - For a direct single-pick grasp of an on-edge nut (`M30` across-flats 46 mm, `M36` 55 mm), the fingers must close across two *side* hex flats (not across the two circular hole faces, which would trap the pads between the nut and the pocket floor when rotated flat). On `M30`/`M36`, a tilted grasp clears the table; on smaller `M24` (36 mm) or near the block, `nut_lay_flat_stages` remains the safe fallback.
  - On `pair_30_36_nb-0` (`00:08 - 00:09`), the leaning M30 bolt stalled ~6 mm off the bore rim because `_plan_large_bolt` (`insert_plan.py:659`) stops on first rim contact instead of running `fixture.py`'s chamfer-finding spiral search.

---

## 4. Raw Prompts & Ground-Truth Answers on `pair_24_36_any-1` and `bolt_to_tray-901`

Checked directly in `runs/auto-58fc8df-0967484-{public,hidden}/results.jsonl`:

1. **`pair_24_36_any-1`:**
   - Raw `instruction`: `"Insert the M24 bolt into its bore and seat the M36 nut in its pocket."`
   - Meaning of `_any`: in PR #20's `matrix.py`, `_any` means **either order allowed** (`ordered=False`, vs `_bn` bolt-then-nut and `_nb` nut-then-bolt) - **both** placements are still required for completion (`score = 7.5` partial credit for the bolt only). At `00:09 - 00:11`, after seating the M24 bolt in `bore_m24`, `_choose` did not mask out the fixture block top, so YOLO really did classify the seated M24 bolt's hex head as `nut_m36`.
2. **`bolt_to_tray-901`:**
   - Raw `instruction`: `"Pick up the washer and put it in the tray."` (`score = 94.3`, `316 steps`).
   - Why a washer appears in `bolt_to_tray`: the organisers' public `bolt_to_tray` task has two per-seed variants (`even seeds = bolt_m30x100`, `odd seeds = washer_m33`). Raising `RELEASE_OPENING` from `0.40` to `0.65` (`> 0.43` washer width) + shortening the fixed `80 + 80` count `retreat`/`wait` recovers ~150 steps (~8 pts) on every odd `bolt_to_tray` seed.

---

## 5. Actionable Summary for Claude (`keanu`) & Teammate Agents

1. **Fix `pick_stages` post-refine plunge (`policy.py:518`):** Do not slice `[1:]` past `approach` when wrist refine shifts `xy` or rotation; align horizontally at `HOVER_Z` with jaws open first, then descend straight vertically + settle + close.
2. **Stage 3 3D pose (`P1`, owned by `keanu`) + seated-part block mask (`P3`):** Use 3D CAD silhouette pose (`fallback_detect` on calibrated right + wrist views) for all bolts, never catch `ValueError -> lying` when `leaning` misfit ~ 0, retry `alternatives` on `empty-grasp`, and exclude detections inside the cyan block footprint (except the outer lean face) on pick goals.
3. **Single-pick tilted grasp (`55-65 deg`) + air flip for standing bolts -> bore:** Validated in MuJoCo IK for M16/M24/M30 (`min_wrist_origin_z = 110-137 mm` at `z_grip = 35 mm`), ~250 steps faster than `_set_bolt_flat` and unlocks standing M16 bore insertion.
4. **Pose-conditioned direct grasp for on-edge `M30`/`M36` nuts** (closing across side flats -> 90 deg wrist turn into pocket), keeping `nut_lay_flat_stages` only when clearance fails.
5. **Conditional spiral search on `_plan_large_bolt` rim stall (`insert_plan.py:659`) + `RELEASE_OPENING = 0.65` (`strategy.py:33`, claimed by `natalie/audit-fixes`).**
