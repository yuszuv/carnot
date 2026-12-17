"""layout_kit.py: the page, the main map, the inset with its frame, the scale bar by its ink, the legend from what is drawn,
the credit line.

Run: python3 -m unittest tests.test_layout_kit -v   (from the skill folder)

page_size and nice need no QGIS. The other tests build the styles of the mini project once (build_assets.py into /tmp) and its
GeoPackage (make_fixture), then lay out a sheet in a QGIS subprocess (qgis_test.run_qgis): SETUP below makes the project
(token variables, the five layers in drawing order with their styles, labels on) and every test adds what it checks. Pixels
are read from layouts rendered with qgis_run.render_layout. They skip themselves without QGIS or osgeo.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `self.assertRaises(E)` as a block is
`assert_raises(E) { … }`; `json.loads(text)` is `JSON.parse(text)`.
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
from qgis_test import QGIS, SCRIPTS, run_qgis  # noqa: E402
import layout_kit  # noqa: E402
import make_fixture  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")

# Run first in every QGIS snippet: argv[1] the build folder of build_assets, argv[2] the folder of mini.gpkg.
# project: the mini project with variables, styles and labels on; LAYERS: its data layers, top first (as a map draws them);
# sheet(): an A4 landscape layout "Sheet" with the main map (the whole mini extent at 1:25000) at (10, 10) mm.
SETUP = r'''
import json, os, sys, tempfile
import qgis_run
qgis_run.start()
from qgis.core import QgsCoordinateReferenceSystem, QgsExpressionContextUtils, QgsLayoutItemLabel, QgsProject
from qgis.PyQt.QtGui import QImage
import datasources, layout_kit, make_fixture, qgis_project, tokens_io
BUILD, DATA, MINI = sys.argv[1], sys.argv[2], sys.argv[3]
T = tokens_io.load(os.path.join(MINI, "tokens.json"))
ds = datasources.load(os.path.join(MINI, "data-sources.yaml"))
project = QgsProject()
project.setCrs(QgsCoordinateReferenceSystem("EPSG:25833"))
with open(os.path.join(BUILD, "project-variables.json"), encoding="utf-8") as f:
    qgis_project.apply_variables(project, json.load(f))
layers = qgis_project.add_layers(project, ds, DATA)
qgis_project.load_styles(layers, os.path.join(BUILD, "styles"))
LAYERS = project.layerTreeRoot().checkedLayers()
EXTENT = [400000, 5800000, 406000, 5804000]
X0, Y0 = 400000, 5800000
FOLDER = make_fixture.scratch_dir()


def sheet():
    layout = layout_kit.new_layout(project, "Sheet", "A4 landscape", "unprinted")
    main = layout_kit.add_main_map(layout, EXTENT, 25000, LAYERS, at_mm=(10, 10))
    return layout, main


def render(name, dpi=100):
    png = os.path.join(FOLDER, name + ".png")
    qgis_run.render_layout(project, "Sheet", png, dpi)
    return QImage(png)


def at(image, x_mm, y_mm, dpi=100):
    """The colour of the pixel at (x_mm, y_mm) on the page."""
    return image.pixelColor(int(x_mm / 25.4 * dpi), int(y_mm / 25.4 * dpi))


def on_page(x, y):
    """(x, y) in mm on the page of a point of the mini world (the main map: 1:25000, its top-left corner at (10, 10))."""
    return 10 + (x - X0) / 25, 10 + (Y0 + 4000 - y) / 25
'''


class PageSizeTest(unittest.TestCase):
    def test_page_size_formats(self):
        self.assertEqual(layout_kit.page_size("A4 landscape"), (297.0, 210.0))
        self.assertEqual(layout_kit.page_size("A4"), (210.0, 297.0))
        self.assertEqual(layout_kit.page_size("a3 Portrait"), (297.0, 420.0))
        self.assertEqual(layout_kit.page_size("A0 portrait"), (841.0, 1189.0))
        self.assertEqual(layout_kit.page_size("A6 landscape"), (148.0, 105.0))
        self.assertEqual(layout_kit.page_size("420x297 mm"), (420.0, 297.0))
        self.assertEqual(layout_kit.page_size("500 x 707.5 mm"), (500.0, 707.5))
        for bad in ("A7", "Letter", "A4 sideways", "297x210", "0x210 mm", "", None, "A4 landscape extra"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                layout_kit.page_size(bad)

    def test_nice_rounds_to_one_two_two_and_a_half_or_five(self):
        self.assertEqual(layout_kit.nice(1000, up=False), 1000)
        self.assertEqual(layout_kit.nice(1300, up=False), 1000)
        self.assertEqual(layout_kit.nice(2600, up=False), 2500)
        self.assertEqual(layout_kit.nice(9999, up=False), 5000)
        self.assertEqual(layout_kit.nice(184375, up=True), 200000)
        self.assertEqual(layout_kit.nice(200000, up=True), 200000)
        self.assertEqual(layout_kit.nice(0.3, up=True), 0.5)
        with self.assertRaises(ValueError):
            layout_kit.nice(0, up=True)

    def test_fits_page_allows_the_rounding_and_nothing_more(self):
        page = (297.0, 210.0)
        self.assertTrue(layout_kit.fits_page(page, (0, 0, 297, 210)))
        self.assertTrue(layout_kit.fits_page(page, (-0.005, 10, 297.005, 200)))                  # within FIT_MM
        for box in ((-0.02, 0, 100, 100), (0, -0.02, 100, 100), (200, 0, 97.02, 100), (0, 110, 100, 100.02)):
            self.assertFalse(layout_kit.fits_page(page, box), box)

    def test_legend_columns_are_the_fewest_that_fit(self):
        rows = [(8, 30, 4)] * 7                         # patch column 8 mm, text 30 mm, row 4 mm; gaps 2, 4 and 1.5 mm
        self.assertEqual(layout_kit.legend_columns(rows, 20, 222), (3, 128.0, 15.0))     # 3 rows of 4 mm fit 20 mm, 3 columns
        self.assertEqual(layout_kit.legend_columns(rows, 40, 222), (7, 40.0, 37.0))      # all 7 rows fit 40 mm: one column
        self.assertEqual(layout_kit.legend_columns(rows, 20, 60), (None, 128.0, 15.0))   # the width is short
        self.assertEqual(layout_kit.legend_columns(rows, 3, 500), (None, 304.0, 4.0))    # not even one row fits: the height is


@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class LayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-layout-")
        cls.build = os.path.join(cls.tmp, "build")
        done = subprocess.run([sys.executable, os.path.join(SCRIPTS, "build_assets.py"), os.path.join(MINI, "tokens.json"),
                               "--out", cls.build, "--data-sources", os.path.join(MINI, "data-sources.yaml")], capture_output=True)
        assert done.returncode == 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        make_fixture.make(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_snippet(self, code: str) -> list:
        status, out, err = run_qgis(SETUP + code, self.build, self.tmp, MINI, timeout=180)
        self.assertEqual(status, 0, out + err)
        return out.strip().splitlines()

    def test_the_layout_carries_the_project_scope_and_the_page_is_unprinted(self):
        # one pixel bound to a token variable: the water of the main map follows var('tok_role_map_water') on the sheet
        lines = self.run_snippet('''
layout, main = sheet()
x, y = on_page(X0 + 1750, Y0 + 1375)                    # inside the lake Quellsee
before = render("before")
QgsExpressionContextUtils.setProjectVariable(project, "tok_role_map_water", "#ff0000")
after = render("after")
print(at(before, x, y).name(), at(after, x, y).name(), at(before, 3, 3).alpha())
size = layout.pageCollection().page(0).pageSize()
print(size.width(), size.height(), main.scale(), round(main.sizeWithUnits().width(), 3), round(main.sizeWithUnits().height(), 3))
try:
    layout_kit.add_main_map(layout, [0, 0, 10000, 1000], 25000, LAYERS, at_mm=(10, 10))
except ValueError as error:
    print("ERROR", error)
''')
        self.assertEqual(lines[0], "#8fb8d8 #ff0000 0")
        self.assertEqual(lines[1], "297.0 210.0 25000.0 240.0 160.0")
        self.assertEqual(lines[2], "ERROR the map is 400.0 x 40.0 mm at 1:25000 and does not fit the page of 297 x 210 mm at (10, 10) mm: "
                                   "make the extent smaller or the sheet larger")

    def test_add_page_appends_a_page_of_the_size_of_the_first(self):
        lines = self.run_snippet('''
layout = layout_kit.new_layout(project, "Sheet", "A4 landscape", "unprinted")
tops = [layout_kit.add_page(layout), layout_kit.add_page(layout)]
pages = layout.pageCollection()
print(pages.pageCount(), [(pages.page(n).pageSize().width(), pages.page(n).pageSize().height()) for n in range(3)])
print([round(top, 3) for top in tops] == [round(pages.page(n).pos().y(), 3) for n in (1, 2)], tops[0] > 210)
''')
        self.assertEqual(lines[0], "3 [(297.0, 210.0), (297.0, 210.0), (297.0, 210.0)]")
        self.assertEqual(lines[1], "True True")             # the top of the new page in layout coordinates, below page 1

    def test_the_main_map_follows_its_theme(self):
        lines = self.run_snippet('''
qgis_project.make_themes(project, layers, None, "unprinted")
layout = layout_kit.new_layout(project, "Sheet", "A4 landscape", "unprinted")
main = layout_kit.add_main_map(layout, EXTENT, 25000, LAYERS, at_mm=(10, 10), theme="print")
print(main.followVisibilityPreset(), main.followVisibilityPresetName())
x, y = on_page(X0 + 1750, Y0 + 1375)                    # inside the lake Quellsee
colour = at(render("print"), x, y)
print(colour.name())
main.setFollowVisibilityPresetName("greyscale")          # what a user does in the project: another theme for the map
grey = at(render("grey"), x, y)
print(grey.red() == grey.green() == grey.blue(), grey.name() != colour.name())
''')
        self.assertEqual(lines[0], "True print")
        self.assertEqual(lines[1], "#8fb8d8")
        self.assertEqual(lines[2], "True True")                    # the map is grey: it followed the theme, not its frozen layer set

    def test_the_legend_sample_of_a_label_class_follows_the_token_variables(self):
        lines = self.run_snippet('''
layout, main = sheet()
layout_kit.add_legend(layout, layout_kit.legend_entries(project, main), (10, 175, 222, 20), T)
sample = next(item for item in layout.items() if isinstance(item, QgsLayoutItemLabel) and item.text() == layout_kit.LABEL_SAMPLE)
x, y = sample.positionWithUnits().x(), sample.positionWithUnits().y()
width, height = sample.sizeWithUnits().width(), sample.sizeWithUnits().height()
def reds():
    image = render("sample", 300)
    return sum(1 for i in range(int(x / 25.4 * 300), int((x + width) / 25.4 * 300))
               for j in range(int(y / 25.4 * 300), int((y + height) / 25.4 * 300))
               if image.pixelColor(i, j).red() > 200 and image.pixelColor(i, j).green() < 60)
before = reds()
QgsExpressionContextUtils.setProjectVariable(project, "tok_role_text_primary", "#ff0000")
print(before, reds() > 20)
''')
        self.assertEqual(lines[0], "0 True")

    def test_the_legend_of_a_label_class_is_a_type_specimen_and_no_data_value(self):          # R26c
        lines = self.run_snippet('''
layout, main = sheet()
layout_kit.add_legend(layout, layout_kit.legend_entries(project, main), (10, 175, 222, 20), T)
texts = [item for item in layout.items() if isinstance(item, QgsLayoutItemLabel)]
print(json.dumps(sorted(item.text() for item in texts)))
sample = next(item for item in texts if item.text() == layout_kit.LABEL_SAMPLE)
name = next(item for item in texts if item.text() == "Village name")
print(sample.textFormat() == layout_kit.label_format(layers["places"]),
      name.textFormat() == layout_kit.furniture_format(T, project, "legend"))
sx, nx = sample.positionWithUnits().x(), name.positionWithUnits().x()
s_mid = sample.positionWithUnits().y() + sample.sizeWithUnits().height() / 2
n_mid = name.positionWithUnits().y() + name.sizeWithUnits().height() / 2
print(sx + sample.sizeWithUnits().width() <= nx - layout_kit.PATCH_GAP_MM + 0.01, abs(s_mid - n_mid) < 0.01)
''')
        self.assertEqual(json.loads(lines[0]), sorted(["Wood and copse", "Open heath", "Lake and pond", "Road open to traffic",
                                                       "Farm or forest track", "Chapel or wayside shrine", "Village name", "Aa"]))
        self.assertEqual(lines[1], "True True")             # the sample in the labels' format, the class name in the legend's
        self.assertEqual(lines[2], "True True")             # the sample in the symbol column, on the row of its class name

    def test_the_legend_sample_of_a_label_class_follows_the_halo_variable(self):
        # The mini tokens have no halo: a copy with role.text.halo labels the places with a buffer bound to var('tok_role_text_halo').
        # The legend is set with the mini tokens, so its texts have no buffer and the sample is the one item with a buffer.
        lines = self.run_snippet('''
from qgis.core import QgsVectorLayerSimpleLabeling
import layer_styles, map_assets
data = json.loads(json.dumps(T.data))
data["role"]["text"]["halo"] = {"$type": "color", "$value": "{palette.paper}"}
path = os.path.join(FOLDER, "tokens.json")
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f)
haloed = tokens_io.load(path)
variables = map_assets.project_variables(haloed)
qgis_project.apply_variables(project, variables)
places = next(layer for layer in ds["layers"] if layer["id"] == "places")
layers["places"].setLabeling(QgsVectorLayerSimpleLabeling(layer_styles.label_settings(haloed, places, variables, False)))
layout, main = sheet()
layout_kit.add_legend(layout, layout_kit.legend_entries(project, main), (10, 175, 222, 20), T)
def buffered(item):
    fmt = item.textFormat()                            # a copy: its buffer() is a reference into it
    return fmt.buffer().enabled()
samples = [item for item in layout.items() if isinstance(item, QgsLayoutItemLabel) and buffered(item)]
sample = samples[0]
x, y = sample.positionWithUnits().x(), sample.positionWithUnits().y()
width, height = sample.sizeWithUnits().width(), sample.sizeWithUnits().height()
def reds():
    image = render("halo", 300)
    return sum(1 for i in range(int(x / 25.4 * 300), int((x + width) / 25.4 * 300))
               for j in range(int(y / 25.4 * 300), int((y + height) / 25.4 * 300))
               if image.pixelColor(i, j).red() > 200 and image.pixelColor(i, j).green() < 60)
before = reds()
QgsExpressionContextUtils.setProjectVariable(project, "tok_role_text_halo", "#ff0000")
print(len(samples), before, reds() > 20)
''')
        self.assertEqual(lines[0], "1 0 True")

    def test_furniture_format_has_no_buffer(self):
        # E3: legend, scale bar and credit line never get the halo, even when the tokens give the labels one in print
        lines = self.run_snippet('''
import layer_styles
data = json.loads(json.dumps(T.data))
data["role"]["text"]["halo"] = {"$type": "color", "$value": "{palette.paper}"}
path = os.path.join(FOLDER, "tokens.json")
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f)
haloed = tokens_io.load(path)
def buffered(fmt):                                     # fmt held here: its buffer() is a reference into it
    return fmt.buffer().enabled()
print([buffered(layout_kit.furniture_format(haloed, project, kind)) for kind in ("legend", "credit")],
      buffered(layer_styles.text_format(haloed, "typography.place")))
''')
        self.assertEqual(lines[-1], "[False, False] True")

    def test_inset_clip_source_hidden_and_frame_drawn(self):
        lines = self.run_snippet('''
from qgis.core import QgsFillSymbol
layout, main = sheet()
box = (200, 120, 60, 40)
inset = layout_kit.add_inset(layout, box, EXTENT, 200000, LAYERS, "role.text.primary")
items = {item.id(): item for item in layout.items() if hasattr(item, "id")}
clip, frame = items["inset clip"], items["inset frame"]
clipping = inset.itemClippingSettings()
print(clipping.isActive(), clipping.sourceItem() is clip, frame is not clip, frame.zValue() > max(clip.zValue(), inset.zValue()))
copies = inset.layers()
print(len(copies), sorted({l.renderer().referenceScale() for l in copies}), sorted({l.renderer().referenceScale() for l in LAYERS}),
      all(l.customProperty("kanevas/inset") for l in copies), not set(copies) & set(LAYERS),
      [l.customProperty("kanevas/layer") for l in copies if l.labelsEnabled()], any(l.labelsEnabled() for l in LAYERS))
print(inset.scale(), project.layerTreeRoot().findGroup("inset").itemVisibilityChecked())
clip.setSymbol(QgsFillSymbol.createSimple({"color": "#ff0000", "outline_color": "#ff0000", "outline_width": "1"}))
image = render("inset", 300)
reds = sum(1 for i in range(int(195 / 25.4 * 300), int(265 / 25.4 * 300)) for j in range(int(115 / 25.4 * 300), int(165 / 25.4 * 300))
           if image.pixelColor(i, j).name() == "#ff0000")
print(reds, at(image, 230, 120.05, 300).name(), at(image, 260 - 0.05, 140, 300).name())
''')
        self.assertEqual(lines[0], "True True True True")
        self.assertEqual(lines[1], "6 [-1.0] [25000.0] True True [] True")   # copies at nominal size and without names, the
                                                                             # originals keep the map's scale and their labels
        self.assertEqual(lines[2], "200000.0 False")
        self.assertEqual(lines[3], "0 #2d2a3e #2d2a3e")                  # the clip source is not drawn, the frame is (role.text.primary)

    def test_legend_lists_only_drawn_classes(self):
        lines = self.run_snippet('''
from qgis.core import QgsLayoutItemMap, QgsRectangle
layout, main = sheet()
print(json.dumps(layout_kit.legend_entries(project, main)))
def entries_in(xmin, ymin, xmax, ymax):
    item = layout_kit.map_item(layout, "probe", (10, 10, 20, 20), QgsRectangle(X0 + xmin, Y0 + ymin, X0 + xmax, Y0 + ymax), 25000, LAYERS)
    item.zoomToExtent(QgsRectangle(X0 + xmin, Y0 + ymin, X0 + xmax, Y0 + ymax))
    found = layout_kit.legend_entries(project, item)
    layout.removeLayoutItem(item)
    return found
print(json.dumps(entries_in(400, 2900, 900, 3300)))       # inside the wood only
print(json.dumps(entries_in(4500, 3100, 4650, 3400)))     # inside the bog: no class of its own, drawn as heath by the else rule
entries = layout_kit.legend_entries(project, main)
print(type(entries[0].symbol).__name__, entries[-1].symbol, type(entries[-1].label).__name__)
layers["places"].setLabelsEnabled(False)
print(json.dumps([name for name, _ in layout_kit.legend_entries(project, main)]))
layers["landcover"].renderer().rootRule().children()[0].setLabel("")
try:
    layout_kit.legend_entries(project, main)
except KeyError as error:
    print("ERROR", error.args[0])
''')
        self.assertEqual(json.loads(lines[0]), [["wood", "Wood and copse"], ["heath", "Open heath"], ["water", "Lake and pond"],
                                                ["road", "Road open to traffic"], ["track", "Farm or forest track"],
                                                ["chapel", "Chapel or wayside shrine"], ["place", "Village name"]])
        self.assertEqual(json.loads(lines[1]), [["wood", "Wood and copse"]])
        self.assertEqual(json.loads(lines[2]), [["heath", "Open heath"]])
        self.assertEqual(lines[3], "QgsFillSymbol None QgsTextFormat")    # a patch from the rule's symbol; a label class its type
        self.assertEqual(json.loads(lines[4]), ["wood", "heath", "water", "road", "track", "chapel"])    # labels off: no names drawn
        self.assertEqual(lines[5], "ERROR layer landcover: class wood is drawn but has no legend text (content.wood.legend of the tokens)")

    def test_legend_overflow_raises(self):
        lines = self.run_snippet('''
layout, main = sheet()
entries = layout_kit.legend_entries(project, main)
count = len(layout.items())
try:
    layout_kit.add_legend(layout, entries, (10, 175, 60, 20), T)
except RuntimeError as error:
    print("ERROR", error)
print(len(layout.items()) == count)
layout_kit.add_legend(layout, entries, (10, 175, 222, 20), T)
texts = [item for item in layout.items() if isinstance(item, QgsLayoutItemLabel)]
print(len(texts), len({round(item.positionWithUnits().x(), 3) for item in texts if item.text() != layout_kit.LABEL_SAMPLE}))
print(all(10 - 0.01 <= item.positionWithUnits().x() and item.positionWithUnits().x() + item.sizeWithUnits().width() <= 232 + 0.01
          and 175 - 0.01 <= item.positionWithUnits().y() and item.positionWithUnits().y() + item.sizeWithUnits().height() <= 195 + 0.01
          for item in texts))
print([item.text() for item in sorted(texts, key=lambda i: (round(i.positionWithUnits().x()), i.positionWithUnits().y()))][:3])
''')
        self.assertTrue(lines[0].startswith("ERROR the legend does not fit: 7 entries need "), lines[0])
        self.assertIn("the box is 60.0 x 20.0 mm (", lines[0])
        self.assertTrue(lines[0].endswith("mm in width short)"), lines[0])
        self.assertEqual(lines[1], "True")                                 # nothing added when it does not fit
        self.assertEqual(lines[2], "8 3")                                  # 7 texts and the label class's type sample; 3 columns
        self.assertEqual(lines[3], "True")                                 # every text inside the box
        self.assertEqual(lines[4], ["Lake and pond", "Wood and copse", "Open heath"].__repr__())    # the catalogue's order

    def test_scale_bar_ink_lands_where_asked(self):
        lines = self.run_snippet('''
layout, main = sheet()
fmt = layout_kit.furniture_format(T, project, "legend")
bar = layout_kit.add_scale_bar(layout, main, 40, "role.text.primary", at_mm=(40, 180), text=fmt)
print(bar.units().name, bar.numberOfSegments(), bar.unitsPerSegment(), bar.unitLabel())
from qgis.core import QgsNumericFormatContext
from qgis.PyQt.QtCore import QLocale
QLocale.setDefault(QLocale(QLocale.Language.German))      # the numbers must not follow the machine's locale
german = layout_kit.add_scale_bar(layout, main, 40, "role.text.primary", at_mm=(40, 150), text=fmt, decimal=",")
print([b.numericFormat().formatDouble(v, QgsNumericFormatContext()) for b in (bar, german) for v in (0.5, 1500)])
layout.removeLayoutItem(german)
dpi = 600
image = render("bar", dpi)
xs, ys = [], []
for i in range(int(30 / 25.4 * dpi), int(110 / 25.4 * dpi)):
    for j in range(int(173 / 25.4 * dpi), int(205 / 25.4 * dpi)):
        if image.pixelColor(i, j).alpha() > 0:
            xs.append(i)
            ys.append(j)
print(round(min(xs) * 25.4 / dpi, 2), round(min(ys) * 25.4 / dpi, 2), round(bar.positionWithUnits().x(), 2), round(bar.positionWithUnits().y(), 2))
''')
        self.assertEqual(lines[0], "Kilometers 2 0.5  km")                 # 40 mm at 1:25000 is 1 km; the label has its space
        self.assertEqual(lines[1], str(["0.5", "1500", "0,5", "1500"]))    # the decimal mark asked for, no thousands separator
        ink_x, ink_y, item_x, item_y = (float(v) for v in lines[2].split())
        self.assertAlmostEqual(ink_x, 40, delta=0.1)
        self.assertAlmostEqual(ink_y, 180, delta=0.1)
        self.assertLess(item_x, 39.5)                                      # the item starts left of and above its ink
        self.assertLess(item_y, 179.5)

    def test_credit_line_fits_or_raises(self):
        lines = self.run_snippet('''
layout, main = sheet()
count = len(layout.items())
try:
    layout_kit.add_credit(layout, "Synthetic test data from the carnot repository", (10, 196, 30, 4), T)
except RuntimeError as error:
    print("ERROR", error)
print(len(layout.items()) == count)
item = layout_kit.add_credit(layout, "Synthetic test data from the carnot repository", (10, 196, 277, 4), T)
print(item.text(), round(item.positionWithUnits().y() + item.sizeWithUnits().height(), 3))
''')
        self.assertTrue(lines[0].startswith("ERROR the credit line does not fit: it needs "), lines[0])
        self.assertTrue(lines[0].endswith("the box is 30.0 x 4.0 mm"), lines[0])
        self.assertEqual(lines[1], "True")
        self.assertEqual(lines[2], "Synthetic test data from the carnot repository 200.0")    # verbatim, on the bottom of the box


if __name__ == "__main__":
    unittest.main()
