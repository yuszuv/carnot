"""Tests for build_tokens.py. Run: python3 -m unittest discover -s tests (from the skill folder).

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "build_tokens.py")
FIXTURE = os.path.join(HERE, "fixtures", "tailored.json")


def build(data: dict, name: str = "report.md"):
    """Write data to a temp tokens.json, run build_tokens --check, return (exit code, stdout, the file `name`)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w") as f:
            json.dump(data, f)
        out = os.path.join(tmp, "build")
        run = subprocess.run([sys.executable, SCRIPT, path, "--out", out, "--check"], capture_output=True, text=True)
        with open(os.path.join(out, name)) as f:
            report = f.read()
        return run.returncode, run.stdout, report


def fixture() -> dict:
    with open(FIXTURE) as f:
        return json.load(f)


class StepsTest(unittest.TestCase):
    def test_alias_widths_and_casing(self):
        code, out, xml = build(fixture(), "qgis-symbols.xml")
        self.assertEqual(code, 0, out)
        self.assertIn('value="0.5"', xml)     # the line: {size.stroke.regular}
        self.assertIn('value="0.8"', xml)     # the casing: 0.5 + 2 × 0.15

    def test_alias_to_nothing_fails(self):
        data = fixture()
        data["symbol"]["track"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"][1]["width"] = "{size.stroke.nothing}"
        code, out, _xml = build(data, "qgis-symbols.xml")
        self.assertEqual(code, 1)
        self.assertIn("not a number or a number alias", out)

    def test_steps_in_css(self):
        code, out, css = build(fixture(), "tokens.css")
        self.assertIn("--size-stroke-hairline: 0.15mm;", css)


class TailoringTest(unittest.TestCase):
    def test_fixture_passes(self):
        code, out, report = build(fixture())
        self.assertEqual(code, 0, out)
        self.assertIn("| source.palette.red | drop |", report)
        self.assertIn("Decided by assumption", report)

    def test_source_is_not_an_output(self):
        code, out, _report = build(fixture())
        self.assertIn("(1 symbols)", out)   # track only; scale-bar is special, source.symbol.street is skipped

    def test_missing_decision_fails(self):
        data = fixture()
        decisions = data["$extensions"]["de.sternprodukt"]["tailoring"]["decisions"]
        data["$extensions"]["de.sternprodukt"]["tailoring"]["decisions"] = decisions[:1] + decisions[2:]
        code, out, _report = build(data)
        self.assertEqual(code, 1)
        self.assertIn("source.palette.red: no tailoring decision", out)

    def test_target_must_exist(self):
        data = copy.deepcopy(fixture())
        data["$extensions"]["de.sternprodukt"]["tailoring"]["decisions"][2]["to"] = "symbol.nothing"
        code, out, _report = build(data)
        self.assertEqual(code, 1)
        self.assertIn("'to' symbol.nothing does not exist", out)

    def test_unknown_decision_fails(self):
        data = fixture()
        data["$extensions"]["de.sternprodukt"]["tailoring"]["decisions"][0]["decision"] = "maybe"
        code, out, _report = build(data)
        self.assertEqual(code, 1)

    def test_contrast_failure(self):
        data = fixture()
        data["palette"]["paper"]["$value"] = {"colorSpace": "oklch", "components": [0.4, 0.04, 289], "hex": "#4b4863"}
        code, out, _report = build(data)
        self.assertEqual(code, 1)
        self.assertIn("contrast", out)


if __name__ == "__main__":
    unittest.main()
