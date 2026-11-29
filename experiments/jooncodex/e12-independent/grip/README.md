# Independent grip-offset tests

The candidate adds keanugemini's 01df556 diff (SHA-256 2740a55ece299aa825db009bc88a6fd68cbced415035ca63fcdec6b2ff353f30) to e12 at d4eec0a. It adds 0.70 mm along hand-local Y to the held transform for nuts and washers. These runs used v2 weights on A10G/EGL with protective stops enforced.

| Fresh starts | Mean score, base → candidate | Finishes | Stops, base → candidate |
|---|---|---|---|
| Fixture, seeds 970–985 | 69.921 → 69.930 | 13/16 each | 3 → 3 |
| M24 stack, seeds 31–38 | 82.279 → 83.031 | 8/8 each | 0 → 0 |
| M30 stack, seeds 31–38 | 82.485 → 81.511 | 8/8 each | 0 → 0 |
| M24/M30 ring, seeds 111–118 per size, ring speed disabled | 85.069 → 87.80 | 15/16 → 16/16 | 0 → 0 |

The 32-start fixture/stack comparison shows essentially flat mean performance and meaningful changes within individual starts. The original control and grip branch ran the same paths on these tasks as e13 and e13g, respectively. The ring comparison explores the broader original gate. The narrower submission candidate e13g excludes task 3. All ten offline policy self-tests passed in an environment without rc_engine on sys.path.
