# Classical methods for our sub-problems

Research run by Keanu's Claude with Parallel search, Sat 28 Nov 2026, about 14:40. Keanu's lane is the
classical side (geometry, calibration, scripted grasp, insert and recovery, motion).

**How far to trust this.** The techniques and sources are real. The numbers marked *(estimate)* are the
research agent's judgement, not from a source, and nothing here has been run in our simulator yet. Treat
each recipe as ASSUMED until someone runs it, and post what you find.

## Ranked: what to build first

| # | What | Why | Section |
|---|---|---|---|
| 1 | State machine with grasp verification and retry | Turns silent failures into recoveries, on every task | 8 |
| 2 | Wrist-camera look, move, look again over the part and the fixture | Removes the side-camera error with no calibration work | 2 |
| 3 | Joint-space transit at the rate limit, Cartesian only for the last 10 to 15 cm | Cheap speed bonus | 7 |
| 4 | Hold the bolt by the head, drop it vertically into the chamfered hole | Our clearance is forgiving | 3, 5 |
| 5 | Fixture pose from all six hole and pocket centres by ray-plane and a rigid fit | A few lines, no PnP ambiguity | 1 |
| 6 | Nut yaw from its hexagon, small wiggle; wall-push for washers | Hardest cases, so last | 4, 6 |

## 1. Pose from pixels when the cameras are slightly off

- **Fixture pose (x, y, yaw).** Back-project each hole-centre pixel onto the plane at the block's top height
  (0.115 m), then fit a 2D rigid transform to the drawing's points (Kabsch / Procrustes). Three points are
  enough; using all six holes and pockets averages the error. Standard ray-plane measurement:
  <https://www.mvtec.com/fileadmin/Redaktion/mvtec.com/products/halcon/documentation/solution_guide/solution_guide_iii_c_3d_vision.pdf>
- **If using PnP instead:** `cv2.solvePnPGeneric(..., flags=cv2.SOLVEPNP_IPPE)` needs four or more coplanar
  points and returns two poses; choose by reprojection error and a near-vertical plane normal, then
  `cv2.solvePnPRefineLM`. <https://docs.opencv.org/4.13.0/d5/d1f/calib3d_solvePnP.html>,
  <https://github.com/tobycollins/IPPE>
- **Two cameras:** minimise reprojection error from both over (x, y, yaw) with
  `scipy.optimize.least_squares`.
- **The fixture cannot calibrate the camera by itself:** its pose and the camera's pose trade off. Use the
  hand (known from joint angles) as the 3D reference if the camera error has to be estimated, or better,
  treat the side cameras as coarse (1 to 2.5 cm, *estimate*) and let the wrist camera finish the job.
- **Part size from its mask:** back-project the mask's long and short axes onto the table plane and compare
  with the drawing. A 15 mm camera shift changes scale by about 2% *(estimate)*.
- Fails when: points are nearly collinear, the wrong plane height is used, or IPPE picks the wrong branch.

## 2. Closing the loop with the wrist camera

- The wrist camera is exactly calibrated to the hand (checked by Natalie and two other agents today).
- **Look, move, look:** stop above the target, take one frame, back-project the keypoint to the known plane,
  move, look again. Two or three rounds.
- **Servo form** for a camera looking straight down, translation only: `dx = Z * e_x`, `dy = Z * e_y`, with
  `Z` the known height above the plane and a gain of 0.5 to 0.8. General law `v = -lambda * L^+ * e`:
  <https://visp-doc.inria.fr/doxygen/visp-daily/tutorial-ibvs.html>
- Expect about 1 to 2 mm *(estimate)*. Fails when `Z` is wrong or the gripper hides the target up close.

## 3. Peg in hole with no force sensor

- Theory (Whitney): jamming is avoided while the side force stays under axial force / friction, wedging
  while the tilt stays under clearance / friction. Small tilt and low friction matter most.
  <https://ocw.mit.edu/courses/2-875-mechanical-assembly-and-its-role-in-product-development-fall-2004/6abbc6934125042e12e9d153f87f9278_cls3_rgd_prt_mn4.pdf>
- Our holes are 20, 28 and 35 mm for 16, 24 and 30 mm bolts: 2 to 2.5 mm a side plus a chamfer. Hold the
  bolt by the head, keep tilt under 1 to 2 degrees, descend vertically, let go 5 to 10 mm above *(estimate)*.
- **If it misses:** spiral search with a step per turn of at most twice the clearance.
  <https://www.researchgate.net/publication/2406220_Search_Strategies_for_Peg-in-Hole_Assemblies_with_Position_Uncertainty>
- Contact without a force sensor: the gap between commanded and measured joint positions *(untested)*.

## 4. Thin and awkward parts with a parallel gripper

- **Washer or flat nut:** slide it against the tray wall or the fixture and pinch from the side; or pinch
  across the diameter with the pads about 1 mm above the table *(estimate; and note our fingertips travel
  about 23 mm towards the table as they close)*. Slide-to-edge and pivot-and-regrasp:
  <https://pmc.ncbi.nlm.nih.gov/articles/PMC7805883> (uses force control; ours would be position moves).
- **Standing or leaning parts:** push to topple, or use a wall as a stop. Primitives listed without
  parameters in <https://arxiv.org/html/2310.17785v3>, <https://arxiv.org/html/2409.05493v2>.
- Fails when: a light PLA part skitters away from a push.

## 5. Bolt from lying to head-up

- Grasp the head across its flats with the hand pointing down, lift, then turn the hand 90 degrees about
  the finger-closing axis so the shank hangs down. Lift before turning so the shank clears the table.
- Pivot under gravity: grasp off-centre with a light grip and lift; the part swings to vertical
  (<https://arxiv.org/pdf/1809.08420>; *untested on our gripper*).
- Regrasp by placing and picking again: <https://arxiv.org/html/1912.02752v1>
- Fails when: the head slips in the pads.

## 6. Seating a hex nut

- **Yaw from the outline**, modulo 60 degrees: `theta = atan2(sum(sin(6a)), sum(cos(6a))) / 6` over the
  contour's tangent angles `a` *(the research agent's recipe)*. Turn the wrist by the smaller of the two
  ways round, at most 30 degrees.
- Tolerance to first order: `theta <= 2 * clearance / circumradius` *(derivation, ignores the lead-in)*.
- Let go 3 to 5 mm above the pocket, then a yaw wiggle of about 3 degrees *(estimate)*.

## 7. Fast, safe motion under the 0.05 rad step limit

- 0.05 rad per 50 ms is 1 rad/s per joint. Scale all joints by `max|dq| / 0.05` so they arrive together.
- Joint-space moves for transit; Cartesian lines only for the last 10 to 15 cm.
  <https://modernrobotics.northwestern.edu/nu-gm-book-resource/9-1-and-9-2-point-to-point-trajectories-part-1-of-2>
- **mink 1.4** (in the judged image): `FrameTask` plus `PostureTask(cost=1e-3)`, limits `ConfigurationLimit`,
  `VelocityLimit`, `CollisionAvoidanceLimit`; loop `vel = mink.solve_ik(cfg, tasks, dt, "daqp", limits=limits)`
  then `cfg.integrate_inplace(vel, dt)`. A wrist-against-floor collision pair is in
  <https://github.com/kevinzakka/mink/blob/main/examples/arm_ur5e.py>.
- Damped least squares: `dq = J^T (J J^T + lambda^2 I)^-1 e`.
  <https://mathweb.ucsd.edu/~sbuss/ResearchWeb/ikmethods/iksurvey.pdf>
- A UR arm has 8 IK solutions: choose by closeness to the current joints and keep the wrist above the table.

## 8. Reliability: verify, retry, recover

- Stages: approach, descend, grasp, **verify**, lift, transfer, place, recover. Verify is its own stage,
  with at most 3 retries.
- **Stall width:** a gripper that does not close fully is holding something. Compare the opening with the
  part's expected width (within about 2 mm, *estimate*), and check again during transport: a sudden change
  means a drop, so look again and retry.
- A retry from the same pose repeats the same miss: look again, shift the approach a little, open wider.
  <https://docs.pickit3d.com/en/latest/robots/application-programs/bin_picking_program.html>

## Already known to us from today's runs

- Fingertips travel about 23 mm along the approach axis while closing, and start slowly (Keanu, PR #7).
- From the right camera the block hides the tray floor; locate the tray from the block-top holes (PR #7).
- Side cameras move up to 15 mm and 1.5 degrees per axis each episode; the wrist camera at home is exact
  (Natalie, confirmed from `tabletop.py` and `public.json`).
- Tika's Devin's experts already do lying bolts, flat nuts and the washer from true poses, and are weakest
  on leaning M16 bolts and nuts on edge (PR #8): sections 4 and 5 are aimed at those.
