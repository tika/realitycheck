# Independent Fundamentals & Video Analysis (`auto-58fc8df-0967484`)

**Scope:** Independent offline analysis of the latest full run (`auto-58fc8df-0967484-public` + `auto-58fc8df-0967484-hidden`, 136 episodes, 0 protective stops, score **49.34**) grounded directly in:
- Simulator physics, scoring, and tolerances ([tabletop.py](pack-1521/x/reality-check-practice/engine/rc_engine/tasks/tabletop.py), [RULES.md](pack-1521/x/reality-check-practice/contestants/RULES.md), [SAFETY.md](pack-1521/x/reality-check-practice/contestants/SAFETY.md))
- Quantitative metrics across all 136 episodes ([public results.jsonl](runs/auto-58fc8df-0967484-public/results.jsonl), [hidden results.jsonl](runs/auto-58fc8df-0967484-hidden/results.jsonl))
- Direct visual inspection of `replay.mp4` and `end-*.jpg` recordings across every task family and failure archetype
- Exact execution paths in `rc_v1` and `ring_act` (`origin/natalie/cand-2048` & `origin/natalie/router`)

---

## 1. Scoreboard Math & Where the Points Actually Live

Contest formula: $\text{Total} = \frac{p_1 + p_2 + 1.5(h_1 + h_2 + h_3 + h_4)}{8}$. Each completed repetition scores $70 + Q \cdot (5 + 10\log_2(1200/t))$; each failed repetition scores at most $15/n$ (0 to ~9 pts). **Completion dominates speed by ~70 points per repetition.**

| Task Family | Weight | Pass Rate | Mean Score | Success Mean | Success Steps | Implied Precision $Q$ | Headroom to 85 pts (Contest Pts) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`stack` (`stack_24`, `stack_30`)** | **18.75%** | **0/16 (0.0%)** | **3.6** | — | — | — | **+15.26 pts** |
| **`pair` (5 pair tasks)** | **18.75%** | **13/40 (32.5%)** | **29.5** | 76.7 | 786 | 56% | **+10.41 pts** |
| **`stand` (`stand_16/24/30`)** | **18.75%** | **11/24 (45.8%)** | **44.8** | 97.4 | 261 | 99% | **+7.53 pts** |
| **`fixture` (public)** | **12.50%** | **15/20 (75.0%)** | **59.7** | 77.0 | 651 | 50% | **+3.16 pts** |
| **`ring` (`ring_24`, `ring_30`)** | 18.75% | 15/16 (93.8%) | 83.9 | 89.3 | 222 | 66% | +0.21 pts |
| **`tray` (public)** | 12.50% | 19/20 (95.0%) | 92.3 | 97.2 | 269 | 100% | — (+1.8 pts speed/1 fail) |
| **Total** | **100%** | **73/136 (53.7%)** | **49.34** | | | | **+36.6 pts to ~86** |

> [!IMPORTANT]
> **The Hidden Start-Pose Pattern (Smoking Gun):**
> Across all non-`stack`, non-`ring` hidden tasks (`stand` + `pair`, 64 episodes), slicing by the bolt's start pose reveals a stark binary cliff:
> - **Lying bolts (seeds 2, 4):** **16 / 16 = 100.0%** success.
> - **Standing bolts (seeds 1, 3, 6):** **8 / 24 = 33.3%** success.
> - **Leaning bolts (seeds 0, 5, 7):** **0 / 24 = 0.0%** success (plus 4/5 public `fixture` failures are leaning M16!).
>
> **Almost the entire ~37-point gap comes from just 5 concrete, localized engineering failures — not from general policy weakness.**

---

## 2. Video Forensics: What the Robot Is Actually Doing When It Fails

Every failure archetype was verified directly in `replay.mp4`:

| Archetype | Observed Videos | Exact Visual Failure Mode | Episodes Lost |
|---|---|---|---:|
| **A. `stack` double bug** | [stack_30-2](runs/auto-58fc8df-0967484-hidden/stack_30-2/replay.mp4), [stack_30-1](runs/auto-58fc8df-0967484-hidden/stack_30-1/replay.mp4), [stack_24-2](runs/auto-58fc8df-0967484-hidden/stack_24-2/replay.mp4), [stack_24-6](runs/auto-58fc8df-0967484-hidden/stack_24-6/replay.mp4), [stack_30-7](runs/auto-58fc8df-0967484-hidden/stack_30-7/replay.mp4) | **(1)** Washer lands 6–10 mm off bore axis (outside `WASHER_CENTRE_TOL = 5 mm`) on 13/16 episodes before the bolt even starts. **(2)** Bolt plan skips `_plan_large_bolt` due to raised `seat[2]`, using shallow legacy M16 plan (`18-20 mm` depth) that drops M24/M30 bolts sideways on top of the washer and rejects standing bolts outright. | **16 / 16** |
| **B. Bolt pose misclassified (standing/leaning → lying, or lying → standing)** | [stand_24-6](runs/auto-58fc8df-0967484-hidden/stand_24-6/replay.mp4), [stand_24-3](runs/auto-58fc8df-0967484-hidden/stand_24-3/replay.mp4), [stand_30-0](runs/auto-58fc8df-0967484-hidden/stand_30-0/replay.mp4), [stand_30-5](runs/auto-58fc8df-0967484-hidden/stand_30-5/replay.mp4), [pair_24_24_bn-3](runs/auto-58fc8df-0967484-hidden/pair_24_24_bn-3/replay.mp4), [pair_24_24_bn-5](runs/auto-58fc8df-0967484-hidden/pair_24_24_bn-5/replay.mp4), [pair_30_36_nb-6](runs/auto-58fc8df-0967484-hidden/pair_30_36_nb-6/replay.mp4), [bolt_to_tray-912](runs/auto-58fc8df-0967484-public/bolt_to_tray-912/replay.mp4) | Standing bolts classified as lying are picked upright by the shank, then **rotated 90° horizontal** by the lying planner and dropped sideways! Leaning bolts classified as lying get straight-down grasps that slam into the cyan fixture block or pick at a 35° angle and miss the bore. Lying bolt `912` classified as standing grasps empty air 6 cm above the bolt and quits without trying its `alternatives`. | **~22** |
| **C. Leaning bolt grasp / insertion / stand** | [fixture-904](runs/auto-58fc8df-0967484-public/bolt_and_nut_to_fixture-904/replay.mp4), [fixture-906](runs/auto-58fc8df-0967484-public/bolt_and_nut_to_fixture-906/replay.mp4), [fixture-916](runs/auto-58fc8df-0967484-public/bolt_and_nut_to_fixture-916/replay.mp4), [fixture-918](runs/auto-58fc8df-0967484-public/bolt_and_nut_to_fixture-918/replay.mp4), [pair_30_36_nb-0](runs/auto-58fc8df-0967484-hidden/pair_30_36_nb-0/replay.mp4), [pair_16_24_nb-0](runs/auto-58fc8df-0967484-hidden/pair_16_24_nb-0/replay.mp4) | **(1)** Leaning M16 tilted 55° approach stalls/timeouts right before closing (`904`, `916`), knocks bolt flat (`906`), or shifts in hand and drops off the block edge (`918`). **(2)** Leaning M30 reaches the bore rim ~6 mm off center and immediately stalls/releases (`pair_30_36_nb-0`). **(3)** Leaning bolts in `stand` are explicitly declined (`plan declined: needs lay-flat`). **(4)** `bolt_relook` hovers straight over a leaning M16 (`pair_16_24_nb-0`), causing the overhead wrist view to misclassify it as lying. | **~14** |
| **D. Standing M16 declined / no head_px** | [stand_16-3](runs/auto-58fc8df-0967484-hidden/stand_16-3/start-wrist.jpg), `pair_16_24_nb-1,3,5,7`, `pair_16_30_any-3,6` | **(1)** Standing M16 has no `_set_bolt_flat` (only M24/M30 do) → immediately declined. **(2)** In wrist view, `abs(w_hi - w_lo) <= 1.0 px` leaves `head_px = None`, causing immediate `ValueError: no head direction` even though the bolt is crystal-clear in the right camera. | **~7** |
| **E. Seated bolt head mistaken for nut** | [pair_24_36_any-1](runs/auto-58fc8df-0967484-hidden/pair_24_36_any-1/replay.mp4) | After seating the M24 bolt into `bore_m24`, its hex head on the cyan block is detected as `nut_m36`; the arm hovers directly over the seated bolt head and tries to pick it up. | **1–2** |
| **F. Unrefined plain nut approach / ring tip jam / stand M16 tip-over** | [fixture-912](runs/auto-58fc8df-0967484-public/bolt_and_nut_to_fixture-912/replay.mp4), [ring_30-4](runs/auto-58fc8df-0967484-hidden/ring_30-4/replay.mp4), [stand_16-1](runs/auto-58fc8df-0967484-hidden/stand_16-1/replay.mp4) | `fixture-912`: nut missed wrist refine and descended 4 cm off on side estimate. `ring_30-4`: washer jammed tilted on top of M30 shank (2 mm radial clearance) and froze for 980 steps. `stand_16-1`: M16 placed slightly tilted in tray and tipped over on release. | **3** |
| **G. Hidden speed tax on washers** | [bolt_to_tray-901](runs/auto-58fc8df-0967484-public/bolt_to_tray-901/replay.mp4) | `place_in_tray_stages` sets `RELEASE_OPENING = 0.4`, which is **narrower than the 60 mm washer's held opening (~0.43)**! Gripper fails to drop washer during `release` and all 80 steps of `retreat`, only dropping during `wait` (`gripper=1.0`). Costs **~150–190 wasted steps (~8–10 pts)** on 9/10 washer episodes! | **9/10 washers** |

---

## 3. Stage-by-Stage Compartmentalized Breakdown & Fundamentals Optimization

Rather than patching symptoms per task, the entire system decomposes cleanly into **7 independent pipeline stages**. Each stage has a crisp physical contract, measurable error metric, and high-leverage fundamental fix.

```mermaid
flowchart LR
    S1["1. Fixture & Camera Calib"] --> S2["2. Part Detection & Filtering"]
    S2 --> S3["3. Bolt 3D Pose & Orientation"]
    S3 --> S4["4. Strategy & State Machine"]
    S4 --> S5["5. Grasp Execution & Verification"]
    S5 --> S6["6. Visual Servo / Seat Alignment"]
    S6 --> S7["7. Insertion, Release & Speed"]
```

---

### Stage 1: Fixture Pose & Camera Calibration
**What currently happens:** YOLO pose keypoints on the wrist view give an initial `(x, y, yaw)` → `FixtureRefiner.fit_pose` refines it against the cyan silhouette + bore contrast in the exact wrist camera → `FixtureRefiner.calibrate_right` calibrates the right tripod camera against the fixture silhouette.
- **Verdict: STRONG — KEEP AS FOUNDATION.** On seed 6 across tasks, `FixtureRefiner` corrected 11–15 mm YOLO errors and enabled clean placements (`stand_30-6`, `stand_16-6`, `stack_24-6` washer).
- **One gap to close:** `calibrate_sides` still leaves the **left** camera on noisy keypoint PnP, and when `fixture_refine` skips (e.g., `bolt_to_tray-908`, `bolt_and_nut_to_fixture-908`, `stand_30-5` with `0.00 mm`), the fallback fixture pose can carry 3–5 mm error directly into `stack`'s 5 mm washer budget. Ensure `FixtureRefiner` logs IoU/status and never silently skips when the fixture is in view.

---

### Stage 2: Part Detection, Deduplication & Workspace Filtering
**What currently happens:** YOLO `part_seg.pt` runs on `wrist -> right -> left`; `classical_parts` (`fallback_detect.py`) only runs if YOLO finds nothing or `< 2` sizes for a size rule.
- **Root bugs found:**
  1. **No seated-part / fixture-top exclusion (`pair_24_36_any-1`):** YOLO does not filter detections whose 3D world XY lies inside the cyan fixture block's footprint (or above `z = 0.08` on top of the block). An already-seated bolt's hex head is indistinguishable from a flat nut to YOLO!
     - **Fix:** After `st.fixture` is known, exclude any candidate part for a *pick* goal whose world XY lies inside the fixture block footprint (`|local_x| < hx`, `|local_y| < hy`, plus margin) — except bolts specifically leaning against the outer lean face (`local_x > +0.115`). Even better, track `st.placed_seats` and mask out already-occupied seats.
  2. **Wrist-first preference hurts bolts (`stand_16-3`, `pair_16_24_nb-3/5/7`):** At `HOME_Q`, the wrist camera views parts near the bottom/edge at a steep oblique angle or partially occluded by the fingers (as explicitly noted in [api.md](pack-1521/x/reality-check-practice/docs/api.md#L236-L237)), causing `abs(w_hi - w_lo) <= 1.0` (`head_px = None`) and terrible 2D mask silhouettes. Meanwhile, the calibrated right camera sees the entire spawn zone cleanly at ~45°.
     - **Fix:** Use the wrist camera for **exact 2D table XY** of flat parts (nuts, washers, lying bolts), but ALWAYS cross-check bolt **3D pose & head/tip** against the calibrated right camera silhouette fit!

---

### Stage 3: Bolt 3D Pose Classification & Endpoint Estimation (BIGGEST SINGLE MULTI-TASK LEVER)
**Why this stage alone causes ~25+ failures across `tray`, `fixture`, `stand`, `stack`, and `pair`:**
Currently, whenever YOLO detects a bolt, `policy.py` feeds crude 2D mask percentiles (`88%` and `1%` along SVD axis) from `perception.py:269-270` into `bolt_strategies.classify_bolt_pose()`.
- On standing bolts: the 2D mask is short/symmetric → either `abs(w_hi - w_lo) <= 1.0` (`head_px = None`, goal declined!) OR `fits[STANDING] > 10 mm` → **classified as LYING** → grasped upright and rotated 90° sideways!
- On leaning bolts: the 2D mask touches the cyan block / is foreshortened → `leaning` solves with **0.000 m misfit** (`stand_30-0`, `stand_24-0`, `stack_30-0`, `stack_24-0`, `pair_24_24_bn-0`, `pair_24_36_any-0`), yet `lean_accepted()` rejects it → `ValueError` → **`policy.py` catches it and prints `assuming lying`!!**
- On foreshortened lying bolts (`bolt_to_tray-912`): `STANDING` is checked before `LYING` → misclassified as standing → grasps empty air 6 cm above the bolt and never falls back to `alternatives = (LYING,)`!

**First-Principles Optimization:**
1. **Promote 3D Silhouette Fitting (`fallback_detect.py`) from "fallback" to primary bolt pose estimator** on the calibrated right camera!
   - Why from fundamentals: Rendering the exact known 3D CAD geometry (`BoltDrawing`) through the calibrated right camera (accurate to ~5 mm after `FixtureRefiner`) and maximizing mask IoU over `(lying, standing, leaning)` uses the **entire 2D silhouette** (not two noisy 1%/88% extreme pixels), already achieves **287/290 (99.0%)** pose accuracy, never suffers from `abs(w_hi - w_lo) <= 1.0`, and directly yields calibrated 3D `head_xyz` and `tip_xyz`!
   - **Bonus:** You have **TWO** calibrated views (`wrist` + `right`)! Joint multi-view silhouette IoU (or cross-checking a 3D hypothesis from right camera by projecting it into the exact wrist camera!) completely eliminates single-view foreshortening ambiguity (making `bolt_to_tray-912` impossible: a lying bolt pointing toward the right camera is completely broadside in the wrist camera!).
2. **Audit `lean_accepted()` and `FIXTURE_LEAN_FACE_X` against `tabletop.py:1076-1089`:**
   - In `tabletop.py`, `lean_pose` puts the bolt on `lean_face` at `theta = tip_over_angle(part) + (3°..8°)` (plus 2° MuJoCo creep). Compute exact `tip_over_angle` for M16, M24, M30 and check why seeds 0/5/7 failed `lean_accepted()` despite `leaning misfit = 0.000 m`!
   - **Never silently fall back to `"assuming lying"`** when `fits['lying'] > 0.04 m` and `fits['leaning'] < 0.002 m`!
3. **Never run overhead `bolt_relook` on a non-lying bolt** (`pair_16_24_nb-0`): an overhead camera 20 cm straight above a leaning bolt cannot distinguish tilt from length. Determine pose from the oblique right camera *before* deciding whether to do a wrist re-look.

---

### Stage 4: Strategy Selection & Closed-Loop Recovery
**What currently happens:** Every goal is a single-shot open-loop script. If `lift` reports `empty-grasp` (gripper fully closed `< 0.08` or fully open `> 0.95`), `Mover._finish` simply truncates the remaining stages and moves on to `hold` — **even when 900+ steps (45+ seconds!) remain in the episode!**

**First-Principles Optimizations:**
1. **Unify `stack` with `_plan_large_bolt` (1-line fix worth +10 to +15 contest pts!):**
   - Look at `insert_plan.py:163`:
     ```python
     if bolt.length > .05 and float(seat[2]) <= CELL["block_top_z"] + .001:
         return _plan_large_bolt(...)
     ```
   - Because `hidden_stack.py:37` passes `raised = seat + [0, 0, thickness]`, `seat[2] = 0.120 > 0.116` → **every `stack_24` and `stack_30` episode bypassed `_plan_large_bolt`!**
   - Remove the `float(seat[2]) <= ...` guard (and pass `washer_thickness` into `_plan_large_bolt` so `requested_depth` and `clears_fixture` account for the 5 mm raised bearing rest). Immediately unlocks both deep guided insertion AND `_set_bolt_flat` for standing M24/M30 bolts on `stack`!
2. **Unify "Lay Flat + Re-look + Re-pick" as a Universal Canonicalization Primitive:**
   - Look at our data: on **LYING** bolts, `rc_v1` is **16/16 = 100%** on `stand` + `pair` and **15/15 = 100%** on `fixture`!
   - Look at where all the complexity and fragility lives:
     - Standing M16 bolt → currently declined (`pair_16_*`, `stand_16` insertion)
     - Leaning M16 bolt → tilted 55° grasp stalls or shifts in hand (`fixture-904, 906, 916, 918`)
     - Leaning M16/M24/M30 in `stand` → currently declined (`stand_*-7`)
     - Leaning M24/M30 in `pair` → shifts in hand and misses bore rim (`pair_30_36_nb-0`)
   - **Fundamental robotics insight:** Just as `nut_lay_flat_stages` already turned on-edge nuts from 0% into ~100% by **knocking/tipping them flat and re-looking**, a **gentle knock-over / lay-flat primitive** for leaning bolts (and standing M16 bolts) takes ~60–80 steps, converts *every* leaning/standing bolt into an easy lying bolt on the open table, and immediately routes it into the **100%-reliable lying pipeline**!
   - Note: For a bolt leaning against the fixture block, a closed-finger push or gentle top-down pull away from the block lays it flat in 1 second with **zero safety-box risk** (no 55° wrist tilt near the table or fixture!).
3. **Closed-Loop Recovery on `empty-grasp` (never waste 1000 remaining steps!):**
   - If `after_lift` sees `empty-grasp`:
     - If `target.alternatives` is non-empty (e.g., `bolt_to_tray-912` where `LYING` was the alternative to `STANDING`), immediately retry with the alternative pose!
     - Otherwise return to `go_look`, re-perceive with wrist+right, and retry once (up to 1 retry per goal as long as `step < 850`).
4. **Add a M36 / `pocket_act` vs `rc_v1` check:** Notice in `auto-58fc8df-0967484-hidden`, `m36 -> rc_v1` actually **SEATED ALL 8/8 M36 NUTS** on `pair_30_36_nb` (0..7) and **7/8** on `pair_24_36_any` (only missing seed 1 because of the seated-M24-head confusion bug)! `rc_v1`'s nut pipeline (with `nut_lay_flat_stages` + `_place_large_nut`) is actually **~95%+ reliable on nuts once the seated-bolt-head filter is added**!

---

### Stage 5: Grasp Mechanics & In-Hand Pose Uncertainty
**What currently happens:**
1. **`hidden_stack.py` Washer Grasp Offset Bug:**
   - `plan_washer_over_bore` computes `c_tool = grasp_rot.T @ (centre_at_grasp - realised)` without zeroing `c_tool[1]` (the gripper's self-centering closing axis!) and without settling before `close` (`pick_stages` jumps straight from `descend` at 4 mm tolerance into `close`).
   - Result: washer lands **6–10 mm off the bore** on 13/16 episodes, violating `WASHER_CENTRE_TOL = 5 mm` (and blocking M30's 2 mm shank clearance!).
   - **Fix (2-part):**
     1. Add a 10-step `pinch-height` settle before `close` (just like `nut_pick_stages`), AND zero `c_tool[1] = 0.0` (parallel jaw self-centering).
     2. **Even better (Stage 6 below):** Visually verify/servo the held washer directly over the bore mouth in the wrist camera before releasing!
2. **Plain nut approach missing wrist refine (`bolt_and_nut_to_fixture-912`):**
   - When `nut_approach_stages` falls back to plain approach, if the wrist camera at `HOVER_Z = 0.16` fails to refine (`again is None`), it blindly descends on a 4 cm-off side-camera estimate!
   - **Fix:** If `approach` finishes with `again is None` and the part came from a side camera, hover slightly higher (`z = 0.24`, wider field of view!) to guarantee the nut is inside the wrist frame and re-detect before descending.

---

### Stage 6: Closed-Loop Visual Alignment Before Placement (Zero-Error Precision)
**The biggest untapped fundamental capability in this entire cell:**
The wrist camera is **rigidly bolted to the gripper with exact kinematics** and looks straight down between the fingers! Right now, **almost EVERY placement (`washer`, `bolt`, `nut`) is 100% open-loop after grasp** — assuming zero slip during closing, lifting, and 90° turning.

Look at what the wrist camera can actually see **right before placement**:
1. **Washer-over-bore (`stack_24`, `stack_30`) — `< 1 mm` closed-loop centering:**
   - In `stack_30-1` `00:02` and `stack_24-2` `00:02`, while hovering 2–3 cm above the bore, **both the bright circular washer AND the dark circular bore mouth are clearly visible in the wrist image**!
   - Even simpler: before lowering, pause 3 steps at `hover + 3 cm`, detect the washer's inner hole circle center AND the bore mouth circle (or projected `mouth` from `FixtureRefiner`) in the wrist frame, shift XY by the measured error (usually 2–8 mm), and then lower + release! That drives washer placement error from **6–10 mm → < 1.5 mm** (100% pass rate + ~100% precision $Q$!).
2. **Held-bolt visual measurement (`insert_plan.py` `held-look` hook):**
   - `insert_plan.py:266` and `:631` ALREADY HAVE a `part.measure_held(kin, actual_q)` hook at `held-look` — it is simply **never passed by `policy.py`**!
   - When the bolt is held upright over the bore, the bright vertical bolt shank is directly in front of the wrist camera (`pair_30_36_nb-0` `00:08`, `stack_24-2` `00:07`), letting you measure both lateral tip offset and residual tilt directly before lowering!

---

### Stage 7: Insertion Compliance, Release Mechanics, and Speed Optimization
**Three high-value physical fixes at the final stage:**

1. **Add Chamfer-Finding Spiral Search to `_plan_large_bolt` (fixes `pair_30_36_nb-0` and raises precision $Q$):**
   - Look at `insert_plan.py:659`: `_plan_large_bolt`'s `lower()` checks `if stalled: target_z = here[2]` and **gives up immediately** on first rim contact!
   - Yet `fixture.py:284` already proved that a gentle 4–8 mm widening spiral while pressing lightly (`SPIRAL_PRESS = 4 mm`) finds the 8 mm 45° chamfer (`chamfer = 0.008 m` on all three bores!) and drops the bolt cleanly into the hole.
   - Adding a conditional spiral search *only when `lower` stalls above full depth* costs **0 extra steps on clean insertions** and rescues every 3–8 mm rim hang-up!
2. **Fix `RELEASE_OPENING` for Washers in `place_in_tray_stages` (`strategy.py:33`) — Instant +8–10 pts on every washer in `bolt_to_tray`:**
   - Currently `RELEASE_OPENING = 0.40`, while a held 60 mm `washer_m33` sits at `opening ≈ 0.43`. Opening to `0.40` does NOTHING, wasting ~170 steps waiting for `wait` (`gripper = 1.0`).
   - **Fix:** Set `RELEASE_OPENING = 0.65` (or `max(0.50, held_opening + 0.15)`), and terminate `retreat`/`wait` early once `opening` exceeds `held_opening + 0.12` and arm clears the tray. Drops washer tray episodes from ~320–374 steps → **~170 steps** (~94 pts → **~102.5 pts**!).
3. **Fix `stand_16` Release Tip-Over (`stand_16-1`):**
   - In `hidden_stand.py:182`, `step_down` steps down 22×5 = 110 steps and releases while `clear-fingers` backs out horizontally. On short M16 bolts (`total = 60 mm`, `head_height = 10 mm`, `across_flats = 24 mm`), any slight tilt or horizontal drag during finger opening tips the bolt over (`stand_16-1` `00:04`–`00:05`).
   - **Fix:** Pause 6 steps at `floor_z` with fingers closed to settle vertical, open smoothly to `release_opening = 0.65` with zero XY motion, and lift straight UP slightly before backing out so pads never brush the shank.
4. **Speed & Step-Budget Trimming Across All Tasks (`implied Q` & `steps`):**
   - Look at `policy.py:222`: between Goal 0 and Goal 1 in `fixture` and `pair`, the arm spends **~120–180 steps** flying all the way back to `HOME_Q` (`go_look`) even when it **already detected Goal 1's part at step 0**! Going directly to Goal 1's approach/hover (using the cached Step-0 estimate, then refining with the wrist on arrival!) saves **120–150 steps** on every 2-goal task (`fixture`, `pair`, `stack`), worth **+3 to +4 points per episode** at zero reliability cost.
   - Look at `strategy.py:181-182`: `retreat` (80 steps `count`) + `wait` (80 steps `count`) = 160 fixed count steps on tray drops when the episode only needs the part to settle for ~10–15 steps! Changing `retreat` to `"reached"` at `HOVER_Z` (or shorter `count=25`) trims another 50–80 steps on `tray`.
   - Look at `ring_act`: `ring_24` gets 8/8 (100%) but only **60.6% precision $Q$** (mean 87.8 vs 99.1 theoretical!) because `release[2] += 0.0025` intentionally introduces a 2.5 mm eccentric offset that cuts into `play = 0.5*(34-24)+0.5 = 5.5 mm`, reducing precision score! And `ring_30-4` jammed for 980 steps on the top of the shank: adding a simple **jam detector** (if washer hasn't dropped after 60 steps post-release, gently tap/re-nudge downward) turns 15/16 into 16/16.

---

## 4. Prioritized Optimization Roadmap (Ranked by Contest Score ROI)

| Priority | Change | Target Stage | Tasks Impacted | Est. Pass-Rate Jump | Est. Contest Score Gain |
|---:|---|---|---|---|---:|
| **P0** | **Unblock `_plan_large_bolt` for `stack` + fix washer `c_tool[1]=0` & settle (or wrist-cam centering)** | Stages 4, 5, 6 | `stack_24`, `stack_30` (18.75% wt) | 0/16 → ~12–14/16 | **+11 to +14 pts** |
| **P1** | **Use calibrated right-camera 3D silhouette fit (`fallback_detect`) for ALL bolt pose classification + never default to "lying" when leaning misfit ≈ 0** | Stage 3 | `stand`, `pair`, `stack`, `tray`, `fixture` | Fixes ~22 misclassifications across all tasks | **+10 to +13 pts** |
| **P2** | **Add knock-over / lay-flat + re-look primitive for leaning bolts (and standing M16)** | Stage 4 | `fixture`, `stand`, `pair`, `stack` | Leaning 0/24 → ~20/24; `fixture` 75% → 95% | **+8 to +11 pts** |
| **P3** | **Filter out already-seated parts on the fixture block from `detect_parts` / `classical_parts`** | Stage 2 | `pair`, `fixture` | Fixes seated-head-as-nut bug (`pair_24_36_any-1`) | **+1 to +2 pts** |
| **P4** | **Add conditional spiral search to `_plan_large_bolt` + `empty-grasp` retry using `alternatives`** | Stages 4, 7 | `pair`, `stack`, `tray` (`912`) | Rescues rim hang-ups & `bolt_to_tray-912` | **+2 to +4 pts** |
| **P5** | **Fix `RELEASE_OPENING = 0.65` for washers in `place_in_tray_stages` + skip full `HOME` return between goals** | Stage 7 | `tray`, `fixture`, `pair`, `stack` | Speed bonus + precision across all successes | **+2 to +3 pts** |

**Projected combined impact:** Lifting `stack` (3.6 → ~75+), `pair` (29.5 → ~75+), `stand` (44.8 → ~85+), `fixture` (59.7 → ~80+), and `tray` (92.3 → ~99+) moves total score from **49.34 → ~82–88+**, entirely from first-principles physics, perception geometry, and closed-loop verification — with zero protective stops.
