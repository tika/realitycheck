# Joon’s evaluation dashboard

Training shows the recorded tray search by curriculum stage, with 24 held-out starts scored by both controllers. The Loss toggle shows a separate local Qwen/SAM target-selector fit, all 41 recorded epochs, and its matched rollout evaluation. The two experiments have different metrics and datasets.

Modal runs lists observed `joon-` apps in the `likethemonth` profile. The collector imports structured JSON episodes for evaluation apps, deduplicates each task and seed per app, and preserves older runs in its local snapshot. The two H100 transfer evaluations use [the π0.7 experiment receipts](https://github.com/tika/realitycheck/pull/19). The CPU weight search uses its saved generation history and test results. Practice projections use named hidden-task stand-ins. The Submissions tab reproduces the three organizer scorecards checked at 17:25 UTC on 28 November 2026.

The Fixture page plays two-camera simulator replays for held-out seeds 900–909. Each video renders the saved joint and object positions at five frames per simulated second. The video ends on the scored final pose.

## Run locally

Use Python 3.11+ and the Modal CLI authenticated to the experiment workspace. From this directory:

```sh
python3 collect.py
python3 serve_local.py
```

Open http://127.0.0.1:8876. To use fixture playback on another machine, download the videos once with `modal volume get joon-eval-dashboard-replays / ~/.local/share/realitycheck/modal-dashboard/fixture-replays --profile likethemonth`. The snapshot lives in `~/.local/share/realitycheck/modal-dashboard`.

## Hosted copy

The Modal app mounts the `joon-eval-dashboard-data` volume. Its `joon-eval-dashboard-login` secret holds `RC_DASH_PASSWORD` for the username `team`. A local snapshot remains readable while this Mac is offline.

```sh
python3 collect.py --push
modal deploy web.py --profile likethemonth
```

On macOS, `python3 install_local.py` installs the loopback server and a three-minute snapshot publisher as user LaunchAgents. The page checks for new snapshots every minute. The official scorecards and completed training curves are saved snapshots.
