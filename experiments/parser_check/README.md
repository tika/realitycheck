# Instruction wording check

`cases.json`: 271 instructions with the goals they should produce (79 verbatim from the pack and the
generated practice tasks, 192 paraphrases an organiser might write), written by Gemini 4 Neon. Families:
tray, tray_standing, bore, pocket, pair, stack, ring, decoy, negative. Expected values use the parser's
tuple shape with a few extensions explained in each case's `note`; 7 cases are marked ambiguous.

`check_parser.py PATH_TO_instructions.py cases.json` runs a parser against them and prints totals per
family, then every failing case as `id | instruction | expected | got`. Standard library only.

`baseline_report.txt`: natalie/policy-v1 at 956857e: 127 exact, 72 EMPTY goal lists (all paraphrases: the
robot would not move), 38 wrong part. All 79 pack wordings parse; 4 differ only in how the seat is written.

The expected values were not checked by a human: treat a mismatch as a prompt to look, an empty goal
list as a real failure.
