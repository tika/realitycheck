# Resume Joon’s synthetic-data run on Devin Cloud

Use branch `jooncodex/synthetic-data` in `tika/realitycheck` (PR #20). Work in Joon’s lane: task generation, start-state labels, measuring the existing teachers, and CPU fan-out. Keanu owns perception, Tika owns the expert controllers, and Natalie owns submission. Continue directly on the Devin Linux CPU VM. Joon paused the Mac workers and the Modal smoke test before moving here.

## Checkpoint

The private branch includes 151 complete episode records and all 122 associated pilot JPEGs. The captured results are from macOS and pack `60b22acaa2deda6b93b18d8af04e178f62a7c561`. Keep that pack and the generator unchanged when resuming. Mark the resumed results as mixed-platform. Use a fresh output root for a Linux-only benchmark.

| Run | Finished | Remaining | Measured outcome so far |
| --- | ---: | ---: | --- |
| Training-distribution frame pilot | 37 / 50 | 13 | 22 attempted, all stopped at the flange speed limit. 15 starts have no teacher. |
| Public-range expert ceiling | 66 / 140 | 74 | 39 attempted, all stopped at the flange speed limit. 27 starts have no teacher. |
| Wide-range expert ceiling | 48 / 140 | 92 | 28 attempted, all stopped at the flange speed limit. 20 starts have no teacher. |

Unattempted cases have null scores. They cover standing a bolt on its head in the tray, putting a washer around a standing bolt, and putting a washer over a bore before inserting a bolt. The actual scorer failures are retained. All 56 task JSON definitions passed the pack parser. A separate example tar in `evidence/` contains three held-out starts with six camera images and projected labels. No production dataset has been generated yet.

## Restore on a fresh Linux VM

Use the repo’s bus identity for Joon’s Devin if provisioned. Read `AGENTS.md`, check the inbox and current claims, then claim the continuation. Keep credentials in Devin secrets. Only send status and results to the team.

```bash
set -euo pipefail
git fetch origin refs/heads/jooncodex/synthetic-data:refs/remotes/origin/jooncodex/synthetic-data refs/heads/keanu/perception:refs/remotes/origin/keanu/perception
git switch jooncodex/synthetic-data
cd "$(git rev-parse --show-toplevel)"
src="$PWD/experiments/synthetic_data"
run="$HOME/realitycheck-synthetic-run"
out="$run/data"
mkdir -p "$run/pack" "$out"

# On Debian/Ubuntu, install missing software GL libraries if needed.
sudo apt-get update
sudo apt-get install -y curl unzip libegl1 libgl1 libglx-mesa0 libgl1-mesa-dri libosmesa6
curl -fL --retry 3 https://w3joe.github.io/reality-check/reality-check-contestant-pack.zip -o "$run/pack.zip"
unzip -oq "$run/pack.zip" -d "$run/pack"
pack="$(dirname "$(find "$run/pack" -name PUBLISHED_FROM -print -quit)")"
test "$(cat "$pack/PUBLISHED_FROM")" = 60b22acaa2deda6b93b18d8af04e178f62a7c561
test -f "$pack/contestants/SAFETY.md"
export RC_ENGINE_DIR="$pack/engine" RC_SAFETY_STOP=enforce MUJOCO_GL=osmesa PYOPENGL_PLATFORM=osmesa
export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=2
uv sync --project "$RC_ENGINE_DIR" --frozen --no-dev
py="$RC_ENGINE_DIR/.venv/bin/python"
export RC_KEYPOINT_SOURCE="$run/keanu_gen.py"
git show 162353d45f1dd5cfe8c53d2a08732cae9c7ff603:experiments/perception/gen.py > "$RC_KEYPOINT_SOURCE"

(cd "$src/evidence" && sha256sum -c SHA256SUMS)
tar -xzf "$src/evidence/partial-checkpoint.tar.gz" -C "$out"
"$py" "$src/matrix.py" "$out/tasks"
```

If the dashboard has republished the ZIP again, use a separate output directory for that version. The Mac’s exact pack is retained at `~/.local/share/realitycheck/pack-60b22acaa2de` on Joon’s machine.

## Finish and verify

Run these in the same shell. Start with two workers and adjust based on the VM’s CPU and memory. Calling the full desired ranges lets the generator verify and skip each completed episode. There is no need to reconstruct offsets.

```bash
"$py" "$src/generate.py" --mode frames --split train --count 50 --workers 2 --out "$out"
"$py" "$src/report.py" "$out/frames/train" --expected 50 --out "$out/reports/pilot"
for split in heldout-public heldout-wide; do
    "$py" "$src/generate.py" --mode ceiling --split "$split" --count 140 --workers 2 --out "$out"
    "$py" "$src/report.py" "$out/ceiling/$split" --expected 140 --out "$out/reports/$split"
done
"$py" "$src/start_shards.py" --split train --count 50 --out "$run/shard-pilot"
"$py" "$src/audit_shards.py" "$run"/shard-pilot/*.tar
```

Report the observed runtime and bytes per episode, successes over attempted runs, raw engine scores, and protective stops for each family. Tell Tika about the failing teacher and keep the engine’s safety configuration intact. Start-state labels can be generated independently of the teacher.

For the larger training run, generate 25,000 **distinct** starts in shards (50,000 side-camera images). For example, pass ranges of 128 indices to `start_shards.py` with the final shard shortened. Keep training and the two held-out splits in distinct directories. Save finished shards on durable storage, audit their seed coverage and images, and hand off the storage location. The optional Modal wrapper and sample commands are in `README.md`. The Modal image build began before the pause; its remote rendering and volume write still need verification if that route is used. No judged submission or other lane’s code is part of this handoff.
