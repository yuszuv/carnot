#!/usr/bin/env python3
"""The files kanevas and imhof share must stay byte-identical.

Run: python3 tests/test_shared_copies.py   (from anywhere)   or   python3 -m unittest tests.test_shared_copies

kanevas is the maintained side: change a shared file there, then copy it over to imhof. This test names the pair
and the first line that differs, so the fix is a `cp`.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`. `PAIRS` is a plain
list of [kanevas path, imhof path] arrays.
"""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KANEVAS = os.path.join("plugins", "atelier", "skills", "kanevas")
IMHOF = os.path.join("plugins", "atelier", "skills", "imhof")

PAIRS = [
    (os.path.join(KANEVAS, "scripts", "tokens_io.py"), os.path.join(IMHOF, "scripts", "tokens_io.py")),
    (os.path.join(KANEVAS, "scripts", "map_assets.py"), os.path.join(IMHOF, "scripts", "map_assets.py")),
    (os.path.join(KANEVAS, "scripts", "colorspace.py"), os.path.join(IMHOF, "scripts", "colorspace.py")),
    (os.path.join(KANEVAS, "assets", "templates", "data-sources.yaml"), os.path.join(IMHOF, "assets", "handover", "data-sources.yaml")),
    (os.path.join(KANEVAS, "assets", "templates", "map-style.md"), os.path.join(IMHOF, "assets", "handover", "map-style.md")),
]


def first_difference(left: bytes, right: bytes) -> str:
    """'line 3: <left> | <right>' for the first line that differs, or '' when the files are equal."""
    left_lines, right_lines = left.splitlines(), right.splitlines()
    for number in range(max(len(left_lines), len(right_lines))):
        a = left_lines[number] if number < len(left_lines) else b"(end of file)"
        b = right_lines[number] if number < len(right_lines) else b"(end of file)"
        if a != b:
            return f"line {number + 1}: {a.decode('utf-8', 'replace')!r} | {b.decode('utf-8', 'replace')!r}"
    return "" if left == right else "line endings differ"


class SharedCopiesTest(unittest.TestCase):
    def test_copies_are_identical(self):
        for kanevas, imhof in PAIRS:
            with self.subTest(pair=f"{kanevas} / {imhof}"):
                contents = []
                for path in (kanevas, imhof):
                    full = os.path.join(REPO, path)
                    self.assertTrue(os.path.isfile(full), f"missing: {path}")
                    with open(full, "rb") as f:
                        contents.append(f.read())
                difference = first_difference(*contents)
                self.assertEqual("", difference, f"{kanevas} and {imhof} differ, first at {difference}; "
                                                 "change the kanevas side, then copy it to imhof")


if __name__ == "__main__":
    sys.exit(unittest.main(verbosity=1))
