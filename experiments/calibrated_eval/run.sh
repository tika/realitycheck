#!/bin/zsh
# Calibrated judged-score prediction for one policy tree.
#   experiments/calibrated_eval/run.sh <tree> <weights> <entry> <name> [containers]
# e.g. run.sh .../cand-2355r .../auto/weights-b8a4275fd1 policy.router:RouterPolicy try-2355r
# Runs the weighted starts of the calibration pools and Core-6 on Modal (one container per start, default 120 at once, about 10 min),
# writes runs/cal1-<name>/, then prints the predicted judged per-task scores and total with a range, and the
# raw slices. The calibration (weights per family) is calibration.json, fitted by `calib.py fit`.
set -euo pipefail
if (( $# < 4 )); then
  echo "usage: $0 <tree> <weights> <entry> <name> [containers]" >&2
  exit 2
fi
TREE=${1:A}; WEIGHTS=${2:A}; ENTRY=$3; NAME=$4; CONTAINERS=${5:-120}
HERE=${0:A:h}
R=${HERE:h:h}
ENGINE=$R/pack-new/reality-check-practice/engine
MODAL=${MODAL_BIN:-/Users/keanu/.local/bin/modal}
OUT=$R/runs
for d in policy rc_sdk; do
  [[ -d $TREE/$d ]] || { echo "tree $TREE has no $d/" >&2; exit 2; }
done
[[ -d $WEIGHTS ]] || { echo "weights folder $WEIGHTS missing" >&2; exit 2; }
# Trees exported with a nested rc_sdk (rc_sdk/rc_sdk/...) get a flat copy, as the container imports rc_sdk.*
if [[ -d $TREE/rc_sdk/rc_sdk ]]; then
  FLAT=$(mktemp -d "${TMPDIR:-/tmp}/caltree.XXXXXX")
  cp -R $TREE/policy $FLAT/policy
  cp -R $TREE/rc_sdk/rc_sdk $FLAT/rc_sdk
  [[ -d $TREE/experiments ]] && cp -R $TREE/experiments $FLAT/experiments
  [[ -f $TREE/COMMIT ]] && cp $TREE/COMMIT $FLAT/COMMIT
  TREE=$FLAT
fi
# the starts the calibration gives weight to, from the pools (manifest.json, manifest_ch.json) and Core-6
MANIFEST=$(mktemp "${TMPDIR:-/tmp}/calmanifest.XXXXXX")
if [[ ${ALL:-0} == 1 ]]; then   # ALL=1: every start of every pool (raw slices for refits; slower)
  python3 -c "import json,sys;json.dump({'jobs':[j for m in sys.argv[2:] for j in json.load(open(m))['jobs']]},open(sys.argv[1],'w'))" \
    $MANIFEST $HERE/manifest.json $HERE/manifest_ch.json $HERE/manifest_core6.json
else
  python3 $HERE/calib.py jobs $MANIFEST $HERE/manifest.json $HERE/manifest_ch.json $HERE/manifest_core6.json > /dev/null
fi
echo "pool: $(python3 -c "import json;print(len(json.load(open('$MANIFEST'))['jobs']))") starts, $CONTAINERS containers -> $OUT/cal1-$NAME"
RC_MANIFEST=$MANIFEST RC_APP_NAME=rc-cal-$NAME RC_ENGINE_SRC=$ENGINE RC_WEIGHTS_SRC=$WEIGHTS RC_POLICY_SRC=$TREE \
RC_MODAL_GPU=${RC_MODAL_GPU:-L40S,A10G,L4,T4,A100-40GB,H100} RC_MAX_CONTAINERS=$CONTAINERS \
  $MODAL run $HERE/run_pool.py --name cal1-$NAME --out $OUT --entry $ENTRY | grep -E "starts|ERROR|failed|done" || true
python3 $HERE/calib.py predict $OUT/cal1-$NAME
