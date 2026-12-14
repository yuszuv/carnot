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


def build(data: dict, name: str = "report.md"):
    """Write data to a temp tokens.json, run build_tokens --check, return (exit code, stdout, the file `name`)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        out = os.path.join(tmp, "build")
        run = subprocess.run([sys.executable, SCRIPT, path, "--out", out, "--check"], capture_output=True, encoding="utf-8")
        with open(os.path.join(out, name), encoding="utf-8") as f:
            report = f.read()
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
        # Tasks 2–5 add one assertIn each for their "(required from format 1.0)" warning

    def test_require_warns_in_legacy_and_fails_in_1_0(self):
        T = Tokens({}); T.strict = False; require(T, False, "x needed")
        self.assertEqual((T.errors, T.warnings), ([], ["x needed (required from format 1.0)"]))
        T = Tokens({}); T.strict = True; require(T, False, "x needed")
        self.assertEqual(T.errors, ["x needed"])


if __name__ == "__main__":
    unittest.main()
