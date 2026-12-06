"""Tests for build_specimens.py helpers. Run: python3 -m unittest discover -s tests

For a Ruby reader: these call the script's functions directly, like requiring a file in Minitest.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from build_specimens import size_text  # noqa: E402
from build_tokens import Tokens  # noqa: E402


def number_token(value, unit):
    return {"$type": "number", "$value": value, "$extensions": {"de.sternprodukt": {"unit": unit}}}


class SizeTextTest(unittest.TestCase):
    def tokens(self):
        return Tokens({"size": {"type": {"xs": number_token(6.5, "pt")},
                                "stroke": {"thin": number_token(0.35, "mm")}}})

    def test_pt_step_shows_without_error(self):
        T = self.tokens()
        self.assertEqual(size_text(T, "{size.type.xs}"), "xs 6.5")
        self.assertEqual(T.errors, [])

    def test_mm_step_shows_without_error(self):
        T = self.tokens()
        self.assertEqual(size_text(T, "{size.stroke.thin}"), "thin 0.35")
        self.assertEqual(T.errors, [])

    def test_plain_value_passes_through(self):
        self.assertEqual(size_text(self.tokens(), 0.35), "0.35")


if __name__ == "__main__":
    unittest.main()
