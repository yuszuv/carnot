"""check_symbols.py: import a built symbol library into QGIS and check every symbol.

Run: python3 -m unittest tests.test_check_symbols -v   (from the skill folder)

The library is the mini project's, built by map_assets.qgis_xml into a temporary folder (the tests change a copy of it as text);
the command runs in a subprocess like a user would run it. The tests that import into QGIS skip without it. What does not need
QGIS (the colours of an SVG and of the options, the fonts of an SVG) is tested on its own functions. Everything is in /tmp and
removed at the end.

For a Ruby reader: unittest is Minitest; `self.assertIn(a, b)` is `assert_includes b, a`; `setUpClass` is `before(:all)`;
`@unittest.skipUnless(cond, why)` is `skip unless cond`; `re.sub(pattern, repl, text)` is `text.gsub`.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import QGIS, QGIS_TIMEOUT, SCRIPTS, needs_qgis  # noqa: E402
import map_assets  # noqa: E402
import qgis_run  # noqa: E402
import tokens_io  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")
SCRIPT = os.path.join(SCRIPTS, "check_symbols.py")
sys.path.insert(0, SCRIPTS)
import check_symbols  # noqa: E402  (the part that needs no QGIS is imported; its functions that do start QGIS themselves)


def build_library(folder: str, edit=None, edit_tokens=None) -> tuple:
    """(library path, tokens path) in `folder`: the mini project's symbols as qgis-symbols.xml. `edit(text)` may change the XML,
    `edit_tokens(data)` the tokens (a dict) before the library is built from them."""
    project = os.path.join(folder, "project")
    shutil.copytree(MINI, project)
    if edit_tokens:
        path = os.path.join(project, "tokens.json")
        data = json.loads(read(path, "r"))
        edit_tokens(data)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    T = tokens_io.load(os.path.join(project, "tokens.json"))
    text = map_assets.qgis_xml(T, list(tokens_io.groups_with(T.data, "symbol")), "mini")
    library = os.path.join(folder, "qgis-symbols.xml")
    with open(library, "w", encoding="utf-8") as f:
        f.write(edit(text) if edit else text)
    return library, os.path.join(project, "tokens.json")


def read(path: str, mode: str = "rb"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def run(library: str, tokens: str, out: str):
    return subprocess.run([sys.executable, SCRIPT, library, "--tokens", tokens, "--out", out], capture_output=True, timeout=240)


def svg_of(chapel_options: str) -> str:
    return base64.b64encode(chapel_options.encode("utf-8")).decode("ascii")


def with_chapel_svg(text: str, svg: str) -> str:
    """The library text with the drawing of the chapel replaced by `svg`."""
    chapel = re.search(r'<symbol name="mini · Chapel".*?</symbol>', text, re.S).group(0)
    return text.replace(chapel, re.sub(r'(value="base64:)[^"]+(")', lambda m: m.group(1) + svg_of(svg) + m.group(2), chapel))


class ReadingTest(unittest.TestCase):
    """What the library and its SVGs say; no QGIS."""

    def test_svg_colours_skip_param_and_none(self):
        svg = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4"><path d="M0 0" fill="param(fill) #000" stroke="#ff0000"/>'
               b'<circle r="1" fill="rgb(0, 128, 255)" stroke="none"/></svg>')
        self.assertEqual(check_symbols.svg_colours(svg), ["#ff0000", "#0080ff"])

    def test_svg_fonts_first_family_each_once_without_generics(self):
        svg = ("<svg><text font-family=\"Nofont Grotesk, sans-serif\">a</text><text style=\"font-size:3;font-family:'Other Face'\">b</text>"
               "<text font-family=\"sans-serif\">c</text><text font-family=\"Nofont Grotesk\">d</text></svg>")
        self.assertEqual(check_symbols.svg_fonts(svg), ["Nofont Grotesk", "Other Face"])

    def test_options_of_an_svg_without_param_count_for_nothing(self):
        def marker(svg: bytes) -> ET.Element:
            return ET.fromstring('<symbol name="s" type="marker"><layer class="SvgMarker"><Option type="Map">'
                                 f'<Option name="name" value="base64:{base64.b64encode(svg).decode("ascii")}"/>'
                                 '<Option name="color" value="1,2,3,255"/></Option></layer></symbol>')

        fixed = marker(b'<svg xmlns="http://www.w3.org/2000/svg"><path fill="#123456" d="M0 0"/></svg>')
        self.assertEqual(check_symbols.symbol_facts(fixed)[0], [])
        param = marker(b'<svg xmlns="http://www.w3.org/2000/svg"><path fill="param(fill) #000" d="M0 0"/></svg>')
        self.assertEqual(check_symbols.symbol_facts(param)[0], ["#010203"])

    def test_fill_without_outline_style_counts_no_outline_colour(self):
        element = ET.fromstring('<symbol name="s" type="fill"><layer class="SimpleFill"><Option type="Map">'
                                '<Option name="color" value="10,20,30,255"/><Option name="outline_color" value="9,9,9,255"/>'
                                '<Option name="outline_style" value="no"/></Option></layer></symbol>')
        self.assertEqual(check_symbols.symbol_facts(element)[0], ["#0a141e"])

    def test_library_that_is_no_style_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "x.xml")
            with open(path, "w", encoding="utf-8") as f:
                f.write("<other/>")
            with self.assertRaises(ValueError):
                check_symbols.library_symbols(path)


@unittest.skipUnless(QGIS, "QGIS not installed")
class CheckSymbolsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-check-symbols-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def check(self, edit=None, edit_tokens=None):
        library, tokens = build_library(self.tmp, edit, edit_tokens)
        before = [read(p) for p in (library, tokens)]
        done = run(library, tokens, os.path.join(self.tmp, "out"))
        self.assertEqual(before, [read(p) for p in (library, tokens)], "the check changed a file it only reads")
        report = os.path.join(self.tmp, "out", "symbol-check.md")
        text = read(report, "r") if os.path.exists(report) else ""
        return done, text

    @needs_qgis
    def test_contact_sheet_and_report_written(self):
        done, text = self.check()
        out = done.stdout.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 0, out + done.stderr.decode("utf-8", "replace"))
        self.assertIn("imported 6 of 6 symbols", out)
        self.assertIn("Imported: 6 of 6 symbols", text)
        for name in ("mini · Water", "mini · Heath", "mini · Road", "mini · Chapel"):
            self.assertIn(f"| {name} |", text)
        pdf = os.path.join(self.tmp, "out", "symbol-sheet.pdf")
        self.assertEqual([tuple(round(v) for v in size) for size in qgis_run.pdf_page_sizes(pdf)], [(842, 595)])
        raw = read(pdf)
        self.assertEqual([m for m in re.findall(rb"/Author\s*\(([^)]*)\)", raw) if m], [], "a login name in the PDF's metadata")

    @needs_qgis
    @unittest.skipUnless(qgis_run.tool("mutool"), "mutool missing")
    def test_sheet_draws_an_area_at_twelve_millimetres(self):
        self.check()
        import testsheet
        widths = testsheet.pdf_path_widths(os.path.join(self.tmp, "out", "symbol-sheet.pdf"), 1)
        twelve = 12 / 25.4 * 72
        self.assertTrue(any(abs(width - twelve) < 0.5 for width in widths), sorted(widths)[-8:])

    @needs_qgis
    def test_empty_symbol_is_problem(self):
        def transparent(text: str) -> str:
            water = re.search(r'<symbol name="mini · Water".*?</symbol>', text, re.S).group(0)
            return text.replace(water, re.sub(r'(name="color" type="QString" value=")[^"]+', r"\g<1>0,0,0,0,rgb:0,0,0,0", water))

        done, text = self.check(transparent)
        self.assertEqual(done.returncode, 1, done.stdout.decode("utf-8", "replace"))
        self.assertIn("- empty: nothing is drawn (no ink): mini · Water", text)

    @needs_qgis
    def test_marker_size_against_token(self):
        def too_big(text: str) -> str:
            return re.sub(r'(name="size" type="QString" value=")4"', r'\g<1>5"', text, count=1)

        done, text = self.check(too_big)
        self.assertEqual(done.returncode, 0)
        self.assertIn("size 5 mm in the library, 4 mm in the token: mini · Chapel", text)
        again, plain = self.check_again()
        self.assertNotIn("in the library", plain)
        self.assertIn("ink 3.5 mm against 4 mm in the token: the drawing does not fill its frame: mini · Chapel", plain)

    @needs_qgis
    def test_simple_marker_that_matches_its_token_is_clean(self):
        def add_dot(data: dict) -> None:
            data["symbol"]["dot"] = {"$description": "Dot", "$extensions": {tokens_io.EXT: {"symbol": {
                "form": "point", "group": "Sights", "order": 8,
                "layers": [{"kind": "marker", "shape": "circle", "size": 2, "color": "{role.map.chapel}",
                            "outline": "{role.text.primary}", "outlineWidth": 0.2}]}}}}

        done, text = self.check(edit_tokens=add_dot)
        self.assertEqual(done.returncode, 0, done.stdout.decode("utf-8", "replace"))
        self.assertRegex(text, r"\| mini · Dot \| marker \| \d+ \| 2\.[12] x 2\.[12] \| 2\.0 \| 2 \|")
        self.assertNotIn("mini · Dot", text.split("## Problems")[1])

    def check_again(self):
        folder = tempfile.mkdtemp(prefix="kanevas-check-symbols-")
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        library, tokens = build_library(folder)
        done = run(library, tokens, os.path.join(folder, "out"))
        return done, read(os.path.join(folder, "out", "symbol-check.md"), "r")

    @needs_qgis
    def test_missing_svg_font_reported(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M1 1 H7 V7 H1 Z" fill="param(fill) #000000"/>'
               '<text x="1" y="6" font-family="Nofont Grotesk, sans-serif" font-size="4">K</text></svg>')
        done, text = self.check(lambda library: with_chapel_svg(library, svg))
        self.assertEqual(done.returncode, 0)
        self.assertIn("font Nofont Grotesk is not installed (Qt draws another): mini · Chapel", text)
        self.assertIn("| Nofont Grotesk |", text)

    @needs_qgis
    def test_colour_outside_the_palette_is_reported_once_for_all_symbols(self):
        def red_everywhere(text: str) -> str:
            return text.replace("143,184,216,255", "255,0,0,255").replace("143,174,116,255", "255,0,0,255")

        done, text = self.check(red_everywhere)
        self.assertEqual(done.returncode, 0)
        self.assertIn("- colour #ff0000 is not in the palette: mini · Water, mini · Wood", text)

    @needs_qgis
    def test_the_command_runs_itself_again_with_qgis_python(self):
        hidden = subprocess.run([sys.executable, "-S", "-c", "import importlib.util, sys; sys.exit(importlib.util.find_spec('qgis') is None)"])
        if hidden.returncode == 0:
            self.skipTest("this Python finds qgis without its site folders: the first start cannot be made without QGIS")
        library, tokens = build_library(self.tmp)
        argv = [SCRIPT, library, "--tokens", tokens, "--out", os.path.join(self.tmp, "out")]
        done = subprocess.run([sys.executable, "-S", *argv], capture_output=True, timeout=240)        # -S: no site folders, so no qgis, no numpy
        self.assertEqual(done.returncode, 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace"))
        self.assertIn("imported 6 of 6 symbols", done.stdout.decode("utf-8"))
        again = subprocess.run([sys.executable, "-S", *argv], capture_output=True, env={**os.environ, "KANEVAS_REEXEC": "1"}, timeout=QGIS_TIMEOUT)
        self.assertEqual((again.returncode, again.stdout.decode("utf-8").splitlines()), (qgis_run.NO_QGIS_EXIT, [qgis_run.missing_message()]))

    @needs_qgis
    def test_a_sheet_that_cannot_be_written_is_an_error_line_not_a_traceback(self):
        library, tokens = build_library(self.tmp)
        os.makedirs(os.path.join(self.tmp, "out", "symbol-sheet.pdf"))                                # a folder where the PDF should go
        done = run(library, tokens, os.path.join(self.tmp, "out"))
        shown = done.stdout.decode("utf-8", "replace")
        self.assertEqual(done.returncode, 1, shown + done.stderr.decode("utf-8", "replace"))
        self.assertIn("error: symbol-sheet.pdf not written: ", shown)
        self.assertNotIn("Traceback", done.stderr.decode("utf-8", "replace"))
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "out", "symbol-check.md")))

    @needs_qgis
    def test_a_library_that_is_no_xml_stops_with_an_error_line(self):
        library = os.path.join(self.tmp, "broken.xml")
        with open(library, "w", encoding="utf-8") as f:
            f.write("<qgis_style><symbols>")
        done = run(library, os.path.join(MINI, "tokens.json"), os.path.join(self.tmp, "out"))
        self.assertEqual(done.returncode, 1)
        self.assertIn("error: cannot read", done.stdout.decode("utf-8", "replace"))
        self.assertNotIn("Traceback", done.stderr.decode("utf-8", "replace"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "out", "symbol-sheet.pdf")))


if __name__ == "__main__":
    unittest.main()
