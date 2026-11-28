"""Use the mixed-scene wrist model when the instruction identifies an M30 pocket."""

import os
from pathlib import Path

from policy.rc_v1.policy import parse_goals

from .controller import PocketController
from .entry import GentlePublicFixturePolicy
from .small_nut import SmallNutPolicy


class MediumNutSettings(GentlePublicFixturePolicy):
    @staticmethod
    def matches_goal(goal):
        sizes = {goal[key] for key in ("size_mm", "seat_mm") if goal.get(key) is not None}
        return (
            goal["shape"] == "nut"
            and goal["seat"] == "pocket"
            and sizes == {30}
            and not any(goal.get(key) for key in ("on", "near", "size", "seat_size"))
        )


class MediumNutPolicy(SmallNutPolicy):
    def load(self):
        super().load()
        weights = Path(os.environ.get("RC_WEIGHTS_DIR", "/weights"))
        self.explicit_m30 = PocketController(
            weights / "m30_pair_pose.pt", 30, tip_clearance=0.031
        )

    def _act(self, st, obs):
        if obs.get("task_id") == "bolt_and_nut_to_fixture":
            return super()._act(st, obs)
        if st.phase == "plan":
            st.wrist_m30 = any(
                MediumNutSettings.matches_goal(goal)
                for goal in parse_goals(obs["instruction"])
            )
        if st.phase != "hold" and getattr(st, "wrist_m30", False):
            return self._pocket_step(st, obs, MediumNutSettings, self.explicit_m30)
        return super()._act(st, obs)
