"""The checked-in faded photos still match what variants.py makes of the synthetic photos.

evals/faded-photo-restore/files/ holds JPGs that make synthetic and the eval scenario rely on. If FADE, PAPER or
fade() change without the files being rewritten, the checks would run against a different fade than they name.
This test regenerates the three photos into a temporary folder and compares them pixel by pixel (ΔE_OK).
The map colours carry no cyan, so a change to the cyan factor cannot show here.

Run: python3 -m unittest tests.test_variants_drift

For a Ruby reader: `np.linalg.norm(a - b, axis=-1)` is the length of every pixel's difference vector at once.
"""
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import variants  # noqa: E402
from colorspace import srgb_to_oklab  # noqa: E402

CHECKED_IN = os.path.join(HERE, "..", "evals", "faded-photo-restore", "files")
LIMIT = 0.003       # median ΔE_OK per photo; the output is deterministic (drift 0.0000), this leaves room for
                    # JPEG decoder differences and still catches a 0.15 change of the m or y factor


def lab(path: str) -> np.ndarray:
    return srgb_to_oklab(np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0)


class VariantsDriftTest(unittest.TestCase):
    def test_faded_fixtures_match_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in variants.PHOTOS:
                with self.subTest(photo=name):
                    fresh = os.path.join(tmp, name)
                    variants.bleach(os.path.join(variants.SOURCE, name), fresh)
                    drift = np.median(np.linalg.norm(lab(fresh) - lab(os.path.join(CHECKED_IN, name)), axis=-1))
                    self.assertLessEqual(drift, LIMIT, f"{name}: median ΔE_OK {drift:.4f}; rewrite the fixtures with "
                                                       "python3 tests/variants.py --write-faded evals/faded-photo-restore/files")


if __name__ == "__main__":
    unittest.main()
