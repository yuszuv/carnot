"""Tests for the paper detection in enhance.py. Run: python3 -m unittest discover -s tests

The test images are rendered here (400 x 400): white or gradient-lit paper with a coloured area
that must not be taken for paper. For a Ruby reader: subprocess.run is Open3.capture3.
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
SCRIPTS = os.path.join(HERE, "..", "scripts")
SCRIPT = os.path.join(SCRIPTS, "enhance.py")
HAS_CV = importlib.util.find_spec("cv2") is not None
sys.path.insert(0, SCRIPTS)
from colorspace import srgb_to_oklab  # noqa: E402

if HAS_CV:
    import enhance  # noqa: E402

SIZE = 400


def image(paper, area=None, colour=None, noise=0, seed=1):
    """paper: RGB triple or an (H, W, 3) array; area: (y0, y1, x0, x1) filled with colour."""
    img = np.empty((SIZE, SIZE, 3), np.float64)
    img[:] = paper
    region = np.zeros((SIZE, SIZE), bool)
    if area is not None:
        y0, y1, x0, x1 = area
        img[y0:y1, x0:x1] = colour
        region[y0:y1, x0:x1] = True
    if noise:
        img += np.random.default_rng(seed).integers(-noise, noise + 1, img.shape)
    return np.clip(img, 0, 255).round().astype(np.uint8), region


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, encoding="utf-8")


def oklab(rgb):
    return srgb_to_oklab(np.asarray(rgb, np.float64) / 255.0)


@unittest.skipUnless(HAS_CV, "needs opencv")
class PaperMaskTest(unittest.TestCase):
    def test_noisy_white_paper_beats_yellow(self):
        img, yellow = image((250, 250, 250), (0, SIZE, 0, 160), (240, 220, 120), noise=4)   # 40 % yellow
        m = enhance.paper_mask(img)
        self.assertLess(m[yellow].mean(), 0.01)
        self.assertGreater(m[~yellow].mean(), 0.5)

    def test_pure_255_paper_found(self):
        img, tint = image((255, 255, 255), (100, 300, 100, 300), (200, 200, 230))
        m = enhance.paper_mask(img)
        self.assertGreater(m[~tint].mean(), 0.5)
        self.assertLess(m[tint].mean(), 0.01)

    def test_gradient_lit_paper_with_flatten(self):
        # light from the right: paper 205 on the left, 250 on the right; a pale yellow patch on the
        # dim side is brighter than the paper around it
        ramp = np.linspace(205, 250, SIZE)[None, :, None].repeat(SIZE, 0).repeat(3, 2)
        img, yellow = image(ramp, (120, 280, 30, 130), (255, 245, 180), noise=3)
        m = enhance.paper_mask(img)
        self.assertLess(m[yellow].mean(), 0.01)
        dim = np.zeros_like(yellow)
        dim[:, :SIZE // 4] = True
        self.assertGreater(m[dim & ~yellow].mean(), 0.5)                # the dim paper is paper too
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in.png")
            Image.fromarray(img).save(src)
            result = run(src, "--out", tmp, "--flatten")
            self.assertEqual(result.returncode, 0, result.stderr)
            meas = np.asarray(Image.open(os.path.join(tmp, "measure.png")).convert("RGB"))
        left = oklab(np.median(meas[:40, :40].reshape(-1, 3), axis=0))
        right = oklab(np.median(meas[:40, -40:].reshape(-1, 3), axis=0))
        self.assertLess(abs(left[0] - right[0]), 0.02)              # flattened: paper is even
        self.assertGreater(oklab(np.median(meas[yellow], axis=0))[2], 0.05)   # yellow stays yellow

    def test_side_lit_pale_fill_stays_out(self):
        # white paper, light 0.6 -> 1 from left to right, a large fill only 5-8 % darker than the
        # paper, ink lines across everything: the fill must not be taken for dimmer paper
        light = np.linspace(0.6, 1.0, SIZE)[None, :, None]
        ink = np.zeros((SIZE, SIZE), bool)
        ink[20::40] = ink[21::40] = True
        ink[:, 20::40] = ink[:, 21::40] = True
        for fill in ((220, 230, 240), (225, 225, 225)):
            with self.subTest(fill=fill):
                img, region = image((246, 245, 242), (60, 340, 60, 340), fill)
                img = img * light
                img[ink] = (40, 40, 40)
                img = np.clip(img + np.random.default_rng(2).normal(0, 3, img.shape), 0, 255).astype(np.uint8)
                m = enhance.paper_mask(img)
                self.assertLess(m[region & ~ink].mean(), 0.01)
                self.assertGreater(m[~region & ~ink].mean(), 0.5)

    @staticmethod
    def lights():
        """Light falling from right to left: a plane, a lamp beside the sheet (inverse square, at
        1.5 and 2.5 sheet widths) and a plane with strong vignetting."""
        yy, xx = np.mgrid[0:SIZE, 0:SIZE] / SIZE
        plane = np.linspace(0.6, 1.0, SIZE)[None, :].repeat(SIZE, 0)
        out = {"plane": plane, "vignette 0.2": plane * (1 - 0.2 * ((yy - 0.5) ** 2 + (xx - 0.5) ** 2) / 0.5)}
        for d in (1.5, 2.5):
            lamp = 1 / ((xx - 1 - d) ** 2 + (yy - 0.5) ** 2)
            out[f"lamp {d}"] = lamp / lamp.max()
        return out

    @staticmethod
    def river_scene(light, fill_area, fill):
        # white paper, ink lines every 40 px, a river 5 % wide across the whole sheet at x 150-170
        ink = np.zeros((SIZE, SIZE), bool)
        ink[20::40] = ink[21::40] = True
        ink[:, 20::40] = ink[:, 21::40] = True
        img, region = image((246, 245, 242), fill_area, fill)
        river = np.zeros_like(region)
        river[:, 150:170] = True
        img[river] = (170, 200, 230)
        img = img * light[..., None]
        img[ink] = (40, 40, 40)
        img = np.clip(img + np.random.default_rng(5).normal(0, 3, img.shape), 0, 255).astype(np.uint8)
        return enhance.paper_mask(img), region, river, ink

    def test_side_lit_paper_beyond_a_river(self):
        # the dim paper beyond the river is still paper; the river and a pale grey fill on the dim
        # side are not, however the light falls
        for name, light in self.lights().items():
            with self.subTest(light=name):
                m, fill, river, ink = self.river_scene(light, (100, 300, 40, 110), (225, 225, 225))
                dim = ~fill & ~ink
                dim[:, 150:] = False
                self.assertGreater(m[dim].mean(), 0.5)
                self.assertLess(m[fill & ~ink].mean(), 0.01)
                self.assertLess(m[river & ~ink].mean(), 0.01)

    def test_grey_fill_beyond_a_river_stays_out(self):
        # beyond the river there is no paper at all, only a neutral grey fill with paper-like hue
        for name, light in self.lights().items():
            with self.subTest(light=name):
                m, fill, _river, ink = self.river_scene(light, (0, SIZE, 0, 150), (225, 225, 225))
                self.assertLess(m[fill & ~ink].mean(), 0.01)

    def test_clean_scan_white_beats_large_pale_fill(self):
        # a clean scan: paper clipped to 255 with ink lines on it, a pale fill over 60 % of the
        # sheet. The white with print on it is the paper, not the larger fill — also when the
        # print is a coloured line rather than black
        ink = np.zeros((SIZE, SIZE), bool)
        ink[20::40] = ink[21::40] = True
        ink[:, 20::40] = ink[:, 21::40] = True
        for fill, colour in (((215, 235, 195), (40, 40, 40)), ((250, 245, 205), (40, 40, 40)),
                             ((215, 235, 195), (150, 90, 50))):
            with self.subTest(fill=fill, ink=colour):
                img, region = image((255, 255, 255), (0, SIZE, 0, 240), fill)
                img[ink] = colour
                img = np.clip(img + np.random.default_rng(6).normal(0, 1.5, img.shape), 0, 255).astype(np.uint8)
                m = enhance.paper_mask(img)
                self.assertGreater(m[~region & ~ink].mean(), 0.5)
                self.assertLess(m[region & ~ink].mean(), 0.01)

    def test_cream_paper_with_glare(self):
        # cream paper, a pink wash and a clipped glare spot of about 2 % of the image: the glare has
        # no colour to give, so the paper's colour must come from the unclipped paper
        img, wash = image((232, 220, 184), (40, 160, 40, 220), (225, 200, 185))
        yy, xx = np.mgrid[0:SIZE, 0:SIZE]
        glow = 510 * np.exp(-((yy - 290) ** 2 + (xx - 290) ** 2) / (2 * 14 ** 2))
        img = np.clip(img + glow[..., None] + np.random.default_rng(3).normal(0, 3, img.shape), 0, 255).astype(np.uint8)
        glare = glow > 60
        self.assertGreater(glare.mean(), 0.01)
        m = enhance.paper_mask(img)
        self.assertGreater(m[~wash & ~glare].mean(), 0.5)
        self.assertLess(m[glare].mean(), 0.01)
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in.png")
            Image.fromarray(img).save(src)
            result = run(src, "--out", tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            meas = np.asarray(Image.open(os.path.join(tmp, "measure.png")).convert("RGB"))
        paper = oklab(np.median(meas[200:240, 20:200].reshape(-1, 3), axis=0))
        self.assertLess(np.hypot(paper[1], paper[2]), 0.01, paper)     # the cream is balanced away

    def test_cream_sheet_on_clipped_border(self):
        # a scan of a cream sheet on a clipped white lid: the lid is not the paper
        img = np.full((SIZE, SIZE, 3), 255.0)
        img[30:-30, 30:-30] = (232, 220, 184)
        img[100:200, 100:250] = (225, 200, 185)
        img = np.clip(img + np.random.default_rng(4).normal(0, 1.5, img.shape), 0, 255).astype(np.uint8)
        sheet = np.zeros((SIZE, SIZE), bool)
        sheet[30:-30, 30:-30] = True
        wash = np.zeros_like(sheet)
        wash[100:200, 100:250] = True
        m = enhance.paper_mask(img)
        self.assertGreater(m[sheet & ~wash].mean(), 0.5)
        self.assertLess(m[~sheet].mean(), 0.01)


@unittest.skipUnless(HAS_CV, "needs opencv")
class CliTest(unittest.TestCase):
    def test_cli_white_paper_no_cast(self):
        img, tint = image((255, 255, 255), (100, 300, 100, 300), (200, 200, 230))
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in.png")
            Image.fromarray(img).save(src)
            result = run(src, "--out", tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(os.path.join(tmp, "balance.json"), encoding="utf-8") as fh:
                factors = np.array(json.load(fh)["channel_factors_linear"], np.float64)
            meas = np.asarray(Image.open(os.path.join(tmp, "measure.png")).convert("RGB"))
        self.assertTrue(np.all(np.isfinite(factors)), factors)
        self.assertLess(factors.max() / factors.min() - 1, 0.01, factors)
        self.assertLess(oklab(np.median(meas[tint], axis=0))[2], -0.02)   # the tint keeps its blue

    def test_cli_flatten_keeps_tint_far_from_paper(self):
        # 60 % pale yellow: its far side lies more than a fifth of the image away from any paper.
        # The light field there must come from the nearest paper, not drop to 0 (brightness doubled).
        img, _ = image((246, 245, 242), (0, SIZE, 0, 240), (250, 240, 190), noise=3)
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in.png")
            Image.fromarray(img).save(src)
            result = run(src, "--out", tmp, "--flatten")
            self.assertEqual(result.returncode, 0, result.stderr)
            meas = np.asarray(Image.open(os.path.join(tmp, "measure.png")).convert("RGB"))
        far = oklab(np.median(meas[:, :40].reshape(-1, 3), axis=0))     # the yellow farthest from paper
        near = oklab(np.median(meas[:, 200:230].reshape(-1, 3), axis=0))
        self.assertGreater(far[2], 0.04, far)                           # stays yellow
        self.assertLess(abs(far[0] - near[0]), 0.01, (far, near))       # and as light as near the paper

    def test_cli_tungsten_lit_paper_accepted(self):
        # yellowed paper under warm light (OKLCH chroma about 0.1) is still paper
        img, _ = image((240, 200, 130), (100, 300, 100, 300), (150, 120, 90), noise=2)
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in.png")
            Image.fromarray(img).save(src)
            result = run(src, "--out", tmp)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_cli_no_paper_fails(self):
        img, _ = image((200, 30, 30))
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "in.png")
            Image.fromarray(img).save(src)
            result = run(src, "--out", tmp)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("--paper", result.stderr)


if __name__ == "__main__":
    unittest.main()
