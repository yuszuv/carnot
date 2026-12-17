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
            write(path, text.replace("  - id: water\n", "  - id: water\n    use: private\n", 1))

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
