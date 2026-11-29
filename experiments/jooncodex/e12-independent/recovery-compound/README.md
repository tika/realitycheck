# Recovery on the 12 compound task-4 starts

The baseline was e11c (ee91b38). The candidate added the dfe386a recovery patch with policy-visible id 4 and RC_RECOVERY_TASKS=4. The candidate at a581f54 uses the same recovery code and defaults the task gate to 4. Both arms used the same authored task packs, public resets, A10G/EGL, v2 weights and enforced protective stops. Both patched branches in the independent comparison passed all ten offline policy self-tests.

Both arms finished 11/12. The safe failure on compound_01 seed 21 went from a 1,200-step timeout with peak force 28.8 N to a stop at step 574 with 234.8 N. Both episodes scored 3.82. The change fails the zero-new-stop requirement. Of the 11 baseline successes, nine reproduced exactly in score. The two other successful runs changed by −0.10 and −0.03. No success was lost or added. The faster average time on this panel is driven by ending the failed trial early. See paired.csv for every start.
