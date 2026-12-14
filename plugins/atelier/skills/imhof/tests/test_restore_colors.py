"""Tests for restore_colors.py: an ink fade model per process ink from in-image references.

Run: python3 -m unittest discover -s tests

The faded prints are synthetic: known targets, run through the script's own forward model `fade`, so the
estimator is checked against known truth.

For a Ruby reader: `subTest` is a block that reports each failing iteration separately; `**{...}` splats a hash
into keyword arguments.
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import tracemalloc
import unittest
from unittest import mock

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "restore_colors.py")
FIXTURE = os.path.join(HERE, "fixtures", "tailored.json")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from colorspace import hex_to_rgb, rgb_to_hex, srgb_to_oklab, delta_e_ok  # noqa: E402
import restore_colors  # noqa: E402
from restore_colors import (cmyk_to_rgb, fade, fit, restore, recommend_restored, spare_references,  # noqa: E402
                            target_hex_of, why_not_restored)

FACTORS = {"c": 0.85, "m": 0.6, "y": 0.4, "k": 0.95}
PAPER = "#f2e8cf"
TARGETS = ["#0055a4", "#ef4135", "#ffce00", "#009739", "#000000"]
NAMES = ["Flaggenblau", "Flaggenrot", "Flaggengelb", "Flaggengruen", "Flaggenschwarz"]
# four inks, each strongly (coverage ≥ 0.5) in at least two references, never C, M and Y together: the colours of a
# real print, not only the grey-violet of the fixture
FOUR_INK = [(1, 0, 0, 0), (0.8, 0, 0.5, 0), (0, 1, 0, 0), (0, 0.7, 0.6, 0), (0, 0, 1, 0), (0.5, 0.6, 0, 0),
            (0, 0, 0, 1), (0.5, 0, 0, 0.6)]
THREE_INK = [(0.6, 0.5, 0.4, 0), (0.7, 0.6, 0.5, 0), (0.2, 0.6, 0.8, 0), (0.8, 0.3, 0.6, 0), (0.3, 0.4, 0.5, 0.6)]


def faded(target: str) -> str:
    return rgb_to_hex(fade(hex_to_rgb(target), FACTORS, PAPER))


def distance(a: str, b: str) -> float:
    return delta_e_ok(srgb_to_oklab(hex_to_rgb(a)), srgb_to_oklab(hex_to_rgb(b)))


def write_references(path: str, rows: list) -> None:
    fields = ["name", "target_cmyk", "target_hex", "target_source", "measured_hex", "x", "y", "r"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})


def reference_rows(names=NAMES, targets=TARGETS, swap=None) -> list:
    rows = [{"name": "paper", "measured_hex": PAPER}]
    for i, (name, target) in enumerate(zip(names, targets)):
        stated = targets[swap[1]] if swap and i == swap[0] else target
        rows.append({"name": name, "target_hex": stated, "target_source": "flag spec", "measured_hex": faded(target)})
    return rows


def tokens_with(palette: dict) -> dict:
    with open(FIXTURE, encoding="utf-8") as f:
        data = json.load(f)
    data["source"]["palette"] = {
        name: {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.5, 0.1, 30], "hex": hex_},
               "$extensions": {"de.sternprodukt": {"status": "measured", "evidence": "photo"}}}
        for name, hex_ in palette.items()}
    return data


def run_cli(tmp: str, rows: list, palette: dict, *extra, image: str = None):
    refs = os.path.join(tmp, "references.csv")
    write_references(refs, rows)
    tokens = os.path.join(tmp, "tokens.json")
    with open(tokens, "w", encoding="utf-8") as f:
        json.dump(tokens_with(palette), f, indent=2, ensure_ascii=False)
    out = os.path.join(tmp, "out")
    args = [sys.executable, SCRIPT, "--references", refs, "--tokens", tokens, "--out", out, *extra]
    if image:
        args += ["--image", image]
    result = subprocess.run(args, capture_output=True, encoding="utf-8")
    return result, out, tokens


def read_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class ModelTest(unittest.TestCase):
    def test_fit_recovers_known_factors(self):
        measured = [faded(t) for t in TARGETS]
        model = fit(measured, TARGETS, paper_measured=PAPER)
        for ink, f in FACTORS.items():
            self.assertAlmostEqual(model["factors"][ink], f, delta=0.05)
        self.assertEqual(model["unconstrained"], [])

    def test_restore_inverts_fade_within_tolerance(self):
        model = fit([faded(t) for t in TARGETS], TARGETS, paper_measured=PAPER)
        for tone in ("#6b9a4a", "#c47a2c", "#3f6f9e", "#8a5a83"):     # none of them among the references
            with self.subTest(tone=tone):
                restored, clipped = restore(faded(tone), model)
                self.assertLessEqual(distance(restored, tone), 0.03)
                self.assertFalse(clipped)

    def test_restore_clips_and_flags(self):          # a coverage beyond 1 is clipped, never an invalid hex
        hex_out, clipped = restore("#202020", {"factors": {"c": 1, "m": 1, "y": 1, "k": 0.3},
                                               "paper": ["#ffffff", "#ffffff"]})
        self.assertTrue(clipped)
        self.assertRegex(hex_out, r"^#[0-9a-f]{6}$")

    def test_ink_without_reference_is_unconstrained(self):
        # a cyan-free set: red, yellow, black only
        targets = ["#ef4135", "#ffce00", "#000000"]
        model = fit([faded(t) for t in targets], targets, paper_measured=PAPER)
        self.assertIn("c", model["unconstrained"])
        self.assertEqual(model["factors"]["c"], 1.0)

    def test_factor_beyond_the_bounds_is_recorded(self):
        # the reference is more saturated than its target ever was: the estimate exceeds 1, the factor is clamped
        measured = [rgb_to_hex(cmyk_to_rgb(np.array((0.8, 0, 0, 0))) * hex_to_rgb(PAPER)),
                    rgb_to_hex(cmyk_to_rgb(np.array((0, 0.5, 0, 0))) * hex_to_rgb(PAPER))]
        model = fit(measured, [(0.5, 0, 0, 0), (0, 0.5, 0, 0)], paper_measured=PAPER)
        self.assertEqual(model["factors"]["c"], 1.0)
        self.assertEqual([b["ink"] for b in model["bounded"]], ["c"])
        self.assertAlmostEqual(model["bounded"][0]["estimate"], 1.6, delta=0.05)
        self.assertEqual(fit([faded(t) for t in TARGETS], TARGETS, paper_measured=PAPER)["bounded"], [])

    def test_cmyk_target_wins_over_hex(self):
        # M100 Y100 printed; the stated hex is a different red than the print can reach
        cmyk_targets = [(1, 0.35, 0, 0.36), (0, 1, 1, 0), (0, 0.2, 1, 0), (1, 0, 1, 0.1), (0, 0, 0, 1)]
        measured = [rgb_to_hex(fade(cmyk_to_rgb(np.array(t)), FACTORS, PAPER)) for t in cmyk_targets]
        model = fit(measured, cmyk_targets, paper_measured=PAPER)
        for ink, f in FACTORS.items():
            self.assertAlmostEqual(model["factors"][ink], f, delta=0.05)

    def test_three_ink_cmyk_targets_unfaded(self):
        # browns, olives, Pantone→CMYK builds use C, M and Y at once: the naive conversion of what is seen moves
        # their grey share into K, so the target must take the same round trip or an unfaded print looks faded
        paper = "#ffffff"
        measured = [rgb_to_hex(cmyk_to_rgb(np.array(t))) for t in THREE_INK]
        model = fit(measured, THREE_INK, paper_measured=paper)
        for ink in "cmyk":
            self.assertAlmostEqual(model["factors"][ink], 1.0, delta=0.02, msg=ink)
        for m, t in zip(measured, THREE_INK):
            restored, _ = restore(m, model)
            self.assertLessEqual(distance(restored, target_hex_of(t, paper)), 0.01)

    def test_three_ink_cmyk_targets_with_a_known_fade(self):
        measured = [rgb_to_hex(fade(cmyk_to_rgb(np.array(t)), FACTORS, PAPER)) for t in THREE_INK]
        model = fit(measured, THREE_INK, paper_measured=PAPER)
        self.assertEqual(model["unconstrained"], [])
        for ink, f in FACTORS.items():
            self.assertAlmostEqual(model["factors"][ink], f, delta=0.05, msg=ink)

    def test_four_ink_references_fit_every_factor(self):
        # references that cover every ink strongly pin down every factor, not only the well-covered ones
        measured = [rgb_to_hex(fade(cmyk_to_rgb(np.array(t)), FACTORS, PAPER)) for t in FOUR_INK]
        model = fit(measured, FOUR_INK, paper_measured=PAPER)
        self.assertEqual(model["unconstrained"], [])
        self.assertTrue(all(n >= 2 for n in model["references_per_ink"].values()), model["references_per_ink"])
        for ink, f in FACTORS.items():
            self.assertAlmostEqual(model["factors"][ink], f, delta=0.05, msg=ink)

    def test_recommendation_follows_the_thresholds(self):
        two = {"m": 2, "y": 2}                                         # every fitted ink checked twice
        self.assertTrue(recommend_restored([0.01, 0.02, 0.05], two))     # median 0.02, max 0.05
        self.assertFalse(recommend_restored([0.04, 0.04, 0.05], two))    # median 0.04
        self.assertFalse(recommend_restored([0.01, 0.02, 0.07], two))    # max 0.07
        self.assertFalse(recommend_restored([], {}))                     # nothing measured, nothing to recommend

    def test_no_fitted_ink_is_named(self):
        reason = why_not_restored([0.01], {})
        self.assertIn("no ink was fitted", reason)
        self.assertFalse(recommend_restored([0.01], {}))

    def test_recommendation_needs_a_second_reference_per_fitted_ink(self):
        # an ink seen in one reference only is fitted exactly to it: a residual of 0 proves nothing
        self.assertFalse(recommend_restored([0.0], {"k": 1}))
        self.assertFalse(recommend_restored([0.0, 0.01, 0.0], {"m": 2, "y": 2, "k": 1}))
        self.assertTrue(recommend_restored([0.0, 0.01, 0.0], {"m": 2, "y": 2, "k": 2}))

    def test_fit_counts_the_references_per_ink(self):
        model = fit([faded(t) for t in TARGETS], TARGETS, paper_measured=PAPER)
        # strong coverage (≥ 0.5) only: the blue flag's M 0.48 and the naive K of blue and green do not count
        self.assertEqual(model["references_per_ink"], {"c": 2, "m": 1, "y": 3, "k": 1})
        model = fit([faded("#000000")], [(0, 0, 0, 1)], paper_measured=PAPER)
        self.assertEqual(model["references_per_ink"], {"k": 1})

    def test_a_weak_coverage_is_fitted_but_no_spare(self):
        targets = [(0, 0, 0, 1), (0, 0, 0, 0.15)]
        model = fit([rgb_to_hex(fade(cmyk_to_rgb(np.array(t)), FACTORS, PAPER)) for t in targets], targets,
                    paper_measured=PAPER)
        self.assertNotIn("k", model["unconstrained"])             # both enter the fit
        self.assertEqual(model["references_per_ink"], {"k": 1})   # only one counts as a check
        weak = [(0, 0, 0, 0.3), (0, 0, 0, 0.2)]                   # fitted, but no strong reference at all
        model = fit([rgb_to_hex(fade(cmyk_to_rgb(np.array(t)), FACTORS, PAPER)) for t in weak], weak,
                    paper_measured=PAPER)
        self.assertEqual(model["references_per_ink"], {"k": 0})
        self.assertEqual(spare_references(model["references_per_ink"]), 0)   # never negative


class RestoredViewTest(unittest.TestCase):
    def photo(self, h=120, w=160):
        yy, xx = np.mgrid[0:h, 0:w]
        return np.stack([200 - xx % 90, 120 + yy % 100, 60 + (xx + yy) % 150], axis=-1).astype(np.uint8)

    def model(self):
        return fit([faded(t) for t in TARGETS], TARGETS, PAPER, "#ffffff")

    def test_restored_view_matches_the_whole_array_and_does_not_depend_on_the_strips(self):
        img, model = self.photo(), self.model()
        whole, _ = restore_colors.restore_array(img.astype(np.float64) / 255, model)
        expected = np.round(np.clip(whole, 0, 1) * 255)
        views = []
        for chunk in (restore_colors.CHUNK_PIXELS, 7 * img.shape[1], img.size):    # several strips, one strip
            with mock.patch.object(restore_colors, "CHUNK_PIXELS", chunk):
                views.append(np.asarray(restore_colors.restored_view(img, model)))
        h = img.shape[0]
        self.assertGreater(views[0].shape[0], h)                                    # the caption band
        for view in views:
            np.testing.assert_array_equal(view, views[0])
            self.assertLessEqual(np.abs(view[:h].astype(int) - expected).max(), 1)   # float32 in, float64 inside
        self.assertTrue((views[0][h:] > 128).all(axis=-1).any())                    # a light caption on black

    def test_restored_view_peak_memory_stays_near_the_picture(self):
        img, model = self.photo(1000, 1500), self.model()
        tracemalloc.start()
        try:
            view = restore_colors.restored_view(img, model)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertGreater(view.height, 1000)
        self.assertLessEqual(peak, 4 * img.nbytes)           # one float64 copy of the picture alone would be 8 x


class CliTest(unittest.TestCase):
    PALETTE = {"water": "#9fb7d0", "red": "#bc4034"}

    def test_limits_recorded_in_evidence(self):
        self.assertEqual(restore_colors.LIMITS, {"median": 0.03, "max": 0.06, "outlier": restore_colors.OUTLIER})
        with tempfile.TemporaryDirectory() as tmp:
            result, out, _ = run_cli(tmp, reference_rows(), self.PALETTE)
            self.assertEqual(result.returncode, 0, result.stderr)
            for tone in read_json(os.path.join(out, "restored.json"))["restored"]["palette"].values():
                self.assertEqual(tone["$extensions"]["de.sternprodukt"]["evidence"]["limits"],
                                 {"median": 0.03, "max": 0.06, "outlier": 0.05})

    def test_cli_writes_group_and_leaves_source_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, out, tokens = run_cli(tmp, reference_rows(), self.PALETTE, "--into", os.path.join(tmp, "tokens.json"))
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("restored.json", "restore-report.md"):
                self.assertTrue(os.path.exists(os.path.join(out, name)), name)
            self.assertFalse(os.path.exists(os.path.join(out, "restored-view.png")))
            data = read_json(tokens)
            water = data["restored"]["palette"]["water"]
            self.assertEqual(water["$type"], "color")
            self.assertEqual(water["$value"]["colorSpace"], "oklch")
            self.assertRegex(water["$value"]["hex"], r"^#[0-9a-f]{6}$")
            ext = water["$extensions"]["de.sternprodukt"]
            self.assertEqual(ext["from"], "{source.palette.water}")
            self.assertEqual(ext["status"], "derived")
            self.assertIn("residual_dE_ok", ext["evidence"])
            self.assertIn("naive CMYK", ext["evidence"]["method"])
            reference = tokens_with(self.PALETTE)
            self.assertEqual(json.dumps(data["source"], sort_keys=True), json.dumps(reference["source"], sort_keys=True))
            self.assertEqual(data["palette"], reference["palette"])
            with open(tokens, encoding="utf-8") as f:
                text = f.read()
            self.assertTrue(text.endswith("}\n"))

    def test_into_replaces_an_existing_group_and_touches_nothing_else(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = os.path.join(tmp, "references.csv")
            write_references(refs, reference_rows())
            tokens = os.path.join(tmp, "tokens.json")
            data = tokens_with(self.PALETTE)
            data["restored"] = {"palette": {"stale": {"$type": "color", "$value": "#000000"}}}
            with open(tokens, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            args = [sys.executable, SCRIPT, "--references", refs, "--tokens", tokens, "--out", os.path.join(tmp, "o"),
                    "--into", tokens]
            result = subprocess.run(args, capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            after = read_json(tokens)
            self.assertEqual(sorted(after["restored"]["palette"]), ["red", "water"])
            del after["restored"]
            del data["restored"]
            self.assertEqual(after, data)

    def test_bounded_ink_reaches_evidence_and_report(self):
        rows = [{"name": "paper", "measured_hex": PAPER},
                {"name": "Zyan", "target_cmyk": "0.5 0 0 0", "measured_hex": rgb_to_hex(
                    cmyk_to_rgb(np.array((0.8, 0, 0, 0))) * hex_to_rgb(PAPER))}]
        with tempfile.TemporaryDirectory() as tmp:
            result, out, _ = run_cli(tmp, rows, self.PALETTE)
            self.assertEqual(result.returncode, 0, result.stderr)
            evidence = read_json(os.path.join(out, "restored.json"))["restored"]["palette"]["water"][
                "$extensions"]["de.sternprodukt"]["evidence"]
            self.assertEqual([b["ink"] for b in evidence["bounded"]], ["c"])
            with open(os.path.join(out, "restore-report.md"), encoding="utf-8") as f:
                self.assertIn("bounded: raw estimate", f.read())

    def test_good_references_recommend_restored(self):
        # the five flags plus a second black and a magenta: every ink strongly in at least two references
        names, targets = NAMES + ["Text", "Magenta"], TARGETS + ["#000000", "#e5007d"]
        with tempfile.TemporaryDirectory() as tmp:
            result, out, _ = run_cli(tmp, reference_rows(names, targets), self.PALETTE)
            self.assertEqual(result.returncode, 0, result.stderr)
            evidence = read_json(os.path.join(out, "restored.json"))["restored"]["palette"]["water"][
                "$extensions"]["de.sternprodukt"]["evidence"]
            self.assertEqual(evidence["outliers"], [])
            self.assertTrue(evidence["recommend_restored"], evidence)
            self.assertEqual(sorted(evidence["references"]), sorted(names))
            self.assertEqual(evidence["references_per_ink"], {"c": 2, "m": 2, "y": 3, "k": 2})
            self.assertEqual(evidence["spare_references"], 1)
            self.assertIsNone(evidence["recommend_reason"])

    def test_single_reference_does_not_recommend(self):
        # one K100 reference: K is fitted exactly to it, the residual is 0 by construction
        rows = [{"name": "paper", "measured_hex": PAPER},
                {"name": "text", "target_cmyk": "0 0 0 1", "measured_hex": faded("#000000")}]
        with tempfile.TemporaryDirectory() as tmp:
            result, out, _ = run_cli(tmp, rows, self.PALETTE)
            self.assertEqual(result.returncode, 0, result.stderr)
            evidence = read_json(os.path.join(out, "restored.json"))["restored"]["palette"]["water"][
                "$extensions"]["de.sternprodukt"]["evidence"]
            self.assertLess(evidence["residual_dE_ok"]["max"], 0.001)
            self.assertFalse(evidence["recommend_restored"])
            self.assertEqual(evidence["references_per_ink"], {"k": 1})
            self.assertEqual(evidence["spare_references"], 0)
            self.assertIn("K", evidence["recommend_reason"])
            with open(os.path.join(out, "restore-report.md"), encoding="utf-8") as f:
                report = f.read()
            self.assertIn("not recommended", report)
            self.assertIn("fewer than two strong references", report)

    def test_wrong_reference_is_named_as_outlier(self):
        # the blue flag field is given the red target: a wrongly assigned reference, never silently averaged
        rows = reference_rows(swap=(0, 1))
        with tempfile.TemporaryDirectory() as tmp:
            result, out, _ = run_cli(tmp, rows, self.PALETTE)
            self.assertEqual(result.returncode, 0, result.stderr)
            evidence = read_json(os.path.join(out, "restored.json"))["restored"]["palette"]["water"][
                "$extensions"]["de.sternprodukt"]["evidence"]
            named = {o["name"]: o["residual_dE_ok"] for o in evidence["outliers"]}
            self.assertIn("Flaggenblau", named)
            self.assertGreater(named["Flaggenblau"], 0.05)
            self.assertEqual(evidence["outliers"][0]["name"], "Flaggenblau")     # largest residual first
            residuals = [o["residual_dE_ok"] for o in evidence["outliers"]]
            self.assertEqual(residuals, sorted(residuals, reverse=True))
            self.assertFalse(evidence["recommend_restored"])
            with open(os.path.join(out, "restore-report.md"), encoding="utf-8") as f:
                report = f.read()
            outlier_section = report.split("## Outliers")[1]
            self.assertIn("Flaggenblau", outlier_section.split("\n- ")[1])      # listed first
            self.assertIn("most likely wrongly assigned", outlier_section)

    def test_unfaded_three_ink_print_has_no_outliers(self):
        rows = [{"name": "paper", "measured_hex": PAPER}]
        for i, t in enumerate(THREE_INK):
            rows.append({"name": f"Ton{i}", "target_cmyk": " ".join(map(str, t)), "target_source": "manual",
                         "measured_hex": rgb_to_hex(cmyk_to_rgb(np.array(t)) * hex_to_rgb(PAPER))})
        with tempfile.TemporaryDirectory() as tmp:
            result, out, _ = run_cli(tmp, rows, self.PALETTE)
            self.assertEqual(result.returncode, 0, result.stderr)
            evidence = read_json(os.path.join(out, "restored.json"))["restored"]["palette"]["water"][
                "$extensions"]["de.sternprodukt"]["evidence"]
            self.assertEqual(evidence["outliers"], [])
            self.assertLessEqual(evidence["residual_dE_ok"]["max"], 0.01)
            for ink, f in evidence["factors"].items():
                self.assertAlmostEqual(f, 1.0, delta=0.02, msg=ink)

    def test_paper_only_is_assumed(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, out, _ = run_cli(tmp, [{"name": "paper", "measured_hex": PAPER}], self.PALETTE)
            self.assertEqual(result.returncode, 0, result.stderr)
            tone = read_json(os.path.join(out, "restored.json"))["restored"]["palette"]["red"]
            ext = tone["$extensions"]["de.sternprodukt"]
            self.assertEqual(ext["status"], "assumed")
            self.assertIn("white point only", ext["evidence"]["method"])
            self.assertTrue(ext["evidence"]["paper"]["target_assumed"])
            self.assertFalse(ext["evidence"]["recommend_restored"])
            # the paper itself restores to the assumed white
            self.assertEqual(restore(PAPER, {"factors": {"c": 1, "m": 1, "y": 1, "k": 1},
                                             "paper": [PAPER, "#ffffff"]})[0], "#ffffff")

    def test_cmyk_target_row_wins_over_a_wrong_hex(self):
        rows = reference_rows()
        red = rows[2]                                   # Flaggenrot
        red.update(target_cmyk="0.0 0.728 0.778 0.063", target_hex="#00ff00")
        with tempfile.TemporaryDirectory() as tmp:
            result, out, _ = run_cli(tmp, rows, self.PALETTE)
            self.assertEqual(result.returncode, 0, result.stderr)
            evidence = read_json(os.path.join(out, "restored.json"))["restored"]["palette"]["water"][
                "$extensions"]["de.sternprodukt"]["evidence"]
            self.assertEqual(evidence["outliers"], [])
            self.assertLess(evidence["residual_dE_ok"]["max"], 0.05)

    def test_missing_target_is_an_error_naming_the_row(self):
        rows = reference_rows()
        rows[1]["target_hex"] = ""
        with tempfile.TemporaryDirectory() as tmp:
            result, _, _ = run_cli(tmp, rows, self.PALETTE)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Flaggenblau", result.stderr)

    def test_image_view_and_disk_measurement(self):
        # the references are measured in the image: median over a disk; the view applies the model per pixel
        img = np.zeros((60, 100, 3), np.uint8)
        img[:] = hex_to_rgb(PAPER) * 255
        spots = {"Flaggenblau": (15, 15), "Flaggenrot": (35, 15), "Flaggengelb": (55, 15),
                 "Flaggengruen": (75, 15), "Flaggenschwarz": (15, 40)}
        rows = [{"name": "paper", "x": 85, "y": 45, "r": 6}]
        for (name, (x, y)), target in zip(spots.items(), TARGETS):
            img[y - 8:y + 9, x - 8:x + 9] = (hex_to_rgb(faded(target)) * 255).round()
            img[y, x] = (255, 0, 255)                   # one stray pixel: the median ignores it
            rows.append({"name": name, "target_hex": target, "x": x, "y": y, "r": 5})
        with tempfile.TemporaryDirectory() as tmp:
            image = os.path.join(tmp, "measure.png")
            Image.fromarray(img).save(image)
            result, out, _ = run_cli(tmp, rows, self.PALETTE, image=image)
            self.assertEqual(result.returncode, 0, result.stderr)
            view = Image.open(os.path.join(out, "restored-view.png")).convert("RGB")
            self.assertGreaterEqual(view.width, 100)
            self.assertGreaterEqual(view.height, 60)
            evidence = read_json(os.path.join(out, "restored.json"))["restored"]["palette"]["water"][
                "$extensions"]["de.sternprodukt"]["evidence"]
            self.assertEqual(evidence["outliers"], [])

    def test_xy_without_image_is_an_error(self):
        rows = [{"name": "paper", "x": 5, "y": 5, "r": 3}]
        with tempfile.TemporaryDirectory() as tmp:
            result, _, _ = run_cli(tmp, rows, self.PALETTE)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--image", result.stderr)


if __name__ == "__main__":
    unittest.main()
