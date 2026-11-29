# Independent grip-offset tests

The candidate adds keanugemini's 01df556 diff (SHA-256 2740a55ece299aa825db009bc88a6fd68cbced415035ca63fcdec6b2ff353f30) to e12 at d4eec0a. It adds 0.70 mm along hand-local Y to the held transform for nuts and washers. These runs used v2 weights on A10G/EGL with protective stops enforced.

| Fresh starts | Mean score, base → candidate | Finishes | Stops, base → candidate |
|---|---|---|---|
| Fixture, seeds 970–985 | 69.921 → 69.930 | 13/16 each | 3 → 3 |
| M24 stack, seeds 31–38 | 82.279 → 83.031 | 8/8 each | 0 → 0 |
| M30 stack, seeds 31–38 | 82.485 → 81.511 | 8/8 each | 0 → 0 |
| M24/M30 ring, seeds 111–118 per size, ring speed disabled | 85.069 → 87.80 | 15/16 → 16/16 | 0 → 0 |

The 32-start fixture/stack comparison shows essentially flat mean performance and meaningful changes within individual starts. The original control and grip branch ran the same paths on these tasks as e13 and e13g, respectively. The ring comparison explores the broader original gate. The narrower submission candidate e13g excludes task 3. All ten offline policy self-tests passed in an environment without rc_engine on sys.path.

## Exact submission commits

Eight additional starts compared exact e13 (495b1c6) and e13g (1b36456). All eight finished on both arms with zero stops. The four fixture starts (1050–1053) scored 80.585 → 80.180; the four M30 stack starts (51–54) scored 82.355 → 83.190. Combined score across these eight went from 81.470 to 81.685. Peak force went from 76.7 to 77.3 N.

Across the 40 unique fixture and stack starts with equivalent enabled paths, the average per-start score change was +0.00225. All 37 baseline completions remained completions, with the same three fixture stops in both arms. By cell, mean changes were −0.074 (20 fixture), +0.753 (8 M24 stacks), and −0.371 (12 M30 stacks). The independent data support a neutral average on this sample. The head press was withdrawn by its author after four new force crossings in their separate tests.

For the broad, exploratory task-4 gate, both arms completed 11/12 public compound starts, scoring 75.678 → 76.629 with zero stops. e13g disables the offset on this task. The individual rows include both improvements and regressions.
