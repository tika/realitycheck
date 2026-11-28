"""Physical regrasp for a bolt picked up leaning on its head."""
import numpy as np

from arm import turn
from fixture_expert import FixtureExpert
from nut_repair import home, nut_repair


class FixtureRepair(FixtureExpert):
    def _bolt(self):
        # Let the first grasp consume the visual pick through the runner's proxy.
        sequence = super()._bolt()
        for action in sequence:
            if self.stage != "bolt_turn":
                yield action
                continue
            axis = self.env.bolt_points("small_bolt")["axis"]
            if axis[2] > -.45:
                yield action
                yield from sequence
                return
            break
        self.regrasped = True
        self.stage = "bolt_regrasp"
        arm = self.arm
        orientation = arm.rot.copy()
        # Move clear of the block. Gravity tips the unsupported leaning screw
        # onto its side so a fresh top-down grasp can turn it to head-up.
        target = arm.pos.copy()
        target[1] -= .14
        yield from arm.move(target, orientation, 0., tol=.006, timeout=65)
        # Rotate the actual in-hand bolt horizontal while keeping the fingers
        # pointing down. Use a local jaw-axis rotation to avoid a wrist flip.
        axis = self.env.bolt_points("small_bolt")["axis"]
        local_axis = orientation.T @ axis
        pitch = np.arctan2(local_axis[2],local_axis[0])
        pitch = (pitch + np.pi/2) % np.pi - np.pi/2
        c,s = np.cos(pitch),np.sin(pitch)
        lay = orientation @ np.array([[c,0,s],[0,1,0],[-s,0,c]])
        yield from turn(arm,target,lay,0.,n=25)
        def lower():
            centre=self.env.bolt_points("small_bolt")["centre"]
            return arm.pos + np.array([0.,0.,.022-centre[2]])
        yield from arm.move(lower, lay, 0., tol=.003, timeout=60)
        here=arm.pos
        yield from arm.hold(here,lay,1.,24)
        yield from arm.move(here+[0,0,.14],lay,1.,timeout=50)
        yield from turn(arm,target,orientation,1.,n=25)
        yield from arm.hold(target,orientation,1.,12)
        yield from super()._bolt()

    def _nut(self):
        if getattr(self, "regrasped", False):
            # Edge-nut recovery already returns home. Reset this IK branch
            # before approaching a flat nut after the lateral bolt regrasp.
            _, rot = self.env.env.part_pose("nut")
            if abs(rot[2,2]) > .8:
                yield from home(self.arm)
        yield from nut_repair(self)
