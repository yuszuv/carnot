"""Tests for the type view build_specimens.py writes for the Design System page.

The page drops a style whose fontSize is not px|rem|em|% and shows at most 12 families; a style per
role with its own family and a pt size left the Typography section empty (Dec 2026).
Run: python3 -m unittest discover -s tests
"""
import io
import os
import re
import sys
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_specimens  # noqa: E402
from build_tokens import Tokens  # noqa: E402


def typo(family, px, step):
    return {"$type": "typography",
            "$value": {"fontFamily": [family, "sans-serif"], "fontWeight": 400, "fontSize": {"value": px, "unit": "px"}, "lineHeight": 1.2},
            "$extensions": {"de.sternprodukt": {"printSize": "{size.type.%s}" % step, "status": "derived", "sample": "Ab"}}}


DATA = {
    "$extensions": {"de.sternprodukt": {"name": "Test"}},
    "palette": {"paper": {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.967, 0, 0], "hex": "#f4f4f4"},
                          "$extensions": {"de.sternprodukt": {"status": "assumed"}}}},
    "size": {"type": {"s": {"$type": "number", "$value": 7, "$extensions": {"de.sternprodukt": {"unit": "pt", "status": "derived"}}},
                      "l": {"$type": "number", "$value": 13.5, "$extensions": {"de.sternprodukt": {"unit": "pt", "status": "derived"}}}}},
    "typography": {f"role-{i}": typo("Source Sans 3" if i % 4 else "Source Serif 4", 10 + i, "s" if i % 2 else "l") for i in range(16)},
}


class TypeViewTest(unittest.TestCase):
    def setUp(self):
        self.T = Tokens(DATA)
        typography = {f"typography.{k}": v for k, v in DATA["typography"].items()}
        with redirect_stdout(io.StringIO()):
            self.view = build_specimens.artifact_tokens(self.T, DATA, {}, {}, {}, typography)["type"]

    def test_sizes_are_lengths_the_page_reads(self):
        for group in self.view["groups"]:
            for style in group["styles"]:
                self.assertRegex(style["fontSize"], r"^\d+(\.\d+)?(px|rem|em|%)$")

    def test_one_family_per_typeface_not_per_role(self):
        self.assertEqual(sorted(self.view["families"]), ["source-sans-3", "source-serif-4"])
        self.assertEqual(sum(len(g["styles"]) for g in self.view["groups"]), 16)
        for group in self.view["groups"]:
            self.assertIn(group["family"], self.view["families"])

    def test_print_size_kept_in_usage(self):
        usages = [s["usage"] for g in self.view["groups"] for s in g["styles"]]
        self.assertTrue(all(re.match(r"Print (7|13\.5)pt\. ", u) for u in usages), usages[:2])

    def test_pt_alias_is_not_an_error(self):
        self.assertEqual(build_specimens.size_text(self.T, "{size.type.l}"), "l 13.5")
        self.assertEqual(self.T.errors, [])


if __name__ == "__main__":
    unittest.main()
