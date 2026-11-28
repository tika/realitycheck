"""One offline entry for public fixture placement, explicit M36 pockets and washer ACT."""

import os
from pathlib import Path

from policy.rc_v1.policy import NataliePolicyV1

from experiments.astra_act_ring.entry import RingACTPolicy
from experiments.astra_act_ring.instruction import is_ring

from .controller import PocketController
from .entry import GentlePublicFixturePolicy, PocketPolicy


class CombinedPolicy(PocketPolicy):
    def load(self):
        super().load()
        weights = Path(os.environ.get("RC_WEIGHTS_DIR", "/weights"))
        self.public_nut = PocketController(weights / "m30_pose.pt", 30)
        self.ring = RingACTPolicy()
        self.ring.load()

    def act(self, obs):
        if is_ring(obs["instruction"]):
            return self.ring.act(obs)
        with self.action_lock:
            return NataliePolicyV1.act(self, obs)

    def _act(self, st, obs):
        if (
            obs["task_id"] == "bolt_to_tray"
            and st.phase == "place"
            and st.goals[st.gi]["shape"] == "washer"
            and not getattr(st, "tray_release_set", False)
        ):
            for stage in st.mover.stages:
                if stage.name in ("lower", "release"):
                    stage.target[2] = 0.14
                if stage.name == "release":
                    stage.gripper = 1.0
            st.tray_release_set = True
        if st.phase == "hold":
            return self._hold()
        if obs["task_id"] == "bolt_and_nut_to_fixture":
            return self._pocket_step(
                st, obs, GentlePublicFixturePolicy, self.public_nut
            )
        return super()._act(st, obs)
