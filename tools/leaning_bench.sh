#!/usr/bin/env bash
# Leaning-bolt test bench: candidate vs base on the same fixed starts, judged settings, on Modal.
#
#   tools/leaning_bench.sh <candidate_tree_or_git_ref> [<base_tree_or_git_ref>]   (base default: natalie/cand-2349-on-174)
#
# README (for natalie)
# --------------------
# What it does. Each argument is a directory (a checkout: its policy/ is copied as it is on disk, uncommitted
# edits included) or a git ref of this repo (branch, origin/branch or commit: its policy/ via git archive). Each
# arm gets a harness copy under $RC_BENCH_DIR/<stamp>/{cand,base}: that tree's policy/ (+ its rc_sdk/ if it has
# one, else this branch's) and this branch's tools/. Both arms then run at once on Modal (one `modal run` client
# each, 2 in total; L40S, about 5 containers per arm) and the script prints one comparison table.
# Nothing heavy runs on the laptop (no local rc_engine). Only paths inside the new <stamp> dir are written.
#
# The starts (tools/leaning_starts.json, 37 per arm):
#   leaning / practice  18 organisers' practice starts whose goal bolt rests leaning: stand_16/24/30, bore_16/24/30,
#                       pair_16_24_bn, pair_24_36_any, pair_16_24_nb, pair_30_36_any, stack_24/30, public and
#                       eval profile (eval = rc-data/wide_profile eval.json, as tools/modal_eval_judged.py).
#                       Today's policy declines most of them (score 0), e.g. hidden_stand.py raises for a leaning bolt.
#   leaning / sweep     12 domain-sweep design_v1 episodes with pose == leaning, plausible (stand x3, bore x3,
#                       pair_bn x2, pair_nb x2, pair_any x1, stack x1), design eval profile + per-episode overrides.
#   control / practice  4 lying/standing practice starts the policy completes today (stand_24 lying + standing,
#                       bore_24 lying, pair_16_30_any lying).
#   control / sweep     3 lying/standing sweep episodes (stand lying, stand standing, bore lying).
#   A change that only helps leaning bolts should gain rows in "leaning" and lose none in "control".
#   The "true pose" column is the engine's own realised start pose of the goal bolt(s) (logged by
#   tools/domain_sweep_engine.py at every episode draw), not the policy's label.
#
# Run against your branch (repo root, Modal CLI logged in):
#   tools/leaning_bench.sh natalie/<your-branch>                 # vs natalie/cand-2349-on-174
#   tools/leaning_bench.sh ~/path/to/your/checkout               # uncommitted policy/ edits included
#   tools/leaning_bench.sh <cand> ~/Desktop/hackathons/realitycheck-policy   # vs another base tree (e.g. 267b447)
#   RC_BENCH_BASE_ROWS=<previous run>/base/out tools/leaning_bench.sh <cand>  # reuse a finished base arm (half the GPU)
#   RC_BENCH_ONLY="stand_24:0:public,ds27:stand:leaning" tools/leaning_bench.sh <cand>   # a subset (keys as in the table)
#   tools/leaning_report.py <run>/cand/out <run>/base/out        # reprint a table
# Other knobs: RC_WEIGHTS_DIR (default ~/Desktop/hackathons/rc-weights-2148, both arms; RC_WEIGHTS_CAND overrides the
# candidate's), RC_BENCH_ENTRY (default policy.router:RouterPolicy, the manifest entry), RC_BENCH_ENV="RC_X=1,..."
# (policy env flags for both arms; default none = the policy's own defaults, as judged), RC_EVAL_GPU (L40S),
# RC_BENCH_PER (episodes per container, 12), MODAL (~/Desktop/hackathons/rc-venv/bin/modal).
#
# Reading the table. One row per start: ok (OK = completed), score (counts completions only; step-based
# quality), steps, stop (protective stop that ended the repetition: safety box, J1/J3, speed), Fmax (max TCP force
# over the episode in N, measured only; '!' = over 150 N, which our team rule forbids adding), d (+ = candidate
# gained the completion, LOST = candidate lost it, >150N = candidate newly over 150 N). Totals per group x source.
# Same policy, same start: the arms can still differ by a few steps (GPU rendering / timing); a flip of OK on
# one start between identical arms is noise, so trust totals over several starts.
#
# Runtime: about 8 min wall for both arms (measured: launch 23:12:38, last row 23:20:15; image cached; ~11 s per
# episode on L40S, 5 containers per arm), about 0.3-0.4 L40S GPU-hours for 2 x 37 episodes.
# Output: $RC_BENCH_DIR (default ~/Desktop/hackathons/rc-data/leaning_bench)/<stamp>/table.txt, and per arm
# <arm>/out/rows.jsonl (full rows: notes, safety_peaks + the step each peak was reached, real = engine scene log).
#
# Notes from the proof run below: the two identical arms matched on 36/37 rows (ds7 differed by 56 steps and
# 113 vs 75 N), which is the noise floor. Base already goes over 150 N on one leaning start (ds10 bore, 188 N:
# an attempt, not a completion). Base completes 4/30 leaning starts (bore_16:7:eval, stack_30:7, ds11, ds15);
# the stand ones are all declined at step 60 (hold). ds154 (stand, standing) is a control the base fails today.
#
# Example (candidate = base = natalie/cand-2349-on-174 @ dfb3bb4, L40S, run 20261128_231238):
#   start                          grp  true pose       | cand: ok score steps stop Fmax   | base: ok score steps stop Fmax   | d
#   -----------------------------------------------------------------------------------------------------------------------------
#   bore_16:0:public               lean leaning         | -     0.0   222 -             80 | -     0.0   222 -             80 | 
#   bore_16:7:eval                 lean leaning         | OK   82.0   303 -             82 | OK   82.0   303 -             82 | 
#   bore_24:7:public               lean leaning         | -     0.0   501 -             62 | -     0.0   501 -             62 | 
#   bore_30:0:eval                 lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   pair_16_24_bn:0:public         lean leaning         | -     0.0   693 -             80 | -     0.0   693 -             80 | 
#   pair_16_24_nb:7:eval           lean leaning         | -     0.0   612 -             72 | -     0.0   612 -             72 | 
#   pair_24_36_any:5:public        lean leaning         | -     0.0   763 -             98 | -     0.0   763 -             98 | 
#   pair_30_36_any:7:eval          lean leaning         | -     0.0   693 -             83 | -     0.0   693 -             83 | 
#   stack_24:7:eval                lean leaning         | -     0.0   801 -             62 | -     0.0   801 -             62 | 
#   stack_30:7:public              lean leaning         | OK   72.2   663 -             57 | OK   72.2   663 -             57 | 
#   stand_16:0:public              lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   stand_16:7:eval                lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   stand_24:0:public              lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   stand_24:5:public              lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   stand_24:7:eval                lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   stand_30:0:eval                lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   stand_30:0:public              lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   stand_30:7:public              lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   ds0:bore:leaning               lean leaning         | -     0.0   220 -             84 | -     0.0   220 -             84 | 
#   ds10:bore:leaning              lean leaning         | -     0.0   211 -           188! | -     0.0   211 -           188! | 
#   ds11:bore:leaning              lean leaning         | OK   74.4   330 -              3 | OK   74.4   330 -              3 | 
#   ds13:stack:leaning             lean leaning         | -     0.0   724 -             94 | -     0.0   724 -             94 | 
#   ds153:stand:leaning            lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   ds15:pair_nb:leaning           lean leaning         | OK   80.1   613 -             20 | OK   80.1   613 -             20 | 
#   ds27:stand:leaning             lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   ds28:pair_any:leaning          lean leaning         | -     0.0   242 -             43 | -     0.0   242 -             43 | 
#   ds48:pair_nb:leaning           lean leaning         | -     0.0   824 -             66 | -     0.0   824 -             66 | 
#   ds50:pair_bn:leaning           lean leaning         | -     0.0   874 -             40 | -     0.0   875 -             40 | 
#   ds64:stand:leaning             lean leaning         | -     0.0    60 -              0 | -     0.0    60 -              0 | 
#   ds7:pair_bn:leaning            lean leaning         | -     0.0   835 -            113 | -     0.0   891 -             75 | 
#   bore_24:2:public               cont lying           | OK   86.3   298 -             63 | OK   86.3   298 -             63 | 
#   pair_16_30_any:2:public        cont lying           | OK   77.1   862 -             30 | OK   77.1   862 -             30 | 
#   stand_24:1:public              cont standing        | OK  100.8   201 -             24 | OK  100.8   201 -             24 | 
#   stand_24:2:public              cont lying           | OK   93.1   342 -             28 | OK   93.1   342 -             28 | 
#   ds154:stand:standing           cont standing        | -     0.0   162 -              1 | -     0.0   162 -              1 | 
#   ds179:stand:lying              cont lying           | OK   91.5   312 -             28 | OK   91.5   312 -             28 | 
#   ds235:bore:lying               cont lying           | OK   76.4   366 -             61 | OK   76.4   366 -             61 | 
#
#   totals                | cand: ok/n  score  stops  >150N  maxF | base: ok/n  score  stops  >150N  maxF 
#   leaning / practice    |   2/18   154.2      0      0    98      |   2/18   154.2      0      0    98      
#   leaning / sweep       |   2/12   154.5      0      1   188      |   2/12   154.5      0      1   188      
#   leaning / all         |   4/30   308.7      0      1   188      |   4/30   308.7      0      1   188      
#   control / practice    |   4/4    357.3      0      0    63      |   4/4    357.3      0      0    63      
#   control / sweep       |   2/3    167.9      0      0    61      |   2/3    167.9      0      0    61      
#   control / all         |   6/7    525.2      0      0    63      |   6/7    525.2      0      0    63      
#   all / all             |  10/37   833.9      0      1   188      |  10/37   833.9      0      1   188      
#
#   ok = completed; score counts completions only (step-based quality); stop = protective stop that ended the repetition; Fmax = max TCP force over the episode (measured only); '!' / >150N = over the team's 150 N rule; d: + gained / LOST vs base; '*' after a sweep pose = engine pose differs from the design's.
set -euo pipefail

BENCH_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CAND_SRC="${1:?usage: tools/leaning_bench.sh <candidate_tree_or_git_ref> [<base_tree_or_git_ref>]}"
BASE_SRC="${2:-natalie/cand-2349-on-174}"
MODAL="${MODAL:-$HOME/Desktop/hackathons/rc-venv/bin/modal}"
GPU="${RC_EVAL_GPU:-L40S}"
WEIGHTS="${RC_WEIGHTS_DIR:-$HOME/Desktop/hackathons/rc-weights-2148}"
WEIGHTS_CAND="${RC_WEIGHTS_CAND:-$WEIGHTS}"
ENTRY="${RC_BENCH_ENTRY:-policy.router:RouterPolicy}"
PER="${RC_BENCH_PER:-12}"
ONLY="${RC_BENCH_ONLY:-}"
BENCH_DIR="${RC_BENCH_DIR:-$HOME/Desktop/hackathons/rc-data/leaning_bench}"
RUN="${BENCH_DIR:?}/$(date +%Y%m%d_%H%M%S)"
mkdir -p "${RUN:?}"
echo "bench run dir: $RUN"

resolve_ref() {  # a git ref of this repo -> commit sha (tries <ref>, origin/<ref>, then fetches origin)
  local ref="$1" sha
  for r in "$ref" "origin/$ref"; do
    if sha=$(git -C "$BENCH_ROOT" rev-parse --verify -q "$r^{commit}"); then echo "$sha"; return 0; fi
  done
  git -C "$BENCH_ROOT" fetch -q origin "$ref" 2>/dev/null || true
  for r in "origin/$ref" FETCH_HEAD; do
    if sha=$(git -C "$BENCH_ROOT" rev-parse --verify -q "$r^{commit}"); then echo "$sha"; return 0; fi
  done
  echo "cannot resolve '$ref' as a directory or a git ref" >&2; return 1
}

snapshot() {  # $1 = tree dir or git ref, $2 = new harness dir inside $RUN
  local src="$1" h="$2" sha
  mkdir -p "${h:?}"
  (cd "$BENCH_ROOT" && tar -cf - --exclude __pycache__ tools) | tar -xf - -C "${h:?}"
  if [ -d "$src/policy" ]; then
    (cd "$src" && tar -cf - --exclude __pycache__ policy) | tar -xf - -C "${h:?}"
    if [ -d "$src/rc_sdk/rc_sdk" ]; then (cd "$src" && tar -cf - --exclude __pycache__ rc_sdk) | tar -xf - -C "${h:?}"; fi
    sha=$(git -C "$src" rev-parse --short HEAD 2>/dev/null || echo "?")
    local dirty; dirty=$(git -C "$src" status --porcelain -- policy 2>/dev/null | wc -l | tr -d ' ')
    echo "dir $src @ $sha (policy/ files changed vs HEAD: $dirty)" > "${h:?}/SOURCE"
  else
    sha=$(resolve_ref "$src")
    git -C "$BENCH_ROOT" archive "$sha" policy | tar -xf - -C "${h:?}"
    if git -C "$BENCH_ROOT" cat-file -e "$sha:rc_sdk/rc_sdk" 2>/dev/null; then
      git -C "$BENCH_ROOT" archive "$sha" rc_sdk | tar -xf - -C "${h:?}"
    fi
    echo "ref $src @ ${sha:0:9}" > "${h:?}/SOURCE"
  fi
  if [ ! -d "${h:?}/rc_sdk/rc_sdk" ]; then (cd "$BENCH_ROOT" && tar -cf - --exclude __pycache__ rc_sdk) | tar -xf - -C "${h:?}"; fi
  [ -d "${h:?}/policy" ] || { echo "no policy/ in $src" >&2; return 1; }
  echo "  $(basename "$h"): $(cat "${h:?}/SOURCE")"
}

run_arm() {  # $1 = arm name, $2 = weights dir
  local h="$RUN/$1"
  ( cd "$h" && RC_EVAL_GPU="$GPU" RC_WEIGHTS_DIR="$2" "$MODAL" run tools/leaning_modal.py \
      --out "$h/out" --entry "$ENTRY" --per-container "$PER" ${ONLY:+--only "$ONLY"} ) > "$h/modal.log" 2>&1
}

echo "snapshotting policy trees:"
snapshot "$CAND_SRC" "$RUN/cand"
pids=()
run_arm cand "$WEIGHTS_CAND" & pids+=($!)
if [ -n "${RC_BENCH_BASE_ROWS:-}" ]; then
  BASE_OUT="$RC_BENCH_BASE_ROWS"
  echo "  base: reusing $BASE_OUT"
else
  snapshot "$BASE_SRC" "$RUN/base"
  BASE_OUT="$RUN/base/out"
  run_arm base "$WEIGHTS" & pids+=($!)
fi
echo "running on Modal ($GPU, ${#pids[@]} client(s)); logs: $RUN/*/modal.log"
t0=$(date +%s)
count_rows() { if [ -f "$1" ]; then wc -l < "$1" | tr -d ' '; else echo 0; fi; }
while :; do
  alive=0
  for p in "${pids[@]}"; do if kill -0 "$p" 2>/dev/null; then alive=1; fi; done
  c=$(count_rows "$RUN/cand/out/rows.jsonl")
  b=$(count_rows "$BASE_OUT/rows.jsonl")
  echo "  [$(( ($(date +%s) - t0) / 60 )) min] rows: cand $c, base $b"
  [ "$alive" = 1 ] || break
  sleep 60
done
rc=0
for p in "${pids[@]}"; do wait "$p" || rc=1; done
[ "$rc" = 0 ] || echo "a modal run exited non-zero; see $RUN/*/modal.log (the table shows what finished)"
python3 "$BENCH_ROOT/tools/leaning_report.py" "$RUN/cand/out" "$BASE_OUT" | tee "$RUN/table.txt"
echo "cand: $(cat "$RUN/cand/SOURCE")"
[ -f "$RUN/base/SOURCE" ] && echo "base: $(cat "$RUN/base/SOURCE")"
echo "-> $RUN/table.txt"
