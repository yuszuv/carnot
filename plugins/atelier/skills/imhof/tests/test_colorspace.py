"""Tests for colorspace.py (numpy only). Run: python3 -m unittest discover -s tests (from the skill folder)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from colorspace import hex_to_rgb, luma, normalise_hex  # noqa: E402


class NormaliseHexTest(unittest.TestCase):
    def test_short_forms_expand(self):
        self.assertEqual(normalise_hex("#FFF"), "#ffffff")
        self.assertEqual(normalise_hex("fff"), "#ffffff")
        self.assertEqual(normalise_hex("#ffff"), "#ffffff")

    def test_full_alpha_is_dropped(self):
        self.assertEqual(normalise_hex("#3C3955FF"), "#3c3955")
        self.assertEqual(normalise_hex("3c3955"), "#3c3955")

    def test_alpha_below_ff_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "alpha"):
            normalise_hex("#3c395580")
        with self.assertRaisesRegex(ValueError, "alpha"):
            normalise_hex("#fff8")

    def test_bad_length_or_digits_are_rejected(self):
        for bad in ("#12345", "#ggg", "", "#", "#1234567"):
            with self.assertRaises(ValueError, msg=bad):
                normalise_hex(bad)

    def test_hex_to_rgb_uses_it(self):
        self.assertEqual(list(hex_to_rgb("#FFF")), [1.0, 1.0, 1.0])
        with self.assertRaises(ValueError):
            hex_to_rgb("#3c395580")


class LumaTest(unittest.TestCase):
    def test_luma_of_white_grey_black(self):
        self.assertEqual(luma("#ffffff"), 1.0)
        self.assertEqual(luma("#000000"), 0.0)
        self.assertLess(abs(luma("#808080") - 0.502), 0.001)

    def test_luma_weights_green_most(self):   # Rec. 709 on the gamma-coded values
        self.assertLess(abs(luma("#00ff00") - 0.7152), 1e-9)
        self.assertLess(abs(luma("#ff0000") - 0.2126), 1e-9)
        self.assertLess(abs(luma("#0000ff") - 0.0722), 1e-9)


if __name__ == "__main__":
    unittest.main()
