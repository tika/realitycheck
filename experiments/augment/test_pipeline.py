import json
import unittest
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import numpy as np

from experiments.augment.pipeline import (
    HELD_OUT, HEIGHT, TASK_EPISODES, WIDTH, Job, check_timestamps, child_path, fixture_mask, held_out_split, jobs,
    parameters, transform, verify_shard, warn_empty_masks,
)
from experiments.augment.verify_pilot import check_video


class AugmentationTests(unittest.TestCase):
    def test_fixed_presets_default_to_one_and_reject_extra_variants(self):
        self.assertEqual([job.variant for job in jobs([3], None, 42)], [1, 2, 3])
        self.assertEqual([job.variant for job in jobs([3], None, 42, preset="fixture_tint")], [1])
        with self.assertRaisesRegex(ValueError, "only one variant"):
            jobs([3], 2, 42, preset="light_bright")
        with self.assertRaisesRegex(ValueError, "only one variant"):
            Job(3, 2, preset="light_dark")

    def test_verifier_checks_each_presentation_timestamp(self):
        report = {
            "streams": [{"width": WIDTH, "height": HEIGHT, "avg_frame_rate": "20/1", "start_time": "0", "time_base": "1/1000"}],
            "frames": [{"pts": 0}, {"pts": 50}, {"pts": 100}],
        }
        with patch("experiments.augment.verify_pilot.subprocess.check_output") as probe:
            probe.return_value = json.dumps(report)
            check_video("test.mp4", [0, 1, 2])
            report["frames"][0] = {"pkt_pts": 0}
            probe.return_value = json.dumps(report)
            check_video("test.mp4", [0, 1, 2])
            report["frames"][1]["pts"] = 60
            probe.return_value = json.dumps(report)
            with self.assertRaisesRegex(ValueError, "PTS mismatch for row frame 1"):
                check_video("test.mp4", [0, 1, 2])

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
        self.assertEqual(HELD_OUT, {1, 2, 4, 11, 18, 20, 21, 36, 39, 46, 49, 63, 71, 80, 82, 83, 86, 89})
        self.assertEqual(len(jobs([0, 3], 3, 42)), 6)
        for episode in sorted(HELD_OUT | {-1, 90}):
            with self.subTest(episode=episode):
                with self.assertRaisesRegex(ValueError, "not in the pinned training split"):
                    jobs([0, episode], 3, 42)
                with self.assertRaises(ValueError):
                    Job(episode, 1)

    def test_wrist_is_never_warped_and_side_shake_is_opt_in(self):
        wrist = parameters(Job(3, 1, shake=True), "wrist")
        self.assertEqual((wrist["shift"], wrist["rotation"], wrist["shake"]), ([0, 0], 0, [0, 0, 0]))
        side = parameters(Job(3, 1), "left")
        self.assertNotEqual(side["shift"], [0, 0])
        self.assertEqual(side["shake"], [0, 0, 0])
        self.assertNotEqual(parameters(Job(3, 1, shake=True), "left")["shake"], [0, 0, 0])

    def test_split_matches_noise_trainer_when_available(self):
        module = "experiments.noise.train"
        try:
            noise = import_module(module)
        except ModuleNotFoundError as error:
            if not module.startswith(f"{error.name}.") and error.name != module:
                raise
            self.skipTest("Noise trainer is not present; add the jooncodex/astra-grasp-demo checkout to PYTHONPATH")

        episode = np.array([episode for ids in TASK_EPISODES.values() for episode in ids])
        task = np.array([task for task, ids in TASK_EPISODES.items() for _ in ids])

        class SplitReached(Exception):
            pass

        def check_split(episodes, held):
            np.testing.assert_array_equal(episodes, episode)
            self.assertEqual(frozenset(held), held_out_split(TASK_EPISODES))
            raise SplitReached

        with patch.object(noise, "dataset", return_value=(None, None, episode, task)):
            with patch.object(noise.np, "isin", side_effect=check_split), self.assertRaises(SplitReached):
                noise.train(None, None, seed=0)

    def test_same_named_stale_shard_is_rejected(self):
        relative = Path("videos/observation.images.left/chunk-000/file-000.mp4")
        with TemporaryDirectory() as tmp:
            shard = Path(tmp) / relative
            shard.parent.mkdir(parents=True)
            shard.write_bytes(b"stale shard with the original filename")
            with self.assertRaisesRegex(ValueError, "Pinned SHA-256 mismatch"):
                verify_shard(tmp, relative)

    def test_unsafe_paths_are_rejected_including_symlink_escape(self):
        with TemporaryDirectory() as root, TemporaryDirectory() as outside:
            Path(root, "escape").symlink_to(outside, target_is_directory=True)
            for path in ("../outside.mp4", "/file.mp4", "escape/secret"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    child_path(root, path)

    def test_video_frame_timestamp_cannot_skip_a_row(self):
        log = "config in time_base: 1/90000\nn: 0 pts: 90000 s:640x360\nn: 1 pts: 94500 s:640x360"
        check_timestamps(log, 20, 2, "valid")
        with self.assertRaisesRegex(ValueError, "timestamp or dimensions mismatch"):
            check_timestamps(log.replace("94500", "99000"), 20, 2, "skipped")
        with self.assertRaisesRegex(ValueError, "missing or extra"):
            check_timestamps(log, 20, 3, "missing")

    def test_fixture_tint_preserves_background_and_reaches_weak_connected_color(self):
        image = np.zeros((HEIGHT, WIDTH, 3), np.uint8)
        image[:, :] = [80, 72, 64]
        image[60:120, 60:120] = [25, 190, 220]
        image[78:102, 115:124] = [24, 35, 42]
        mask = fixture_mask(image)
        self.assertTrue(mask[90, 121])
        result = transform(parameters(Job(3, 1, preset="fixture_tint"), "wrist"))(image, 0)
        np.testing.assert_array_equal(result[~mask], image[~mask])
        self.assertFalse(mask[90, 135])

    def test_empty_fixture_mask_is_counted_and_warned_about(self):
        notify = Mock()
        image = np.full((HEIGHT, WIDTH, 3), [80, 72, 64], dtype=np.uint8)
        tint = transform(parameters(Job(3, 1, preset="fixture_tint"), "wrist"), notify)
        np.testing.assert_array_equal(tint(image, 0), image)
        notify.assert_called_once_with()
        with self.assertWarnsRegex(UserWarning, "wrist: empty fixture mask in 1/20 frames"):
            warn_empty_masks({
                "episode": 3, "variant": 1,
                "frame_stats": {"wrist": {"frame_total": 20, "fixture_mask_empty_frames": 1}},
            })
