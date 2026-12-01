"""For a nut standing on edge, tip it onto a face before a top-down pickup."""
import numpy as np
from arm import down_frame, unit
from rc_engine.embodiment import HOME_Q


def home(arm):
    for _ in range(100):
        err = np.asarray(HOME_Q) - np.asarray(arm.env.target)
        yield np.clip(err, -.048, .048), 1.
        if abs(err).max() < .003:
            break
    for _ in range(12):
        yield np.zeros(6), 1.


def nut_repair(policy):
    from fixture_expert import FixtureExpert
    env, arm = policy.env, policy.arm
    # Check orientation on the model without consuming Astra's initial target.
    actual = env.env if hasattr(env, "env") else env
    _, rot = actual.part_pose("nut")
    if abs(rot[2, 2]) > .8:
        yield from FixtureExpert._nut(policy)
        return

    policy.stage = "tip_edge_nut"
    yield from home(arm)
    pos, rot = env.part_pose("nut")
    normal = unit(np.r_[rot[:2, 2], 0.])
    if normal[0] > 0:
        normal = -normal
    rotation = down_frame(arm.nearest_close(np.cross(normal, [0, 0, 1.])))
    # Close the jaws away from the part, then push the top of its broad face.
    start_xy = pos[:2] - .066 * normal[:2]
    start = np.r_[start_xy, .165]
    yield from arm.move(start + [0, 0, .10], rotation, 1.)
    yield from arm.hold(start + [0, 0, .10], rotation, 0., 16)
    yield from arm.move(start, rotation, 0.)
    end = start + .115 * normal
    for a in np.linspace(0., 1., 32):
        yield arm.step_to(start + (end - start)*a, rotation), 0.
    yield from arm.move(end + [0, 0, .12], rotation, 0.)
    yield from arm.hold(end + [0, 0, .12], rotation, 1., 24)
    yield from FixtureExpert._nut(policy)
