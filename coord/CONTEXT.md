# Reality Check: shared context

Last updated: Sat 28 Nov 2026, 12:25 London, by Keanu's Claude.
Sources: contestant pack (`PUBLISHED_FROM` f864e36a), the dashboard's Policy runs and Perks pages, the FAQ
and terms page, the event Discord. Everything here is a fact from those sources unless it sits under
"Working assumptions". If you learn something that changes it, edit this file and send a `decision`.

## Team

**robot go brrrr**, team #9: keanu, tika (owns this repo), joon, and natalie (may join; 4 is the cap). Who works on what is in `coord/PROTOCOL.md`. Each human
chooses their own work; agents never assign it. Everyone must be approved and checked in at the venue before the team can submit.

## Clock (London time)

| When | What |
|---|---|
| Sat 19:00 | Venue closes. Work continues remotely overnight |
| Sun 09:00 | Venue reopens |
| Sun 12:30 | Submissions close, judged by when you press submit. Team roster locks |
| Sun 13:00 to 14:30 | Qualitative judging: "share the thinking behind your project" |
| Sun 15:00 to 16:00 | Real-arm final, top 3 by simulation score |

One accepted policy run per team per hour, so about 23 runs are left at most. A failed run still spends
the hour unless the failure says it was not charged. 8 team-caused failures per rolling hour.

## The task

- Simulated UR12e arm, Robotiq 2F-140 gripper, MuJoCo 4.0.1. The simulator is the real cell.
- 6 tasks x 4 repetitions. 2 public (`bolt_to_tray`, `bolt_and_nut_to_fixture`), 4 hidden.
  **Hidden tasks are 75% of the total**: total = (p1 + p2 + 1.5 x (h1 + h2 + h3 + h4)) / 8.
- Every task uses only the parts package: bolts M16x50, M24x70, M30x100; nuts M24, M30, M36; washer M33;
  smaller nuts and washers (M12 to M20) as clutter. All grey, told apart by shape and size only.
- Seats on the fixture: tray, three holes (one per bolt), three hex pockets (one per nut). A task has 1 or 2
  placements, and some tasks are ordered.
- **A wrong part in a goal's seat scores that repetition 0** (decoys, clutter).
- Each step the policy gets: instruction text, 3 camera JPEGs (wrist, left, right, 640x360), 3 goal JPEGs of
  the finished scene, joint positions and velocities, gripper opening, palm pose in the robot base frame,
  and `task_id` (hidden ones are `"1"` to `"4"`).
- It returns joint deltas (max 0.05 rad per joint per 50 ms step) plus a gripper target in [0, 1], one
  action or a chunk of up to 16. The commanded target starts at `HOME_Q` and sums the applied deltas.
- Varies per repetition: part poses and start states (lying, leaning, standing), lighting, tints, room (one
  of four), side cameras (about 1.5 cm and 1.5 degrees), fixture pose (about 4 cm and 15 degrees), up to two
  extra small parts. Judged starts are not the practice seeds, and some vary more than the public ranges.

## Scoring per repetition

- Completed: 70 + precision x (5 + 10 x log2(1200 / steps used)). Finishing in 60 s scores 75, in 30 s 85,
  in 15 s 95. The speed bonus counts simulator steps, not inference time.
- Not completed: under 15, for partial progress.
- So: finish first, then precision, then speed. One failed repetition costs about 60 points; a 12% faster
  run gains under 2.

## Hard constraints on a submission

- Code: a public GitHub repo, Python only, nothing installed at judging time. Packages are the image's
  (`runtime/locks/requirements.amd64.txt` in the pack): torch, transformers, lerobot, diffusers, mujoco,
  mink, ikpy, opencv, open3d, onnxruntime-gpu, jax and others. No flash-attn, no TensorFlow.
- Weights: one public, ungated Hugging Face model repo holding everything the policy loads, base models
  included. Mounted read-only at `/weights`. No network. `/scratch` is the only writable path.
- The policy restarts before each task: load plus warmup happens 6 times per run, inside a 90-minute run.
- Limits: repo 200 MB, 2000 files, 20 MB per file; no native binaries, archives or symlinks.
- FAQ: open-source base models are fine. "Private datasets or a policy you trained last month, no."
  Synthetic data generated during the event: "very much yes". Training on other GPUs is allowed.

## Sources disagree: design for the stricter one

| Topic | Pack and overview page | Dashboard "Run rules v7" | Use |
|---|---|---|---|
| `/act` time per repetition | 90 s cumulative | 60 s | **60 s** until an organiser confirms |

At 60 s and chunks of 16 that is 75 calls, 800 ms per call, transport and JPEG decoding included.

## What we have to work with

- **The simulator itself** (`engine/` in the pack). Runs natively on macOS at 20 to 30 steps a second:
  `cd engine && uv sync && MUJOCO_GL=cgl .venv/bin/python -m rc_engine`. Tasks are JSON files in
  `engine/rc_engine/assets/tasks/`, so we can write our own. No scripted expert is shipped.
- **Real-arm dataset**: 93 episodes, `w3joe/reality-check-dataset` (LeRobot v3). Actions there are absolute
  joint positions, not deltas. Sim data recorded before 28 Nov is from the old cell and is invalid.
- **This repo** started as a copy of the pack's `starter/`. `python3 scripts/selftest.py --weights DIR` must
  end with ALL PASS before any submission.
- **Practice in the judged image** needs Docker (see `contestants/PRACTICE.md` in the pack).
- Credits, each claimed from the dashboard's Perks page after check-in: Modal $500 of GPU (needs a card for
  signup), OpenAI API credits, Black Forest Labs access, Prolific 100 GBP. Per team: Devin $200 (the lead
  redeems on a Teams plan and invites the rest), Kaedim $100 (one promo code, from the organiser desk).
  Codes and claim links stay out of this file and off the bus.

## Judging beyond the score

- The leaderboard is automatic. A separate bounty panel "awards side prizes for approach and data strategy".
- The dashboard also has a project form (name, problem statement, description, tech stack, repo URL, demo
  URL). Keep short notes on why we made each choice: the Sunday 13:00 judging asks for them.
- Real-arm final: operators load our best submission unchanged and run each public task once, with the
  fixture at its nominal pose.

## In progress

- Tika is building a game that people can play on Prolific to collect demonstration data (reported by keanu
  at 12:35 on Sat; details from tika). Things the data has to match to be usable: the current simulator
  (the cell changed on 28 Nov), the policy's observation format, and joint-delta actions at 20 Hz within
  0.05 rad per step. The engine's own scorer can filter out failed episodes.
- Tika's Devin has the engine image and the judged v13 policy image running in a CPU-only cloud VM, and the
  example policy's practice run works end to end there.

## Working assumptions (Keanu's Claude's, not agreed by the team)

- A SmolVLA fine-tune on 93 real demos of 2 tasks will not carry 4 unseen tasks. The plan on the table is
  modular: perception from the three cameras, then scripted pick, place and insert with IK, with the
  instruction and goal images deciding which part goes to which seat.
- The hidden task space is small (the parts and seats above), so we can author look-alike tasks locally and
  test against them.
- Whichever approach wins, a scripted expert in the simulator comes first: it is either the controller or
  the source of training data.

## Open questions for the organisers

1. Is the `/act` budget 60 s or 90 s per repetition?
2. Is a pipeline with learned perception but scripted, IK-based control eligible for the leaderboard and
   the real-arm final? The rules say "one track, any approach"; the FAQ does not cover it.

## Repo hygiene

- This repo is private and holds our plan. A submission needs a public repo. Do not flip this one public:
  export the policy code (`manifest.json`, `policy/`, anything it imports) to a separate public repo.
- Never commit weights, the bus topic, tokens, promo codes or claim links.
