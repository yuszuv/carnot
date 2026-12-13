"""Tests for glare.py: finding sheen on a laminated map and fusing photos without it.

Run: python3 -m unittest discover -s tests

The photos are synthetic: a calm pattern of pastel colour fields, with sheen drawn as a soft, bright,
desaturated blob (white blended over the colours, strongest in the middle).

For a Ruby reader: np.mgrid[0:h, 0:w] gives two grids of row and column numbers (like two nested
`each_with_index` loops at once); `blob > 0.5` is a boolean mask you can index with.
"""
import importlib.util
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
HAS_CV = importlib.util.find_spec("cv2") is not None

if HAS_CV:
    import glare  # noqa: E402
    from colorspace import srgb_to_oklab  # noqa: E402

H, W = 200, 300
FIELDS = [(150, 140, 170), (200, 190, 150), (140, 170, 160), (185, 150, 150), (160, 175, 200), (195, 170, 130)]


def colour_fields() -> np.ndarray:
    """3 × 2 pastel fields: a calm map with no neutral light patch that could pass for sheen."""
    img = np.zeros((H, W, 3), np.uint8)
    for i, colour in enumerate(FIELDS):
        r, c = divmod(i, 3)
        img[r * H // 2:(r + 1) * H // 2, c * W // 3:(c + 1) * W // 3] = colour
    return img


def blob_alpha(cy: int, cx: int, sigma: float = 5.0) -> np.ndarray:
    """Soft blob, 1.0 in the middle, falling off like a Gaussian. σ = 5 px is about half the σ of the
    background blur in sheen_mask (3 % of 300 px): a patch much larger than that is only seen at its rim."""
    yy, xx = np.mgrid[0:H, 0:W]
    return np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * sigma ** 2))


def with_sheen(img: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """White blended over the photo where alpha is high: brighter and less saturated."""
    a = np.clip(alpha * 1.1, 0, 1)[..., None]
    return (img * (1 - a) + 255 * a).round().astype(np.uint8)


@unittest.skipUnless(HAS_CV, "needs opencv")
class SheenMaskTest(unittest.TestCase):
    def test_sheen_mask_finds_a_soft_bright_blob(self):
        alpha = blob_alpha(100, 150)
        mask = glare.sheen_mask(with_sheen(colour_fields(), alpha))
        inside = alpha > 0.5
        self.assertGreaterEqual(mask[inside].mean(), 0.8)
        self.assertLessEqual(mask[~(alpha > 0.05)].mean(), 0.01)

    def test_a_calm_map_has_no_sheen(self):
        self.assertFalse(glare.sheen_mask(colour_fields()).any())

    def test_clipped_white_counts_even_without_a_bright_surround(self):
        img = colour_fields()
        img[:] = 255                                  # the whole photo is blown out: no local contrast at all
        self.assertTrue(glare.sheen_mask(img).all())


@unittest.skipUnless(HAS_CV, "needs opencv")
class InventoryFiguresTest(unittest.TestCase):
    def test_sheen_share_and_advice(self):
        import inventory  # noqa: E402
        grain = np.random.default_rng(1).normal(0, 2, (H, W, 1))         # a photo is never perfectly flat
        calm = (colour_fields() + grain).clip(0, 255).astype(np.uint8)
        figures = inventory.figures(calm)
        self.assertEqual(figures["sheen_share"], 0.0)
        self.assertIsNone(figures["glare_advice"])
        shiny = calm.copy()
        shiny[60:90, 100:140] = 255                                       # 2 % of the photo blown out
        figures = inventory.figures(shiny)
        self.assertGreater(figures["sheen_share"], 0.01)
        self.assertIn("polariser", figures["glare_advice"])


@unittest.skipUnless(HAS_CV, "needs opencv")
class FusionTest(unittest.TestCase):
    def test_fusion_removes_glare_that_moves(self):
        clean = colour_fields()
        alphas = [blob_alpha(60, 70), blob_alpha(100, 150), blob_alpha(140, 230)]
        stack = np.stack([with_sheen(clean, a) for a in alphas])
        valid = np.ones(stack.shape[:3], bool)
        fused, left = glare.fuse_without_glare(stack, valid)
        self.assertEqual(fused.dtype, np.uint8)
        self.assertEqual(fused.shape, clean.shape)
        self.assertEqual(left.mean(), 0)
        delta = np.linalg.norm(srgb_to_oklab(fused / 255.0) - srgb_to_oklab(clean / 255.0), axis=-1)   # ΔE_OK per pixel
        spots = np.zeros((H, W), bool)
        for a in alphas:
            spots |= a > 0.3
        self.assertLessEqual(float(np.median(delta[spots])), 0.02)

    def test_glare_everywhere_is_reported(self):
        # the same sheen in every photo: no photo shows the colour underneath. It must not come out as colour.
        alpha = blob_alpha(100, 150)
        stack = np.stack([with_sheen(colour_fields(), alpha)] * 3)
        fused, left = glare.fuse_without_glare(stack, np.ones(stack.shape[:3], bool))
        self.assertGreaterEqual(left[alpha > 0.5].mean(), 0.8)
        self.assertFalse(left[alpha < 0.05].any())

    def test_samples_outside_their_photo_are_ignored(self):
        clean = colour_fields()
        stack = np.stack([clean, np.zeros_like(clean)])      # the second photo covers nothing: black fill
        valid = np.stack([np.ones((H, W), bool), np.zeros((H, W), bool)])
        fused, left = glare.fuse_without_glare(stack, valid)
        np.testing.assert_array_equal(fused, clean)
        self.assertFalse(left.any())


if __name__ == "__main__":
    unittest.main()
