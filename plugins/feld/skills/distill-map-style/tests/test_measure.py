"""Tests for measure.py. Run: python3 -m unittest discover -s tests (from the skill folder).

The test images are rendered here: a dark line of known width on white paper, either sharp
(whole pixels) or anti-aliased (drawn at 8x and shrunk with INTER_AREA, like a smooth edge in a
scan). For a Ruby reader: subprocess.run is Open3.capture3.
"""
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "measure.py")
HAS_CV = all(importlib.util.find_spec(name) for name in ("cv2", "skimage"))

SIZE = 600
INK = np.array([0x3C, 0x39, 0x55], dtype=np.float64)
PAPER = np.array([255, 255, 255], dtype=np.float64)


def render_line(path, width_mm, px_per_mm=12, angle_deg=0, aa=True):
    """White 600x600 image with a dark line (#3c3955), 40 mm long, through the centre."""
    if aa:
        k = 8                                                   # supersampling factor
        width, length = width_mm * px_per_mm * k, 40 * px_per_mm * k
        c = SIZE * k / 2
        centres = np.arange(SIZE * k, dtype=np.float32) + 0.5 - c          # pixel centres
        xs, ys = centres[None, :], centres[:, None]
        a = math.radians(angle_deg)
        across = -xs * math.sin(a) + ys * math.cos(a)
        along = xs * math.cos(a) + ys * math.sin(a)
        hi = ((np.abs(across) < width / 2) & (np.abs(along) < length / 2)).astype(np.float32)
        import cv2
        coverage = cv2.resize(hi, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    else:
        assert angle_deg == 0, "sharp lines are drawn horizontally"
        width = round(width_mm * px_per_mm)
        coverage = np.zeros((SIZE, SIZE))
        top, half = SIZE // 2 - width // 2, round(40 * px_per_mm / 2)
        coverage[top:top + width, SIZE // 2 - half:SIZE // 2 + half] = 1.0
    rgb = PAPER * (1 - coverage[..., None]) + INK * coverage[..., None]
    Image.fromarray(np.round(rgb).astype(np.uint8)).save(path)


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


def measure_stroke(width_mm, angle_deg=0, aa=True):
    """Render a line, run `measure.py stroke`, return the logged result."""
    with tempfile.TemporaryDirectory() as tmp:
        image, log = os.path.join(tmp, "line.png"), os.path.join(tmp, "out.json")
        render_line(image, width_mm, angle_deg=angle_deg, aa=aa)
        result = run(image, "stroke", "--px-per-mm", "12", "--darker-than", "0.5", "--json", log)
        if result.returncode != 0:
            raise AssertionError(f"measure.py failed ({result.returncode}): {result.stderr.strip()}")
        with open(log) as f:
            return json.load(f)[-1]


@unittest.skipUnless(HAS_CV, "needs opencv and scikit-image")
class StrokeWidthTest(unittest.TestCase):
    def test_aa_widths_within_005_mm(self):
        for w in (0.25, 0.30, 0.35, 0.5):
            got = measure_stroke(w)["width_mm"]
            self.assertLessEqual(abs(got - w), 0.05, f"{w} mm measured as {got} mm")

    def test_aa_diagonal_within_005_mm(self):
        for w in (0.25, 0.30, 0.35, 0.5):
            got = measure_stroke(w, angle_deg=30)["width_mm"]
            self.assertLessEqual(abs(got - w), 0.05, f"{w} mm at 30° measured as {got} mm")

    def test_sharp_even_and_odd_px(self):
        for px in (2, 3, 4, 6):
            got = measure_stroke(px / 12, aa=False)["width_px_q25_50_75"][1]
            self.assertLessEqual(abs(got - px), 0.5, f"{px} px measured as {got} px")

    def test_one_px_hairline_survives(self):
        got = measure_stroke(1 / 12, aa=False)["width_px_q25_50_75"][1]
        self.assertTrue(0.5 <= got <= 1.5, f"1 px hairline measured as {got} px")


@unittest.skipUnless(HAS_CV, "needs opencv and scikit-image")
class UsageErrorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.image = os.path.join(self.tmp.name, "blank.png")
        Image.new("RGB", (20, 20), "white").save(self.image)

    def tearDown(self):
        self.tmp.cleanup()

    def test_scale_without_points_is_usage_error(self):
        result = run(self.image, "scale", "--mm", "50")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("--points", result.stderr)

    def test_distance_without_px_per_mm_is_usage_error(self):
        result = run(self.image, "distance", "--points", "0,0 10,0")
        self.assertEqual(result.returncode, 2, result.stderr)


if __name__ == "__main__":
    unittest.main()
