# Step 23 accounts for the action-time overrun

On e12 d4eec0a, the slowest policy call in all nine original trials was the step-23 transition from survey to execution. It took 2.385–2.566 s. Three consecutive identical resets per task reused one loaded policy. The second and third trials still took 2.385–2.503 s.

A second set of nine replays timed function boundaries on that step. Median time was 2.433 s for the policy call. The median for part discovery and fitting was 1.923 s, of which 1.909 s was inside fit_part. Fixture fitting took 0.437 s and segmentation prediction across the input views took 0.054 s. The fit_part measurement is nested inside discovery and must not be added again. These results point to geometric part fitting as the first target to reduce the worst call. Distribution across a second policy call would also need to be tested for unchanged motion and finish quality.

Both experiments used fixture seed 971 and public stack_24 and stack_30 seed 36, with task 1 visible on stack, A10G/EGL and enforced protective stops. Each cell supplied three repetitions. These are timings for three distinct starts. Exact timing can change with hardware and container load. Each row records the four slowest calls. The instrumented rows additionally include the stage function measurements.
