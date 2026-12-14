"""Tests for the blend weights in mosaic.py. Run: python3 -m unittest discover -s tests

For a Ruby reader: np.random.default_rng(seed) is a seeded Random; slicing [:3] takes the first rows.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
HAS_CV = importlib.util.find_spec("cv2") is not None
sys.path.insert(0, SCRIPTS)

if HAS_CV:
    import cv2  # noqa: E402
    import mosaic  # noqa: E402
    from PIL import Image  # noqa: E402


def textured_sheet(h: int = 320, w: int = 480) -> np.ndarray:
    """A synthetic sheet SIFT can register: random pastel rectangles and circles, slightly blurred."""
    rng = np.random.default_rng(11)
    img = np.full((h, w, 3), 205, np.uint8)     # neutral grey paper beside dark shapes must not count as sheen
    for _ in range(140):
        x, y = int(rng.integers(0, w - 30)), int(rng.integers(0, h - 30))
        colour = tuple(int(c) for c in rng.integers(90, 200, 3))
        if rng.random() < 0.5:
            cv2.rectangle(img, (x, y), (x + int(rng.integers(8, 30)), y + int(rng.integers(8, 30))), colour, -1)
        else:
            cv2.circle(img, (x, y), int(rng.integers(4, 14)), colour, -1)
    return cv2.GaussianBlur(img, (0, 0), 1.0)


def shifted_copies_with_sheen() -> tuple:
    """The sheet and a copy moved by (3, 2) px; each carries a white blob, at different places."""
    base = textured_sheet()
    moved = np.roll(base, (2, 3), axis=(0, 1))
    for img, (cy, cx) in ((base, (80, 120)), (moved, (240, 360))):
        yy, xx = np.mgrid[0:base.shape[0], 0:base.shape[1]]
        a = np.clip(1.2 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * 6.0 ** 2)), 0, 1)[..., None]
        img[:] = (img * (1 - a) + 255 * a).round().astype(np.uint8)
    return base, moved


def run_deglare(base: np.ndarray, moved: np.ndarray, folder: str, name: str = "other.png", env=None):
    """Write both photos into folder and run `mosaic.py --deglare`; returns (CompletedProcess, out folder)."""
    out = os.path.join(folder, "out")
    Image.fromarray(base).save(os.path.join(folder, "base.png"))
    Image.fromarray(moved).save(os.path.join(folder, name))
    result = subprocess.run([sys.executable, os.path.join(SCRIPTS, "mosaic.py"), "--deglare",
                             "--base", os.path.join(folder, "base.png"), "--images", os.path.join(folder, name),
                             "--out", out, "--min-inliers", "15", "--px-per-mm", "1", "--base-px-per-mm", "1"],
                            capture_output=True, env=env)
    return result, out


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


@unittest.skipUnless(HAS_CV, "needs opencv")
class DeglareModeTest(unittest.TestCase):
    def test_deglare_mode_writes_mask_and_share(self):
        base, moved = shifted_copies_with_sheen()
        with tempfile.TemporaryDirectory() as tmp:
            result, out = run_deglare(base, moved, tmp)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertTrue(os.path.exists(os.path.join(out, "glare-left.png")))
            self.assertTrue(os.path.exists(os.path.join(out, "mosaic.png")))
            with open(os.path.join(out, "registration.json"), encoding="utf-8") as f:
                report = json.load(f)
            self.assertEqual(report["mode"], "deglare")
            self.assertEqual(report["images"]["other.png"]["status"], "ok")
            # the two blobs are in different places, so each photo shows the paper under the other's sheen
            self.assertEqual(report["glare_left_share"], 0.0)
            fused = np.asarray(Image.open(os.path.join(out, "mosaic.png")).convert("RGB")).astype(int)
            window = (slice(75, 85), slice(115, 125))                          # where the base photo had its blob
            self.assertLess(np.median(np.abs(fused[window] - textured_sheet().astype(int)[window])), 20)
            self.assertEqual(report["fused_photos"], 2)                          # the base and one photo

    def test_deglare_with_every_photo_rejected_says_only_the_base(self):
        base = textured_sheet()
        unrelated = np.random.default_rng(5).integers(0, 255, base.shape).astype(np.uint8)   # nothing to match
        with tempfile.TemporaryDirectory() as tmp:
            result, out = run_deglare(base, unrelated, tmp)
            stdout = result.stdout.decode("utf-8", "replace")
            self.assertEqual(result.returncode, 3, result.stderr.decode("utf-8", "replace"))
            self.assertIn("nothing fused: only the base", stdout)
            self.assertNotIn("glare in every photo", stdout)
            with open(os.path.join(out, "registration.json"), encoding="utf-8") as f:
                report = json.load(f)
            self.assertEqual(report["fused_photos"], 1)
            self.assertEqual(report["images"]["other.png"]["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
