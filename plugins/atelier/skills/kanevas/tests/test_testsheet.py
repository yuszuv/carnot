"""testsheet.py: a check page and a greyscale page appended to the layout, measured in the exported PDF.

Run: python3 -m unittest tests.test_testsheet -v   (from the skill folder)

The tests scaffold the mini project, build it to stage 4 (the layout "Sheet") and run the test sheet on it in a QGIS subprocess
(qgis_test.run_qgis): once with every tool, once with the optional tools hidden. What QGIS drew is then read from the PDF with
mutool, gs, pdftoppm and pdffonts, as testsheet.py does; each of those checks skips itself when its tool is missing. A hatch
fixture (the mini project with a hatched wood) shows that a hatch is drawn with the width of its token on the product page and
on the greyscale page. They skip without QGIS or osgeo. Everything is in /tmp and removed at the end.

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
             product_theme=product.itemById("main map").followVisibilityPresetName(), summary=testsheet.summary(report))
print(json.dumps(facts))
'''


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
        widths = testsheet.pdf_path_widths(self.pdf, 2)
        self.assertTrue(any(abs(width - 50 / 25.4 * 72) <= 0.1 for width in widths), sorted(widths)[-6:])     # 141.73 pt
        lines = sorted(round(path.line / (72 / 25.4), 2) for path in testsheet.trace_paths(self.pdf, 2)
                       if path.line and abs(path.extent - 40 / 25.4 * 72) <= 0.1)
        self.assertEqual(lines, [0.5, 0.9])                                   # drawn in the PDF, not only set in the layout
        self.assertRegex(self.facts["md"], r"ok: control bar: 141\.\d\d pt wide \(50 mm = 141\.73 pt\)")
        self.assertIn("ok: size.stroke.heavy: drawn 0.900 mm wide (token 0.9 mm)", self.facts["md"])
        self.assertEqual(self.facts["failed"], [])

    @unittest.skipUnless(qgis_run.tool("mutool"), "mutool not installed")
    def test_a_line_that_is_not_drawn_as_its_token_says_fails(self):
        import tokens_io
        T = tokens_io.load(os.path.join(self.out, "design", "tokens.json"))
        placed = {"steps": [("size.stroke.regular", 0.5), ("size.stroke.thin", 0.2)], "skipped": [], "fields": []}
        ok, bad, missing = testsheet.measure(self.pdf, "Sheet", (297, 210), placed, T)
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
        self.assertEqual(self.bare["summary"][0], "1 checked, 0 failed, 4 not checked")
        self.assertEqual(self.bare["summary"][1], "testsheet: not checked: control bar and line widths in the PDF (mutool missing)")
        self.assertEqual(len(qgis_run.pdf_page_sizes(os.path.join(self.tmp, "bare", "testsheet.pdf"))), 3)     # the PDF is written all the same

    def test_summary_counts_checks_failures_and_gaps(self):
        report = testsheet.Report("x.md")
        report.checked, report.failed, report.not_checked = 5, ["FAIL: a: b"], ["not checked: c (gs missing)"]
        self.assertEqual(testsheet.summary(report), ["5 checked, 1 failed, 1 not checked", "testsheet: FAIL: a: b",
                                                     "testsheet: not checked: c (gs missing)"])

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
