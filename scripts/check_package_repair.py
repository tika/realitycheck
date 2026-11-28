"""Regressions for the standalone specialist entry. Run with submission and SDK on PYTHONPATH."""

from threading import Lock
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from experiments.astra_act_pocket.small_nut import SmallNutPolicy
from experiments.astra_act_ring.policy import RoutedWaypointACT
from policy.rc_v1.perception import PartEstimate
from policy.rc_v1.policy import EpisodeState


def check_duplicate():
    def part(x, confidence):
        return PartEstimate("nut_m24", np.array([x, 0.0]), np.array([1.0, 0.0]), "wrist", confidence)

    parts = [part(0.1, 0.3), part(0.3, 0.5), part(0.302, 0.9)]
    policy = SmallNutPolicy()
    policy.perc = SimpleNamespace(detect_parts=Mock(), find_all=Mock(return_value=parts))
    with patch.object(policy, "_with_classical", side_effect=lambda goal, ids, ests, *args: ests):
        best = policy._choose({"shape": "nut", "size_mm": 24, "size": None}, {"wrist": None}, {}, None)
    assert best is parts[-1]


def check_hold():
    policy = SmallNutPolicy()
    policy.action_lock = Lock()
    st = EpisodeState()
    st.phase = "hold"
    policy.episodes = {"test": st}
    obs = {"instruction": "", "episode_id": "test", "step": 8, "proprio": {"joint_pos": [0.1] * 6}}
    action = policy.act(obs)
    assert action == policy.act(obs)
    assert action["actions"] == [policy._hold()] * 16
    assert np.array_equal(st.q_cmd, [0.1] * 6)

    ring = RoutedWaypointACT()
    ring.moving = True
    from experiments.astra_act_ring.motion import RingMotion
    ring.motion = RingMotion.__new__(RingMotion)
    ring.motion.plan = []
    ring.motion.i = 0
    obs.update(instruction="Put the washer on the standing bolt.", step=128)
    assert ring.act(obs) == action


if __name__ == "__main__":
    check_duplicate()
    check_hold()
    print("PASS duplicate replacement, flat terminal chunks, and retry stability")
