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


def render_line(path, width_mm, px_per_mm=12, angle_deg=0, aa=True, fill=None, gap_px=None, blur=0.0, sharpen=0.0,
                tint=None, bar=False):
    """White 600x600 image with a dark line (#3c3955), 40 mm long, through the centre.

    fill: RGB of an area that borders the line on one side; gap_px: a second line of the same
    width, parallel at this gap; blur: Gaussian sigma in px over the whole image (a soft photo);
    sharpen: unsharp-mask amount (sigma 1 px) after the blur, as phone cameras do — it darkens
    the core below the ink; tint: (RGB, px) a tint band on one side that ends px behind the
    line's edge, paper beyond; bar: a 12 px thick bar of the same ink, away from the line (the
    darkest ink of the area, which a blurred thin line does not reach).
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
        if tint is not None:
            side = band(w / 2, w / 2 + tint[1], bounded=False)
            fill = tint[0]
    else:
        assert angle_deg == 0 and fill is None and gap_px is None, "sharp lines are single and horizontal"
        width = round(width_mm * px_per_mm)
        coverage, side = np.zeros((SIZE, SIZE)), np.zeros((SIZE, SIZE))
        top, half = SIZE // 2 - width // 2, round(40 * px_per_mm / 2)
        coverage[top:top + width, SIZE // 2 - half:SIZE // 2 + half] = 1.0
    ground = PAPER * (1 - side[..., None]) + np.asarray(fill if fill is not None else PAPER, float) * side[..., None]
    if bar:
        coverage[100:112, 100:200] = 1.0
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
        guessed = measure_stroke(0.25, options=("--darker-than", "0.8"), bar=True, **soft)
        self.assertTrue(guessed["width_is_upper_bound"], "ink from the centre line on a thin stroke is only an upper bound")
        self.assertGreaterEqual(guessed["width_mm"], 0.25 - 0.01)

    def test_line_on_narrow_tint_band(self):
        # a 0.4 mm line with a tint band that ends 2 px behind its edge, paper beyond: the band is the
        # side's first plateau, not the paper
        for angle in (0, 17):
            for colour, behind in (((150, 190, 230), 3), ((150, 190, 230), 2)):
                got = measure_stroke(0.4, angle_deg=angle, tint=(colour, behind))["width_mm"]
                self.assertLessEqual(abs(got - 0.4), 0.05, f"0.4 mm at {angle} deg, band {colour} {behind} px wide: {got} mm")

    def test_blurred_lines_with_known_ink_stay_within_005_mm(self):
        # the plateau must not land on the tail of a blurred edge (a short window did: 0.5 mm read 0.27-0.39)
        for w in (0.25, 0.5):
            for sigma in (1.0, 1.6):
                for angle in (0, 17):
                    got = measure_stroke(w, angle_deg=angle, blur=sigma, options=("--darker-than", "0.8", "--ink", "#3c3955"))["width_mm"]
                    self.assertLessEqual(abs(got - w), 0.05, f"{w} mm, sigma {sigma}, {angle} deg with --ink measured as {got} mm")

    def test_blurred_line_on_a_narrow_tint_band(self):
        for angle in (0, 17):
            got = measure_stroke(0.4, angle_deg=angle, blur=1.0, tint=((200, 215, 240), 3),
                                 options=("--darker-than", "0.8", "--ink", "#3c3955"))["width_mm"]
            self.assertLessEqual(abs(got - 0.4), 0.05, f"0.4 mm at {angle} deg on a 3 px band, sigma 1.0: {got} mm")

    def test_sharp_thin_line_is_not_an_upper_bound(self):
        for bar in (False, True):
            got = measure_stroke(3 / 12, aa=False, bar=bar)
            self.assertFalse(got["width_is_upper_bound"], f"a sharp 3 px line is as dark as its ink (bar {bar})")

    def test_blurred_thin_line_is_an_upper_bound(self):
        soft = dict(blur=1.2, bar=True)                          # 3 px, sigma 1.2 px; the bar shows the true ink
        got = measure_stroke(3 / 12, options=("--darker-than", "0.8"), **soft)
        self.assertTrue(got["width_is_upper_bound"], "the line's core is lighter than the darkest ink of the area")
        known = measure_stroke(3 / 12, options=("--darker-than", "0.8", "--ink", "#3c3955"), **soft)
        self.assertFalse(known["width_is_upper_bound"], "with --ink the flag never applies")

    def test_isolated_lines_are_judged_by_their_cross_section(self):
        # no thicker stroke of the same ink in the area: a flat top is sharp, a rounded one is blurred
        sharp = measure_stroke(3 / 12, aa=False)
        self.assertFalse(sharp["width_is_upper_bound"], "an isolated sharp 3 px line")
        blurred = measure_stroke(3 / 12, options=("--darker-than", "0.8"), blur=1.2)
        self.assertTrue(blurred["width_is_upper_bound"], "an isolated blurred 3 px line")
        known = measure_stroke(3 / 12, options=("--darker-than", "0.8", "--ink", "#3c3955"), blur=1.2)
        self.assertFalse(known["width_is_upper_bound"], "with --ink the flag never applies")

    def test_a_thick_blurred_line_is_not_an_upper_bound(self):
        got = measure_stroke(1.0, options=("--darker-than", "0.8"), blur=1.0)
        self.assertFalse(got["width_is_upper_bound"], "a 12 px line keeps its flat top under blur")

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


def load_measure():
    """The script as a module, for the functions behind the modes."""
    spec = importlib.util.spec_from_file_location("measure", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


STREET_FILL = (245, 215, 66)


def render_streets(path, px_per_mm=12):
    """White 600x600 image with yellow streets: 2.0 mm with a T-junction (side street 2.0 mm), 3.5 mm alone."""
    rgb = np.full((SIZE, SIZE, 3), 255, np.uint8)
    narrow, wide = round(2.0 * px_per_mm), round(3.5 * px_per_mm)
    rgb[100:100 + narrow, 60:540] = STREET_FILL                       # narrow street, horizontal
    rgb[100:300, 300:300 + narrow] = STREET_FILL                      # its side street, down from the middle
    rgb[400:400 + wide, 60:540] = STREET_FILL                         # wide street, separate
    Image.fromarray(rgb).save(path)


def render_ruler(path, px_per_mm=11.8, noise=6.0, ticks=True):
    """A 1000x300 grey photo with a 900x80 ruler strip at (50, 100): a tick per mm, longer at 5 and 10 mm."""
    rng = np.random.RandomState(1)
    gray = np.full((300, 1000), 200.0)
    strip = np.full((80, 900), 230.0)
    if ticks:
        for i in range(75):
            centre = 20 + i * px_per_mm
            lo, hi = centre - 0.7, centre + 0.7                       # a 1.4 px wide tick, anti-aliased
            columns = np.arange(900)
            cover = np.clip(np.minimum(columns + 1, hi) - np.maximum(columns, lo), 0, 1)
            length = 55 if i % 10 == 0 else 40 if i % 5 == 0 else 25
            strip[:length] -= 160 * cover[None, :]
    gray[100:180, 50:950] = strip
    gray += rng.normal(0, noise, gray.shape)
    Image.fromarray(np.round(np.clip(gray, 0, 255)).astype(np.uint8)).convert("RGB").save(path)


def run_logged(image, *args):
    """Run measure.py with --json; return (process, the logged entry or None)."""
    with tempfile.TemporaryDirectory() as tmp:
        log = os.path.join(tmp, "out.json")
        result = run(image, *args, "--json", log)
        entry = None
        if result.returncode == 0:
            with open(log, encoding="utf-8") as f:
                entry = json.load(f)[-1]
        return result, entry


@unittest.skipUnless(HAS_CV, "needs opencv and scikit-image")
class WidthAcrossTest(unittest.TestCase):
    def width_of(self, width_mm, *extra, px_per_mm=12, angle_deg=0, **look):
        a = math.radians(angle_deg)                                  # the profile runs along the line's normal through the centre
        across = f"{300 + 30 * math.sin(a):.3f},{300 - 30 * math.cos(a):.3f},{300 - 30 * math.sin(a):.3f},{300 + 30 * math.cos(a):.3f}"
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "line.png")
            render_line(image, width_mm, px_per_mm=px_per_mm, angle_deg=angle_deg, **look)
            result, entry = run_logged(image, "width", "--px-per-mm", str(px_per_mm), "--across", across, *extra)
        self.assertEqual(result.returncode, 0, result.stderr)
        return entry

    def test_width_across_matches_drawn_line(self):
        for angle in (0, 17):
            got = self.width_of(0.5, angle_deg=angle)
            self.assertLessEqual(abs(got["width_mm"] - 0.5), 0.03, f"{angle} deg: {got}")
            self.assertLessEqual(abs(got["fwhm_mm"] - 0.5), 0.03, f"{angle} deg: {got}")

    def test_width_of_a_blurred_line_with_known_ink(self):
        got = self.width_of(0.5, "--ink", "#3c3955", blur=1.0)
        self.assertLessEqual(abs(got["width_mm"] - 0.5), 0.03, got)
        self.assertFalse(got["width_is_upper_bound"])

    def test_width_flag_follows_the_profile_shape(self):
        sharp = self.width_of(3 / 12, aa=False)
        self.assertFalse(sharp["width_is_upper_bound"], "a sharp 3 px line has a flat top")
        blurred = self.width_of(3 / 12, blur=1.2)
        self.assertTrue(blurred["width_is_upper_bound"], "a blurred 3 px line has a rounded top")
        known = self.width_of(3 / 12, "--ink", "#3c3955", blur=1.2)
        self.assertFalse(known["width_is_upper_bound"], "with --ink the flag never applies")

    def test_width_beside_a_fill_uses_each_sides_background(self):
        got = self.width_of(0.5, "--ink", "#3c3955", fill=(245, 215, 66))
        self.assertLessEqual(abs(got["width_mm"] - 0.5), 0.03, got)

    def test_width_stops_before_a_neighbouring_line(self):
        for width, gap in ((0.5, 3), (0.25, 2)):
            got = self.width_of(width, "--ink", "#3c3955", gap_px=gap)
            self.assertLessEqual(abs(got["width_mm"] - width), 0.03, f"{width} mm, neighbour at {gap} px: {got}")

    def test_width_line_outside_the_image_is_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "blank.png")
            Image.new("RGB", (20, 20), "white").save(image)
            result = run(image, "width", "--px-per-mm", "12", "--across", "0,0,50,0")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("--across", result.stderr)


class UpperBoundTest(unittest.TestCase):
    def test_upper_bound_below_nine_tenths_of_the_reference(self):
        measure = load_measure()
        self.assertTrue(measure.upper_bound(0.7, 1.0))
        self.assertFalse(measure.upper_bound(0.9, 1.0))
        self.assertFalse(measure.upper_bound(1.0, 1.0))


@unittest.skipUnless(HAS_CV, "needs opencv and scikit-image")
class FirstPlateauTest(unittest.TestCase):
    def test_plateau_after_the_edge_not_the_tail(self):
        measure = load_measure()
        # a line (1.0) falling to a fill at 0.2, then a neighbouring line at 0.9
        values = np.array([1.0] * 8 + [0.6, 0.35, 0.22] + [0.2] * 8 + [0.5, 0.9, 0.9, 0.5] + [0.0] * 8)
        begin, end = measure.first_plateau(values)
        self.assertIn(begin, (10, 11))                              # 0.22 is within the spread of 0.2
        self.assertEqual(end, 19)                                   # the neighbouring line ends the plateau

    def test_rows_with_their_own_lengths_match_single_profiles(self):
        measure = load_measure()
        rows = np.array([[1.0] * 6 + [0.3] * 10 + [0.0] * 4,
                         [1.0] * 4 + [0.5, 0.2] + [0.2] * 6 + [0.7, 0.9, 0.9] + [0.0] * 5,
                         [1.0] * 20])
        lengths = np.array([20, 20, 20])
        begin, end = measure.first_plateaus(rows, lengths)
        for i, row in enumerate(rows):
            self.assertEqual((int(begin[i]), int(end[i])), measure.first_plateau(row))
        short_begin, short_end = measure.first_plateaus(rows[:1], [12])      # only the first 12 samples count
        self.assertEqual((int(short_begin[0]), int(short_end[0])), (6, 12))

    def test_a_valley_before_a_neighbouring_line_is_the_background(self):
        measure = load_measure()
        values = np.array([1.0] * 4 + [0.5, 0.3, 0.2, 0.3, 0.6, 0.9, 0.9, 0.6, 0.0])
        self.assertEqual(measure.first_plateau(values), (6, 7))

    def test_no_plateau_falls_back_to_the_last_samples(self):
        measure = load_measure()
        begin, end = measure.first_plateau(np.linspace(1, 0, 20))
        self.assertEqual(end, 20)
        self.assertGreater(begin, 10)


@unittest.skipUnless(HAS_CV, "needs opencv and scikit-image")
class StreetsTest(unittest.TestCase):
    def test_streets_two_widths(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "streets.png")
            render_streets(image)
            result, entry = run_logged(image, "streets", "--px-per-mm", "12", "--color", "#f5d742", "--tolerance", "0.1")
        self.assertEqual(result.returncode, 0, result.stderr)
        medians = sorted(s["median_mm"] for s in entry["streets"])
        self.assertEqual(len(medians), 2, entry["streets"])
        self.assertLessEqual(abs(medians[0] - 2.0), 0.1, medians)
        self.assertLessEqual(abs(medians[1] - 3.5), 0.1, medians)

    def test_junction_and_ends_do_not_widen_the_street(self):
        measure = load_measure()
        m = np.zeros((300, 400), bool)
        m[100:125, 20:380] = True                                   # 25 px, odd
        m[100:280, 190:215] = True                                  # side street
        (street,) = measure.street_widths_px(m)
        self.assertLessEqual(abs(street["median_px"] - 25), 1.0, street)
        self.assertLessEqual(street["p90_px"] - street["p10_px"], 1.5, street)
        self.assertGreater(street["n"], 200)

    def test_sloped_street_is_not_cut_up_by_staircase_pixels(self):
        measure = load_measure()
        m = np.zeros((400, 400), np.uint8)
        cv2.line(m, (20, 40), (380, 300), 1, 17)
        (street,) = measure.street_widths_px(m.astype(bool))
        self.assertGreater(street["n"], 250, street)
        self.assertLessEqual(abs(street["median_px"] - 17), 1.5, street)

    def test_streets_without_pixels_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "blank.png")
            Image.new("RGB", (40, 40), "white").save(image)
            result = run(image, "streets", "--color", "#f5d742")
        self.assertEqual(result.returncode, 1, result.stderr)


@unittest.skipUnless(HAS_CV, "needs opencv and scikit-image")
class RulerTest(unittest.TestCase):
    def test_ruler_recovers_px_per_mm(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "ruler.png")
            render_ruler(image)
            result, entry = run_logged(image, "ruler", "--area", "50,100,900,80")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLessEqual(abs(entry["px_per_mm"] - 11.8) / 11.8, 0.005, entry)
        self.assertGreaterEqual(entry["peak_ratio"], 2)

    def test_ruler_in_a_vertical_strip_with_wider_tick_spacing(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "ruler.png")
            render_ruler(image)                                      # ticks 11.8 px apart
            Image.fromarray(np.asarray(Image.open(image))[:, :, 0].T.copy()).convert("RGB").save(image)   # long side vertical
            result, entry = run_logged(image, "ruler", "--area", "100,50,80,900", "--tick-mm", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLessEqual(abs(entry["px_per_mm"] - 5.9) / 5.9, 0.005, entry)

    def test_ruler_without_ticks_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "plain.png")
            for noise in (0.0, 6.0):
                render_ruler(image, noise=noise, ticks=False)
                result = run(image, "ruler", "--area", "50,100,900,80")
                self.assertEqual(result.returncode, 1, f"noise {noise}: {result.stderr}")
                self.assertIn("no clear tick period", result.stderr)

    def test_ruler_without_area_is_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "blank.png")
            Image.new("RGB", (20, 20), "white").save(image)
            result = run(image, "ruler")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("--area", result.stderr)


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

    def test_width_without_across_is_usage_error(self):
        result = run(self.image, "width", "--px-per-mm", "12")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("--across", result.stderr)

    def test_width_without_px_per_mm_is_usage_error(self):
        result = run(self.image, "width", "--across", "1,1,10,1")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("--px-per-mm", result.stderr)

    def test_bad_ink_is_usage_error(self):
        result = run(self.image, "stroke", "--ink", "#zzzzzz")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("--ink", result.stderr)


if __name__ == "__main__":
    unittest.main()
