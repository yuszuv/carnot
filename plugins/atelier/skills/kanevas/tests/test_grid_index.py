"""grid_index.py: the grid of a printed map (letters across, numbers down) and the name index that flows over pages.

Run: python3 -m unittest tests.test_grid_index -v   (from the skill folder)

column_label, cell_id, grid_for, cells_for_bbox and sort_key need no QGIS. The other tests write the mini GeoPackage
(make_fixture: its `streets` carry the names of the index tests) and run their QGIS work in one subprocess per test class
(qgis_test.run_qgis), which prints one JSON line the tests read. They skip themselves without QGIS or osgeo.

The mini extent is 6 x 4 km; at 1:25000 its map is 240 x 160 mm, so a grid of 40 mm cells has 6 x 4 cells of 1 km:
A1 is the top-left kilometre (x 400000 … 401000, y 5803000 … 5804000).

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `self.assertRaises(E)` as a block is
`assert_raises(E) { … }`; `json.loads(text)` is `JSON.parse(text)`; `[f(x) for x in xs]` is `xs.map { |x| f(x) }`.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS, SCRIPTS, run_qgis  # noqa: E402,F401
import make_fixture  # noqa: E402

sys.path.insert(0, SCRIPTS)
import grid_index  # noqa: E402

EXTENT = (400000, 5800000, 406000, 5804000)        # the mini project extent, EPSG:25833


class GridTest(unittest.TestCase):
    def test_column_labels(self):
        self.assertEqual([grid_index.column_label(i) for i in (0, 1, 25, 26, 27, 51, 52, 701)],
                         ["A", "B", "Z", "AA", "AB", "AZ", "BA", "ZZ"])
        self.assertEqual(grid_index.column_label(702), "AAA")
        self.assertEqual(grid_index.cell_id(2, 3), "C4")              # zero-based column and row, the row counted from 1 on paper
        self.assertEqual(grid_index.cell_id(26, 0), "AA1")
        with self.assertRaises(ValueError):
            grid_index.column_label(-1)

    def test_cells_for_bbox_top_left_origin(self):
        grid = grid_index.Grid((0, 0, 600, 400), 6, 4, 40)            # cells of 100 x 100, A1 at the top left
        ids = lambda bbox: [grid_index.cell_id(*cell) for cell in grid_index.cells_for_bbox(bbox, grid)]   # noqa: E731
        self.assertEqual(ids((50, 350, 60, 360)), ["A1"])             # top left: column A, row 1
        self.assertEqual(ids((550, 50, 560, 60)), ["F4"])             # bottom right
        self.assertEqual(ids((150, 50, 250, 150)), ["B3", "B4", "C3", "C4"])          # column first, then row
        self.assertEqual(ids((100, 300, 200, 400)), ["B1"])           # the edges of one cell: no neighbour
        self.assertEqual(ids((600, 0, 600, 0)), ["F4"])               # the bottom-right corner of the extent is its last cell
        self.assertEqual(ids((200, 200, 200, 200)), ["C3"])           # a point on a corner of four cells counts once: right, below
        self.assertEqual(ids((-50, 350, 50, 450)), ["A1"])            # what sticks out is cut to the grid
        self.assertEqual(ids((700, 0, 800, 100)), [])                 # outside
        self.assertEqual(ids((0, -100, 600, -0.5)), [])

    def test_grid_fills_frame(self):
        grid = grid_index.grid_for(EXTENT, (240, 160), 40)
        self.assertEqual(grid, grid_index.Grid(EXTENT, 6, 4, 40))
        uneven = grid_index.grid_for(EXTENT, (250, 170), 40)          # 6.25 x 4.25 cells: 6 x 4 cells of 41.7 x 42.5 mm
        self.assertEqual((uneven.columns, uneven.rows), (6, 4))
        self.assertEqual(grid_index.cells_for_bbox((405990, 5800000, 405999, 5800010), uneven), [(5, 3)], "the frame's last cell")
        self.assertEqual((grid_index.grid_for(EXTENT, (10, 10), 40).columns, grid_index.grid_for(EXTENT, (10, 10), 40).rows), (1, 1))
        self.assertEqual(grid_index.grid_for(EXTENT, (262, 160), 40).columns, 7)        # 6.55 rounds up
        for bad in (0, -40):
            with self.assertRaises(ValueError):
                grid_index.grid_for(EXTENT, (240, 160), bad)

    def test_grid_for_rounds_half_a_cell_up(self):
        grid = grid_index.grid_for(EXTENT, (267, 180), 40)     # 6.675 x 4.5 cells
        self.assertEqual((grid.columns, grid.rows), (7, 5))

    def test_sort_key_din5007(self):
        names = ["Zollhaus", "Öhrchenstraße", "Am Quellsee", "Ährenweg", "Ohrenweg", "ahrenweg", "Straße 1", "Strasse 1"]
        self.assertEqual(sorted(names, key=grid_index.sort_key),
                         ["ahrenweg", "Ährenweg", "Am Quellsee", "Öhrchenstraße", "Ohrenweg", "Strasse 1", "Straße 1",
                          "Zollhaus"])          # ä is a, ö is o, ß is ss; a tie is broken by the text itself

    def test_summary_names_the_unnamed_only_when_there_are_some(self):
        entry = grid_index.IndexEntry("Zollhaus", ("F1",))
        self.assertEqual(grid_index.summary([entry], 0), "1 name")
        self.assertEqual(grid_index.summary([entry, entry], 2), "2 names (2 features without a name)")


class UnlabelledTest(unittest.TestCase):
    """The index against the labels the map placed, by layer and feature id (no QGIS): IndexEntries built by hand."""

    def test_unlabelled_names_a_name_none_of_whose_features_is_placed(self):
        entries = grid_index.IndexEntries([grid_index.IndexEntry("Am Quellsee", ("B3",)), grid_index.IndexEntry("Öhrchenstraße", ("E2",))])
        entries.features = {"Am Quellsee": {("q1", 1), ("q1", 2)}, "Öhrchenstraße": {("q1", 5)}}
        entries.layer_ids = {"q1": "streets"}
        self.assertEqual(grid_index.unlabelled(entries, {("q1", 2)}), [("Öhrchenstraße", "streets")])

    def test_unlabelled_takes_each_layer_of_a_name_on_its_own(self):
        entries = grid_index.IndexEntries([grid_index.IndexEntry("Brunnhagen", ("E2",)), grid_index.IndexEntry("Zollhaus", ("F1",))])
        entries.features = {"Brunnhagen": {("s1", 3), ("p1", 1)}, "Zollhaus": {("p1", 2)}}
        entries.layer_ids = {"p1": "places", "s1": "streets"}
        self.assertEqual(grid_index.unlabelled(entries, {("p1", 1), ("p1", 2)}), [("Brunnhagen", "streets")])
        self.assertEqual(grid_index.unlabelled(entries, set()), [("Brunnhagen", "places"), ("Brunnhagen", "streets"),
                                                                 ("Zollhaus", "places")])     # in the index's order, layers in theirs
        self.assertEqual(grid_index.unlabelled(entries, {("p1", 1), ("p1", 2), ("s1", 3)}), [])

    def test_unlabelled_line(self):
        self.assertEqual(grid_index.unlabelled_line([("Öhrchenstraße", "streets")]), "not labelled on the map: Öhrchenstraße (streets)")
        self.assertEqual(grid_index.unlabelled_line([("Am Quellsee", "streets"), ("Zollhaus", "places")]),
                         "not labelled on the map: Am Quellsee (streets), Zollhaus (places)")
        self.assertIsNone(grid_index.unlabelled_line([]))

    def test_index_entries_compare_like_a_list(self):
        self.assertEqual(grid_index.IndexEntries([grid_index.IndexEntry("A", ("A1",))]), [("A", ("A1",))])
        entries = grid_index.IndexEntries()
        self.assertEqual((entries, entries.sources, entries.grid, entries.prefix, entries.features, entries.layer_ids),
                         ([], [], None, None, {}, {}))


# Run first in every QGIS snippet: argv[1] the folder of mini.gpkg (the layout tests need none).
SETUP = r'''
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeature, QgsGeometry, QgsLayoutItemLabel,
                       QgsLayoutItemPage, QgsLayoutItemPolyline, QgsPointXY, QgsPrintLayout, QgsProject, QgsTextBufferSettings, QgsTextFormat,
                       QgsVectorLayer)
from qgis.PyQt.QtGui import QColor, QFont
import grid_index, layout_kit
DATA = sys.argv[1] if len(sys.argv) > 1 else None
EXTENT = (400000, 5800000, 406000, 5804000)
QgsProject.instance().setCrs(QgsCoordinateReferenceSystem("EPSG:25833"))      # the CRS of the map items of the layouts below


def mini(name):
    layer = QgsVectorLayer(os.path.join(DATA, "mini.gpkg") + "|layername=" + name, name, "ogr")
    assert layer.isValid(), name
    return layer


def memory(geometry, crs, rows):
    """A memory layer with a field `name`: rows of (name or None, WKT)."""
    layer = QgsVectorLayer(f"{geometry}?crs={crs}&field=name:string", "memory", "memory")
    features = []
    for name, wkt in rows:
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        feature["name"] = name
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    return layer


def text_format(halo=False):
    fmt = QgsTextFormat()
    fmt.setFont(QFont("DejaVu Sans"))
    fmt.setSize(8)
    fmt.setColor(QColor("#222222"))
    if halo:
        buffer = QgsTextBufferSettings()
        buffer.setEnabled(True)
        buffer.setSize(1)
        fmt.setBuffer(buffer)
    return fmt


def a4():
    """An A4 landscape layout of one page (297 x 210 mm), kept by the project: a layout Python alone holds would go with its
    variable and take its items along while Python still holds some of them."""
    layout = QgsPrintLayout(QgsProject.instance())
    layout.initializeDefaults()
    layout.setName(f"layout {len(QgsProject.instance().layoutManager().layouts())}")
    QgsProject.instance().layoutManager().addLayout(layout)
    return layout


def buffered(item):
    """Whether a label's text has a buffer (its format stays in a variable: buffer() points into it)."""
    fmt = item.textFormat()
    return fmt.buffer().enabled()


def labels(layout):
    return [item for item in layout.items() if isinstance(item, QgsLayoutItemLabel)]


def box_of(item):
    """(page, x, y, width, height) of an item in mm, x and y on its page."""
    position, size = item.pagePositionWithUnits(), item.sizeWithUnits()
    return [item.page(), position.x(), position.y(), size.width(), size.height()]
'''


@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class IndexEntriesTest(unittest.TestCase):
    """index_entries on the streets and places of the mini GeoPackage, and on memory layers with what lies outside."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-grid-index-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        make_fixture.make(cls.tmp)
        status, out, err = run_qgis(SETUP + r'''
streets, places = mini("streets"), mini("places")
outside = memory("LineString", "EPSG:25833", [
    ("Außenweg", "LINESTRING(406500 5801000, 407000 5801500)"),                          # east of the extent
    (None, "LINESTRING(406500 5802000, 407000 5802500)")])                               # no name, and outside: not counted
whole = grid_index.grid_for(EXTENT, (240, 160), 40)
entries, unnamed = grid_index.index_entries([(streets, "name"), (places, "name"), (outside, "name")], whole)
result = {"entries": [[entry.name, list(entry.cells)] for entry in entries], "unnamed": unnamed,
          "summary": grid_index.summary(entries, unnamed), "types": [type(entry).__name__ for entry in entries][:1]}

# the west half of the extent: 3 x 4 cells; an L-shaped way whose box reaches into it while the way itself stays outside
west = grid_index.grid_for((400000, 5800000, 403000, 5804000), (120, 160), 40)
corner = memory("LineString", "EPSG:25833", [("Eckweg", "LINESTRING(402500 5804500, 403500 5804500, 403500 5803500)")])
wgs84 = QgsCoordinateReferenceSystem("EPSG:4326")
to_wgs84 = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:25833"), wgs84, QgsProject.instance())
chapel = to_wgs84.transform(QgsPointXY(400500, 5803500))                               # A1 of the mini grid, in degrees
degrees = memory("Point", "EPSG:4326", [("Kapellenweg", f"POINT({chapel.x()} {chapel.y()})")])
entries, unnamed = grid_index.index_entries([(streets, "name"), (corner, "name"), (degrees, "name")], west, prefix=12,
                                            crs=QgsCoordinateReferenceSystem("EPSG:25833"))
result["west"] = {"entries": [[entry.name, list(entry.cells)] for entry in entries], "unnamed": unnamed}

# the record of an index: the streets and places of the mini extent, the index in a box on page 2 (the town plan's)
streets.setCustomProperty("kanevas/layer", "streets")                  # the build sets it; places keeps QGIS's own id
entries, unnamed = grid_index.index_entries([(streets, "name"), (places, "name")], whole)
layout = a4()
top = layout_kit.add_page(layout)
pages = grid_index.add_index(layout, entries, (10, top + 60, 277, 140), text_format(), columns=3, title="Index")
result["record"] = {"note": json.loads(layout.customProperty(grid_index.INDEX_PROPERTY)), "pages": pages,
                    "type": type(entries).__name__, "places": places.id(), "streets": streets.id(),
                    "sources": entries.sources, "prefix": entries.prefix, "layer_ids": entries.layer_ids,
                    "features": {name: sorted(found) for name, found in entries.features.items()}}
plain, prefixed = a4(), a4()
grid_index.add_index(plain, list(entries), (10, 20, 277, 180), text_format(), columns=3)
paged, _ = grid_index.index_entries([(streets, "name")], whole, prefix=12)
grid_index.add_index(prefixed, paged, (10, 20, 277, 180), text_format(), columns=3)
result["no_record"] = [plain.customProperty(grid_index.INDEX_PROPERTY), prefixed.customProperty(grid_index.INDEX_PROPERTY)]
print(json.dumps(result))
''', cls.tmp, timeout=180)
        assert status == 0, out + err
        cls.found = json.loads(out.strip().splitlines()[-1])

    def test_index_din5007_merge_and_skip(self):                                 # Review Focus 2
        self.assertEqual(self.found["entries"], [
            ["Ährenweg", ["A4"]],                                       # Ä sorts as A: before „Am Quellsee“
            ["Am Quellsee", ["B3", "C3"]],                              # two features, one entry, both cells
            ["Brunnhagen", ["E2"]],
            ["Brunnhagener Straße", ["B3", "C2", "C3"]],                # one line through three cells, column first
            ["Kieselbach", ["B3"]],
            ["Öhrchenstraße", ["E2"]],                                  # Ö sorts as O: before Z, not after it
            ["Zollhaus", ["F1"]]])                                      # „Außenweg“ lies outside: not in the index
        self.assertEqual(self.found["unnamed"], 1)                      # the street without a name; the one outside is not counted
        self.assertEqual(self.found["summary"], "7 names (1 feature without a name)")
        self.assertEqual(self.found["types"], ["IndexEntry"])

    def test_index_skips_features_outside(self):
        self.assertEqual(self.found["west"]["entries"], [
            ["Ährenweg", ["12 A4"]],
            ["Am Quellsee", ["12 B3", "12 C3"]],
            ["Brunnhagener Straße", ["12 B3", "12 C2", "12 C3"]],
            ["Kapellenweg", ["12 A1"]]])        # in degrees, taken into the map's CRS; Eckweg only reaches in with its box
        self.assertEqual(self.found["west"]["unnamed"], 0)              # the street without a name lies in the east

    def test_index_entries_carry_their_sources_and_features(self):
        record = self.found["record"]
        self.assertEqual(record["type"], "IndexEntries")
        self.assertEqual(record["sources"], [["streets", "name"], [record["places"], "name"]])
        self.assertIsNone(record["prefix"])
        self.assertEqual(record["layer_ids"], {record["streets"]: "streets", record["places"]: record["places"]})
        self.assertEqual([layer for layer, _ in record["features"]["Am Quellsee"]], [record["streets"]] * 2)   # two features
        self.assertEqual([layer for layer, _ in record["features"]["Kieselbach"]], [record["places"]])
        self.assertEqual(len(record["features"]), 7)

    def test_add_index_records_its_sources(self):
        record = self.found["record"]
        note = record["note"]
        self.assertEqual(note["sources"], [["streets", "name"], [record["places"], "name"]])
        self.assertEqual(note["box"][0], 10)
        self.assertEqual(note["box"][2:], [277, 140])
        self.assertEqual((note["columns"], note["title"]), (3, "Index"))
        self.assertEqual(note["grid"], [*EXTENT, 6, 4, 40])
        self.assertEqual((note["first_page"], note["pages"]), (1, record["pages"]))

    def test_add_index_of_a_plain_list_records_nothing(self):
        self.assertEqual(self.found["no_record"], [None, None], "a plain list (the atlas) and entries of a page write no record")


@unittest.skipUnless(QGIS, "QGIS not installed")
class PlacedLabelsTest(unittest.TestCase):
    """placed_labels on a map of points whose labels sit over them: two on the same spot, so only one of them finds room."""

    @classmethod
    def setUpClass(cls):
        status, out, err = run_qgis(SETUP + r'''
from qgis.core import Qgis, QgsPalLayerSettings, QgsVectorLayerSimpleLabeling
points = memory("Point", "EPSG:25833", [
    ("Oben", "POINT(400500 5803500)"),                    # A1
    ("Gleich", "POINT(402500 5801500)"),                  # C3, twice: the second label has no room
    ("Gleich", "POINT(402500 5801500)"),
    ("Draußen", "POINT(410000 5801500)")])                # off the map: not labelled at all
settings = QgsPalLayerSettings()
settings.fieldName = "name"
settings.placement = Qgis.LabelPlacement.OverPoint
settings.setFormat(text_format())
obstacle = settings.obstacleSettings()
obstacle.setIsObstacle(False)
settings.setObstacleSettings(obstacle)
points.setLabeling(QgsVectorLayerSimpleLabeling(settings))
points.setLabelsEnabled(True)
QgsProject.instance().addMapLayer(points)
layout = a4()
main = layout_kit.map_item(layout, "main map", (20, 20, 240, 160), EXTENT, 25000, [points])
placed = grid_index.placed_labels(main, 100)
ids = [feature.id() for feature in points.getFeatures()]                # Oben, Gleich, Gleich, Draußen
print(json.dumps({"placed": sorted([layer, fid] for layer, fid in placed), "layer": points.id(), "ids": ids}))
''', timeout=180)
        assert status == 0, out + err
        cls.found = json.loads(out.strip().splitlines()[-1])

    def test_placed_labels_are_the_labels_that_found_room(self):
        layer, ids = self.found["layer"], self.found["ids"]
        placed = self.found["placed"]
        self.assertIn([layer, ids[0]], placed)
        self.assertEqual(len([fid for _, fid in placed if fid in ids[1:3]]), 1, "one of the two on the same spot, not both")
        self.assertEqual(len(placed), 2, "the label without room is collected, but not placed; the one off the map is not there")


@unittest.skipUnless(QGIS, "QGIS not installed")
class LayoutTest(unittest.TestCase):
    """add_grid and add_index on an A4 landscape layout (no data needed)."""

    @classmethod
    def setUpClass(cls):
        status, out, err = run_qgis(SETUP + r'''
result = {}

# the grid over a map of the mini extent at (20, 20) mm, 240 x 160 mm; the text format asks for a halo it must not get (E3)
layout = a4()
main = layout_kit.map_item(layout, "main map", (20, 20, 240, 160), EXTENT, 25000, [])
grid = grid_index.grid_for(EXTENT, (240, 160), 40)
grid_index.add_grid(layout, main, grid, text_format(halo=True), "#555555", None, 0.2, 5)
lines = [item for item in layout.items() if isinstance(item, QgsLayoutItemPolyline)]
result["grid"] = {"labels": sorted([item.text()] + box_of(item)[1:] + [buffered(item)] for item in labels(layout)),
                  "lines": sorted([round(item.pos().x() + node.x(), 3), round(item.pos().y() + node.y(), 3)]
                                  for item in lines for node in item.nodes())}

# a narrow margin: a letter does not fit 1 mm
layout = a4()
main = layout_kit.map_item(layout, "main map", (20, 20, 240, 160), EXTENT, 25000, [])
try:
    grid_index.add_grid(layout, main, grid, text_format(), "#555555", None, 0.2, 1)
    result["narrow"] = None
except RuntimeError as error:
    result["narrow"] = [str(error), len(labels(layout)) + sum(isinstance(item, QgsLayoutItemPolyline) for item in layout.items())]

# 300 names in three columns of a box on page 1: they flow onto more pages of the same size
layout = a4()
entries = [grid_index.IndexEntry(f"Feldweg {i:03d}", ("A1",)) for i in range(300)]
entries[5] = grid_index.IndexEntry("Feldweg 005", tuple(f"{c}{r}" for c in "ABCDEFGH" for r in (1, 2, 3)))   # cells on more lines
pages = grid_index.add_index(layout, entries, (10, 20, 277, 180), text_format(halo=True), columns=3, title="Index of streets")
items = labels(layout)
result["flow"] = {"pages": pages, "page_count": layout.pageCollection().pageCount(),
                  "sizes": sorted({(page.pageSize().width(), page.pageSize().height()) for page in layout.pageCollection().pages()}),
                  "texts": [item.text() for item in items], "boxes": [box_of(item) for item in items],
                  "halo": any(buffered(item) for item in items)}

# the box on page 2 of a two-page layout (the town plan: the map, then the index): the pages added come after it
layout = a4()
second = QgsLayoutItemPage(layout)
second.setPageSize(layout.pageCollection().page(0).pageSize())
layout.pageCollection().addPage(second)
top = layout.pageCollection().page(1).pos().y()
pages = grid_index.add_index(layout, entries, (10, top + 60, 277, 140), text_format(), columns=3, title="Index")
result["second"] = {"pages": pages, "page_count": layout.pageCollection().pageCount(), "boxes": [box_of(item) for item in labels(layout)],
                    "title": box_of(layout.itemById("index title"))}

# a name wider than a column of a narrow box
layout = a4()
try:
    grid_index.add_index(layout, [grid_index.IndexEntry("Am Quellsee", ("B3",)),
                                  grid_index.IndexEntry("Brunnhagener Straße hinter der langen Feldmark", ("C2",))],
                         (10, 20, 90, 100), text_format(), columns=3)
    result["wide"] = None
except RuntimeError as error:
    result["wide"] = [str(error), len(labels(layout)), layout.pageCollection().pageCount()]
print(json.dumps(result))
''', timeout=180)
        assert status == 0, out + err
        cls.found = json.loads(out.strip().splitlines()[-1])

    def test_grid_labels_have_no_halo(self):                                      # E3
        found = self.found["grid"]["labels"]
        self.assertEqual(len(found), 2 * 6 + 2 * 4)
        self.assertFalse(any(label[-1] for label in found), "grid labels sit on paper: no buffer, even when the format has one")

    def test_grid_lines_and_labels_frame_the_map(self):
        found = {}
        for text, x, y, width, height, _ in self.found["grid"]["labels"]:
            found.setdefault(text, []).append((round(x, 3), round(y, 3), round(width, 3), round(height, 3)))
        self.assertEqual(sorted(found), ["1", "2", "3", "4", "A", "B", "C", "D", "E", "F"])
        self.assertEqual(sorted(found["A"]), [(20, 15, 40, 5), (20, 180, 40, 5)])        # above and below column A, in the 5 mm margin
        self.assertEqual(sorted(found["F"]), [(220, 15, 40, 5), (220, 180, 40, 5)])
        self.assertEqual(sorted(found["1"]), [(15, 20, 5, 40), (260, 20, 5, 40)])        # left and right of row 1, the top row
        self.assertEqual(sorted(found["4"]), [(15, 140, 5, 40), (260, 140, 5, 40)])
        verticals = sorted({x for x, y in self.found["grid"]["lines"] if y in (20, 180)})
        self.assertEqual(verticals, [20, 60, 100, 140, 180, 220, 260])                   # 7 lines for 6 columns, the frame included
        horizontals = sorted({y for x, y in self.found["grid"]["lines"] if x in (20, 260)})
        self.assertEqual(horizontals, [20, 60, 100, 140, 180])
        self.assertEqual(len(self.found["grid"]["lines"]), 2 * (7 + 5))                  # each line a single segment over the map

    def test_grid_label_wider_than_the_margin_is_an_error(self):
        message, items = self.found["narrow"]
        self.assertIn("grid label", message)
        self.assertIn("1 mm", message)
        self.assertEqual(items, 0, "nothing of the grid is added")

    def test_index_flows_onto_more_pages(self):                                  # Review Focus 3
        flow = self.found["flow"]
        self.assertGreaterEqual(flow["pages"], 2)
        self.assertEqual(flow["page_count"], flow["pages"], "the index starts on page 1 and adds the rest")
        self.assertEqual(flow["sizes"], [[297, 210]], "every page has the size of the first")
        texts = flow["texts"]
        for i in range(300):
            self.assertEqual(texts.count(f"Feldweg {i:03d}"), 1, i)
        self.assertEqual(texts.count("Index of streets"), 1)
        cells = [cell for text in texts if not text.startswith(("Feldweg", "Index")) for cell in text.split(", ")]
        self.assertEqual(sorted(cells), sorted(["A1"] * 299 + [f"{c}{r}" for c in "ABCDEFGH" for r in (1, 2, 3)]), "every cell is there")
        column = (277 - 2 * grid_index.INDEX_COLUMN_GAP_MM) / 3
        self.assertTrue(all(box[3] <= column + 0.01 for box in flow["boxes"]), "the 24 cells of Feldweg 005 wrap within a column")
        self.assertGreater(sum(1 for text in texts if "," in text), 1, "on more than one line")
        self.assertAlmostEqual(min(box[2] for box in flow["boxes"] if box[0] == 1), 10, places=2)
        used = {box[0] for box in flow["boxes"]}
        self.assertEqual(used, set(range(flow["pages"])))
        for page, x, y, width, height in flow["boxes"]:                        # nothing is cut off: every text inside the box
            self.assertGreaterEqual(x, 10 - 0.01)
            self.assertGreaterEqual(y, (20 if page == 0 else 10) - 0.01)        # on the pages added it reaches up to the margin
            self.assertLessEqual(x + width, 287 + 0.01)
            self.assertLessEqual(y + height, 200 + 0.01)
        self.assertFalse(flow["halo"])                                             # E3

    def test_index_in_a_box_on_page_two_flows_onto_pages_after_it(self):
        second = self.found["second"]
        self.assertGreaterEqual(second["pages"], 2)
        self.assertEqual(second["page_count"], 1 + second["pages"], "page 1 stays the map's, the index adds pages after page 2")
        self.assertEqual({box[0] for box in second["boxes"]}, set(range(1, 1 + second["pages"])), "nothing on page 1")
        self.assertEqual([round(v, 3) for v in second["title"]], [1, 10, 60, *[round(v, 3) for v in second["title"][3:]]])
        for page, x, y, width, height in second["boxes"]:
            self.assertGreaterEqual(y, (60 if page == 1 else 10) - 0.01)          # on the pages added it reaches up to the margin
            self.assertLessEqual(y + height, 200 + 0.01)
            self.assertLessEqual(x + width, 287 + 0.01)
        self.assertEqual(sum(1 for box in second["boxes"] if box[0] == 1 and box[1] < 11 and box[2] < 61), 1, "only the title at the corner")

    def test_index_name_too_wide_is_an_error(self):                               # Review Focus 3
        message, items, pages = self.found["wide"]
        self.assertIn("Brunnhagener Straße hinter der langen Feldmark", message)
        self.assertRegex(message, r"\d+\.\d mm")
        self.assertEqual((items, pages), (0, 1), "nothing is added, no page")


if __name__ == "__main__":
    unittest.main()
