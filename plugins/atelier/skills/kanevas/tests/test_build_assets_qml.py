"""build_assets.py and layer_styles.py: one QML layer style per data layer, with the field contract, a visible else class and a greyscale twin.

Run: python3 -m unittest tests.test_build_assets_qml -v   (from the skill folder)

The input is the mini project, tests/fixtures/mini/. QGIS builds the styles in a subprocess (build_assets.py itself, with
QGIS found); the tests read the files it writes into /tmp. The tests that need QGIS skip themselves without it.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `setUpClass` is `before(:all)`;
`re.finditer` is `String#scan`; an `ET.Element` is a Nokogiri node (`.get("x")` reads an attribute, `.iter("tag")` walks
all descendants).
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS, QGIS_TIMEOUT, SCRIPTS, needs_qgis, run_qgis  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")
SCRIPT = os.path.join(SCRIPTS, "build_assets.py")
import build_assets  # noqa: E402
import layer_styles  # noqa: E402
import qgis_run  # noqa: E402
import datasources  # noqa: E402
import make_fixture  # noqa: E402
import map_assets  # noqa: E402
import colorspace  # noqa: E402
import tokens_io  # noqa: E402

LAYERS = ["landcover", "water", "roads", "sights", "places", "streets"]
COLOUR_VALUE = re.compile(r'(?:(?<=")|(?<=&quot;))(\d+),(\d+),(\d+),(\d+)(?:,rgb:[^"&]*)?(?="|&quot;)')   # r,g,b,a[,rgb:…] as a whole value


def build(out: str, tokens: str = os.path.join(MINI, "tokens.json"), sources: str = os.path.join(MINI, "data-sources.yaml")):
    result = subprocess.run([sys.executable, SCRIPT, tokens, "--out", out, "--data-sources", sources], capture_output=True)
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


def tree(folder: str) -> dict:
    found = {}
    for root, _, names in os.walk(folder):
        for name in names:
            with open(os.path.join(root, name), "rb") as f:
                found[os.path.relpath(os.path.join(root, name), folder)] = f.read()
    return found


class Rule:
    """A <rule> of the rule-based renderer with its symbol."""

    def __init__(self, element, symbol):
        self.filter, self.label = element.get("filter"), element.get("label")
        self.is_else = self.filter == "ELSE"
        self.symbol = symbol
        self.symbol_alpha = float(symbol.get("alpha")) if symbol is not None else None


def rule_list(qml: str) -> list:
    root = ET.fromstring(qml)
    renderer = root.find("renderer-v2")
    symbols = {symbol.get("name"): symbol for symbol in renderer.findall("symbols/symbol")}
    return [Rule(rule, symbols.get(rule.get("symbol"))) for rule in renderer.iter("rule")]


def colours_of(qml: str) -> list:
    """Every colour literal of a QML, as (r, g, b, a)."""
    return [tuple(int(x) for x in match.groups()) for match in COLOUR_VALUE.finditer(qml)]


def data_defined(qml: str) -> list:
    """[(property, expression)] of every data-defined property of every symbol layer of the renderer."""
    root = ET.fromstring(qml)
    found = []
    for properties in root.iter("Option"):
        if properties.get("name") != "properties":
            continue
        for child in properties.findall("Option"):
            expression = next((o.get("value") for o in child.findall("Option") if o.get("name") == "expression"), None)
            if expression is not None:
                found.append((child.get("name"), expression))
    return found


class StyleCase(unittest.TestCase):
    """Builds the mini project once per class and reads its styles."""
    tmp = None

    @classmethod
    def setUpClass(cls):
        if not QGIS:
            raise unittest.SkipTest("QGIS not installed")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = os.path.join(cls.tmp.name, "build")
        cls.code, cls.stdout, cls.stderr = build(cls.out)

    @classmethod
    def tearDownClass(cls):
        if cls.tmp:
            cls.tmp.cleanup()

    def qml(self, name: str, grey: bool = False) -> str:
        with open(os.path.join(self.out, "styles", f"{name}{'.greyscale' if grey else ''}.qml"), encoding="utf-8") as f:
            return f.read()


@needs_qgis
class QmlTest(StyleCase):
    def test_the_build_succeeds_and_writes_two_styles_per_layer(self):
        self.assertEqual(self.code, 0, self.stdout + self.stderr)
        expected = sorted(f"{name}{suffix}.qml" for name in LAYERS for suffix in ("", ".greyscale"))
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "styles"))), expected)

    def test_else_rule_last_and_visible(self):                 # Review Focus 3
        rules = rule_list(self.qml("landcover"))
        self.assertEqual([rule.filter for rule in rules], ["\"kind\" = 'wood'", "\"kind\" = 'heath'", "ELSE"])
        self.assertEqual(rules[-1].is_else, True)
        self.assertGreater(rules[-1].symbol_alpha, 0)
        self.assertEqual([rule.is_else for rule in rules[:-1]], [False, False])
        self.assertEqual([rule.label for rule in rules], ["Wood and copse", "Open heath", "Open heath"])   # the legend text of the class

    def test_a_layer_with_one_class_has_one_visible_rule(self):
        rules = rule_list(self.qml("water"))
        self.assertEqual([(rule.filter, rule.label) for rule in rules], [("TRUE", "Lake and pond")])
        self.assertGreater(rules[0].symbol_alpha, 0)

    def test_every_class_rule_has_its_symbol_of_the_library(self):
        def first_layer(name: str, index: int = 0):
            symbol = rule_list(self.qml(name))[index].symbol
            return symbol.get("type"), [layer.get("class") for layer in symbol.findall("layer")]
        self.assertEqual(first_layer("landcover", 0), ("fill", ["SimpleFill"]))              # wood
        self.assertEqual(first_layer("landcover", 1), ("fill", ["SimpleFill", "PointPatternFill"]))   # heath: ground + marks
        self.assertEqual(first_layer("roads", 0), ("line", ["SimpleLine", "SimpleLine"]))   # road: casing + line
        self.assertEqual(first_layer("roads", 2), ("line", ["SimpleLine"]))                   # the else class, track
        self.assertEqual(first_layer("sights"), ("marker", ["SvgMarker"]))

    def test_colours_bound_to_variables(self):
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        ds = datasources.load(os.path.join(MINI, "data-sources.yaml"))
        names = set(build_assets.map_assets.project_variables(T))
        for entry in ds["layers"]:
            layer = entry["id"]
            colour_properties = [(name, expression) for name, expression in data_defined(self.qml(layer))
                                 if name in ("fillColor", "outlineColor")]
            self.assertTrue(colour_properties or layer == "places", layer)
            for name, expression in colour_properties:
                found = re.fullmatch(r"var\('(tok_[a-z0-9_]+)'\)", expression)
                self.assertTrue(found, f"{layer} {name}: {expression}")
                self.assertIn(found.group(1), names)
            # and the other way round: every colour and width the tokens give as an alias has its variable in the style
            bound = {expression for _, expression in data_defined(self.qml(layer))}
            for expression in expected_bindings(T, entry, names):
                self.assertIn(expression, bound, f"{layer}: {expression} is not bound")

    def test_widths_are_variables_and_an_edge_is_the_line_plus_twice_the_edge(self):
        expressions = [expression for name, expression in data_defined(self.qml("roads")) if name == "outlineWidth"]
        self.assertIn("var('tok_size_stroke_heavy') + 2 * var('tok_size_clearance_hairline')", expressions)   # the casing
        self.assertIn("var('tok_size_stroke_heavy')", expressions)                                           # the line over it
        self.assertIn("var('tok_size_stroke_regular')", expressions)                                         # the track

    def test_static_colour_equals_token(self):
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        water = rule_list(self.qml("water"))[0].symbol.find("layer/Option/Option[@name='color']").get("value")
        red, green, blue, alpha = (int(x) for x in water.split(",")[:4])
        self.assertEqual(f"#{red:02x}{green:02x}{blue:02x}", T.resolve("{role.map.water}")[1])
        self.assertEqual(alpha, 255)
        track_width = rule_list(self.qml("roads"))[2].symbol.find("layer/Option/Option[@name='line_width']").get("value")
        self.assertEqual(float(track_width), 0.5)                          # size.stroke.regular, the static twin of var()

    def test_every_colour_literal_is_a_token_colour_or_nothing(self):
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        tokens = {tuple(int(hex_[i:i + 2], 16) for i in (1, 3, 5))
                  for hex_ in (colour for path, token in {**T.of_type("palette.", "color"), **T.of_type("role.", "color")}.items()
                               for colour in [T.resolve("{" + path + "}")[1]])}
        for layer in LAYERS:
            for red, green, blue, alpha in colours_of(self.qml(layer)):
                self.assertTrue((red, green, blue) in tokens or alpha == 0, f"{layer}: {(red, green, blue, alpha)}")

    def test_field_contract_comment_on_second_line(self):
        lines = self.qml("landcover").splitlines()
        self.assertTrue(lines[0].startswith("<!DOCTYPE qgis"))
        self.assertEqual(lines[1], "<!-- field contract: kind:String -->")
        self.assertEqual(self.qml("places").splitlines()[1], "<!-- field contract: name:String -->")
        self.assertEqual(self.qml("roads").splitlines()[1], "<!-- field contract: class:String -->")
        ET.fromstring(self.qml("roads"))                       # the comment keeps the file well-formed

    def test_reference_scale_is_map_scale(self):
        for layer in LAYERS:
            root = ET.fromstring(self.qml(layer))
            self.assertEqual(root.find("renderer-v2").get("referencescale"), "25000", layer)
            self.assertEqual(root.get("symbologyReferenceScale"), "25000", layer)

    def test_roads_are_drawn_by_symbol_levels_so_edges_lie_under_all_lines(self):
        self.assertEqual(ET.fromstring(self.qml("roads")).find("renderer-v2").get("symbollevels"), "1")
        road = rule_list(self.qml("roads"))[0].symbol
        self.assertEqual([layer.get("pass") for layer in road.findall("layer")], ["0", "1"])

    def test_the_style_carries_symbology_labeling_and_rendering_only(self):
        self.assertEqual(ET.fromstring(self.qml("places")).get("styleCategories"), "Symbology|Labeling|Rendering")

    def test_labels_come_from_the_typography_token(self):
        root = ET.fromstring(self.qml("places"))
        style = root.find("labeling/settings/text-style")
        self.assertEqual(style.get("fieldName"), "name")
        self.assertEqual(style.get("fontFamily"), "DejaVu Sans")
        self.assertEqual(style.get("fontSize"), "8")                      # printSize 8pt …
        self.assertEqual(style.get("fontSizeUnit"), "Point")              # … in points (R8)
        self.assertEqual(style.get("fontWeight"), "400")
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        ink = T.resolve("{role.text.primary}")[1]
        self.assertEqual(tuple(int(x) for x in style.get("textColor").split(",")[:3]),
                         tuple(int(ink[i:i + 2], 16) for i in (1, 3, 5)))
        expressions = [value for name, value in data_defined_of(root.find("labeling")) if name == "Color"]
        self.assertEqual(expressions, ["var('tok_role_text_primary')"])
        self.assertEqual(root.get("labelsEnabled"), "1")
        self.assertEqual(ET.fromstring(self.qml("water")).get("labelsEnabled"), "0")

    def test_no_halo_token_means_no_buffer(self):
        style = ET.fromstring(self.qml("places")).find("labeling/settings/text-style")
        self.assertEqual(style.find("text-buffer").get("bufferDraw"), "0")

    def test_leftover_colours_in_the_labeling_are_neutral(self):
        labeling = self.qml("places").split("<labeling", 1)[1].split("</labeling>")[0]
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        ink = T.resolve("{role.text.primary}")[1]
        allowed = tuple(int(ink[i:i + 2], 16) for i in (1, 3, 5))
        for red, green, blue, alpha in colours_of(labeling):
            self.assertTrue((red, green, blue) == allowed or (red, green, blue, alpha) == (0, 0, 0, 0), (red, green, blue, alpha))

    def test_no_overlay_function_in_any_style(self):
        for layer in LAYERS:
            for grey in (False, True):
                self.assertNotIn("overlay_", self.qml(layer, grey))

    def test_greyscale_style_has_luma_greys_and_no_variables(self):
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        for layer in LAYERS:
            text = self.qml(layer, True)
            self.assertNotIn("var(", text, layer)
            self.assertEqual(data_defined(text), [], layer)
            for red, green, blue, alpha in colours_of(text):
                self.assertTrue(red == green == blue or alpha == 0, f"{layer}: {(red, green, blue, alpha)}")
        water = rule_list(self.qml("water", True))[0].symbol.find("layer/Option/Option[@name='color']").get("value")
        grey = colorspace.luma(T.resolve("{role.map.water}")[1])
        self.assertEqual(int(water.split(",")[0]), round(grey * 255))
        text_colour = ET.fromstring(self.qml("places", True)).find("labeling/settings/text-style").get("textColor")
        self.assertEqual(int(text_colour.split(",")[0]), round(colorspace.luma(T.resolve("{role.text.primary}")[1]) * 255))

    def test_greyscale_keeps_the_rules_and_the_else_class(self):
        self.assertEqual([(r.filter, r.label) for r in rule_list(self.qml("landcover", True))],
                         [(r.filter, r.label) for r in rule_list(self.qml("landcover"))])

    def test_the_summary_names_the_styles(self):
        lines = self.stdout.splitlines()
        self.assertIn("styles/*.qml: 6 layers, 12 files", lines)
        self.assertNotIn(build_assets.NO_QGIS_LINE, lines)
        self.assertNotIn(build_assets.NO_QGIS_STYLES_LINE, lines)

    def test_rebuild_is_byte_identical(self):                   # stable_ids
        with tempfile.TemporaryDirectory() as tmp:
            again = os.path.join(tmp, "again")
            self.assertEqual(build(again)[0], 0)
            first, second = tree(self.out), tree(again)
            self.assertEqual(sorted(first), sorted(second))
            self.assertIn("styles/landcover.qml", first)
            for name in ("maplibre-style.json", "sprite.png", "sprite.json", "sprite@2x.png", "sprite@2x.json"):
                self.assertIn(name, first)
            self.assertEqual({k: v for k, v in first.items() if k.endswith(".qml")},
                             {k: v for k, v in second.items() if k.endswith(".qml")})
            self.assertEqual(first, second)
        self.assertIsNone(re.search(r"\{(?!uuid5)[0-9a-f]{8}-[0-9a-f]{4}-4", self.qml("landcover")), "no random (version 4) id")

    def test_qml_loads_on_a_fresh_layer(self):                  # loadNamedStyle ok, no warnings from qgis_run.messages()
        code, out, err = run_qgis(LOAD_SCRIPT, self.out, MINI)
        self.assertEqual(code, 0, out + err)
        report = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(sorted(report), sorted(f"{name}{suffix}" for name in LAYERS for suffix in ("", ".greyscale")))
        for name, entry in report.items():
            self.assertTrue(entry["ok"], f"{name}: {entry}")
            self.assertEqual(entry["messages"], [], name)
            self.assertEqual(entry["renderer"], "RuleRenderer", name)
        self.assertEqual(report["landcover"]["rules"], 3)
        self.assertEqual(report["places"]["labelField"], "name")

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_without_data_sources_the_styles_line_says_what_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, SCRIPT, os.path.join(MINI, "tokens.json"), "--out", os.path.join(tmp, "build")],
                                    capture_output=True)
            lines = result.stdout.decode("utf-8").splitlines()
            self.assertEqual(result.returncode, 0)
            self.assertIn("styles/*.qml: not built, give --data-sources", lines)
            self.assertFalse(os.path.exists(os.path.join(tmp, "build", "styles")))

    def test_a_class_that_cannot_be_drawn_refuses_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            sources = os.path.join(tmp, "data-sources.yaml")
            with open(os.path.join(MINI, "data-sources.yaml"), encoding="utf-8") as f:
                text = f.read()
            with open(sources, "w", encoding="utf-8") as f:
                f.write(text.replace("        wood: wood\n", "        wood: chapel\n"))     # a point symbol on a polygon layer
            out = os.path.join(tmp, "build")
            code, stdout, _ = build(out, sources=sources)
            self.assertEqual(code, 1, stdout)
            self.assertIn("error: layer landcover: class chapel is drawn as a marker, which cannot go on a polygon layer", stdout)
            self.assertFalse(os.path.exists(out))

    def test_labels_need_a_print_size_in_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens = os.path.join(tmp, "tokens.json")
            with open(os.path.join(MINI, "tokens.json"), encoding="utf-8") as f:
                data = json.load(f)
            shutil.copytree(os.path.join(MINI, "symbols"), os.path.join(tmp, "symbols"))
            data["typography"]["place"]["$extensions"]["de.sternprodukt"]["printSize"] = "11px"
            with open(tokens, "w", encoding="utf-8") as f:
                json.dump(data, f)
            out = os.path.join(tmp, "build")
            code, stdout, _ = build(out, tokens)
            self.assertEqual(code, 1, stdout)
            self.assertIn("error: typography.place: printSize must be a size in pt like 8pt", stdout)
            self.assertFalse(os.path.exists(out))

    def test_a_value_without_a_class_is_drawn_as_the_else_class_and_follows_the_variable(self):   # Review Focus 3, E1
        code, out, err = run_qgis(RENDER_SCRIPT, self.out)
        self.assertEqual(code, 0, out + err)
        found = dict(line.split(" ", 1) for line in out.strip().splitlines())
        self.assertEqual(found["static"], "#e3d79a")                  # bog has no class: it is drawn as heath (the else class)
        self.assertEqual(found["variable"], "#ff0000")                # var('tok_role_map_heath') overrides the static colour
        self.assertEqual(found["grey"], colorspace.grey_of_hex("#e3d79a"))
        self.assertEqual(found["grey-variable"], colorspace.grey_of_hex("#e3d79a"))   # the greyscale style ignores the variable

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_a_label_only_class_draws_its_labels_and_no_symbol(self):
        # a class whose symbol form is `label` (mini: place) has a rule that draws nothing visible; QGIS labels only the features
        # a rule draws, so without such a rule the labels are on and the map shows none
        for grey in (False, True):
            rules = rule_list(self.qml("places", grey))
            self.assertEqual([(rule.filter, rule.label) for rule in rules], [("TRUE", "Village name")])
            self.assertEqual(rules[0].symbol_alpha, 0)                    # a symbol that draws nothing, not no symbol
        code, out, err = run_qgis(LABEL_SCRIPT, self.out)
        self.assertEqual(code, 0, out + err)
        found = dict(line.split(" ", 1) for line in out.strip().splitlines())
        for style in ("places", "places.greyscale"):
            ink, other = (int(n) for n in found[style].split())
            self.assertGreater(ink, 20, f"{style}: no label pixel")
            self.assertEqual(other, 0, f"{style}: something besides the label is drawn")


RENDER_SCRIPT = r"""
import os, sys, tempfile
import qgis_run
qgis_run.start()
from qgis.core import QgsExpressionContextUtils, QgsProject, QgsRectangle, QgsVectorLayer
from qgis.PyQt.QtGui import QImage
import make_fixture
out = sys.argv[1]
folder = make_fixture.scratch_dir()
gpkg = make_fixture.make(folder)
x, y = make_fixture.X0 + 4100, make_fixture.Y0 + 3000          # inside the bog polygon, which has no class
extent = QgsRectangle(x, y, x + 100, y + 100)

def dominant(style, variable=None):
    layer = QgsVectorLayer(gpkg + "|layername=landcover", "landcover", "ogr")
    message, ok = layer.loadNamedStyle(os.path.join(out, "styles", style + ".qml"))
    assert ok, message
    project = QgsProject()
    project.setCrs(layer.crs())
    project.addMapLayer(layer)
    if variable:
        QgsExpressionContextUtils.setProjectVariable(project, "tok_role_map_heath", variable)
    png = os.path.join(folder, "bog.png")
    qgis_run.render_map(project, extent, 50, 50, 100, png)
    image = QImage(png)
    counts = {}
    for i in range(0, image.width(), 3):
        for j in range(0, image.height(), 3):
            name = image.pixelColor(i, j).name()
            counts[name] = counts.get(name, 0) + 1
    return max(counts, key=counts.get)

print("static", dominant("landcover"))
print("variable", dominant("landcover", "#ff0000"))
print("grey", dominant("landcover.greyscale"))
print("grey-variable", dominant("landcover.greyscale", "#ff0000"))
"""


LABEL_SCRIPT = r"""
import os, sys, tempfile
import qgis_run
qgis_run.start()
from qgis.core import QgsProject, QgsRectangle, QgsVectorLayer
from qgis.PyQt.QtGui import QImage
import make_fixture
out = sys.argv[1]
folder = make_fixture.scratch_dir()
gpkg = make_fixture.make(folder)
x, y = make_fixture.X0 + 1200, make_fixture.Y0 + 1050          # Kieselbach, a place: the class `place` is label only
extent = QgsRectangle(x - 500, y - 500, x + 500, y + 500)

for style in ("places", "places.greyscale"):
    layer = QgsVectorLayer(gpkg + "|layername=places", "places", "ogr")
    message, ok = layer.loadNamedStyle(os.path.join(out, "styles", style + ".qml"))
    assert ok, message
    project = QgsProject()
    project.setCrs(layer.crs())
    project.addMapLayer(layer)
    png = os.path.join(folder, style + ".png")
    qgis_run.render_map(project, extent, 40, 40, 300, png)
    image = QImage(png)
    ink = other = 0
    for i in range(image.width()):
        for j in range(image.height()):
            colour = image.pixelColor(i, j)
            if colour.alpha() == 0 or colour.name() == "#ffffff":
                continue
            if max(colour.red(), colour.green(), colour.blue()) < 128:          # the dark ink of the label (role.text.primary)
                ink += 1
            elif abs(colour.red() - colour.green()) > 40 or abs(colour.green() - colour.blue()) > 40:
                other += 1                                                      # a colour that is no grey of the ink: a symbol
    print(style, ink, other)
"""

def expected_bindings(T, entry: dict, names: set) -> set:
    """The var() expressions a layer's style must hold: one for every colour and width of its symbols that is an alias with
    a project variable. Read from the tokens by the keys each kind of symbol layer uses (the rules of the QML, written out)."""
    colours = {"line": ("color",), "fill": ("color", "outline"), "marker": ("color", "outline", "labelColor"), "hatch": ("color",),
               "pattern": ("color", "ground"), "ticks": ()}
    widths = {"line": ("width",), "fill": ("outlineWidth",), "marker": ("size", "outlineWidth"), "hatch": ("width",),
              "pattern": (), "ticks": ()}
    classes = [entry["content"]] if "content" in entry else [name for name, _ in datasources.class_rules(entry)]
    groups = {".".join(path): group for path, group in tokens_io.groups_with(T.data, "symbol")}
    found = set()

    def call(value):
        match = tokens_io.ALIAS.match(value) if isinstance(value, str) else None
        name = tokens_io.variable_name(match.group(1)) if match else None
        return f"var('{name}')" if name in names else None

    for name in classes:
        symbol = tokens_io.ext(groups[tokens_io.ALIAS.match(tokens_io.ext(T.data)["content"][name]["symbol"]).group(1)])["symbol"]
        if symbol["form"] == "special":
            found |= {call(symbol.get(key)) for key in ("color", "outline")}
        for layer in build_assets.map_assets.expand_casing(T, symbol["layers"]):
            kind = layer.get("kind", "line")
            found |= {call(layer.get(key)) for key in colours[kind] + widths[kind]}
            if layer.get("widthParts"):
                found.add(f"{call(layer['widthParts'][0])} + 2 * {call(layer['widthParts'][1])}")
                found.discard(call(layer["width"]))
            if kind == "ticks":
                found |= {call(layer["tick"].get(key)) for key in ("color", "width", "length")}
    found.discard(None)
    return found


def data_defined_of(element) -> list:
    """[(property, expression)] of the dd_properties below `element`."""
    found = []
    for properties in element.iter("Option"):
        if properties.get("name") != "properties":
            continue
        for child in properties.findall("Option"):
            expression = next((o.get("value") for o in child.findall("Option") if o.get("name") == "expression"), None)
            if expression is not None:
                found.append((child.get("name"), expression))
    return found


LOAD_SCRIPT = r"""
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsVectorLayer, QgsField, QgsReadWriteContext
from qgis.PyQt.QtCore import QMetaType
out, mini = sys.argv[1], sys.argv[2]
import datasources
ds = datasources.load(os.path.join(mini, "data-sources.yaml"))
GEOMETRY = datasources.GEOMETRIES
KIND = {name: getattr(QMetaType.Type, member) for name, member in datasources.FIELD_TYPES.items()}
report = {}
for entry in ds["layers"]:
    for suffix in ("", ".greyscale"):
        layer = QgsVectorLayer(GEOMETRY[entry["geometry"]], entry["id"], "memory")
        layer.dataProvider().addAttributes([QgsField(n, KIND[t]) for n, t in entry["fields"].items()])
        layer.updateFields()
        with qgis_run.messages() as got:
            message, ok = layer.loadNamedStyle(os.path.join(out, "styles", entry["id"] + suffix + ".qml"))
        renderer = layer.renderer()
        labeling = layer.labeling()
        report[entry["id"] + suffix] = {
            "ok": ok, "messages": got + ([message] if message else []),
            "renderer": renderer.type() if renderer else None,
            "rules": len(renderer.rootRule().children()) if renderer and renderer.type() == "RuleRenderer" else None,
            "labelField": labeling.settings().fieldName if labeling else None}
print(json.dumps(report))
"""


class PureTest(unittest.TestCase):
    """What needs no QGIS."""

    def test_stable_ids_map_each_uuid_to_one_fixed_value_in_order_of_first_use(self):
        text = 'a="{3f0c1a52-9b1e-4a61-8c33-0d0f6f6a1b01}" b="{aaaaaaaa-0000-4000-8000-000000000001}" c="{3f0c1a52-9b1e-4a61-8c33-0d0f6f6a1b01}"'
        first = layer_styles.stable_ids(text)
        again = layer_styles.stable_ids(text.replace("3f0c1a52-9b1e-4a61-8c33-0d0f6f6a1b01", "11111111-2222-4333-8444-555555555555"))
        self.assertEqual(first, again)                                         # the random values do not matter, the order does
        ids = re.findall(r"\{([0-9a-f-]{36})\}", first)
        self.assertEqual(len(ids), 3)
        self.assertEqual(ids[0], ids[2])
        self.assertNotEqual(ids[0], ids[1])
        import uuid
        self.assertEqual(ids[0], str(uuid.uuid5(uuid.NAMESPACE_URL, "kanevas/0")))
        self.assertEqual(ids[1], str(uuid.uuid5(uuid.NAMESPACE_URL, "kanevas/1")))

    def test_stable_ids_keep_a_uuid5(self):
        # a symbol-layer id layer_styles names (and a label mask's reference to it) is a uuid5 already: it stays as it is
        import uuid
        named = str(uuid.uuid5(uuid.NAMESPACE_URL, "kanevas/roads/0/0"))
        first = str(uuid.uuid5(uuid.NAMESPACE_URL, "kanevas/0"))
        text = f'id="{named}" key="{{aaaaaaaa-0000-4000-8000-000000000001}}" ref="roads_x;{named}"'
        self.assertEqual(layer_styles.stable_ids(text), f'id="{named}" key="{{{first}}}" ref="roads_x;{named}"')

    def test_layer_id_is_the_data_sources_id_and_long_enough_to_be_kept(self):
        # QGIS 4.4 gives a layer a new id when it reads a project and the stored id has ten characters or fewer
        self.assertEqual(layer_styles.layer_id("roads"), layer_styles.layer_id("roads"))
        self.assertTrue(layer_styles.layer_id("roads").startswith("roads_"))
        self.assertGreater(len(layer_styles.layer_id("a")), 10)
        self.assertNotEqual(layer_styles.layer_id("roads"), layer_styles.layer_id("water"))

    def test_grey_of_hex_is_rec_709_luma_of_the_gamma_coded_values(self):
        self.assertEqual(colorspace.grey_of_hex("#ffffff"), "#ffffff")
        self.assertEqual(colorspace.grey_of_hex("#000000"), "#000000")
        for colour in ("#8fb8d8", "#a8402f", "#2d2a3e"):
            grey = round(colorspace.luma(colour) * 255)
            self.assertEqual(colorspace.grey_of_hex(colour), f"#{grey:02x}{grey:02x}{grey:02x}")

    def test_grey_library_greys_every_colour_option_and_nothing_else(self):
        xml = '<Option name="color" type="QString" value="143,184,216,255"/><Option name="size" value="1,2,3,4x"/><Option name="d" value="2;1"/>'
        grey = round(colorspace.luma("#8fb8d8") * 255)
        self.assertEqual(layer_styles.grey_library(xml),
                         f'<Option name="color" type="QString" value="{grey},{grey},{grey},255"/><Option name="size" value="1,2,3,4x"/>'
                         '<Option name="d" value="2;1"/>')


class StyleErrorTest(unittest.TestCase):
    def test_an_unexpected_shape_in_a_style_is_blamed_on_its_layer_not_on_tokens_json(self):
        from unittest import mock
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        ds = datasources.load(os.path.join(MINI, "data-sources.yaml"))
        with mock.patch.object(layer_styles, "layer_qml", side_effect=KeyError("kind")):
            texts = layer_styles.styles_texts(T, ds, "<library/>", {})
        self.assertEqual(texts, {})
        self.assertIn("layer landcover: the style could not be built: KeyError: 'kind'", T.errors)
        self.assertFalse([line for line in T.errors if "tokens.json" in line])

    def test_fields_that_is_no_mapping_is_an_error_of_the_data_sources_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            sources = os.path.join(tmp, "data-sources.yaml")
            with open(os.path.join(MINI, "data-sources.yaml"), encoding="utf-8") as f:
                text = f.read()
            with open(sources, "w", encoding="utf-8") as f:
                f.write(text.replace("    layer: water\n    geometry: polygon\n    fields:\n      name: String\n",
                                     "    layer: water\n    geometry: polygon\n    fields: [name]\n"))
            out = os.path.join(tmp, "build")
            result = subprocess.run([sys.executable, SCRIPT, os.path.join(MINI, "tokens.json"), "--out", out, "--data-sources", sources],
                                    capture_output=True, env={**os.environ, "KANEVAS_NO_QGIS": "1"})
            stdout = result.stdout.decode("utf-8")
            self.assertEqual(result.returncode, 1, stdout)
            self.assertIn("error: layer water: fields must be a mapping of name", stdout)
            self.assertNotIn("malformed", stdout)
            self.assertNotIn("Traceback", result.stderr.decode("utf-8"))
            self.assertFalse(os.path.exists(out))

    def test_a_data_sources_shape_the_checks_did_not_expect_is_not_blamed_on_the_tokens(self):
        from unittest import mock
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        ds = datasources.load(os.path.join(MINI, "data-sources.yaml"))
        with mock.patch.object(datasources, "validate", side_effect=AttributeError("no items")):
            build_assets.portable_texts(T, ds)
        self.assertEqual(T.errors, ["the data-sources file is malformed: AttributeError: no items"])


@unittest.skipUnless(os.name == "posix", "the wrapper is a shell script")
class ReExecGuardTest(unittest.TestCase):
    def test_a_qgis_python_that_cannot_import_qgis_ends_the_build_without_styles(self):
        # a real run, no mocks: KANEVAS_QGIS_PYTHON names a Python that hides qgis, as does the one that starts the build
        with tempfile.TemporaryDirectory() as tmp:
            hide = os.path.join(tmp, "hide")
            os.makedirs(hide)
            with open(os.path.join(hide, "sitecustomize.py"), "w", encoding="utf-8") as f:
                f.write("import sys\nsys.modules['qgis'] = None\n")           # import qgis fails, find_spec("qgis") is None
            wrapper = os.path.join(tmp, "python-without-qgis")
            with open(wrapper, "w", encoding="utf-8") as f:
                f.write(f'#!/bin/sh\nPYTHONPATH={hide} exec {sys.executable} "$@"\n')
            os.chmod(wrapper, 0o755)
            env = {**os.environ, "KANEVAS_QGIS_PYTHON": wrapper, "PYTHONPATH": hide}
            env.pop("KANEVAS_NO_QGIS", None)
            env.pop(build_assets.REEXEC, None)
            out = os.path.join(tmp, "build")
            result = subprocess.run([sys.executable, SCRIPT, os.path.join(MINI, "tokens.json"), "--out", out,
                                     "--data-sources", os.path.join(MINI, "data-sources.yaml")],
                                    capture_output=True, env=env, timeout=QGIS_TIMEOUT)
            stdout = result.stdout.decode("utf-8")
            self.assertEqual(result.returncode, 0, stdout + result.stderr.decode("utf-8"))
            lines = stdout.splitlines()
            self.assertIn(build_assets.NO_QGIS_STYLES_LINE if qgis_run.tool("rsvg-convert") else build_assets.NO_QGIS_LINE, lines)
            self.assertTrue(any("cannot import qgis" in line for line in lines), lines)
            self.assertTrue(os.path.isfile(os.path.join(out, "qgis-symbols.xml")))
            self.assertFalse(os.path.exists(os.path.join(out, "styles")))


class ReExecTest(unittest.TestCase):
    def test_qgis_on_this_machine_but_not_in_this_python_runs_the_build_with_qgis_python(self):
        from unittest import mock
        calls = []
        argv = ["tokens.json", "--out", "build", "--data-sources", "data-sources.yaml"]
        with mock.patch.object(build_assets.qgis_run, "qgis_available", return_value=True), \
                mock.patch.object(build_assets.qgis_run, "find_qgis_python", return_value=["/opt/qgis/python3"]), \
                mock.patch.object(build_assets.importlib.util, "find_spec", return_value=None), \
                mock.patch.object(build_assets.subprocess, "call", side_effect=lambda command, env: calls.append((command, env[build_assets.REEXEC])) or 7):
            self.assertEqual(build_assets.main(argv), 7)
        self.assertEqual(calls, [(["/opt/qgis/python3", os.path.abspath(build_assets.__file__), *argv], "1")])   # and the child is told


@needs_qgis
class LayerQmlTest(unittest.TestCase):
    """layer_qml on its own, in QGIS's Python, for layers the mini project does not have."""

    def run_snippet(self, body: str):
        setup = (f"import json, os, sys\nimport layer_styles, datasources, tokens_io, map_assets, qgis_run\n"
                 f"MINI = {MINI!r}\n"
                 "T = tokens_io.load(os.path.join(MINI, 'tokens.json'))\n"
                 "ds = datasources.load(os.path.join(MINI, 'data-sources.yaml'))\n"
                 "variables = map_assets.project_variables(T)\n"
                 "layers = {e['id']: e for e in ds['layers']}\n")
        code, out, err = run_qgis(setup + body)
        self.assertEqual(code, 0, out + err)
        return out.strip().splitlines()[-1]

    def test_a_line_class_on_a_polygon_layer_becomes_a_fill_symbol_with_the_line_inside(self):
        text = self.run_snippet(
            "layer = dict(layers['landcover']); layer['classes'] = {'field': 'kind', 'map': {'wood': 'track'}, 'else': 'wood'}\n"
            "print(json.dumps(layer_styles.layer_qml(T, layer, variables, scale=25000)))\n")
        symbol = rule_list(json.loads(text))[0].symbol
        self.assertEqual(symbol.get("type"), "fill")
        self.assertEqual([layer.get("class") for layer in symbol.findall("layer")], ["SimpleLine"])

    def test_a_rule_names_its_content_class_and_has_only_the_legend_text_of_the_tokens(self):
        # layout_kit reads both: the class from the description, the legend text from the label (none: the legend refuses it)
        text = self.run_snippet(
            "del T.data['$extensions']['de.sternprodukt']['content']['heath']['legend']\n"
            "print(json.dumps(layer_styles.layer_qml(T, layers['landcover'], variables, scale=25000)))\n")
        rules = ET.fromstring(json.loads(text)).find("renderer-v2").iter("rule")
        self.assertEqual([(rule.get("description"), rule.get("label", "")) for rule in rules],      # QGIS leaves out an empty label
                         [("wood", "Wood and copse"), ("heath", ""), ("heath", "")])

    def test_a_point_class_on_a_polygon_layer_is_refused(self):
        text = self.run_snippet(
            "layer = dict(layers['landcover']); layer['classes'] = {'field': 'kind', 'map': {'wood': 'chapel'}, 'else': 'wood'}\n"
            "try:\n    layer_styles.layer_qml(T, layer, variables, scale=25000)\nexcept ValueError as error:\n    print(error)\n")
        self.assertEqual(text, "layer landcover: class chapel is drawn as a marker, which cannot go on a polygon layer")

    def test_a_halo_role_gives_the_labels_a_buffer(self):
        text = self.run_snippet(
            "T.flat['role.text.halo'] = {'$type': 'color', '$value': '{palette.paper}'}\n"
            "variables = map_assets.project_variables(T)\n"
            "print(json.dumps(layer_styles.layer_qml(T, layers['places'], variables, scale=25000)))\n")
        root = ET.fromstring(json.loads(text))
        buffer = root.find("labeling/settings/text-style/text-buffer")
        self.assertEqual(buffer.get("bufferDraw"), "1")
        self.assertEqual(buffer.get("bufferColor").split(",")[:3], ["244", "241", "230"])
        self.assertIn(("BufferColor", "var('tok_role_text_halo')"), data_defined_of(root.find("labeling")))

    def test_a_hatch_follows_its_colour_and_width_variables(self):
        text = self.run_snippet(
            "meta = tokens_io.ext(T.data)\n"
            "meta['content']['scrub'] = {'label': 'Scrub', 'symbol': '{symbol.scrub}', 'legend': 'Scrub'}\n"
            "T.data['symbol']['scrub'] = {'$description': 'Scrub', '$extensions': {'de.sternprodukt': {'symbol': {'form': 'area',\n"
            "    'group': 'Land', 'order': 9, 'layers': [{'kind': 'hatch', 'color': '{role.map.road}', 'width': '{size.stroke.heavy}',\n"
            "    'angle': 45, 'spacing': 1.5}]}}}}\n"
            "layer = dict(layers['water']); layer['content'] = 'scrub'\n"
            "print(json.dumps(layer_styles.layer_qml(T, layer, variables, scale=25000)))\n")
        qml = json.loads(text)
        self.assertEqual([layer.get("class") for layer in rule_list(qml)[0].symbol.findall("layer")], ["LinePatternFill"])
        self.assertEqual(sorted(data_defined(qml)), [("outlineColor", "var('tok_role_map_road')"), ("outlineWidth", "var('tok_size_stroke_heavy')")])
        sub = rule_list(qml)[0].symbol.find("layer/symbol/layer")
        self.assertEqual(sub.get("class"), "SimpleLine")
        options = {o.get("name"): o.get("value") for o in sub.findall("Option/Option")}
        self.assertEqual(options["line_color"].split(",")[:3], ["168", "64", "47"])     # the static twin: role.map.road
        self.assertEqual(float(options["line_width"]), 0.9)                              # and size.stroke.heavy

    def test_a_symbol_the_library_and_the_tokens_disagree_on_is_refused_not_left_unbound(self):
        text = self.run_snippet(
            "real = layer_styles.content_symbol\n"
            "layer_styles.content_symbol = lambda *args: (lambda found: (found[0], found[1][:-1], found[2]))(real(*args))\n"
            "try:\n    layer_styles.layer_qml(T, layers['roads'], variables, scale=25000)\nexcept ValueError as error:\n    print(error)\n")
        self.assertEqual(text, "layer roads: class road: its symbol has 2 layers in the style library but 1 in tokens.json, "
                               "so its colours cannot be bound to the project variables")

    def test_the_reference_scale_has_no_default(self):
        text = self.run_snippet(
            "try:\n    layer_styles.layer_qml(T, layers['water'], variables)\nexcept TypeError as error:\n    print(error)\n")
        self.assertIn("scale", text)

    def test_an_alpha_survives_the_variable(self):
        text = self.run_snippet(
            "T.data['symbol']['water']['$extensions']['de.sternprodukt']['symbol']['layers'][0]['opacity'] = 0.5\n"
            "print(json.dumps(layer_styles.layer_qml(T, layers['water'], variables, scale=25000)))\n")
        expressions = [e for name, e in data_defined(json.loads(text)) if name == "fillColor"]
        self.assertEqual(expressions, ["set_color_part(var('tok_role_map_water'), 'alpha', 128)"])

    def test_tokens_without_media_keep_halo_everywhere(self):              # Review Focus 1: tokens of 0.10 draw as 0.10 did
        text = self.run_snippet(
            "T.flat['role.text.halo'] = {'$type': 'color', '$value': '{palette.paper}'}\n"
            "variables = map_assets.project_variables(T)\n"
            "print(json.dumps(layer_styles.layer_qml(T, layers['places'], variables, scale=25000)))\n")
        buffer = ET.fromstring(json.loads(text)).find("labeling/settings/text-style/text-buffer")
        self.assertEqual(buffer.get("bufferDraw"), "1")
        import web_style
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        T.flat["role.text.halo"] = {"$type": "color", "$value": "{palette.paper}"}
        ds = datasources.load(os.path.join(MINI, "data-sources.yaml"))
        role_hex = {path: T.resolve(token["$value"])[1] for path, token in T.of_type("role.", "color").items()}
        colors = map_assets.maplibre_colors(map_assets.check_palette(T, T.of_type("palette.", "color"), ""), role_hex)
        label = web_style.maplibre_style(T, ds, colors, map_assets.maplibre_sizes(T))["layers"][-1]
        self.assertEqual(label["paint"]["text-halo-color"], "#f4f1e6")

    def test_a_knockout_never_masks_its_own_layer(self):              # R14: a street name does not cut its own road band
        text = self.run_snippet(
            "tokens_io.ext(T.data['typography']['place'])['knockout'] = True\n"
            "roads = dict(layers['roads']); roads['labels'] = {'field': 'class', 'typography': 'typography.place'}\n"
            "ds['layers'] = [roads if layer['id'] == 'roads' else layer for layer in ds['layers']]\n"
            "library = map_assets.qgis_xml(T, list(tokens_io.groups_with(T.data, 'symbol')), layer_styles.symbol_prefix(T))\n"
            "texts = layer_styles.styles_texts(T, ds, library, variables)\n"
            "print(json.dumps([texts['styles/roads.qml'], texts['styles/roads.greyscale.qml'],\n"
            "                  layer_styles.layer_id('roads'), layer_styles.layer_id('landcover')]))\n")
        *qmls, roads, landcover = json.loads(text)
        for qml in qmls:
            mask = ET.fromstring(qml).find("labeling/settings/text-style/text-mask")
            self.assertEqual(mask.get("maskEnabled"), "1")
            named = mask.get("maskedSymbolLayers")
            self.assertNotIn(roads, named)
            self.assertIn(landcover, named)                                   # the heath's pattern is still knocked out

    def test_screen_only_halo_not_in_qml(self):
        text = self.run_snippet(
            "T.flat['role.text.halo'] = {'$type': 'color', '$value': '{palette.paper}',\n"
            "                            '$extensions': {'de.sternprodukt': {'media': ['screen']}}}\n"
            "variables = map_assets.project_variables(T)\n"
            "print(json.dumps(layer_styles.layer_qml(T, layers['places'], variables, scale=25000)))\n")
        root = ET.fromstring(json.loads(text))
        self.assertEqual(root.find("labeling/settings/text-style/text-buffer").get("bufferDraw"), "0")
        self.assertNotIn("BufferColor", [name for name, _ in data_defined_of(root.find("labeling"))])


if __name__ == "__main__":
    unittest.main()
