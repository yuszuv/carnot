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
    def test_tint_check_uses_the_one_luma(self):
        import colorspace
        self.assertIs(steps.luma, colorspace.luma)        # one Rec. 709 formula, not a copy that can drift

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


def colour(hex_value):
    return {"$type": "color", "$value": {"colorSpace": "srgb", "components": [0, 0, 0], "hex": hex_value},
            "$extensions": {"de.sternprodukt": {"status": "measured"}}}


def millimetres(value):
    return {"$type": "number", "$value": value, "$extensions": {"de.sternprodukt": {"unit": "mm", "status": "measured"}}}


class StepsFamiliesTest(unittest.TestCase):
    """Values near 0, the hairline sentence, casings as their own family, tint series."""

    def steps_for(self, edit):
        """Run steps.py --source on the fixture after edit(data); return (steps.md text, steps.json)."""
        with open(FIXTURE, encoding="utf-8") as f:
            data = json.load(f)
        data["source"]["palette"]["paper"] = colour("#f4efe3")
        edit(data)
        with tempfile.TemporaryDirectory() as out:
            path = os.path.join(out, "t.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            result = subprocess.run([sys.executable, SCRIPT, path, "--out", out, "--source", "--ink", "source.palette.violet",
                                     "--paper", "source.palette.paper"], capture_output=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(os.path.join(out, "steps.md"), encoding="utf-8") as f:
                text = f.read()
            with open(os.path.join(out, "steps.json"), encoding="utf-8") as f:
                return text, json.load(f)

    def test_values_rounding_to_zero_do_not_crash(self):
        values = [0.004, 0.1, 0.18, 0.35]
        result = steps.propose("stroke", [(f"v{i}", v) for i, v in enumerate(values)], 0.2, None, "mm", 0.12)
        self.assertEqual(result["rounds_to_zero"], [("v0", 0.004)])
        self.assertTrue(all(s["value"] > 0 for s in result["steps"]))
        self.assertFalse(any("v0" in [w for w, _v in s["members"]] for s in result["steps"]), "kept out of the systems")

        def edit(data):
            for i, v in enumerate(values):
                data["source"][f"line-{i}"] = millimetres(v)
        text, _ = self.steps_for(edit)
        self.assertIn("rounds to 0: a hairline, or measure again", text)
        self.assertIn("source.line-0 0.004 mm", text)

    def test_only_values_rounding_to_zero_make_no_steps(self):
        result = steps.propose("stroke", [("a", 0.004), ("b", 0.01)], 0.2, None, "mm", 0.12)
        self.assertEqual((result["steps"], len(result["rounds_to_zero"])), ([], 2))

    def test_no_hairline_sentence_for_type(self):
        lines = steps.listing_lines("type", {"hairlines": ["role.a"], "rounds_to_zero": [("role.b", 0.2)]})
        self.assertNotIn("hairline", " ".join(lines))
        self.assertIn("rounds to 0: measure again", " ".join(lines))

        def edit(data):
            data["source"]["size"] = {"poi": {"diameter": millimetres(0), "edge": millimetres(2.0)}}
        text, _ = self.steps_for(edit)
        self.assertIn("zero values, kept out of the steps: source.size.poi.diameter", text)
        self.assertNotIn("hairline (0)", text, "the hairline sentence belongs to the stroke family")

    def test_hairline_sentence_stays_in_the_stroke_family(self):
        lines = steps.listing_lines("stroke", {"hairlines": ["a"], "rounds_to_zero": []})
        self.assertIn("hairline (0)", " ".join(lines))

    @staticmethod
    def with_casing(data):
        data["source"]["symbol"]["street"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"] = [
            {"kind": "line", "width": 1.3, "color": "{source.palette.violet}"},
            {"kind": "line", "width": 1.0, "color": "{source.palette.red}"}]

    def test_casings_form_the_clearance_family(self):
        text, out = self.steps_for(self.with_casing)
        self.assertIn("{size.clearance.<step>}", text)
        self.assertNotIn("{size.stroke.<step>}", text)
        clearance = out["tokens"]["size"]["clearance"]
        self.assertEqual([v["$value"] for v in clearance.values()], [0.15])
        casing_keys = [k for k in out["replace"] if k.endswith("casing per side")]
        self.assertEqual(len(casing_keys), 1)
        self.assertTrue(out["replace"][casing_keys[0]].startswith("{size.clearance."))
        for step in out["tokens"]["size"]["stroke"].values():
            self.assertNotEqual(step["$value"], 0.15, "the per-side casing is not a stroke")

    def test_proposed_steps_carry_their_width_meaning(self):
        _, out = self.steps_for(self.with_casing)
        meanings = {family: {s["$extensions"]["de.sternprodukt"].get("widthMeaning") for s in group.values()}
                    for family, group in out["tokens"]["size"].items()}
        self.assertEqual(meanings["stroke"], {"stroke"})
        self.assertEqual(meanings["clearance"], {"clearance-per-side"})
        for family in set(meanings) - {"stroke", "clearance"}:
            self.assertEqual(meanings[family], {None}, f"{family} steps are no widths")

    def test_clearance_group_is_a_family(self):
        self.assertEqual(steps.family_of("size.clearance.hairline", "mm"), "clearance")
        self.assertEqual(steps.family_of("source.size.clearance.thin", "mm"), "clearance")

    def tint_data(self, tones):
        def edit(data):
            for name, hex_value in tones:
                data["source"]["palette"][name] = colour(hex_value)
        return edit

    def test_tints_are_listed_by_coverage_descending(self):
        text, out = self.steps_for(self.tint_data([("tone-a", "#b8b4b7"), ("tone-b", "#6e6b7e"), ("tone-c", "#d9d6d2")]))
        proposals = [row["proposal"].split()[0] for row in out["tints"] if row["proposal"].startswith("violet-")]
        percents = [int(name.split("-")[1]) for name in proposals]
        self.assertEqual(percents, sorted(percents, reverse=True))
        self.assertGreaterEqual(len(percents), 3)
        self.assertNotIn("warning", text)

    def test_tint_names_against_lightness_warn(self):
        # violet-40 mixed in OKLab is darker than violet-50 mixed in linear light: the names run against the lightness
        text, _ = self.steps_for(self.tint_data([("tone-a", "#a5a2a8"), ("tone-b", "#b7b3af")]))
        self.assertIn("**warning:** violet-40", text)
        self.assertIn("is darker than violet-50", text)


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
