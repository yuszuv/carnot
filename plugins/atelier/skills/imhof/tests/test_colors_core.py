"""Tests for colors.py --core: a rectangle that reaches over the image edge is cut, one outside is an error.

Run: python3 -m unittest discover -s tests

The image is drawn by the test: a paper sheet with a little noise and a red square at (40, 20), 20 x 20 px.
For a Ruby reader: subprocess.run is Open3.capture3; `img[y0:y1, x0:x1] = c` paints a block of rows and columns.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "colors.py")
HAS_CV = importlib.util.find_spec("cv2") is not None
W, H = 100, 60


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8")


@unittest.skipUnless(HAS_CV, "colors.py needs OpenCV")
class CoreClipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        image = np.full((H, W, 3), 240, np.uint8)
        image[20:40, 40:60] = (200, 30, 30)
        image = (image + np.random.default_rng(0).integers(0, 3, image.shape)).astype(np.uint8)   # a flat image has no calm pixels
        self.image = os.path.join(self.tmp.name, "measure.png")
        Image.fromarray(image).save(self.image)
        self.out = os.path.join(self.tmp.name, "out")

    def test_core_outside_image_is_a_clear_error(self):
        for rect in ("200,10,20,20", "-30,10,20,20", "10,70,20,20", "10,10,0,5"):
            with self.subTest(rect=rect):
                result = run(self.image, "--out", self.out, "--k", "2", "--core", f"title={rect}")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("core 'title' lies outside the image", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_core_over_the_edge_is_cut_to_the_image(self):
        result = run(self.image, "--out", self.out, "--k", "2", "--core", "mark=50,30,200,200")
        self.assertEqual(result.returncode, 0, result.stderr)
        with open(os.path.join(self.out, "colors.json"), encoding="utf-8") as f:
            sample = json.load(f)["samples"][0]
        self.assertEqual(sample["xywh"], [50, 30, W - 50, H - 30])      # what was measured, not what was asked
        red, green = int(sample["hex"][1:3], 16), int(sample["hex"][3:5], 16)
        self.assertGreater(red, green + 100)                            # the most chromatic pixels: the red square


if __name__ == "__main__":
    unittest.main()
