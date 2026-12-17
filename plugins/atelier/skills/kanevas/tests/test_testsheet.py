"""testsheet.py: a check page and a greyscale page appended to the layout, measured in the exported PDF.

Run: python3 -m unittest tests.test_testsheet -v   (from the skill folder)

The tests scaffold the mini project, build it to stage 4 (the layout "Sheet") and run the test sheet on it in a QGIS subprocess
(qgis_test.run_qgis): once with every tool, once with the optional tools hidden. What QGIS drew is then read from the PDF with
mutool, gs, pdftoppm and pdffonts, as testsheet.py does; each of those checks skips itself when its tool is missing. A hatch
fixture (the mini project with a hatched wood) shows that a hatch is drawn with the width of its token on the product page and
on the greyscale page. A layout of two pages (as the town plan has: the map, then the index) gets its check page and greyscale
page as pages 3 and 4. They skip without QGIS or osgeo. Everything is in /tmp and removed at the end.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `json.loads(text)` is `JSON.parse(text)`;
`@unittest.skipUnless(cond, why)` is `skip unless cond`; `self.assertAlmostEqual(a, b, delta=d)` is `assert_in_delta b, a, d`.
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
import testsheet  # noqa: E402

NAME = test_scaffold.NAME
A4_LANDSCAPE_PT = (841.89, 595.28)
HATCH_MM = 0.37                       # a width no other symbol of the mini project has

# Builds the test sheet of the layout "Sheet" of the project argv[1] (a copy: the snippet only reads) → one JSON line.
# argv[2] the tokens, argv[3] the folder to write into. With argv[4] == "no tools" the optional tools are hidden from qgis_run.tool.
BUILD = r'''
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsLayoutItemMap, QgsProject
import testsheet, tokens_io
project_path, tokens, folder = sys.argv[1:4]
if sys.argv[4:] == ["no tools"]:
    qgis_run.tool = lambda name: None
T = tokens_io.load(tokens)
project = QgsProject()
assert project.read(project_path), "cannot read " + project_path
manager = project.layoutManager()
product = manager.layoutByName("Sheet")
clone, placed = testsheet.add_test_pages(project, "Sheet", T, commit="abc1234", today="2026-12-14")
items = {item.id(): item for item in clone.items() if hasattr(item, "id") and item.id()}
pages = clone.pageCollection()
facts = {
    "pages": [[pages.page(n).pageSize().width(), pages.page(n).pageSize().height()] for n in range(pages.pageCount())],
    "bar_mm": items["control bar"].sizeWithUnits().width(),
    "strokes": {i[len("stroke "):]: [item.symbol().width(), item.sizeWithUnits().width()] for i, item in items.items() if i.startswith("stroke size.")},
    "stroke_labels": {i[len("stroke label "):]: item.text() for i, item in items.items() if i.startswith("stroke label ")},
    "fields": sorted(i[len("palette field "):] for i in items if i.startswith("palette field ")),
    "field_labels": {i[len("palette label "):]: item.text() for i, item in items.items() if i.startswith("palette label ")},
    "note": items["test sheet note"].text(),
    "theme_main": items["main map"].followVisibilityPresetName(),
    "theme_grey": items["main map greyscale"].followVisibilityPresetName(),
    "page_main": items["main map"].page(),
    "page_grey": items["main map greyscale"].page(),
    "extent_equal": items["main map"].extent() == items["main map greyscale"].extent(),
    "scale_equal": items["main map"].scale() == items["main map greyscale"].scale(),
    "page_note": items["test sheet note"].page(),
    "page_bar": items["control bar"].page(),
    "placed_fields": placed["fields"],
}
manager.removeLayout(clone)
pdf = os.path.join(folder, "testsheet.pdf")
report = testsheet.build(project, "Sheet", T, pdf, commit="abc1234", today="2026-12-14")
with open(report, encoding="utf-8") as f:
    facts["md"] = f.read()
facts.update(report=str(report), checked=report.checked, failed=report.failed, not_checked=report.not_checked,
             layouts=sorted(layout.name() for layout in manager.layouts()), product_pages=product.pageCollection().pageCount(),
             product_theme=product.itemById("main map").followVisibilityPresetName(), summary=testsheet.summary(report, "testsheet.pdf"))
print(json.dumps(facts))
'''


def page_scale(pdf: str, width_mm: float, height_mm: float) -> float:
    """What QGIS did to the drawing when it wrote the page in whole points: the PDF page over the layout page, the smaller of the two."""
    width, height = qgis_run.pdf_page_sizes(pdf)[0]
    return min(width / (width_mm / 25.4 * 72), height / (height_mm / 25.4 * 72))


def build_to_stage_4(tmp: str, edit=None) -> str:
    out = test_scaffold.prepare_mini(tmp, edit)
    done = test_scaffold.build(out, 4)
    assert done.returncode == 0, test_scaffold.text(done)
    return out


def run_build(out: str, folder: str, *more: str) -> dict:
    os.makedirs(folder, exist_ok=True)
    status, stdout, stderr = run_qgis(BUILD, os.path.join(out, f"{NAME}.qgz"), os.path.join(out, "design", "tokens.json"), folder, *more,
                                      timeout=300)
    assert status == 0, stdout + stderr
    return json.loads(stdout.strip().splitlines()[-1])


@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class TestSheetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-testsheet-")
        cls.out = build_to_stage_4(cls.tmp)
        cls.folder = os.path.join(cls.tmp, "sheet")
        cls.facts = run_build(cls.out, cls.folder)
        cls.pdf = os.path.join(cls.folder, "testsheet.pdf")
        cls.bare = run_build(cls.out, os.path.join(cls.tmp, "bare"), "no tools")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_three_pages_each_of_page_size(self):
        self.assertEqual(self.facts["pages"], [[297, 210]] * 3)
        sizes = qgis_run.pdf_page_sizes(self.pdf)
        self.assertEqual(len(sizes), 3)
        for width, height in sizes:
            self.assertAlmostEqual(width, A4_LANDSCAPE_PT[0], delta=1)       # R10: QGIS writes the MediaBox in whole points
            self.assertAlmostEqual(height, A4_LANDSCAPE_PT[1], delta=1)
        self.assertIn("ok: page sizes: 3 pages of ", self.facts["md"])

    def test_the_page_scale_is_in_the_report(self):                           # R20
        scale = page_scale(self.pdf, 297, 210)
        self.assertLess(scale, 1)                                              # A4 landscape: 210 mm is 595.28 pt, the page 595
        self.assertIn(f"- page scale {scale:.5f} (QGIS rounds the page to whole points)\n", self.facts["md"])
        self.assertIn(f"- page scale {scale:.5f} (QGIS rounds the page to whole points)\n", self.bare["md"])   # also without a tool

    @unittest.skipUnless(qgis_run.tool("gs") and qgis_run.tool("pdftoppm"), "gs or pdftoppm not installed")
    def test_the_reason_for_the_grey_tolerance_is_in_the_report(self):        # R19
        self.assertIn("- grey tolerance 0.04: gs converts with Rec. 601 weights, the token luma is Rec. 709\n", self.facts["md"])

    def test_the_pdf_has_no_login_name(self):
        import getpass
        with open(self.pdf, "rb") as f:
            data = f.read()
        info = next(head for head in qgis_run.pdf_objects(data).values() if b"/Producer" in head)
        self.assertNotIn(getpass.getuser().encode("utf-8"), info)

    def test_control_bar_is_50_mm(self):
        self.assertAlmostEqual(self.facts["bar_mm"], 50, delta=0.01)
        self.assertEqual(self.facts["page_bar"], 1)                          # on the second page

    def test_stroke_samples_per_step(self):
        self.assertEqual(sorted(self.facts["strokes"]), ["size.stroke.heavy", "size.stroke.regular"])
        self.assertEqual(self.facts["strokes"]["size.stroke.regular"][0], 0.5)
        self.assertEqual(self.facts["strokes"]["size.stroke.heavy"][0], 0.9)
        for width, length in self.facts["strokes"].values():
            self.assertAlmostEqual(length, 40, delta=1)                      # the item is its 40 mm and a little for the pen
        self.assertEqual(self.facts["stroke_labels"], {"size.stroke.regular": "size.stroke.regular 0.5 mm",
                                                       "size.stroke.heavy": "size.stroke.heavy 0.9 mm"})

    def test_palette_fields_carry_name_and_luma(self):
        self.assertEqual(self.facts["fields"], sorted(["paper", "water", "wood", "heath", "heath-mark", "road", "road-casing", "ink"]))
        self.assertEqual(self.facts["field_labels"]["water"], "water\n0.70")       # Rec. 709 luma of #8fb8d8
        self.assertEqual(self.facts["field_labels"]["ink"], "ink\n0.17")

    def test_greyscale_page_uses_greyscale_theme(self):
        self.assertEqual(self.facts["theme_grey"], "greyscale")
        self.assertEqual(self.facts["page_grey"], 2)                         # the third page
        self.assertEqual(self.facts["theme_main"], "print")                  # the product page stays in the theme print
        self.assertEqual(self.facts["page_main"], 0)
        self.assertTrue(self.facts["extent_equal"] and self.facts["scale_equal"])

    def test_note_has_product_date_commit(self):
        self.assertEqual(self.facts["page_note"], 1)
        for part in ("Sheet", "2026-12-14", "abc1234"):
            self.assertIn(part, self.facts["note"])
        self.assertIn("- commit: abc1234", self.facts["md"])
        self.assertIn("- date: 2026-12-14", self.facts["md"])

    def test_the_clone_is_gone_and_the_product_is_untouched(self):
        self.assertEqual(self.facts["layouts"], ["Sheet"])
        self.assertEqual(self.facts["product_pages"], 1)
        self.assertEqual(self.facts["product_theme"], "print")
        self.assertTrue(os.path.isfile(os.path.join(self.folder, "testsheet.md")))
        self.assertEqual(self.facts["report"], os.path.join(self.folder, "testsheet.md"))

    @unittest.skipUnless(qgis_run.tool("mutool"), "mutool not installed")
    def test_control_bar_measured_in_pdf(self):
        scale = page_scale(self.pdf, 297, 210)
        expected = 50 / 25.4 * 72 * scale                                      # 141.73 pt, as far as QGIS's whole-point page leaves it
        widths = testsheet.pdf_path_widths(self.pdf, 2)
        self.assertTrue(any(abs(width - expected) <= 0.03 for width in widths), (expected, sorted(widths)[-6:]))
        lines = sorted(round(path.line / (72 / 25.4) / scale, 2) for path in testsheet.trace_paths(self.pdf, 2)
                       if path.line and abs(path.extent - 40 / 25.4 * 72 * scale) <= 0.03)
        self.assertEqual(lines, [0.5, 0.9])                                   # drawn in the PDF, not only set in the layout
        bar = min(widths, key=lambda width: abs(width - expected))
        self.assertAlmostEqual(bar, expected, delta=0.03)                      # the drawing, against nominal x page scale
        self.assertIn(f"ok: control bar: {bar:.2f} pt wide (expected {expected:.2f} pt = 50 mm x page scale {scale:.5f})", self.facts["md"])
        self.assertIn("ok: size.stroke.heavy: drawn 0.900 mm wide (token 0.9 mm)", self.facts["md"])
        self.assertEqual(self.facts["failed"], [])

    @unittest.skipUnless(qgis_run.tool("mutool"), "mutool not installed")
    def test_a_line_that_is_not_drawn_as_its_token_says_fails(self):
        import tokens_io
        T = tokens_io.load(os.path.join(self.out, "design", "tokens.json"))
        placed = {"steps": [("size.stroke.regular", 0.5), ("size.stroke.thin", 0.2)], "skipped": [], "fields": [], "pages": 3,
                  "check_page": 2}
        ok, bad, missing, notes = testsheet.measure(self.pdf, "Sheet", (297, 210), placed, T)
        self.assertEqual(bad, ["FAIL: size.stroke.thin: drawn 0.900 mm wide, token 0.2 mm give or take 0.02 mm"])
        self.assertIn("ok: size.stroke.regular: drawn 0.500 mm wide (token 0.5 mm)", ok)
        with self.assertRaises(RuntimeError) as caught:
            testsheet.measure(self.pdf, "Sheet", (297, 220), placed, T)
        self.assertIn("expected 3 of 841.9 x 623.6 pt", str(caught.exception))

    @unittest.skipUnless(qgis_run.tool("gs") and qgis_run.tool("pdftoppm"), "gs or pdftoppm not installed")
    def test_printer_grey_matches_token_luma(self):
        with tempfile.TemporaryDirectory() as tmp:
            grey = testsheet.printer_grey(self.pdf, os.path.join(tmp, "grey.pdf"))
            with open(grey, "rb") as f:
                data = f.read()
            self.assertIn(b"/DeviceGray", data)
            self.assertNotIn(b"/DeviceRGB", data.replace(b"/DefaultRGB", b""), "gs left a colour in the PDF")
            result = testsheet.grey_check(grey, [tuple(field) for field in self.facts["placed_fields"]], 2)
        self.assertEqual(len(result), 8)
        for grey_of in result:
            self.assertTrue(grey_of.ok, grey_of)
            self.assertAlmostEqual(grey_of.printer, grey_of.token, delta=testsheet.GREY_TOLERANCE)
        self.assertEqual(self.facts["failed"], [])
        self.assertIn("ok: printer grey of palette.water: ", self.facts["md"])

    @unittest.skipUnless(qgis_run.tool("pdffonts"), "pdffonts not installed")
    def test_text_as_outlines(self):
        self.assertEqual(testsheet.embedded_fonts(self.pdf, 1), [])
        self.assertIn("ok: the product page has no embedded font (text as outlines)", self.facts["md"])

    def test_missing_tools_named_in_report(self):
        self.assertEqual(self.bare["failed"], [])
        self.assertEqual(self.bare["not_checked"], [
            "not checked: control bar and line widths in the PDF (mutool missing)",
            "not checked: no embedded font on the product page (pdffonts missing)",
            "not checked: printer greys (gs missing)",
            "not checked: printer greys (pdftoppm missing)"])
        for line in self.bare["not_checked"]:
            self.assertIn(f"- {line}", self.bare["md"])
        self.assertEqual(self.bare["checked"], 1)                             # the page sizes need no tool
        self.assertEqual(self.bare["summary"][:3], ["wrote testsheet.pdf (3 pages)", "wrote testsheet.md (1 checked, 0 failed, 4 not checked)",
                                                    "testsheet: not checked: control bar and line widths in the PDF (mutool missing)"])
        self.assertNotIn("grey tolerance", self.bare["md"])                   # no grey check ran: nothing to explain
        self.assertEqual(len(qgis_run.pdf_page_sizes(os.path.join(self.tmp, "bare", "testsheet.pdf"))), 3)     # the PDF is written all the same

    # ---- the command line (R3)

    def cli(self, *argv: str, env: dict = None, python: tuple = ()):
        script = os.path.join(os.path.dirname(HERE), "scripts", "testsheet.py")
        return subprocess.run([sys.executable, *python, script, *argv], capture_output=True, cwd=self.tmp,
                              env={"PROJ_DEBUG": "0", **os.environ, **(env or {})})

    def cli_args(self, layout: str = "Sheet", out: str = "cli/testsheet.pdf") -> list:
        return [os.path.join(self.out, f"{NAME}.qgz"), "--layout", layout, "--tokens", os.path.join(self.out, "design", "tokens.json"),
                "--out", out]

    def test_the_command_writes_the_sheet_and_says_what_it_wrote(self):
        with open(os.path.join(self.out, f"{NAME}.qgz"), "rb") as f:
            before = f.read()
        done = self.cli(*self.cli_args())
        self.assertEqual(done.returncode, 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace"))
        lines = done.stdout.decode("utf-8").splitlines()
        self.assertEqual(lines[0], "wrote cli/testsheet.pdf (3 pages)")
        self.assertRegex(lines[1], r"^wrote cli/testsheet\.md \(\d+ checked, 0 failed, \d+ not checked\)$")
        self.assertEqual(len(qgis_run.pdf_page_sizes(os.path.join(self.tmp, "cli", "testsheet.pdf"))), 3)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "cli", "testsheet.md")))
        with open(os.path.join(self.out, f"{NAME}.qgz"), "rb") as f:
            self.assertEqual(f.read(), before, "the project is only read")

    def test_the_command_names_the_tools_that_are_missing(self):
        with tempfile.TemporaryDirectory() as empty:
            done = self.cli(*self.cli_args(out="bare/testsheet.pdf"), env={"PATH": empty})
        self.assertEqual(done.returncode, 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace"))
        self.assertEqual(done.stdout.decode("utf-8").splitlines(), [
            "wrote bare/testsheet.pdf (3 pages)", "wrote bare/testsheet.md (1 checked, 0 failed, 4 not checked)",
            "testsheet: not checked: control bar and line widths in the PDF (mutool missing)",
            "testsheet: not checked: no embedded font on the product page (pdffonts missing)",
            "testsheet: not checked: printer greys (gs missing)", "testsheet: not checked: printer greys (pdftoppm missing)"])

    def test_the_command_refuses_what_it_cannot_read_or_make(self):
        missing = self.cli(*self.cli_args(layout="Nope"))
        self.assertEqual((missing.returncode, missing.stdout.decode("utf-8").splitlines()), (1, ["error: no layout Nope"]))
        tokens = os.path.join(self.tmp, "no-tokens.json")
        no_tokens = self.cli(os.path.join(self.out, f"{NAME}.qgz"), "--layout", "Sheet", "--tokens", tokens)
        self.assertEqual(no_tokens.returncode, 1)
        self.assertTrue(no_tokens.stdout.decode("utf-8").startswith(f"error: cannot read {tokens}: "), no_tokens.stdout)
        not_a_project = os.path.join(self.tmp, "not-a-project.qgz")
        with open(not_a_project, "wb") as f:
            f.write(b"nothing")
        bad = self.cli(not_a_project, "--layout", "Sheet", "--tokens", os.path.join(self.out, "design", "tokens.json"))
        self.assertEqual((bad.returncode, bad.stdout.decode("utf-8").splitlines()), (1, [f"error: cannot read {not_a_project}"]))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "testsheet.pdf")))

    def test_the_command_says_so_without_qgis(self):
        done = self.cli(*self.cli_args(), env={"KANEVAS_NO_QGIS": "1"})
        self.assertEqual((done.returncode, done.stdout.decode("utf-8").splitlines()), (qgis_run.NO_QGIS_EXIT, [qgis_run.missing_message()]))

    def test_the_command_runs_itself_again_with_qgis_python(self):
        hidden = subprocess.run([sys.executable, "-S", "-c", "import importlib.util, sys; sys.exit(importlib.util.find_spec('qgis') is None)"])
        if hidden.returncode == 0:
            self.skipTest("this Python finds qgis without its site folders: the first start cannot be made without QGIS")
        done = self.cli(*self.cli_args(out="again/testsheet.pdf"), python=("-S",))        # -S: no site folders, so no qgis, no numpy
        self.assertEqual(done.returncode, 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace"))
        self.assertEqual(done.stdout.decode("utf-8").splitlines()[0], "wrote again/testsheet.pdf (3 pages)")
        again = self.cli(*self.cli_args(), python=("-S",), env={"KANEVAS_REEXEC": "1"})   # the guard: no second round
        self.assertEqual((again.returncode, again.stdout.decode("utf-8").splitlines()), (qgis_run.NO_QGIS_EXIT, [qgis_run.missing_message()]))

    def test_summary_counts_checks_failures_and_gaps(self):
        report = testsheet.Report("x.md")
        report.checked, report.failed, report.not_checked, report.pages = 5, ["FAIL: a: b"], ["not checked: c (gs missing)"], 3
        self.assertEqual(testsheet.summary(report, "export/testsheet.pdf"), [
            "wrote export/testsheet.pdf (3 pages)", "wrote export/testsheet.md (5 checked, 1 failed, 1 not checked)",
            "testsheet: FAIL: a: b", "testsheet: not checked: c (gs missing)"])

    def test_the_report_says_how_many_product_pages_it_is_told_not_the_total_minus_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            for count, product_pages, wanted in ((7, 5, "7 pages: the product (5 pages), the check page"), (3, 1, "3 pages: the product, the check page")):
                with self.subTest(product_pages=product_pages):
                    path = os.path.join(tmp, "testsheet.md")
                    testsheet.write_report(path, "Town", "2026-12-17", None, (297, 210), count, product_pages, ["ok: x"], [], [], [])
                    with open(path, encoding="utf-8") as f:
                        self.assertIn(f"- pages: 297 x 210 mm, {wanted}, the main map in greyscale\n", f.read())

    def test_the_commit_is_left_out_without_a_git_repository(self):
        self.assertIsNone(testsheet.git_commit(self.tmp))                    # a folder in /tmp that is no repository
        self.assertIsNone(testsheet.git_commit(os.path.join(self.tmp, "gone")))
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", tmp], check=True)
            self.assertIsNone(testsheet.git_commit(tmp))                      # no commit yet
            env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
            subprocess.run(["git", "-C", tmp, "commit", "-q", "--allow-empty", "-m", "x"], check=True, env=env)
            short = subprocess.run(["git", "-C", tmp, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
            self.assertEqual(testsheet.git_commit(tmp), short)

    def test_a_note_without_a_commit_has_no_commit_line(self):
        status, stdout, stderr = run_qgis(
            "import json, sys, qgis_run\nqgis_run.start()\nfrom qgis.core import QgsProject\nimport testsheet, tokens_io\n"
            "T = tokens_io.load(sys.argv[2])\nproject = QgsProject()\nproject.read(sys.argv[1])\n"
            "clone, placed = testsheet.add_test_pages(project, 'Sheet', T, today='2026-12-14')\n"
            "print(json.dumps(clone.itemById('test sheet note').text()))\n",
            os.path.join(self.out, f"{NAME}.qgz"), os.path.join(self.out, "design", "tokens.json"))
        self.assertEqual(status, 0, stdout + stderr)
        self.assertEqual(json.loads(stdout.strip().splitlines()[-1]), "Test sheet: Sheet\nDate: 2026-12-14")

    def test_a_missing_layout_is_refused(self):
        status, stdout, stderr = run_qgis(
            "import sys, qgis_run\nqgis_run.start()\nfrom qgis.core import QgsProject\nimport testsheet, tokens_io\n"
            "T = tokens_io.load(sys.argv[2])\nproject = QgsProject()\nproject.read(sys.argv[1])\n"
            "try:\n    testsheet.build(project, 'Nope', T, sys.argv[3] + '/x.pdf')\nexcept RuntimeError as error:\n    print(error)\n",
            os.path.join(self.out, f"{NAME}.qgz"), os.path.join(self.out, "design", "tokens.json"), self.tmp)
        self.assertEqual(status, 0, stdout + stderr)
        self.assertEqual(stdout.strip(), "no layout Nope")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "x.pdf")))


SMALL = r'''
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsCoordinateReferenceSystem, QgsProject
import layout_kit, testsheet, tokens_io
fmt, tokens, folder = sys.argv[1:4]
T = tokens_io.load(tokens)
project = QgsProject()
project.setCrs(QgsCoordinateReferenceSystem("EPSG:25833"))
layout = layout_kit.new_layout(project, "Tiny", fmt, "unprinted")
layout_kit.add_main_map(layout, [400000, 5800000, 406000, 5804000], 100000, [], at_mm=(5, 5), theme="print")      # 60 x 40 mm
report = testsheet.build(project, "Tiny", T, os.path.join(folder, "testsheet.pdf"), today="2026-12-14")
with open(report, encoding="utf-8") as f:
    print(json.dumps({"md": f.read(), "failed": report.failed, "format": fmt}))
'''


@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(qgis_run.tool("mutool"), "mutool not installed")
class PageFormatTest(unittest.TestCase):
    """R20: QGIS writes the page in whole points and scales the drawing with it (A4 landscape by -0.05 %, A6 by -0.2 %): the bar and
    the lines are measured against the page's scale, so a correct build passes on every format and the scale is a line of the report."""
    FORMATS = {"A6 portrait": (105, 148), "A6 landscape": (148, 105), "A5 landscape": (210, 148), "A4 landscape": (297, 210),
               "A3 landscape": (420, 297), "A2 landscape": (594, 420)}

    def test_a_correct_build_passes_on_small_and_large_sheets(self):
        for fmt, (width, height) in self.FORMATS.items():
            with self.subTest(fmt), tempfile.TemporaryDirectory(prefix="kanevas-format-") as tmp:
                status, stdout, stderr = run_qgis(SMALL, fmt, os.path.join(test_scaffold.MINI, "tokens.json"), tmp, timeout=180)
                self.assertEqual(status, 0, stdout + stderr)
                found = json.loads(stdout.strip().splitlines()[-1])
                self.assertEqual(found["failed"], [], found["md"])
                pdf = os.path.join(tmp, "testsheet.pdf")
                scale = page_scale(pdf, width, height)
                self.assertIn(f"- page scale {scale:.5f} (QGIS rounds the page to whole points)\n", found["md"])
                expected = 50 / 25.4 * 72 * scale
                self.assertIn(f"(expected {expected:.2f} pt = 50 mm x page scale {scale:.5f})", found["md"])
                bar = min(testsheet.pdf_path_widths(pdf, 2), key=lambda extent: abs(extent - expected))
                self.assertAlmostEqual(bar, expected, delta=0.1)               # the brief's tolerance, against the scaled value


# A layout of two pages, as the town plan has them (the map, then the index): argv[1] the tokens, argv[2] the folder to write into.
TWO_PAGES = r"""
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsCoordinateReferenceSystem, QgsLayoutItemPage, QgsProject
import layout_kit, testsheet, tokens_io
tokens, folder = sys.argv[1:3]
T = tokens_io.load(tokens)
project = QgsProject()
project.setCrs(QgsCoordinateReferenceSystem("EPSG:25833"))
layout = layout_kit.new_layout(project, "Town", "A4 landscape", "unprinted")
layout_kit.add_main_map(layout, [400000, 5800000, 406000, 5804000], 25000, [], at_mm=(15, 15), theme="print")      # 240 x 160 mm
second = QgsLayoutItemPage(layout)
second.setPageSize(layout.pageCollection().page(0).pageSize())
layout.pageCollection().addPage(second)
index = layout_kit.text_item(layout, "Ährenweg  A4", layout_kit.furniture_format(T, project, "legend"))
index.setId("index text")
layout.addLayoutItem(index)
layout_kit.place(index, 10, layout.pageCollection().page(1).pos().y() + 10)
clone, placed = testsheet.add_test_pages(project, "Town", T, today="2026-12-14")
items = {item.id(): item for item in clone.items() if hasattr(item, "id") and item.id()}
pages = clone.pageCollection()
facts = {"pages": [[pages.page(n).pageSize().width(), pages.page(n).pageSize().height()] for n in range(pages.pageCount())],
         "page_index": items["index text"].page(), "page_note": items["test sheet note"].page(), "page_bar": items["control bar"].page(),
         "page_main": items["main map"].page(), "page_grey": items["main map greyscale"].page(),
         "grey_at": [items["main map greyscale"].pagePositionWithUnits().x(), items["main map greyscale"].pagePositionWithUnits().y()],
         "extent_equal": items["main map"].extent() == items["main map greyscale"].extent(),
         "placed": {key: placed[key] for key in ("pages", "check_page")}}
project.layoutManager().removeLayout(clone)
report = testsheet.build(project, "Town", T, os.path.join(folder, "testsheet.pdf"), today="2026-12-14")
with open(report, encoding="utf-8") as f:
    facts.update(md=f.read())
facts.update(failed=report.failed, pages_of_report=report.pages, summary=testsheet.summary(report, "testsheet.pdf"),
             product_pages=layout.pageCollection().pageCount(), layouts=[layout.name() for layout in project.layoutManager().layouts()])
print(json.dumps(facts))
"""


# A layout of three pages built by testsheet.build: the report must say 3 product pages of 5 (not a number worked out from the total).
THREE_PAGES = r"""
import json, os, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsCoordinateReferenceSystem, QgsLayoutItemPage, QgsProject
import layout_kit, testsheet, tokens_io
tokens, folder = sys.argv[1:3]
T = tokens_io.load(tokens)
project = QgsProject()
project.setCrs(QgsCoordinateReferenceSystem("EPSG:25833"))
layout = layout_kit.new_layout(project, "Atlas", "A4 landscape", "unprinted")
layout_kit.add_main_map(layout, [400000, 5800000, 406000, 5804000], 25000, [], at_mm=(15, 15), theme="print")
for _ in range(2):
    extra = QgsLayoutItemPage(layout)
    extra.setPageSize(layout.pageCollection().page(0).pageSize())
    layout.pageCollection().addPage(extra)
report = testsheet.build(project, "Atlas", T, os.path.join(folder, "testsheet.pdf"), today="2026-12-14")
with open(report, encoding="utf-8") as f:
    print(json.dumps({"md": f.read(), "pages": report.pages}))
"""


@unittest.skipUnless(QGIS, "QGIS not installed")
class ThreePageTest(unittest.TestCase):
    def test_the_report_of_a_build_names_the_product_pages_it_counted(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-three-pages-") as tmp:
            status, stdout, stderr = run_qgis(THREE_PAGES, os.path.join(test_scaffold.MINI, "tokens.json"), tmp, timeout=180)
            self.assertEqual(status, 0, stdout + stderr)
        found = json.loads(stdout.strip().splitlines()[-1])
        self.assertEqual(found["pages"], 5)
        self.assertIn("- pages: 297 x 210 mm, 5 pages: the product (3 pages), the check page, the main map in greyscale\n", found["md"])


@unittest.skipUnless(QGIS, "QGIS not installed")
class TwoPageTest(unittest.TestCase):
    """A layout of two pages (the town plan: the map, then the index): the check page and the greyscale page come after both,
    as pages 3 and 4, and the greyscale page shows the map of page 1."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-two-pages-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        status, stdout, stderr = run_qgis(TWO_PAGES, os.path.join(test_scaffold.MINI, "tokens.json"), cls.tmp, timeout=180)
        assert status == 0, stdout + stderr
        cls.facts = json.loads(stdout.strip().splitlines()[-1])
        cls.pdf = os.path.join(cls.tmp, "testsheet.pdf")

    def test_testsheet_two_page_layout(self):
        facts = self.facts
        self.assertEqual(facts["pages"], [[297, 210]] * 4)
        self.assertEqual((facts["page_main"], facts["page_index"]), (0, 1))              # the product's two pages stay first
        self.assertEqual((facts["page_note"], facts["page_bar"]), (2, 2))                # the check page is page 3
        self.assertEqual(facts["page_grey"], 3)                                          # the greyscale page is page 4
        self.assertEqual([round(v, 3) for v in facts["grey_at"]], [15, 15])              # the map of page 1, at its place
        self.assertTrue(facts["extent_equal"])
        self.assertEqual(facts["placed"], {"pages": 4, "check_page": 3})
        sizes = qgis_run.pdf_page_sizes(self.pdf)                                        # measured in the PDF
        self.assertEqual(len(sizes), 4)
        for width, height in sizes:
            self.assertAlmostEqual(width, A4_LANDSCAPE_PT[0], delta=1)
            self.assertAlmostEqual(height, A4_LANDSCAPE_PT[1], delta=1)
        self.assertIn("ok: page sizes: 4 pages of ", facts["md"])
        self.assertIn("- pages: 297 x 210 mm, 4 pages: the product (2 pages), the check page, the main map in greyscale\n", facts["md"])
        self.assertEqual(facts["failed"], [], facts["md"])
        self.assertEqual(facts["pages_of_report"], 4)
        self.assertEqual(facts["summary"][0], "wrote testsheet.pdf (4 pages)")
        self.assertEqual((facts["product_pages"], facts["layouts"]), (2, ["Town"]))   # the product is untouched, the clone gone

    def test_every_product_page_is_checked_for_embedded_fonts(self):
        """pdffonts is asked for each product page (1 and 2), not only the first: a font on page 2 (the index) is a FAIL."""
        asked = []

        def fonts(pdf, page):
            asked.append(page)
            return ["Ahem"] if page == 2 else []
        placed = {"pages": 4, "check_page": 3, "steps": [], "skipped": [], "fields": []}
        with mock.patch.object(qgis_run, "tool", lambda name: "/usr/bin/" + name if name == "pdffonts" else None), \
                mock.patch.object(testsheet, "embedded_fonts", fonts):
            ok, bad, _, _ = testsheet.measure(self.pdf, "Town", (297, 210), placed, None)
        self.assertEqual(asked, [1, 2])
        self.assertIn("FAIL: product page 2 embeds fonts: Ahem", bad)
        self.assertFalse(any("embedded font" in line for line in ok), ok)
        with mock.patch.object(qgis_run, "tool", lambda name: "/usr/bin/" + name if name == "pdffonts" else None), \
                mock.patch.object(testsheet, "embedded_fonts", lambda pdf, page: []):
            ok, bad, _, _ = testsheet.measure(self.pdf, "Town", (297, 210), placed, None)
        self.assertIn("ok: the 2 product pages have no embedded font (text as outlines)", ok)
        self.assertEqual(bad, [])
        with mock.patch.object(qgis_run, "tool", lambda name: None):
            _, _, missing, _ = testsheet.measure(self.pdf, "Town", (297, 210), placed, None)
        self.assertIn("not checked: no embedded font on the product pages (pdffonts missing)", missing)

    @unittest.skipUnless(qgis_run.tool("mutool"), "mutool not installed")
    def test_the_control_bar_is_measured_on_the_check_page(self):
        scale = page_scale(self.pdf, 297, 210)
        expected = 50 / 25.4 * 72 * scale
        self.assertTrue(any(abs(width - expected) <= 0.03 for width in testsheet.pdf_path_widths(self.pdf, 3)))
        self.assertFalse(any(abs(width - expected) <= 0.03 for width in testsheet.pdf_path_widths(self.pdf, 2)), "page 2 is the index")
        self.assertIn("ok: control bar: ", self.facts["md"])


@unittest.skipUnless(QGIS, "QGIS not installed")
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
@unittest.skipUnless(qgis_run.tool("mutool"), "mutool not installed")
class HatchTest(unittest.TestCase):
    """The mini project with a hatched wood (width HATCH_MM): the hatch lines are drawn with that width on the product page and
    in the greyscale theme on the third page."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-hatch-")

        def hatch(out):
            path = os.path.join(out, "design", "tokens.json")
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data["symbol"]["wood"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"] = [
                {"kind": "hatch", "color": "{role.map.wood}", "width": HATCH_MM, "angle": 45, "spacing": 2}]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
        cls.out = build_to_stage_4(cls.tmp, hatch)
        cls.facts = run_build(cls.out, os.path.join(cls.tmp, "sheet"))
        cls.pdf = os.path.join(cls.tmp, "sheet", "testsheet.pdf")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def hatch_lines(self, page: int) -> list:
        return [path for path in testsheet.trace_paths(self.pdf, page) if path.line and abs(path.line / (72 / 25.4) - HATCH_MM) <= 0.02]

    def test_hatch_lines_have_their_width_in_the_pdf(self):
        self.assertGreater(len(self.hatch_lines(1)), 20, "the hatch of the product page is drawn with hairlines")

    def test_hatch_lines_have_their_width_in_the_greyscale_theme(self):
        self.assertGreater(len(self.hatch_lines(3)), 20, "the hatch of the greyscale page is drawn with hairlines")


if __name__ == "__main__":
    unittest.main()
