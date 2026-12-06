"""steps.py: which family a number token joins. Sheet formats, scale-bar lengths and spacings are no
widths; before Dec 2026 they became stroke steps (420 mm, 594 mm, 80 mm). Run: python3 -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import steps  # noqa: E402


class FamilyTest(unittest.TestCase):
    def test_group_decides(self):
        self.assertEqual(steps.family_of("size.stroke.thin", "mm"), "stroke")
        self.assertEqual(steps.family_of("size.symbol.l", "mm"), "symbol")
        self.assertEqual(steps.family_of("size.dash.long", "mm"), "dash")
        self.assertEqual(steps.family_of("source.size.line.rail", "mm"), "stroke")

    def test_name_decides_outside_step_groups(self):
        self.assertEqual(steps.family_of("source.size.poi.diameter", "mm"), "symbol")
        self.assertEqual(steps.family_of("source.size.line.boundary-band", "mm"), "stroke")

    def test_lengths_and_formats_are_no_steps(self):
        for path in ("size.sheet.width", "size.scalebar.length", "size.poi.pair-distance", "source.size.sheet.height"):
            self.assertIsNone(steps.family_of(path, "mm"), path)
        self.assertIsNone(steps.family_of("size.type.s", "pt"))


if __name__ == "__main__":
    unittest.main()
