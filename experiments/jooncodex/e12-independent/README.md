# Independent PoseFit validation

Each study includes the starting conditions, both episode logs, a full join by task, seed and reset profile, and a per-family summary. The comparison script raises an error if a requested start is missing, repeated or failed at the infrastructure level. A robot failure with an engine score remains in the results.

- [e12 vs e11c on 32 starts](e12-32/README.md)
- [Grip offset across fixture, stack, ring and compound starts](grip/README.md)
- [M24 alignment on 16 fresh starts](m24/README.md)
- [Recovery on all 96 starts](recovery-96/README.md)
- [Task-3 ring speed on 16 fresh starts](ring-speed/README.md)
- [Survey latency on identical repeated starts](latency/README.md)

To reproduce an arm, set POSEFIT_ENGINE to the pack engine directory, POSEFIT_POLICY to the pinned checkout, POSEFIT_WEIGHTS to the v2 weights directory, and POSEFIT_PRACTICE to the public task pack containing the cells in jobs.json. For r2 coverage, set POSEFIT_R2_PACK to the authored coverage tasks and their profiles/eval.json. Set the recovery candidate checkout to e11c plus the recovery diff. The runner explicitly sets its recovery gate to task 4, as used in the test. Original experiment runs kept each policy arm in its own Modal application.

Run `modal run http_runner.py --jobs-file m24/jobs.json --output base-run.jsonl`, and repeat with the candidate checkout and a fresh output path. Run `python3 compare.py m24/jobs.json base-run.jsonl candidate-run.jsonl results` to produce the matched rows. The independent runner uses strict engine stops and A10G. Maximum action time measures the policy call itself and excludes the HTTP simulator step. These are local-simulation estimates on the indicated public starts.
