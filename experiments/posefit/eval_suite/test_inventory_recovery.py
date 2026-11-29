import unittest
from unittest.mock import patch

import numpy as np

from policy.posefit import offline_env as env
from policy.posefit.rgb_perception import PartDetection, PerceptionResult


class InventoryRecoveryTest(unittest.TestCase):
    def test_two_missing_shapes_cannot_consume_both_bolts(self):
        blank = np.zeros((env.H, env.W), dtype=bool)
        cam = (np.eye(3), np.array([0.7, 0.0, 1.0]), 400.0)
        frame = env.SurveyFrame("wrist", 0, np.zeros(6), np.zeros((*blank.shape, 3), np.uint8), cam, blank)
        fixture = env.FixtureEstimate(env.NOMINAL_POSE, {}, 0.0, 0.0, [blank])
        detections = []
        for x in (240, 400):
            mask = blank.copy()
            mask[170:180, x:x + 10] = True
            detections.append(PartDetection(mask, "bolt_m24x70", "lying", 0.9, (x, 170, x + 10, 180), 100))

        def fit(obs, cares, cams, pieces, z, rotation, **kwargs):
            # Both initial bolt fits pass. Only the left mask fits a nut;
            # only the right mask fits a washer, if recovery tries it.
            left = obs[0][175, 245]
            matches = (pieces is env._PART_PIECES_CACHE["bolt_m24x70"]
                       or (left and pieces is env._PART_PIECES_CACHE["nut_m24"])
                       or (not left and pieces is env._PART_PIECES_CACHE["washer_m33"]))
            return 0.0, 0.0, 0.0, 0.20 if matches else 0.80, 1

        with patch.object(env, "fit_part", fit):
            parts = env.discover_and_fit_parts(
                [frame], [PerceptionResult(blank, detections)], fixture,
                instruction="Move the bolt, nut and washer.",
            )

        self.assertCountEqual([p.part_class for p in parts], ["nut_m24", "bolt_m24x70"])
        self.assertEqual(len({p.name for p in parts}), len(parts))
