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
import tracemalloc
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
HAS_CV = importlib.util.find_spec("cv2") is not None

if HAS_CV:
    import glare  # noqa: E402
    import cv2  # noqa: E402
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


PAPER = (194, 189, 176)     # a photographed, slightly tinted paper (L about 0.8, chroma below 0.04)


def paper_with_ink(paper=PAPER) -> np.ndarray:
    """A calm laminated map: tinted paper, a few pale fields, type, a ruled line and a dark solid. No sheen."""
    img = np.full((H, W, 3), paper, np.uint8)
    rng = np.random.default_rng(4)
    for i in range(8):
        x, y = int(rng.integers(0, 250)), int(rng.integers(0, 160))
        colour = [(180, 190, 176), (194, 180, 176), (178, 184, 196), (192, 190, 162)][i % 4]
        cv2.rectangle(img, (x, y), (x + int(rng.integers(30, 70)), y + int(rng.integers(20, 50))), colour, -1)
    for _ in range(30):
        cv2.putText(img, "Abc", (int(rng.integers(5, 260)), int(rng.integers(10, 195))), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (60, 50, 50), 1)
    return img


STREETS = (238, 238, 236)   # white paper as a phone sees it: bright, but not clipped (V > 245 counts as sheen by itself)


def city_plan() -> np.ndarray:
    """Colour covers 58 % of the photo: pale green, neutral grey and pink blocks between white streets."""
    img = np.full((H, W, 3), STREETS, np.uint8)
    fills = [(150, 190, 140), (170, 170, 168), (225, 170, 160)]
    for n in range(24):
        x, y = n % 6 * 50 + 6, n // 6 * 50 + 6
        cv2.rectangle(img, (x, y), (x + 37, y + 37), fills[n % 3], -1)
    return img


def flat_reflection(coverage: float, cy: int = 100, cx: int = 150) -> np.ndarray:
    """Alpha of a flat-topped reflection (a window or a softbox mirrored in the laminate): a disc covering
    `coverage` of the photo with soft edges. Not clipped: with a = 0.6 on this paper V stays below 245."""
    yy, xx = np.mgrid[0:H, 0:W]
    radius = np.sqrt(coverage * H * W / np.pi)
    disc = (np.hypot(yy - cy, xx - cx) <= radius).astype(np.float32)
    return cv2.GaussianBlur(disc, (0, 0), 2.0) * 0.6


def typeset_paper() -> np.ndarray:
    img = np.full((H, W, 3), (200, 197, 188), np.uint8)
    for i in range(40):
        cv2.putText(img, "Abc", (7 * i % 270 + 5, 12 + 23 * (i % 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (40, 40, 45), 1)
    return img


def on_dark_desk(sheet: np.ndarray) -> np.ndarray:
    """The sheet (61 % of the frame) on a dark, colourless desk."""
    img = np.full((260, 380, 3), (40, 38, 36), np.uint8)
    img[30:230, 40:340] = sheet
    return img


def blob_alpha(cy: int, cx: int, sigma: float = 5.0) -> np.ndarray:
    """Soft blob, 1.0 in the middle, falling off like a Gaussian. The default σ = 5 px (1.7 % of the long edge)
    is a small reflection; the large-sheen tests pass σ = 10 % of the long edge."""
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

    def test_large_soft_sheen_is_found(self):
        # σ = 10 % of the long edge, peak below clipping (V < 245): only the paper level can tell it from paper
        clean = paper_with_ink()
        alpha = blob_alpha(100, 150, sigma=0.1 * W) * 0.75 / 1.1
        shiny = with_sheen(clean, alpha)
        self.assertLess(shiny.max(), 245)
        added = glare.lightness_and_chroma(shiny)[0] - glare.lightness_and_chroma(clean)[0]
        paper = glare.lightness_and_chroma(clean)[0] > glare.lightness_and_chroma(clean)[0].max() - 0.03   # not over ink
        core = (added > 0.08) & paper
        self.assertGreater(core.sum(), 2000)                  # a large core, not just a rim
        mask = glare.sheen_mask(shiny)
        self.assertGreaterEqual(mask[core].mean(), 0.8)
        self.assertLessEqual(mask[alpha < 0.01].mean(), 0.01)

    def test_a_map_with_more_than_half_colour_has_no_sheen(self):
        # the median of such a photo lies in the colour fills, where all the white paper would look like sheen
        plan = city_plan()
        self.assertGreater((plan != np.array(STREETS)).any(axis=2).mean(), 0.5)
        self.assertLess(glare.sheen_mask(plan).mean(), 0.002)

    def test_a_sheet_on_a_dark_desk_has_no_sheen_and_keeps_finding_it(self):
        paper = np.full((H, W, 3), STREETS, np.uint8)
        cv2.putText(paper, "Abc", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 35), 1)
        self.assertLess(glare.sheen_mask(on_dark_desk(paper)).mean(), 0.002)
        self.assertLess(glare.sheen_mask(on_dark_desk(city_plan())).mean(), 0.002)
        small = cv2.resize(paper, (int(380 * 0.6), int(260 * 0.6)))          # 36 % of the frame, in a corner
        corner = np.full((260, 380, 3), (40, 38, 36), np.uint8)
        corner[10:10 + small.shape[0], 10:10 + small.shape[1]] = small
        self.assertLess(glare.sheen_mask(corner).mean(), 0.002)
        clean = paper_with_ink()
        alpha = blob_alpha(100, 150, sigma=0.1 * W) * 0.75 / 1.1
        shiny = with_sheen(clean, alpha)
        lightness = glare.lightness_and_chroma(clean)[0]
        core = (glare.lightness_and_chroma(shiny)[0] - lightness > 0.08) & (lightness > lightness.max() - 0.03)
        found = glare.sheen_mask(on_dark_desk(shiny))[30:230, 40:340]
        self.assertGreaterEqual(found[core].mean(), 0.7)       # measured 0.77; the desk shrinks the blob relative to the frame

    def test_neutral_paper_with_ink_is_not_sheen(self):
        paper = np.full((H, W, 3), (238, 238, 236), np.uint8)          # #eeeeec, neutral
        for i in range(40):
            cv2.putText(paper, "Abc", (7 * i % 270 + 5, 12 + 23 * (i % 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (30, 30, 35), 1)
        paper[50:52, :] = (40, 40, 45)
        paper[:, 200:202] = (40, 40, 45)
        cv2.rectangle(paper, (20, 120), (100, 180), (60, 60, 70), -1)
        self.assertLess(glare.sheen_mask(paper).mean(), 0.002)

    def test_clipped_paper_of_a_scan_is_not_sheen(self):
        # a scanner or a bright phone photo puts the paper at 248-255: clipped, but spread like paper
        for level in (247, 250, 255):
            with self.subTest(paper=level):
                sheet = paper_with_ink(paper=(level, level, level))
                self.assertLess(glare.sheen_mask(sheet).mean(), 0.002)

    def test_a_compact_blown_out_spot_on_bright_paper_is_sheen(self):
        sheet = paper_with_ink(paper=(238, 238, 236))
        sheet[60:110, 100:170] = 255                                      # 6 % of the photo, one compact region
        mask = glare.sheen_mask(sheet)
        self.assertGreaterEqual(mask[62:108, 102:168].mean(), 0.95)
        self.assertLess(mask[:, 200:].mean(), 0.002)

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


    def test_a_scan_with_clipped_paper_gets_no_glare_advice(self):
        import inventory  # noqa: E402
        for level in (250, 255):
            with self.subTest(paper=level):
                figures = inventory.figures(paper_with_ink(paper=(level, level, level)))
                self.assertLess(figures["sheen_share"], 0.002)
                self.assertIsNone(figures["glare_advice"])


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

    def test_large_glare_everywhere_is_reported(self):
        clean = paper_with_ink()
        alpha = blob_alpha(100, 150, sigma=0.1 * W) * 0.75 / 1.1
        stack = np.stack([with_sheen(clean, alpha)] * 3)
        fused, left = glare.fuse_without_glare(stack, np.ones(stack.shape[:3], bool))
        lightness = glare.lightness_and_chroma(clean)[0]
        core = (glare.lightness_and_chroma(stack[0])[0] - lightness > 0.08) & (lightness > lightness.max() - 0.03)
        self.assertGreaterEqual(left[core].mean(), 0.8)
        self.assertLessEqual(left[alpha < 0.01].mean(), 0.01)

    def test_flat_reflection_in_every_photo_is_reported(self):
        # a flat-topped reflection is a histogram peak of its own: it must not be taken for the paper
        clean = typeset_paper()
        lightness = glare.lightness_and_chroma(clean)[0]
        for coverage in (0.08, 0.15, 0.30):
            with self.subTest(coverage=coverage):
                shiny = with_sheen(clean, flat_reflection(coverage) / 1.1)
                self.assertLess(shiny.max(), 245)
                core = (glare.lightness_and_chroma(shiny)[0] - lightness > 0.08) & (lightness > lightness.max() - 0.03)
                self.assertGreater(core.sum(), 0.5 * coverage * H * W)
                stack = np.stack([shiny] * 3)
                fused, left = glare.fuse_without_glare(stack, np.ones(stack.shape[:3], bool))
                self.assertGreaterEqual(left[core].mean(), 0.8)

    def test_flat_reflection_that_moves_is_removed_from_two_photos(self):
        # two photos: the median rule needs three, so each reflection has to be found by sheen_mask alone
        clean = typeset_paper()
        stack = np.stack([with_sheen(clean, flat_reflection(0.15, 100, 90) / 1.1),
                          with_sheen(clean, flat_reflection(0.15, 100, 230) / 1.1)])
        fused, left = glare.fuse_without_glare(stack, np.ones(stack.shape[:3], bool))
        self.assertEqual(left.mean(), 0)
        delta = np.linalg.norm(srgb_to_oklab(fused / 255.0) - srgb_to_oklab(clean / 255.0), axis=-1)
        lightness = glare.lightness_and_chroma(clean)[0]
        paper = lightness > lightness.max() - 0.03            # sheen over ink is not detectable, see mosaic.py
        spots = (flat_reflection(0.15, 100, 90) > 0.3) | (flat_reflection(0.15, 100, 230) > 0.3)
        self.assertLess(float(np.median(delta[spots & paper])), 0.02)      # the median: the soft edges stay a little bright

    def test_a_colour_heavy_map_is_not_reported_as_glare_left(self):
        stack = np.stack([city_plan()] * 3)
        fused, left = glare.fuse_without_glare(stack, np.ones(stack.shape[:3], bool))
        self.assertEqual(left.mean(), 0)
        np.testing.assert_array_equal(fused, stack[0])

    def test_samples_outside_their_photo_are_ignored(self):
        clean = colour_fields()
        stack = np.stack([clean, np.zeros_like(clean)])      # the second photo covers nothing: black fill
        valid = np.stack([np.ones((H, W), bool), np.zeros((H, W), bool)])
        fused, left = glare.fuse_without_glare(stack, valid)
        np.testing.assert_array_equal(fused, clean)
        self.assertFalse(left.any())


def moving_glare_stack() -> tuple:
    """Three photos of a paper map, a reflection in a different place in each, the second one with a
    black (not covered) left edge as after warping. Returns (stack, valid)."""
    clean = paper_with_ink()
    stack = np.stack([with_sheen(clean, a) for a in (blob_alpha(60, 70), blob_alpha(100, 150), blob_alpha(140, 230))])
    valid = np.ones(stack.shape[:3], bool)
    valid[1, :, :20] = False
    stack[1, :, :20] = 0
    return stack, valid


@unittest.skipUnless(HAS_CV, "needs opencv")
class FusionMemoryTest(unittest.TestCase):
    def test_fusion_unchanged_by_chunking(self):
        stack, valid = moving_glare_stack()
        with mock.patch.object(glare, "CHUNK_PIXELS", H * W):                    # one single strip
            fused_whole, left_whole = glare.fuse_without_glare(stack, valid)
        self.assertTrue(left_whole.shape == (H, W) and fused_whole.shape == (H, W, 3))
        for chunk in (glare.CHUNK_PIXELS, 7 * W, W - 1, 1):                    # many strips, one row each at the end
            with self.subTest(chunk=chunk), mock.patch.object(glare, "CHUNK_PIXELS", chunk):
                fused, left = glare.fuse_without_glare(stack, valid)
                np.testing.assert_array_equal(fused, fused_whole)                 # bit-identical
                np.testing.assert_array_equal(left, left_whole)

    def test_sheen_mask_takes_the_lab_it_is_given(self):
        photo = with_sheen(paper_with_ink(), blob_alpha(100, 150))
        lab = glare.lightness_and_chroma(photo)
        np.testing.assert_array_equal(glare.sheen_mask(photo, lab), glare.sheen_mask(photo))
        self.assertTrue(glare.sheen_mask(photo).any())

    def test_fusion_peak_memory(self):
        # three 1500 x 2000 photos: the peak of the new allocations stays within 2.5 x the size of the stack
        small, _ = moving_glare_stack()
        stack = np.stack([cv2.resize(photo, (2000, 1500), interpolation=cv2.INTER_LINEAR) for photo in small])
        valid = np.ones(stack.shape[:3], bool)
        tracemalloc.start()
        try:
            fused, left = glare.fuse_without_glare(stack, valid)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual(stack.nbytes, 3 * 1500 * 2000 * 3)
        self.assertLessEqual(peak, 2.5 * stack.nbytes, f"peak {peak / stack.nbytes:.2f} x the stack")
        self.assertEqual(fused.shape, (1500, 2000, 3))
        self.assertFalse(left.any())


if __name__ == "__main__":
    unittest.main()
