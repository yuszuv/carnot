"""greyscale_report.py: which content classes touch in the data, and whether their print greys tell them apart.

Run: python3 -m unittest tests.test_greyscale_report -v   (from the skill folder)

Each test writes a small GeoPackage of invented polygons (around the corner (400000, 5800000) of the mini project) and a
data-sources.yaml for it into /tmp, takes the mini project's tokens with one extra area class "marsh" and runs the command, or the
function, on them. The data (positions in metres east and north of the corner; the frame is 6000 x 4000 m):

    water    (1000, 1000) 500 x 500
    wood     (1500.3, 1000)  0.3 m east of the water: touches it, and its luma is 0.057 from the water's: told apart
    marsh    (499.7, 1000)   0.3 m west of the water: touches it, and has the water's own colour: the greys are the same
    heath    (1000, 1500.8)  0.8 m north of the water: not near enough to touch (the limit is 0.5 m)

They need osgeo (GDAL's Python, which QGIS's Python brings) and PyYAML, not QGIS.

For a Ruby reader: unittest is Minitest; `self.assertIn(a, b)` is `assert_includes b, a`; `frozenset({a, b})` is a Set of two that
compares equal in either order; `yaml.safe_dump(hash)` is `hash.to_yaml`.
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
from qgis_test import SCRIPTS  # noqa: E402
import make_fixture  # noqa: E402
import tokens_io  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")
SCRIPT = os.path.join(SCRIPTS, "greyscale_report.py")
FRAME = "400000,5800000,406000,5804000"

if make_fixture.OSGEO:
    import greyscale_report  # noqa: E402
    import yaml  # noqa: E402
    from osgeo import ogr, osr  # noqa: E402

BOXES = {"water": (1000, 1000), "wood": (1500.3, 1000), "marsh": (499.7, 1000), "heath": (1000, 1500.8)}


def read(path: str, mode: str = "rb"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def marsh_symbol(*layers: dict, **more) -> dict:
    """The symbol group of the class marsh: filled like the water unless `layers` say otherwise."""
    fill = {"kind": "fill", "color": "{role.map.water}"}
    return {"$description": "Marsh", "$extensions": {tokens_io.EXT: {"symbol": {
        "form": "area", "group": "Land", "order": 9, "layers": [fill, *layers], **more}}}}


def write_data(path: str, boxes: dict, marsh: str = "marsh") -> None:
    """A GeoPackage with the layers `water` (name) and `landcover` (kind): the boxes of BOXES named in `boxes`, 500 x 500 m."""
    driver = ogr.GetDriverByName("GPKG")
    source = driver.CreateDataSource(path)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(25833)
    for name, kind_field in (("water", "name"), ("landcover", "kind")):
        table = source.CreateLayer(name, srs, ogr.wkbPolygon)
        table.CreateField(ogr.FieldDefn(kind_field, ogr.OFTString))
        for kind, (x, y) in boxes.items():
            if (name == "water") != (kind == "water"):
                continue
            x, y = make_fixture.X0 + x, make_fixture.Y0 + y
            feature = ogr.Feature(table.GetLayerDefn())
            feature.SetField(kind_field, marsh if kind == "marsh" else kind)
            feature.SetGeometry(ogr.CreateGeometryFromWkt(f"POLYGON(({x} {y},{x + 500} {y},{x + 500} {y + 500},{x} {y + 500},{x} {y}))"))
            table.CreateFeature(feature)
    source = None                                        # closes and writes the file


def write_project(folder: str, marsh: dict, boxes: dict = BOXES, name: str = "marsh") -> tuple:
    """(data-sources.yaml, tokens.json) in `folder`: the mini project cut down to a water and a landcover layer, with a class `name`
    (marsh) whose symbol is `marsh`."""
    data = json.loads(read(os.path.join(MINI, "tokens.json"), "r"))
    data["symbol"][name] = marsh
    content = data["$extensions"][tokens_io.EXT]["content"]
    content[name] = {"label": "Marsh", "legend": "Marsh", "symbol": "{symbol.%s}" % name}
    tokens = os.path.join(folder, "tokens.json")
    with open(tokens, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    write_data(os.path.join(folder, "data.gpkg"), boxes, name)
    layer = {"file": "data.gpkg", "crs": "EPSG:25833", "geometry": "polygon", "licence": "CC0-1.0", "attribution": "synthetic"}
    sources = {"formatVersion": "1.0",
               "project": {"name": "Mini", "crs": "EPSG:25833", "extent": [400000, 5800000, 406000, 5804000], "scale": "1:25000"},
               "layers": [{"id": "water", "layer": "water", "fields": {"name": "String"}, "content": "water", **layer},
                          {"id": "landcover", "layer": "landcover", "fields": {"kind": "String"},
                           "classes": {"field": "kind", "map": {"wood": "wood", name: name}, "else": "heath"}, **layer}]}
    path = os.path.join(folder, "data-sources.yaml")
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(sources, f)
    return path, tokens


def run(sources: str, tokens: str, out: str, *more: str):
    return subprocess.run([sys.executable, SCRIPT, "--data-sources", sources, "--tokens", tokens, "--out", out, *more],
                          capture_output=True, timeout=120)


@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class GreyscaleReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-greyscale-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.out = os.path.join(self.tmp, "greyscale-report.md")

    def project(self, marsh: dict, boxes: dict = BOXES) -> tuple:
        return write_project(self.tmp, marsh, boxes)

    def test_touching_pair_found_in_data(self):
        sources, tokens = self.project(marsh_symbol())
        T = tokens_io.load(tokens)
        found, skipped = greyscale_report.touching_pairs(greyscale_report.datasources.load(sources), self.tmp, T,
                                                         greyscale_report.frame_of({}, FRAME))
        self.assertEqual(set(found), {frozenset({"water", "wood"}), frozenset({"water", "marsh"})})
        self.assertEqual(skipped, [])
        x, y = found[frozenset({"water", "wood"})]
        self.assertTrue(400000 <= x <= 406000 and 5800000 <= y <= 5804000, (x, y))

    def test_undeclared_similar_pair_suggests_touches(self):
        sources, tokens = self.project(marsh_symbol())
        before = [read(sources), read(tokens)]
        done = run(sources, tokens, self.out)
        shown = done.stdout.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, shown + done.stderr.decode("utf-8", "replace"))
        report = read(self.out, "r")
        self.assertIn('- symbol.water: add "touches": ["marsh"]', report)
        self.assertIn("| water | marsh | 0.70 | 0.70 | 0.00 | no | no | merge |", report)
        self.assertIn("| water | wood | 0.70 | 0.64 | 0.06 | no | no | ok |", report)
        self.assertNotIn("heath", report.split("## Touching classes")[1].split("## Suggestions")[0])
        self.assertIn('greyscale: water and marsh merge (luma gap 0.00); suggestion for imhof: add "touches": ["marsh"] to symbol.water', shown)
        self.assertEqual(before, [read(sources), read(tokens)], "the report changed an input")
        self.assertEqual(run(sources, tokens, self.out, "--check").returncode, 1)

    def test_a_gap_under_the_step_merges_and_a_tint_is_mixed_with_the_ground(self):
        pale = {"$description": "Marsh", "$extensions": {tokens_io.EXT: {"symbol": {
            "form": "area", "group": "Land", "order": 9, "layers": [{"kind": "fill", "color": "{role.map.water}", "opacity": 0.9}]}}}}
        sources, tokens = self.project(pale)
        done = run(sources, tokens, self.out, "--check")
        self.assertEqual(done.returncode, 1)
        self.assertIn("| water | marsh | 0.70 | 0.72 | 0.03 | no | no | merge |", read(self.out, "r"))

    def test_a_style_that_opted_out_gets_a_report_that_says_so_and_exit_0_even_with_check(self):
        sources, tokens = self.project(marsh_symbol())
        data = json.loads(read(tokens, "r"))
        data["$extensions"][tokens_io.EXT]["print"] = {**data["$extensions"][tokens_io.EXT].get("print", {}), "greyscale": False}
        with open(tokens, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        done = run(sources, tokens, self.out, "--check")
        shown = done.stdout.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, shown + done.stderr.decode("utf-8", "replace"))
        report = read(self.out, "r")
        self.assertIn("The greyscale check is off: print.greyscale is false in the tokens", report)
        for word in ("merge", "touches", "| water |"):
            self.assertNotIn(word, report.replace("print.greyscale", ""))
        self.assertIn(f"greyscale: check off: print.greyscale is false in {tokens}", shown)
        self.assertNotIn("suggestion", shown)

    def test_form_feature_lets_pair_off(self):
        hatch = {"kind": "hatch", "color": "{role.text.primary}", "angle": 45, "spacing": 1.5, "width": 0.15}
        sources, tokens = self.project(marsh_symbol(hatch))
        done = run(sources, tokens, self.out, "--check")
        self.assertEqual(done.returncode, 0, done.stdout.decode("utf-8", "replace"))
        report = read(self.out, "r")
        self.assertIn("| water | marsh | 0.70 | 0.70 | 0.00 | yes | no | ok |", report)
        self.assertIn("## Suggestions for imhof\n\nnone", report)

    def test_pair_named_in_touches_is_no_suggestion_but_still_fails_the_check(self):
        sources, tokens = self.project(marsh_symbol(touches=["water"]))
        done = run(sources, tokens, self.out, "--check")
        self.assertEqual(done.returncode, 1)
        report = read(self.out, "r")
        self.assertIn("| water | marsh | 0.70 | 0.70 | 0.00 | no | yes | merge |", report)
        self.assertIn("## Suggestions for imhof\n\nnone", report)
        self.assertIn("- symbol.water and symbol.marsh", report)
        self.assertIn("greyscale: water and marsh merge (luma gap 0.00); named in touches", done.stdout.decode("utf-8", "replace"))

    def test_a_pair_outside_the_frame_is_not_counted(self):
        sources, tokens = self.project(marsh_symbol())
        done = run(sources, tokens, self.out, "--extent", "405000,5803000,406000,5804000", "--check")
        self.assertEqual(done.returncode, 0)
        self.assertIn("no two classes touch in the data", read(self.out, "r"))

    def test_layer_in_another_crs_is_named_not_checked(self):
        sources, tokens = self.project(marsh_symbol())
        ds = yaml.safe_load(read(sources, "r"))
        ds["layers"][0]["crs"] = "EPSG:4326"
        with open(sources, "w", encoding="utf-8") as f:
            yaml.safe_dump(ds, f)
        done = run(sources, tokens, self.out)
        self.assertEqual(done.returncode, 0)
        self.assertIn("not checked: layer water is in EPSG:4326, the project in EPSG:25833", read(self.out, "r"))

    def test_bad_input_is_an_error_line_not_a_traceback(self):
        sources, tokens = self.project(marsh_symbol())
        for argv, wanted in (((sources, tokens, self.out, "--extent", "1,2,3"), "the frame needs four numbers"),
                             ((os.path.join(self.tmp, "nope.yaml"), tokens, self.out), "cannot read")):
            done = run(*argv[:3], *argv[3:])
            self.assertEqual(done.returncode, 1)
            self.assertIn("error: ", done.stdout.decode("utf-8", "replace"))
            self.assertIn(wanted, done.stdout.decode("utf-8", "replace"))
            self.assertNotIn("Traceback", done.stderr.decode("utf-8", "replace"))

    def test_a_report_that_cannot_be_written_is_an_error_line_not_a_traceback(self):
        os.mkdir(self.out)                                              # a folder where the report should go
        for opted_out in (False, True):                                 # the report of a style that opted out is written elsewhere
            with self.subTest(opted_out=opted_out):
                sources, tokens = self.project(marsh_symbol())
                if opted_out:
                    data = json.loads(read(tokens, "r"))
                    data["$extensions"][tokens_io.EXT]["print"] = {"greyscale": False}
                    with open(tokens, "w", encoding="utf-8") as f:
                        json.dump(data, f, ensure_ascii=False)
                done = run(sources, tokens, self.out)
                self.assertEqual(done.returncode, 1, done.stdout)
                self.assertTrue(done.stdout.decode("utf-8").startswith(f"error: cannot write {self.out}: "), done.stdout)       # the OS words the rest
                self.assertNotIn("Traceback", done.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
