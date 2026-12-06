"""Tests for the blend weights in mosaic.py. Run: python3 -m unittest discover -s tests

For a Ruby reader: np.random.default_rng(seed) is a seeded Random; slicing [:3] takes the first rows.
"""
import importlib.util
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
HAS_CV = importlib.util.find_spec("cv2") is not None
sys.path.insert(0, SCRIPTS)

if HAS_CV:
    import mosaic  # noqa: E402


@unittest.skipUnless(HAS_CV, "needs opencv")
class WeightsTest(unittest.TestCase):
    def test_every_weight_is_positive_including_the_outermost_ring(self):
        rgb = np.random.default_rng(7).integers(0, 256, (120, 160, 3), dtype=np.uint8)
        w = mosaic.weights(rgb)
        self.assertEqual(w.dtype, np.float32)
        ring = np.concatenate([w[0], w[-1], w[:, 0], w[:, -1]])
        self.assertTrue((ring > 0).all())
        self.assertTrue((w > 0).all())

    def test_glare_does_not_zero_the_weight(self):
        rgb = np.full((80, 80, 3), 255, np.uint8)          # a fully blown-out photo
        self.assertTrue((mosaic.weights(rgb) > 0).all())

    def test_border_stays_filled_where_only_the_overview_covers_it(self):
        base = np.random.default_rng(3).integers(60, 200, (60, 80, 3), dtype=np.uint8)
        w = (mosaic.weights(base).astype(np.float64) * 0.15) ** 8.0
        out = mosaic.normalise(base * w[..., None], w, base)
        self.assertTrue((out[:3].max(axis=2) > 10).all())
        np.testing.assert_allclose(out.astype(int), base.astype(int), atol=1)

    def test_zero_weight_falls_back_to_the_overview(self):
        base = np.full((4, 4, 3), 123, np.uint8)
        zero = np.zeros((4, 4))
        out = mosaic.normalise(np.zeros((4, 4, 3)), zero, base)
        self.assertTrue((out == 123).all())


if __name__ == "__main__":
    unittest.main()
