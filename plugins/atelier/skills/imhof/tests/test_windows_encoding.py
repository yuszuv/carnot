"""The scripts run where Python's default encoding is not UTF-8, as on Windows before Python 3.15.

Windows (Dec 2026): the scripts printed "→" and "—" to a pipe in cp1252 and stopped with UnicodeEncodeError, and
they read and wrote tokens.json in the locale encoding. The tests run them under an ASCII locale, which is stricter
than cp1252: the token scripts on tokens with umlauts, restore_colors.py with an umlaut in a reference name,
mosaic.py --deglare into a folder with umlauts, read_vector.py on an SVG with umlauts in ids and type,
compare_variants.py printing its arrow, frame_fit.py reading a control-point CSV with umlauts, build_specimens.py writing a README between gen markers and a rights footer,
build_tokens.py writing the arrow of the zoom-rule report line and maplibre-sizes.json.
Run: python3 -m unittest discover -s tests   (or python3 -m unittest tests.test_windows_encoding)
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
HAS_CV = importlib.util.find_spec("cv2") is not None
if HAS_CV:
    sys.path.insert(0, HERE)     # test_mosaic lives next to this file, however the tests are started
    from test_mosaic import run_deglare, shifted_copies_with_sheen  # noqa: E402
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import build_specimens  # noqa: E402  (its MARK, the line that makes a card ours)
FIXTURE = os.path.join(HERE, "fixtures", "tailored.json")
FIXTURE_1_0 = os.path.join(HERE, "fixtures", "format-1-0.json")     # a pattern area and a special symbol, tiles in fixtures/symbols/

ASCII_ENV = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
ASCII_ENV.update(LC_ALL="C", LANG="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")


def run(script: str, *args):
    return subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args],
                          capture_output=True, env=ASCII_ENV)


class AsciiLocaleTest(unittest.TestCase):
    def test_token_scripts_keep_umlauts(self):
        with open(FIXTURE, encoding="utf-8") as f:
            data = json.load(f)
        data["$description"] = "Feldkarte für Grünland — Größe A3"
        data["$extensions"]["de.sternprodukt"]["name"] = "Gut Bösel"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            for script, *args in (
                ("build_tokens.py", path, "--out", os.path.join(tmp, "build"), "--check"),
                ("steps.py", path, "--out", os.path.join(tmp, "build"), "--source"),
                ("match_colors.py", path, "--out", os.path.join(tmp, "build")),
                ("build_specimens.py", path, "--out", os.path.join(tmp, "project")),
            ):
                with self.subTest(script=script):
                    result = run(script, *args)
                    self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            with open(os.path.join(tmp, "project", "tokens.json"), encoding="utf-8") as f:
                self.assertIn("Gut Bösel", f.read())

    def test_report_writes_the_zoom_rule_arrow_and_the_sizes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            result = run("build_tokens.py", FIXTURE_1_0, "--out", out, "--check")
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            with open(os.path.join(out, "report.md"), encoding="utf-8") as f:
                self.assertIn("Screen zoom rule: present → maplibre-sizes.json", f.read())
            with open(os.path.join(out, "maplibre-sizes.json"), encoding="utf-8") as f:
                self.assertIn("{size.stroke.regular}", json.load(f))

    def test_specimens_print_card_and_drawing_messages(self):
        # a pattern area, a special symbol, a tile that is missing ("✗ missing:") and cards of the old layout
        with open(FIXTURE_1_0, encoding="utf-8") as f:
            data = json.load(f)
        data["symbol"]["heath"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"][0]["tile"] = "symbols/none.svg"
        data["$extensions"]["de.sternprodukt"]["name"] = "Gut Bösel"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            shutil.copytree(os.path.join(HERE, "fixtures", "symbols"), os.path.join(tmp, "symbols"))
            out = os.path.join(tmp, "project")
            for name, first_line in (("LineSymbols", build_specimens.MARK), ("Legend", "<div>mine</div>")):
                os.makedirs(os.path.join(out, "components", name))
                with open(os.path.join(out, "components", name, "preview.html"), "w", encoding="utf-8") as f:
                    f.write(f'<!-- @dsCard group="Map" -->\n{first_line}\n')
            result = run("build_specimens.py", path, "--out", out)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            for text in ("✗ missing: symbols/none.svg", "= components/Legend: kept (hand-written, old name)",
                         "- components/LineSymbols: removed (old layout)", "→"):
                self.assertIn(text.encode("utf-8"), result.stdout, text)
            self.assertTrue(os.path.isfile(os.path.join(out, "components", "D04_sights", "preview.html")))
            check = run("build_tokens.py", path, "--out", os.path.join(tmp, "build"), "--check")
            self.assertEqual(check.returncode, 1, check.stderr.decode("utf-8", "replace"))   # the missing tile is an error
            for text in ("✗ symbol.heath: pattern tile not found", "! symbol.heath: pattern tile symbols/none.svg not readable — marks left out of qgis-symbols.xml", " — "):
                self.assertIn(text.encode("utf-8"), check.stdout, text)

    def test_specimens_write_readme_and_rights_footer_with_umlauts(self):
        with open(FIXTURE_1_0, encoding="utf-8") as f:
            data = json.load(f)
        root = data["$extensions"]["de.sternprodukt"]
        root["source"] = {"title": "Stadtplan Müggelsee", "publisher": "Verlag Größe", "year": "1887", "rights": "gemeinfrei — Scan: Stadtarchiv Kieselbach"}
        root["assumptions"] = ["Blattgröße A4 quer — nicht gemessen"]
        names = ("source", "palette", "roles", "symbols", "type", "assumptions", "tailoring")
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            shutil.copytree(os.path.join(HERE, "fixtures", "symbols"), os.path.join(tmp, "symbols"))
            readme = os.path.join(tmp, "README.md")
            with open(readme, "w", encoding="utf-8") as f:
                f.write("# Größe\n\nHandtext für Grünland\n\n" + "".join(f"<!-- gen:{n} -->\n<!-- /gen:{n} -->\n" for n in names))
            page = os.path.join(tmp, "preview.html")
            result = run("build_specimens.py", path, "--out", os.path.join(tmp, "project"), "--readme", readme, "--single-page", page)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn(b"README: filled gen:source", result.stdout)
            with open(readme, encoding="utf-8") as f:
                text = f.read()
            for expected in ("Handtext für Grünland", "Stadtplan Müggelsee", "Verlag Größe", "gemeinfrei — Scan: Stadtarchiv Kieselbach",
                             "Blattgröße A4 quer — nicht gemessen", "(bottom → top)"):
                self.assertIn(expected, text)
            with open(page, encoding="utf-8") as f:
                self.assertIn('<footer class="rights">gemeinfrei — Scan: Stadtarchiv Kieselbach</footer>', f.read())

    def test_specimens_print_readme_errors_and_missing_footer(self):
        with open(FIXTURE_1_0, encoding="utf-8") as f:
            data = json.load(f)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            shutil.copytree(os.path.join(HERE, "fixtures", "symbols"), os.path.join(tmp, "symbols"))
            readme = os.path.join(tmp, "README.md")
            broken = "# Größe\n<!-- gen:palette -->\nHandtext — bleibt\n"
            with open(readme, "w", encoding="utf-8", newline="") as f:
                f.write(broken)
            args = ("build_specimens.py", path, "--out", os.path.join(tmp, "project"), "--single-page", os.path.join(tmp, "preview.html"))
            result = run(*args, "--readme", readme)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            for text in ("README: <!-- gen:palette --> has no <!-- /gen:palette -->; file left unchanged", "no source.rights: no footer", "✗"):
                self.assertIn(text.encode("utf-8"), result.stdout, text)
            with open(readme, "rb") as f:
                self.assertEqual(f.read(), broken.encode("utf-8"))
            with open(readme, "w", encoding="utf-8") as f:
                f.write("# Größe\nnur Handtext\n")
            result = run(*args, "--readme", readme)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn(b"README: no gen markers (see outputs.md)", result.stdout)

    def test_odd_input_messages_keep_umlauts(self):
        # a point symbol with a line layer, a tile with an infinite viewBox, an empty tile and a README with an unclosed fence;
        # the file names stay ASCII (see below), the symbol id and the README text carry the umlauts
        # the lines that report them are printed to a pipe
        with open(FIXTURE_1_0, encoding="utf-8") as f:
            data = json.load(f)
        data["symbol"]["Brünnen"] = {"$description": "Brunnen", "$extensions": {"de.sternprodukt": {"symbol": {
            "form": "point", "group": "Sights", "order": 7, "layers": [{"kind": "line", "width": 0.4, "color": "{role.map.track}"}]}}}}
        chapel = data["symbol"]["chapel"]["$extensions"]["de.sternprodukt"]["symbol"]
        chapel["svg"] = "symbols/inf-box.svg"
        data["symbol"]["heath"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"][0]["tile"] = "symbols/empty.svg"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            shutil.copytree(os.path.join(HERE, "fixtures", "symbols"), os.path.join(tmp, "symbols"))
            with open(os.path.join(tmp, "symbols", "inf-box.svg"), "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 inf inf"><circle r="2"/></svg>')
            with open(os.path.join(tmp, "symbols", "empty.svg"), "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"/>')
            readme = os.path.join(tmp, "README.md")
            with open(readme, "w", encoding="utf-8") as f:
                f.write("# Größe\n\n```\nnie geschlossen\n<!-- gen:roles -->\n<!-- /gen:roles -->\n")
            check = run("build_tokens.py", path, "--out", os.path.join(tmp, "build"), "--check")
            self.assertEqual(check.returncode, 1, check.stderr.decode("utf-8", "replace"))
            self.assertIn("point symbol Brünnen: layer kind line is not drawn in a point".encode("utf-8"), check.stdout,
                          check.stderr.decode("utf-8", "replace"))
            result = run("build_specimens.py", path, "--out", os.path.join(tmp, "project"), "--readme", readme)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            for text in ("unreadable: symbols/inf-box.svg (the viewBox is not a finite number)", "empty drawing: symbols/empty.svg (nothing in it can be drawn)",
                         "README: the code fence on line 3 is never closed, so the gen markers after it count as quoted text; file left unchanged"):
                self.assertIn(text.encode("utf-8"), result.stdout, text)

    def test_restore_colors_keeps_a_reference_name_with_umlaut(self):
        with open(FIXTURE, encoding="utf-8") as f:
            data = json.load(f)
        with tempfile.TemporaryDirectory() as tmp:
            tokens = os.path.join(tmp, "tokens.json")
            with open(tokens, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            references = os.path.join(tmp, "references.csv")
            with open(references, "w", encoding="utf-8", newline="") as f:
                f.write("name,target_cmyk,target_hex,target_source,measured_hex,x,y,r\n"
                        "paper,,,,#f2e8cf,,,\n"
                        "Flaggenrot-Ä,0 1 1 0,,Flaggenspezifikation für Größe A3,#a8503f,,,\n")
            out = os.path.join(tmp, "restored")     # an ASCII path: see the deglare test on non-ASCII argv
            result = run("restore_colors.py", "--references", references, "--tokens", tokens, "--out", out,
                         "--into", tokens)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn("→".encode("utf-8"), result.stdout)
            with open(os.path.join(out, "restore-report.md"), encoding="utf-8") as f:
                report = f.read()
            self.assertIn("Flaggenrot-Ä", report)
            self.assertIn("Flaggenspezifikation für Größe A3", report)
            with open(tokens, encoding="utf-8") as f:
                self.assertIn("Flaggenrot-Ä", f.read())


class AsciiLocaleVectorTest(unittest.TestCase):
    def test_read_vector_keeps_non_ascii_ids_classes_and_text(self):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="100mm" viewBox="0 0 100 100">'
               '<style>.Gewässer{fill:#aad3df}</style>'
               '<rect id="Größe-1" class="Gewässer" width="5" height="5"/>'
               '<text id="Beschriftung-ä" style="font-family:Straße Sans;font-size:5px">Müggelsee</text></svg>')
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "map.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
            out = os.path.join(tmp, "vector")
            result = run("read_vector.py", path, "--out", out)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn("→".encode("utf-8"), result.stdout)
            for name in ("vector.json", "vector.md"):
                with open(os.path.join(out, name), encoding="utf-8") as f:
                    text = f.read()
                self.assertIn("Größe-1", text)
                self.assertIn("Straße Sans", text)


class AsciiLocaleVariantsTest(unittest.TestCase):
    def test_variants_prints_its_arrow_to_a_pipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, os.path.join(HERE, "variants.py"), "--write-faded", tmp],
                                    capture_output=True, env=ASCII_ENV)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn("→".encode("utf-8"), result.stdout)
            self.assertEqual(sorted(os.listdir(tmp)), ["close-northwest.jpg", "close-southeast.jpg", "overall.jpg"])


class AsciiLocaleCompareTest(unittest.TestCase):
    def test_compare_variants_prints_its_arrow_to_a_pipe(self):
        # the output path stays ASCII: under the C locale Linux decodes a non-ASCII argv entry with surrogates
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sheet.png")
            Image.new("RGB", (20, 10), "white").save(path)
            out = os.path.join(tmp, "compare.png")
            result = run("compare_variants.py", f"A={path}", f"B={path}", "--box", "0,0,1,1", "--mark", "--out", out)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn("→".encode("utf-8"), result.stdout)
            self.assertTrue(os.path.isfile(out))


@unittest.skipUnless(importlib.util.find_spec("pyproj"), "pyproj not installed")
class AsciiLocaleFrameFitTest(unittest.TestCase):
    def test_frame_fit_reads_a_points_csv_with_umlauts_and_prints_its_arrow(self):
        # the paths stay ASCII (see above); the names inside the CSV and the JSON carry the umlauts
        rows = [("Kap Güllenhagen", 100, 40, -20, 60), ("Mündung Quellsee", 150, 90, 30, 10), ("Landenge Brunnhagen", 60, 120, -60, -20),
                ("Kieselbach", 200, 60, 80, 45)]
        with tempfile.TemporaryDirectory() as tmp:
            path, out = os.path.join(tmp, "points.csv"), os.path.join(tmp, "fit.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write("name,u_mm,v_mm,lon,lat\n" + "".join(",".join(map(str, r)) + "\n" for r in rows))
            result = run("frame_fit.py", "--world", "--world-meridians=0:0:10", "--points", path, "--scale", "30000000", "--json", out)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn("→".encode("utf-8"), result.stdout)
            self.assertIn("Kap Güllenhagen".encode("utf-8"), result.stdout)
            with open(out, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["points"][0]["name"], "Kap Güllenhagen")


@unittest.skipUnless(HAS_CV, "needs opencv")
class AsciiLocaleImageScriptsTest(unittest.TestCase):
    def test_deglare_mosaic_writes_into_a_folder_with_umlauts(self):
        # only the folder has umlauts: under the C locale Linux decodes a non-ASCII argv entry with
        # surrogates, which no print can encode (Windows hands Python proper Unicode argv)
        base, moved = shifted_copies_with_sheen()
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "Größe")
            os.makedirs(folder)
            result, out = run_deglare(base, moved, folder, env=ASCII_ENV)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn("→".encode("utf-8"), result.stdout)
            with open(os.path.join(out, "registration.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["mode"], "deglare")


if __name__ == "__main__":
    unittest.main()
