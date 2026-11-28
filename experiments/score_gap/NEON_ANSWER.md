# Score-Gap Analysis: Run #102 vs Run #84 and Path to 67+

*Scorer reference: `engine/rc_engine/score.py` (`engine-v2`).*
- Completed rep: `70 + Q * (5 + 10 * log2(1200 / steps))` (`75–106+` raw pts at `Q=1`).
- Incomplete rep: `(15 / 0.7) * (0.7*k + 0.2*sum(progress_i)) / n`, strictly `< 15` raw pts (`4.29` max for `n=1, k=0`; `7.50–9.64` for `n=2, k=1`). Decoy in any seat = `0`.
- Total: `(p1 + p2 + 1.5*(h1 + h2 + h3 + h4)) / 8`, each task = mean of 4 reps.
- Marginal value of **one** completed rep (at ~95–105 raw pts): **+2.97 to +3.27 total pts** on a public task (`p1, p2`), **+4.45 to +4.91 total pts** on a hidden task (`h1–h4`).

---

## 1. Why Run #102 Did Not Beat 13.09 (Ranked by Points Lost)

Run #84 (`13.09`) hit a lucky **4/4 on `p1`** (`104.75` raw pts). Against that benchmark, #102 lost points from three compounding causes:

| Rank | Cause | Estimated Total Pts Lost vs #84 / Potential | Mechanism |
|---:|---|---:|---|
| 1 | **Tray (`p1`) regression to the mean across the 70-pt completion cliff** | **-3.24 to -6.48 total pts** (1–2 dropped reps) | At `p = 0.75` (#84 prior), `P(4/4) = 31.6%` and `P(<=3/4) = 68.4%`. Even at #102's held-out `15/19 = 78.9%`, `P(<=3/4) = 61.2%` (`P(3/4) = 41.4%`, `P(<=2/4) = 19.8%`). Dropping **1 tray rep** drops `p1` from `104.75` to `~78.81` (`-25.94` raw = **-3.24 total pts**). Everything #102 added only produced partial credit: `p2` nut-only (`7.5–8.8` raw = **+0.94 to +1.10 total**) plus `h1–h4` partial (`0–2` raw avg = **+0.0 to +1.5 total**). Net with 3/4 tray: `9.85 + 1.00 + (0..1.5) = 10.85–12.35 < 13.09`. To offset 1 dropped tray rep without any new completions, #102 would need `p2 + 1.5*sum(h) > 25.94` (e.g., `p2 = 8.0` plus `> 3.0` raw avg on *all 4* hidden tasks). |
| 2 | **Zero completions outside `p1` (all added strategies trapped `< 15` raw pts)** | **-11.0 total pts on `p2`**; **-11 to -18 total pts per hidden task** | `p2` bolt insertion failed `0/12` (turn-head-up hit safety box / J3 limit), capping `p2` at `~8` raw (`+1.0 total`) instead of `~95` (`+11.9 total`). On `h1–h4`, the parser returned **no goals** on standing-bolt and ordered washer+bolt prompts (`0.00`), YOLO missed M36/M24 nuts (`0/4`), and M24/M30 grasps missed (`0/4`). Partial credit cannot overcome the 70-pt step function. |
| 3 | **Speed-cap / guard / calibration overhead on `p1` itself** | **-0.4 to -1.25 total pts** (even if `p1` goes 4/4) | #102 added a `0.45 m/s` command-lead speed cap, safety box, J1/J3 guards, empty-grasp checks, and per-episode side-cam PnP calibration. Slowing `p1` from ~150 steps (`105.0` raw) to 250 steps (`97.6` raw) or 300 steps (`95.0` raw) costs `7.4–10.0` raw pts = **-0.92 to -1.25 total pts** even on 4/4—enough by itself to erase the entire `+1.00 total` gain from `p2` nut-only. |

**Key takeaway**: Because **best submission counts** and partial credit is capped `< 15`, adding partial-credit strategies cannot reliably beat a 4/4 `p1` run. Only **crossing the 70-pt completion threshold** on `p2` and `h1–h4` moves the needle.

---

## 2. Next Changes Ranked by Expected Total Points Gained per Hour

Assumes ~18 hourly submissions remaining until Sun 12:30 London. Focus exclusively on **turning 0% tasks into 60–85% completion (70+ raw pts)**, using fast fallbacks instead of retraining.

| Rank | Change | Est. Effort | Expected Raw Gain | Expected Total Pts Gain | Pts / Hour | Why This Rank |
|---:|---|---:|---:|---:|---:|---|
| **1** | **Wrap existing camera-only M16 insertion (12/13 lying) into `p2` after nut-first** | **1.0–1.5 h** | `+64 to +72` on `p2` (`8 -> 72–80`, ~75–85% @ ~93 pts) | **+8.0 to +9.0** | **~6.0–8.0** | Skill already exists and works 92% on lying starts; replaces the `0/12` J3-limit turn-head-up motion. Immediately beats 13.09 even on 3/4 `p1` (`9.85 + 9.0 = 18.85`), and builds the reusable bore-insertion primitive for `h4` and `h1`. |
| **2** | **Fix instruction parser for all hidden prompts (`h3`, `h1`, `h2`, `h4`) + decoy filtering** | **0.5–1.0 h** | Unblocks `h1, h2, h3` (prerequisite for +30–45 total pts) | *Multiplier* | *Do before #3–#6* | Currently returns no goals on `"Stand the M16 bolt on its head inside the tray"` and `"Centre the washer over the M24 bore, then insert the M24 bolt through it"`. Parse arbitrary sizes (M16/M24/M30/M36, M24/M33 washers), ordered clauses (`then`, `through it`), upright/head-down verbs, and explicitly ignore unmentioned decoys (decoy in any seat = `0`). |
| **3** | **Implement `h3` (stand bolt on its head inside tray, `n=1`)** | **1.5–2.0 h** | `+57 to +76` on `h3` (60–80% @ ~95 pts) | **+10.7 to +14.3** | **~6.0–8.0** | Cheapest hidden completion: `n=1`, 1.5x weight, huge tray XY tolerance (no tight bore). Grasp shank, reorient head-down (same wrist posture as upright/insertion), lower to tray floor, slow release. |
| **4** | **Generalize `p2` bore-insertion & nut-seating to `h4` (M24/M30 bolts, M24/M36 nuts)** | **2.0–3.0 h** | `+54 to +72` on `h4` (60–80% @ ~90 pts) | **+10.1 to +13.5** | **~4.0–6.0** | Already parses. Two narrow fixes: (a) parameterize working M16 grasp/insertion offsets by nominal bolt diameter/length for M24/M30; (b) add a **geometric/contour table-ROI fallback** when YOLO misses huge M36 (~55mm) or M24 nuts (measure blob diameter in mm via calibrated cam). Filter strictly by target size to avoid decoys. |
| **5** | **Tip-over-to-lying fallback for `"bolt pose unclear"` (standing/leaning M16, M24)** | **0.5–1.0 h** | Recovers ~25% of `p2`/`h4`/`h3` starts (`+20–25` raw where applicable) | **+3.0 to +7.0** | **~4.0–7.0** | Much faster than retraining perception on small standing/leaning bolts: when pose is unclear, run a controlled low-speed side sweep inside the safety box to knock the bolt flat, wait ~15 steps to settle, then execute the 92% lying pipeline (costs ~40 steps = ~1.5 raw pts vs +85 raw pts gained). |
| **6** | **Compose `h1` (ordered washer flat over `bore_m30`, then M30 bolt through it, `n=2`)** | **2.0–3.0 h** | `+44 to +66` on `h1` (50–75% @ ~88 pts) | **+8.3 to +12.4** | **~3.5–5.0** | Pure composition of existing primitives: flat-place washer over `bore_m30` keypoint (same as nut-in-pocket) -> verify release/settle -> run M30 insertion from #4 (with +5mm washer thickness Z-clearance). Strictly enforce order. |
| **7** | **Implement `h2` (washer dropped over standing M30 bolt shank onto head, `n=1`)** | **2.5–3.5 h** | `+48 to +71` on `h2` (50–75% @ ~95 pts) | **+8.9 to +13.4** | **~3.0–4.5** | `n=1` and 1.5x weight, but tighter radial clearance (~2mm: M33 washer ID vs M30 shank). Requires wrist-cam top-down centering directly over the standing shank tip before lowering straight down. |
| **8** | **Fix `p1` tray reliability (`79% -> 95%+`) + restore `p1` speed** | **1.5–2.0 h** | `+17 to +21` on `p1` (`83 -> 100–104`) | **+2.1 to +2.6** *(+ variance floor)* | **~1.2–1.7** | Fix washer edge-slip off pad edges, retry on empty-grasp instead of burning 1200 steps, and lift unnecessary speed-cap drag on `p1`. Lower raw pts/hr than new completions, so do after `p2` + `h3`/`h4` (or in parallel) to lock in 4/4 reliability on final submissions. |

**Do NOT spend time on**:
- Tuning partial-credit heuristics (`< 15` raw pts ceiling).
- Speed/precision micro-tuning on already-working tasks (halving 300 -> 150 steps adds only `+10` raw = `+1.25` public / `+1.88` hidden total pts).
- Full YOLO retraining when a 30-min geometric fallback (M36/M24 nuts) and 30-min tip-over maneuver (standing/leaning M16/M24) unlock completions immediately.

---

## 3. Cheapest Hidden-Task Skills to Reach Full Completion (70+ Points)

Because partial credit is capped `< 15` and hidden tasks carry **1.5x weight** (`+15.9 to +19.6` total pts for a full 4/4 task, `+4.45 to +4.91` total pts per single completed rep), rank the 4 hidden tasks by **cost to reach 70+ completion**:

1. **Cheapest: `h3` — Stand a bolt on its head inside the tray (`n=1`)**
   - **Why cheapest**: Single placement (`n=1`, no `p^2` compounding), wide tray XY tolerance, no tight bore/pocket fit. Only needs parser support + shank grasp + head-down wrist orientation + gentle vertical placement on the tray floor.
   - **Expected payoff**: 60–80% completion (`57–76` raw) = **+10.7 to +14.3 total pts**.

2. **Second cheapest: `h4` — Unused sizes (`bore_m24/m30`, `hex_m24/m36`, decoys, `n=1–2`)**
   - **Why cheap**: Already parses, and directly reuses the `p2` nut-in-pocket and newly-wrapped M16 bore-insertion controllers. Only needs bolt-size grasp parameterization (M24/M30), geometric blob fallback for M36/M24 nuts, and strict target-size decoy filtering.
   - **Expected payoff**: 60–80% completion (`54–72` raw) = **+10.1 to +13.5 total pts**.

3. **Third: `h1` — Ordered washer flat over `bore_m30`, then M30 bolt through it (`n=2`, ordered)**
   - **Why third**: Zero new low-level skills once `h4` (M30 insertion) and washer pick work—just parser support for ordered clauses, flat-place washer over `bore_m30` keypoint, and M30 insertion through it. Slightly riskier than `h3`/`h4` only because `n=2` compounds failure probability (`p_washer * p_bolt`) and requires strict ordering.
   - **Expected payoff**: 50–75% completion (`44–66` raw) = **+8.3 to +12.4 total pts**.

4. **Fourth (hardest of the 4, still high value): `h2` — Washer dropped over standing M30 shank onto its head (`n=1`)**
   - **Why fourth**: `n=1` is favorable, but threading a washer onto an elevated standing shank has ~2mm radial clearance without a chamfered bore to self-center it. Needs accurate top-of-shank localization (wrist-cam centering right above the bolt tip) plus a flat, centered washer grasp.
   - **Expected payoff**: 50–75% completion (`48–71` raw) = **+8.9 to +13.4 total pts**.

### Projected Trajectory Across the Remaining ~18 Hours
- **Now (#84)**: `13.09` (`p1` only)
- **+ `p2` M16 wrap (hour 2)**: `~19–22`
- **+ Parser + `h3` standing bolt (hour 5)**: `~33–35`
- **+ `h4` unused sizes + tip-over fallback (hour 9)**: `~45–48`
- **+ `h1` ordered washer+bolt (hour 12)**: `~56–59`
- **+ `h2` washer on standing shank + `p1` reliability pass (hour 16–18)**: `~67–70+` (top-3 range)
