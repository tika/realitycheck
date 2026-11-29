#!/bin/zsh
# run.sh <name> <policy-tree> <weights-dir> [entry] [seeds]: Tika's 24-task suite on one tree, results in runs/tsuite-<name>/.
# entry defaults to the tree's manifest.json entry_point; seeds default to his 100:104 (his newest ledger used 100:108).
set -e
HERE=${0:A:h}; ROOT=${HERE:h:h}
NAME=$1; TREE=${2:A}; WEIGHTS=${3:A}; ENTRY=${4:-}; SEEDS=${5:-100:104}
[ -z "$ENTRY" ] && ENTRY=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['entry_point'])" "$TREE/manifest.json")
[ -d "$HERE/tasks" ] || { echo "build the task packs first (see README.md)"; exit 1; }
TASKS=$(python3 -c "import json,sys;print(','.join(v['task'] for v in json.load(open(sys.argv[1])).values()))" "$HERE/labels.json")
RC_ENGINE_SRC=$ROOT/pack-new/reality-check-practice/engine RC_WEIGHTS_SRC=$WEIGHTS RC_POLICY_SRC=$TREE \
RC_TASKS_SRC=$HERE/tasks RC_MODAL_GPU=${RC_MODAL_GPU:-L40S,A10G,L4} \
  ${MODAL:-/Users/keanu/.local/bin/modal} run $HERE/modal_suite.py --name tsuite-$NAME --tasks $TASKS --seeds $SEEDS --entry $ENTRY --out $ROOT/runs
python3 $HERE/score.py $ROOT/runs/tsuite-$NAME
