# Fresh M24 stack comparison

All 16 paired runs completed on both arms. The candidate raised mean score from 80.09 to 85.20 and mean finish quality from 0.587 to 0.865. Mean steps were 508.6 and 509.0. Peak force went from 62.6 to 47.7 N with zero stops on either arm. Single-run score changes ranged from −2.29 to +11.08. The slowest policy action took 2.994 s on baseline and 2.646 s on candidate. Both exceeded the 2 s target.

The baseline is keanucz/realitycheck-policy at ee91b38599c7c8bbd4f375a76295cee9b518266e. The candidate adds only the M24 diff from tika/realitycheck at 9af750b. Both used the v2 segmentation model, the same 16 previously untested public stack_24 starts (seeds 101 through 116), policy-visible task 1, and HTTP MuJoCo with EGL on Modal A10G and protective stops enforced. This panel measures M24 finish quality on one layout.

Run the comparison from this folder with `python3 ../compare.py jobs.json base.jsonl candidate.jsonl .`. The CSV records every start and the JSONL files include the original episode records.
