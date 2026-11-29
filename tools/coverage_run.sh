#!/usr/bin/env bash
# Coverage matrix: one command, any candidate. See the docstring of tools/coverage_gen.py.
#
#   tools/coverage_run.sh <candidate_tree_or_git_ref>     e.g. natalie/cand-0054n, origin/<branch>, a sha, ~/checkout
#
# Regenerates + validates the cells (tools/coverage_gen.py, engine loader, local), snapshots the candidate's policy/
# (+ rc_sdk/, else this branch's) next to this branch's tools/ in $RC_COV_DIR/<stamp>/harness, runs
# tools/coverage_modal.py on Modal (one client; at most RC_COV_MAX_CONTAINERS=8 containers at once), then
# tools/coverage_report.py writes table.md, table.csv and summary.md into $RC_COV_DIR/<stamp>/out.
# Knobs: RC_WEIGHTS_DIR, RC_EVAL_GPU (L40S; "" = CPU containers, same scores, slower), RC_COV_MAX_TASKS (9 cells per container), RC_COV_PER (episodes per container, 24), RC_COV_ENTRY
# (policy.router:RouterPolicy), RC_COV_ONLY (cell ids, comma-separated), RC_COV_PROFILES (eval,public),
# RC_COV_KEYS (exact starts cell:seed:profile, comma-separated), RC_COV_SEED_OFFSET (0; e.g. 200 for 2 more starts per cell), RC_COV_MIN_WEIGHT (0; 1.5 = likely-hidden families only),
# RC_COV_DIR (~/Desktop/hackathons/rc-data/coverage), RC_BENCH_ENV ("RC_X=1,..." policy env flags; default none),
# MODAL (~/Desktop/hackathons/rc-venv/bin/modal), PY (~/Desktop/hackathons/rc-venv/bin/python).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="${1:?usage: tools/coverage_run.sh <candidate_tree_or_git_ref>}"
MODAL="${MODAL:-$HOME/Desktop/hackathons/rc-venv/bin/modal}"
PY="${PY:-$HOME/Desktop/hackathons/rc-venv/bin/python}"
GPU="${RC_EVAL_GPU-L40S}"   # RC_EVAL_GPU="" (set, empty): CPU containers
WEIGHTS="${RC_WEIGHTS_DIR:-$HOME/Desktop/hackathons/rc-weights-2148}"
ENTRY="${RC_COV_ENTRY:-policy.router:RouterPolicy}"
PER="${RC_COV_PER:-24}"
ONLY="${RC_COV_ONLY:-}"
PROFILES="${RC_COV_PROFILES:-eval,public}"
SEED_OFFSET="${RC_COV_SEED_OFFSET:-0}"
MIN_WEIGHT="${RC_COV_MIN_WEIGHT:-0}"
KEYS="${RC_COV_KEYS:-}"
COV_DIR="${RC_COV_DIR:-$HOME/Desktop/hackathons/rc-data/coverage}"
RUN="${COV_DIR:?}/$(date +%Y%m%d_%H%M%S)"
H="${RUN:?}/harness"
mkdir -p "${H:?}"
echo "coverage run dir: $RUN"

"$PY" "$ROOT/tools/coverage_gen.py"
(cd "$ROOT" && tar -cf - --exclude __pycache__ tools) | tar -xf - -C "${H:?}"
if [ -d "$SRC/policy" ]; then
  (cd "$SRC" && tar -cf - --exclude __pycache__ policy) | tar -xf - -C "${H:?}"
  if [ -d "$SRC/rc_sdk/rc_sdk" ]; then (cd "$SRC" && tar -cf - --exclude __pycache__ rc_sdk) | tar -xf - -C "${H:?}"; fi
  echo "dir $SRC @ $(git -C "$SRC" rev-parse --short HEAD 2>/dev/null || echo '?')" > "${H:?}/SOURCE"
else
  # A branch name means its pushed tip (fetched now: candidates move); a sha or an unpushed local ref is used as is.
  SHA=""
  if git -C "$ROOT" fetch -q origin "$SRC" 2>/dev/null; then
    SHA=$(git -C "$ROOT" rev-parse --verify -q "FETCH_HEAD^{commit}" || true)
  fi
  if [ -z "$SHA" ]; then
    for r in "$SRC" "origin/$SRC"; do
      if SHA=$(git -C "$ROOT" rev-parse --verify -q "$r^{commit}"); then break; fi
      SHA=""
    done
  fi
  [ -n "$SHA" ] || { echo "cannot resolve '$SRC' as a directory or a git ref" >&2; exit 1; }
  git -C "$ROOT" archive "$SHA" policy | tar -xf - -C "${H:?}"
  if git -C "$ROOT" cat-file -e "$SHA:rc_sdk/rc_sdk" 2>/dev/null; then git -C "$ROOT" archive "$SHA" rc_sdk | tar -xf - -C "${H:?}"; fi
  echo "ref $SRC @ ${SHA:0:9}" > "${H:?}/SOURCE"
fi
if [ ! -d "${H:?}/rc_sdk/rc_sdk" ]; then (cd "$ROOT" && tar -cf - --exclude __pycache__ rc_sdk) | tar -xf - -C "${H:?}"; fi
echo "candidate: $(cat "${H:?}/SOURCE")"
cp "${H:?}/SOURCE" "${RUN:?}/SOURCE"

set +e
( cd "${H:?}" && RC_EVAL_GPU="$GPU" RC_WEIGHTS_DIR="$WEIGHTS" "$MODAL" run tools/coverage_modal.py \
    --out "$RUN/out" --entry "$ENTRY" --per-container "$PER" --profiles "$PROFILES" --seed-offset "$SEED_OFFSET" --min-weight "$MIN_WEIGHT" \
    ${ONLY:+--only "$ONLY"} ${KEYS:+--keys "$KEYS"} ) \
    > "$RUN/modal.log" 2>&1
rc=$?
set -e
[ "$rc" = 0 ] || echo "modal run exited $rc; see $RUN/modal.log (the table shows what finished)"
"$PY" "$ROOT/tools/coverage_report.py" "$RUN/out" --cells "$ROOT/tools/coverage/cells.json" --source "$(cat "$RUN/SOURCE")"
echo "-> $RUN/out/table.md, $RUN/out/summary.md"
