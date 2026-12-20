"""The tutorial of a print project: the chapters scaffold.py copies, and tutorial.py, which brings the pictures of the build
stages into it (copied, or with --public rendered again without the layers whose `use` is not `any`) and counts what is
left to fill.

Run: python3 -m unittest tests.test_tutorial -v   (from the skill folder)

The test that renders builds the mini project to stages 3 and 4 with QGIS (a minute or so); it skips itself without QGIS.

For a Ruby reader: unittest is Minitest; `mock.patch.object(module, "NAME", value)` is a stub of a constant for the block;
`mock.patch.dict(os.environ, {...})` sets environment variables for the block and puts the old ones back.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, "scripts")
sys.path[:0] = [SCRIPTS, HERE]
import make_fixture  # noqa: E402
import scaffold  # noqa: E402
import test_scaffold  # noqa: E402
import tutorial  # noqa: E402
from qgis_test import QGIS_TIMEOUT, needs_qgis, run_qgis  # noqa: E402

SHARED = os.path.join(SKILL, "assets", "templates", "tutorial")
CHAPTERS = ("README.md", "01-data.md", "02-styles.md", "03-labels.md", "04-layout.md", "05-export.md", "06-by-hand.md",
            "07-models.md", "08-handover.md")
PRINT = (("sheet-inset", ()), ("town-plan", ("04b-grid-and-index.md",)), ("atlas", ("04b-sheets-and-register.md",)))
NAME = test_scaffold.NAME
PNG = b"\x89PNG\r\n\x1a\n a picture of a stage"           # tutorial.py copies bytes; only a render needs a real image

PRIVATE_CREDIT = "Private survey of the Quellsee"     # the attribution of the private water in the render test
PUBLIC_CREDIT = "Synthetic test data from the carnot repository"

# The texts of the layout of the stage pictures, as built and as the public picture is rendered → one JSON line.
# argv[1] is the .qgz, argv[2] the hidden layers as JSON
LAYOUT_TEXTS = r'''
import json, sys
import qgis_run, tutorial
qgis_run.start()
from qgis.core import QgsLayoutItemLabel, QgsProject

def texts(project):
    layout = tutorial.picture_layout(project)
    return {"labels": sorted(item.text() for item in layout.items() if isinstance(item, QgsLayoutItemLabel)),
            "legend": sorted(item.id() for item in layout.items() if getattr(item, "id", lambda: "")().startswith("legend")),
            "credit": layout.itemById("credit").text()}

built = QgsProject()
assert built.read(sys.argv[1])
print(json.dumps({"built": texts(built), "public": texts(tutorial.public_project(sys.argv[1], json.loads(sys.argv[2])))}))
'''

# How many pixels of a colour lie in a rectangle of each PNG → one JSON line. argv[1] is a JSON list of [path, colour, x0, y0, x1, y1]
COUNT = r'''
import json, sys
from qgis.PyQt.QtGui import QColor, QImage
found = []
for path, colour, x0, y0, x1, y1 in json.loads(sys.argv[1]):
    image = QImage(path)
    assert not image.isNull(), "cannot read " + path
    found.append(sum(QColor(image.pixel(x, y)).name() == colour for x in range(x0, x1) for y in range(y0, y1)))
print(json.dumps(found))
'''

# The colour of the pixel at (x, y) of each PNG, as #rrggbb → one JSON line. argv[1] is a JSON list of [path, x, y]
PIXELS = r'''
import json, sys
from qgis.PyQt.QtGui import QColor, QImage
found = []
for path, x, y in json.loads(sys.argv[1]):
    image = QImage(path)
    assert not image.isNull(), "cannot read " + path
    found.append([QColor(image.pixel(x, y)).name(), image.width(), image.height()])
print(json.dumps(found))
'''


# A project of two GeoJSON layers on a grid of 2 x 1 cells (A the west half, B the east half of the extent): `pub` (no
# kanevas/layer: QGIS's own id) has „Am Markt“ in A1, `priv` (kanevas/layer priv) has „Am Markt“ in B1 and four names of its
# own; their IndexEntries `both` and `alone` (priv alone), two_pages(name) for a layout of two pages, height(text) for the
# box of an index, and data-sources.yaml with priv `use: private`. argv[1] is a folder to write into. PUBLIC_INDEX and
# OLD_PLAN go on from here.
INDEX_PROJECT = r'''
import json, os, sys
import qgis_run, tutorial
qgis_run.start()
from qgis.core import QgsCoordinateReferenceSystem, QgsLayoutItemLabel, QgsPrintLayout, QgsProject, QgsTextFormat, QgsVectorLayer
from qgis.PyQt.QtGui import QColor, QFont
import grid_index, layout_kit
folder = sys.argv[1]
EXTENT = (400000, 5800000, 406000, 5804000)
CRS = {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::25833"}}


def layer(name, points):
    path = os.path.join(folder, f"{name}.geojson")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "crs": CRS, "features": [
            {"type": "Feature", "properties": {"name": text}, "geometry": {"type": "Point", "coordinates": [x, y]}}
            for text, x, y in points]}, f)
    found = QgsVectorLayer(path, name, "ogr")
    assert found.isValid(), name
    return found


project = QgsProject()
project.setCrs(QgsCoordinateReferenceSystem("EPSG:25833"))
pub = layer("pub", [("Am Markt", 401000, 5802000)])
priv = layer("priv", [("Am Markt", 404000, 5802000), ("Geheimweg", 405000, 5802000), ("Hinterhof", 404500, 5803000),
                      ("Verborgene Gasse", 405500, 5801000), ("Zaungasse", 403500, 5801500)])
priv.setCustomProperty("kanevas/layer", "priv")
project.addMapLayers([pub, priv])
grid = grid_index.Grid(EXTENT, 2, 1, 120)
fmt = QgsTextFormat()
fmt.setFont(QFont("DejaVu Sans"))
fmt.setSize(8)
fmt.setColor(QColor("#222222"))


def two_pages(name):
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(name)
    project.layoutManager().addLayout(layout)
    return layout, layout_kit.add_page(layout)


def height(text):
    return layout_kit.item_mm(layout_kit.text_item(layout, text, fmt))[1]


both, _ = grid_index.index_entries([(pub, "name"), (priv, "name")], grid, crs=project.crs())
alone, _ = grid_index.index_entries([(priv, "name")], grid, crs=project.crs())
with open(os.path.join(folder, "data-sources.yaml"), "w", encoding="utf-8") as f:
    f.write("layers:\n  - {id: priv, use: private, attribution: Private survey}\n")
'''

# Three layouts of two pages, the index in a box on page 2: `recorded` of both layers (add_index of the IndexEntries, one
# column, a box that holds the title and one entry, so the 5 names go on 2 more pages), `unrecorded` of both as a plain list
# (no record, as before 0.12), `private` of priv alone. The project is saved and read again by public_project without priv
# → one JSON line: per layout, as built and as public, the index texts by item id, every label text, the page count,
# index_unrecorded and the layers its record names (None without one). argv[1] is a folder to write into.
PUBLIC_INDEX = INDEX_PROJECT + r'''
for name, entries in (("recorded", both), ("unrecorded", list(both)), ("private", alone)):
    layout, top = two_pages(name)
    box = (10, top + 10, 100, height("Index") + grid_index.INDEX_TITLE_GAP_MM + height("Am Markt") + 0.2)
    grid_index.add_index(layout, entries, box, fmt, columns=1, title="Index")
path = os.path.join(folder, "plan.qgz")
assert project.write(path)


def state(project):
    found = {}
    for layout in project.layoutManager().printLayouts():
        items = [item for item in layout.items() if isinstance(item, QgsLayoutItemLabel)]
        record = layout.customProperty(grid_index.INDEX_PROPERTY)
        found[layout.name()] = {"index": {item.id(): item.text() for item in items if item.id().startswith("index")},
                                "labels": sorted(item.text() for item in items),
                                "pages": layout.pageCollection().pageCount(), "unrecorded": tutorial.index_unrecorded(layout),
                                "sources": [layer for layer, _ in json.loads(record)["sources"]] if record else None}
    return found


built = QgsProject()
assert built.read(path)
print(json.dumps({"built": state(built), "public": state(tutorial.public_project(path, ["priv"]))}))
'''

# A town plan as built before its index had a record (a project before 0.12): one layout of two pages, the index of both
# layers on page 2 in the box of PUBLIC_INDEX (so it goes on to 2 more pages), its record removed again. Saved as argv[2]
# in the folder argv[1].
OLD_PLAN = INDEX_PROJECT + r'''
layout, top = two_pages("Plan")
box = (10, top + 10, 100, height("Index") + grid_index.INDEX_TITLE_GAP_MM + height("Am Markt") + 0.2)
grid_index.add_index(layout, both, box, fmt, columns=1, title="Index")
layout.removeCustomProperty(grid_index.INDEX_PROPERTY)
assert tutorial.index_unrecorded(layout) and layout.pageCollection().pageCount() == 4
assert project.write(os.path.join(folder, sys.argv[2]))
'''


def write(path: str, text) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb" if isinstance(text, bytes) else "w", **({} if isinstance(text, bytes) else {"encoding": "utf-8"})) as f:
        f.write(text)


def run(folder: str, **options) -> tuple:
    """tutorial.run on the project <folder>/mini-sheet.qgz → (exit code, the lines it said)."""
    lines = []
    code = tutorial.run(os.path.join(folder, f"{NAME}.qgz"), log=lines.append, **options)
    return code, lines


DATA_SOURCES = """formatVersion: "1.0"
project: {name: Mini, crs: EPSG:25833, extent: [400000, 5800000, 406000, 5804000], scale: "1:25000"}
layers:
  - {id: landcover, file: mini.gpkg, layer: landcover}
  - {id: water, file: mini.gpkg, layer: water, use: private}
  - {id: roads, file: mini.gpkg, layer: roads, use: any}
"""


def small_project(tmp: str, data_sources: str = DATA_SOURCES) -> str:
    """A project folder with two chapters (one picture each), stages/3.png and 4.png and the files a build leaves beside them."""
    folder = os.path.join(tmp, "project")
    write(os.path.join(folder, "data-sources.yaml"), data_sources)
    write(os.path.join(folder, "tutorial", "03-labels.md"),
          f"{tutorial.UNCHECKED_MARK}\n\n# 3\n\n![Stage 3](img/stage-3.png)\n\n<!-- fill: what this picture shows of {NAME} -->\n")
    write(os.path.join(folder, "tutorial", "04-layout.md"), f"{tutorial.UNCHECKED_MARK}\n\n# 4\n\n![Stage 4](img/stage-4.png)\n")
    for name in ("3.png", "4.png"):
        write(os.path.join(folder, "stages", name), PNG + name.encode())
    write(os.path.join(folder, "stages", "4_2.png"), PNG)                     # page 2 of a layout: not a stage picture
    write(os.path.join(folder, "stages", "ground.gpkg"), b"not a picture")
    return folder


class ScaffoldTutorialTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-tutorial-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_scaffold_print_templates_get_tutorial(self):
        for template, own in PRINT:
            with self.subTest(template=template):
                out = os.path.join(self.tmp, template)
                written = test_scaffold.scaffold_into(out, template=template)
                folder = os.path.join(out, "tutorial")
                self.assertEqual(sorted(os.listdir(folder)), sorted(CHAPTERS + own))
                for name in CHAPTERS + own:
                    self.assertIn(os.path.join(folder, name), written)
                    text = test_scaffold.read(os.path.join(folder, name))
                    self.assertNotIn("{{", text, name)                       # every slot filled
                readme = test_scaffold.read(os.path.join(folder, "README.md"))
                self.assertIn(NAME, readme)
                for name in CHAPTERS[1:]:
                    self.assertIn(f"]({name})", readme, f"README.md links {name}")
                for stage, name in enumerate(CHAPTERS[1:6], start=1):        # one chapter per build stage, with its picture
                    chapter = test_scaffold.read(os.path.join(folder, name))
                    self.assertIn(f"](img/stage-{stage}.png)", chapter, name)
                    self.assertIn(f"<!-- fill: what this picture shows of {NAME}", chapter, name)

    def test_web_map_gets_no_tutorial(self):
        out = os.path.join(self.tmp, "web")
        written = test_scaffold.scaffold_into(out, product="Web", template="web-map")
        self.assertFalse(os.path.exists(os.path.join(out, "tutorial")))
        self.assertFalse([path for path in written if os.sep + "tutorial" + os.sep in path])

    def test_template_chapter_overrides_shared(self):
        shared = os.path.join(self.tmp, "shared")
        write(os.path.join(shared, "01-data.md"), "shared data chapter of {{name}}\n")
        write(os.path.join(shared, "04b-grid-and-index.md"), "the shared chapter that the template's own file replaces\n")
        out = os.path.join(self.tmp, "town-plan")
        with mock.patch.object(scaffold, "TUTORIAL", shared):
            test_scaffold.scaffold_into(out, template="town-plan")
        own = test_scaffold.read(os.path.join(SKILL, "templates", "town-plan", "tutorial", "04b-grid-and-index.md"))
        self.assertEqual(test_scaffold.read(os.path.join(out, "tutorial", "04b-grid-and-index.md")),
                         scaffold.fill(own, {"name": NAME, "product": "Sheet"}))
        self.assertEqual(test_scaffold.read(os.path.join(out, "tutorial", "01-data.md")), f"shared data chapter of {NAME}\n")

    def test_every_chapter_starts_unchecked(self):
        sources = [os.path.join(SHARED, name) for name in CHAPTERS]
        for template, own in PRINT:
            sources += [os.path.join(SKILL, "templates", template, "tutorial", name) for name in own]
        for path in sources:
            with self.subTest(chapter=os.path.relpath(path, SKILL)):
                self.assertEqual(test_scaffold.read(path).splitlines()[0], tutorial.UNCHECKED_MARK)
        out = os.path.join(self.tmp, "sheet")
        test_scaffold.scaffold_into(out)
        write(os.path.join(out, "stages", "1.png"), PNG)
        code, lines = run(out)
        self.assertEqual(code, 0, lines)
        self.assertIn(f"unchecked: {len(CHAPTERS)} chapter(s)", lines)


class TutorialRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-tutorial-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.folder = small_project(self.tmp)

    def img(self, *names: str) -> str:
        return os.path.join(self.folder, "tutorial", "img", *names)

    def test_images_copied_from_stages(self):
        code, lines = run(self.folder)
        self.assertEqual(code, 0, lines)
        self.assertEqual(sorted(os.listdir(self.img())), ["stage-3.png", "stage-4.png"])
        for stage in (3, 4):
            with open(self.img(f"stage-{stage}.png"), "rb") as f:
                self.assertEqual(f.read(), PNG + f"{stage}.png".encode())
            self.assertIn(f"stage-{stage}.png: copied from stages/{stage}.png, shows layer water (private): "
                          "not for a public tutorial (make tutorial PUBLIC=1)", lines)
        self.assertIn("03-labels.md: 1 spot(s) to fill", lines)
        self.assertIn("04-layout.md: 0 spot(s) to fill", lines)
        self.assertIn("unchecked: 2 chapter(s)", lines)

    def link_page_2(self) -> None:
        """Let the chapter 04-layout.md link the second page of stage 4 too, as the town plan's chapter 4b does."""
        chapter = os.path.join(self.folder, "tutorial", "04-layout.md")
        write(chapter, test_scaffold.read(chapter) + "\n![Stage 4, page 2](img/stage-4_2.png)\n")

    def test_a_later_page_a_chapter_links_is_copied_too(self):
        self.link_page_2()
        code, lines = run(self.folder, check=True)
        self.assertEqual(code, 1, lines)                                          # 03-labels.md still has its spot
        self.assertEqual(sorted(os.listdir(self.img())), ["stage-3.png", "stage-4.png", "stage-4_2.png"])
        with open(self.img("stage-4_2.png"), "rb") as f:
            self.assertEqual(f.read(), PNG)
        self.assertIn("stage-4_2.png: copied from stages/4_2.png, shows layer water (private): "
                      "not for a public tutorial (make tutorial PUBLIC=1)", lines)
        self.assertNotIn("04-layout.md: missing img/stage-4_2.png", lines)

    def test_a_later_page_a_chapter_links_is_rendered_with_its_stage(self):
        self.link_page_2()
        write(self.img("stage-4_2.png"), PNG + b"an old copy that shows the private layer")

        def rendered(project, stage, hidden, png):                                # a layout of two pages: the second beside the first
            write(png, PNG + b"rendered")
            if stage == 4:
                write(png.replace(".png", "_2.png"), PNG + b"rendered page 2")

        with mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}):
            code, lines = run(self.folder, public=True)
        self.assertIn("stage-4_2.png: not rendered without QGIS (it would show layer water (private))", lines)
        self.assertFalse(os.path.exists(self.img("stage-4_2.png")), "no picture of the private layer stays")
        with mock.patch.object(tutorial, "qgis_here", return_value=True), mock.patch.object(tutorial, "render_stage", rendered):
            code, lines = run(self.folder, public=True)
        self.assertEqual(code, 0, lines)
        self.assertIn("stage-4_2.png: rendered without layer water (private)", lines)
        with open(self.img("stage-4_2.png"), "rb") as f:
            self.assertEqual(f.read(), PNG + b"rendered page 2")
        self.assertEqual(sorted(os.listdir(self.img())), ["stage-3.png", "stage-4.png", "stage-4_2.png"])

    def test_the_later_pages_render_stage_refuses_are_errors(self):
        self.link_page_2()
        write(self.img("stage-4_2.png"), PNG + b"an old copy that shows the private layer")

        def refused(project, stage, hidden, png):                                 # page 1 written, the later pages refused
            write(png, PNG + b"rendered")
            if stage == 4:
                raise tutorial.UnrecordedIndex(tutorial.UNRECORDED)

        with mock.patch.object(tutorial, "qgis_here", return_value=True), mock.patch.object(tutorial, "render_stage", refused):
            code, lines = run(self.folder, public=True)
            self.assertEqual(code, 1, lines)
            self.assertIn("stage-4.png: rendered without layer water (private)", lines)
            self.assertIn("error: stage-4_2.png: not rendered: the index has no record, build stage 4 again", lines)
            self.assertNotIn("stage-4_2.png: rendered without layer water (private)", lines)
            self.assertEqual(sorted(os.listdir(self.img())), ["stage-3.png", "stage-4.png"], "the old copy of page 2 is gone")
            write(os.path.join(self.folder, "tutorial", "04-layout.md"),
                  f"{tutorial.UNCHECKED_MARK}\n\n![Stage 4](img/stage-4.png)\n")
            code, lines = run(self.folder, public=True)                           # no chapter links page 2: nothing refused
        self.assertEqual(code, 0, lines)
        self.assertFalse([line for line in lines if line.startswith("error: ")], lines)
        self.assertIn("stage-4.png: rendered without layer water (private)", lines)

    def test_a_later_page_no_chapter_links_is_removed_from_a_public_tutorial(self):
        self.link_page_2()
        run(self.folder)                                                          # the private tutorial copies page 2
        self.assertTrue(os.path.isfile(self.img("stage-4_2.png")))
        write(os.path.join(self.folder, "tutorial", "04-layout.md"),              # then the chapter's link goes away
              f"{tutorial.UNCHECKED_MARK}\n\n![Stage 4](img/stage-4.png)\n")
        write(self.img("stage-9_3.png"), PNG + b"a later page of a stage the project no longer has")
        write(self.img("notes.png"), PNG + b"not a stage picture")

        def rendered(project, stage, hidden, png):
            write(png, PNG + b"rendered")

        for qgis in (True, False):
            with self.subTest(qgis=qgis):
                write(self.img("stage-4_2.png"), PNG + b"an old copy that shows the private layer")
                with mock.patch.object(tutorial, "qgis_here", return_value=qgis), \
                        mock.patch.object(tutorial, "render_stage", rendered):
                    code, lines = run(self.folder, public=True)
                self.assertEqual(code, 0, lines)
                self.assertIn("stage-4_2.png: removed, no chapter links it", lines)
                self.assertFalse(os.path.exists(self.img("stage-4_2.png")), "no picture of the private layer stays")
                self.assertFalse(os.path.exists(self.img("stage-9_3.png")))
                self.assertTrue(os.path.isfile(self.img("notes.png")), "only the later pages of a stage go")

    def test_images_of_a_project_without_limits_are_copied_without_a_warning(self):
        write(os.path.join(self.folder, "data-sources.yaml"), DATA_SOURCES.replace("use: private", "use: any"))
        for public in (False, True):
            with self.subTest(public=public):
                code, lines = run(self.folder, public=public)
                self.assertEqual(code, 0, lines)
                self.assertIn("stage-3.png: copied from stages/3.png", lines)
                self.assertTrue(os.path.isfile(self.img("stage-3.png")))

    def test_public_tutorial_without_qgis_says_not_rendered(self):
        write(self.img("stage-3.png"), PNG + b"an old copy that shows the private layer")
        with mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}):
            code, lines = run(self.folder, public=True)
        self.assertEqual(code, 0, lines)
        for stage in (3, 4):
            self.assertIn(f"stage-{stage}.png: not rendered without QGIS (it would show layer water (private))", lines)
            self.assertFalse(os.path.exists(self.img(f"stage-{stage}.png")), "no picture of the private layer stays")
        with mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}):
            code, lines = run(self.folder, public=True, check=True)
        self.assertEqual(code, 1, lines)
        self.assertIn("03-labels.md: missing img/stage-3.png", lines)

    def test_a_render_that_fails_names_the_picture_leaves_none_and_exits_1(self):    # review minor 2
        write(self.img("stage-3.png"), PNG + b"an old copy that shows the private layer")
        calls = []

        def broken(project, stage, hidden, png):
            calls.append(stage)
            write(png, b"half a picture")
            if stage == 3:
                raise ValueError("the renderer gave up")
            write(png, PNG + b"rendered")

        with mock.patch.object(tutorial, "qgis_here", return_value=True), mock.patch.object(tutorial, "render_stage", broken):
            code, lines = run(self.folder, public=True)
        self.assertEqual(code, 1, lines)
        self.assertEqual(calls, [3, 4], "one picture failing does not stop the others")
        self.assertIn("error: stage-3.png: not rendered: the renderer gave up", lines)
        self.assertFalse(os.path.exists(self.img("stage-3.png")), "neither the old copy nor half a picture stays")
        self.assertIn("stage-4.png: rendered without layer water (private)", lines)
        with open(self.img("stage-4.png"), "rb") as f:
            self.assertEqual(f.read(), PNG + b"rendered")
        self.assertEqual(os.listdir(self.img()), ["stage-4.png"])

    def test_check_fails_on_open_fill_spot(self):
        code, lines = run(self.folder, check=True)
        self.assertEqual(code, 1, lines)
        self.assertIn("03-labels.md: 1 spot(s) to fill", lines)
        chapter = os.path.join(self.folder, "tutorial", "03-labels.md")
        text = test_scaffold.read(chapter)
        write(chapter, re.sub(r"<!-- fill:.*?-->", "The lake Quellsee in the middle, with its name.", text))
        code, lines = run(self.folder, check=True)
        self.assertEqual(code, 0, lines)
        self.assertIn("03-labels.md: 0 spot(s) to fill", lines)
        os.remove(os.path.join(self.folder, "stages", "4.png"))
        shutil.rmtree(self.img())
        code, lines = run(self.folder, check=True)
        self.assertEqual(code, 1, lines)
        self.assertIn("04-layout.md: missing img/stage-4.png", lines)

    def test_without_check_open_spots_and_missing_pictures_still_exit_0(self):
        shutil.rmtree(os.path.join(self.folder, "stages"))
        code, lines = run(self.folder)
        self.assertEqual(code, 0, lines)
        self.assertIn("no stage pictures in stages/: build the stages first (make stage1 ... make stage5)", lines)
        self.assertIn("04-layout.md: missing img/stage-4.png", lines)

    def test_a_project_without_a_tutorial_is_an_error(self):
        shutil.rmtree(os.path.join(self.folder, "tutorial"))
        code, lines = run(self.folder)
        self.assertEqual(code, 1, lines)
        self.assertEqual(lines[0], f"error: no tutorial/ in {self.folder}: only the print templates have one")

    def test_the_cli_says_the_lines_and_passes_the_exit_code_on(self):
        result = test_scaffold.run_script(os.path.join(SCRIPTS, "tutorial.py"), "--project", f"{NAME}.qgz", "--check", cwd=self.folder,
                                          env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual(result.returncode, 1, test_scaffold.text(result))
        self.assertIn("03-labels.md: 1 spot(s) to fill\n", test_scaffold.text(result))
        self.assertNotIn("Traceback", test_scaffold.text(result))


@unittest.skipUnless(shutil.which("make"), "make not installed")
class MakeTutorialTest(unittest.TestCase):
    def test_make_tutorial_runs_tutorial_py(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-tutorial-") as tmp:
            for template, _ in PRINT:
                out = os.path.join(tmp, template)
                test_scaffold.scaffold_into(out, template=template)
                self.assertRegex(test_scaffold.read(os.path.join(out, "Makefile")), r"(?m)^#   make tutorial ")
                for argv, flags in (([], ""), (["PUBLIC=1"], " --public"), (["CHECK=1"], " --check")):
                    with self.subTest(template=template, argv=argv):
                        dry = subprocess.run(["make", "-n", "tutorial", *argv], capture_output=True, cwd=out)
                        self.assertEqual(dry.returncode, 0, test_scaffold.text(dry))
                        self.assertRegex(test_scaffold.text(dry),
                                         re.escape(f'"{SCRIPTS}"/tutorial.py --project {NAME}.qgz{flags}') + " *\n")


@needs_qgis
class PublicIndexTest(unittest.TestCase):
    """public_project sets the index of a layout again from the layers it keeps (PUBLIC_INDEX): a private layer leaves
    neither a name nor a cell in it, and the pages the full index needed go."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.mkdtemp(prefix="kanevas-tutorial-index-")
        cls.addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
        code, out, err = run_qgis(PUBLIC_INDEX, tmp, timeout=QGIS_TIMEOUT)
        assert code == 0, out + err
        found = json.loads(out.strip().splitlines()[-1])
        cls.built, cls.public = found["built"], found["public"]

    def test_public_index_keeps_only_the_cells_of_public_layers(self):                  # Review Focus 3
        self.assertEqual(self.built["recorded"]["index"]["index: Am Markt cells"], "A1, B1")
        texts = self.public["recorded"]["index"]
        self.assertEqual(texts["index: Am Markt cells"], "A1")
        self.assertNotIn("index: Geheimweg", texts)
        self.assertEqual(texts, {"index title": "Index", "index: Am Markt": "Am Markt", "index: Am Markt cells": "A1"})
        for secret in ("Geheimweg", "Hinterhof", "Verborgene Gasse", "Zaungasse", "B1"):
            self.assertFalse([text for text in self.public["recorded"]["labels"] if secret in text], secret)
        self.assertFalse(self.public["recorded"]["unrecorded"], "the index set again keeps a record")
        self.assertEqual(self.built["recorded"]["sources"][1:], ["priv"])
        self.assertEqual(len(self.public["recorded"]["sources"]), 1, "the record names pub alone")
        self.assertNotIn("priv", self.public["recorded"]["sources"])

    def test_public_index_removes_the_pages_it_no_longer_needs(self):                   # Review Focus 4
        self.assertEqual(self.built["recorded"]["pages"], 4, "the full index: page 2 and 2 more pages")
        self.assertEqual(self.public["recorded"]["pages"], 2)

    def test_without_a_public_source_there_is_no_index(self):
        self.assertIn("index: Geheimweg", self.built["private"]["index"])
        self.assertEqual(self.public["private"]["index"], {}, "no entry and no title")
        self.assertEqual(self.public["private"]["pages"], 2)
        self.assertFalse(self.public["private"]["unrecorded"])

    def test_a_layout_without_a_record_is_left_alone(self):
        self.assertTrue(self.built["unrecorded"]["unrecorded"])
        self.assertFalse(self.built["recorded"]["unrecorded"])
        self.assertEqual(self.public["unrecorded"], self.built["unrecorded"])


@needs_qgis
class UnrecordedIndexTest(unittest.TestCase):
    """A town plan built before its index had a record keeps its whole index in public_project (public_index cannot set it
    again): with a hidden layer the public tutorial renders page 1 but no later page a chapter links (OLD_PLAN)."""

    def test_later_page_without_index_record_is_not_rendered(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-tutorial-old-") as folder:
            code, out, err = run_qgis(OLD_PLAN, folder, f"{NAME}.qgz", timeout=QGIS_TIMEOUT)
            self.assertEqual(code, 0, out + err)
            write(os.path.join(folder, "tutorial", "04b-grid-and-index.md"), f"{tutorial.UNCHECKED_MARK}\n\n# 4b\n\n"
                  "![Stage 4](img/stage-4.png)\n\n![Stage 4: page 2](img/stage-4_2.png)\n")
            for name in ("4.png", "4_2.png"):
                write(os.path.join(folder, "stages", name), PNG)
            img = os.path.join(folder, "tutorial", "img")
            write(os.path.join(img, "stage-4_2.png"), PNG + b"an old copy that shows the private layer")
            result = test_scaffold.run_script(os.path.join(SCRIPTS, "tutorial.py"), "--project", f"{NAME}.qgz", "--public",
                                              cwd=folder)
            lines = test_scaffold.text(result).splitlines()
            self.assertEqual(result.returncode, 1, lines)
            self.assertIn("error: stage-4_2.png: not rendered: the index has no record, build stage 4 again", lines)
            self.assertIn("stage-4.png: rendered without layer priv (private)", lines)
            self.assertEqual(os.listdir(img), ["stage-4.png"], "page 1 rendered, page 2 not, its old copy gone")


@needs_qgis
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class PublicRenderTest(unittest.TestCase):
    """Review Focus 4: the water of the mini project is `use: private`; the public tutorial shows paper where the lake is."""
    LAKE = (401950, 5801500)          # inside the lake Quellsee (box 401500-402000 x 5801200-5801550), clear of its label and the roads

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-tutorial-render-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)

        def private_water(out):
            path = os.path.join(out, "data-sources.yaml")
            text = test_scaffold.read(path)
            text = text.replace("  - id: water\n", "  - id: water\n    use: private\n", 1)
            head, water, rest = text.partition("  - id: water\n")
            rest = rest.replace("attribution: Synthetic test data from the carnot repository", f"attribution: {PRIVATE_CREDIT}", 1)
            write(path, head + water + rest)

        cls.out = test_scaffold.prepare_mini(cls.tmp, edit=private_water)
        for stage in (1, 3, 4):
            done = test_scaffold.build(cls.out, stage)
            assert done.returncode == 0, test_scaffold.text(done)
        result = test_scaffold.run_script(os.path.join(SCRIPTS, "tutorial.py"), "--project", f"{NAME}.qgz", "--public", cwd=cls.out)
        cls.code, cls.lines = result.returncode, test_scaffold.text(result).splitlines()

    def pixel_pairs(self, stage: int, x: int, y: int) -> list:
        """[[colour, width, height]] of the build's picture and of the tutorial's picture of `stage` at (x, y)."""
        paths = [os.path.join(self.out, "stages", f"{stage}.png"), os.path.join(self.out, "tutorial", "img", f"stage-{stage}.png")]
        code, out, err = run_qgis(PIXELS, json.dumps([[path, x, y] for path in paths]), timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        return json.loads(out.strip().splitlines()[-1])

    def test_public_tutorial_renders_images_without_private_layers(self):
        self.assertEqual(self.code, 0, self.lines)
        for stage in (1, 3, 4):
            self.assertIn(f"stage-{stage}.png: rendered without layer water (private)", self.lines)
        # stages 1 and 3 are the map: 240 x 160 mm at 100 dpi over the extent 400000-406000 x 5800000-5804000
        for stage in (1, 3):
            with self.subTest(stage=stage):
                (build, width, height), (public, *size) = self.pixel_pairs(stage, round((self.LAKE[0] - 400000) / 6000 * 945),
                                                                            round((5804000 - self.LAKE[1]) / 4000 * 630))
                self.assertEqual(size, [width, height], "the same size as the build's picture")
                self.assertNotEqual(build, "#ffffff", "the build's picture shows the lake")
                self.assertEqual(public, "#ffffff", "the public picture shows the paper where the lake is")
        # stage 4 is the sheet: the main map sits at 10 mm from the top left of the page, at 1:25000 (40 m per mm)
        mm = (10 + (self.LAKE[0] - 400000) / 25, 10 + (5804000 - self.LAKE[1]) / 25)
        (build, *_), (public, *_) = self.pixel_pairs(4, round(mm[0] / 25.4 * 100), round(mm[1] / 25.4 * 100))
        self.assertNotEqual(build, "#ffffff")
        self.assertEqual(public, "#ffffff")

    def test_the_public_layout_has_no_legend_entry_and_no_credit_of_the_hidden_layer(self):     # Ruling R22
        code, out, err = run_qgis(LAYOUT_TEXTS, os.path.join(self.out, f"{NAME}.qgz"), json.dumps(["water"]), timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        found = json.loads(out.strip().splitlines()[-1])
        built, public = found["built"], found["public"]
        self.assertIn("Lake and pond", built["labels"])
        self.assertIn("legend: water", built["legend"])
        self.assertEqual(built["credit"], f"{PUBLIC_CREDIT}; {PRIVATE_CREDIT}")
        self.assertNotIn("Lake and pond", public["labels"])
        self.assertEqual(public["legend"], [name for name in built["legend"] if not name.endswith(": water")])
        self.assertIn("Wood and copse", public["labels"])
        self.assertEqual(public["credit"], PUBLIC_CREDIT)
        # in the picture: the first legend row (the water's patch in the build) now shows the next class, not the water
        lake_px = (round((10 + (self.LAKE[0] - 400000) / 25) / 25.4 * 100), round((10 + (5804000 - self.LAKE[1]) / 25) / 25.4 * 100))
        (water, *_), _ = self.pixel_pairs(4, *lake_px)
        patch_px = (round(14 / 25.4 * 100), round(177 / 25.4 * 100))      # the first patch of the legend: 4 mm in, 2 mm below the band's top
        (build, *_), (public, *_) = self.pixel_pairs(4, *patch_px)
        self.assertEqual(build, water, "the build's legend starts with the water")
        self.assertNotEqual(public, water)

    def test_the_inset_of_the_public_picture_has_no_water(self):                                # review minor 6
        lake_px = (round((10 + (self.LAKE[0] - 400000) / 25) / 25.4 * 100), round((10 + (5804000 - self.LAKE[1]) / 25) / 25.4 * 100))
        (water, *_), _ = self.pixel_pairs(4, *lake_px)
        # the inset of the sheet: 32 x 32 mm at 255 mm from the left and 10 mm from the top (right of the 240 mm map)
        box = [round(255 / 25.4 * 100) + 2, round(10 / 25.4 * 100) + 2, round(287 / 25.4 * 100) - 2, round(42 / 25.4 * 100) - 2]
        paths = [os.path.join(self.out, "stages", "4.png"), os.path.join(self.out, "tutorial", "img", "stage-4.png")]
        code, out, err = run_qgis(COUNT, json.dumps([[path, water, *box] for path in paths]), timeout=QGIS_TIMEOUT)
        self.assertEqual(code, 0, err)
        build, public = json.loads(out.strip().splitlines()[-1])
        self.assertGreater(build, 0, "the build's inset shows the lakes")
        self.assertEqual(public, 0, "the public inset shows none")

    def test_the_other_layers_are_still_drawn(self):
        # a pixel in the wood at the top left (landcover, use any): in the style of the tokens in stage 3, the same colour in both
        # pictures; in stage 1, before the styles, in a colour QGIS picks (another one each time), but drawn
        x, y = round(800 / 6000 * 945), round((4000 - 2900) / 4000 * 630)
        (build, *_), (public, *_) = self.pixel_pairs(3, x, y)
        self.assertNotEqual(build, "#ffffff")
        self.assertEqual(public, build)
        (build, *_), (public, *_) = self.pixel_pairs(1, x, y)
        self.assertNotEqual(public, "#ffffff")


if __name__ == "__main__":
    unittest.main()
