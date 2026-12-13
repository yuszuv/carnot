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
cv2 = importlib.import_module("cv2") if HAS_CV else None

SIZE = 600
INK = np.array([0x3C, 0x39, 0x55], dtype=np.float64)
PAPER = np.array([255, 255, 255], dtype=np.float64)


def render_line(path, width_mm, px_per_mm=12, angle_deg=0, aa=True, fill=None, gap_px=None, blur=0.0, sharpen=0.0):
    """White 600x600 image with a dark line (#3c3955), 40 mm long, through the centre.

    fill: RGB of an area that borders the line on one side; gap_px: a second line of the same
    width, parallel at this gap; blur: Gaussian sigma in px over the whole image (a soft photo);
    sharpen: unsharp-mask amount (sigma 1 px) after the blur, as phone cameras do — it darkens
    the core below the ink.
    """
    if aa:
        k = 8                                                  # supersampling factor
        w, length = width_mm * px_per_mm, 40 * px_per_mm
        centres = (np.arange(SIZE * k, dtype=np.float32) + 0.5) / k - SIZE / 2   # pixel centres in px
        xs, ys = centres[None, :], centres[:, None]
        a = math.radians(angle_deg)
        across = -xs * math.sin(a) + ys * math.cos(a)
        along = np.abs(xs * math.cos(a) + ys * math.sin(a)) < length / 2

        def band(lo, hi, bounded=True):                         # share of each pixel with lo <= across < hi
            hit = (across >= lo) & (across < hi) & (along if bounded else True)
            return cv2.resize(hit.astype(np.float32), (SIZE, SIZE), interpolation=cv2.INTER_AREA)
        coverage = band(-w / 2, w / 2)
        if gap_px is not None:
            coverage = np.clip(coverage + band(w / 2 + gap_px, 3 * w / 2 + gap_px), 0, 1)
        side = band(w / 2, np.inf, bounded=False) if fill is not None else np.zeros((SIZE, SIZE))
    else:
        assert angle_deg == 0 and fill is None and gap_px is None, "sharp lines are single and horizontal"
        width = round(width_mm * px_per_mm)
        coverage, side = np.zeros((SIZE, SIZE)), np.zeros((SIZE, SIZE))
        top, half = SIZE // 2 - width // 2, round(40 * px_per_mm / 2)
        coverage[top:top + width, SIZE // 2 - half:SIZE // 2 + half] = 1.0
    ground = PAPER * (1 - side[..., None]) + np.asarray(fill if fill is not None else PAPER, float) * side[..., None]
    rgb = ground * (1 - coverage[..., None]) + INK * coverage[..., None]
    if blur:
        rgb = cv2.GaussianBlur(rgb, (0, 0), blur)
    if sharpen:
        rgb = rgb + sharpen * (rgb - cv2.GaussianBlur(rgb, (0, 0), 1.0))
    Image.fromarray(np.round(np.clip(rgb, 0, 255)).astype(np.uint8)).save(path)


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, encoding="utf-8")


def measure_stroke(width_mm, angle_deg=0, aa=True, px_per_mm=12, options=("--darker-than", "0.5"), **look):
    """Render a line, run `measure.py stroke`, return the logged result."""
    with tempfile.TemporaryDirectory() as tmp:
        image, log = os.path.join(tmp, "line.png"), os.path.join(tmp, "out.json")
        render_line(image, width_mm, px_per_mm=px_per_mm, angle_deg=angle_deg, aa=aa, **look)
        result = run(image, "stroke", "--px-per-mm", str(px_per_mm), *options, "--json", log)
        if result.returncode != 0:
            raise AssertionError(f"measure.py failed ({result.returncode}): {result.stderr.strip()}")
        with open(log, encoding="utf-8") as f:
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

    def test_line_bordering_a_fill(self):
        for name, fill in (("yellow road fill", (245, 215, 66)), ("blue water", (150, 190, 230))):
            for options in (("--darker-than", "0.5"), ("--color", "#3c3955", "--tolerance", "0.15")):
                got = measure_stroke(0.25, angle_deg=17, fill=fill, options=options)["width_mm"]
                self.assertLessEqual(abs(got - 0.25), 0.05, f"0.25 mm beside {name} ({options[0]}) measured as {got} mm")

    def test_parallel_neighbour_at_2px_gap(self):
        got = measure_stroke(0.25, gap_px=2)["width_mm"]
        self.assertLessEqual(abs(got - 0.25), 0.05, f"0.25 mm with a neighbour 2 px away measured as {got} mm")

    def test_blurred_line_with_known_ink(self):
        soft = dict(px_per_mm=8, angle_deg=17, blur=1.0)
        known = measure_stroke(0.25, options=("--darker-than", "0.8", "--ink", "#3c3955"), **soft)
        self.assertLessEqual(abs(known["width_mm"] - 0.25), 0.05, f"blurred 0.25 mm with --ink measured as {known['width_mm']} mm")
        self.assertFalse(known["width_is_upper_bound"])
        guessed = measure_stroke(0.25, options=("--darker-than", "0.8"), **soft)
        self.assertTrue(guessed["width_is_upper_bound"], "ink from the centre line on a thin stroke is only an upper bound")
        self.assertGreaterEqual(guessed["width_mm"], 0.25 - 0.01)

    def test_ink_reference_lighter_than_the_core(self):
        # a palette centroid that took in anti-aliased pixels: 20 % of the way from ink to paper
        ink = "#" + "".join(f"{round(v):02x}" for v in INK + 0.2 * (PAPER - INK))
        for w in (0.25, 0.5):
            got = measure_stroke(w, angle_deg=17, options=("--darker-than", "0.5", "--ink", ink))["width_mm"]
            self.assertLessEqual(abs(got - w), 0.05, f"{w} mm with --ink {ink} measured as {got} mm")

    def test_sharpened_core_darker_than_ink(self):
        for w, ppm in ((0.25, 12), (0.5, 8)):
            got = measure_stroke(w, px_per_mm=ppm, angle_deg=17, blur=0.8, sharpen=2.0,
                                 options=("--darker-than", "0.8", "--ink", "#3c3955"))["width_mm"]
            self.assertLessEqual(abs(got - w), 0.05, f"sharpened {w} mm at {ppm} px/mm measured as {got} mm")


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

    def test_bad_ink_is_usage_error(self):
        result = run(self.image, "stroke", "--ink", "#zzzzzz")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("--ink", result.stderr)


if __name__ == "__main__":
    unittest.main()
