"""Tests for the corner ordering and CLI checks in rectify.py. Run: python3 -m unittest discover -s tests

For a Ruby reader: subprocess.run is Open3.capture3.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
SCRIPT = os.path.join(SCRIPTS, "rectify.py")
HAS_CV = importlib.util.find_spec("cv2") is not None
sys.path.insert(0, SCRIPTS)

if HAS_CV:
    import rectify  # noqa: E402


def shoelace(q):
    """Signed polygon area; positive for clockwise in image coordinates (y down)."""
    x, y = np.asarray(q, dtype=np.float64).T
    return float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


@unittest.skipUnless(HAS_CV, "needs opencv")
class OrderTest(unittest.TestCase):
    def test_shuffled_rectangle(self):
        q = rectify.order([(900, 100), (100, 700), (100, 100), (900, 700)])
        self.assertEqual(q.dtype, np.float32)
        self.assertEqual(q.tolist(), [[100, 100], [900, 100], [900, 700], [100, 700]])

    def test_diamond_has_four_distinct_corners(self):
        q = rectify.order([(500, 100), (900, 500), (500, 900), (100, 500)])
        self.assertEqual(len({tuple(p) for p in q}), 4)
        self.assertEqual(abs(shoelace(q)), 320000)

    def test_diamond_is_clockwise_from_the_top(self):
        q = rectify.order([(100, 500), (500, 900), (900, 500), (500, 100)])
        self.assertEqual(q.tolist(), [[500, 100], [900, 500], [500, 900], [100, 500]])
        self.assertGreater(shoelace(q), 0)

    def test_every_input_order_and_rotation_gives_clockwise_from_top_left(self):
        import itertools
        base = np.array([[300, 200], [1100, 200], [1100, 800], [300, 800]], dtype=np.float64)
        centre = base.mean(0)
        for deg in range(0, 360, 15):
            a = np.radians(deg)
            rot = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
            pts = (base - centre) @ rot.T + centre
            for perm in itertools.permutations(range(4)):
                q = rectify.order(pts[list(perm)])
                self.assertGreater(shoelace(q), 0, (deg, perm))
                self.assertEqual(len({tuple(p) for p in q}), 4, (deg, perm))
                self.assertEqual(int(np.argmin(q.sum(1))), 0, (deg, perm))


@unittest.skipUnless(HAS_CV, "needs opencv")
class CliTest(unittest.TestCase):
    def test_px_per_mm_without_mm_is_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "photo.png")
            Image.fromarray(np.full((200, 300, 3), 255, np.uint8)).save(src)
            r = subprocess.run([sys.executable, SCRIPT, src, "--out", os.path.join(tmp, "out"),
                                "--corners", "10,10 290,10 290,190 10,190", "--px-per-mm", "8"],
                               capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--mm", r.stderr)

    def run_cli(self, *extra):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "photo.png")
            Image.fromarray(np.full((200, 300, 3), 255, np.uint8)).save(src)
            return subprocess.run([sys.executable, SCRIPT, src, "--out", os.path.join(tmp, "out"),
                                   "--corners", "10,10 290,10 290,190 10,190", *extra],
                                  capture_output=True, encoding="utf-8")

    def test_zero_px_per_mm_is_usage_error(self):
        r = self.run_cli("--mm", "297x210", "--px-per-mm", "0")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--px-per-mm", r.stderr)

    def test_zero_px_per_mm_without_mm_is_usage_error(self):
        r = self.run_cli("--px-per-mm", "0")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--mm", r.stderr)

    def test_negative_px_per_mm_is_usage_error(self):
        r = self.run_cli("--mm", "297x210", "--px-per-mm", "-8")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--px-per-mm", r.stderr)

    def test_zero_or_negative_mm_is_usage_error(self):
        for value in ("0x210", "297x0", "-297x210"):
            with self.subTest(mm=value):
                r = self.run_cli("--mm", value)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("--mm", r.stderr)


if __name__ == "__main__":
    unittest.main()
