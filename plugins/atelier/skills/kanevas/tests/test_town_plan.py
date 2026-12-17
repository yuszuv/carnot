"""The template town-plan: a town plan with a street index. Page 1 is the map with its grid, page 2 the title, the legend, the
scale bar, the credit line and the index of the names with their cells; the index goes on on pages after it when it needs them.

Run: python3 -m unittest tests.test_town_plan -v   (from the skill folder); the end-to-end class runs with `make e2e`
(KANEVAS_E2E=1), like tests/test_e2e.py.

The scaffold tests need no QGIS. The end-to-end class scaffolds the mini project from the template, builds it to stage 5 as a
user does and reads the layout back in a QGIS subprocess; it exports the layout once more with text as text (the product's PDF has
text as outlines) so that pdftotext can read page 2. Without pdftotext that check says `not checked` and skips. The mini
extent is 6 x 4 km at 1:25000, a map of 240 x 160 mm: a grid of 6 x 4 cells of 40 mm, Ährenweg in A4 (tests/make_fixture.py).
Everything is in /tmp and removed at the end.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `addClassCleanup(f, …)` is an `after(:all)` that runs
even when `before(:all)` failed; `importlib.util.spec_from_file_location` + `exec_module` is `load` of a file as a module.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS, SCRIPTS, run_qgis  # noqa: E402
import make_fixture  # noqa: E402
import qgis_run  # noqa: E402
import test_scaffold  # noqa: E402
from test_e2e import A4_LANDSCAPE_PT, needs_e2e  # noqa: E402

sys.path.insert(0, SCRIPTS)
import datasources  # noqa: E402
import scaffold  # noqa: E402

NAME = test_scaffold.NAME
UNCHECKED_MARK = "> **Unchecked:** the menu paths in this chapter have not been clicked through yet (QGIS 4.4, English UI)."


def load_build(path: str):
    """The build script of a scaffolded project as a module (it imports only the standard library and qgis_run until QGIS starts)."""
    spec = importlib.util.spec_from_file_location("town_plan_build", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TownPlanScaffoldTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-town-plan-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.out = os.path.join(self.tmp, "project")

    def test_scaffold_town_plan_needs_print_product(self):
        self.assertEqual(scaffold.MEDIA["town-plan"], "print")
        self.assertIn("town-plan", scaffold.templates())
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold.scaffold("town-plan", test_scaffold.TOKENS, self.out, "Web", NAME)
        self.assertIn("product 'Web' has medium 'screen': town-plan is for a print product", raised.exception.lines)
        self.assertFalse(os.path.exists(self.out))
        written = scaffold.scaffold("town-plan", test_scaffold.TOKENS, self.out, "Sheet", NAME)
        files = {os.path.relpath(path, self.out).replace(os.sep, "/") for path in written}
        self.assertEqual(files, {"build_project.py", "README.md", "Makefile", "tutorial/04b-grid-and-index.md", "data-sources.yaml",
                                 ".claude/rules/map-style.md", "models/prepare_layer.model3", *test_scaffold.CHAPTERS})
        for path in written:
            self.assertNotIn("{{", test_scaffold.read(path), path)
        compile(test_scaffold.read(os.path.join(self.out, "build_project.py")), "build_project.py", "exec")
        chapter = test_scaffold.read(os.path.join(self.out, "tutorial", "04b-grid-and-index.md"))
        self.assertEqual(chapter.splitlines()[0], UNCHECKED_MARK)
        self.assertIn("img/stage-4.png", chapter)
        self.assertIn("](img/stage-4_2.png)", chapter, "page 2 with the legend, the scale bar, the credit line and the index")
        self.assertIn("<!-- fill: ", chapter)

    def test_the_index_takes_the_layers_with_labels(self):
        scaffold.scaffold("town-plan", test_scaffold.TOKENS, self.out, "Sheet", NAME)
        build = load_build(os.path.join(self.out, "build_project.py"))
        ds = datasources.load(os.path.join(test_scaffold.MINI, "data-sources.yaml"))
        self.assertEqual(build.INDEX_LAYERS, ())
        self.assertEqual(build.index_sources(ds), [("places", "name"), ("streets", "name")])    # empty: every layer with labels
        build.INDEX_LAYERS = ("streets",)
        self.assertEqual(build.index_sources(ds), [("streets", "name")])
        build.INDEX_LAYERS = ("streets", "roads", "lanes")
        with self.assertRaises(build.Stop) as raised:
            build.index_sources(ds)
        self.assertEqual(list(raised.exception.lines), ["error: INDEX_LAYERS names roads, lanes: no layer with labels in data-sources.yaml"])


# Reads the town plan of a built project → one JSON line, and exports it with text as text to argv[2] (for pdftotext).
READ_TOWN_PLAN = r'''
import json, sys
import qgis_run
qgis_run.start()
from qgis.core import Qgis, QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemPolyline, QgsProject
project = QgsProject()
assert project.read(sys.argv[1]), "cannot read " + sys.argv[1]
layout = project.layoutManager().layoutByName("Sheet")
items = [item for item in layout.items() if hasattr(item, "id")]
settings = QgsLayoutExporter.PdfExportSettings()
settings.textRenderFormat = Qgis.TextRenderFormat.AlwaysText
done = QgsLayoutExporter(layout).exportToPdf(sys.argv[2], settings)
print(json.dumps({
    "exported": done == QgsLayoutExporter.ExportResult.Success,
    "pages": layout.pageCollection().pageCount(),
    "labels": {item.id(): [item.text(), item.page()] for item in items if isinstance(item, QgsLayoutItemLabel) and item.id()},
    "grid_lines": sorted({item.page() for item in items if isinstance(item, QgsLayoutItemPolyline) and item.id().startswith("grid line")}),
    "pages_of": {name: layout.itemById(name).page() for name in ("main map", "scale bar", "credit")},
}))
'''


@needs_e2e
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class TownPlanEndToEndTest(unittest.TestCase):
    """The mini project from the template town-plan, built to stage 5 in one run."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-e2e-town-plan-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        cls.out = test_scaffold.prepare_mini(cls.tmp, template="town-plan")
        cls.run5 = test_scaffold.build(cls.out, 5)
        assert cls.run5.returncode == 0, test_scaffold.text(cls.run5)
        cls.lines = test_scaffold.text(cls.run5).splitlines()
        cls.export = os.path.join(cls.out, "export")
        cls.text_pdf = os.path.join(cls.tmp, "text.pdf")
        status, out, err = run_qgis(READ_TOWN_PLAN, os.path.join(cls.out, f"{NAME}.qgz"), cls.text_pdf, timeout=300)
        assert status == 0, out + err
        cls.layout = json.loads(out.strip().splitlines()[-1])

    def test_town_plan_stage5(self):
        pdf = os.path.join(self.export, f"{NAME}.pdf")
        sizes = qgis_run.pdf_page_sizes(pdf)
        self.assertGreaterEqual(len(sizes), 2)
        for width, height in sizes:
            self.assertAlmostEqual(width, A4_LANDSCAPE_PT[0], delta=1)
            self.assertAlmostEqual(height, A4_LANDSCAPE_PT[1], delta=1)
        with open(pdf, "rb") as f:
            self.assertNotIn(b"/Subtype /Image", f.read(), "vector, not a picture")
        line = ("stage 4: layout Sheet (A4 landscape, 297 x 210 mm, 2 pages: map, index), 7 legend entries, grid 6 x 4, "
                "index 7 names (1 feature without a name)")
        self.assertIn(line, self.lines)
        with open(os.path.join(self.export, "export.log"), encoding="utf-8") as f:
            self.assertIn(line, f.read().splitlines())                              # export.log names the grid
        first = self.lines.index(f"wrote export/{NAME}.pdf (2 pages)")
        self.assertEqual(self.lines[first:first + 3], [f"wrote export/{NAME}.pdf (2 pages)", f"wrote export/{NAME}.png to {NAME}_2.png (150 dpi)",
                                                       "wrote export/testsheet.pdf (4 pages)"])
        self.assertEqual(len(qgis_run.pdf_page_sizes(os.path.join(self.export, "testsheet.pdf"))), 4)
        with open(os.path.join(self.export, "testsheet.md"), encoding="utf-8") as f:
            self.assertNotIn("FAIL", f.read())

    def test_page_1_is_the_map_with_its_grid_page_2_the_furniture_and_the_index(self):
        labels, pages_of = self.layout["labels"], self.layout["pages_of"]
        self.assertEqual(self.layout["pages"], 2)
        self.assertEqual(pages_of["main map"], 0)
        self.assertEqual(self.layout["grid_lines"], [0])
        for text in ("A", "F", "1", "4"):
            self.assertEqual(labels[f"grid {text} top" if text.isalpha() else f"grid {text} left"], [text, 0])
        self.assertEqual(labels["title"], ["Sheet", 1])
        self.assertEqual((pages_of["scale bar"], pages_of["credit"]), (1, 1))
        self.assertEqual(labels["index: Ährenweg"], ["Ährenweg", 1])
        self.assertEqual(labels["index: Ährenweg cells"], ["A4", 1])
        self.assertEqual(labels["index: Am Quellsee cells"], ["B3, C3", 1])      # two features, one entry

    def test_the_tutorial_gets_page_2_with_the_legend_and_the_index(self):
        out = os.path.join(self.tmp, "tutorial")                                   # a copy: stage 4 on its own leaves stages/4.png and 4_2.png
        shutil.copytree(self.out, out)
        done = test_scaffold.build(out, 4)
        self.assertEqual(done.returncode, 0, test_scaffold.text(done))
        result = test_scaffold.run_script(os.path.join(test_scaffold.SCRIPTS, "tutorial.py"), "--project", f"{NAME}.qgz", cwd=out)
        lines = test_scaffold.text(result).splitlines()
        self.assertEqual(result.returncode, 0, lines)
        self.assertIn("stage-4_2.png: copied from stages/4_2.png", lines)
        self.assertNotIn("04b-grid-and-index.md: missing img/stage-4_2.png", lines)
        with open(os.path.join(out, "stages", "4_2.png"), "rb") as built, \
                open(os.path.join(out, "tutorial", "img", "stage-4_2.png"), "rb") as copied:
            self.assertEqual(built.read(), copied.read())

    def test_page_2_of_the_pdf_names_aehrenweg_and_its_cell(self):
        pdftotext = shutil.which("pdftotext")
        if pdftotext is None:
            self.skipTest("not checked: pdftotext missing")
        self.assertTrue(self.layout["exported"])
        page2 = subprocess.run([pdftotext, "-layout", "-f", "2", "-l", "2", self.text_pdf, "-"], capture_output=True)
        self.assertEqual(page2.returncode, 0, page2.stderr)
        text = page2.stdout.decode("utf-8")
        self.assertRegex(text, "Ährenweg +A4")
        self.assertRegex(text, r"Am Quellsee +B3, C3")
        page1 = subprocess.run([pdftotext, "-f", "1", "-l", "1", self.text_pdf, "-"], capture_output=True).stdout.decode("utf-8")
        self.assertIsNone(re.search(r"Am Quellsee +B3", page1), "the index is not on the map page")


if __name__ == "__main__":
    unittest.main()
