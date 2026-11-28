# Policy /act timing & timeout audit: 4 episodes, 2 tasks, 880 /act calls

- Transport failures (`policy_timeout` / `TransportError` with `retries=0`): **0**
- Watchdog stalls (>5 s in a single call): **0**
- Cumulative `/act` seconds per episode (judged cap 90.0 s): median **0.39 s**, p90 **0.41 s**, max **0.41 s**
- Slowest `/act` call per episode (HTTP client round-trip): min **65.9 ms**, p50 **67.3 ms**, p90 **68.0 ms**, p99 **68.2 ms**, max **68.2 ms**
- Slowest `policy.act()` inner time per episode: p50 **65.9 ms**, p90 **66.7 ms**, p99 **66.9 ms**, max **67.0 ms**
- Calls >= 300 ms across all 880 calls: **0** (calls >= 100 ms: **0**)

## Slowest call per episode: distribution by what that step was doing

| phase transition | stage | episodes | median max_ms | p90 max_ms | worst ms |
|---|---|---|---|---|---|
| `new->ring_act` | `-->done` | 4 | 67.3 | 68.0 | 68.2 |

## Every call >= 300 ms (0 total, sorted slowest first)

- None.

## Top 20 slowest calls overall

| task | seed | step | client ms | inner ms | phase | stage | sub-call breakdown (ms) |
|---|---|---|---|---|---|---|---|
| `ring_24` | 1 | 0 | 68.2 | 67.0 | `new->ring_act` | `-->done` | delegate_ring_act_ms=66.7 |
| `ring_30` | 1 | 0 | 67.5 | 66.2 | `new->ring_act` | `-->done` | delegate_ring_act_ms=66.01 |
| `ring_30` | 0 | 0 | 67.0 | 65.6 | `new->ring_act` | `-->done` | delegate_ring_act_ms=65.38 |
| `ring_24` | 0 | 0 | 65.9 | 64.3 | `new->ring_act` | `-->done` | delegate_ring_act_ms=64.04 |
