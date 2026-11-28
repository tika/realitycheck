import unittest

import numpy as np

from experiments.noise.train import command_deltas


class CommandDeltaTests(unittest.TestCase):
    def test_integrated_commands_catch_up_after_clipping(self):
        initial = np.array([0.1, -0.2, 0.3, 0.4, -0.5, 0.6])
        requested = initial + np.array([0.12, -0.12, 0.01, 0, 0, 0])
        deltas = np.array(list(command_deltas(initial, [requested] * 4)))

        np.testing.assert_allclose(
            deltas,
            [
                [0.05, -0.05, 0.01, 0, 0, 0],
                [0.05, -0.05, 0, 0, 0, 0],
                [0.02, -0.02, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0],
            ],
            atol=1e-12,
        )
        np.testing.assert_allclose(initial + deltas.sum(axis=0), requested)

    def test_episode_starts_from_its_own_initial_pose(self):
        start = np.linspace(-1, 1, 6)
        first = list(command_deltas(start, [start + 0.03, start + 0.2]))
        second = list(command_deltas(start + 0.2, [start + 0.19]))

        np.testing.assert_allclose(first[0], 0.03)
        np.testing.assert_allclose(second[0], -0.01)
        np.testing.assert_allclose(start, np.linspace(-1, 1, 6))
