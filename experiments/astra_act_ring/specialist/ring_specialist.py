"""Trial entry point for the practice-pad ACT and camera-based off-pad specialist."""
from .rc_v1.instructions import parse_goals
from .rc_v1.ring_look import on_pads
from .router import RouterPolicy


class RingSpecialistPolicy(RouterPolicy):
    def _decline(self, name, obs):
        why, note = super()._decline(name, obs)
        if name != "ring_act" or why:
            return why, note
        goals = parse_goals(str(obs.get("instruction", "")))
        if len(goals) != 1 or goals[0].get("on_mm") not in (24, 30) or goals[0].get("size_mm") not in (None, 33):
            return "outside the measured M33 washer and M24/M30 bolt combinations", ""
        verified, scene = on_pads(self.rc, obs)
        if not verified:
            return scene, ""
        return None, f"{note}; {scene}"
