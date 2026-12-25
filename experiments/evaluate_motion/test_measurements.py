"""Run with python experiments/evaluate_motion/test_measurements.py."""
import unittest

import numpy as np

from measurements import change_errors, pairwise_distances, references, window
from recompute import motion_score, sync_scores


class ScoringTests(unittest.TestCase):
    def test_shift_and_magnitude(self):
        rng = np.random.default_rng(123)
        audio = rng.normal(size=(65, 16)).astype(np.float32)
        for shift in (-4, 0, 4):
            video = np.roll(audio, shift, axis=0)
            distances = pairwise_distances(audio, video)
            self.assertEqual(distances.shape, (45, 21))
            self.assertEqual(np.argmin(distances.mean(0)) - 10, shift)
            self.assertEqual(sync_scores(distances)["abs_ms"], abs(shift) * 40)

    def test_confidence_excludes_zero(self):
        values = np.tile(np.arange(21), (20, 1))
        values[:, 10] = 1
        self.assertEqual(sync_scores(values)["C0"], 9.0)
        with self.assertRaises(ValueError):
            sync_scores(values[:19])

    def test_direction_and_window(self):
        t = np.arange(9) / 25
        gap = np.arange(9, dtype=np.float64)
        self.assertIsNone(window(t, gap, .08))
        np.testing.assert_allclose(window(t, gap, .20), [2, 3, 4, 5, 6])
        phone = [{"phone": "P", "center": .20}]
        reference = [(s, t, gap, phone) for s in range(4)]
        self.assertFalse(references(reference[:3]))
        refs = references(reference)
        self.assertAlmostEqual(motion_score(change_errors(gap + 5, phone, refs)), 0.0)
        self.assertAlmostEqual(motion_score(change_errors(-gap + 9, phone, refs)), 2.0)


if __name__ == "__main__":
    unittest.main()
