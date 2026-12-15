"""qgis_project.py: token variables, data layers in order, their two named styles, the ground layer and the three map themes.

Run: python3 -m unittest tests.test_qgis_project -v   (from the skill folder)

The project is built from the real build: build_assets.py runs on the mini project (tests/fixtures/mini/) into a temp
folder and gives styles/ and project-variables.json; make_fixture.make writes the GeoPackage next to it. Each test
assembles a QgsProject() (never the QgsProject.instance()) in a QGIS subprocess (see qgis_test.py) and prints JSON that the
test reads back. Everything is in /tmp and removed at the end; the tests skip themselves without QGIS.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `self.assertEqual(a, b)` is `assert_equal b, a`;
`with self.assertRaises(...)` is the block form of `assert_raises`.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import SCRIPTS, needs_qgis, run_qgis  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")

# Source text run first in every snippet. assemble(paper) → (project, ds, layers, ground): a QgsProject() with the
# variables, the five data layers, their styles, the ground and the themes. pixel(project, x, y, theme=None) renders a
# 20 m square around (x, y) and returns the middle pixel as "#rrggbb" ("#ffffff" for nothing drawn).
SETUP = '''
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import (Qgis, QgsCoordinateReferenceSystem, QgsExpressionContextUtils, QgsProject, QgsRectangle,
                       QgsVectorLayer, QgsMapThemeCollection)
import datasources, make_fixture, qgis_project, tokens_io

ASSETS, DATA = sys.argv[1], sys.argv[2]
MINI = %(mini)r
CRS = "EPSG:25833"
with open(os.path.join(ASSETS, "project-variables.json"), encoding="utf-8") as f:
    VARIABLES = json.load(f)
TOKENS = tokens_io.load(os.path.join(MINI, "tokens.json"))
GROUND = qgis_project.ground_variable(TOKENS)


def assemble(paper="unprinted"):
    project = QgsProject()
    project.setCrs(QgsCoordinateReferenceSystem(CRS))
    qgis_project.apply_variables(project, VARIABLES)
    ds = datasources.load(os.path.join(MINI, "data-sources.yaml"))
    layers = qgis_project.add_layers(project, ds, DATA)
    qgis_project.load_styles(layers, os.path.join(ASSETS, "styles"))
    ground = qgis_project.add_ground(project, ds["project"]["extent"], CRS, os.path.join(DATA, "ground.gpkg"), variable=GROUND)
    qgis_project.make_themes(project, layers, ground, paper)
    return project, ds, layers, ground


def pixel(project, x, y, theme=None):
    from qgis.PyQt.QtGui import QImage
    png = os.path.join(DATA, "pixel.png")
    qgis_run.render_map(project, QgsRectangle(x - 10, y - 10, x + 10, y + 10), 20, 20, 25, png, theme)
    colour = QImage(png).pixelColor(10, 10)
    return colour.name() if colour.alpha() else "#ffffff"
''' % {"mini": MINI}

LAKE = (401750, 5801375)       # the middle of the lake Quellsee (water)
MEADOW = (405800, 5803800)     # inside the project extent, no data under it: only the ground draws here


@needs_qgis
class QgisProjectTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-project-")
        cls.assets, cls.data = os.path.join(cls.tmp, "assets"), os.path.join(cls.tmp, "data")
        built = subprocess.run([sys.executable, os.path.join(SCRIPTS, "build_assets.py"), os.path.join(MINI, "tokens.json"),
                                "--out", cls.assets, "--data-sources", os.path.join(MINI, "data-sources.yaml")],
                               capture_output=True)
        assert built.returncode == 0, built.stdout.decode("utf-8", "replace") + built.stderr.decode("utf-8", "replace")
        code, out, err = run_qgis("import make_fixture; make_fixture.make(sys.argv[1])", cls.data)
        assert code == 0, err

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_snippet(self, code: str):
        """Run `code` after SETUP in QGIS's Python; the last printed line is JSON → its value."""
        status, out, err = run_qgis(SETUP + code, self.assets, self.data)
        self.assertEqual(status, 0, err)
        return json.loads(out.strip().splitlines()[-1])

    def test_variables_set_and_colour_follows(self):
        # also the answer to the open point of Task 4: this project is a QgsProject(), not the instance
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
before = pixel(project, %d, %d)
changed = json.loads(json.dumps(VARIABLES))
changed["tok_role_map_water"]["value"] = "#ff0000"
qgis_project.apply_variables(project, changed)
after = pixel(project, %d, %d)
print(json.dumps({"instance": project is QgsProject.instance(), "before": before, "after": after,
                  "token": VARIABLES["tok_role_map_water"]["value"],
                  "stored": QgsExpressionContextUtils.projectScope(project).variable("tok_role_map_water")}))
''' % (LAKE + LAKE))
        self.assertFalse(found["instance"])
        self.assertEqual(found["before"], found["token"])
        self.assertEqual(found["after"], "#ff0000")
        self.assertEqual(found["stored"], "#ff0000")

    def test_variable_resolves_with_the_project_scope_of_a_project_that_is_not_the_instance(self):
        # Task 4's open point. A QgsProject() resolves var('tok_…') when the render's expression context has its project
        # scope (qgis_run.render_map and a print layout do that); a bare QgsMapSettings has none and draws the static value.
        found = self.run_snippet('''
from qgis.core import QgsMapSettings, QgsMapRendererCustomPainterJob, QgsExpressionContext
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QImage, QPainter
project, ds, layers, ground = assemble()
changed = json.loads(json.dumps(VARIABLES))
changed["tok_role_map_water"]["value"] = "#ff0000"
qgis_project.apply_variables(project, changed)

def draw(with_scope):
    settings = QgsMapSettings()
    settings.setLayers([layers["water"]])
    settings.setDestinationCrs(project.crs())
    settings.setExtent(QgsRectangle(%d - 10, %d - 10, %d + 10, %d + 10))
    settings.setOutputSize(QSize(20, 20))
    if with_scope:
        context = QgsExpressionContext()
        context.appendScope(QgsExpressionContextUtils.projectScope(project))
        settings.setExpressionContext(context)
    image = QImage(20, 20, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0xffffffff)
    painter = QPainter(image)
    QgsMapRendererCustomPainterJob(settings, painter).renderSynchronously()
    painter.end()
    return image.pixelColor(10, 10).name()

print(json.dumps({"bare": draw(False), "scope": draw(True), "static": VARIABLES["tok_role_map_water"]["value"]}))
''' % (LAKE + LAKE))
        self.assertEqual(found["scope"], "#ff0000")
        self.assertEqual(found["bare"], found["static"])

    def test_apply_variables_keeps_foreign_variables(self):
        found = self.run_snippet('''
project = QgsProject()
QgsExpressionContextUtils.setProjectVariable(project, "my_own", "kept")
qgis_project.apply_variables(project, VARIABLES)
scope = QgsExpressionContextUtils.projectScope(project)
print(json.dumps({"own": scope.variable("my_own"), "water": scope.variable("tok_role_map_water"),
                  "numbers": {n: scope.variable(n) == v["value"] for n, v in VARIABLES.items()}}))
''')
        self.assertEqual(found["own"], "kept")
        self.assertEqual(found["water"], "#8fb8d8")
        self.assertTrue(all(found["numbers"].values()), found["numbers"])

    def test_layer_order_follows_data_sources(self):
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
root = project.layerTreeRoot()
top_to_bottom = [(node.layer().customProperty("kanevas/layer")) for node in root.findLayers()]
print(json.dumps({"ids": [layer["id"] for layer in ds["layers"]], "returned": list(layers),
                  "tree": top_to_bottom, "valid": all(l.isValid() for l in layers.values()),
                  "counts": {i: l.featureCount() for i, l in layers.items()},
                  "names": {i: l.name() for i, l in layers.items()}}))
''')
        self.assertEqual(found["returned"], found["ids"])
        self.assertEqual(found["tree"], list(reversed(found["ids"])) + ["ground"])   # the first layer lies at the bottom, the ground under it
        self.assertTrue(found["valid"])
        self.assertEqual(found["counts"], {"landcover": 5, "water": 2, "roads": 4, "sights": 1, "places": 2})

    def test_layers_have_two_named_styles_and_default_is_active(self):
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
print(json.dumps({i: [l.styleManager().styles(), l.styleManager().currentStyle()] for i, l in {**layers, "ground": ground}.items()}))
''')
        for name, (styles, current) in found.items():
            self.assertEqual(sorted(styles), ["default", "greyscale"], name)
            self.assertEqual(current, "default", name)

    def test_load_styles_refuses_a_missing_style_file(self):
        found = self.run_snippet('''
project = QgsProject()
ds = datasources.load(os.path.join(MINI, "data-sources.yaml"))
layers = qgis_project.add_layers(project, ds, DATA)
try:
    qgis_project.load_styles(layers, os.path.join(DATA, "no-styles"))
    error = None
except (OSError, RuntimeError) as e:
    error = str(e)
print(json.dumps(error))
''')
        self.assertIsNotNone(found)
        self.assertIn("landcover", found)

    def test_three_themes_exist(self):
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
print(json.dumps(sorted(project.mapThemeCollection().mapThemes())))
''')
        self.assertEqual(found, ["greyscale", "print", "screen"])

    def test_greyscale_theme_uses_greyscale_styles(self):
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
themes = project.mapThemeCollection()
styles = {t: {r.layer().customProperty("kanevas/layer"): r.currentStyle for r in themes.mapThemeState(t).layerRecords()}
          for t in ("print", "screen", "greyscale")}
print(json.dumps({"styles": styles, "print": pixel(project, %d, %d, "print"), "grey": pixel(project, %d, %d, "greyscale"),
                  "layer_style_after": layers["water"].styleManager().currentStyle()}))
''' % (LAKE + LAKE))
        for theme in ("print", "screen"):
            self.assertEqual(set(found["styles"][theme].values()), {"default"}, theme)
        self.assertEqual(set(found["styles"]["greyscale"].values()), {"greyscale"})
        self.assertEqual(found["print"], "#8fb8d8")
        red, green, blue = (int(found["grey"][i:i + 2], 16) for i in (1, 3, 5))
        self.assertTrue(red == green == blue, found["grey"])
        self.assertEqual(found["layer_style_after"], "default")             # drawing a theme leaves the layers on `default`

    def test_print_theme_hides_ground_on_unprinted_paper(self):
        found = self.run_snippet('''
out = {}
for paper in ("unprinted", "printed"):
    project, ds, layers, ground = assemble(paper)
    themes = project.mapThemeCollection()
    out[paper] = {"visible": {t: [l.customProperty("kanevas/layer") for l in themes.mapThemeVisibleLayers(t)]
                              for t in ("print", "screen", "greyscale")},
                  "pixels": {t: pixel(project, %d, %d, t) for t in ("print", "screen", "greyscale")}}
out["lake"] = pixel(project, %d, %d, "screen")
print(json.dumps({"out": out, "ground": VARIABLES[GROUND]["value"]}))
''' % (MEADOW + LAKE))
        out, ground = found["out"], found["ground"]
        self.assertEqual(out["lake"], "#8fb8d8")                       # the data is drawn over the ground
        unprinted, printed = out["unprinted"], out["printed"]
        self.assertIn("ground", unprinted["visible"]["screen"])
        self.assertNotIn("ground", unprinted["visible"]["print"])
        self.assertNotIn("ground", unprinted["visible"]["greyscale"])
        for theme in ("print", "screen", "greyscale"):
            self.assertIn("ground", printed["visible"][theme])
        self.assertEqual(unprinted["pixels"], {"print": "#ffffff", "screen": ground, "greyscale": "#ffffff"})
        self.assertEqual(printed["pixels"]["print"], ground)
        self.assertEqual(printed["pixels"]["screen"], ground)
        grey = printed["pixels"]["greyscale"]
        self.assertTrue(grey[1:3] == grey[3:5] == grey[5:7] and grey != ground, grey)

    def test_ground_is_one_polygon_over_the_extent_bound_to_the_token(self):
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
box = ground.extent()
renderer = ground.renderer()
symbol_layer = renderer.symbol().symbolLayer(0)
expressions = [symbol_layer.dataDefinedProperties().property(k).expressionString()
               for k in symbol_layer.dataDefinedProperties().propertyKeys()
               if symbol_layer.dataDefinedProperties().property(k).isActive()]
print(json.dumps({"count": ground.featureCount(), "box": [box.xMinimum(), box.yMinimum(), box.xMaximum(), box.yMaximum()],
                  "extent": ds["project"]["extent"], "property": ground.customProperty("kanevas/layer"),
                  "source": ground.source(), "expressions": expressions, "crs": ground.crs().authid(),
                  "geometry": ground.geometryType().name}))
''')
        self.assertEqual(found["count"], 1)
        self.assertEqual(found["box"], found["extent"])
        self.assertEqual(found["property"], "ground")
        self.assertEqual(found["crs"], "EPSG:25833")
        self.assertEqual(found["geometry"], "Polygon")
        self.assertIn("ground.gpkg", found["source"])
        self.assertEqual(found["expressions"], ["var('tok_role_surface_ground')"])

    def test_add_ground_refuses_a_variable_the_project_does_not_have(self):
        found = self.run_snippet('''
project = QgsProject()
try:
    qgis_project.add_ground(project, [0, 0, 10, 10], CRS, os.path.join(DATA, "ground2.gpkg"), variable="tok_nope")
    error = None
except ValueError as e:
    error = str(e)
print(json.dumps(error))
''')
        self.assertIn("tok_nope", found)

    def test_style_from_file_keeps_the_layer_id_property(self):
        # a QML saved from QGIS carries the layer's custom properties (none here): loading it must not wipe kanevas/layer
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
other = QgsVectorLayer("Polygon?crs=EPSG:25833&field=kind:string", "other", "memory")
saved = os.path.join(DATA, "from-qgis.qml")
msg, ok = other.saveNamedStyle(saved)
layer = layers["water"]
qgis_project.style_from_file(layer, saved)
print(json.dumps({"ok": ok, "id": layer.customProperty("kanevas/layer")}))
''')
        self.assertTrue(found["ok"])
        self.assertEqual(found["id"], "water")

    def test_add_ground_wants_the_variable_as_a_keyword(self):
        found = self.run_snippet('''
project = QgsProject()
errors = {}
for name, call in {"missing": lambda: qgis_project.add_ground(project, [0, 0, 10, 10], CRS, os.path.join(DATA, "g3.gpkg")),
                   "positional": lambda: qgis_project.add_ground(project, [0, 0, 10, 10], CRS, os.path.join(DATA, "g3.gpkg"), None)}.items():
    try:
        call()
        errors[name] = None
    except TypeError as e:
        errors[name] = str(e)
layer = qgis_project.add_ground(project, [0, 0, 10, 10], CRS, os.path.join(DATA, "g4.gpkg"), variable=None)
print(json.dumps({"errors": errors, "none": layer.isValid()}))
''')
        self.assertIsNotNone(found["errors"]["missing"])
        self.assertIsNotNone(found["errors"]["positional"])
        self.assertTrue(found["none"])                       # None stays a choice: tokens without a ground

    def test_greyscale_theme_does_not_follow_a_changed_variable(self):
        # E2: the greyscale styles are unbound, so a token variable that changes draws the same grey
        found = self.run_snippet('''
project, ds, layers, ground = assemble("printed")
before = {"lake": pixel(project, %d, %d, "greyscale"), "meadow": pixel(project, %d, %d, "greyscale")}
changed = json.loads(json.dumps(VARIABLES))
changed["tok_role_map_water"]["value"] = "#ff0000"
changed[GROUND]["value"] = "#00ff00"
qgis_project.apply_variables(project, changed)
after = {"lake": pixel(project, %d, %d, "greyscale"), "meadow": pixel(project, %d, %d, "greyscale")}
default = pixel(project, %d, %d, "print")
print(json.dumps({"before": before, "after": after, "default": default}))
''' % (LAKE + MEADOW + LAKE + MEADOW + LAKE))
        self.assertEqual(found["after"], found["before"])
        self.assertEqual(found["default"], "#ff0000")        # the default style does follow, so a leak would show

    def test_make_themes_refuses_an_unknown_paper(self):
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
try:
    qgis_project.make_themes(project, layers, ground, "glossy")
    error = None
except ValueError as e:
    error = str(e)
print(json.dumps(error))
''')
        self.assertIn("glossy", found)

    def test_else_counts_bog(self):
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
print(json.dumps({i: qgis_project.else_counts(l) for i, l in layers.items()}))
''')
        self.assertEqual(found["landcover"], 1)          # the one bog feature has no class of its own
        self.assertEqual(found["roads"], 0)              # both road classes are mapped; the else rule is empty
        self.assertEqual(found["places"], 0)             # one class, no else rule

    def test_else_counts_is_zero_when_the_else_rule_is_inactive(self):
        found = self.run_snippet('''
project, ds, layers, ground = assemble()
land = layers["landcover"]
before = qgis_project.else_counts(land)
for rule in land.renderer().rootRule().children():
    if rule.isElse():
        rule.setActive(False)
print(json.dumps({"before": before, "after": qgis_project.else_counts(land)}))
''')
        self.assertEqual(found["before"], 1)
        self.assertEqual(found["after"], 0)              # an inactive else rule draws nothing: no feature is counted as drawn by it

    def test_else_counts_counts_a_null_value(self):
        found = self.run_snippet('''
from qgis.core import QgsFeature
project, ds, layers, ground = assemble()
land = layers["landcover"]
copy = QgsVectorLayer("Polygon?crs=EPSG:25833&field=kind:string", "copy", "memory")
for value in ("wood", "heath", "bog", None):
    feature = QgsFeature(copy.fields())
    feature.setAttribute("kind", value)
    copy.dataProvider().addFeature(feature)
copy.setRenderer(land.renderer().clone())
print(json.dumps(qgis_project.else_counts(copy)))
''')
        self.assertEqual(found, 2)                       # bog and the empty value; a NULL is not silently dropped

    def test_pin_datum_shift_several_paths(self):
        found = self.run_snippet('''
from qgis.core import QgsDatumTransform
src, dst = QgsCoordinateReferenceSystem("EPSG:25833"), QgsCoordinateReferenceSystem("EPSG:31468")
operations = QgsDatumTransform.operations(src, dst)
if len(operations) < 2:
    print(json.dumps({"skip": "no pair with several transformations in this PROJ"}))
else:
    project = QgsProject()
    proj = qgis_project.pin_datum_shift(project, src, dst)
    context = project.transformContext()
    available = {o.proj: o for o in operations if o.isAvailable}
    print(json.dumps({"proj": proj, "pinned": context.calculateCoordinateOperation(src, dst), "known": proj in available,
                      "gridless": proj in available and not available[proj].grids,
                      "again": qgis_project.pin_datum_shift(QgsProject(), src, dst)}))
''')
        if "skip" in found:
            self.skipTest(found["skip"])
        self.assertTrue(found["proj"].startswith("+proj=pipeline"))
        self.assertEqual(found["pinned"], found["proj"])
        self.assertTrue(found["known"] and found["gridless"])          # one every machine has: no grid file needed
        self.assertEqual(found["again"], found["proj"])                # the same choice on every run

    def test_run_qgis_keeps_the_proj_grid_noise_out_of_stderr(self):
        status, out, err = run_qgis('''
import qgis_run, qgis_project
qgis_run.start()
from qgis.core import QgsProject
print(qgis_project.pin_datum_shift(QgsProject(), "EPSG:25833", "EPSG:31468") is not None)
''')
        self.assertEqual(status, 0, err)
        self.assertNotIn("hgridshift", err)

    def test_pin_datum_shift_one_path_returns_none(self):
        found = self.run_snippet('''
src, dst = QgsCoordinateReferenceSystem("EPSG:25833"), QgsCoordinateReferenceSystem("EPSG:3857")
project = QgsProject()
print(json.dumps({"result": qgis_project.pin_datum_shift(project, src, dst),
                  "pinned": project.transformContext().coordinateOperations()}))
''')
        self.assertIsNone(found["result"])
        self.assertEqual(found["pinned"], {})                          # nothing was pinned


if __name__ == "__main__":
    unittest.main()
