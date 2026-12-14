"""build_specimens.py keeps cards it did not write, names the sizes section on request, and writes scales without a colon.

Landpartie (Dec 2026): a re-run would have replaced hand-made symbol catalogues, titled the sizes section "Printsize" in a
German page, and shown map.scale as "4500001:n".
Run: python3 -m unittest discover -s tests
"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_specimens  # noqa: E402
from build_tokens import Tokens  # noqa: E402

DATA = {
    "$extensions": {"de.sternprodukt": {"name": "Test"}},
    "palette": {"paper": {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.967, 0, 0], "hex": "#f4f4f4"},
                          "$extensions": {"de.sternprodukt": {"status": "assumed"}}}},
    "map": {"scale": {"$type": "number", "$value": 450000, "$extensions": {"de.sternprodukt": {"unit": "1:n", "status": "derived", "evidence": "fit"}}}},
}
CARD = '<!-- @dsCard group="Map" height=1 -->\n<div class="sp">new</div>\n'


class GuardTest(unittest.TestCase):
    def test_scale_has_no_colon_in_value(self):
        T = Tokens(DATA)
        with redirect_stdout(io.StringIO()):
            view = build_specimens.artifact_tokens(T, DATA, {}, {}, T.design("number"), {}, "abmessungen")
        tok = view["abmessungen"]["tokens"][0]
        self.assertEqual(tok["value"], "450000")
        self.assertTrue(tok["usage"].startswith("scale 1:450000"))
        self.assertNotIn("printsize", view)

    def test_keeps_foreign_card_and_replaces_own(self):
        with tempfile.TemporaryDirectory() as out:
            folder = os.path.join(out, "components", "D01_water")
            os.makedirs(folder)
            mine = '<!-- @dsCard group="Map" height=700 -->\n<style>.sk{}</style>\n<div class="sk">hand-made</div>\n'
            with open(os.path.join(folder, "preview.html"), "w", encoding="utf-8") as f:
                f.write(mine)
            with redirect_stdout(io.StringIO()) as log:
                build_specimens.write(out, "D01_water", CARD, "x")
            self.assertIn("kept", log.getvalue())
            with open(os.path.join(folder, "preview.html"), encoding="utf-8") as f:
                self.assertEqual(f.read(), mine)
            old = '<!-- @dsCard group="Map" height=1 -->\n<div class="sp">\nold generated\n'
            with open(os.path.join(folder, "preview.html"), "w", encoding="utf-8") as f:
                f.write(old)
            build_specimens.write(out, "D01_water", CARD, "x")
            with open(os.path.join(folder, "preview.html"), encoding="utf-8") as f:
                text = f.read()
            self.assertIn("new", text)
            self.assertIn(build_specimens.MARK, text.splitlines()[1])

    def test_force_replaces_a_foreign_card(self):
        with tempfile.TemporaryDirectory() as out:
            folder = os.path.join(out, "components", "D01_water")
            os.makedirs(folder)
            with open(os.path.join(folder, "preview.html"), "w", encoding="utf-8") as f:
                f.write('<!-- @dsCard group="Map" -->\n<div class="sk">hand-made</div>\n')
            build_specimens.FORCE = True
            try:
                build_specimens.write(out, "D01_water", CARD, "x")
            finally:
                build_specimens.FORCE = False
            with open(os.path.join(folder, "preview.html"), encoding="utf-8") as f:
                self.assertIn("new", f.read())


class MalformedLayerTest(unittest.TestCase):
    """Layers `build_tokens --check` reports as broken are left out of the drawings, never a traceback."""

    def test_broken_layers_are_skipped_in_group_cards_and_legend(self):
        def entry(name, form, layers):
            return (("symbol", name), {"$description": name.title()}, {"form": form, "group": "Mixed", "layers": layers})
        good = {"kind": "line", "width": 0.3, "color": "{palette.paper}"}
        symbols = [entry("nokind", "area", [{"color": "{palette.paper}"}, {"width": 0.3, "color": "{palette.paper}"}]),
                   entry("text-in-area", "area", ["fill"]),
                   entry("text-in-line", "line", ["dashed", good]),
                   entry("text-in-point", "point", ["dot"]),
                   entry("road", "line", [good])]
        T = Tokens(DATA)
        cards = build_specimens.group_cards(T, symbols)
        legend = build_specimens.legend_card(T, symbols, "Map")
        self.assertEqual(len(cards), 1)
        self.assertIn("Road", cards[0][1])
        self.assertIn("Road", legend)
        self.assertIn("Text-In-Line", legend)                # its usable layer is still drawn


if __name__ == "__main__":
    unittest.main()
