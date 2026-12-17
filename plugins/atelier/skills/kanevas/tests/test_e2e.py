"""End to end: the mini project from the GeoPackage to the printed sheet, the way a user builds it.

The template web-map has its own end-to-end class at the end (`make style`, `make tiles`, `make glyphs`, then the local server).

Run: make e2e   (from the skill folder), or KANEVAS_E2E=1 python3 -m unittest tests.test_e2e -v

It takes a minute or two, so `make test` (which finds this file too) skips it unless KANEVAS_E2E=1 is set; `make e2e` sets it.

make_fixture writes the GeoPackage, scaffold.py makes the project (template sheet-inset) and `build_project.py --stage N`
builds stages 1 to 5 in turn, each as a subprocess in a temp folder in /tmp, which is removed at the end. Before the build the
project holds the user's hand work: meine-mini-sheet.qgz and the project files; the build may write only the project
(mini-sheet.qgz) and its generated folders (design/build/, stages/, export/). Skips itself without QGIS or osgeo.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `self.assertAlmostEqual(a, b, delta=d)` is
`assert_in_delta b, a, d`; `{k: v for …}` builds a Hash.
"""
import getpass
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS, run_qgis  # noqa: E402
import make_fixture  # noqa: E402
import qgis_run  # noqa: E402
import test_scaffold  # noqa: E402
import web_style  # noqa: E402

NAME = test_scaffold.NAME
GENERATED = ("design/build/", "stages/", "export/", f"{NAME}.qgz")      # what the build may write
A4_LANDSCAPE_PT = (841.89, 595.28)
TESTSHEET_LINE = re.compile(r"wrote export/testsheet\.md \((\d+) checked, (\d+) failed, (\d+) not checked\)")
E2E = os.environ.get("KANEVAS_E2E", "") not in ("", "0")
needs_e2e = unittest.skipUnless(E2E, "end to end: run make e2e (or set KANEVAS_E2E=1)")

# Reads the layout of a built project → one JSON line. argv[1] is the .qgz
READ_LAYOUT = r'''
import json, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsLayoutItemLabel, QgsLayoutItemMap, QgsLayoutItemScaleBar, QgsProject
project = QgsProject()
assert project.read(sys.argv[1]), "cannot read " + sys.argv[1]
layout = project.layoutManager().layoutByName("Sheet")
items = [item for item in layout.items() if hasattr(item, "id")]
size = layout.pageCollection().page(0).pageSize()
print(json.dumps({
    "page": [size.width(), size.height()],
    "maps": sorted(item.id() for item in items if isinstance(item, QgsLayoutItemMap)),
    "scale": next(item.scale() for item in items if item.id() == "main map"),
    "theme": next(item.followVisibilityPresetName() if item.followVisibilityPreset() else None for item in items if item.id() == "main map"),
    "bars": sum(isinstance(item, QgsLayoutItemScaleBar) for item in items),
    "texts": sorted(item.text() for item in items if isinstance(item, QgsLayoutItemLabel)),
    "credit": next(item.text() for item in items if item.id() == "credit"),
}))
'''


def snapshot(folder: str) -> dict:
    """{relative path: bytes} of every file below `folder` the build must not write."""
    found = test_scaffold.tree(folder)
    return {path: data for path, data in found.items() if not path.replace(os.sep, "/").startswith(GENERATED)}


@needs_e2e
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class EndToEndTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-e2e-")
        cls.out = test_scaffold.prepare_mini(cls.tmp)
        with open(os.path.join(cls.out, f"meine-{NAME}.qgz"), "wb") as f:
            f.write(b"PK\x03\x04 the user's own project, refined by hand\n")
        cls.before = snapshot(cls.out)
        cls.runs = {}
        for stage in (1, 2, 3, 4, 5):
            cls.runs[stage] = test_scaffold.build(cls.out, stage)
            assert cls.runs[stage].returncode == 0, test_scaffold.text(cls.runs[stage])
        cls.lines = test_scaffold.text(cls.runs[5]).splitlines()
        cls.export = os.path.join(cls.out, "export")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_e2e_builds_sheet_pdf(self):
        pdf = os.path.join(self.export, f"{NAME}.pdf")
        self.assertTrue(os.path.isfile(pdf))
        sizes = qgis_run.pdf_page_sizes(pdf)
        self.assertEqual(len(sizes), 1)
        self.assertAlmostEqual(sizes[0][0], A4_LANDSCAPE_PT[0], delta=1)        # R10: QGIS writes the MediaBox in whole points
        self.assertAlmostEqual(sizes[0][1], A4_LANDSCAPE_PT[1], delta=1)
        with open(pdf, "rb") as f:
            data = f.read()
        info = next(head for head in qgis_run.pdf_objects(data).values() if b"/Producer" in head)
        self.assertNotIn(getpass.getuser().encode("utf-8"), info)
        self.assertNotIn(b"/Subtype /Image", data, "vector, not a picture")

    def test_e2e_log_counts_else(self):                                         # Review Focus 3, R4
        self.assertIn("else: 1 feature(s) in landcover", self.lines)
        with open(os.path.join(self.export, "export.log"), encoding="utf-8") as f:
            self.assertIn("else: 1 feature(s) in landcover", f.read().splitlines())

    def test_build_never_touches_meine(self):                                   # Review Focus 4
        after = snapshot(self.out)
        self.assertIn(f"meine-{NAME}.qgz", after)
        self.assertEqual(sorted(after), sorted(self.before))
        for path, data in self.before.items():
            self.assertEqual(after[path], data, path)

    def test_stage_pngs_written(self):
        for stage in (1, 2, 3, 4, 5):
            with open(os.path.join(self.out, "stages", f"{stage}.png"), "rb") as f:
                self.assertTrue(f.read(8).startswith(b"\x89PNG"), stage)
            self.assertIn(f"wrote stages/{stage}.png", test_scaffold.text(self.runs[stage]).splitlines())
        with open(os.path.join(self.export, f"{NAME}.png"), "rb") as f:
            head = f.read(24)
        width, height = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
        self.assertAlmostEqual(width, 297 / 25.4 * 150, delta=1)                # 150 dpi
        self.assertAlmostEqual(height, 210 / 25.4 * 150, delta=1)

    def test_the_sheet_has_its_maps_scale_bar_legend_and_credit_line(self):
        status, out, err = run_qgis(READ_LAYOUT, os.path.join(self.out, f"{NAME}.qgz"))
        self.assertEqual(status, 0, out + err)
        found = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(found["page"], [297, 210])
        self.assertEqual(found["maps"], ["inset", "main map"])                 # the mini tokens have an inset rule
        self.assertEqual(found["scale"], 25000)
        self.assertEqual(found["theme"], "print")                              # the main map follows the theme, not a frozen layer set
        self.assertEqual(found["bars"], 1)
        for text in ("Wood and copse", "Open heath", "Lake and pond", "Road open to traffic", "Farm or forest track",
                     "Chapel or wayside shrine", "Village name"):
            self.assertIn(text, found["texts"])
        self.assertNotIn("Kieselbach", found["texts"], "the legend shows no data value (R26b)")
        self.assertEqual(found["credit"], "Synthetic test data from the carnot repository")    # the attribution, verbatim
        self.assertIn("stage 4: layout Sheet (A4 landscape, 297 x 210 mm), 7 legend entries, inset 1:200000", self.lines)

    def test_export_log_names_the_source_of_every_layer(self):
        with open(os.path.join(self.export, "export.log"), encoding="utf-8") as f:
            log = f.read()
        for layer in ("landcover", "water", "roads", "sights", "places", "streets"):
            self.assertIn(f"layer {layer}\n  licence: CC0-1.0\n  attribution: Synthetic test data from the carnot repository\n"
                          f"  fetch: echo placeholder, never run - tests/make_fixture.py writes mini.gpkg\n", log)
        first = self.lines.index(f"wrote export/{NAME}.pdf")
        self.assertEqual(self.lines[first:first + 3], [f"wrote export/{NAME}.pdf", f"wrote export/{NAME}.png (150 dpi)",
                                                       "wrote export/testsheet.pdf (3 pages)"])
        self.assertEqual(self.lines[-3:], ["wrote export/export.log", "wrote stages/5.png", f"wrote {NAME}.qgz"])

    def test_e2e_writes_a_test_sheet_that_finds_nothing_off(self):
        pdf, report = (os.path.join(self.export, f"testsheet.{suffix}") for suffix in ("pdf", "md"))
        sizes = qgis_run.pdf_page_sizes(pdf)
        self.assertEqual(len(sizes), 3)
        for width, height in sizes:
            self.assertAlmostEqual(width, A4_LANDSCAPE_PT[0], delta=1)
            self.assertAlmostEqual(height, A4_LANDSCAPE_PT[1], delta=1)
        with open(pdf, "rb") as f:
            data = f.read()
        info = next(head for head in qgis_run.pdf_objects(data).values() if b"/Producer" in head)
        self.assertNotIn(getpass.getuser().encode("utf-8"), info)
        with open(report, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("- product: Sheet\n", text)
        self.assertIn("ok: page sizes: 3 pages of ", text)
        self.assertNotIn("- commit:", text)                                        # the temp folder is no git repository
        self.assertNotIn("FAIL", text)
        found = next(TESTSHEET_LINE.fullmatch(line) for line in self.lines if TESTSHEET_LINE.fullmatch(line))
        self.assertEqual(found.group(2), "0")
        self.assertEqual(text.count("- not checked:"), int(found.group(3)))        # what a missing tool leaves out is in the report
        self.assertEqual(sum(line.startswith("testsheet: not checked:") for line in self.lines), int(found.group(3)))


# Reads the atlas of a built project → one JSON line. argv[1] is the .qgz
READ_ATLAS = r'''
import json, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsLayoutItemLabel, QgsLayoutItemMap, QgsProject
project = QgsProject()
assert project.read(sys.argv[1]), "cannot read " + sys.argv[1]
layout = project.layoutManager().layoutByName("Sheet")
atlas = layout.atlas()
items = {item.id(): item for item in layout.items() if hasattr(item, "id")}
print(json.dumps({
    "enabled": atlas.enabled(),
    "sheets": atlas.updateFeatures(),
    "coverage": atlas.coverageLayer().name() if atlas.coverageLayer() else None,
    "driven": items["main map"].atlasDriven(),
    "label": items["page number"].text(),
    "overview": items["inset"].overviews().overview(0).linkedMap().id(),
    "theme": items["main map"].followVisibilityPresetName(),
}))
'''


@needs_e2e
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class AtlasEndToEndTest(unittest.TestCase):
    """build_project.py --atlas on the mini project at 1:10000: the extent of 6000 x 4000 m is 600 x 400 mm, the sheet (the
    page less the margins, the inset column and the band) 240 x 160 mm, so the grid has 3 x 3 sheets."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-e2e-")
        cls.out = test_scaffold.prepare_mini(cls.tmp, lambda out: cls.edit(out))
        with open(os.path.join(cls.out, f"meine-{NAME}.qgz"), "wb") as f:
            f.write(b"PK\x03\x04 the user's own project, refined by hand\n")
        cls.before = snapshot(cls.out)
        cls.run5 = test_scaffold.build(cls.out, 5, "--atlas")
        assert cls.run5.returncode == 0, test_scaffold.text(cls.run5)
        cls.lines = test_scaffold.text(cls.run5).splitlines()
        cls.export = os.path.join(cls.out, "export")

    @staticmethod
    def edit(out):
        path = os.path.join(out, "data-sources.yaml")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(content.replace("scale: 1:25000", "scale: 1:10000"))
        os.makedirs(os.path.join(out, "stages"))
        with open(os.path.join(out, "stages", "5_12.png"), "wb") as f:      # a sheet of an earlier, longer atlas
            f.write(b"from an earlier build")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_pdf_has_a_page_per_sheet(self):
        pdf = os.path.join(self.export, f"{NAME}.pdf")
        sizes = qgis_run.pdf_page_sizes(pdf)
        self.assertEqual(len(sizes), 9)
        for width, height in sizes:
            self.assertAlmostEqual(width, A4_LANDSCAPE_PT[0], delta=1)
            self.assertAlmostEqual(height, A4_LANDSCAPE_PT[1], delta=1)
        with open(pdf, "rb") as f:
            self.assertNotIn(b"/Subtype /Image", f.read(), "vector, not a picture")

    def test_the_lines_name_the_sheets(self):
        self.assertIn("stage 4: layout Sheet (A4 landscape, 297 x 210 mm), 7 legend entries, overview 1:250000, "
                      "atlas of 9 sheets (3 x 3, overlap 10 mm)", self.lines)
        first = self.lines.index(f"wrote export/{NAME}.pdf (9 pages)")
        self.assertEqual(self.lines[first:first + 3], [f"wrote export/{NAME}.pdf (9 pages)", f"wrote export/{NAME}.png to {NAME}_9.png (150 dpi)",
                                                       "wrote export/testsheet.pdf (3 pages)"])
        self.assertEqual(self.lines[-3:], ["wrote export/export.log", "wrote stages/5.png to 5_9.png", f"wrote {NAME}.qgz"])

    def test_the_test_sheet_is_of_the_sheet_not_the_series(self):
        self.assertEqual(len(qgis_run.pdf_page_sizes(os.path.join(self.export, "testsheet.pdf"))), 3)     # the product page, the checks, the greys
        self.assertTrue(os.path.isfile(os.path.join(self.export, "testsheet.md")))

    def test_the_test_sheet_shows_sheet_1_as_printed(self):
        """Page 1 of testsheet.pdf is page 1 of the atlas PDF, drawn alike (the export left the atlas on sheet 9)."""
        from test_atlas_template import raster, unlike
        pdftoppm = qgis_run.tool("pdftoppm")
        if pdftoppm is None:
            self.skipTest("not checked: pdftoppm missing")
        test_page = raster(pdftoppm, os.path.join(self.export, "testsheet.pdf"), 1)
        atlas = os.path.join(self.export, f"{NAME}.pdf")
        self.assertEqual(unlike(test_page, raster(pdftoppm, atlas, 1)), 0)
        self.assertGreater(unlike(test_page, raster(pdftoppm, atlas, 9)), 1000)

    def test_there_is_a_png_per_sheet(self):
        names = sorted(name for name in os.listdir(self.export) if name.endswith(".png"))
        self.assertEqual(names, sorted([f"{NAME}.png", *(f"{NAME}_{n}.png" for n in range(2, 10))]))
        self.assertEqual(sorted(name for name in os.listdir(os.path.join(self.out, "stages")) if name.startswith("5")),
                         sorted(["5.png", *(f"5_{n}.png" for n in range(2, 10))]))

    def test_the_project_keeps_the_atlas(self):
        status, out, err = run_qgis(READ_ATLAS, os.path.join(self.out, f"{NAME}.qgz"))
        self.assertEqual(status, 0, out + err)
        self.assertEqual(json.loads(out.strip().splitlines()[-1]),
                         {"enabled": True, "sheets": 9, "coverage": "sheets", "driven": True, "label": "[% @atlas_featurenumber %] / [% @atlas_totalfeatures %]",
                          "overview": "main map", "theme": "print"})

    def test_sheet_inset_atlas_still_builds(self):
        """The sheet grid has the neighbour fields of the template atlas now (E9): sheet-inset's --atlas, which does not use them,
        builds as before (setUpClass asserts exit 0, the other tests here what it wrote)."""
        from osgeo import ogr
        source = ogr.Open(os.path.join(self.out, "stages", "sheets.gpkg"))
        layer = source.GetLayerByName("sheets")
        definition = layer.GetLayerDefn()
        self.assertEqual([definition.GetFieldDefn(i).GetName() for i in range(definition.GetFieldCount())],
                         ["page", "n_north", "n_east", "n_south", "n_west"])
        self.assertEqual(layer.GetFeatureCount(), 9)
        source = None

    def test_the_atlas_build_never_touches_meine(self):                         # Review Focus 4
        after = snapshot(self.out)
        self.assertEqual(sorted(after), sorted(self.before))
        for path, data in self.before.items():
            self.assertEqual(after[path], data, path)


@needs_e2e
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class KnockoutEndToEndTest(unittest.TestCase):
    """The mini project with `knockout: true` on the type role of the village names: stage 3 says so, and the sheet's PDF
    stays vector with the label masks in it."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-e2e-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)          # also when the build below fails
        cls.out = test_scaffold.prepare_mini(cls.tmp, lambda out: cls.edit(out))
        cls.run5 = test_scaffold.build(cls.out, 5)
        assert cls.run5.returncode == 0, test_scaffold.text(cls.run5)
        cls.lines = test_scaffold.text(cls.run5).splitlines()

    @staticmethod
    def edit(out):
        path = os.path.join(out, "design", "tokens.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["typography"]["place"]["$extensions"]["de.sternprodukt"]["knockout"] = True
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def test_stage_3_names_the_knocked_out_layers(self):
        self.assertIn("knockout: 2 layer(s)", self.lines)                     # places and streets, both in typography.place
        self.assertEqual(self.lines.index("knockout: 2 layer(s)"), self.lines.index("labels: 2 layer(s)") + 1)

    def test_the_pdf_with_label_masks_stays_vector(self):
        with open(os.path.join(self.out, "export", f"{NAME}.pdf"), "rb") as f:
            self.assertNotIn(b"/Subtype /Image", f.read(), "vector, not a picture")


@needs_e2e
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class EmptyLayerTest(unittest.TestCase):
    def test_an_empty_layer_stops_the_export_with_its_id(self):                 # Review Focus 5
        def add_empty(out):
            path = os.path.join(out, "data-sources.yaml")
            with open(path, encoding="utf-8") as f:
                content = f.read()
            empty = re.search(r"  - id: water\n.*?(?=\n  - id: )", content, re.S).group(0)
            empty = empty.replace("id: water", "id: empty").replace("layer: water", "layer: empty")
            empty = re.sub(r"(fetch|prepare): 2\n", r"\1: 0\n", empty)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content.replace("  - id: roads", empty + "\n\n  - id: roads", 1))
        with tempfile.TemporaryDirectory(prefix="kanevas-e2e-") as tmp:
            out = test_scaffold.prepare_mini(tmp, add_empty)
            os.makedirs(os.path.join(out, "export"))
            stale = [os.path.join(out, "export", name) for name in (f"{NAME}.pdf", f"{NAME}.png", f"{NAME}_3.png", "testsheet.pdf", "testsheet.md",
                                                                     "export.log")]
            for path in stale:                                                  # what an earlier good build left
                with open(path, "wb") as f:
                    f.write(b"from an earlier build")
            result = test_scaffold.build(out, 5)
            self.assertEqual(result.returncode, 1, test_scaffold.text(result))
            self.assertIn("error: layer empty: no features", test_scaffold.text(result).splitlines())
            for path in stale:
                self.assertFalse(os.path.exists(path), f"{path} is from an earlier build and must not stay beside a refusal")
            self.assertFalse(os.path.exists(os.path.join(out, f"{NAME}.qgz")))


@needs_e2e
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO and qgis_run.qgis_process_command(), "no osgeo or qgis_process")
@unittest.skipUnless(shutil.which("make"), "make not installed")
class ModelPrepareEndToEndTest(unittest.TestCase):
    """The data step of a project the way a user runs it: `make prepare` runs the model of the roads layer (the mini data-sources
    keeps the roads only: no track), then `make stage5` builds the sheet from what the model left, and its export.log names the model."""
    BOTH = "FILTER: '\"class\" IN (''road'', ''track'')'"           # the FILTER of the mini data-sources, as YAML writes it
    ROADS = "FILTER: '\"class\" = ''road'''"

    @classmethod
    def setUpClass(cls):
        def only_roads(out):
            path = os.path.join(out, "data-sources.yaml")
            with open(path, encoding="utf-8") as f:
                content = f.read()
            floors = "fetch: 4\n      prepare: 4\n"                      # both floors count the file the model leaves: two roads
            assert content.count(cls.BOTH) == 1 and content.count(floors) == 1
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(content.replace(cls.BOTH, cls.ROADS).replace(floors, "fetch: 2\n      prepare: 2\n"))
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-e2e-model-")
        cls.out = test_scaffold.prepare_mini(cls.tmp, only_roads)
        cls.prepare = subprocess.run(["make", "prepare"], cwd=cls.out, capture_output=True)
        cls.stage5 = subprocess.run(["make", "stage5"], cwd=cls.out, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_e2e_prepare_by_model_then_stage5(self):
        self.assertEqual(self.prepare.returncode, 0, test_scaffold.text(self.prepare))
        lines = test_scaffold.text(self.prepare).splitlines()
        self.assertIn("prepare roads: model models/prepare_layer.model3", lines)
        self.assertIn("floor ok: roads 2 \u2265 2", lines)
        from osgeo import ogr
        source = ogr.Open(os.path.join(self.out, "mini.gpkg"))
        roads = source.GetLayerByName("roads")
        self.assertEqual(sorted(feature.GetField("class") for feature in roads), ["road", "road"])    # the model dropped the tracks
        self.assertEqual(source.GetLayerByName("water").GetFeatureCount(), 2)                       # the other layers stay
        source = None
        self.assertEqual(self.stage5.returncode, 0, test_scaffold.text(self.stage5))
        with open(os.path.join(self.out, "export", "export.log"), encoding="utf-8") as f:
            log = f.read()
        self.assertIn("layer roads\n", log)
        self.assertRegex(log, r"(?m)^  prepare: model models/prepare_layer\.model3 .*CRS.*EPSG:25833.*EXTENT.*FILTER.*class.* = .road")
        self.assertIn("  use: any\n", log)
        self.assertEqual(log.count("  prepare: model"), 1)                                           # only the roads run a model
        self.assertEqual(log.count("  use: "), 6)                                                    # every layer says its use


@needs_e2e
@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO and qgis_run.pmtiles_driver(), "no osgeo with the PMTiles driver")
@unittest.skipUnless(shutil.which("make"), "make not installed")
class WebMapEndToEndTest(unittest.TestCase):
    """The template web-map the way a user runs it: scaffold, `make style`, `make tiles`, `make glyphs`, then the local server answers
    the viewer's requests: the style, the sprite, a glyph range and the tiles by byte range. The JavaScript libraries are not fetched
    (no network in a test), so the viewer itself is not run here."""

    @classmethod
    def setUpClass(cls):
        import test_web_map
        cls.web = test_web_map
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-e2e-web-")
        cls.out = os.path.join(cls.tmp, "project")
        os.makedirs(os.path.join(cls.out, "design"))
        shutil.copy(test_scaffold.TOKENS, os.path.join(cls.out, "design", "tokens.json"))
        shutil.copytree(os.path.join(test_scaffold.MINI, "symbols"), os.path.join(cls.out, "design", "symbols"))
        test_web_map.scaffold_web(cls.out, tokens=os.path.join(cls.out, "design", "tokens.json"))
        shutil.copy(os.path.join(test_scaffold.MINI, "data-sources.yaml"), os.path.join(cls.out, "data-sources.yaml"))
        make_fixture.make(cls.out)
        with open(os.path.join(cls.out, f"meine-{NAME}.qgz"), "wb") as f:
            f.write(b"PK\x03\x04 the user's own project, refined by hand\n")
        cls.before = snapshot_web(cls.out)
        cls.runs = {}
        for target in ("style", "tiles", "glyphs"):
            cls.runs[target] = subprocess.run(["make", target], cwd=cls.out, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_style_and_tiles_are_built_by_make(self):
        for target in ("style", "tiles"):
            self.assertEqual(self.runs[target].returncode, 0, test_scaffold.text(self.runs[target]))
        self.assertTrue(os.path.isfile(os.path.join(self.out, "design", "build", "maplibre-style.json")))
        self.assertTrue(os.path.isfile(os.path.join(self.out, "tiles", "Mini.pmtiles")))
        self.assertIn("\u2192 tiles/Mini.pmtiles: 6 layers, zoom 12 to 16", test_scaffold.text(self.runs["tiles"]).replace(self.out + "/", ""))

    def test_glyphs_are_built_or_switched_off_loudly(self):
        if web_style.glyph_builder() is None:
            self.assertEqual(self.runs["glyphs"].returncode, 3, test_scaffold.text(self.runs["glyphs"]))
            self.assertIn("labels off: no glyph builder", test_scaffold.text(self.runs["style"]))
        elif not os.path.isdir(os.path.join(self.out, "glyphs")):
            self.assertIn("missing font", test_scaffold.text(self.runs["glyphs"]))            # the tokens' font is not installed here
        else:
            self.assertEqual(self.runs["glyphs"].returncode, 0, test_scaffold.text(self.runs["glyphs"]))

    def test_the_server_answers_what_the_viewer_asks(self):
        httpd = self.web.serve.make_server(0, self.out)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            def get(path, headers=None):
                connection = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
                connection.request("GET", path, headers=headers or {})
                response = connection.getresponse()
                return response.status, dict(response.getheaders()), response.read()
            status, _, body = get("/index.html")
            self.assertEqual(status, 200)
            self.assertIn(b"vendor/maplibre-gl.js", body)
            status, headers, body = get("/design/build/maplibre-style.json")
            self.assertEqual((status, headers["Content-Type"]), (200, "application/json"))
            style = json.loads(body)
            self.assertEqual(style["sources"]["kanevas"]["url"], "pmtiles://tiles/Mini.pmtiles")
            self.assertEqual(get("/design/build/sprite.png")[0], 200)
            status, headers, body = get("/tiles/Mini.pmtiles", {"Range": "bytes=0-126"})        # the header of a PMTiles archive
            self.assertEqual((status, headers["Content-Range"].split("/")[0]), (206, "bytes 0-126"))
            self.assertEqual(body[:7], b"PMTiles")
            self.assertEqual(get("/tiles/Mini.pmtiles", {"Range": "bytes=999999999-"})[0], 416)
            if os.path.isdir(os.path.join(self.out, "glyphs")):
                font = os.listdir(os.path.join(self.out, "glyphs"))[0]
                status, headers, _ = get(f"/glyphs/{font.replace(' ', '%20')}/0-255.pbf")
                self.assertEqual((status, headers["Content-Type"]), (200, "application/x-protobuf"))
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_the_build_writes_only_its_own_folders_and_never_meine(self):             # Review Focus 4
        after = snapshot_web(self.out)
        self.assertEqual(sorted(after), sorted(self.before))
        for path, data in self.before.items():
            self.assertEqual(after[path], data, path)
        self.assertIn(f"meine-{NAME}.qgz", after)


def snapshot_web(folder: str) -> dict:
    """{relative path: bytes} of every file below `folder` that the web build must not write."""
    generated = ("design/build/", "tiles/", "glyphs/")
    return {path: data for path, data in test_scaffold.tree(folder).items() if not path.replace(os.sep, "/").startswith(generated)}


if __name__ == "__main__":
    unittest.main()
