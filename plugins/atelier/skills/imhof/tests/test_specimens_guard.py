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
            folder = os.path.join(out, "components", "AreaSymbols")
            os.makedirs(folder)
            mine = '<!-- @dsCard group="Map" height=700 -->\n<style>.sk{}</style>\n<div class="sk">hand-made</div>\n'
            with open(os.path.join(folder, "preview.html"), "w", encoding="utf-8") as f:
                f.write(mine)
            with redirect_stdout(io.StringIO()) as log:
                build_specimens.write(out, "AreaSymbols", CARD, "x")
            self.assertIn("kept", log.getvalue())
            with open(os.path.join(folder, "preview.html"), encoding="utf-8") as f:
                self.assertEqual(f.read(), mine)
            old = '<!-- @dsCard group="Map" height=1 -->\n<div class="sp">\nold generated\n'
            with open(os.path.join(folder, "preview.html"), "w", encoding="utf-8") as f:
                f.write(old)
            build_specimens.write(out, "AreaSymbols", CARD, "x")
            with open(os.path.join(folder, "preview.html"), encoding="utf-8") as f:
                text = f.read()
            self.assertIn("new", text)
            self.assertIn(build_specimens.MARK, text.splitlines()[1])

    def test_force_replaces_a_foreign_card(self):
        with tempfile.TemporaryDirectory() as out:
            folder = os.path.join(out, "components", "AreaSymbols")
            os.makedirs(folder)
            with open(os.path.join(folder, "preview.html"), "w", encoding="utf-8") as f:
                f.write('<!-- @dsCard group="Map" -->\n<div class="sk">hand-made</div>\n')
            build_specimens.FORCE = True
            try:
                build_specimens.write(out, "AreaSymbols", CARD, "x")
            finally:
                build_specimens.FORCE = False
            with open(os.path.join(folder, "preview.html"), encoding="utf-8") as f:
                self.assertIn("new", f.read())


if __name__ == "__main__":
    unittest.main()
