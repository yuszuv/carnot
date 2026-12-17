"""The template atlas: an atlas series in three layouts. "<product> overview" shows the whole area with the sheet cut and the page
numbers, "<product>" is the atlas (a sheet per page, with its grid and the numbers of the neighbouring sheets at its edges),
"<product> index" the register of the names with their page and cell. Stage 5 exports each as a PDF and, with pdfunite, all
three as one.

Run: python3 -m unittest tests.test_atlas_template -v   (from the skill folder); the end-to-end class runs with `make e2e`
(KANEVAS_E2E=1), like tests/test_e2e.py.

The scaffold tests and the test of the combined PDF without pdfunite (a faked qgis_run.tool) need no QGIS. The register test
loads the build script of a scaffolded project in a QGIS subprocess and runs its register over two sheets of the mini streets.
The end-to-end class scaffolds the mini project at 1:12500, builds it to stage 5 as a user does and reads the three layouts
back in a QGIS subprocess: the sheet of the layout is 251 x 134 mm (A4 landscape less the margins, the strips of the
neighbour numbers and the grid labels, the band), so the extent of 6 x 4 km is cut into 2 x 3 sheets, each with a grid of
6 x 3 cells. Everything is in /tmp and removed at the end.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `addClassCleanup(f, …)` is an `after(:all)` that runs
even when `before(:all)` failed; `mock.patch.object(m, "f", g)` swaps `m.f` for `g` for the length of the block.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS, run_qgis  # noqa: E402
import make_fixture  # noqa: E402
import qgis_run  # noqa: E402
import test_scaffold  # noqa: E402
import testsheet  # noqa: E402  (test_scaffold put scripts/ on the path)
from test_e2e import A4_LANDSCAPE_PT, TESTSHEET_LINE, needs_e2e  # noqa: E402
from test_town_plan import UNCHECKED_MARK, load_build  # noqa: E402

import scaffold  # noqa: E402  (test_scaffold put scripts/ on the path)

NAME = test_scaffold.NAME


class AtlasScaffoldTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-atlas-template-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = os.path.join(self.tmp, "project")

    def test_scaffold_atlas_needs_print_product(self):
        self.assertEqual(scaffold.MEDIA["atlas"], "print")
        self.assertIn("atlas", scaffold.templates())
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold.scaffold("atlas", test_scaffold.TOKENS, self.out, "Web", NAME)
        self.assertIn("product 'Web' has medium 'screen': atlas is for a print product", raised.exception.lines)
        written = scaffold.scaffold("atlas", test_scaffold.TOKENS, self.out, "Sheet", NAME)
        files = {os.path.relpath(path, self.out).replace(os.sep, "/") for path in written}
        self.assertEqual(files, {"build_project.py", "README.md", "Makefile", "tutorial/04b-sheets-and-register.md", "data-sources.yaml",
                                 ".claude/rules/map-style.md", "models/prepare_layer.model3", *test_scaffold.CHAPTERS})
        for path in written:
            self.assertNotIn("{{", test_scaffold.read(path), path)
        compile(test_scaffold.read(os.path.join(self.out, "build_project.py")), "build_project.py", "exec")
        chapter = test_scaffold.read(os.path.join(self.out, "tutorial", "04b-sheets-and-register.md"))
        self.assertEqual(chapter.splitlines()[0], UNCHECKED_MARK)
        self.assertIn("img/stage-4.png", chapter)
        self.assertIn("<!-- fill: ", chapter)

    def test_without_pdfunite_the_three_pdfs_stay_and_the_line_says_so(self):
        scaffold.scaffold("atlas", test_scaffold.TOKENS, self.out, "Sheet", NAME)
        build = load_build(os.path.join(self.out, "build_project.py"))
        with mock.patch.object(build.qgis_run, "tool", lambda name: None):
            lines = build.unite(os.path.join(self.out, "export"), {"overview": 1, "sheets": 6, "index": 1})
        self.assertEqual(lines, ["not checked: pdfunite missing, three PDFs written"])
        self.assertFalse(os.path.exists(os.path.join(self.out, "export", f"{NAME}.pdf")))


def raster(pdftoppm: str, pdf: str, page: int) -> bytes:
    """Page `page` of `pdf` as a greyscale image at 50 dpi (pdftoppm): its pixels, one byte each."""
    done = subprocess.run([pdftoppm, "-gray", "-r", "50", "-f", str(page), "-l", str(page), pdf], capture_output=True)
    assert done.returncode == 0, done.stderr
    return testsheet.read_pgm(done.stdout)[2]


def unlike(a: bytes, b: bytes) -> int:
    """The pixels of two images of one size that differ by more than an eighth of the grey scale (edge smoothing differs less)."""
    return sum(abs(x - y) > 32 for x, y in zip(a, b))


# The register of the build script argv[1] over two sheets of 3000 x 2000 m (120 x 80 mm at 1:25000, a grid of 3 x 2 cells of
# 1 km), the second 1500 m east of the first, of the streets of the GeoPackage in argv[2] → one JSON line.
REGISTER = r'''
import importlib.util, json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsCoordinateReferenceSystem, QgsVectorLayer
spec = importlib.util.spec_from_file_location("atlas_build", sys.argv[1])
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
streets = QgsVectorLayer(os.path.join(sys.argv[2], "mini.gpkg") + "|layername=streets", "streets", "ogr")
assert streets.isValid()
cells = [(400000, 5800000, 403000, 5802000), (401500, 5800000, 404500, 5802000)]
entries, unnamed = build.register([(streets, "name")], cells, (120, 80), QgsCoordinateReferenceSystem("EPSG:25833"))
print(json.dumps({"entries": [[entry.name, list(entry.cells)] for entry in entries], "unnamed": unnamed}))
'''


@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class RegisterTest(unittest.TestCase):
    def test_register_lists_page_and_cell(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-register-") as tmp:
            out = os.path.join(tmp, "project")
            scaffold.scaffold("atlas", test_scaffold.TOKENS, out, "Sheet", NAME)
            make_fixture.make(tmp)
            status, stdout, stderr = run_qgis(REGISTER, os.path.join(out, "build_project.py"), tmp, timeout=300)
        self.assertEqual(status, 0, stdout + stderr)
        found = json.loads(stdout.strip().splitlines()[-1])
        self.assertEqual(found["entries"], [
            ["Ährenweg", ["1 A2"]],                                   # on sheet 1 only, before "Am" (DIN 5007-1)
            ["Am Quellsee", ["1 B1", "1 C1", "2 A1"]],                     # two features, two sheets: one entry, sheet 1 first
            ["Brunnhagener Straße", ["1 B1", "1 C1", "2 A1"]]])
        self.assertEqual(found["unnamed"], 0)                              # the street without a name lies north of both sheets


# Reads the three layouts of a built project → one JSON line. argv[1] is the .qgz
READ_ATLAS = r'''
import json, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsLayoutItemLabel, QgsLayoutItemPolygon, QgsProject
project = QgsProject()
assert project.read(sys.argv[1]), "cannot read " + sys.argv[1]
manager = project.layoutManager()
found = {"layouts": sorted(layout.name() for layout in manager.layouts())}
for name in ("Sheet overview", "Sheet", "Sheet index"):
    layout = manager.layoutByName(name)
    found[name] = {"atlas": layout.atlas().enabled(), "pages": layout.pageCollection().pageCount(),
                   "labels": {item.id(): item.text() for item in layout.items() if isinstance(item, QgsLayoutItemLabel) and item.id()},
                   "outlines": sorted(item.id() for item in layout.items() if isinstance(item, QgsLayoutItemPolygon) and item.id().startswith("sheet "))}
overview = manager.layoutByName("Sheet overview")
area = overview.itemById("overview map")
box = lambda item: [item.positionWithUnits().x(), item.positionWithUnits().y(), item.sizeWithUnits().width(), item.sizeWithUnits().height()]
found["overview map"] = [round(v, 1) for v in box(area)] + [round(area.scale())]
panels = [item for item in overview.items() if hasattr(item, "id") and item.id() == "panel"]
found["numbers on their panels"] = []
for page in range(1, 7):
    number = overview.itemById(f"sheet {page} number")
    x, y, w, h = box(number)
    under = [panel for panel in panels if box(panel)[0] <= x + w / 2 <= box(panel)[0] + box(panel)[2] and box(panel)[1] <= y + h / 2 <= box(panel)[1] + box(panel)[3]]
    found["numbers on their panels"].append(len(under) == 1 and number.zValue() > under[0].zValue())
sheets = manager.layoutByName("Sheet")
found["boxes"] = {name: [round(v, 2) for v in box(sheets.itemById(name))] for name in ("neighbour n_north", "page number")}
atlas = sheets.atlas()
atlas.beginRender()
found["neighbours"] = {}
for number in (0, 3):                                    # sheet 1 (top left) and sheet 4 (the middle row, on the right)
    atlas.seekTo(number)
    found["neighbours"][str(number + 1)] = {item.id(): item.currentText() for item in sheets.items()
                                            if isinstance(item, QgsLayoutItemLabel) and item.id().startswith("neighbour ")}
atlas.endRender()
print(json.dumps(found))
'''


@needs_e2e
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class AtlasTemplateEndToEndTest(unittest.TestCase):
    """The mini project from the template atlas at 1:12500, built to stage 5 in one run."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-e2e-atlas-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        cls.out = test_scaffold.prepare_mini(cls.tmp, cls.edit, template="atlas")
        cls.run5 = test_scaffold.build(cls.out, 5)
        assert cls.run5.returncode == 0, test_scaffold.text(cls.run5)
        cls.lines = test_scaffold.text(cls.run5).splitlines()
        cls.export = os.path.join(cls.out, "export")
        status, out, err = run_qgis(READ_ATLAS, os.path.join(cls.out, f"{NAME}.qgz"), timeout=300)
        assert status == 0, out + err
        cls.layouts = json.loads(out.strip().splitlines()[-1])

    @staticmethod
    def edit(out):
        path = os.path.join(out, "data-sources.yaml")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(content.replace("scale: 1:25000", "scale: 1:12500"))

    def pages(self, name: str) -> list:
        pdf = os.path.join(self.export, name)
        sizes = qgis_run.pdf_page_sizes(pdf)
        for width, height in sizes:
            self.assertAlmostEqual(width, A4_LANDSCAPE_PT[0], delta=1)
            self.assertAlmostEqual(height, A4_LANDSCAPE_PT[1], delta=1)
        with open(pdf, "rb") as f:
            self.assertNotIn(b"/Subtype /Image", f.read(), f"{name}: vector, not a picture")
        return sizes

    def test_atlas_template_stage5(self):
        self.assertIn("stage 4: atlas of 6 sheets (2 x 3), overview, register 7 names (1 feature without a name)", self.lines)
        self.assertEqual([len(self.pages(f"{NAME}-{part}.pdf")) for part in ("overview", "sheets", "index")], [1, 6, 1])
        first = self.lines.index(f"wrote export/{NAME}-overview.pdf (1 page)")
        self.assertEqual(self.lines[first:first + 3], [f"wrote export/{NAME}-overview.pdf (1 page)", f"wrote export/{NAME}-sheets.pdf (6 pages)",
                                                       f"wrote export/{NAME}-index.pdf (1 page)"])
        if qgis_run.tool("pdfunite"):
            self.assertEqual(len(self.pages(f"{NAME}.pdf")), 1 + 6 + 1)                 # the overview, the sheets, the register
            self.assertEqual(self.lines[first + 3], f"wrote export/{NAME}.pdf (8 pages: overview, 6 sheets, index)")
        else:
            self.assertEqual(self.lines[first + 3], "not checked: pdfunite missing, three PDFs written")
            self.assertFalse(os.path.exists(os.path.join(self.export, f"{NAME}.pdf")))
        self.assertEqual(self.lines[first + 4:first + 6], [f"wrote export/{NAME}.png to {NAME}_6.png (150 dpi)",
                                                           "wrote export/testsheet.pdf (3 pages)"])    # the test sheet: sheet 1
        self.assertEqual(len(qgis_run.pdf_page_sizes(os.path.join(self.export, "testsheet.pdf"))), 3)
        with open(os.path.join(self.export, "testsheet.md"), encoding="utf-8") as f:
            self.assertNotIn("FAIL", f.read())
        self.assertTrue(any(TESTSHEET_LINE.fullmatch(line) for line in self.lines))
        with open(os.path.join(self.export, "export.log"), encoding="utf-8") as f:
            self.assertIn("stage 4: atlas of 6 sheets (2 x 3), overview, register 7 names (1 feature without a name)", f.read().splitlines())
        self.assertEqual(self.lines[-3:], ["wrote export/export.log", "wrote stages/5.png to 5_6.png", f"wrote {NAME}.qgz"])

    def test_three_layouts_the_overview_with_the_sheet_cut(self):
        self.assertEqual(self.layouts["layouts"], ["Sheet", "Sheet index", "Sheet overview"])
        overview = self.layouts["Sheet overview"]
        self.assertEqual((overview["atlas"], overview["pages"]), (False, 1))
        self.assertEqual(overview["outlines"], [f"sheet {page}" for page in range(1, 7)])
        self.assertEqual([overview["labels"][f"sheet {page} number"] for page in range(1, 7)], [str(page) for page in range(1, 7)])
        self.assertEqual(overview["labels"]["title"], "Sheet")
        x, y, width, height, scale = self.layouts["overview map"]
        self.assertEqual(scale, 27000)                                  # what the 6150 x 4775 m of the sheets need, rounded up
        self.assertEqual((x, width), (10, 277))                         # as wide as the page between its margins
        self.assertLessEqual(y + height, 200)                           # and on the page, above its bottom margin
        self.assertEqual(self.layouts["numbers on their panels"], [True] * 6)    # each page number over its panel of paper
        self.assertTrue(self.layouts["Sheet"]["atlas"])
        self.assertEqual((self.layouts["Sheet index"]["atlas"], self.layouts["Sheet index"]["pages"]), (False, 1))

    def test_the_sheets_show_their_neighbours_at_the_edges(self):
        self.assertEqual(self.layouts["neighbours"]["1"], {"neighbour n_north": "", "neighbour n_east": "→ 2",
                                                           "neighbour n_south": "↓ 3", "neighbour n_west": ""})
        self.assertEqual(self.layouts["neighbours"]["4"], {"neighbour n_north": "↑ 2", "neighbour n_east": "",
                                                           "neighbour n_south": "↓ 6", "neighbour n_west": "← 3"})
        labels = self.layouts["Sheet"]["labels"]
        self.assertEqual((labels["grid A top"], labels["grid F top"], labels["grid 3 left"]), ("A", "F", "3"))    # a grid of 6 x 3 cells
        (nx, ny, nw, nh), (px, py, pw, ph) = self.layouts["boxes"]["neighbour n_north"], self.layouts["boxes"]["page number"]
        self.assertTrue(nx + nw <= px or py + ph <= ny or ny + nh <= py, self.layouts["boxes"])   # the page number has its own place
        self.assertAlmostEqual(nx + nw / 2, 23 + 251 / 2, places=2)                                # the north page centred on the map

    def test_the_test_sheet_shows_sheet_1_as_printed(self):
        """Page 1 of testsheet.pdf is page 1 of the sheets' PDF, drawn alike: sheet 1 with "1 / 6" and its neighbour pages."""
        pdftoppm = qgis_run.tool("pdftoppm")
        if pdftoppm is None:
            self.skipTest("not checked: pdftoppm missing")
        test_page = raster(pdftoppm, os.path.join(self.export, "testsheet.pdf"), 1)
        sheets = os.path.join(self.export, f"{NAME}-sheets.pdf")
        self.assertEqual(unlike(test_page, raster(pdftoppm, sheets, 1)), 0)
        self.assertGreater(unlike(test_page, raster(pdftoppm, sheets, 6)), 1000)   # the last sheet, where the export left the atlas

    def test_the_overview_and_the_register_embed_no_font(self):
        if qgis_run.tool("pdffonts") is None:
            self.skipTest("not checked: pdffonts missing")
        for part, pages in (("overview", 1), ("index", 1)):
            for page in range(1, pages + 1):
                with self.subTest(part=part, page=page):
                    self.assertEqual(testsheet.embedded_fonts(os.path.join(self.export, f"{NAME}-{part}.pdf"), page), [])

    def test_the_register_lists_page_and_cell(self):
        labels = self.layouts["Sheet index"]["labels"]
        self.assertEqual(labels["index: Ährenweg"], "Ährenweg")
        self.assertEqual(labels["index: Ährenweg cells"], "5 A2, 5 B1, 5 B2")        # the bottom-left sheet: page 5
        self.assertEqual(labels["index title"], "Index")


if __name__ == "__main__":
    unittest.main()
