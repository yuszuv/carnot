"""Tests for the token format version (formatVersion 1.0) and the migration of 0.x files.

Run: python3 -m unittest tests.test_format -v   (from the skill folder)

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "build_tokens.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from build_tokens import Tokens, require  # noqa: E402


def run_build(data: dict, name: str = "report.md"):
    """Write data to a temp tokens.json, run build_tokens --check, return (the finished process, the file `name`).

    The file is "" when the run wrote none (a crash). The process holds returncode, stdout and stderr."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        out = os.path.join(tmp, "build")
        run = subprocess.run([sys.executable, SCRIPT, path, "--out", out, "--check"], capture_output=True, encoding="utf-8")
        try:
            with open(os.path.join(out, name), encoding="utf-8") as f:
                report = f.read()
        except FileNotFoundError:
            report = ""
        return run, report


def build(data: dict, name: str = "report.md"):
    """run_build, reduced to (exit code, stdout, the file `name`)."""
    run, report = run_build(data, name)
    return run.returncode, run.stdout, report


def fixture(name: str) -> dict:
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as f:
        return json.load(f)


def ext_of(data: dict) -> dict:
    return data["$extensions"]["de.sternprodukt"]


class FormatVersionTest(unittest.TestCase):
    def test_format_1_0_fixture_passes(self):
        code, out, report = build(fixture("format-1-0.json"))
        self.assertEqual(code, 0, out)
        self.assertIn("**Format:** 1.0", report)

    def test_unknown_version_fails(self):
        data = fixture("format-1-0.json"); ext_of(data)["formatVersion"] = "2.0"
        code, out, _ = build(data)
        self.assertEqual(code, 1)
        self.assertIn("formatVersion '2.0' is unknown", out)

    def test_legacy_file_passes_with_migration_warnings(self):   # Review Focus 1
        data = fixture("tailored.json"); ext_of(data)["map"] = {"scale": "1:25000"}
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("**Format:** 0.x", report)
        self.assertIn("group and order", out)
        self.assertIn("(required from format 1.0)", out)
        self.assertIn("needs a widthMeaning", out)
        # Tasks 3–5 add one assertIn each for their "(required from format 1.0)" warning

    def test_require_warns_in_legacy_and_fails_in_1_0(self):
        T = Tokens({}); T.strict = False; require(T, False, "x needed")
        self.assertEqual((T.errors, T.warnings), ([], ["x needed (required from format 1.0)"]))
        T = Tokens({}); T.strict = True; require(T, False, "x needed")
        self.assertEqual(T.errors, ["x needed"])


def symbol_of(data: dict, name: str) -> dict:
    return data["symbol"][name]["$extensions"]["de.sternprodukt"]["symbol"]


class SymbolSchemaTest(unittest.TestCase):
    def test_missing_group_and_order_fail_in_1_0(self):
        data = fixture("format-1-0.json")
        del symbol_of(data, "track")["group"], symbol_of(data, "track")["order"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.track: group and order", out)

    def test_order_must_be_a_number(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["order"] = "first"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("group and order", out)

    def test_same_order_twice_in_a_group_warns(self):
        data = fixture("format-1-0.json"); symbol_of(data, "scale-bar")["group"] = "Transport"
        symbol_of(data, "scale-bar")["order"] = symbol_of(data, "track")["order"]
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("share order", out)

    def test_unknown_form_is_an_error_in_both_versions(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["form"] = "volume"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.track: form 'volume' is not one of", out)
        data = fixture("tailored.json"); symbol_of(data, "track")["form"] = "volume"
        self.assertEqual(build(data)[0], 1)

    def test_ticks_without_tick_length_fails(self):
        data = fixture("format-1-0.json")
        symbol_of(data, "track")["layers"].append({"kind": "ticks", "interval": 3, "tick": {"width": 0.3, "color": "{role.map.track}"}})
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("tick.length", out)

    def test_unknown_layer_kind_is_an_error_not_a_crash(self):
        data = fixture("format-1-0.json")
        symbol_of(data, "track")["layers"].append({"kind": "glow", "color": "{role.map.track}"})
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("unknown layer kind glow", run.stdout)
        self.assertNotIn("Traceback", run.stderr)

    def test_unknown_layer_key_warns(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["layers"][1]["glow"] = 1
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("unknown key glow", out)

    def test_casing_on_a_stroke_step_fails(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["layers"][0]["width"] = "{size.stroke.hairline}"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("casing width needs a clearance-per-side step, {size.stroke.hairline} is stroke", out)

    def test_clearance_step_under_a_line_fails(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["layers"][1]["width"] = "{size.clearance.hairline}"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("line width needs a stroke step, {size.clearance.hairline} is clearance-per-side", out)

    def test_step_without_width_meaning_fails_in_1_0(self):
        data = fixture("format-1-0.json"); del data["size"]["stroke"]["regular"]["$extensions"]["de.sternprodukt"]["widthMeaning"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("needs a widthMeaning", out)

    def test_unknown_width_meaning_fails(self):
        data = fixture("format-1-0.json"); data["size"]["stroke"]["regular"]["$extensions"]["de.sternprodukt"]["widthMeaning"] = "total"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("widthMeaning 'total' of {size.stroke.regular} is not one of", out)

    def test_plain_numbers_need_no_width_meaning(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["layers"][0]["width"] = 0.15
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()


def decide(data: dict, to: str, decision: str = "add", **fields) -> None:
    ext_of(data)["tailoring"]["decisions"].append({"decision": decision, "to": to, "by": "user", "reason": "decided in a round", **fields})


class ExtensionPathTest(unittest.TestCase):
    def test_decision_on_extensions_path_passes(self):
        data = fixture("format-1-0.json")
        decide(data, "$extensions.relief.thematic", "adapt", **{"from": "source.palette.violet"})
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)

    def test_decision_on_missing_extensions_path_fails(self):
        data = fixture("format-1-0.json"); del ext_of(data)["relief"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("'to' $extensions.relief.thematic does not exist", out)

    def test_group_style_unknown_value_fails(self):
        data = fixture("format-1-0.json")
        ext_of(data)["legendGroups"] = {"Transport": {"style": "glyphs"}}
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("legendGroups.Transport.style 'glyphs' is not one of", out)

    def test_group_style_for_unknown_group_warns(self):
        data = fixture("format-1-0.json")
        ext_of(data)["legendGroups"] = {"Mining": {"style": "pictogram"}}
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("legendGroups.Mining has no symbol", out)

    def test_relief_kind_unknown_value_fails(self):
        data = fixture("format-1-0.json")
        ext_of(data)["relief"] = {"thematic": {"kind": "shading"}}
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("relief.thematic.kind 'shading' is not one of", out)

    def test_malformed_symbol_group_does_not_crash(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["group"] = ["Transport"]
        ext_of(data)["legendGroups"] = {"Transport": {"style": "geometric"}}
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("symbol.track: group and order", run.stdout)
        data = fixture("tailored.json"); symbol_of(data, "track")["group"] = ["Transport"]
        ext_of(data)["legendGroups"] = {"Transport": {"style": "geometric"}}
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("symbol.track: group and order", run.stdout)
