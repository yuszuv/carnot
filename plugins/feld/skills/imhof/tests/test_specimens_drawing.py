"""How build_specimens.py draws symbols: hatch angles as QGIS reads them, the content of point symbols.

Neuruppin (Dec 2026): a hatch at 90° came out horizontal in the specimens, while QGIS draws it vertical;
the legend showed numbered sights, information and parking as empty discs.
Run: python3 -m unittest discover -s tests
"""
import math
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_specimens  # noqa: E402
from build_tokens import Tokens, qgis_xml  # noqa: E402

COLOUR = {"$type": "color", "$value": {"colorSpace": "oklch", "components": [0.4, 0.1, 290], "hex": "#5a4a8a"},
          "$extensions": {"de.sternprodukt": {"status": "measured"}}}
PAPER = {"$type": "color", "$value": {"colorSpace": "oklch", "components": [1, 0, 0], "hex": "#ffffff"},
         "$extensions": {"de.sternprodukt": {"status": "assumed"}}}


def tokens():
    return Tokens({"palette": {"violet": COLOUR, "paper": PAPER}})


def hatch_direction(svg: str) -> tuple:
    """Direction of the pattern line on screen (x right, y down), after the pattern transform."""
    line = re.search(r'<line x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)"', svg)
    x1, y1, x2, y2 = (float(v) for v in line.groups())
    angle = math.radians(float(re.search(r'rotate\(([-\d.]+)\)', svg).group(1)))
    dx, dy = x2 - x1, y2 - y1
    return (dx * math.cos(angle) - dy * math.sin(angle), dx * math.sin(angle) + dy * math.cos(angle))


class HatchAngleTest(unittest.TestCase):
    """QGIS LinePatternFill: 0° horizontal, 90° vertical, angles counter-clockwise."""

    def draw(self, angle):
        layer = {"kind": "hatch", "color": "{palette.violet}", "angle": angle, "spacing": 1.5, "width": 0.15}
        return hatch_direction(build_specimens.area_svg(tokens(), [layer], "x"))

    def test_zero_is_horizontal(self):
        dx, dy = self.draw(0)
        self.assertAlmostEqual(dy, 0, places=6)

    def test_ninety_is_vertical(self):
        dx, dy = self.draw(90)
        self.assertAlmostEqual(dx, 0, places=6)

    def test_forty_five_rises_to_the_right(self):
        dx, dy = self.draw(45)
        self.assertLess(dx * dy, 0)            # screen y grows downwards: rising means dy < 0 where dx > 0


class PointLabelTest(unittest.TestCase):
    LAYERS = [{"kind": "marker", "shape": "square", "size": 4, "color": "{palette.violet}",
               "label": "P", "labelColor": "{palette.paper}"}]

    def test_point_svg_draws_the_label(self):
        svg = build_specimens.point_svg(tokens(), self.LAYERS, 1)
        self.assertRegex(svg, r'<text[^>]*>P</text>')
        self.assertIn("--palette-paper", svg)

    def test_legend_shows_the_label(self):
        symbols = [(("symbol", "parking"), {"$description": "Parking"},
                    {"form": "point", "group": "Traffic", "layers": self.LAYERS})]
        self.assertRegex(build_specimens.legend_card(tokens(), symbols, "Map"), r'<text[^>]*>P</text>')

    def test_label_is_escaped(self):
        layers = [dict(self.LAYERS[0], label="<1>")]
        self.assertIn("&lt;1&gt;", build_specimens.point_svg(tokens(), layers, 1))

    def test_layer_text_names_the_label(self):
        self.assertIn('label "P"', build_specimens.layer_text(tokens(), self.LAYERS))

    def test_qgis_gets_a_font_marker_on_top(self):
        group = {"$description": "Parking",
                 "$extensions": {"de.sternprodukt": {"symbol": {"form": "point", "layers": self.LAYERS}}}}
        xml = qgis_xml(tokens(), [(("symbol", "parking"), group)], "Test")
        self.assertLess(xml.index('class="SimpleMarker"'), xml.index('class="FontMarker"'))
        self.assertIn('name="chr" type="QString" value="P"', xml)
        self.assertIn('pass="1"', xml)


if __name__ == "__main__":
    unittest.main()
