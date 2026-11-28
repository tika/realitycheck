import unittest

import numpy as np

from experiments.augment.pipeline import HELD_OUT, HEIGHT, WIDTH, Job, jobs, parameters, transform


class AugmentationTests(unittest.TestCase):
    def test_parameters_and_pixels_are_deterministic(self):
        job = Job(0, 1, 42)
        first = parameters(job, "wrist")
        second = parameters(Job(0, 1, 42), "wrist")
        self.assertEqual(first, second)
        self.assertNotEqual(first, parameters(job, "left"))
        self.assertNotEqual(first, parameters(Job(0, 2, 42), "wrist"))
        image = np.random.default_rng(7).integers(0, 256, (HEIGHT, WIDTH, 3), dtype=np.uint8)
        result = transform(first)(image, 17)
        np.testing.assert_array_equal(result, transform(second)(image, 17))
        self.assertEqual(result.shape, image.shape)
        self.assertFalse(np.array_equal(result, image))

    def test_held_out_and_unknown_episodes_cannot_be_scheduled(self):
        self.assertEqual(len(jobs([0, 3], 3, 42)), 6)
        for episode in sorted(HELD_OUT | {-1, 90}):
            with self.subTest(episode=episode):
                with self.assertRaisesRegex(ValueError, "not in the pinned training split"):
                    jobs([0, episode], 3, 42)
                with self.assertRaises(ValueError):
                    Job(episode, 1)
