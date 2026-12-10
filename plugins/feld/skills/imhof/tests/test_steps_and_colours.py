"""Tests for steps.py and match_colors.py. Run: python3 -m unittest discover -s tests

For a Ruby reader: these call the scripts' functions directly, like requiring a file in Minitest.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import match_colors  # noqa: E402
import steps  # noqa: E402
from build_tokens import Tokens  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "steps.py")
FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "tailored.json")


class StepsTest(unittest.TestCase):
    def test_groups_close_values(self):
        groups = steps.group_into_steps([("a", 0.35), ("b", 0.38), ("c", 0.6), ("d", 0.55)], 0.2)
        self.assertEqual([[v for _w, v in g] for g in groups], [[0.35, 0.38], [0.55, 0.6]])

    def test_symbols_take_a_module(self):
        result = steps.propose("symbol", [("a", 1.6), ("b", 2.6), ("c", 4.2), ("d", 5.1)], 0.2, None, "mm", 0.12)
        self.assertEqual(result["chosen"], "multiples of 0.5")
        self.assertEqual([s["value"] for s in result["steps"]], [1.5, 2.5, 4.0, 5.0])

    def test_type_takes_a_scale(self):
        values = [("a", 6.5), ("b", 7.0), ("c", 9.0), ("d", 12.0), ("e", 20.0), ("f", 28.0)]
        result = steps.propose("type", values, 0.08, None, "pt", 0.12)
        self.assertTrue(result["chosen"].startswith("ratio 1.33"), result["chosen"])

    def test_no_coherent_system_falls_back_to_rounded(self):
        values = [("a", 0.15), ("b", 0.29), ("c", 0.36), ("d", 0.6), ("e", 1.0), ("f", 1.8)]
        result = steps.propose("stroke", values, 0.15, None, "mm", 0.12)
        self.assertTrue(result["chosen"].startswith("rounded"), result["chosen"])

    def test_casing_is_recognised(self):
        layers = [{"kind": "line", "width": 1.3, "color": "{a}"}, {"kind": "line", "width": 1.0, "color": "{b}"}]
        self.assertEqual(steps.looks_like_casing(layers, 0), 0.15)

    def test_zero_width_is_a_hairline(self):
        r = steps.propose("stroke", [("a", 0), ("b", 0.35), ("c", 0.5), ("d", 0.35)], 0.2, None, "mm", 0.12)
        self.assertEqual(r["hairlines"], ["a"])
        self.assertTrue(all(s["value"] > 0 for s in r["steps"]))
        self.assertTrue(all("a" not in [w for w, _v in s["members"]] for s in r["steps"]))

    def test_only_hairlines_make_no_steps(self):
        r = steps.propose("stroke", [("a", 0), ("b", 0)], 0.2, None, "mm", 0.12)
        self.assertEqual((r["hairlines"], r["steps"]), (["a", "b"], []))

    def test_design_mode_skips_step_tokens(self):
        with open(FIXTURE, encoding="utf-8") as f:
            data = json.load(f)
        found = steps.collect(Tokens(data), data, False)
        self.assertFalse([w for w, _v in found["stroke"] if w.startswith("size.")])


class StepsCommandTest(unittest.TestCase):
    def run_steps(self, *args):
        return subprocess.run([sys.executable, SCRIPT, FIXTURE, *args], capture_output=True, encoding="utf-8")

    def test_design_mode_keeps_steps_md(self):
        with tempfile.TemporaryDirectory() as out:
            for name in ("steps.md", "steps.json"):
                with open(os.path.join(out, name), "w", encoding="utf-8") as f:
                    f.write("x")
            result = self.run_steps("--out", out)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("steps.md", "steps.json"):
                with open(os.path.join(out, name), encoding="utf-8") as f:
                    self.assertEqual(f.read(), "x")
            self.assertTrue(os.path.exists(os.path.join(out, "steps-design.md")))
            self.assertTrue(os.path.exists(os.path.join(out, "steps-design.json")))

    def test_source_mode_writes_steps_md(self):
        with tempfile.TemporaryDirectory() as out:
            result = self.run_steps("--out", out, "--source")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(os.path.exists(os.path.join(out, "steps.md")))
            self.assertFalse(os.path.exists(os.path.join(out, "steps-design.md")))

    def test_unknown_ink_fails(self):
        with tempfile.TemporaryDirectory() as out:
            result = self.run_steps("--out", out, "--source", "--ink", "source.palette.nope", "--paper", "source.palette.violet")
            self.assertEqual(result.returncode, 2)
            self.assertIn("source.palette.nope", result.stderr)

    def test_unknown_paper_fails(self):
        with tempfile.TemporaryDirectory() as out:
            result = self.run_steps("--out", out, "--source", "--ink", "source.palette.violet", "--paper", "source.palette.nope")
            self.assertEqual(result.returncode, 2)
            self.assertIn("source.palette.nope", result.stderr)

    def test_ink_without_paper_says_tints_are_skipped(self):
        for flags in (("--ink", "source.palette.violet"), ("--paper", "source.palette.violet")):
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as out:
                result = self.run_steps("--out", out, "--source", *flags)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("--ink and --paper", result.stderr)
                self.assertIn("tint", result.stderr)

    def test_ink_and_paper_together_stay_quiet(self):
        with tempfile.TemporaryDirectory() as out:
            result = self.run_steps("--out", out, "--ink", "palette.violet", "--paper", "palette.paper")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("--ink and --paper", result.stderr)

    def test_hairline_line_in_the_report(self):
        with tempfile.TemporaryDirectory() as out:
            with open(FIXTURE, encoding="utf-8") as f:
                data = json.load(f)
            data["source"]["line-zero"] = {"$type": "number", "$value": 0,
                                          "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "measured"}}}
            path = os.path.join(out, "t.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            result = subprocess.run([sys.executable, SCRIPT, path, "--out", out, "--source"], capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(os.path.join(out, "steps.md"), encoding="utf-8") as f:
                self.assertIn("hairline (0) — kept as QGIS hairline", f.read())


class ColourTest(unittest.TestCase):
    def test_violet_is_not_a_grey(self):
        self.assertTrue(match_colors.hue_conflict("#3c3955", "#343e40"))

    def test_same_colour_matches(self):
        library = {"lib": [("Signal red", "#bc4034"), ("Grey", "#808080")]}
        best = match_colors.best_matches("#bd4135", library)[0]
        self.assertEqual(best["name"], "Signal red")
        self.assertEqual(match_colors.verdict(best["delta_e"]), "close")


if __name__ == "__main__":
    unittest.main()
