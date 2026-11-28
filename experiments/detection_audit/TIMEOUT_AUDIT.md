# Policy `/act` Timeout Audit and Guard (`e058d1d` and `58fc8df`)

This audit investigates the hidden-task `policy_timeout` early endings across our judged submissions (`#84`: 2, `#102`: 2, `#117`: 0, `#129`: 1, `#138`: 1; `act_budget_exceeded: 0` in all five) and measures the wall time of every `/act` call on both CPU and Linux GPU.

## 1. Pack Limits and Exact Runner Attribution (`RULES.md`, `docs/api.md`, `rc_runner`)

- **Cumulative `/act` budget:** 90.0 s per repetition (`contestants/RULES.md:214`, `runner/rc_runner/episode.py:383`). Runner and simulator time do not count.
- **Per-call deadline and connect timeout:** `episode.py:565` calls `_bounded_act(..., budget=act_budget - policy_elapsed)`, which calls `PolicyClient.act(..., timeout=budget, retries=0)` with `connect=min(timeout, 5.0)` (`policy_client.py:114`). Judged `/act` calls are never retried (`RULES.md:189`).
- **Critical distinction (`policy_timeout` vs `act_budget_exceeded`):**
  - If an `/act` call uses up the remaining 90 s budget (`policy_elapsed + policy_duration >= act_budget` or `_PolicyDeadline`), `episode.py:568-585` returns `finish_scenario_deadline()`, which sets `end_reason = "act_budget_exceeded"` and `failure_code = None`. In `scoring.py:245-252`, that increments `ended_early.act_budget_exceeded` (0 in all judged runs), NOT `policy_timeout`.
  - `ended_early.policy_timeout` ONLY increments when `PolicyClient.act` catches an `httpx.TransportError` (`ConnectTimeout <= 5 s`, `ConnectError`, `ReadError`, `WriteError`, `RemoteProtocolError`, or a backend per-call read timeout smaller than 90 s) **while `< 90 s` has elapsed and the container is still alive** (`policy_client.py:139-162`, `episode.py:580-590`).

## 2. Two Root Causes Reproduced in Live Simulation

We extracted `rc_runtime` directly from the published v13 image (`ghcr.io/lucasucal/rc-policy@sha256:35798e9e...`) and played both `snowcodeer/realitycheck-policy@e058d1d` + HF `9f4e585` (`#129`) and `58fc8df` + HF `0967484` (`#148`, `RouterPolicy`) through the exact `RuntimeServer` + `PolicyClient(retries=0)` + `EpisodeManager` (`RC_SAFETY_STOP=enforce`):

- **CPU (`M5 Pro`):** 40 distinct task types x 2 seeds = 80 episodes per build (`55,499` calls on `e058d1d`; `44,842` + `880` `ring_act` calls on `58fc8df`).
- **Linux GPU (`Modal NVIDIA A10`, CUDA + EGL):** 16 task types x 2 seeds = 32 full un-shortcutted 1,200-step episodes per build (`24,203` calls on `e058d1d`; `16,978` calls on `58fc8df`).

### Root Cause A: `RuntimeServer` HTTP/1.0 Non-Keep-Alive + `listen(5)` `ConnectTimeout` (Explains `#84` through `#138`)

1. Run `#84` (`155205b`) had 2 `policy_timeout`s with `act_ms` p50 = 2.2 ms, p95 = 2.8 ms, before `fallback_detect`, `insert_plan`, or any hidden skill existed (non-tray instructions returned `_hold()` in 0.01 ms on all 1,200 steps).
2. In `rc_runtime/server.py:22`, `_Handler(BaseHTTPRequestHandler)` leaves `protocol_version = "HTTP/1.0"` (no keep-alive: `Connection: close` on every `/act` call!) and `PolicyHTTPServer(ThreadingHTTPServer)` leaves `TCPServer.request_queue_size = 5` (`socket.listen(5)`), plus a fresh TLS handshake per request when Whistle sets `RC_POLICY_TLS_CERT` (`rc_sdk/transport.py:36-46`, `settimeout(5)`).
3. A 1,200-step held episode fires ~250 brand-new TCP connections/s at a `listen(5)` socket (up to 19,200 connections across 16 hidden repetitions). On Linux, a single dropped SYN under `listen(5)` / `TIME_WAIT` churn hits Linux's `1s, +2s, +4s` SYN retry schedule (next retry at 7.0 s > 5.0 s `connect_timeout`) -> `httpx.ConnectTimeout` at 5,001 ms -> `PolicyFailure("policy_timeout")` with `retries=0`!
4. **Reproduced live on Modal Linux GPU (`gpu-e058d1d.md`):**
   - `stack_24` seed 1, step 587 (policy already in `hold`, 0.02 ms/step, `elapsed_s = 6.8`): `PolicyFailure('policy_timeout', ConnectTimeout 5001.8 ms)`!
   - And a 32,000-call `RuntimeServer` Linux loopback stress test (`probe_linux_transport`) stalled past 300 s under ephemeral-port / `TIME_WAIT` saturation.

### Root Cause B: Multi-Second Single-Call Spikes Inside `58fc8df` and `e058d1d`

No unbounded loop or infinite hang occurred in any of the 228 episodes (`0` watchdog stalls > 5 s), and cumulative `/act` time stayed at `1.6 - 6.8 s` / 90 s. However, **three specific code paths** caused 1.0 - 4.9 s single-call spikes:

1. **`4,621 - 4,881 ms` on Linux GPU in `58fc8df` (`pocket_36` s0 step 256: `4,880.9 ms`; `pocket_30` s0 step 254: `4,759.4 ms`; `tray_16_standing` s1 step 92: `4,620.8 ms`):**
   - Phase `approach->pick` (`policy.py:495`, `WRIST_CLASSICAL_REFINE`). At low hover (`z ~ 0.16`), `fallback_detect.workspace_polygon(cams["wrist"])` projects the 4 distant workspace corners only; corners behind the lens become `NaN`, overflowing `np.round(work).astype(np.int32)` in `cv2.fillConvexPoly` and causing close-up wood grain to segment into dozens of candidate blobs that each run 6-nut-size `NUT_SIZE_BY_REFINED_FIT` silhouette refinement for **4.85 s** (120 ms below a 5 s timeout!).
2. **`984 - 1,243 ms` on Linux (`bore_30` s0 step 132: `1,242.7 ms`; `stand_16` s1 step 164: `1,137.1 ms`; `bolt_and_nut_to_fixture` s0 step 129: `1,125.9 ms`):**
   - Phase `place->place` (`lift->turn-1` in `insert_plan.py` and `hidden_stand.py`). When `lift` finishes, `transfer_target` runs `_Path.upright(...)` (~36-41 full 120-step MuJoCo CPU IK solves) and returns `here` (`dist = 0 < 4 mm`), so `Mover.action`'s `while not self.done:` loop immediately finishes `transfer` and calls `turn_point(..., 0)`, running **a second identical `path.upright(...)`** (`64 - 82` IK solves in one `/act` call!).
3. **`973 - 1,090 ms` on CPU (`160 - 171 ms` on GPU) on generic bolt/nut `look`s:**
   - `_choose` (`policy.py:170-175`) loops `for cam_name in ("wrist", "right", "left"): for pid in pids: self.perc.find_all(...)`, calling `detect_parts` **9 times** (3 sizes x 3 cameras) on the exact same 3 images instead of 3 times (`detect_parts_ms_n=9`).

| Run | Hardware | Episodes | `/act` calls | Transport `policy_timeout` | Episode max `/act` p50 / p90 / max (ms) | Calls >= 300 ms |
|---|---|---:|---:|---:|---|---:|
| `e058d1d` (`#129`) | CPU (`M5 Pro`) | 80 | 55,499 | 0 | 519.7 / 650.8 / 1,090.0 | 111 |
| `e058d1d` (`#129`) | GPU (`NVIDIA A10`) | 32 | 24,203 | **1** (`ConnectTimeout` 5001.8 ms) | 122.6 / 1,062.2 / 1,242.7 | 8 |
| `58fc8df` (`#148`) | CPU (`M5 Pro`) | 80 + 4 ring | 45,722 | 0 | 538.9 / 715.3 / 1,067.0 (`ring_act`: 68.2) | 130 |
| `58fc8df` (`#148`) | GPU (`NVIDIA A10`) | 32 | 16,978 | 0 | 342.0 / 1,141.9 / **4,880.9** | 26 |
| `58fc8df` + `timeout_guard.diff` | CPU (`M5 Pro`) | 10 worst | 4,036 | 0 | **293.5 / 393.8 / 418.0** | 6 (all <= 418 ms) |

## 3. Verified Guard Patch (`timeout_guard.diff` against `58fc8df`)

`experiments/detection_audit/timeout_guard.diff` applies cleanly (`patch -p1`) to `58fc8df` and passes `scripts/selftest.py` (`10/10 ALL PASS`) with identical task scores on the 10 worst episodes:

1. **16-step `action_chunk` in terminal `hold` (`policy.py`):** When `st.phase == "hold"`, `act()` returns `{"type": "action_chunk", "actions": [self._hold()] * 16}` (`docs/api.md:220-221`), cutting `RuntimeServer` `HTTP/1.0` TCP+TLS connections during `hold` by **16x** (from ~1,000 connections down to ~63 per held episode).
2. **`NaN`-safe `workspace_polygon` + `MAX_BLOBS = 12` + per-call `ACT_SOFT_BUDGET_S = 1.2` s deadline (`fallback_detect.py`, `perception.py`, `policy.py`):** Samples workspace edges and drops behind-camera `NaN` points before `cv2.convexHull` / `fillConvexPoly`, caps candidate blobs to the 12 largest, and stops `find_parts` blob classification if `time.monotonic() >= deadline` (`4,881 ms -> < 185 ms`).
3. **Cache `detect_parts` per camera inside `_choose` (`policy.py`):** Cuts generic bolt/nut looks from 9 YOLO passes to 3 (`1,067 ms -> 280 ms` on CPU).
4. **Reuse `transfer_target`'s `upright()` solution in `turn_point(0)` (`insert_plan.py`, `hidden_stand.py`):** Eliminates the duplicate back-to-back 36-solve `upright()` call on `lift->turn-1` (`ik_solve_n: 72 -> 36`, `1,126 ms -> ~550 ms` on Linux / `141 ms` on M5 Pro).
