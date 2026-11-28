from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np

from extract import disk, extract, prelabel, sample_indices


class ExtractTests(unittest.TestCase):
    def test_train_gate_runs_before_reading_source(self):
        pipeline = SimpleNamespace(
            TRAIN={0, 1}, TASK_EPISODES={0: (0, 1)}, held_out_split=lambda _: {1},
        )
        with self.assertRaisesRegex(ValueError, "train episode"):
            extract(pipeline, Path("missing"), Path("unused"), [0, 1], 10)

    def test_samples_are_distinct_and_include_endpoints(self):
        indices = sample_indices(205, 10)
        self.assertEqual((indices[0], indices[-1], len(set(indices))), (0, 204, 10))
        self.assertEqual(sample_indices(3, 10), [0, 1, 2])

    def test_open_and_occluded_do_not_imply_seating(self):
        hsv = np.full((60, 60, 3), (95, 150, 180), dtype=np.uint8)
        fixture = np.ones(hsv.shape[:2], dtype=bool)
        hsv[disk(fixture.shape, 30, 30, 6)] = (95, 150, 65)
        self.assertEqual(prelabel(hsv, fixture, 30, 30, 7, True)[0], "open")
        self.assertEqual(prelabel(hsv, fixture, 30, 30, 7, False)[0], "unknown")
        hsv[:, 21:40] = (0, 20, 150)
        fixture[:, 21:40] = False
        self.assertEqual(prelabel(hsv, fixture, 30, 30, 7, True)[0], "occluded")
        fixture[:] = False
        self.assertEqual(prelabel(hsv, fixture, 30, 30, 7, True)[0], "unknown")


if __name__ == "__main__":
    unittest.main()
