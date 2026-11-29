#!/usr/bin/env bash
# Judge proxy: one command, any tree.   tools/judge_proxy_run.sh <git_ref_or_checkout_dir> [label]
#
#   tools/judge_proxy_run.sh 267b447 174          # a commit (this repo's objects, else fetched), a branch, or a dir
#   RC_JP_ONLY=stack,ring tools/judge_proxy_run.sh fa7a341 187      # a subset of the six proxy tasks
#   tools/judge_proxy_report.py <run>/out [--judged 174]           # reprint a finished run
#   R=tools/judge_proxy/results; tools/judge_proxy_report.py --design judge --compare 148=$R/148.jsonl \
#       159=$R/159.jsonl 174=$R/174.jsonl 187=$R/187.jsonl new=<run>/out [--per-episode]   # vs the judged trees
#   tools/judge_proxy_calibrate.py 148=$R/148.jsonl 159=$R/159.jsonl 174=$R/174.jsonl 187=$R/187.jsonl   # designs
#   RC_WEIGHTS_DIR=~/Desktop/hackathons/rc-weights-bolt tools/judge_proxy_run.sh 3a7df4c 0157   # other weights
#   RC_EVAL_GPU= tools/judge_proxy_run.sh <ref> <label>             # CPU containers (~10x slower; same scores)
#
# The report prints two numbers per task: the core design (every core-pool episode) and the judge-calibrated
# design (tools/judge_proxy_report.py DESIGNS: stack = the phrasings the judged routers send to stack, on the
# pads; ring = core, mostly off-pad; stand = all; pair = pads, nut poses weighted 7:3). Committed results of the
# judged trees (#148 58fc8df, #159 7f926c0, #174 267b447, #187 fa7a341) and cand-0157 3a7df4c are in
# tools/judge_proxy/results/ (101 episodes each; SOURCES.json names the runs). The judge samples 4 starts per
# task: --compare prints that sampling's spread (total SD ~6.5; a change between two trees ~4.5).
#
# Snapshots the tree's policy/ (+ rc_sdk/, else this branch's) next to this branch's tools/ in
# $RC_JP_DIR/<label>_<stamp>/harness, runs tools/judge_proxy_modal.py on Modal (one client; L40S; 4 episodes of one
# proxy task per container; at most RC_JP_MAX_CONTAINERS=8 containers at once), then tools/judge_proxy_report.py
# prints per-task means, the judged-weighted total (tray + fixture + 1.5 x (stack + stand + ring + pair)) / 8 and
# per-episode route / slowest /act call / /act call count / peak TCP force; if the label is a judged submission
# (148, 159, 174, 187) it also prints the judged row next to it.
# Knobs: RC_WEIGHTS_DIR (~/Desktop/hackathons/rc-weights-2148), RC_EVAL_GPU (L40S), RC_JP_PER (4), RC_JP_ENTRY
# (policy.router:RouterPolicy), RC_JP_ONLY, RC_JP_MAX_CONTAINERS (8; halve it per client when running two),
# RC_JP_DIR (~/Desktop/hackathons/rc-data/judge_proxy), RC_BENCH_ENV, MODAL, PY.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="${1:?usage: tools/judge_proxy_run.sh <git_ref_or_checkout_dir> [label]}"
LABEL="${2:-$(basename "$SRC")}"
MODAL="${MODAL:-$HOME/Desktop/hackathons/rc-venv/bin/modal}"
PY="${PY:-$HOME/Desktop/hackathons/rc-venv/bin/python}"
GPU="${RC_EVAL_GPU-L40S}"   # RC_EVAL_GPU= (empty) runs on CPU (OSMesa), e.g. while the GPU quota is full
WEIGHTS="${RC_WEIGHTS_DIR:-$HOME/Desktop/hackathons/rc-weights-2148}"
ENTRY="${RC_JP_ENTRY:-policy.router:RouterPolicy}"
PER="${RC_JP_PER:-4}"
ONLY="${RC_JP_ONLY:-}"
KEYS="${RC_JP_KEYS:-}"   # episode keys (comma-separated), e.g. to add a new pool to a finished run
# RC_JP_REVERSE=1: containers in reverse order; RC_JP_SKIP=<rows.jsonl,...>: leave out keys already played there
JP_DIR="${RC_JP_DIR:-$HOME/Desktop/hackathons/rc-data/judge_proxy}"
RUN="${JP_DIR:?}/${LABEL}_$(date +%Y%m%d_%H%M%S)"
H="${RUN:?}/harness"
mkdir -p "${H:?}"
echo "judge proxy run dir: $RUN"

(cd "$ROOT" && tar -cf - --exclude __pycache__ tools) | tar -xf - -C "${H:?}"
if [ -d "$SRC/policy" ]; then
  (cd "$SRC" && tar -cf - --exclude __pycache__ policy) | tar -xf - -C "${H:?}"
  if [ -d "$SRC/rc_sdk/rc_sdk" ]; then (cd "$SRC" && tar -cf - --exclude __pycache__ rc_sdk) | tar -xf - -C "${H:?}"; fi
  if [ -d "$SRC/experiments/posefit" ]; then (cd "$SRC" && tar -cf - --exclude __pycache__ experiments/posefit) | tar -xf - -C "${H:?}"; fi
  echo "dir $SRC @ $(git -C "$SRC" rev-parse --short HEAD 2>/dev/null || echo '?')" > "${H:?}/SOURCE"
else
  SHA=""
  for r in "$SRC" "origin/$SRC"; do
    if SHA=$(git -C "$ROOT" rev-parse --verify -q "$r^{commit}"); then break; fi
    SHA=""
  done
  if [ -z "$SHA" ]; then
    git -C "$ROOT" fetch -q origin "$SRC" || true
    SHA=$(git -C "$ROOT" rev-parse --verify -q "FETCH_HEAD^{commit}" || true)
  fi
  [ -n "$SHA" ] || { echo "cannot resolve '$SRC' as a directory or a git ref" >&2; exit 1; }
  git -C "$ROOT" archive "$SHA" policy | tar -xf - -C "${H:?}"
  if git -C "$ROOT" cat-file -e "$SHA:rc_sdk/rc_sdk" 2>/dev/null; then git -C "$ROOT" archive "$SHA" rc_sdk | tar -xf - -C "${H:?}"; fi
  if git -C "$ROOT" cat-file -e "$SHA:experiments/posefit" 2>/dev/null; then git -C "$ROOT" archive "$SHA" experiments/posefit | tar -xf - -C "${H:?}"; fi   # PoseFit v1 imports it
  echo "ref $SRC @ ${SHA:0:9}" > "${H:?}/SOURCE"
fi
if [ ! -d "${H:?}/rc_sdk/rc_sdk" ]; then (cd "$ROOT" && tar -cf - --exclude __pycache__ rc_sdk) | tar -xf - -C "${H:?}"; fi
echo "tree: $(cat "${H:?}/SOURCE")"
cp "${H:?}/SOURCE" "${RUN:?}/SOURCE"

set +e
( cd "${H:?}" && RC_EVAL_GPU="$GPU" RC_WEIGHTS_DIR="$WEIGHTS" "$MODAL" run tools/judge_proxy_modal.py \
    --out "$RUN/out" --entry "$ENTRY" --per-container "$PER" ${ONLY:+--only "$ONLY"} ${KEYS:+--keys "$KEYS"} ${RC_JP_REVERSE:+--reverse} ${RC_JP_SKIP:+--skip "$RC_JP_SKIP"} ) > "$RUN/modal.log" 2>&1
rc=$?
set -e
[ "$rc" = 0 ] || echo "modal run exited $rc; see $RUN/modal.log (the report shows what finished)"
"$PY" "$ROOT/tools/judge_proxy_report.py" "$RUN/out" --judged "${LABEL%%-*}" | tee "$RUN/report.txt"
