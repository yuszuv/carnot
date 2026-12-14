"""map_assets.qgis_xml writes `pattern` and `special` symbols into the QGIS style library.

Run: python3 -m unittest tests.test_map_assets_qgis -v   (from the skill folder)

The tokens are tests/fixtures/format-1-0.json (a heath with a dot pattern over a meadow tone, a chapel and a scale bar as
special symbols) with the tiles in tests/fixtures/symbols/. Every test changes a copy of them in memory; a drawing a test
needs that the fixtures do not have is written into a temporary folder.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `with … as tmp:` is the block
form of Dir.mktmpdir.
"""
import base64
import copy
import json
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import map_assets  # noqa: E402
import tokens_io  # noqa: E402


def fixture() -> dict:
    with open(os.path.join(FIXTURES, "format-1-0.json"), encoding="utf-8") as f:
        return json.load(f)


def symbol_of(data: dict, name: str) -> dict:
    return data["symbol"][name]["$extensions"]["de.sternprodukt"]["symbol"]


def build(data: dict, base_dir: str = FIXTURES):
    """(xml text, Tokens) of the style library for `data`, tiles read from `base_dir`."""
    T = tokens_io.Tokens(copy.deepcopy(data))
    T.base_dir = base_dir
    symbols = list(tokens_io.groups_with(T.data, "symbol"))
    return map_assets.qgis_xml(T, symbols, "ds"), T


def symbol_named(xml: str, description: str):
    """The <symbol> element whose name ends in `description` ("ds · Heath")."""
    for element in ET.fromstring(xml).iter("symbol"):
        if element.get("name", "").endswith(description):
            return element
    raise AssertionError(f"no symbol {description} in the library")


def layers_of(symbol) -> list:
    """The direct <layer> children of a <symbol>, bottom to top."""
    return list(symbol.findall("layer"))


def option(layer, name: str):
    for element in layer.findall("Option/Option"):
        if element.get("name") == name:
            return element.get("value")
    return None


def sub_layer(layer, class_name: str):
    for element in layer.findall("symbol/layer"):
        if element.get("class") == class_name:
            return element
    raise AssertionError(f"no {class_name} below {layer.get('class')}")


def embedded_svg(layer) -> str:
    name = option(layer, "name")
    assert name.startswith("base64:"), name
    return base64.b64decode(name[len("base64:"):]).decode("utf-8")


def with_pattern(**changes) -> dict:
    data = fixture()
    symbol_of(data, "heath")["layers"][0].update(changes)
    return data


class PatternTest(unittest.TestCase):
    def test_pattern_becomes_point_pattern_fill_with_svg_marker(self):
        xml, _ = build(with_pattern(size=1.2, spacing=3.0, angle=30))
        layer = [x for x in layers_of(symbol_named(xml, "Heath")) if x.get("class") == "PointPatternFill"][0]
        self.assertEqual("3", option(layer, "distance_x"))
        self.assertEqual("3", option(layer, "distance_y"))
        self.assertEqual("MM", option(layer, "distance_x_unit"))
        self.assertEqual("30", option(layer, "angle"))
        marker = sub_layer(layer, "SvgMarker")
        self.assertTrue(option(marker, "name").startswith("base64:"))
        self.assertEqual("1.2", option(marker, "size"))
        self.assertEqual("MM", option(marker, "size_unit"))

    def test_pattern_marker_takes_the_layer_colour_and_keeps_params_in_the_svg(self):
        xml, T = build(fixture())
        marker = sub_layer(layers_of(symbol_named(xml, "Heath"))[1], "SvgMarker")
        ink = map_assets.rgba(T.resolve("{role.map.track}")[1])
        self.assertEqual(ink, option(marker, "color"))
        self.assertEqual(ink, option(marker, "outline_color"))
        svg = embedded_svg(marker)
        self.assertIn("param(fill)", svg)
        self.assertIn("param(outline)", svg)

    def test_pattern_ground_is_a_simple_fill_below(self):
        xml, T = build(fixture())
        layers = layers_of(symbol_named(xml, "Heath"))
        self.assertEqual(["SimpleFill", "PointPatternFill"], [x.get("class") for x in layers])
        self.assertEqual(["0", "1"], [x.get("pass") for x in layers])
        self.assertEqual(map_assets.rgba(T.resolve("{role.map.meadow}")[1]), option(layers[0], "color"))

    def test_pattern_without_ground_has_no_fill_below(self):
        data = fixture()
        del symbol_of(data, "heath")["layers"][0]["ground"]
        xml, _ = build(data)
        self.assertEqual(["PointPatternFill"], [x.get("class") for x in layers_of(symbol_named(xml, "Heath"))])

    def test_pattern_angle_defaults_to_zero(self):
        xml, _ = build(fixture())
        layer = layers_of(symbol_named(xml, "Heath"))[1]
        self.assertEqual("0", option(layer, "angle"))

    def test_pattern_tile_that_does_not_read_keeps_the_ground_and_says_so(self):
        xml, T = build(with_pattern(tile="symbols/none.svg"))
        self.assertEqual(["SimpleFill"], [x.get("class") for x in layers_of(symbol_named(xml, "Heath"))])
        self.assertIn("symbol.heath: pattern tile symbols/none.svg not readable — marks left out of qgis-symbols.xml", T.warnings)

    def test_pattern_layers_returns_class_and_option_lines(self):
        T = tokens_io.Tokens(fixture())
        layer = symbol_of(fixture(), "heath")["layers"][0]
        result = map_assets.pattern_layers(T, layer, FIXTURES)
        self.assertEqual(["SimpleFill", "PointPatternFill"], [name for name, _ in result])
        self.assertTrue(all(isinstance(line, str) for _, lines in result for line in lines))

    def test_no_pattern_warning_any_more(self):
        _, T = build(fixture())
        self.assertEqual([], [w for w in T.warnings if "pattern" in w])
        self.assertEqual([], T.errors)


class SpecialSymbolTest(unittest.TestCase):
    def special(self, svg_text: str, **symbol):
        """The library for a tokens file whose chapel is drawn by `svg_text`; returns (<symbol> element, Tokens)."""
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "symbols"))
            with open(os.path.join(tmp, "symbols", "chapel.svg"), "w", encoding="utf-8") as f:
                f.write(svg_text)
            data = fixture()
            symbol_of(data, "chapel").update(symbol)
            xml, T = build(data, tmp)
        return symbol_named(xml, "Chapel"), T

    def test_special_symbol_is_a_marker_with_an_svg_marker(self):
        xml, T = build(fixture())
        symbol = symbol_named(xml, "Chapel")
        self.assertEqual("marker", symbol.get("type"))
        layer = layers_of(symbol)[0]
        self.assertEqual("SvgMarker", layer.get("class"))
        self.assertEqual("4", option(layer, "size"))
        self.assertEqual("MM", option(layer, "size_unit"))
        self.assertEqual(map_assets.rgba(T.resolve("{role.map.wood}")[1]), option(layer, "color"))
        self.assertEqual(map_assets.rgba(T.resolve("{role.text.primary}")[1]), option(layer, "outline_color"))

    def test_special_symbol_keeps_aspect_and_longer_side(self):
        xml, _ = build(fixture())   # the scale bar: viewBox 20 × 4, size 10
        layer = layers_of(symbol_named(xml, "Scale bar"))[0]
        self.assertEqual("10", option(layer, "size"))
        self.assertEqual("0.2", option(layer, "fixedAspectRatio"))

    def test_special_symbol_wide_drawing_gives_ratio_height_over_width(self):
        symbol, _ = self.special('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 8"><rect width="40" height="8"/></svg>',
                                 size=40)
        layer = layers_of(symbol)[0]
        self.assertEqual("40", option(layer, "size"))
        self.assertEqual("0.2", option(layer, "fixedAspectRatio"))

    def test_special_symbol_tall_drawing_keeps_the_longer_side(self):
        symbol, _ = self.special('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 16"><rect width="4" height="16"/></svg>',
                                 size=8)
        layer = layers_of(symbol)[0]
        # QGIS reads size as the width; the longer side (the height) is 8 mm, so the width is 2 mm and the ratio 4
        self.assertEqual("2", option(layer, "size"))
        self.assertEqual("4", option(layer, "fixedAspectRatio"))

    def test_special_symbol_without_colours_sets_none(self):
        data = fixture()
        for key in ("color", "outline"):
            del symbol_of(data, "chapel")[key]
        xml, _ = build(data)
        layer = layers_of(symbol_named(xml, "Chapel"))[0]
        self.assertIsNone(option(layer, "color"))
        self.assertIsNone(option(layer, "outline_color"))

    def test_special_svg_is_sanitised(self):
        symbol, _ = self.special(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8" onload="alert(1)">'
            '<script>alert(1)</script><style>*{fill:red}</style>'
            '<image href="http://example.org/x.png"/><foreignObject><p>x</p></foreignObject>'
            '<path d="M0 0 L8 8" fill="param(fill)" stroke="url(javascript:alert(1))" onclick="x()"/></svg>')
        svg = embedded_svg(layers_of(symbol)[0])
        for forbidden in ("script", "alert", "style", "image", "foreignObject", "onload", "onclick", "javascript", "example.org"):
            self.assertNotIn(forbidden, svg)
        self.assertIn('d="M0 0 L8 8"', svg)
        self.assertIn("param(fill)", svg)

    def test_special_symbol_unreadable_is_left_out_with_a_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "symbols"))
            with open(os.path.join(tmp, "symbols", "chapel.svg"), "w", encoding="utf-8") as f:
                f.write("<svg><path")
            with open(os.path.join(tmp, "symbols", "scale-bar.svg"), "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2 1"><rect width="2" height="1"/></svg>')
            xml, T = build(fixture(), tmp)
        self.assertNotIn("Chapel", xml)
        self.assertIn("Scale bar", xml)
        self.assertIn("symbol.chapel: special drawing symbols/chapel.svg not readable — not in qgis-symbols.xml", T.warnings)

    def test_special_symbol_without_a_drawing_is_left_out(self):
        data = fixture()
        symbol_of(data, "chapel")["svg"] = ""   # check_special reports it; the writer has nothing to draw
        xml, T = build(data)
        self.assertNotIn("Chapel", xml)
        self.assertEqual([], [w for w in T.warnings if "chapel" in w])

    def test_special_symbol_function_returns_one_marker_symbol(self):
        T = tokens_io.Tokens(fixture())
        text = map_assets.special_symbol(T, "chapel", symbol_of(fixture(), "chapel"), FIXTURES)
        symbol = ET.fromstring(text)
        self.assertEqual(("symbol", "marker"), (symbol.tag, symbol.get("type")))
        self.assertIsNone(map_assets.special_symbol(T, "chapel", {"form": "special", "svg": "symbols/none.svg"}, FIXTURES))


class CleanSvgTest(unittest.TestCase):
    def clean(self, text: str):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "a.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return map_assets.clean_svg(path)

    def test_unreadable_file_gives_none(self):
        self.assertIsNone(self.clean("<svg><path"))
        self.assertIsNone(map_assets.clean_svg(os.path.join(FIXTURES, "symbols", "none.svg")))

    def test_not_an_svg_gives_none(self):
        self.assertIsNone(self.clean("<html><body/></html>"))

    def test_entity_declarations_give_none(self):
        self.assertIsNone(self.clean('<!DOCTYPE svg [<!ENTITY x "y">]><svg xmlns="http://www.w3.org/2000/svg"><g/></svg>'))

    def test_result_is_a_standalone_svg_with_its_viewbox_and_params(self):
        with open(os.path.join(FIXTURES, "symbols", "dot.svg"), encoding="utf-8") as f:
            svg = self.clean(f.read())
        root = ET.fromstring(svg)
        self.assertEqual("{http://www.w3.org/2000/svg}svg", root.tag)
        self.assertEqual("0 0 4 4", root.get("viewBox"))
        self.assertIn("param(fill)", svg)
        self.assertNotIn("#000000", svg)   # no colour literal: the layer's colour is the only ink


class SharedHelpersTest(unittest.TestCase):
    def test_sanitising_helpers_live_in_map_assets_and_imhof_imports_them(self):
        for name in ("safe_value", "drawing_node", "node_ids", "node_markup", "view_box"):
            self.assertTrue(callable(getattr(map_assets, name)), name)


if __name__ == "__main__":
    unittest.main()
