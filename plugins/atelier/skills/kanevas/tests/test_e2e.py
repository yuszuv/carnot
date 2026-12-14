"""End to end: the mini project from the GeoPackage to the printed sheet, the way a user builds it.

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
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS, run_qgis  # noqa: E402
import make_fixture  # noqa: E402
import qgis_run  # noqa: E402
import test_scaffold  # noqa: E402

NAME = test_scaffold.NAME
GENERATED = ("design/build/", "stages/", "export/", f"{NAME}.qgz")      # what the build may write
A4_LANDSCAPE_PT = (841.89, 595.28)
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
                     "Chapel or wayside shrine", "Village name", "Kieselbach"):
            self.assertIn(text, found["texts"])
        self.assertEqual(found["credit"], "Synthetic test data from the carnot repository")    # the attribution, verbatim
        self.assertIn("stage 4: layout Sheet (A4 landscape, 297 x 210 mm), 7 legend entries, inset 1:200000", self.lines)

    def test_export_log_names_the_source_of_every_layer(self):
        with open(os.path.join(self.export, "export.log"), encoding="utf-8") as f:
            log = f.read()
        for layer in ("landcover", "water", "roads", "sights", "places"):
            self.assertIn(f"layer {layer}\n  licence: CC0-1.0\n  attribution: Synthetic test data from the carnot repository\n"
                          f"  fetch: echo placeholder, never run - tests/make_fixture.py writes mini.gpkg\n", log)
        self.assertEqual(self.lines[-5:], [f"wrote export/{NAME}.pdf", f"wrote export/{NAME}.png (150 dpi)", "wrote export/export.log",
                                           "wrote stages/5.png", f"wrote {NAME}.qgz"])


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
        self.assertEqual(self.lines[-5:], [f"wrote export/{NAME}.pdf (9 pages)", f"wrote export/{NAME}.png to {NAME}_9.png (150 dpi)",
                                           "wrote export/export.log", "wrote stages/5.png to 5_9.png", f"wrote {NAME}.qgz"])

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

    def test_the_atlas_build_never_touches_meine(self):                         # Review Focus 4
        after = snapshot(self.out)
        self.assertEqual(sorted(after), sorted(self.before))
        for path, data in self.before.items():
            self.assertEqual(after[path], data, path)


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
            stale = [os.path.join(out, "export", name) for name in (f"{NAME}.pdf", f"{NAME}.png", f"{NAME}_3.png", "export.log")]
            for path in stale:                                                  # what an earlier good build left
                with open(path, "wb") as f:
                    f.write(b"from an earlier build")
            result = test_scaffold.build(out, 5)
            self.assertEqual(result.returncode, 1, test_scaffold.text(result))
            self.assertIn("error: layer empty: no features", test_scaffold.text(result).splitlines())
            for path in stale:
                self.assertFalse(os.path.exists(path), f"{path} is from an earlier build and must not stay beside a refusal")
            self.assertFalse(os.path.exists(os.path.join(out, f"{NAME}.qgz")))


if __name__ == "__main__":
    unittest.main()
