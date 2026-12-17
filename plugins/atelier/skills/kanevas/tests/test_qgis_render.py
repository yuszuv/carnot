"""qgis_run.py: render a map and a layout synchronously, export a vector PDF, refuse bad layers and pages, read page sizes.

Run: python3 -m unittest tests.test_qgis_render -v   (from the skill folder)

The tests with @needs_qgis build a small project (a memory layer with three polygons, an A6 layout) in a QGIS subprocess
(see qgis_test.py); the project builder is the SETUP source text that each snippet starts with. The tests of
pdf_page_sizes on hand-written PDFs need no QGIS.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `assertRaisesRegex` is
`assert_raises` plus a message match; `with self.assertRaises(...)` is the block form of it.
"""
import os
import re
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS_TIMEOUT, needs_qgis, run_qgis  # noqa: E402
import qgis_run  # noqa: E402

# Source text run first in every QGIS snippet. make_project(...) → a QgsProject with the layer "polys" (three
# polygons) and the layout "A6" (105 × 148 mm, one map item showing the layer); the flags add what a test needs.
SETUP = '''
import os, sys, tempfile
import qgis_run
qgis_run.start()
from qgis.core import (Qgis, QgsFeature, QgsGeometry, QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemMap,
                       QgsLayoutItemPage, QgsLayoutPoint, QgsLayoutSize, QgsMapThemeCollection, QgsPrintLayout,
                       QgsProject, QgsRectangle, QgsVectorLayer, QgsFillSymbol, QgsSingleSymbolRenderer)
from qgis.PyQt.QtGui import QImage

import make_fixture

A6 = QgsLayoutSize(105, 148, Qgis.LayoutUnit.Millimeters)
EXTENT = QgsRectangle(0, 0, 300, 200)


def memory_layer(name, wkts=()):
    layer = QgsVectorLayer("Polygon?crs=EPSG:25833", name, "memory")
    features = []
    for wkt in wkts:
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    layer.updateExtents()
    layer.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "255,0,0", "outline_style": "no"})))
    return layer


def make_project(extra_layers=(), pages=1, excluded=(), label=None):
    project = QgsProject()
    polys = memory_layer("polys", ["POLYGON((10 10,90 10,90 90,10 90,10 10))",
                                   "POLYGON((110 10,190 10,190 90,110 90,110 10))",
                                   "POLYGON((210 10,290 10,290 90,210 90,210 10))"])
    project.addMapLayer(polys)
    for layer in extra_layers:
        project.addMapLayer(layer)
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName("A6")
    layout.pageCollection().page(0).setPageSize(A6)
    for _ in range(pages - 1):
        page = QgsLayoutItemPage(layout)
        page.setPageSize(A6)
        layout.pageCollection().addPage(page)
    for number in excluded:
        layout.pageCollection().page(number - 1).setExcludeFromExports(True)
    item = QgsLayoutItemMap(layout)
    item.attemptResize(QgsLayoutSize(95, 138, Qgis.LayoutUnit.Millimeters))
    item.attemptMove(QgsLayoutPoint(5, 5, Qgis.LayoutUnit.Millimeters))
    item.setLayers([polys])
    item.setExtent(QgsRectangle(0, 0, 300, 435))
    layout.addLayoutItem(item)
    if label:
        text = QgsLayoutItemLabel(layout)
        text.setText(label)
        text.attemptResize(QgsLayoutSize(60, 10, Qgis.LayoutUnit.Millimeters))
        text.attemptMove(QgsLayoutPoint(10, 10, Qgis.LayoutUnit.Millimeters))
        layout.addLayoutItem(text)
    project.layoutManager().addLayout(layout)
    return project


def empty_roads():
    layer = memory_layer("roads")
    layer.setId("empty-roads")
    return layer


def pixel(path, x, y):
    return QImage(path).pixelColor(x, y).name()
'''


def hand_written_pdf(objects: dict, root: int) -> bytes:
    """A tiny PDF made of {object number: body bytes}; offsets are not written (the reader does not use them)."""
    out = b"%PDF-1.4\n"
    for number, body in objects.items():
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    return out + b"trailer\n<< /Root %d 0 R >>\n%%%%EOF\n" % root


class PdfPageSizesTest(unittest.TestCase):
    def write(self, folder, data):
        path = os.path.join(folder, "t.pdf")
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_pages_in_the_order_of_the_page_tree_not_of_the_object_numbers(self):
        data = hand_written_pdf({
            1: b"<< /Type /Catalog /Pages 2 0 R >>",
            2: b"<< /Type /Pages /Kids [5 0 R 4 0 R] /Count 2 >>",
            4: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 200] >>",
            5: b"<< /Type /Page /Parent 2 0 R /MediaBox [ 0 0 595.28 841.89 ] >>"}, 1)
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(qgis_run.pdf_page_sizes(self.write(folder, data)), [(595.28, 841.89), (100.0, 200.0)])

    def test_media_box_inherited_from_the_pages_node(self):
        data = hand_written_pdf({
            1: b"<< /Type /Catalog /Pages 2 0 R >>",
            2: b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 /MediaBox [0 0 300 400] >>",
            3: b"<< /Type /Page /Parent 2 0 R >>",
            4: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 50 60] >>"}, 1)
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(qgis_run.pdf_page_sizes(self.write(folder, data)), [(300.0, 400.0), (50.0, 60.0)])

    def test_origin_not_at_zero_gives_width_and_height(self):
        data = hand_written_pdf({
            1: b"<< /Type /Catalog /Pages 2 0 R >>",
            2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            3: b"<< /Type /Page /Parent 2 0 R /MediaBox [10 20 110 220] >>"}, 1)
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(qgis_run.pdf_page_sizes(self.write(folder, data)), [(100.0, 200.0)])

    def test_pages_in_a_compressed_object_stream(self):
        inside = [(2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"),
                  (3, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 210 297] >>")]
        header, body = b"", b""
        for number, text in inside:
            header += b"%d %d " % (number, len(body))
            body += text + b"\n"
        packed = zlib.compress(header + body)
        stream = (b"<< /Type /ObjStm /N 2 /First %d /Filter /FlateDecode /Length %d >>\nstream\n" % (len(header), len(packed))
                  + packed + b"\nendstream")
        data = hand_written_pdf({1: b"<< /Type /Catalog /Pages 2 0 R >>", 4: stream}, 1)
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(qgis_run.pdf_page_sizes(self.write(folder, data)), [(210.0, 297.0)])

    def test_binary_stream_with_a_fake_page_marker_is_not_a_page(self):
        stream = b"<< /Length 30 >>\nstream\n/Type /Page /MediaBox [0 0 1 1]\nendstream"
        data = hand_written_pdf({
            1: b"<< /Type /Catalog /Pages 2 0 R >>",
            2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            3: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 10 20] >>",
            4: stream}, 1)
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(qgis_run.pdf_page_sizes(self.write(folder, data)), [(10.0, 20.0)])

    def test_not_a_pdf_is_a_value_error(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "not a PDF"):
                qgis_run.pdf_page_sizes(self.write(folder, b"hello"))

    def test_page_without_a_media_box_is_a_value_error(self):
        data = hand_written_pdf({
            1: b"<< /Type /Catalog /Pages 2 0 R >>",
            2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            3: b"<< /Type /Page /Parent 2 0 R >>"}, 1)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "no /MediaBox"):
                qgis_run.pdf_page_sizes(self.write(folder, data))


class FontFamiliesTest(unittest.TestCase):
    def test_only_the_first_non_generic_family_of_a_stack(self):
        class Tokens:
            @staticmethod
            def design(group):
                value = lambda family: {"$value": {"fontFamily": family}}  # noqa: E731
                return {"a": value(["Nofont A", "Nofont B", "serif"]), "b": value(["sans-serif", "Nofont C"]),
                        "c": value("Nofont D"), "d": value(["Nofont A", "Nofont E"]), "e": value(["serif"])}
        self.assertEqual(qgis_run.font_families(Tokens), ["Nofont A", "Nofont C", "Nofont D"])


@needs_qgis
class StartOrderTest(unittest.TestCase):
    def test_env_starts_qgis_before_importing_qgis_core_or_gdal(self):
        for tokens in (False, True):
            with self.subTest(tokens=tokens), tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "tokens.json")
                with open(path, "w", encoding="utf-8") as f:
                    f.write('{"formatVersion": "1.0", "typography": {}}')
                code, out, err = run_qgis(
                    "import importlib.abc, os, sys\n"
                    "seen = []\n"
                    "class Watch(importlib.abc.MetaPathFinder):\n"
                    "    def find_spec(self, name, path, target=None):\n"
                    "        if name in ('qgis.core', 'osgeo'):\n"
                    "            seen.append((name, os.environ.get('QGIS_CUSTOM_CONFIG_PATH'), os.environ.get('QT_QPA_PLATFORM')))\n"
                    "        return None\n"
                    "sys.meta_path.insert(0, Watch())\n"
                    "import qgis_run\n"
                    f"qgis_run.command_env({path if tokens else None!r}, True)\n"
                    "print('SEEN', seen)\n")
                self.assertEqual(code, 0, err)
                seen = eval(out.split("SEEN ", 1)[1])
                self.assertTrue(seen, out)
                for name, profile, platform in seen:
                    self.assertTrue(profile and platform, f"{name} imported before start() set the environment")


@needs_qgis
class RenderMapTest(unittest.TestCase):
    def test_render_map_is_synchronous_and_writes_png(self):
        code, out, err = run_qgis(SETUP + '''
project = make_project()
png = os.path.join(make_fixture.scratch_dir(), "map.png")
qgis_run.render_map(project, QgsRectangle(0, 0, 300, 435), 105, 148, 150, png)
image = QImage(png)
print(image.width(), image.height(), image.dotsPerMeterX(), pixel(png, 100, 780), pixel(png, 5, 5))
''', timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        width, height, dots, inside, corner = out.split()
        self.assertAlmostEqual(int(width), 105 * 150 / 25.4, delta=1)
        self.assertAlmostEqual(int(height), 148 * 150 / 25.4, delta=1)
        self.assertAlmostEqual(int(dots), 150 / 0.0254, delta=1)
        self.assertEqual(inside, "#ff0000", "the polygon is drawn")      # the pixel is inside the first polygon (y counts from the top: 780 of 874 px is about y = 45)
        self.assertEqual(corner, "#ffffff", "the corner is background")

    def test_theme_picks_the_layers(self):
        code, out, err = run_qgis(SETUP + '''
project = make_project()
polys = project.mapLayersByName("polys")[0]
record = QgsMapThemeCollection.MapThemeRecord()
project.mapThemeCollection().insert("nothing", record)
shown = QgsMapThemeCollection.MapThemeRecord()
shown.setLayerRecords([QgsMapThemeCollection.MapThemeLayerRecord(polys)])
project.mapThemeCollection().insert("shown", shown)
folder = make_fixture.scratch_dir()
for theme in ("nothing", "shown", None):
    png = os.path.join(folder, f"{theme}.png")
    qgis_run.render_map(project, QgsRectangle(0, 0, 300, 435), 105, 148, 100, png, theme=theme)
    print(theme, pixel(png, 60, 516))
try:
    qgis_run.render_map(project, EXTENT, 10, 10, 100, os.path.join(folder, "x.png"), theme="unknown")
except RuntimeError as error:
    print("ERROR", error)
''', timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines(), ["nothing #ffffff", "shown #ff0000", "None #ff0000", "ERROR no map theme unknown"])

    def test_project_variables_resolve_in_the_symbol(self):
        code, out, err = run_qgis(SETUP + '''
from qgis.core import QgsExpressionContextUtils, QgsProperty, QgsSymbolLayer
project = make_project()
polys = project.mapLayersByName("polys")[0]
polys.renderer().symbol().symbolLayer(0).setDataDefinedProperty(
    QgsSymbolLayer.Property.PropertyFillColor, QgsProperty.fromExpression("var('tok_fill')"))
QgsExpressionContextUtils.setProjectVariable(project, "tok_fill", "0,0,255")
png = os.path.join(make_fixture.scratch_dir(), "map.png")
qgis_run.render_map(project, QgsRectangle(0, 0, 300, 435), 105, 148, 100, png)
print(pixel(png, 60, 516))
''', timeout=QGIS_TIMEOUT)
        self.assertEqual((code, out.strip()), (0, "#0000ff"), err)

    def test_render_layout_writes_png_of_the_page(self):
        code, out, err = run_qgis(SETUP + '''
project = make_project()
png = os.path.join(make_fixture.scratch_dir(), "layout.png")
qgis_run.render_layout(project, "A6", png, 100)
image = QImage(png)
print(image.width(), image.height(), pixel(png, 60, 500))
try:
    qgis_run.render_layout(project, "nope", png, 100)
except RuntimeError as error:
    print("ERROR", error)
''', timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        size, error = out.splitlines()
        width, height, inside = size.split()
        self.assertAlmostEqual(int(width), 105 * 100 / 25.4, delta=1)
        self.assertAlmostEqual(int(height), 148 * 100 / 25.4, delta=1)
        self.assertEqual(inside, "#ff0000")
        self.assertEqual(error, "ERROR no layout nope")
        self.assertNotIn("ERROR 6", err)          # rendered, not exported: GDAL never tries to georeference the PNG (final review)

    def test_render_layout_lays_a_page_without_fill_on_a_background(self):
        # unprinted paper is a page without fill: transparent in an image, unless a background colour is given
        code, out, err = run_qgis(SETUP + '''
from qgis.core import QgsFillSymbol
project = make_project()
layout = project.layoutManager().layoutByName("A6")
layout.pageCollection().setPageStyleSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_style": "no"}))
folder = make_fixture.scratch_dir()
for name, background in (("bare", None), ("white", "#ffffff")):
    png = os.path.join(folder, name + ".png")
    qgis_run.render_layout(project, "A6", png, 100, background=background)
    image = QImage(png)
    print(name, image.pixelColor(2, 2).alpha(), pixel(png, 2, 2), pixel(png, 60, 500), round(image.dotsPerMeterX() * 0.0254))
''', timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        self.assertNotIn("ERROR", err, "no GDAL complaint about georeferencing a PNG")
        self.assertEqual(out.splitlines(), ["bare 0 #000000 #ff0000 100", "white 255 #ffffff #ff0000 100"])


@needs_qgis
class CheckLayersTest(unittest.TestCase):
    def run_check(self, body: str) -> str:
        code, out, err = run_qgis(SETUP + body, timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        return out.strip()

    def test_a_good_project_is_empty(self):
        self.assertEqual(self.run_check("print(qgis_run.check_layers(make_project()))"), "[]")

    def test_empty_and_invalid_layers_are_named_by_id(self):
        out = self.run_check('''
bad = QgsVectorLayer("/nonexistent/none.gpkg|layername=x", "bad", "ogr")
bad.setId("missing-water")
for message in qgis_run.check_layers(make_project([empty_roads(), bad])):
    print(message)
''')
        self.assertEqual(out.splitlines(), ["layer empty-roads: no features", "layer missing-water: invalid source"])

    def test_may_be_empty_lets_a_layer_through_but_not_an_invalid_one(self):
        out = self.run_check('''
bad = QgsVectorLayer("/nonexistent/none.gpkg|layername=x", "bad", "ogr")
bad.setId("missing-water")
print(qgis_run.check_layers(make_project([empty_roads()]), may_be_empty=["empty-roads"]))
print(qgis_run.check_layers(make_project([bad]), may_be_empty=["missing-water"]))
''')
        self.assertEqual(out.splitlines(), ["[]", "['layer missing-water: invalid source']"])

    def test_the_kanevas_layer_property_is_the_id_when_present(self):
        out = self.run_check('''
layer = memory_layer("roads")
layer.setCustomProperty("kanevas/layer", "roads")
print(qgis_run.check_layers(make_project([layer])))
''')
        self.assertEqual(out, "['layer roads: no features']")

    def test_a_copy_under_the_same_id_is_named_once(self):
        # an inset draws a copy of a layer under the same kanevas/layer id: one problem, one line
        out = self.run_check('''
layer, copy = memory_layer("roads"), memory_layer("roads copy")
for each in (layer, copy):
    each.setCustomProperty("kanevas/layer", "roads")
print(qgis_run.check_layers(make_project([layer, copy])))
''')
        self.assertEqual(out, "['layer roads: no features']")


@needs_qgis
class ExportPdfTest(unittest.TestCase):
    def run_export(self, body: str):
        code, out, err = run_qgis(SETUP + body, timeout=120)
        self.assertEqual(code, 0, err)
        return out.strip().splitlines()

    def test_vector_pdf_with_the_page_size_in_the_media_box(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf = os.path.join(folder, "a6.pdf")
            self.run_export(f"qgis_run.export_pdf(make_project(), 'A6', {pdf!r})")
            self.assertTrue(os.path.exists(pdf))
            self.assertEqual(os.listdir(folder), ["a6.pdf"], "no temporary file is left next to it")
            with open(pdf, "rb") as f:
                data = f.read()
            self.assertTrue(data.startswith(b"%PDF"))
            self.assertNotIn(b"/Subtype /Image", data, "vector, not a picture")
            sizes = qgis_run.pdf_page_sizes(pdf)
        # QGIS 4.4 writes the MediaBox in whole points: A6 is 297 × 420 pt (297.64 × 419.53 exactly)
        self.assertEqual(len(sizes), 1)
        self.assertAlmostEqual(sizes[0][0], 297.64, delta=1)
        self.assertAlmostEqual(sizes[0][1], 419.53, delta=1)

    @unittest.skipUnless(os.name == "posix", "file modes are POSIX")
    def test_the_pdf_has_the_mode_of_a_new_file(self):
        # mkstemp makes the partial file 0600; the PDF is a file like any other the user writes
        import stat
        with tempfile.TemporaryDirectory() as folder:
            pdf = os.path.join(folder, "a6.pdf")
            self.run_export(f"qgis_run.export_pdf(make_project(), 'A6', {pdf!r})")
            umask = os.umask(0o022)
            os.umask(umask)
            self.assertEqual(oct(stat.S_IMODE(os.stat(pdf).st_mode)), oct(0o666 & ~umask))

    def test_the_pdf_metadata_names_no_login(self):
        # QGIS takes the PDF author from the project metadata, which a new QgsProject fills with the login name
        import getpass
        login = getpass.getuser().encode("utf-8")
        with tempfile.TemporaryDirectory() as folder:
            plain, named = os.path.join(folder, "plain.pdf"), os.path.join(folder, "named.pdf")
            out = self.run_export(f"""
project = make_project()
print(project.metadata().author() == {login.decode()!r})
qgis_run.export_pdf(project, 'A6', {plain!r})
qgis_run.export_pdf(project, 'A6', {named!r}, author='Mini')
print(project.metadata().author() == {login.decode()!r})
""")
            self.assertEqual(out, ["True", "True"], "the project keeps its own metadata")
            for path, author in ((plain, b""), (named, b"Mini")):
                with open(path, "rb") as f:
                    data = f.read()
                info = next(head for head in qgis_run.pdf_objects(data).values() if b"/Producer" in head)
                xmp = re.search(rb"<x:xmpmeta.*?</x:xmpmeta>", data, re.S)
                self.assertNotIn(login, info)
                if author:
                    self.assertIn(b"/Author (" + author + b")", info)
                self.assertNotIn(b">" + login + b"<", xmp.group(0) if xmp else b"")

    def test_text_is_outlines(self):
        pdffonts = qgis_run.tool("pdffonts")
        if pdffonts is None:
            self.skipTest("not checked: pdffonts missing")
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            pdf = os.path.join(folder, "label.pdf")
            self.run_export(f"qgis_run.export_pdf(make_project(label='Kieselbach'), 'A6', {pdf!r})")
            listing = subprocess.run([pdffonts, pdf], capture_output=True, text=True, check=True).stdout.strip().splitlines()
        self.assertEqual(len(listing), 2, f"no fonts in the PDF, only pdffonts' two header lines: {listing}")

    def test_export_refused_with_empty_layer(self):                # Review Focus 5
        with tempfile.TemporaryDirectory() as folder:
            pdf = os.path.join(folder, "out.pdf")
            out = self.run_export(f'''
try:
    qgis_run.export_pdf(make_project([empty_roads()]), "A6", {pdf!r})
except RuntimeError as error:
    print("ERROR", error)
''')
            self.assertEqual(out, ["ERROR layer empty-roads: no features"])
            self.assertFalse(os.path.exists(pdf))
            self.assertEqual(os.listdir(folder), [])

    def test_export_refused_with_invalid_layer(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf = os.path.join(folder, "out.pdf")
            out = self.run_export(f'''
bad = QgsVectorLayer("/nonexistent/none.gpkg|layername=x", "bad", "ogr")
bad.setId("missing-water")
try:
    qgis_run.export_pdf(make_project([bad]), "A6", {pdf!r})
except RuntimeError as error:
    print("ERROR", error)
''')
            self.assertEqual(out, ["ERROR layer missing-water: invalid source"])
            self.assertFalse(os.path.exists(pdf))

    def test_export_with_a_layer_allowed_to_be_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf = os.path.join(folder, "out.pdf")
            self.run_export(f"qgis_run.export_pdf(make_project([empty_roads()]), 'A6', {pdf!r}, may_be_empty=['empty-roads'])")
            self.assertTrue(os.path.exists(pdf))

    def test_excluded_page_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf = os.path.join(folder, "out.pdf")
            out = self.run_export(f'''
project = make_project(pages=2, excluded=[2])
exporter = QgsLayoutExporter(project.layoutManager().layoutByName("A6"))
print("QGIS says", exporter.exportToPdf(os.path.join({folder!r}, "raw.pdf"), QgsLayoutExporter.PdfExportSettings()) == QgsLayoutExporter.ExportResult.Success)
os.remove(os.path.join({folder!r}, "raw.pdf"))
try:
    qgis_run.export_pdf(project, "A6", {pdf!r})
except RuntimeError as error:
    print("ERROR", error)
''')
            self.assertEqual(out, ["QGIS says True", "ERROR page 2 is excluded from export"])
            self.assertFalse(os.path.exists(pdf))
            self.assertEqual(os.listdir(folder), [])

    def test_unknown_layout_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf = os.path.join(folder, "out.pdf")
            out = self.run_export(f'''
try:
    qgis_run.export_pdf(make_project(), "nope", {pdf!r})
except RuntimeError as error:
    print("ERROR", error)
''')
            self.assertEqual(out, ["ERROR no layout nope"])
            self.assertFalse(os.path.exists(pdf))


if __name__ == "__main__":
    unittest.main()
