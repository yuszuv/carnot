"""Tests for compare_variants.py: variants side by side in the same crop, differences from the first in red.

Run: python3 -m unittest discover -s tests

The images are drawn by the tests: a flat grey sheet, the second variant with one changed square.

For a Ruby reader: `subprocess.run` is `Open3.capture3`; `np.all(a == b, axis=-1)` is an element-wise `==`
over the colour channels, then "all three equal" per pixel; `sheet[y0:y1, x0:x1]` is a slice of rows and columns.
"""
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "compare_variants.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import compare_variants  # noqa: E402

W, H = 80, 60
RED = (255, 0, 0)


def grey_sheet() -> np.ndarray:
    return np.full((H, W, 3), 120, np.uint8)


def save(array: np.ndarray, folder: str, name: str) -> str:
    path = os.path.join(folder, name)
    Image.fromarray(array).save(path)
    return path


def image_size(path: str) -> tuple:
    with Image.open(path) as image:
        return image.size


def read_rgb(path: str) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8")


class ParseBoxTest(unittest.TestCase):
    def test_parse_box_fractions_and_pixels(self):
        self.assertEqual(compare_variants.parse_box("0.25,0.5,0.5,0.25", (80, 60)), (20, 30, 40, 15))
        self.assertEqual(compare_variants.parse_box("10,5,30,20", (80, 60)), (10, 5, 30, 20))
        self.assertEqual(compare_variants.parse_box("0,0,1,1", (80, 60)), (0, 0, 80, 60))

    def test_a_box_outside_the_image_or_without_area_is_refused(self):
        for text in ("70,0,30,20", "0,0,0,10", "10,10,5", "a,b,c,d", "0.9,0,0.2,0.5"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                compare_variants.parse_box(text, (80, 60))


class LabelFontTest(unittest.TestCase):
    def test_label_font_scales_with_tile(self):
        self.assertEqual(compare_variants.label_size(100), 14)          # small tiles: the minimum
        self.assertEqual(compare_variants.label_size(560), 14)
        self.assertEqual(compare_variants.label_size(2000), 50)         # 2.5 % of the tile height
        self.assertEqual(compare_variants.label_size(4000), 100)

    def test_label_head_grows_with_tile(self):
        if not isinstance(compare_variants.font(20), ImageFont.FreeTypeFont):
            self.skipTest("no TrueType font found")
        def head(tile_h):
            tile = Image.new("RGB", (400, tile_h), "white")
            sheet = compare_variants.build_sheet([("Plain", tile), ("Halo", tile)], 2)
            return sheet.height - tile_h - 2 * compare_variants.PAD      # one row: what is not tile or padding
        self.assertGreater(head(2000), 2 * head(200))


class DiffMaskTest(unittest.TestCase):
    def test_the_largest_channel_difference_decides_and_the_threshold_is_inclusive(self):
        a = np.zeros((1, 3, 3), np.uint8)
        b = a.copy()
        b[0, 0] = (24, 0, 0)     # exactly the threshold
        b[0, 1] = (0, 0, 23)     # just below
        b[0, 2] = (0, 255, 0)
        self.assertEqual(compare_variants.diff_mask(a, b, 24).tolist(), [[True, False, True]])

    def test_no_wrap_around_with_uint8(self):
        a = np.full((1, 1, 3), 250, np.uint8)
        b = np.full((1, 1, 3), 5, np.uint8)
        self.assertTrue(compare_variants.diff_mask(a, b, 24)[0, 0])


class CommandLineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        first = grey_sheet()
        second = grey_sheet()
        second[20:30, 40:55] = (200, 120, 60)       # the one changed square: 10 rows x 15 columns
        self.first = save(first, self.tmp.name, "a.png")
        self.second = save(second, self.tmp.name, "b.png")
        self.out = os.path.join(self.tmp.name, "compare.png")

    def test_mark_colours_only_changed_pixels(self):
        result = run("A=" + self.first, "B=" + self.second, "--box", "0,0,80,60", "--mark", "--out", self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = read_rgb(self.out)
        red = np.all(sheet == RED, axis=-1)
        rows, cols = np.nonzero(red)
        self.assertEqual(red.sum(), 10 * 15)
        # all red pixels lie in the second tile (right half) and form exactly the changed square
        self.assertGreater(cols.min(), sheet.shape[1] // 2)
        self.assertEqual((rows.max() - rows.min() + 1, cols.max() - cols.min() + 1), (10, 15))
        left_tile = sheet[:, :sheet.shape[1] // 2]
        self.assertFalse(np.all(left_tile == RED, axis=-1).any())

    def test_without_mark_nothing_is_red(self):
        result = run("A=" + self.first, "B=" + self.second, "--box", "0,0,80,60", "--out", self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = read_rgb(self.out)
        self.assertFalse(np.all(sheet == RED, axis=-1).any())
        self.assertIn("compare.png", result.stdout)

    def test_zoom_keeps_hard_pixel_edges_and_cols_wraps_the_tiles(self):
        flat = os.path.join(self.tmp.name, "flat.png")
        run_args = ("A=" + self.first, "B=" + self.second, "C=" + self.second)
        one_row = run(*run_args, "--box", "40,20,15,10", "--mark", "--out", self.out)
        self.assertEqual(one_row.returncode, 0, one_row.stderr)
        row_size = image_size(self.out)
        zoomed = run(*run_args, "--box", "40,20,15,10", "--mark", "--zoom", "3", "--cols", "2", "--out", flat)
        self.assertEqual(zoomed.returncode, 0, zoomed.stderr)
        sheet = read_rgb(flat)
        # the whole 15 x 10 crop of B and C is the changed square: 45 x 30 pixels of pure red per tile, no blur
        self.assertEqual(np.all(sheet == RED, axis=-1).sum(), 2 * 45 * 30)
        self.assertGreater(image_size(flat)[1], row_size[1])       # two rows instead of one

    def test_size_mismatch_exits_2(self):
        small = save(np.full((H, W - 10, 3), 120, np.uint8), self.tmp.name, "small.png")
        result = run("A=" + self.first, "B=" + small, "--box", "0,0,0.5,0.5", "--out", self.out)
        self.assertEqual(result.returncode, 2)
        self.assertIn("variants differ in size", result.stderr)
        self.assertFalse(os.path.exists(self.out))

    def test_bad_input_exits_2(self):
        for args in (("A=" + self.first, "--box", "70,0,30,20"),           # box outside the image
                     ("A=" + self.first, "--box", "0,0,1,1", "--zoom", "0"),
                     (self.first, "--box", "0,0,1,1"),                      # no label
                     ("A=" + os.path.join(self.tmp.name, "missing.png"), "--box", "0,0,1,1")):
            with self.subTest(args=args):
                result = run(*args, "--out", self.out)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertTrue(result.stderr.strip())


if __name__ == "__main__":
    unittest.main()
