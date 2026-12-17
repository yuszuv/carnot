"""layout_kit.py, the atlas: the sheet grid over the extent, one PDF page per sheet, the page number "n / total", the overview.

Run: python3 -m unittest tests.test_atlas -v   (from the skill folder)

grid_cells (the arithmetic of the grid) needs no QGIS. The other tests build the styles of the mini project once and its
GeoPackage, then lay out an atlas in a QGIS subprocess (qgis_test.run_qgis) on the SETUP of test_layout_kit: the main map is one
sheet of 120 x 80 mm at 1:25000 (3000 x 2000 m) and the mini extent (6000 x 4000 m) is covered by 3 x 3 sheets with an overlap of
10 mm. They skip themselves without QGIS or osgeo.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `json.loads(text)` is `JSON.parse(text)`;
`self.subTest(...)` runs a block as its own example inside one test.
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
from test_layout_kit import MINI, SETUP  # noqa: E402
import layout_kit  # noqa: E402
import make_fixture  # noqa: E402

# Run after SETUP in every QGIS snippet: a layout "Sheet" whose main map is the top-left sheet of the grid (120 x 80 mm at (10, 10)),
# the grid itself (9 sheets) and the atlas on it.
ATLAS = r'''
from qgis.core import QgsRectangle
SHEET = (120, 80)


def atlas_sheet(**more):
    layout = layout_kit.new_layout(project, "Sheet", "A4 landscape", "unprinted")
    main = layout_kit.add_main_map(layout, QgsRectangle(X0, Y0 + 2000, X0 + 3000, Y0 + 4000), 25000, LAYERS, at_mm=(10, 10), theme="print")
    coverage = layout_kit.atlas_grid(EXTENT, SHEET, 25000, 10, project.crs(), os.path.join(FOLDER, "sheets.gpkg"))
    layout_kit.enable_atlas(layout, main, coverage, **more)
    return layout, main, coverage
'''


class GridCellsTest(unittest.TestCase):
    def test_grid_covers_extent_with_overlap(self):
        extent = (400000, 5800000, 406000, 5804000)
        cols, rows, cells = layout_kit.grid_cells(extent, (120, 80), 25000, 10)     # a sheet is 3000 x 2000 m, the overlap 250 m
        self.assertEqual((cols, rows, len(cells)), (3, 3, 9))
        for xmin, ymin, xmax, ymax in cells:
            self.assertAlmostEqual(xmax - xmin, 3000)
            self.assertAlmostEqual(ymax - ymin, 2000)
        self.assertLessEqual(min(c[0] for c in cells), extent[0])
        self.assertLessEqual(min(c[1] for c in cells), extent[1])
        self.assertGreaterEqual(max(c[2] for c in cells), extent[2])
        self.assertGreaterEqual(max(c[3] for c in cells), extent[3])
        for left, right in zip(cells[0:2], cells[1:3]):                              # neighbours in a row overlap by 250 m
            self.assertAlmostEqual(left[2] - right[0], 250)
        for upper, lower in zip(cells[0:3], cells[3:6]):                             # and in a column
            self.assertAlmostEqual(lower[3] - upper[1], 250)
        self.assertLess(cells[0][0], cells[1][0])                                    # pages run along the rows, from the top left
        self.assertGreater(cells[0][1], cells[3][1])
        self.assertAlmostEqual(extent[0] - cells[0][0], cells[-1][2] - extent[2])    # the excess is shared: the grid is centred
        self.assertAlmostEqual(cells[0][3] - extent[3], extent[1] - cells[-1][1])

    def test_an_extent_smaller_than_one_sheet_is_one_sheet(self):
        cols, rows, cells = layout_kit.grid_cells((0, 0, 1000, 500), (120, 80), 25000, 10)
        self.assertEqual((cols, rows, len(cells)), (1, 1, 1))
        self.assertAlmostEqual((cells[0][0] + cells[0][2]) / 2, 500)                 # centred on the extent
        self.assertAlmostEqual((cells[0][1] + cells[0][3]) / 2, 250)
        self.assertEqual(layout_kit.grid_cells((0, 0, 3000, 2000), (120, 80), 25000, 10)[:2], (1, 1))    # exactly one sheet

    def test_a_grid_that_cannot_advance_is_refused(self):
        for sheet, overlap in (((120, 80), 80), ((120, 80), 100), ((0, 80), 10), ((120, 80), -1)):
            with self.assertRaises(ValueError, msg=(sheet, overlap)):
                layout_kit.grid_cells((0, 0, 6000, 4000), sheet, 25000, overlap)
        with self.assertRaises(ValueError):
            layout_kit.grid_cells((0, 0, 0, 4000), (120, 80), 25000, 10)


@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class AtlasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-atlas-")
        cls.build = os.path.join(cls.tmp, "build")
        done = subprocess.run([sys.executable, os.path.join(SCRIPTS, "build_assets.py"), os.path.join(MINI, "tokens.json"),
                               "--out", cls.build, "--data-sources", os.path.join(MINI, "data-sources.yaml")], capture_output=True)
        assert done.returncode == 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")
        make_fixture.make(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_snippet(self, code: str) -> list:
        status, out, err = run_qgis(SETUP + ATLAS + code, self.build, self.tmp, MINI, timeout=300)
        self.assertEqual(status, 0, out + err)
        return out.strip().splitlines()

    def test_the_grid_layer_has_a_page_per_sheet_from_the_top_left(self):
        lines = self.run_snippet('''
from qgis.core import QgsGeometry
coverage = layout_kit.atlas_grid(EXTENT, SHEET, 25000, 10, project.crs(), os.path.join(FOLDER, "grid.gpkg"))
print(coverage.name(), coverage.isValid(), coverage.featureCount(), coverage.crs().authid(), [f.name() for f in coverage.fields()])
boxes = {f["page"]: f.geometry().boundingBox() for f in coverage.getFeatures()}
print(sorted(boxes) == list(range(1, 10)), boxes[1].xMinimum() < boxes[2].xMinimum() < boxes[3].xMinimum(),
      boxes[1].yMaximum() > boxes[4].yMaximum() > boxes[7].yMaximum(), abs(boxes[1].yMaximum() - boxes[3].yMaximum()) < 1e-6)
print(round(boxes[1].width()), round(boxes[1].height()), round(boxes[1].xMaximum() - boxes[2].xMinimum()))
union = QgsGeometry.unaryUnion([f.geometry() for f in coverage.getFeatures()])
print(union.contains(QgsGeometry.fromRect(QgsRectangle(*EXTENT))))
again = layout_kit.atlas_grid(EXTENT, SHEET, 25000, 10, project.crs(), os.path.join(FOLDER, "grid.gpkg"))      # the file is replaced
print(again.featureCount(), coverage.customProperty("kanevas/layer"))
''')
        self.assertEqual(lines[0], "sheets True 9 EPSG:25833 ['fid', 'page', 'n_north', 'n_east', 'n_south', 'n_west']")
        self.assertEqual(lines[1], "True True True True")
        self.assertEqual(lines[2], "3000 2000 250")
        self.assertEqual(lines[3], "True")
        self.assertEqual(lines[4], "9 sheets")

    def test_atlas_grid_has_neighbours(self):
        lines = self.run_snippet('''
coverage = layout_kit.atlas_grid(EXTENT, SHEET, 25000, 0, project.crs(), os.path.join(FOLDER, "two.gpkg"))     # 2 x 2 sheets of 3000 x 2000 m
fields = ("n_north", "n_east", "n_south", "n_west")
print(coverage.featureCount(), [coverage.fields().field(name).typeName() for name in fields])
for feature in sorted(coverage.getFeatures(), key=lambda f: f["page"]):
    print(feature["page"], *(feature[name] for name in fields))                    # NULL reads as None
''')
        self.assertEqual(lines[0], "4 ['Integer', 'Integer', 'Integer', 'Integer']")
        self.assertEqual(lines[1:], ["1 None 2 3 None",                              # the top-left sheet: nothing north or west
                                     "2 None None 4 1",
                                     "3 1 4 None None",
                                     "4 2 None None 3"])

    def test_atlas_exports_one_page_per_sheet(self):
        lines = self.run_snippet('''
layout, main, coverage = atlas_sheet()
pdf = os.path.join(FOLDER, "atlas.pdf")
qgis_run.export_pdf(project, "Sheet", pdf)
sizes = qgis_run.pdf_page_sizes(pdf)
print(len(sizes), layout.atlas().count(), sorted(set(sizes)))
print(project.mapLayer(coverage.id()) is coverage)                  # the coverage layer is a layer of the project: the qgz keeps it
''')
        self.assertEqual(lines[0], "9 9 [(842.0, 595.0)]")
        self.assertEqual(lines[1], "True")

    def test_the_refusals_of_a_single_sheet_hold_for_the_atlas(self):
        lines = self.run_snippet('''
from qgis.core import QgsVectorLayer
layout, main, coverage = atlas_sheet()
pdf = os.path.join(FOLDER, "refused.pdf")
def refused():
    try:
        qgis_run.export_pdf(project, "Sheet", pdf)
        print("NO ERROR")
    except RuntimeError as error:
        print("ERROR", error)
    print(os.path.exists(pdf), [name for name in os.listdir(FOLDER) if name.startswith(".kanevas-")])
layout.pageCollection().page(0).setExcludeFromExports(True)         # QGIS reports success and writes a PDF without the page
refused()
layout.pageCollection().page(0).setExcludeFromExports(False)
void = QgsVectorLayer("Polygon?crs=EPSG:25833", "void", "memory")
void.setCustomProperty("kanevas/layer", "void")
project.addMapLayer(void, False)
refused()
project.removeMapLayer(void.id())
layout.atlas().setFilterFeatures(True)
layout.atlas().setFilterExpression("false")                         # an atlas of no sheet would write no page
refused()
''')
        self.assertEqual(lines[0], "ERROR page 1 is excluded from export")
        self.assertEqual(lines[1], "False []")
        self.assertEqual(lines[2], "ERROR layer void: no features")
        self.assertEqual(lines[3], "False []")
        self.assertEqual(lines[4], "ERROR atlas: no sheet to export")
        self.assertEqual(lines[5], "False []")

    def test_a_stale_pdf_is_not_replaced_by_a_refused_atlas_export(self):
        lines = self.run_snippet('''
layout, main, coverage = atlas_sheet()
pdf = os.path.join(FOLDER, "stale.pdf")
with open(pdf, "wb") as f:
    f.write(b"earlier")
layout.pageCollection().page(0).setExcludeFromExports(True)
try:
    qgis_run.export_pdf(project, "Sheet", pdf)
except RuntimeError:
    pass
with open(pdf, "rb") as f:
    print(f.read())
''')
        self.assertEqual(lines[0], "b'earlier'")

    def test_the_map_is_driven_by_the_atlas_at_a_fixed_scale(self):
        lines = self.run_snippet('''
layout, main, coverage = atlas_sheet()
atlas = layout.atlas()
print(main.atlasDriven(), main.atlasScalingMode().name, atlas.enabled(), atlas.coverageLayer() is coverage, atlas.sortFeatures(), atlas.sortExpression())
atlas.beginRender()
for index in (0, 4, 8):
    atlas.seekTo(index)
    box = next(f for f in coverage.getFeatures() if f["page"] == index + 1).geometry().boundingBox()
    centre = main.extent().center()
    print(round(main.scale()), round(centre.x() - box.center().x(), 3), round(centre.y() - box.center().y(), 3))
atlas.endRender()
''')
        self.assertEqual(lines[0], "True Fixed True True True \"page\"")
        for line in lines[1:4]:
            self.assertEqual(line, "25000 0.0 0.0")                  # every sheet is the cell of the grid, at the scale of the map

    def test_the_test_sheet_of_an_atlas_is_sheet_1_with_its_labels(self):
        """The test sheet's product page is sheet 1 as the PDF prints it, also after an export left the atlas on the last sheet:
        its map shows sheet 1, and its atlas labels (the page number, a neighbour page) read as on sheet 1, frozen into text."""
        lines = self.run_snippet('''
import testsheet
layout, main, coverage = atlas_sheet()
neighbour = layout_kit.text_item(layout, "[% '> ' || attribute(@atlas_feature, 'n_east') %]", layout_kit.furniture_format(T, project, "legend"))
neighbour.setId("neighbour n_east")
layout.addLayoutItem(neighbour)
atlas = layout.atlas()
atlas.beginRender()
atlas.seekTo(8)                                      # what an export leaves: the map on the last sheet
atlas.endRender()
first = next(f for f in coverage.getFeatures() if f["page"] == 1).geometry().boundingBox()
clone, placed = testsheet.add_test_pages(project, "Sheet", T, today="2026-12-17")
items = {item.id(): item for item in clone.items() if hasattr(item, "id") and item.id()}
shown = items["main map"].extent()
print(round(shown.center().x() - first.center().x(), 3), round(shown.center().y() - first.center().y(), 3), clone.atlas().enabled())
print(items["page number"].text(), "|", items["neighbour n_east"].text())
print(items["page number"].currentText(), "|", items["neighbour n_east"].currentText())
''')
        self.assertEqual(lines[0], "0.0 0.0 False")                 # the map of sheet 1, the atlas off in the clone
        self.assertEqual(lines[1], "1 / 9 | > 2")                    # frozen: the text itself, no expression left
        self.assertEqual(lines[2], "1 / 9 | > 2")

    def test_page_label_reads_n_of_total(self):
        lines = self.run_snippet('''
layout, main, coverage = atlas_sheet()
label = next(item for item in layout.items() if isinstance(item, QgsLayoutItemLabel) and "atlas" in item.text())
print(label.text())
atlas = layout.atlas()
atlas.beginRender()
for index in (0, 3, 8):
    atlas.seekTo(index)
    print(label.currentText())
atlas.endRender()
page = layout.pageCollection().page(0).pageSize()
x, y = label.positionWithUnits().x(), label.positionWithUnits().y()
print(x + label.sizeWithUnits().width() <= 10 + 120 + 0.01, y + label.sizeWithUnits().height() <= 10 + 0.01, y >= 0, label.hAlign().name)
try:
    layout_kit.enable_atlas(layout, main, coverage, page_box_mm=(250, 205, 40, 10))
except ValueError as error:
    print("ERROR", error)
''')
        self.assertEqual(lines[0], "[% @atlas_featurenumber %] / [% @atlas_totalfeatures %]")
        self.assertEqual(lines[1:4], ["1 / 9", "4 / 9", "9 / 9"])
        self.assertEqual(lines[4], "True True True AlignRight")        # right above the map, right-aligned, on the page
        self.assertEqual(lines[5], "ERROR the page number does not fit the page of 297 x 210 mm at (250, 205) mm, 40 x 10 mm")

    def test_the_overview_marks_the_current_sheet(self):
        lines = self.run_snippet('''
box = (200, 10, 60, 40)
layout, main, coverage = atlas_sheet(overview_box_mm=box)
items = {item.id(): item for item in layout.items() if hasattr(item, "id")}
overview = items["inset"]
link = overview.overviews().overview(0)
print(link.linkedMap() is main, overview.overviews().size(), sorted(item for item in items if item in ("inset", "inset clip", "inset frame", "main map")))
print(overview.scale() >= 100000, overview.extent().contains(coverage.extent()))
render("overview", 200)                                  # an atlas is rendered sheet by sheet: overview.png, overview_2.png … overview_9.png
first, last = QImage(os.path.join(FOLDER, "overview.png")), QImage(os.path.join(FOLDER, "overview_9.png"))
print(sorted(name for name in os.listdir(FOLDER) if name.startswith("overview"))[:3], len(os.listdir(FOLDER)))
def region(image):
    return [image.pixelColor(i, j).rgb() for i in range(int(200 / 25.4 * 200), int(260 / 25.4 * 200)) for j in range(int(10 / 25.4 * 200), int(50 / 25.4 * 200))]
print(region(first) != region(last))
''')
        self.assertEqual(lines[0], "True 1 ['inset', 'inset clip', 'inset frame', 'main map']")
        self.assertEqual(lines[1], "True True")
        self.assertEqual(lines[2], "['overview.png', 'overview_2.png', 'overview_3.png'] 10")    # one image per sheet (and the grid file)
        self.assertEqual(lines[3], "True")                         # the box of the overview differs: another sheet is marked

    def test_the_legend_of_an_atlas_lists_the_classes_of_all_sheets(self):
        lines = self.run_snippet('''
layout, main, coverage = atlas_sheet()
one = [name for name, _ in layout_kit.legend_entries(project, main)]                    # what the first sheet draws
every = [name for name, _ in layout_kit.legend_entries(project, main, coverage.extent())]
print(json.dumps(one), json.dumps(every))
''')
        first, every = (json.loads(part) for part in lines[0].replace("] [", "]\n[").splitlines())
        self.assertLess(len(first), len(every))                          # the top-left sheet does not draw it all
        self.assertEqual(every, ["wood", "heath", "water", "road", "track", "chapel", "place"])
        self.assertTrue(set(first) <= set(every))

    def test_no_expression_of_the_atlas_uses_overlay(self):
        lines = self.run_snippet('''
layout, main, coverage = atlas_sheet(overview_box_mm=(200, 10, 60, 40))
atlas = layout.atlas()
texts = [atlas.filterExpression(), atlas.sortExpression(), atlas.pageNameExpression(), atlas.filenameExpression()]
texts += [item.text() for item in layout.items() if isinstance(item, QgsLayoutItemLabel)]
print(any("overlay_" in text for text in texts))
''')
        self.assertEqual(lines[0], "False")


if __name__ == "__main__":
    unittest.main()
