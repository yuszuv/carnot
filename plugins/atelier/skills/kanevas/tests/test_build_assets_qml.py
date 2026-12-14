"""build_assets.py: one QML layer style per data layer, with the field contract, a visible else class and a greyscale twin.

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
from qgis_test import QGIS, SCRIPTS, needs_qgis, run_qgis  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")
SCRIPT = os.path.join(SCRIPTS, "build_assets.py")
import build_assets  # noqa: E402
import make_fixture  # noqa: E402
import colorspace  # noqa: E402
import tokens_io  # noqa: E402

LAYERS = ["landcover", "water", "roads", "sights", "places"]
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
        names = set(build_assets.map_assets.project_variables(T))
        for layer in LAYERS:
            colour_properties = [(name, expression) for name, expression in data_defined(self.qml(layer))
                                 if name in ("fillColor", "outlineColor")]
            self.assertTrue(colour_properties or layer == "places", layer)
            for name, expression in colour_properties:
                found = re.fullmatch(r"var\('(tok_[a-z0-9_]+)'\)", expression)
                self.assertTrue(found, f"{layer} {name}: {expression}")
                self.assertIn(found.group(1), names)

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
        self.assertIn("styles/*.qml: 5 layers, 10 files", lines)
        self.assertNotIn(build_assets.NO_QGIS_LINE, lines)

    def test_rebuild_is_byte_identical(self):                   # stable_ids
        with tempfile.TemporaryDirectory() as tmp:
            again = os.path.join(tmp, "again")
            self.assertEqual(build(again)[0], 0)
            first, second = tree(self.out), tree(again)
            self.assertEqual(sorted(first), sorted(second))
            self.assertIn("styles/landcover.qml", first)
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
        self.assertEqual(found["grey"], build_assets.grey_hex("#e3d79a"))
        self.assertEqual(found["grey-variable"], build_assets.grey_hex("#e3d79a"))   # the greyscale style ignores the variable


RENDER_SCRIPT = r"""
import os, sys, tempfile
import qgis_run
qgis_run.start()
from qgis.core import QgsExpressionContextUtils, QgsProject, QgsRectangle, QgsVectorLayer
from qgis.PyQt.QtGui import QImage
import make_fixture
out = sys.argv[1]
folder = tempfile.mkdtemp()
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
GEOMETRY = {"polygon": "Polygon", "line": "LineString", "point": "Point"}
KIND = {"String": QMetaType.Type.QString, "Integer": QMetaType.Type.Int, "Real": QMetaType.Type.Double}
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
        first = build_assets.stable_ids(text)
        again = build_assets.stable_ids(text.replace("3f0c1a52-9b1e-4a61-8c33-0d0f6f6a1b01", "11111111-2222-4333-8444-555555555555"))
        self.assertEqual(first, again)                                         # the random values do not matter, the order does
        ids = re.findall(r"\{([0-9a-f-]{36})\}", first)
        self.assertEqual(len(ids), 3)
        self.assertEqual(ids[0], ids[2])
        self.assertNotEqual(ids[0], ids[1])
        import uuid
        self.assertEqual(ids[0], str(uuid.uuid5(uuid.NAMESPACE_URL, "kanevas/0")))
        self.assertEqual(ids[1], str(uuid.uuid5(uuid.NAMESPACE_URL, "kanevas/1")))

    def test_grey_hex_is_rec_709_luma_of_the_gamma_coded_values(self):
        self.assertEqual(build_assets.grey_hex("#ffffff"), "#ffffff")
        self.assertEqual(build_assets.grey_hex("#000000"), "#000000")
        for colour in ("#8fb8d8", "#a8402f", "#2d2a3e"):
            grey = round(colorspace.luma(colour) * 255)
            self.assertEqual(build_assets.grey_hex(colour), f"#{grey:02x}{grey:02x}{grey:02x}")

    def test_grey_library_greys_every_colour_option_and_nothing_else(self):
        xml = '<Option name="color" type="QString" value="143,184,216,255"/><Option name="size" value="1,2,3,4x"/><Option name="d" value="2;1"/>'
        grey = round(colorspace.luma("#8fb8d8") * 255)
        self.assertEqual(build_assets.grey_library(xml),
                         f'<Option name="color" type="QString" value="{grey},{grey},{grey},255"/><Option name="size" value="1,2,3,4x"/>'
                         '<Option name="d" value="2;1"/>')


class ReExecTest(unittest.TestCase):
    def test_qgis_on_this_machine_but_not_in_this_python_runs_the_build_with_qgis_python(self):
        from unittest import mock
        calls = []
        argv = ["tokens.json", "--out", "build", "--data-sources", "data-sources.yaml"]
        with mock.patch.object(build_assets.qgis_run, "qgis_available", return_value=True), \
                mock.patch.object(build_assets.qgis_run, "find_qgis_python", return_value=["/opt/qgis/python3"]), \
                mock.patch.object(build_assets.importlib.util, "find_spec", return_value=None), \
                mock.patch.object(build_assets.subprocess, "call", side_effect=lambda command: calls.append(command) or 7):
            self.assertEqual(build_assets.main(argv), 7)
        self.assertEqual(calls, [["/opt/qgis/python3", os.path.abspath(build_assets.__file__), *argv]])


@needs_qgis
class LayerQmlTest(unittest.TestCase):
    """layer_qml on its own, in QGIS's Python, for layers the mini project does not have."""

    def run_snippet(self, body: str):
        setup = (f"import json, os, sys\nimport build_assets, datasources, tokens_io, map_assets, qgis_run\n"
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
            "print(json.dumps(build_assets.layer_qml(T, layer, variables)))\n")
        symbol = rule_list(json.loads(text))[0].symbol
        self.assertEqual(symbol.get("type"), "fill")
        self.assertEqual([layer.get("class") for layer in symbol.findall("layer")], ["SimpleLine"])

    def test_a_point_class_on_a_polygon_layer_is_refused(self):
        text = self.run_snippet(
            "layer = dict(layers['landcover']); layer['classes'] = {'field': 'kind', 'map': {'wood': 'chapel'}, 'else': 'wood'}\n"
            "try:\n    build_assets.layer_qml(T, layer, variables)\nexcept ValueError as error:\n    print(error)\n")
        self.assertEqual(text, "layer landcover: class chapel is drawn as a marker, which cannot go on a polygon layer")

    def test_a_halo_role_gives_the_labels_a_buffer(self):
        text = self.run_snippet(
            "T.flat['role.text.halo'] = {'$type': 'color', '$value': '{palette.paper}'}\n"
            "variables = map_assets.project_variables(T)\n"
            "print(json.dumps(build_assets.layer_qml(T, layers['places'], variables)))\n")
        root = ET.fromstring(json.loads(text))
        buffer = root.find("labeling/settings/text-style/text-buffer")
        self.assertEqual(buffer.get("bufferDraw"), "1")
        self.assertEqual(buffer.get("bufferColor").split(",")[:3], ["244", "241", "230"])
        self.assertIn(("BufferColor", "var('tok_role_text_halo')"), data_defined_of(root.find("labeling")))

    def test_an_alpha_survives_the_variable(self):
        text = self.run_snippet(
            "T.data['symbol']['water']['$extensions']['de.sternprodukt']['symbol']['layers'][0]['opacity'] = 0.5\n"
            "print(json.dumps(build_assets.layer_qml(T, layers['water'], variables)))\n")
        expressions = [e for name, e in data_defined(json.loads(text)) if name == "fillColor"]
        self.assertEqual(expressions, ["set_color_part(var('tok_role_map_water'), 'alpha', 128)"])


if __name__ == "__main__":
    unittest.main()
