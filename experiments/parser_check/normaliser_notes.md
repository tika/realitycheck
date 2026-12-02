# Five Most Important Parser Changes Needed in `ref/instructions.py`

A pre-parser normaliser (`out/instruction_words.py`) fixes vocabulary synonyms, metric size spellings, polite wrappers, passive voice, fronted seats, anaphoric subsets, shared seats, reversed temporal order, and common prohibitions. The remaining unfixed failures require changes inside `ref/instructions.py` itself.

## 1. Support relative seat sizes (`seat_size`), base-bolt relative sizes (`on_size`), and stop size-window bleed
- **Where:** `SEAT_SIZE_RE` (line 21) and `parse_goals()` lines 48-49, 57-60, 65-70.
- **Unfixed cases (9):** `stack_pack_04` (pack case), `bore_para_10`, `bore_para_21`, `pocket_para_09`, `pocket_para_19`, `stack_para_12`, `stack_para_15`, `ring_para_11`, `ring_para_12`.
- **Why a normaliser cannot fix it:**
  - `SEAT_SIZE_RE` (`r"\bm(\d{2})\s+(?:hex\s+)?(?:bore|hole|pocket)\b"`) only matches explicit metric tokens (`m24`, `m30`), never relative adjectives (`largest hole`, `smallest bore`, `smallest pocket`, `largest hex pocket`, `middle bore`). There is no `seat_size` key in the emitted dict.
  - Line 48 slices `window = masked[prev:pos + 12]`, starting at the *previous part*. In `stack_pack_04` (`"Lay the washer over the largest hole, then insert the bolt through it."`), `"largest"` inside the washer's seat leaks forward into the bolt's `size="large"`. Bounding `window` to start after the previous seat (or within ~24 chars before `pos`, stopping at `,`/`.`/`then`) prevents bleed.
  - Lines 59-60 extract `on_mm` for a standing bolt (`M24`/`M30`), but never extract relative size (`SMALL_RE`/`LARGE_RE`) onto `on_size` for `"larger standing bolt"` / `"shorter standing bolt"`.

## 2. Add a `middle` / `medium` size category
- **Where:** `SMALL_RE` and `LARGE_RE` (lines 15-16) and `parse_goals()` line 49.
- **Unfixed cases (7):** `tray_standing_para_17`, `bore_para_20`, `pocket_para_12`, `pair_para_22`, `stack_para_15`, `decoy_para_07`, `decoy_para_08`.
- **Why a normaliser cannot fix it:** `parse_goals()` can only output `"small"`, `"large"`, or `None` for relative size. No rewrite can turn `"middle"` or `"medium"` into a token the parser maps to `"middle"`. Add `MIDDLE_RE = re.compile(r"\b(middle|medium|mid-sized)\b")` and check it alongside `SMALL_RE`/`LARGE_RE` for both part size and seat size.

## 3. Do not emit a 3rd goal for a consumed stack base followed by a seat (`"through the washer into the hole"`)
- **Where:** `parse_goals()` lines 53-60 and 78-80 (`bases = {g["on"] ...}; goals = [g for g in goals if g["seat"] or g["on"] or g["shape"] not in bases]`).
- **Unfixed cases (3):** `stack_pack_03` (pack case), `stack_para_05`, `stack_para_14`.
- **Why a normaliser cannot fix it:** In `"insert the bolt through the washer into the hole"`, `"washer"` is consumed as the base (`on="washer"`) of the bolt, but `"hole"` follows it so the second `"washer"` receives `seat="hole"`. Line 80 only drops base mentions with `seat is None`, so it emits a spurious 3rd goal `["washer", null, null, "hole"]`. Because `stack_pack_03` is a pack case that must stay unchanged byte for byte, the parser itself should record the index/position of any part token consumed by `pm` in lines 56-60 and skip emitting an independent goal for that consumed token (while letting the bolt keep `seat="hole"`).

## 4. Support `further` / `farther` spatial selectors and tighten `near` scoping
- **Where:** `NEAR_RE` (line 14), masking loop (lines 34-37), and `near` assignment (line 50: `prev <= s < nxt + 40 and s > pos - 40`).
- **Unfixed cases (3):** `decoy_para_13`, `decoy_para_14`, `ring_para_20`.
- **Why a normaliser cannot fix it:**
  - `NEAR_RE` only matches `nearer|nearest|closer|closest`, not `further|farther|furthest|farthest from the (tray|robot)`. Worse, because `"further from the tray"` is not masked out on lines 34-37, `SEAT_RE` matches `"tray"` inside that spatial modifier and misassigns `seat="tray"` instead of `"hole"` (`decoy_para_13`).
  - Line 50 allows `s < nxt + 40`, extending 40 characters past the *next* part. In `ring_para_20` (`"Fit the washer over the standing bolt nearest the tray."`), `"nearest the tray"` modifies the base bolt yet bleeds onto the washer as `near="tray"`. Clamping the upper bound to `s < nxt` (and not assigning base-bolt spatial modifiers to the stacked washer) fixes this.

## 5. Add native negation/exception handling and preserve `size_mm` when merging back-references
- **Where:** `parse_goals()` (no negation check anywhere; merge on lines 86-88).
- **Unfixed / fragile cases:** Unseen negation/exception wording beyond the normaliser's clause filter (e.g. `"move every bolt except the M16"`, `"skip the nut"`, `"leave the M16 bolt on the table and move the other bolt to the tray"`), plus any repeated-noun mention like `pocket_para_10` (`"M30 nut ... nut pocket"`).
- **Why it belongs in the parser:**
  - `ref/instructions.py` currently has zero negation handling, so `out/instruction_words.py` removes prohibitive clauses as a pre-parser safeguard. Real clause-level negation and exclusion (`exclude_parts` / `"other bolt"`) belongs in `parse_goals()` so the policy knows *which* part to avoid (needed for `"the other bolt"` in `negative_para_22`).
  - On line 87, merging an unseated first mention into a seated second mention copies `"size"` and `"near"` but omits `"size_mm"`:
    ```python
    merged[-1] = {**g, "size": g["size"] or merged[-1]["size"],
                  "size_mm": g["size_mm"] or merged[-1]["size_mm"],
                  "near": g["near"] or merged[-1]["near"]}
    ```
    That 1-line fix prevents silent loss of metric sizes whenever a part word appears twice for one goal.

---

## Harness Note (`out/check_parser.py`, not a bug in `ref/instructions.py`)
`ref/instructions.py` **already extracts `on_mm`** on lines 60 and 70 (`"on": "bolt", "on_mm": 24` or `30`). However, `out/check_parser.py` lines 58 and 63 compute `seat_qual = _fmt_mm(item.get("seat_mm")) or seat_size` and never check `item.get("on_mm")` when `on == "bolt"`. As a result, 16 cases (`ring_pack_01`, `ring_pack_02`, 13 `ring_para_*` cases, and `negative_para_21`) are scored as `on_bolt` instead of `on_bolt_m24`/`on_bolt_m30` even though `ref/instructions.py` returns the exact `on_mm` value. Checking `item.get("on_mm")` for `on == "bolt"` in `check_parser.py` immediately raises projected exact matches from 231/271 to 247/271.
