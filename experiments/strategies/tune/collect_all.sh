#!/bin/zsh
for t in bolt_to_tray bolt_and_nut_to_fixture stand_16 stand_24 stand_30 bore_16 bore_24 bore_30; do
  MUJOCO_GL=cgl /Users/keanu/hackathons/aienginerobot/pack-new/reality-check-practice/engine/.venv/bin/python /Users/keanu/hackathons/aienginerobot/experiments/strategies/tune/collect.py --task $t --seeds 0 20 --out /Users/keanu/hackathons/aienginerobot/experiments/strategies/tune/data > /Users/keanu/hackathons/aienginerobot/experiments/strategies/tune/data/collect-$t.log 2>&1
done
echo done > /Users/keanu/hackathons/aienginerobot/experiments/strategies/tune/data/COLLECT_DONE
