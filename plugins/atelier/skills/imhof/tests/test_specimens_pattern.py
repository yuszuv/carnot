"""build_specimens.py draws pattern layers and special symbols from their SVG files.

Run: python3 -m unittest tests.test_specimens_pattern -v   (from the skill folder)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "build_specimens.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_specimens  # noqa: E402
from build_tokens import Tokens  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures")


def fixture() -> dict:
    with open(os.path.join(FIXTURES, "format-1-0.json"), encoding="utf-8") as f:
        return json.load(f)


def symbol_of(data: dict, name: str) -> dict:
    return data["symbol"][name]["$extensions"]["de.sternprodukt"]["symbol"]


def specimens(data: dict):
    """Run build_specimens on data (with symbols/ beside it); return (process, {AreaSymbols: the land-use card, Special: the sights card, Legend: the legend})."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        shutil.copytree(os.path.join(FIXTURES, "symbols"), os.path.join(tmp, "symbols"))
        out = os.path.join(tmp, "ds")
        run = subprocess.run([sys.executable, SCRIPT, path, "--out", out], capture_output=True, encoding="utf-8")
        cards = {}
        for name, key in (("D03_land-use", "AreaSymbols"), ("D04_sights", "Special"), ("E0_Legend", "Legend")):
            try:
                with open(os.path.join(out, "components", name, "preview.html"), encoding="utf-8") as f:
                    cards[key] = f.read()
            except FileNotFoundError:
                cards[key] = ""
        return run, cards


class PatternSpecimenTest(unittest.TestCase):
    def test_pattern_specimen_draws_tile_in_ink(self):
        run, cards = specimens(fixture())
        self.assertNotIn("Traceback", run.stderr)
        for name, html in cards.items():
            if name == "Special":
                continue
            self.assertIn('<pattern', html, name)
            self.assertIn('width="2.5"', html, name)             # the cell is the spacing
            self.assertIn("var(--role-map-track, #3c3955)", html, name)   # the ink
            self.assertNotIn("param(", html, name)
        self.assertIn("var(--role-map-meadow, #c9d6a8)", cards["AreaSymbols"])   # the ground, under the pattern

    def test_pattern_tile_is_scaled_to_its_size_and_centred(self):
        T = Tokens(fixture())
        layer = symbol_of(fixture(), "heath")["layers"][0]
        svg = build_specimens.pattern_defs(T, layer, "p1", os.path.join(FIXTURES))
        self.assertIn('<pattern id="p1" width="2.5" height="2.5" patternUnits="userSpaceOnUse"', svg)
        self.assertIn('<symbol id="t-symbols-dot" viewBox="0 0 4 4">', svg)           # the tile, drawn once as a <symbol> …
        self.assertIn('<use href="#t-symbols-dot" width="1.2" height="1.2"', svg)     # … and set at its size
        self.assertIn("translate(0.65 0.65)", svg)

    def test_pattern_angle_turns_the_cell_like_a_hatch(self):
        T = Tokens(fixture())
        layer = dict(symbol_of(fixture(), "heath")["layers"][0], angle=30)
        self.assertIn('patternTransform="rotate(-30)"', build_specimens.pattern_defs(T, layer, "p1", FIXTURES))

    def test_specimens_missing_tile_draws_placeholder(self):
        data = fixture(); symbol_of(data, "heath")["layers"][0]["tile"] = "symbols/none.svg"
        run, cards = specimens(data)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("missing: symbols/none.svg", cards["AreaSymbols"])
        self.assertIn("stroke-dasharray", cards["AreaSymbols"])
        self.assertIn("missing: symbols/none.svg", run.stdout)    # an error line, not an abort


class SpecialSpecimenTest(unittest.TestCase):
    def test_special_symbol_appears_in_specimens(self):
        run, cards = specimens(fixture())
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("M1 7 V3 L4 1 L7 3 V7 Z", cards["Legend"])          # the path of chapel.svg
        self.assertIn('width="4mm" height="4mm"', cards["Legend"])        # set on `size`
        self.assertIn("var(--role-map-wood, #a7bf8a)", cards["Legend"])   # param(fill) takes `color`
        self.assertIn("var(--role-text-primary, #3c3955)", cards["Legend"])   # param(outline) takes `outline`
        self.assertNotIn("param(", cards["Legend"])
        self.assertIn("Chapel", cards["Legend"])
        self.assertIn("M1 7 V3 L4 1 L7 3 V7 Z", cards["Special"])         # the group card draws it too

    def test_special_size_scales_with_the_factor(self):
        T = Tokens(fixture())
        svg = build_specimens.special_svg(T, symbol_of(fixture(), "chapel"), 4, FIXTURES)
        self.assertIn('width="16mm" height="16mm"', svg)

    def test_special_without_svg_key_uses_the_file_named_after_its_id(self):
        T = Tokens(fixture())
        symbol = dict(symbol_of(fixture(), "chapel")); del symbol["svg"]
        self.assertIn("M1 7 V3", build_specimens.special_svg(T, symbol, 1, FIXTURES, "chapel"))
        self.assertEqual(build_specimens.special_svg(T, symbol, 1, FIXTURES, "nothing"), "")

    def test_missing_svg_draws_placeholder(self):
        data = fixture(); symbol_of(data, "chapel")["svg"] = "symbols/none.svg"
        run, cards = specimens(data)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("missing: symbols/none.svg", cards["Legend"])
        self.assertIn("missing: symbols/none.svg", run.stdout)


def drawn_boxes(markup: str) -> list:
    """[(width, height) in mm] of every <svg> set in mm in `markup`, in order."""
    return [(float(w), float(h)) for w, h in re.findall(r'<svg width="([\d.]+)mm" height="([\d.]+)mm"', markup)]


class SpecialShapeTest(unittest.TestCase):
    """`size` is the longer side of a special symbol; the other side follows its drawing (the 20 × 4 scale bar)."""

    def scale_bar(self, size: float) -> dict:
        return dict(symbol_of(fixture(), "scale-bar"), size=size)

    def test_non_square_special_keeps_the_aspect_of_its_drawing(self):
        T = Tokens(fixture())
        self.assertEqual(drawn_boxes(build_specimens.special_svg(T, self.scale_bar(40), 1, FIXTURES)), [(40, 8)])
        self.assertEqual(drawn_boxes(build_specimens.special_svg(T, self.scale_bar(10), 4, FIXTURES)), [(40, 8)])

    def test_tile_without_view_box_takes_its_width_and_height(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "bar.svg"), "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="20mm" height="5mm"><rect width="20" height="5"/></svg>')
            T = Tokens(fixture())
            svg = build_specimens.special_svg(T, {"svg": "bar.svg", "size": 8}, 1, tmp)
        self.assertIn('viewBox="0 0 20 5"', svg)
        self.assertEqual(drawn_boxes(svg), [(8, 2)])

    def test_long_special_stays_inside_its_group_card(self):
        T = Tokens(fixture())
        row, height = build_specimens.symbol_row(T, ("symbol", "scale-bar"), {"$description": "Scale bar"}, self.scale_bar(40),
                                                 FIXTURES, build_specimens.Defs())
        boxes = drawn_boxes(row)
        self.assertEqual(boxes[0], (40, 8))                               # 1:1
        self.assertLessEqual(boxes[1][0], 60)                             # the enlarged view fits its column …
        self.assertGreater(boxes[1][0], 40)
        self.assertIn(f"×{boxes[1][0] / 40:g}", row)                      # … and says by how much
        self.assertLess(height, 200)                                      # the row is as high as its drawing, not a square

    def test_long_special_does_not_overlap_its_legend_label(self):
        data = fixture(); symbol_of(data, "scale-bar")["size"] = 40
        run, cards = specimens(data)
        self.assertEqual(run.returncode, 0, run.stderr)
        legend = cards["Legend"]
        cells = {float(w) for w in re.findall(r'<div style="width:([\d.]+)mm;flex:none">', legend)}
        self.assertEqual(len(cells), 1)                                   # one icon column, labels aligned
        self.assertIn((40, 8), drawn_boxes(legend))
        self.assertGreaterEqual(cells.pop(), 40)                          # the cell holds the whole scale bar


NOT_A_NUMBER = r"(?<![a-z-])-?(nan|inf)(?![a-z])"       # "nanmm", "height=\"nan\"" (not "dominant-baseline")


class OddDrawingTest(unittest.TestCase):
    """A hand-made odd tile or special drawing gets a placeholder and an error line, never a traceback or "nanmm"."""

    SVG = '<svg xmlns="http://www.w3.org/2000/svg" {}>{}</svg>'

    def draw(self, name: str, markup: str, size: float = 4, factor: float = 1) -> tuple:
        """(the special drawing's markup, the error lines, the card's <symbol> block) of one tile file holding `markup`."""
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
                f.write(markup)
            T = Tokens(fixture())
            defs = build_specimens.Defs()
            drawing = build_specimens.special_svg(T, {"svg": name, "size": size}, factor, tmp, "x", defs)
            return drawing, T.errors, defs.markup()

    def test_view_box_nan_draws_placeholder(self):
        for box in ("0 0 inf inf", "0 0 nan nan", "nan 0 8 8", "0 0 8 -inf", "0 0 1e999 1e999"):
            with self.subTest(box=box):
                drawing, errors, symbols = self.draw("a.svg", self.SVG.format(f'viewBox="{box}"', '<circle r="2"/>'))
                self.assertNotRegex(drawing, NOT_A_NUMBER)
                self.assertIn("unreadable: a.svg", drawing)              # the placeholder says why
                self.assertIn("stroke-dasharray", drawing)
                self.assertEqual(symbols, "")
                self.assertEqual(errors, ["unreadable: a.svg (the viewBox is not a finite number)"])

    def test_view_box_nan_in_a_group_card_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "a.svg"), "w", encoding="utf-8") as f:
                f.write(self.SVG.format('viewBox="0 0 inf inf"', '<circle r="2"/>'))
            T = Tokens(fixture())
            row, _height = build_specimens.symbol_row(T, ("symbol", "x"), {"$description": "X"}, {"form": "special", "svg": "a.svg", "size": 4},
                                                      tmp, build_specimens.Defs())
        self.assertNotRegex(row, NOT_A_NUMBER)

    def test_large_special_capped_at_1_to_1(self):
        T = Tokens(fixture())
        bar = dict(symbol_of(fixture(), "scale-bar"), size=100)             # 100 × 20 mm
        row, height = build_specimens.symbol_row(T, ("symbol", "scale-bar"), {"$description": "Scale bar"}, bar, FIXTURES, build_specimens.Defs())
        self.assertEqual(drawn_boxes(row), [(60, 12)])                      # one drawing, its longer side at the cap …
        self.assertIn("capped to 60 mm (1:1 is 100 mm)", row)               # … and the row says so
        self.assertLess(height, 200)
        small, _ = build_specimens.symbol_row(T, ("symbol", "scale-bar"), {"$description": "Scale bar"}, dict(bar, size=30), FIXTURES,
                                              build_specimens.Defs())
        self.assertNotIn("capped", small)                                   # what fits is shown as before
        self.assertEqual(drawn_boxes(small)[0], (30, 6))

    def test_self_closing_svg_draws_placeholder(self):
        for name, markup in (("self", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"/>'),
                             ("nothing left", self.SVG.format('viewBox="0 0 8 8"', '<script>alert(1)</script>'))):
            with self.subTest(name):
                drawing, errors, symbols = self.draw("a.svg", markup)
                self.assertIn("empty drawing: a.svg", drawing)
                self.assertIn("stroke-dasharray", drawing)
                self.assertEqual(symbols, "")
                self.assertEqual(errors, ["empty drawing: a.svg (nothing in it can be drawn)"])

    def test_param_checked_after_substitution(self):
        for name, value in (("fill", "url(param(fill)#a)"), ("outline", "url(param(outline)#a)"),
                            ("default", "url(param(fill) #000#a)")):
            with self.subTest(name):
                _drawing, errors, symbols = self.draw("a.svg", self.SVG.format(
                    'viewBox="0 0 8 8"', f'<rect id="a" width="2" height="2" stroke="red" fill="{value}"/>'))
                self.assertEqual(errors, [])
                self.assertNotIn("fill=", symbols)                          # the attribute is gone, not "url(currentColor#a)"
                self.assertNotIn("url(", symbols)
                self.assertIn('stroke="red"', symbols)
        _drawing, _errors, symbols = self.draw("a.svg", self.SVG.format(
            'viewBox="0 0 8 8"', '<rect width="2" height="2" fill="param(fill) #000" stroke="param(outline)"/>'))
        self.assertIn('fill="currentColor" stroke="var(--sym-outline, currentColor)"', symbols)   # the plain use stays


if __name__ == "__main__":
    unittest.main()
