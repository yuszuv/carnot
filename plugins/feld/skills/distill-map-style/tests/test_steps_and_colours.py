"""Tests for steps.py and match_colors.py. Run: python3 -m unittest discover -s tests

For a Ruby reader: these call the scripts' functions directly, like requiring a file in Minitest.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import match_colors  # noqa: E402
import steps  # noqa: E402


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
