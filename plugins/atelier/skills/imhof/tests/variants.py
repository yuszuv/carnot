#!/usr/bin/env python3
"""Synthetic variants of the test photos: faded print and glare. Test helper for synthetic_check.py.

Needs: Python 3, numpy, Pillow.

    python3 tests/variants.py --write-faded evals/faded-photo-restore/files

  bleach(path_in, path_out)             the photo as if its print had faded: restore_colors.fade with FADE per
                                        ink on the paper tone PAPER (yellow and magenta gone most, black least).
  add_glare(path_in, path_out, centres, radius)
                                        soft reflections: the photo blended towards a near-white grey, with weight
                                        1 at each centre falling off as a Gaussian. centres are (x, y) as fractions
                                        of the image; radius is the Gaussian sigma as a fraction of the long edge.
  --write-faded DIR                     writes the three bleached photos of evals/synthetic-phone-photos/files/
                                        into DIR (JPEG quality 90). They are committed: a synthetic fixture.

For a Ruby reader: `np.exp(-d2 / ...)` works on a whole array at once, like `map` over every pixel;
`weight[..., None]` adds a trailing axis of size 1 so a (h, w) weight multiplies an (h, w, 3) image.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, "scripts"))
from restore_colors import fade  # noqa: E402

FADE = {"c": 0.8, "m": 0.55, "y": 0.35, "k": 0.9}
PAPER = "#efe3c4"
GLARE_LEVEL = 250          # the sheen at its centre: V ≈ 250, almost but not quite clipped
PHOTOS = ("overall.jpg", "close-northwest.jpg", "close-southeast.jpg")
SOURCE = os.path.join(SKILL, "evals", "synthetic-phone-photos", "files")
QUALITY = 90


def bleach(path_in: str, path_out: str) -> None:
    rgb = np.asarray(Image.open(path_in).convert("RGB"), dtype=np.float64) / 255.0
    faded = fade(rgb, FADE, PAPER)
    Image.fromarray((faded * 255).round().astype(np.uint8)).save(path_out, quality=QUALITY)


def add_glare(path_in: str, path_out: str, centres: list, radius: float) -> None:
    """Blend the photo towards a grey of GLARE_LEVEL, weight 1 at each centre, Gaussian with sigma radius."""
    rgb = np.asarray(Image.open(path_in).convert("RGB"), dtype=np.float64)
    h, w = rgb.shape[:2]
    sigma = radius * max(h, w)
    y, x = np.mgrid[0:h, 0:w]
    weight = np.zeros((h, w))
    for cx, cy in centres:
        weight = np.maximum(weight, np.exp(-((x - cx * w) ** 2 + (y - cy * h) ** 2) / (2 * sigma ** 2)))
    out = rgb * (1 - weight[..., None]) + GLARE_LEVEL * weight[..., None]
    Image.fromarray(out.round().astype(np.uint8)).save(path_out, quality=QUALITY)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write-faded", metavar="DIR", required=True, help="write the bleached photos into DIR")
    args = parser.parse_args()
    os.makedirs(args.write_faded, exist_ok=True)
    for name in PHOTOS:
        bleach(os.path.join(SOURCE, name), os.path.join(args.write_faded, name))
        print(f"→ {os.path.join(args.write_faded, name)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows pipe defaults to cp1252, which has no "→"
    main()
