"""The scripts run where Python's default encoding is not UTF-8, as on Windows before Python 3.15.

The tests run them under an ASCII locale, which is stricter than cp1252: `qgis_run.py env --tokens` on a font family
with an umlaut and `qgis_run.py env` on a GDAL without the PMTiles driver, the warning with an em dash that map_assets writes for a special drawing it cannot read, and the
`datasources.py --check` output (an em dash in the summary, an umlaut in an error that quotes a class name), and
`build_assets.py` (the arrow of its summary, the em dash of the head in the files, an umlaut in a font family and in an error,
the error of a symbol layer of an unknown kind,
the style lines and a field name with an umlaut in the field contract comment of a QML, the MapLibre style and sprite lines:
checked, not checked, nothing to draw, not built, the lines that name what a missing QGIS leaves out, an error of the
validator, a symbol with an umlaut as an image name in sprite.json and in the style), and `frame_gate.py` (the line of a
frame that passes, the refusal that names a control point with an umlaut, its frame.rejected.json, an error line), and
`check_floors.py` (the `floor ok` line with its \u2265, the broken-floor line and the not-checked line with a layer id with an
umlaut, the error lines), and `run_steps.py` (the step line, the floor line and the error line of a layer id with an
umlaut), and `scaffold.py` (the product list of a refusal, the files it writes, a format and a scale not from the brief) and `build_project.py` of the
template sheet-inset (the line of a kanevas that moved, the refusal of a meine-* output, the stage line with a project name with an umlaut, the line of build_assets
with its arrow, the floor line of a layer id with an umlaut; the stage 4 line with a product with an umlaut, the export lines,
export.log with an attribution with a copyright sign and the parameters of a prepare model with an umlaut, the refusals of a legend without its text and of an empty layer; the
stage 4 line without an inset, the errors of a legend, a map and a credit line that do not fit, a rule without its content class;
with --atlas the stage 4 line with its overview and sheets, the export lines of the pages and PNGs, the errors of an overlap
and of a page number that do not fit; the template town-plan: the errors of an index name too wide for its column and of a missing
name field, both with an umlaut; the template atlas: the stage 4 lines and the export lines with a product with an umlaut, the
errors of a neighbour page with its arrow that does not fit its strip and of a missing name field with an umlaut), and the test sheet of its stage 5 (the export lines and testsheet.md with a product with
an umlaut, the not-checked lines of the tools that are missing, the error of a check page that does not fit; the command testsheet.py with a layout and paths with an umlaut: its
lines, the not-checked lines and the refusals), and `check_symbols.py` (the import and wrote lines, a problem line and symbol-check.md
with a symbol name with an umlaut, an output folder with an umlaut, the error line of a library that is no XML) and `greyscale_report.py` (its
merge line with a class name with an umlaut and the suggestion for imhof, the wrote line, the not-checked line of a layer id with an umlaut,
the line of a touches entry that names no symbol, the line of a style that opted out, the error lines), and the error line of a contact sheet that cannot be written, and `tokens_diff.py` (the summary, the lines of a changed, a missing and an
extra variable with their arrow, the proposals as JSON, each with a token path or a project name with an umlaut, the error lines) and
`andruck.py` (the built lines with a commit subject with an umlaut, the lines of a pair with their arrow: changed, identical, sizes
that differ, the wrote line with an output folder with an umlaut, the error lines: a build that failed with a log with an umlaut,
a commit that does not exist, a build that wrote no image, a --share or an image path that leaves the checkout, a link out of it,
a commit that holds a link pointing out, a commit that holds files in the shared folder), and `tutorial.py` (the line of a copied
picture and of one not rendered without QGIS, with a layer id with an umlaut, the error of a folder with an umlaut without a tutorial,
and the error line of a picture that fails to render, with a project name with an umlaut), and `handover.py` (the collection's
lines with a slug and a folder with an umlaut: the author line with its ellipsis and the publish line that quotes source.rights
with an em dash, its metadata.ini and LICENSE; the error line of a project with an umlaut that `qlr` cannot read; `qfield`: the
fonts line with a family and the heading of its README with a project name with an umlaut, the error line of a project it cannot read),
and `web_evidence.py` (its lines and the heading of evidence.md with a project name and a folder with an umlaut, the error line
of a data-sources.yaml it cannot read in such a folder).
Run: python3 -m unittest tests.test_windows_encoding -v   (from the skill folder)

For a Ruby reader: unittest is Minitest; `self.assertIn(a, b)` is `assert_includes b, a`.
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
from qgis_test import SCRIPTS, needs_qgis  # noqa: E402
import make_fixture  # noqa: E402
import qgis_run  # noqa: E402
import test_andruck  # noqa: E402
import test_check_symbols  # noqa: E402
import test_greyscale_report  # noqa: E402
import test_handover  # noqa: E402
import test_tokens_diff  # noqa: E402
import test_web_evidence  # noqa: E402
from test_web_map import first_line  # noqa: E402  (a readline that gives up, so a server that fails to start fails the test)

FIXTURES = os.path.join(HERE, "fixtures")
MINI = os.path.join(FIXTURES, "mini")
ASCII_ENV = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
ASCII_ENV.update(LC_ALL="C", LANG="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")


def run(*argv: str, env: dict = None):
    return subprocess.run([sys.executable, *argv], capture_output=True, env={**ASCII_ENV, **(env or {})})


class AsciiLocaleTest(unittest.TestCase):
    @needs_qgis
    def test_env_reports_a_missing_font_with_an_umlaut(self):
        family = "Nofont Grotesk Ä"
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"typography": {"label": {"$type": "typography", "$value": {"fontFamily": [family, "sans-serif"]}}}},
                          f, ensure_ascii=False)
            result = run(os.path.join(SCRIPTS, "qgis_run.py"), "env", "--tokens", path)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertIn(f"missing font: {family}".encode("utf-8"), result.stdout)

    def test_special_drawing_warning_keeps_its_dash(self):
        # no QGIS needed: map_assets.qgis_xml only writes XML. The chapel drawing is broken, the scale bar's has an umlaut.
        snippet = (
            "import sys\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import map_assets, tokens_io\n"
            "sys.stdout.reconfigure(encoding='utf-8')\n"
            "T = tokens_io.load(sys.argv[2])\n"
            "xml = map_assets.qgis_xml(T, list(tokens_io.groups_with(T.data, 'symbol')), 'ds')\n"
            "print('scale bar written:', 'Scale bar' in xml)\n"
            "print(*T.warnings, sep='\\n')\n")
        with open(os.path.join(FIXTURES, "format-1-0.json"), encoding="utf-8") as f:
            data = json.load(f)
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "symbols"))
            with open(os.path.join(tmp, "symbols", "chapel.svg"), "w", encoding="utf-8") as f:
                f.write("<svg><path")
            with open(os.path.join(tmp, "symbols", "scale-bar.svg"), "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2 1"><title>Größe — Maßstab</title>'
                        '<rect width="2" height="1"/></svg>')
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            result = run("-c", snippet, SCRIPTS, path)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertIn(b"scale bar written: True", result.stdout)
        self.assertIn("symbol.chapel: special drawing symbols/chapel.svg not readable — not in qgis-symbols.xml".encode("utf-8"),
                      result.stdout)

    def test_datasources_check_output_keeps_its_dash_and_umlaut(self):
        script = os.path.join(SCRIPTS, "datasources.py")
        tokens = os.path.join(MINI, "tokens.json")
        with open(os.path.join(MINI, "data-sources.yaml"), encoding="utf-8") as f:
            text = f.read()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "data-sources.yaml")           # the model of the roads layer is a file next to the YAML
            os.makedirs(os.path.join(tmp, "models"))
            shutil.copy(os.path.join(os.path.dirname(HERE), "assets", "models", "prepare_layer.model3"), os.path.join(tmp, "models"))
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            ok = run(script, path, "--tokens", tokens, "--check")
            self.assertEqual(ok.returncode, 0, ok.stderr.decode("utf-8", "replace"))
            self.assertIn(" — 6 layers, 0 errors, 0 warnings".encode("utf-8"), ok.stdout)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace("content: chapel", "content: Kapellenfläche"))
            bad = run(script, path, "--tokens", tokens, "--check")
        self.assertEqual(bad.returncode, 1, bad.stderr.decode("utf-8", "replace"))
        self.assertIn("error: layer sights: content names unknown content class 'Kapellenfläche'".encode("utf-8"), bad.stdout)

    def test_frame_gate_lines_keep_a_point_name_with_an_umlaut(self):
        script = os.path.join(SCRIPTS, "frame_gate.py")
        with tempfile.TemporaryDirectory() as tmp:
            points, out = os.path.join(tmp, "points.csv"), os.path.join(tmp, "frame.json")
            rows = [("Kieselbach", 20, 15), ("Brunnhagen", 270, 20), ("Quellsee", 265, 190), ("M\u00fchle", 25, 185), ("Furt", 150, 100)]
            def write(shift_mm):
                with open(points, "w", encoding="utf-8") as f:
                    f.write("id,x_mm,y_mm,X,Y\n")
                    for name, x, y in rows:
                        off = shift_mm if name == "Furt" else 0
                        f.write(f"{name},{x},{y},{382500 + x * 25 + off * 25},{5873100 + y * 25}\n")
            argv = ["--points", points, "--scale", "1:25000", "--sheet", "297x210", "--out", out]
            write(0)
            good = run(script, *argv)
            self.assertEqual(good.returncode, 0, good.stdout.decode("utf-8", "replace") + good.stderr.decode("utf-8", "replace"))
            self.assertIn(f"{out}: scale 1:25000, rotation 0.000 deg, largest residual 0.000 mm\n".encode("utf-8"), good.stdout)
            # the middle point 6 mm off: the largest residual is about 4.8 mm, on that point; rename it for the umlaut
            write(6)
            with open(points, encoding="utf-8") as f:
                text = f.read()
            with open(points, "w", encoding="utf-8") as f:
                f.write(text.replace("Furt", "F\u00fcrt"))
            bad = run(script, *argv)
            self.assertEqual(bad.returncode, 1, bad.stderr.decode("utf-8", "replace"))
            self.assertIn(" mm is more than 4.0 mm (worst point: F\u00fcrt)\n".encode("utf-8"), bad.stdout)
            self.assertIn(f"{os.path.join(tmp, 'frame.rejected.json')} written, no {out}\n".encode("utf-8"), bad.stdout)
            with open(os.path.join(tmp, "frame.rejected.json"), "rb") as f:
                self.assertIn("F\u00fcrt".encode("utf-8"), f.read())
            wrong = run(script, "--points", points, "--scale", "25000", "--sheet", "297x210", "--out", out)
            self.assertEqual(wrong.returncode, 1)
            self.assertIn(b"error: --scale: '25000' is not a scale like 1:25000\n", wrong.stdout)
            with open(points, "w", encoding="utf-8") as f:
                f.write("id,x_mm,y_mm,X,Y\nF\u00fcrt,1,2,3,nan\n")
            nonfinite = run(script, *argv)
            self.assertEqual(nonfinite.returncode, 1)
            self.assertIn(f"error: {points}, line 2: X and Y must be finite numbers\n".encode("utf-8"), nonfinite.stdout)
            limit = run(script, *argv, "--max-rotation-deg", "nan")
            self.assertEqual(limit.returncode, 2)
            self.assertIn(b"--max-rotation-deg: 'nan' is not a finite number, 0 or more", limit.stderr)

    def test_frame_gate_error_line_keeps_a_file_name_with_an_umlaut(self):
        script = os.path.join(SCRIPTS, "frame_gate.py")
        with tempfile.TemporaryDirectory() as tmp:
            points, out = os.path.join(tmp, "points.csv"), os.path.join(tmp, "Rahmen-\u00fc.json")
            with open(points, "w", encoding="utf-8") as f:
                f.write("id,x_mm,y_mm,X,Y\n" + "".join(f"p{i},{x},{y},{382500 + x * 25},{5873100 + y * 25}\n"
                                                      for i, (x, y) in enumerate([(20, 15), (270, 20), (265, 190), (25, 185)])))
            os.mkdir(out)                                            # a folder where the file should go
            result = run(script, "--points", points, "--scale", "1:25000", "--sheet", "297x210", "--out", out, env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stdout.decode("utf-8", "replace"))
            self.assertTrue(result.stdout.decode("utf-8").startswith(f"error: cannot write {out}: "), result.stdout)       # the OS words the rest
            self.assertNotIn(b"Traceback", result.stderr)


# An argument with an umlaut needs a file system encoding that has one, which the plain C locale lacks; stdout stays ASCII and
# strict, as a Windows console is, so only the script's own reconfigure(encoding="utf-8") lets a line with an umlaut out.
UTF8_ARGS_ENV = {"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PYTHONIOENCODING": "ascii", "PYTHONUTF8": "0"}


class ScaffoldAsciiLocaleTest(unittest.TestCase):
    """scaffold.py and the build script it creates. User data with umlauts comes in through files and, where the line
    quotes an argument, through UTF8_ARGS_ENV."""
    SCRIPT = os.path.join(SCRIPTS, "scaffold.py")
    UMLAUT_PRODUCT = "Gr\u00f6\u00dfenblatt"

    def tokens_with(self, tmp: str, product: str, content_class: str, extra_products: tuple = ()) -> str:
        with open(os.path.join(MINI, "tokens.json"), encoding="utf-8") as f:
            data = json.load(f)
        meta = data["$extensions"]["de.sternprodukt"]
        meta["tailoring"]["brief"]["products"][0]["name"] = product
        meta["tailoring"]["brief"]["products"] += list(extra_products)
        meta["content"][content_class] = meta["content"].pop("chapel")
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        return path

    def scaffold(self, tokens: str, out: str, product: str, name: str = "blatt"):
        return run(self.SCRIPT, "--template", "sheet-inset", "--tokens", tokens, "--product", product, "--name", name, "--out", out,
                   env=UTF8_ARGS_ENV)

    def test_scaffold_lines_and_files_keep_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens = self.tokens_with(tmp, self.UMLAUT_PRODUCT, "Kapellenfl\u00e4che")
            out = os.path.join(tmp, "project")
            lost = self.scaffold(tokens, out, "Poster")
            self.assertEqual(lost.returncode, 1, lost.stderr.decode("utf-8", "replace"))
            self.assertIn("  the products there: 'Gr\u00f6\u00dfenblatt', 'Web'\n".encode("utf-8"), lost.stdout)
            self.assertFalse(os.path.exists(out))
            ok = self.scaffold(tokens, out, self.UMLAUT_PRODUCT)
            self.assertEqual(ok.returncode, 0, ok.stdout.decode("utf-8", "replace") + ok.stderr.decode("utf-8", "replace"))
            self.assertIn(b"wrote data-sources.yaml\n", ok.stdout)
            self.assertIn(f'scaffolded sheet-inset for "{self.UMLAUT_PRODUCT}" into {out}: 15 files\n'.encode("utf-8"), ok.stdout)
            with open(os.path.join(out, "tutorial", "04-layout.md"), "rb") as f:
                self.assertIn(f'the print layout "{self.UMLAUT_PRODUCT}"'.encode("utf-8"), f.read())
            with open(os.path.join(out, "data-sources.yaml"), "rb") as f:
                data_sources = f.read()
            self.assertIn('content: "Kapellenfl\u00e4che"'.encode("utf-8"), data_sources)
            self.assertIn(f'name: "{self.UMLAUT_PRODUCT}"'.encode("utf-8"), data_sources)
            with open(os.path.join(out, "README.md"), "rb") as f:
                self.assertIn(f"# blatt: {self.UMLAUT_PRODUCT}".encode("utf-8"), f.read())
            again = self.scaffold(tokens, out, self.UMLAUT_PRODUCT)
            self.assertEqual(again.returncode, 1)
            self.assertIn(b"error: 15 file(s) exist already, nothing written (scaffold never overwrites):\n", again.stdout)

    def test_the_kept_map_rule_line_keeps_an_umlaut_in_the_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            design = os.path.join(tmp, "Gr\u00f6\u00dfe", "design")
            os.makedirs(design)
            tokens = os.path.join(design, "tokens.json")
            shutil.copy(os.path.join(MINI, "tokens.json"), tokens)
            rule = os.path.join(tmp, "Gr\u00f6\u00dfe", ".claude", "rules", "map-style.md")
            os.makedirs(os.path.dirname(rule))
            with open(rule, "w", encoding="utf-8") as f:
                f.write("my own rule\n")
            result = self.scaffold(tokens, os.path.join(tmp, "Gr\u00f6\u00dfe", "blatt"), "Sheet")
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn(f"kept {rule} (exists)\n".encode("utf-8"), result.stdout)

    def test_the_refusals_of_a_product_keep_its_name(self):
        extra = ({"name": "\u00dcbersicht", "medium": "screen", "format": "A4", "scale": "1:5000"},
                 {"name": "Gr\u00f6\u00dfe", "medium": "print", "scale": "1:5000"},
                 {"name": "Ma\u00dfstab", "medium": "print", "format": "A4", "scale": "zoom 12 to 16"})
        with tempfile.TemporaryDirectory() as tmp:
            tokens = self.tokens_with(tmp, "Blatt", "Kapelle", extra)
            out = os.path.join(tmp, "project")
            for product, line in (("\u00dcbersicht", "error: product '\u00dcbersicht' has medium 'screen'"),
                                  ("Gr\u00f6\u00dfe", "error: product 'Gr\u00f6\u00dfe' has no format"),
                                  ("Ma\u00dfstab", "error: product 'Ma\u00dfstab': scale 'zoom 12 to 16' is not a scale like 1:25000")):
                result = self.scaffold(tokens, out, product)
                self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
                self.assertIn(line.encode("utf-8"), result.stdout, line)
            self.assertFalse(os.path.exists(out))

    def test_the_lines_of_a_format_and_a_scale_not_from_the_brief_keep_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "project")
            result = run(self.SCRIPT, "--template", "sheet-inset", "--tokens", os.path.join(MINI, "tokens.json"), "--product", "Sheet",
                         "--name", "blatt", "--out", out, "--format", "420x297 mm Querformat f\u00fcr", "--scale", "1:10000",
                         env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn('format "420x297 mm Querformat f\u00fcr" from --format, not from the brief: record it as an assumption\n'
                          .encode("utf-8"), result.stdout)
            self.assertIn(b'scale "1:10000" from --scale, not from the brief: record it as an assumption\n', result.stdout)

    def test_the_line_of_a_moved_kanevas_keeps_a_folder_with_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "project")
            self.assertEqual(self.scaffold(os.path.join(MINI, "tokens.json"), out, "Sheet").returncode, 0)
            gone = os.path.join(tmp, "f\u00fcr-kanevas", "scripts")
            result = run(os.path.join(out, "build_project.py"), "--stage", "1", env={**UTF8_ARGS_ENV, "KANEVAS_SCRIPTS": gone})
            self.assertEqual(result.returncode, 3, result.stderr.decode("utf-8", "replace"))
            self.assertEqual(result.stdout, f"kanevas scripts not found at {gone}: set KANEVAS_SCRIPTS to the scripts/ folder of the "
                                            f"installed kanevas\n".encode("utf-8"))

    def test_the_unreadable_tokens_keep_their_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "fehlt-\u00fc.json")
            result = self.scaffold(missing, os.path.join(tmp, "project"), "Blatt")
            self.assertEqual(result.returncode, 2, result.stderr.decode("utf-8", "replace"))
            self.assertIn(f"cannot read {missing}: ".encode("utf-8"), result.stdout)
            broken = os.path.join(tmp, "kaputt-\u00fc.json")
            with open(broken, "w", encoding="utf-8") as f:
                f.write("{")
            result = self.scaffold(broken, os.path.join(tmp, "project"), "Blatt")
            self.assertEqual(result.returncode, 2, result.stderr.decode("utf-8", "replace"))
            self.assertIn(f"cannot read {broken}: ".encode("utf-8"), result.stdout)
            self.assertFalse(os.path.exists(os.path.join(tmp, "project")))

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_stage_lines_keep_a_project_name_and_a_layer_id_with_an_umlaut(self):
        import test_scaffold
        with tempfile.TemporaryDirectory() as tmp:
            def umlauts(out):
                self.edit(out, "data-sources.yaml", lambda text: text.replace("name: Mini", "name: Gr\u00f6\u00dfenblatt"))
            out = test_scaffold.prepare_mini(tmp, umlauts)
            script = os.path.join(out, "build_project.py")
            three = run(script, "--stage", "3", env=UTF8_ARGS_ENV)
            self.assertEqual(three.returncode, 0, three.stdout.decode("utf-8", "replace") + three.stderr.decode("utf-8", "replace"))
            lines = three.stdout.decode("utf-8").splitlines()
            self.assertIn("Gr\u00f6\u00dfenblatt: stage 1, 6 layers, floors hold, crs EPSG:25833, extent from data-sources.yaml", lines)
            self.assertTrue(any(line.startswith("\u2192 ") for line in lines), lines)      # the arrow of build_assets, passed through
            self.assertIn("stage 2: variables, styles, ground and themes print, screen, greyscale (paper unprinted)", lines)
            self.assertIn("else: 1 feature(s) in landcover", lines)
            self.assertIn("labels: 2 layer(s)", lines)
            self.assertEqual(lines[-2:], ["wrote stages/3.png", "wrote mini-sheet.qgz"])
            # error lines that quote data of the user
            self.edit(out, "data-sources.yaml", lambda text: text.replace("id: roads", "id: Stra\u00dfen").replace("prepare: 4\n", "prepare: 9\n"))
            broken = run(script, "--stage", "1", env=UTF8_ARGS_ENV)
            self.assertEqual(broken.returncode, 4, broken.stdout.decode("utf-8", "replace"))
            self.assertIn("floor Stra\u00dfen after prepare: 4 < 9\n".encode("utf-8"), broken.stdout)
            self.edit(out, "data-sources.yaml", lambda text: text.replace("file: mini.gpkg\n    layer: water", "file: fehlt-\u00fc.gpkg\n    layer: water"))
            gone = run(script, "--stage", "1", env=UTF8_ARGS_ENV)
            self.assertEqual(gone.returncode, 1, gone.stdout.decode("utf-8", "replace"))
            self.assertIn("error: layer water: cannot open ".encode("utf-8"), gone.stdout)
            self.assertIn("fehlt-\u00fc.gpkg\n".encode("utf-8"), gone.stdout)
            self.edit(out, "data-sources.yaml", lambda text: "layers: [Gr\u00f6\u00dfe\nname: : :\n")
            yaml_error = run(script, "--stage", "1", env=UTF8_ARGS_ENV)
            self.assertEqual(yaml_error.returncode, 1, yaml_error.stdout.decode("utf-8", "replace"))
            self.assertIn(b"error: cannot read data-sources.yaml: ", yaml_error.stdout)
            self.edit(out, "data-sources.yaml", lambda text: "formatVersion: \"1.0\"\nproject: {name: Gr\u00f6\u00dfe}\nlayers: []\n")
            no_crs = run(script, "--stage", "1", env=UTF8_ARGS_ENV)
            self.assertEqual(no_crs.returncode, 1, no_crs.stdout.decode("utf-8", "replace"))
            self.assertIn(b"error: ", no_crs.stdout)
            self.assertNotIn(b"Traceback", no_crs.stderr)

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_frame_error_lines_and_the_datum_shift_line(self):
        import test_scaffold
        with tempfile.TemporaryDirectory() as tmp:
            out = test_scaffold.prepare_mini(tmp)
            script = os.path.join(out, "build_project.py")
            frame = os.path.join(out, "frame.json")
            for content, line in (("{not json", b"error: cannot read frame.json: "),
                                  ("[1]", b"error: frame.json: not an object (run frame_gate.py again)\n"),
                                  ('{"extent": ["Gr\u00f6\u00dfe", 1, 2, 3], "scale": 25000}', b"error: frame.json: extent must be four numbers (run frame_gate.py again)\n"),
                                  ('{"extent": [1, 2, 3, 4], "scale": "x"}', b"error: frame.json: scale must be a number (run frame_gate.py again)\n")):
                with open(frame, "w", encoding="utf-8") as f:
                    f.write(content)
                result = run(script, "--stage", "1", env=UTF8_ARGS_ENV)
                self.assertEqual(result.returncode, 1, result.stdout.decode("utf-8", "replace"))
                self.assertIn(line, result.stdout)
            os.remove(frame)
            from qgis_test import run_qgis
            code, found, _ = run_qgis('''
import qgis_run
qgis_run.start()
from qgis.core import QgsCoordinateReferenceSystem, QgsDatumTransform
print(len(QgsDatumTransform.operations(QgsCoordinateReferenceSystem("EPSG:25833"), QgsCoordinateReferenceSystem("EPSG:31468"))))
''')
            if code == 0 and int(found.strip().splitlines()[-1]) >= 2:
                self.edit(out, "data-sources.yaml", lambda text: text.replace("  crs: EPSG:25833\n  extent", "  crs: EPSG:31468\n  extent", 1))
                shifted = run(script, "--stage", "1", env=UTF8_ARGS_ENV)
                self.assertEqual(shifted.returncode, 0, shifted.stdout.decode("utf-8", "replace"))
                self.assertIn(b"datum shift EPSG:25833 -> EPSG:31468 pinned\n", shifted.stdout.splitlines(keepends=True))
            self.edit(out, "data-sources.yaml", lambda text: text.replace("scale: 1:25000", 'scale: "Gr\u00f6\u00dfe"'))
            scale = run(script, "--stage", "1", env=UTF8_ARGS_ENV)
            self.assertEqual(scale.returncode, 1, scale.stdout.decode("utf-8", "replace"))
            self.assertIn(b"error: data-sources.yaml: project.scale must be text like 1:25000\n", scale.stdout)
            mine = run(script, "--stage", "1", "--out", "meine-x.qgz", env=UTF8_ARGS_ENV)
            self.assertEqual(mine.returncode, 1)
            self.assertIn(b"error: --out meine-x.qgz: meine-* is your own hand-made project, this build never writes to it\n", mine.stdout)

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_sheet_and_export_lines_keep_a_product_a_class_and_an_attribution_with_an_umlaut(self):
        chapel, credit = "Kapellenfl\u00e4che", "\u00a9 Vermessungsamt Gr\u00f6\u00dfenhain"
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "project")
            os.makedirs(os.path.join(out, "design"))
            tokens = self.tokens_with(os.path.join(out, "design"), self.UMLAUT_PRODUCT, chapel)
            shutil.copytree(os.path.join(MINI, "symbols"), os.path.join(out, "design", "symbols"))
            made = self.scaffold(tokens, out, self.UMLAUT_PRODUCT, "blatt")
            self.assertEqual(made.returncode, 0, made.stdout.decode("utf-8", "replace"))
            shutil.copy(os.path.join(MINI, "data-sources.yaml"), os.path.join(out, "data-sources.yaml"))
            self.edit(out, "data-sources.yaml", lambda text: text.replace("content: chapel", f"content: {chapel}").replace(
                "''track'')'", "''track'', ''Stra\u00dfe'')'").replace(          # a FILTER of the roads model with an umlaut
                "attribution: Synthetic test data from the carnot repository\n    resampling: none\n    fetch: echo placeholder, never run - tests/make_fixture.py writes mini.gpkg\n    prepare: echo placeholder, never run - the synthetic data is written ready\n    floor:\n      fetch: 1",
                f"attribution: {credit}\n    resampling: none\n    fetch: echo placeholder, never run - tests/make_fixture.py writes mini.gpkg\n    prepare: echo placeholder, never run - the synthetic data is written ready\n    floor:\n      fetch: 1"))
            make_fixture.make(out)
            script = os.path.join(out, "build_project.py")
            five = run(script, "--stage", "5", env=UTF8_ARGS_ENV)
            self.assertEqual(five.returncode, 0, five.stdout.decode("utf-8", "replace") + five.stderr.decode("utf-8", "replace"))
            lines = five.stdout.decode("utf-8").splitlines()
            self.assertIn(f"stage 4: layout {self.UMLAUT_PRODUCT} (A4 landscape, 297 x 210 mm), 7 legend entries, inset 1:200000", lines)
            first = lines.index("wrote export/blatt.pdf")
            self.assertEqual(lines[first:first + 3], ["wrote export/blatt.pdf", "wrote export/blatt.png (150 dpi)", "wrote export/testsheet.pdf (3 pages)"])
            self.assertRegex(lines[first + 3], r"^wrote export/testsheet\.md \(\d+ checked, 0 failed, \d+ not checked\)$")
            self.assertEqual(lines[-3:], ["wrote export/export.log", "wrote stages/5.png", "wrote blatt.qgz"])
            with open(os.path.join(out, "export", "testsheet.md"), "rb") as f:                # the note names the product, umlauts and all
                self.assertIn(f"# Test sheet: {self.UMLAUT_PRODUCT}\n\n- product: {self.UMLAUT_PRODUCT}\n".encode("utf-8"), f.read())
            with open(os.path.join(out, "export", "export.log"), "rb") as f:
                log = f.read()
            self.assertIn(f"layer sights\n  licence: CC0-1.0\n  attribution: {credit}\n".encode("utf-8"), log)
            self.assertIn("  use: any\n  prepare: model models/prepare_layer.model3 ".encode("utf-8"), log)
            self.assertIn('"FILTER": "\\"class\\" IN (\'road\', \'track\', \'Stra\u00dfe\')"'.encode("utf-8"), log)      # the umlaut stays an umlaut, as UTF-8
            # an empty layer stops the export with its id (ids are ASCII: the styles are files of that name)
            self.edit(out, "data-sources.yaml", lambda text: text.replace("  - id: roads", "  - id: leere-felder\n    file: mini.gpkg\n"
                      "    layer: empty\n    geometry: polygon\n    fields:\n      name: String\n    crs: EPSG:25833\n    licence: CC0-1.0\n"
                      "    attribution: Synthetic test data from the carnot repository\n    resampling: none\n    fetch: echo placeholder\n"
                      "    prepare: echo placeholder\n    floor:\n      fetch: 0\n      prepare: 0\n    content: water\n\n  - id: roads", 1))
            empty = run(script, "--stage", "5", env=UTF8_ARGS_ENV)
            self.assertEqual(empty.returncode, 1, empty.stdout.decode("utf-8", "replace") + empty.stderr.decode("utf-8", "replace"))
            self.assertIn("error: layer leere-felder: no features\n".encode("utf-8"), empty.stdout)
            # a class the map draws without its legend text
            def no_legend(folder):
                with open(tokens, encoding="utf-8") as f:
                    data = json.load(f)
                del data["$extensions"]["de.sternprodukt"]["content"][chapel]["legend"]
                with open(tokens, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
            no_legend(out)
            four = run(script, "--stage", "4", env=UTF8_ARGS_ENV)
            self.assertEqual(four.returncode, 1, four.stdout.decode("utf-8", "replace") + four.stderr.decode("utf-8", "replace"))
            self.assertIn(f"error: legend: layer sights: class {chapel} is drawn but has no legend text "
                          f"(content.{chapel}.legend of the tokens)\n".encode("utf-8"), four.stdout)

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_stage_4_line_without_an_inset_and_the_refusals_of_the_sheet(self):
        import test_scaffold
        umlaut_text = "Kapelle am W\u00e4ldchen"

        def tokens_of(out):
            return os.path.join(out, "design", "tokens.json")

        def edit_tokens(out, change):
            with open(tokens_of(out), encoding="utf-8") as f:
                data = json.load(f)
            change(data["$extensions"]["de.sternprodukt"])
            with open(tokens_of(out), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)

        def stage4(prepare):
            """A fresh mini project that `prepare` changes, built to stage 4 → (exit code, stdout lines)."""
            with tempfile.TemporaryDirectory() as tmp:
                out = test_scaffold.prepare_mini(tmp, prepare)
                self.edit(out, "build_project.py", lambda text: text.replace('PRODUCT = "Sheet"', f'PRODUCT = "{self.UMLAUT_PRODUCT}"'))
                result = run(os.path.join(out, "build_project.py"), "--stage", "4", env=UTF8_ARGS_ENV)
                self.assertNotIn(b"Traceback", result.stderr)
                return result.returncode, result.stdout.decode("utf-8").splitlines()

        code, lines = stage4(lambda out: edit_tokens(out, lambda meta: meta.pop("inset")))
        self.assertEqual(code, 0, lines)
        self.assertIn(f"stage 4: layout {self.UMLAUT_PRODUCT} (A4 landscape, 297 x 210 mm), 7 legend entries, "
                      "no inset (the tokens have no inset rule)", lines)
        # a drawn rule without its content class: the message quotes the legend text of the tokens
        def no_class(out):
            edit_tokens(out, lambda meta: meta["content"]["chapel"].update(legend=umlaut_text))
            self.edit(out, "build_project.py", lambda text: text.replace(
                "    T = b.T\n    rule = ext(T.data)", "    for rule in b.layers['sights'].renderer().rootRule().children():\n"
                "        rule.setDescription('')\n    T = b.T\n    rule = ext(T.data)", 1))
        code, lines = stage4(no_class)
        self.assertEqual(code, 1, lines)
        self.assertIn(f"error: legend: layer sights: the rule {umlaut_text!r} is drawn but names no content class", lines)
        # the legend, the map and the credit line do not fit
        code, lines = stage4(lambda out: self.edit(out, "build_project.py", lambda text: text.replace("BAND_MM = 25 ", "BAND_MM = 8 ", 1)))
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(line.startswith("error: the legend does not fit: 7 entries need ") for line in lines), lines)
        code, lines = stage4(lambda out: self.edit(out, "data-sources.yaml", lambda text: text.replace("scale: 1:25000", "scale: 1:10000")))
        self.assertEqual(code, 1, lines)
        self.assertIn("error: the map is 600.0 x 400.0 mm at 1:10000 and does not fit the page of 297 x 210 mm at (10, 10) mm: "
                      "make the extent smaller or the sheet larger", lines)
        code, lines = stage4(lambda out: self.edit(out, "data-sources.yaml", lambda text: text.replace(
            "attribution: Synthetic test data from the carnot repository", "attribution: \u00a9 " + "Vermessungsamt Gr\u00f6\u00dfenhain " * 12)))
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(line.startswith("error: the credit line does not fit: it needs ") for line in lines), lines)

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_test_sheet_lines_name_the_tools_that_are_missing_and_what_does_not_fit(self):
        import test_scaffold
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as empty:
            out = test_scaffold.prepare_mini(tmp)
            script = os.path.join(out, "build_project.py")
            bare = run(script, "--stage", "5", env={**UTF8_ARGS_ENV, "PATH": empty})              # no mutool, gs, pdftoppm, pdffonts, git
            self.assertEqual(bare.returncode, 0, bare.stdout.decode("utf-8", "replace") + bare.stderr.decode("utf-8", "replace"))
            lines = bare.stdout.decode("utf-8").splitlines()
            first = lines.index("wrote export/testsheet.pdf (3 pages)")
            self.assertEqual(lines[first:first + 6], [
                "wrote export/testsheet.pdf (3 pages)", "wrote export/testsheet.md (1 checked, 0 failed, 4 not checked)",
                "testsheet: not checked: control bar and line widths in the PDF (mutool missing)",
                "testsheet: not checked: no embedded font on the product page (pdffonts missing)",
                "testsheet: not checked: printer greys (gs missing)", "testsheet: not checked: printer greys (pdftoppm missing)"])
            with open(os.path.join(out, "export", "testsheet.md"), "rb") as f:
                self.assertIn(b"- not checked: printer greys (gs missing)\n", f.read())
            # a palette that does not fit the check page: the error quotes the page height, the names with umlauts are in the file
            path = os.path.join(out, "design", "tokens.json")
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            for number in range(90):
                data["palette"][f"Wiese-Gr\u00fcn-{number}"] = data["palette"]["water"]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            crowded = run(script, "--stage", "5", env=UTF8_ARGS_ENV)
            self.assertEqual(crowded.returncode, 1, crowded.stdout.decode("utf-8", "replace") + crowded.stderr.decode("utf-8", "replace"))
            self.assertTrue(any(line.startswith("error: the test sheet does not fit the page: the check page needs ")
                                and line.endswith(" mm of 210 mm") for line in crowded.stdout.decode("utf-8").splitlines()), crowded.stdout)
            self.assertNotIn(b"Traceback", crowded.stderr)
            self.assertFalse(os.path.exists(os.path.join(out, "export", "testsheet.md")))        # no report beside a refusal

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_testsheet_command_keeps_a_layout_and_a_path_with_an_umlaut(self):
        import test_scaffold
        script = os.path.join(SCRIPTS, "testsheet.py")
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as empty:
            out = test_scaffold.prepare_mini(tmp, lambda folder: self.edit(
                folder, "build_project.py", lambda text: text.replace('PRODUCT = "Sheet"', f'PRODUCT = "{self.UMLAUT_PRODUCT}"')))
            four = run(os.path.join(out, "build_project.py"), "--stage", "4", env=UTF8_ARGS_ENV)
            self.assertEqual(four.returncode, 0, four.stdout.decode("utf-8", "replace") + four.stderr.decode("utf-8", "replace"))
            project, tokens = os.path.join(out, "mini-sheet.qgz"), os.path.join(out, "design", "tokens.json")
            sheet = os.path.join(tmp, "Pr\u00fcfb\u00f6gen", "testsheet.pdf")                          # an output folder with umlauts
            done = run(script, project, "--layout", self.UMLAUT_PRODUCT, "--tokens", tokens, "--out", sheet,
                       env={**UTF8_ARGS_ENV, "PATH": empty})                                        # no tools: the not-checked lines too
            self.assertEqual(done.returncode, 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace"))
            self.assertEqual(done.stdout.decode("utf-8").splitlines(), [
                f"wrote {sheet} (3 pages)", f"wrote {os.path.splitext(sheet)[0]}.md (1 checked, 0 failed, 4 not checked)",
                "testsheet: not checked: control bar and line widths in the PDF (mutool missing)",
                "testsheet: not checked: no embedded font on the product page (pdffonts missing)",
                "testsheet: not checked: printer greys (gs missing)", "testsheet: not checked: printer greys (pdftoppm missing)"])
            with open(os.path.splitext(sheet)[0] + ".md", "rb") as f:
                self.assertIn(f"# Test sheet: {self.UMLAUT_PRODUCT}\n\n- product: {self.UMLAUT_PRODUCT}\n".encode("utf-8"), f.read())
            # the refusals quote the layout and the path of the user
            gone = run(script, project, "--layout", "Gr\u00f6\u00dfe-fehlt", "--tokens", tokens, "--out", sheet, env=UTF8_ARGS_ENV)
            self.assertEqual((gone.returncode, gone.stdout.decode("utf-8").splitlines()), (1, ["error: no layout Gr\u00f6\u00dfe-fehlt"]))
            nothing = os.path.join(tmp, "fehlt-\u00fc.json")
            no_tokens = run(script, project, "--layout", self.UMLAUT_PRODUCT, "--tokens", nothing, env=UTF8_ARGS_ENV)
            self.assertEqual(no_tokens.returncode, 1)
            self.assertTrue(no_tokens.stdout.decode("utf-8").startswith(f"error: cannot read {nothing}: "), no_tokens.stdout)
            no_project = os.path.join(tmp, "fehlt-\u00f6.qgz")
            missing = run(script, no_project, "--layout", self.UMLAUT_PRODUCT, "--tokens", tokens, env=UTF8_ARGS_ENV)
            self.assertEqual((missing.returncode, missing.stdout.decode("utf-8").splitlines()), (1, [f"error: cannot read {no_project}"]))
            self.assertNotIn(b"Traceback", gone.stderr + no_tokens.stderr + missing.stderr)

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_atlas_lines_and_refusals_keep_a_product_with_an_umlaut(self):
        import test_scaffold

        def atlas(stage, prepare=None, scale="1:10000"):
            """A fresh mini project at `scale`, its product renamed, that `prepare` changes, built with --atlas → (exit code, lines)."""
            with tempfile.TemporaryDirectory() as tmp:
                def both(out):
                    self.edit(out, "data-sources.yaml", lambda text: text.replace("scale: 1:25000", f"scale: {scale}"))
                    self.edit(out, "build_project.py", lambda text: text.replace('PRODUCT = "Sheet"', f'PRODUCT = "{self.UMLAUT_PRODUCT}"'))
                    if prepare:
                        prepare(out)
                out = test_scaffold.prepare_mini(tmp, both)
                result = run(os.path.join(out, "build_project.py"), "--stage", str(stage), "--atlas", env=UTF8_ARGS_ENV)
                self.assertNotIn(b"Traceback", result.stderr)
                return result.returncode, result.stdout.decode("utf-8").splitlines()

        code, lines = atlas(5)
        self.assertEqual(code, 0, lines)
        self.assertIn(f"stage 4: layout {self.UMLAUT_PRODUCT} (A4 landscape, 297 x 210 mm), 7 legend entries, overview 1:250000, "
                      "atlas of 9 sheets (3 x 3, overlap 10 mm)", lines)
        first = lines.index("wrote export/mini-sheet.pdf (9 pages)")
        self.assertEqual(lines[first:first + 3], ["wrote export/mini-sheet.pdf (9 pages)", "wrote export/mini-sheet.png to mini-sheet_9.png (150 dpi)",
                                                  "wrote export/testsheet.pdf (3 pages)"])
        self.assertEqual(lines[-3:], ["wrote export/export.log", "wrote stages/5.png to 5_9.png", "wrote mini-sheet.qgz"])
        code, lines = atlas(5, scale="1:50000")                          # the whole extent on one sheet: the singular
        self.assertEqual(code, 0, lines)
        self.assertTrue(any(line.startswith(f"stage 4: layout {self.UMLAUT_PRODUCT} ")
                            and line.endswith(", atlas of 1 sheet (1 x 1, overlap 10 mm)") for line in lines), lines)
        self.assertIn("wrote export/mini-sheet.pdf (1 page)", lines)

        def no_inset(out):
            path = os.path.join(out, "design", "tokens.json")
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            del data["$extensions"]["de.sternprodukt"]["inset"]
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        code, lines = atlas(4, no_inset)
        self.assertEqual(code, 0, lines)
        self.assertIn(f"stage 4: layout {self.UMLAUT_PRODUCT} (A4 landscape, 297 x 210 mm), 7 legend entries, "
                      "no overview (the tokens have no inset rule), atlas of 9 sheets (3 x 3, overlap 10 mm)", lines)
        code, lines = atlas(4, lambda out: self.edit(out, "build_project.py", lambda text: text.replace("OVERLAP_MM = 10 ", "OVERLAP_MM = 200 ", 1)))
        self.assertEqual(code, 1, lines)
        self.assertIn("error: the overlap of 200 mm leaves no step on a sheet of 240 x 160 mm: give an overlap of at least 0 and "
                      "less than the sheet", lines)
        code, lines = atlas(4, lambda out: self.edit(out, "build_project.py", lambda text: text.replace("MARGIN_MM = 10\n", "MARGIN_MM = 4\n", 1)))
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(line.startswith("error: the page number does not fit the page of 297 x 210 mm at (") for line in lines), lines)

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_town_plan_errors_keep_an_index_name_and_a_name_field_with_an_umlaut(self):
        import test_scaffold

        def stage4(prepare):
            """A fresh mini town plan that `prepare` changes, built to stage 4 → (exit code, stdout lines)."""
            with tempfile.TemporaryDirectory() as tmp:
                out = test_scaffold.prepare_mini(tmp, prepare, template="town-plan")
                result = run(os.path.join(out, "build_project.py"), "--stage", "4", env=UTF8_ARGS_ENV)
                self.assertNotIn(b"Traceback", result.stderr)
                return result.returncode, result.stdout.decode("utf-8").splitlines()

        # 40 columns of 3 mm: the first name of the index, \u00c4hrenweg, is wider than its column
        code, lines = stage4(lambda out: self.edit(out, "build_project.py", lambda text: text.replace("INDEX_COLUMNS = 3 ", "INDEX_COLUMNS = 40 ", 1)))
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(line.startswith("error: the index name '\u00c4hrenweg' is ") and " mm wider than a column of " in line
                            for line in lines), lines)

        def field(text):          # the streets name their labels by a field the GeoPackage does not have
            head, mark, streets = text.partition("  - id: streets\n")
            streets = streets.replace("      name: String\n", "      name: String\n      Stra\u00dfenname: String\n", 1)
            return head + mark + streets.replace("field: name", "field: Stra\u00dfenname", 1)
        code, lines = stage4(lambda out: self.edit(out, "data-sources.yaml", field))
        self.assertEqual(code, 1, lines)
        self.assertIn("error: index: layer streets has no field Stra\u00dfenname (labels.field in data-sources.yaml)", lines)

    @needs_qgis
    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_atlas_template_lines_and_errors_keep_a_product_an_arrow_and_a_name_field_with_an_umlaut(self):
        import test_scaffold

        def atlas(stage, prepare=None):
            """A fresh mini atlas at 1:12500, its product renamed, that `prepare` changes, built to `stage` → (exit code, lines)."""
            with tempfile.TemporaryDirectory() as tmp:
                def both(out):
                    self.edit(out, "data-sources.yaml", lambda text: text.replace("scale: 1:25000", "scale: 1:12500"))
                    self.edit(out, "build_project.py", lambda text: text.replace('PRODUCT = "Sheet"', f'PRODUCT = "{self.UMLAUT_PRODUCT}"'))
                    if prepare:
                        prepare(out)
                out = test_scaffold.prepare_mini(tmp, both, template="atlas")
                result = run(os.path.join(out, "build_project.py"), "--stage", str(stage), env=UTF8_ARGS_ENV)
                self.assertNotIn(b"Traceback", result.stderr)
                return result.returncode, result.stdout.decode("utf-8").splitlines()

        product = self.UMLAUT_PRODUCT
        code, lines = atlas(5)
        self.assertEqual(code, 0, lines)
        self.assertIn("stage 4: atlas of 6 sheets (2 x 3), overview, register 7 names (1 feature without a name)", lines)
        self.assertTrue(any(line.startswith(f"layouts: {product} overview (1:27000); {product} (A4 landscape, ")
                            and line.endswith(f"; {product} index (1 page)") for line in lines), lines)
        self.assertIn("wrote export/mini-sheet-sheets.pdf (6 pages)", lines)
        self.assertTrue("wrote export/mini-sheet.pdf (8 pages: overview, 6 sheets, index)" in lines
                        or "not checked: pdfunite missing, three PDFs written" in lines, lines)
        code, lines = atlas(4, lambda out: self.edit(out, "build_project.py", lambda text: text.replace("NEIGHBOUR_MM = 8 ", "NEIGHBOUR_MM = 2 ", 1)))
        self.assertEqual(code, 1, lines)
        self.assertTrue(any(line.startswith("error: the neighbour page '↑ 6' needs ") and line.endswith(": give NEIGHBOUR_MM more")
                            for line in lines), lines)

        def field(text):          # the streets name their labels by a field the GeoPackage does not have
            head, mark, streets = text.partition("  - id: streets\n")
            streets = streets.replace("      name: String\n", "      name: String\n      Straßenname: String\n", 1)
            return head + mark + streets.replace("field: name", "field: Straßenname", 1)
        code, lines = atlas(4, lambda out: self.edit(out, "data-sources.yaml", field))
        self.assertEqual(code, 1, lines)
        self.assertIn("error: register: layer streets has no field Straßenname (labels.field in data-sources.yaml)", lines)

    @staticmethod
    def edit(folder: str, name: str, change) -> None:
        path = os.path.join(folder, name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(change(text))


class WebMapAsciiLocaleTest(unittest.TestCase):
    """The template web-map: scaffold.py's lines for it (also the refusal of a scale that is no zoom range), build_tiles.py (the arrow,
    a missing field, the line of a layer whose lines are joined, the warning of an empty layer, the refusal of a project name and of
    a --zoom argument), build_glyphs.py (the ranges and fonts lines, a licence copied or not found, a missing font, no builder) and
    serve.py. A product, a field, a layer id, a folder and a font with an umlaut come in through files and, where the line quotes an
    argument, through UTF8_ARGS_ENV. Some lines are ASCII by nature and are covered only for being printed at all: the font name
    of the licence lines (a real font is needed, and DejaVu Sans has no umlaut) and `PMTiles driver missing: …` of qgis_run.py env
    (a fixed text)."""
    PRODUCT = "Gr\u00f6\u00dfenkarte"

    def project(self, tmp: str, product: str = "Web") -> str:
        with open(os.path.join(MINI, "tokens.json"), encoding="utf-8") as f:
            data = json.load(f)
        data["$extensions"]["de.sternprodukt"]["tailoring"]["brief"]["products"][1]["name"] = product
        tokens = os.path.join(tmp, "tokens.json")
        with open(tokens, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        shutil.copytree(os.path.join(MINI, "symbols"), os.path.join(tmp, "symbols"))
        out = os.path.join(tmp, "project")
        result = run(os.path.join(SCRIPTS, "scaffold.py"), "--template", "web-map", "--tokens", tokens, "--product", product, "--name", "karte",
                     "--out", out, env=UTF8_ARGS_ENV)
        self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
        self.assertIn(f'scaffolded web-map for "{product}" into {out}: 11 files\n'.encode("utf-8"), result.stdout)
        self.assertIn(b"wrote vendor/fetch.sh\n", result.stdout)
        shutil.copy(os.path.join(MINI, "data-sources.yaml"), os.path.join(out, "data-sources.yaml"))
        return out

    def test_the_scaffold_lines_and_the_refusal_of_a_print_product_keep_the_product_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.project(tmp, self.PRODUCT)
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(MINI, "tokens.json"), encoding="utf-8") as f:
                data = json.load(f)
            data["$extensions"]["de.sternprodukt"]["tailoring"]["brief"]["products"][0]["name"] = self.PRODUCT
            tokens = os.path.join(tmp, "tokens.json")
            with open(tokens, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            result = run(os.path.join(SCRIPTS, "scaffold.py"), "--template", "web-map", "--tokens", tokens, "--product", self.PRODUCT,
                         "--name", "karte", "--out", os.path.join(tmp, "project"), env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn(f"error: product '{self.PRODUCT}' has medium 'print': web-map is for a screen product\n".encode("utf-8"), result.stdout)

    @unittest.skipUnless(make_fixture.OSGEO and qgis_run.pmtiles_driver(), "no osgeo with the PMTiles driver")
    def test_build_tiles_lines_keep_their_arrow_and_a_field_with_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.project(tmp)
            make_fixture.make(out)
            script = os.path.join(out, "build_tiles.py")
            ok = subprocess.run([sys.executable, script, "--data-sources", "data-sources.yaml", "--out", "tiles", "--engine", "gdal"], capture_output=True,
                                cwd=out, env={**ASCII_ENV, "PROJ_DEBUG": "0"})
            self.assertEqual(ok.returncode, 0, ok.stdout.decode("utf-8", "replace") + ok.stderr.decode("utf-8", "replace"))
            self.assertIn(f"\u2192 tiles{os.sep}Mini.pmtiles: 6 layers, zoom 12 to 16 (gdal)\n".encode("utf-8"), ok.stdout)
            with open(os.path.join(out, "data-sources.yaml"), encoding="utf-8") as f:
                text = f.read()
            with open(os.path.join(out, "data-sources.yaml"), "w", encoding="utf-8") as f:
                f.write(text.replace("      kind: String\n", "      kind: String\n      Gr\u00f6\u00dfe: String\n", 1))
            bad = subprocess.run([sys.executable, script, "--data-sources", "data-sources.yaml", "--out", "tiles", "--engine", "gdal"], capture_output=True,
                                 cwd=out, env={**ASCII_ENV, "PROJ_DEBUG": "0"})
            self.assertEqual(bad.returncode, 1, bad.stderr.decode("utf-8", "replace"))
            self.assertIn("has no field 'Gr\u00f6\u00dfe' (the fields of data-sources.yaml are the contract)\n".encode("utf-8"), bad.stdout)
            with open(script, "r+", encoding="utf-8") as f:
                body = f.read()
                f.seek(0)
                f.truncate()
                f.write(body.replace('PRODUCT_ZOOM = "zoom 12 to 16"', 'PRODUCT_ZOOM = "ohne"'))
            warned = subprocess.run([sys.executable, script, "--data-sources", os.path.join(MINI, "data-sources.yaml"), "--out", "tiles"],
                                    capture_output=True, cwd=out, env={**ASCII_ENV, "PROJ_DEBUG": "0"})
            self.assertIn(b"warning: no zoom range in the product (scale 'ohne'): tiles for zoom 10 to 16\n", warned.stdout)

    @unittest.skipUnless(os.name == "posix", "the fake tool is a shell script")
    def test_build_glyphs_lines_keep_a_font_with_an_umlaut_and_name_the_missing_builder(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.project(tmp)
            with open(os.path.join(tmp, "tokens.json"), encoding="utf-8") as f:
                data = json.load(f)
            data["typography"]["place"]["$value"]["fontFamily"] = ["Nofont Gr\u00f6\u00dfe", "sans-serif"]
            data["typography"]["place"]["$value"]["fontWeight"] = 700
            with open(os.path.join(tmp, "tokens.json"), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            bins, fonts = os.path.join(tmp, "bin"), os.path.join(tmp, "fonts")
            os.makedirs(bins)
            os.makedirs(fonts)
            fake = os.path.join(bins, "build_pbf_glyphs")
            with open(fake, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\nexit 0\n")
            os.chmod(fake, 0o755)
            script = os.path.join(out, "build_glyphs.py")
            missing = run(script, "--tokens", os.path.join(tmp, "tokens.json"), "--out", os.path.join(tmp, "glyphs"), "--fonts", fonts,
                          env={"PATH": bins + os.pathsep + os.environ["PATH"]})
            self.assertEqual(missing.returncode, 1, missing.stderr.decode("utf-8", "replace"))
            self.assertIn("missing font: Nofont Gr\u00f6\u00dfe Bold\n".encode("utf-8"), missing.stdout)
            empty = os.path.join(tmp, "empty")
            os.makedirs(empty)
            none = run(script, "--tokens", os.path.join(tmp, "tokens.json"), "--out", os.path.join(tmp, "glyphs"),
                       env={"PATH": empty, "HOME": tmp, "KANEVAS_NO_QGIS": "1"})
            self.assertEqual(none.returncode, 3, none.stderr.decode("utf-8", "replace"))
            self.assertIn(b"no glyph builder: install build_pbf_glyphs (cargo install build_pbf_glyphs) or npx (it runs fontnik); "
                          b"without one the web style has no labels\n", none.stdout)

    def test_the_scaffold_refusal_of_a_zoom_range_keeps_the_product_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(MINI, "tokens.json"), encoding="utf-8") as f:
                data = json.load(f)
            product = data["$extensions"]["de.sternprodukt"]["tailoring"]["brief"]["products"][1]
            product["name"], product["scale"] = self.PRODUCT, "Zoom n\u00e4her"
            tokens = os.path.join(tmp, "tokens.json")
            with open(tokens, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            result = run(os.path.join(SCRIPTS, "scaffold.py"), "--template", "web-map", "--tokens", tokens, "--product", self.PRODUCT,
                         "--name", "karte", "--out", os.path.join(tmp, "project"), env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn(f"error: product '{self.PRODUCT}': scale 'Zoom n\u00e4her' is not a zoom range like 'zoom 12 to 16' "
                          f"(0 to 22, low to high)\n".encode("utf-8"), result.stdout)

    def test_the_build_tiles_refusal_of_a_zoom_argument_keeps_its_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.project(tmp)
            result = run(os.path.join(out, "build_tiles.py"), "--zoom", "Zoom n\u00e4her", "--data-sources", "data-sources.yaml",
                         "--out", "tiles", env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: --zoom 'Zoom n\u00e4her' is not a zoom range like 'zoom 12 to 16' (0 to 22, low to high)\n".encode("utf-8"),
                          result.stdout)
            self.assertFalse(os.path.exists(os.path.join(out, "tiles")))

    @unittest.skipUnless(make_fixture.OSGEO and qgis_run.pmtiles_driver(), "no osgeo with the PMTiles driver")
    def test_build_tiles_lines_of_a_join_an_empty_layer_and_a_bad_name_keep_an_umlaut(self):
        empty = ("\n  - id: leer-\u00e4\n    file: mini.gpkg\n    layer: empty\n    geometry: polygon\n    fields:\n      name: String\n"
                 "    content: water\n")
        with tempfile.TemporaryDirectory() as tmp:
            out = self.project(tmp)
            make_fixture.make(out)
            sources = os.path.join(out, "data-sources.yaml")
            with open(sources, encoding="utf-8") as f:
                text = f.read()
            text = text.replace("  - id: roads\n", "  - id: stra\u00dfen\n").replace(
                "    classes:\n      field: class\n", "    labels:\n      field: class\n      typography: typography.place\n"
                                                      "    classes:\n      field: class\n")
            with open(sources, "w", encoding="utf-8") as f:
                f.write(text + empty)
            argv = [sys.executable, os.path.join(out, "build_tiles.py"), "--data-sources", "data-sources.yaml", "--out", "tiles", "--engine", "gdal"]
            ok = subprocess.run(argv, capture_output=True, cwd=out, env={**ASCII_ENV, "PROJ_DEBUG": "0"})
            self.assertEqual(ok.returncode, 0, ok.stdout.decode("utf-8", "replace") + ok.stderr.decode("utf-8", "replace"))
            self.assertIn("stra\u00dfen: 4 feature(s), 2 after joining the lines\n".encode("utf-8"), ok.stdout)
            self.assertIn("warning: layer leer-\u00e4 has no features: it is not in the tiles\n".encode("utf-8"), ok.stdout)
            with open(sources, "w", encoding="utf-8") as f:
                f.write(text.replace("  name: Mini\n", "  name: Karte/Gr\u00f6\u00dfe\n"))
            bad = subprocess.run(argv, capture_output=True, cwd=out, env={**ASCII_ENV, "PROJ_DEBUG": "0"})
            self.assertEqual(bad.returncode, 1, bad.stderr.decode("utf-8", "replace"))
            self.assertIn("error: project.name 'Karte/Gr\u00f6\u00dfe' must be text without / \\ or : and not start with a dot "
                          "(the archive is named after it)\n".encode("utf-8"), bad.stdout)

    @unittest.skipUnless(make_fixture.OSGEO and qgis_run.tool("tippecanoe"), "no osgeo or no tippecanoe")
    def test_build_tiles_with_tippecanoe_keeps_a_layer_id_with_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.project(tmp)
            make_fixture.make(out)
            sources = os.path.join(out, "data-sources.yaml")
            with open(sources, encoding="utf-8") as f:
                text = f.read()
            with open(sources, "w", encoding="utf-8") as f:
                f.write(text.replace("  - id: roads\n", "  - id: stra\u00dfen\n"))
            ok = subprocess.run([sys.executable, os.path.join(out, "build_tiles.py"), "--data-sources", "data-sources.yaml", "--out", "tiles",
                                 "--engine", "tippecanoe"], capture_output=True, cwd=out, env={**ASCII_ENV, "PROJ_DEBUG": "0"})
            self.assertEqual(ok.returncode, 0, ok.stdout.decode("utf-8", "replace") + ok.stderr.decode("utf-8", "replace"))
            self.assertIn("stra\u00dfen: 4 feature(s)\n".encode("utf-8"), ok.stdout)
            self.assertIn(f"\u2192 tiles{os.sep}Mini.pmtiles: 6 layers, zoom 12 to 16 (tippecanoe)\n".encode("utf-8"), ok.stdout)
            self.assertEqual(sorted(os.listdir(os.path.join(out, "tiles"))), ["Mini.pmtiles"])
            import test_web_map
            self.assertIn("stra\u00dfen", test_web_map.BuildTilesTest.read_archive(os.path.join(out, "tiles", "Mini.pmtiles")))

    @unittest.skipUnless(os.name == "posix", "the fake tool is a shell script")
    def test_build_glyphs_lines_of_the_ranges_the_fonts_and_the_licence_keep_an_umlaut(self):
        import test_web_map
        fonts = test_web_map.dejavu_files()
        if fonts is None:
            self.skipTest("DejaVu Sans not installed (or no fc-list)")
        with tempfile.TemporaryDirectory() as tmp:
            out = self.project(tmp)
            bins, folder, glyphs = os.path.join(tmp, "bin"), os.path.join(tmp, "Schriften-\u00e4"), os.path.join(tmp, "glyphen-\u00fc")
            os.makedirs(bins)
            os.makedirs(folder)
            shutil.copy(fonts["regular"], folder)                   # alone: no licence file next to it
            fake = os.path.join(bins, "build_pbf_glyphs")
            with open(fake, "w", encoding="utf-8") as f:
                f.write('#!/bin/sh\nmkdir -p "$2/Made" && echo x > "$2/Made/0-255.pbf" && echo x > "$2/Made/256-511.pbf"\n')
            os.chmod(fake, 0o755)
            result = run(os.path.join(out, "build_glyphs.py"), "--tokens", os.path.join(tmp, "tokens.json"), "--out", glyphs, "--fonts", folder,
                         env={**UTF8_ARGS_ENV, "PATH": bins + os.pathsep + os.environ["PATH"]})
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn("glyphen-\u00fc/DejaVu Sans Regular: 2 ranges\n".encode("utf-8"), result.stdout)
            self.assertIn(b"not checked: licence of DejaVu Sans Regular (not found next to the font file)\n", result.stdout)
            self.assertIn(f"\u2192 {glyphs}: 1 font(s)\n".encode("utf-8"), result.stdout)
            with open(os.path.join(folder, "OFL.txt"), "w", encoding="utf-8") as f:     # now the copy path, from a folder with an umlaut
                f.write("SIL Open Font License 1.1\n")
            copied = run(os.path.join(out, "build_glyphs.py"), "--tokens", os.path.join(tmp, "tokens.json"), "--out", glyphs, "--fonts", folder,
                         env={**UTF8_ARGS_ENV, "PATH": bins + os.pathsep + os.environ["PATH"]})
            self.assertEqual(copied.returncode, 0, copied.stdout.decode("utf-8", "replace") + copied.stderr.decode("utf-8", "replace"))
            self.assertIn(f"glyphen-\u00fc/DejaVu Sans Regular: licence OFL.txt (from {folder})\n".encode("utf-8"), copied.stdout)

    @needs_qgis
    def test_env_names_a_missing_pmtiles_driver(self):
        # this machine's GDAL has the driver: the snippet hides it from qgis_run.py, which then runs as a script (its __main__)
        snippet = ("import runpy, sys\nfrom osgeo import ogr\nfound = ogr.GetDriverByName\n"
                   "ogr.GetDriverByName = lambda name: None if name == 'PMTiles' else found(name)\n"
                   "sys.argv = [sys.argv[1], 'env', '--here']\nrunpy.run_path(sys.argv[0], run_name='__main__')\n")
        result = run("-c", snippet, os.path.join(SCRIPTS, "qgis_run.py"))
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertIn(b"PMTiles driver: no\n", result.stdout)
        self.assertIn(f"  {qgis_run.PMTILES_MISSING}\n".encode("utf-8"), result.stdout)

    def test_serve_says_where_it_listens_and_what_it_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(os.path.join(MINI, "..", "..", "..", "templates", "web-map", "serve.py"), tmp)
            script = os.path.join(tmp, "serve.py")
            process = subprocess.Popen([sys.executable, script, "0"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=ASCII_ENV)
            try:
                line = first_line(process)
            finally:
                process.terminate()
                process.communicate(timeout=10)
            self.assertRegex(line.decode("ascii"), r"^serving .+ at http://127\.0\.0\.1:\d+/ \(Ctrl-C stops it\)\n$")
            bad = run(script, "\u00fcber", env=UTF8_ARGS_ENV)
            self.assertEqual(bad.returncode, 2)
            self.assertIn(b"usage: serve.py [port]   (a port from 0 to 65535, not '\xc3\xbcber')\n", bad.stdout)


class CheckFloorsAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "check_floors.py")

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_floor_lines_keep_their_greater_equal_sign_and_an_umlaut_in_the_id(self):
        import yaml
        with tempfile.TemporaryDirectory() as tmp:
            make_fixture.make(tmp)
            with open(os.path.join(MINI, "data-sources.yaml"), encoding="utf-8") as f:
                ds = yaml.safe_load(f)
            water = next(entry for entry in ds["layers"] if entry["id"] == "water")
            water["id"] = "Gew\u00e4sser"
            roads = next(entry for entry in ds["layers"] if entry["id"] == "roads")
            roads["floor"]["prepare"] = 9
            del next(entry for entry in ds["layers"] if entry["id"] == "places")["floor"]
            path = os.path.join(tmp, "data-sources.yaml")
            with open(path, "w", encoding="utf-8") as f:
                yaml.safe_dump(ds, f, allow_unicode=True)
            result = run(self.SCRIPT, path)
            self.assertEqual(result.returncode, 4, result.stderr.decode("utf-8", "replace"))
            self.assertIn("floor ok: Gew\u00e4sser 2 \u2265 2\n".encode("utf-8"), result.stdout)
            self.assertIn(b"floor roads after prepare: 4 < 9\n", result.stdout)
            self.assertIn(b"floor not checked: places has no floor\n", result.stdout)
            water["file"] = "gone-\u00fc.gpkg"
            with open(path, "w", encoding="utf-8") as f:
                yaml.safe_dump(ds, f, allow_unicode=True)
            bad = run(self.SCRIPT, path)
            self.assertEqual(bad.returncode, 1, bad.stderr.decode("utf-8", "replace"))
            self.assertIn("error: layer Gew\u00e4sser: cannot open ".encode("utf-8"), bad.stdout)
            self.assertIn("gone-\u00fc.gpkg\n".encode("utf-8"), bad.stdout)
            self.assertNotIn(b"Traceback", bad.stderr)
            absent = run(self.SCRIPT, os.path.join(tmp, "absent.yaml"))
            self.assertEqual(absent.returncode, 1, absent.stderr.decode("utf-8", "replace"))
            self.assertIn("error: cannot read ".encode("utf-8"), absent.stdout)


class RunStepsAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "run_steps.py")

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_step_floor_and_error_lines_keep_an_umlaut_and_the_greater_equal_sign(self):
        import yaml
        with tempfile.TemporaryDirectory() as tmp:
            make_fixture.make(tmp)
            with open(os.path.join(MINI, "data-sources.yaml"), encoding="utf-8") as f:
                ds = yaml.safe_load(f)
            water = next(entry for entry in ds["layers"] if entry["id"] == "water")
            water.update({"id": "Gewässer", "prepare": "true"})
            path = os.path.join(tmp, "data-sources.yaml")
            with open(path, "w", encoding="utf-8") as f:
                yaml.safe_dump(ds, f, allow_unicode=True)
            result = run(self.SCRIPT, path, "prepare", "--layer", "Gewässer", env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertEqual(result.stdout, "prepare Gewässer: shell\nfloor ok: Gewässer 2 ≥ 2\n".encode("utf-8"))
            water["prepare"] = "exit 3"
            with open(path, "w", encoding="utf-8") as f:
                yaml.safe_dump(ds, f, allow_unicode=True)
            bad = run(self.SCRIPT, path, "prepare", "--layer", "Gewässer", env=UTF8_ARGS_ENV)
            self.assertEqual(bad.returncode, 1, bad.stderr.decode("utf-8", "replace"))
            self.assertIn("error: layer Gewässer: prepare failed: exit 3\n".encode("utf-8"), bad.stdout)
            self.assertNotIn(b"Traceback", bad.stderr)


class BuildAssetsAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "build_assets.py")

    def mini_with(self, tmp: str, edit) -> str:
        folder = os.path.join(tmp, "project")
        shutil.copytree(MINI, folder)
        path = os.path.join(folder, "tokens.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        edit(data)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        return path

    def test_build_keeps_its_arrow_and_the_dash_of_the_head_and_an_umlaut_in_a_font(self):
        def umlaut_font(data):
            data["typography"]["place"]["$value"]["fontFamily"] = ["Größe Grotesk", "sans-serif"]
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            result = run(self.SCRIPT, self.mini_with(tmp, umlaut_font), "--out", out)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn(f"→ {out}: qgis-symbols.xml".encode("utf-8"), result.stdout)
            for name in ("qgis-symbols.xml", "palette.gpl", "tokens.typ", "fonts.md"):
                with open(os.path.join(out, name), "rb") as f:
                    self.assertIn("generated from tokens.json — do not edit".encode("utf-8"), f.read(), name)
            with open(os.path.join(out, "fonts.md"), "rb") as f:
                self.assertIn("| Größe Grotesk |".encode("utf-8"), f.read())

    def test_refusals_keep_their_umlaut_and_dash(self):
        def legacy(data):
            del data["$extensions"]["de.sternprodukt"]["formatVersion"]
        def umlaut_alias(data):
            data["role"]["text"]["primary"]["$value"] = "{palette.Tinte-Größe}"
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            refused = run(self.SCRIPT, self.mini_with(tmp, legacy), "--out", out)
            self.assertEqual(refused.returncode, 1, refused.stderr.decode("utf-8", "replace"))
            self.assertIn("nothing written".encode("utf-8"), refused.stdout)
            self.assertIn("*Migrating a project*".encode("utf-8"), refused.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            bad = run(self.SCRIPT, self.mini_with(tmp, umlaut_alias), "--out", out)
            self.assertEqual(bad.returncode, 1, bad.stderr.decode("utf-8", "replace"))
            self.assertIn("alias does not resolve: {palette.Tinte-Größe}".encode("utf-8"), bad.stdout)
            self.assertIn("nothing written — 1 errors".encode("utf-8"), bad.stdout)

    def test_the_error_of_a_broken_symbol_keeps_the_umlaut_of_its_kind(self):
        def glow(data):
            data["symbol"]["water"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"][0]["kind"] = "Gl\u00fchen"
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            bad = run(self.SCRIPT, self.mini_with(tmp, glow), "--out", out)
            self.assertEqual(bad.returncode, 1, bad.stderr.decode("utf-8", "replace"))
            self.assertIn("symbol.water: unknown layer kind Gl\u00fchen\n".encode("utf-8"), bad.stdout)
            self.assertFalse(os.path.exists(out))

    @needs_qgis
    def test_styles_are_built_and_reported_in_an_ascii_locale(self):
        # the style lines and the field contract comment (a field with an umlaut in its name) under a Python that is not UTF-8
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "project")
            shutil.copytree(MINI, folder)
            sources = os.path.join(folder, "data-sources.yaml")
            with open(sources, encoding="utf-8") as f:
                text = f.read()
            with open(sources, "w", encoding="utf-8") as f:
                f.write(text.replace("kind: String", "Größe: String").replace("field: kind", "field: Größe"))
            out = os.path.join(tmp, "build")
            result = run(self.SCRIPT, os.path.join(folder, "tokens.json"), "--out", out, "--data-sources", sources)
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn(b"\nstyles/*.qml: 6 layers, 12 files\n", result.stdout)
            self.assertIn(b"\nsprite: 2 images at pixel ratio 1 and 2 (sprite.png, sprite@2x.png)\n", result.stdout)
            self.assertIn(b"\nmaplibre-style.json: valid (MapLibre style spec)\n" if qgis_run.tool("npx") else b"\nnot checked: npx missing\n",
                          result.stdout)
            with open(os.path.join(out, "styles", "landcover.qml"), "rb") as f:
                self.assertIn("<!-- field contract: Größe:String -->".encode("utf-8"), f.read())
            plain = run(self.SCRIPT, os.path.join(folder, "tokens.json"), "--out", os.path.join(tmp, "plain"))
            self.assertIn(b"\nstyles/*.qml: not built, give --data-sources\n", plain.stdout)
            self.assertIn(b"\nmaplibre-style.json: not built, give --data-sources\n", plain.stdout)

    def test_the_lines_that_name_what_a_missing_qgis_or_tool_leaves_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = os.path.join(tmp, "empty")
            os.makedirs(empty)
            tokens, sources = os.path.join(MINI, "tokens.json"), os.path.join(MINI, "data-sources.yaml")
            no_qgis = {"KANEVAS_NO_QGIS": "1"}
            bare = run(self.SCRIPT, tokens, "--out", os.path.join(tmp, "bare"), "--data-sources", sources, env={**no_qgis, "PATH": empty})
            self.assertEqual(bare.returncode, 0, bare.stdout.decode("utf-8", "replace") + bare.stderr.decode("utf-8", "replace"))
            self.assertIn(b"\nnot checked: npx missing\n", bare.stdout)
            self.assertIn(b"\nnot built without QGIS: styles/*.qml, sprite\n", bare.stdout)
            if qgis_run.tool("rsvg-convert"):
                rsvg = run(self.SCRIPT, tokens, "--out", os.path.join(tmp, "rsvg"), env=no_qgis)
                self.assertIn(b"\nsprite: 2 images at pixel ratio 1 and 2 (sprite.png, sprite@2x.png)\n", rsvg.stdout)
                self.assertIn(b"\nnot built without QGIS: styles/*.qml\n", rsvg.stdout)
                self.assertNotIn(b"sprite\n", rsvg.stdout.replace(b"(sprite.png, sprite@2x.png)\n", b""))
                none = run(self.SCRIPT, self.mini_with(tmp, self.without_drawings), "--out", os.path.join(tmp, "none"), env=no_qgis)
                self.assertIn(b"\nsprite: nothing to draw, tokens.json has no pattern and no special symbol\n", none.stdout)

    @unittest.skipUnless(qgis_run.tool("rsvg-convert"), "without a rasteriser the dash and pattern-angle warnings are not printed")
    def test_the_warnings_of_the_web_style_and_sprite_keep_their_dash(self):
        # a special drawing that is missing, no screen zoom rule, and the symbol features the web does not draw
        def awkward(data):
            data["symbol"]["chapel"]["$extensions"]["de.sternprodukt"]["symbol"]["svg"] = "symbols/fehlt.svg"
            del data["$extensions"]["de.sternprodukt"]["screen"]
            water = data["symbol"]["water"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"]
            water.append({"kind": "hatch", "color": "{role.map.road}", "width": 0.2, "angle": 45, "spacing": 1.5})
            data["symbol"]["track"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"][0]["offset"] = 0.3
            data["symbol"]["heath"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"][0]["angle"] = 45
            data["$extensions"]["de.sternprodukt"]["content"]["spot"] = {"label": "Spot", "symbol": "{symbol.spot}", "legend": "Spot"}
            data["symbol"]["spot"] = {"$description": "Spot", "$extensions": {"de.sternprodukt": {"symbol": {
                "form": "point", "group": "Sights", "order": 9, "layers": [
                    {"kind": "marker", "size": 3, "color": "{role.map.road}", "shape": "square", "label": "i"}]}}}}
        with tempfile.TemporaryDirectory() as tmp:
            tokens = self.mini_with(tmp, awkward)
            sources = os.path.join(os.path.dirname(tokens), "data-sources.yaml")
            with open(sources, encoding="utf-8") as f:
                text = f.read()
            with open(sources, "w", encoding="utf-8") as f:
                f.write(text.replace("content: chapel", "content: spot"))
            result = run(self.SCRIPT, tokens, "--out", os.path.join(tmp, "build"), "--data-sources", sources,
                         env={"KANEVAS_NO_QGIS": "1"})
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            lines = result.stdout.splitlines()
            for text in ("symbol.chapel: drawing symbols/fehlt.svg not readable \u2014 not in the sprite",
                         "no zoom rule: fixed px",
                         "symbol.water: a hatch layer is not drawn on the web (use a pattern for hatching)",
                         "symbol.track: a line offset is not drawn on the web",
                         "pattern heath: angle 45 is not drawn on the web (a sprite cell repeats square)",
                         "symbol.spot: marker shape square is drawn as a circle on the web",
                         "symbol.spot: the label 'i' in a marker is not drawn on the web"):
                self.assertIn(f"warning: {text}".encode("utf-8"), lines, text)

    @staticmethod
    def without_drawings(data):
        del data["symbol"]["heath"], data["symbol"]["chapel"]

    @unittest.skipUnless(os.name == "posix", "the wrapper is a shell script")
    def test_the_sprite_line_when_nothing_can_raster_it(self):
        # QGIS is on the machine but not in this Python (as in test_build_assets_qml), and no rsvg-convert on PATH
        with tempfile.TemporaryDirectory() as tmp:
            hide, empty = os.path.join(tmp, "hide"), os.path.join(tmp, "empty")
            os.makedirs(hide)
            os.makedirs(empty)
            with open(os.path.join(hide, "sitecustomize.py"), "w", encoding="utf-8") as f:
                f.write("import sys\nsys.modules['qgis'] = None\n")
            wrapper = os.path.join(tmp, "python-without-qgis")
            with open(wrapper, "w", encoding="utf-8") as f:
                f.write(f'#!/bin/sh\nPYTHONPATH={hide} exec {sys.executable} "$@"\n')
            os.chmod(wrapper, 0o755)
            result = run(self.SCRIPT, os.path.join(MINI, "tokens.json"), "--out", os.path.join(tmp, "build"),
                         env={"KANEVAS_QGIS_PYTHON": wrapper, "PYTHONPATH": hide, "PATH": empty})
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn(b"\nsprite: not built, no rasteriser (QGIS's QtSvg in this Python, or rsvg-convert)\n", result.stdout)

    @unittest.skipUnless(os.name == "posix", "the fake npx is a shell script")
    def test_an_error_of_the_validator_keeps_its_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = os.path.join(tmp, "bin")
            os.makedirs(bin_dir)
            fake = os.path.join(bin_dir, "npx")
            with open(fake, "w", encoding="utf-8") as f:
                f.write('#!/bin/sh\nfor last; do :; done\necho "$last:1: layers[0]: Größe — falsch"\nexit 1\n')
            os.chmod(fake, 0o755)
            out = os.path.join(tmp, "build")
            result = run(self.SCRIPT, os.path.join(MINI, "tokens.json"), "--out", out, "--data-sources", os.path.join(MINI, "data-sources.yaml"),
                         env={"PATH": bin_dir + os.pathsep + os.environ["PATH"]})
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: maplibre-style.json: layers[0]: Größe — falsch".encode("utf-8"), result.stdout.splitlines())
            self.assertFalse(os.path.exists(out))

    @unittest.skipUnless(os.name == "posix", "the fake npx is a shell script")
    def test_the_line_of_an_npx_that_could_not_run_the_validator(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = os.path.join(tmp, "bin")
            os.makedirs(bin_dir)
            fake = os.path.join(bin_dir, "npx")
            with open(fake, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\necho 'npm error network' >&2\nexit 1\n")
            os.chmod(fake, 0o755)
            result = run(self.SCRIPT, os.path.join(MINI, "tokens.json"), "--out", os.path.join(tmp, "build"), "--data-sources",
                         os.path.join(MINI, "data-sources.yaml"), env={"PATH": bin_dir + os.pathsep + os.environ["PATH"]})
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn(b"\nnot checked: npx could not run the validator\n", result.stdout)

    def test_the_error_of_two_images_with_one_name_keeps_the_umlauts(self):
        def collide(data):
            data["symbol"]["Gr\u00f6\u00dfe-x"] = json.loads(json.dumps(data["symbol"]["chapel"]))
            data["symbol"]["Gr\u00f6\u00dfe"] = {"x": json.loads(json.dumps(data["symbol"]["chapel"]))}
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            result = run(self.SCRIPT, self.mini_with(tmp, collide), "--out", out)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: sprite name 'Gr\u00f6\u00dfe-x' is made by symbol.Gr\u00f6\u00dfe-x and symbol.Gr\u00f6\u00dfe.x: rename one of them"
                          .encode("utf-8"), result.stdout.splitlines())
            self.assertFalse(os.path.exists(out))

    def test_the_lines_without_a_glyph_builder_and_without_a_sprite(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = os.path.join(tmp, "empty")
            os.makedirs(empty)
            result = run(self.SCRIPT, os.path.join(MINI, "tokens.json"), "--out", os.path.join(tmp, "build"), "--data-sources",
                         os.path.join(MINI, "data-sources.yaml"), env={"PATH": empty, "HOME": tmp, "USERPROFILE": tmp, "KANEVAS_NO_QGIS": "1"})
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn(b"\nlabels off: no glyph builder\n", result.stdout)
            self.assertIn(b"\nwarning: special chapel: no sprite, drawn as a circle\n", result.stdout)     # no rasteriser either

    @needs_qgis
    def test_an_umlaut_in_a_symbol_name_reaches_sprite_json_and_the_style(self):
        name = "Kapellenhäuschen"
        def rename(data):
            data["symbol"][name] = data["symbol"].pop("chapel")
            data["$extensions"]["de.sternprodukt"]["content"]["chapel"]["symbol"] = "{symbol.%s}" % name
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            tokens = self.mini_with(tmp, rename)
            result = run(self.SCRIPT, tokens, "--out", out, "--data-sources", os.path.join(os.path.dirname(tokens), "data-sources.yaml"))
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            with open(os.path.join(out, "sprite.json"), "rb") as f:
                self.assertIn(f'"{name}"'.encode("utf-8"), f.read())
            with open(os.path.join(out, "maplibre-style.json"), "rb") as f:
                self.assertIn(f'"icon-image": "{name}"'.encode("utf-8"), f.read())

    def test_malformed_tokens_give_their_error_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write("[1, 2]")
            result = run(self.SCRIPT, path, "--out", os.path.join(tmp, "build"))
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn(f"error: {path} is malformed: ".encode("utf-8"), result.stdout)
            self.assertIn(b"nothing written", result.stdout)


class CheckSymbolsAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "check_symbols.py")

    @needs_qgis
    def test_lines_and_report_keep_a_symbol_name_and_a_folder_with_an_umlaut(self):
        def rename(data):
            data["symbol"]["chapel"]["$description"] = "Kapellenh\u00e4uschen"

        with tempfile.TemporaryDirectory() as tmp:
            library, tokens = test_check_symbols.build_library(tmp, edit_tokens=rename)
            out = os.path.join(tmp, "Ausgabe-\u00fc")
            result = run(self.SCRIPT, library, "--tokens", tokens, "--out", out, env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn(b"imported 6 of 6 symbols\n", result.stdout)
            self.assertIn(f"wrote {out}{os.sep}symbol-check.md (6 symbols, 1 problems)\n".encode("utf-8"), result.stdout)
            self.assertIn("symbol: ink 3.5 mm against 4 mm in the token: the drawing does not fill its frame: mini \u00b7 Kapellenh\u00e4uschen\n"
                          .encode("utf-8"), result.stdout)
            self.assertIn(f"wrote {out}{os.sep}symbol-sheet.pdf (1 page)\n".encode("utf-8"), result.stdout)
            with open(os.path.join(out, "symbol-check.md"), encoding="utf-8") as f:
                self.assertIn("| mini \u00b7 Kapellenh\u00e4uschen |", f.read())

    @needs_qgis
    def test_the_error_line_of_a_library_that_cannot_be_read_keeps_its_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = os.path.join(tmp, "Bibliothek-\u00e4.xml")
            with open(library, "w", encoding="utf-8") as f:
                f.write("<qgis_style><symbols>")
            result = run(self.SCRIPT, library, "--tokens", os.path.join(MINI, "tokens.json"), "--out", os.path.join(tmp, "out"), env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: cannot read ".encode("utf-8"), result.stdout)
            self.assertIn("Bibliothek-\u00e4.xml".encode("utf-8"), result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)

    @needs_qgis
    def test_the_line_of_a_sheet_that_cannot_be_written_keeps_its_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            library, tokens = test_check_symbols.build_library(tmp)
            out = os.path.join(tmp, "Ausgabe-\u00fc")
            os.makedirs(os.path.join(out, "symbol-sheet.pdf"))                      # a folder where the PDF should go
            result = run(self.SCRIPT, library, "--tokens", tokens, "--out", out, env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: symbol-sheet.pdf not written: ".encode("utf-8"), result.stdout)
            self.assertIn("Ausgabe-\u00fc".encode("utf-8"), result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)


class GreyscaleReportAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "greyscale_report.py")

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_merge_line_the_suggestion_and_the_wrote_line_keep_a_class_name_with_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            sources, tokens = test_greyscale_report.write_project(tmp, test_greyscale_report.marsh_symbol(), name="M\u00e4rsch")
            out = os.path.join(tmp, "Bericht-\u00fc.md")
            result = run(self.SCRIPT, "--data-sources", sources, "--tokens", tokens, "--out", out, env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn(f"wrote {out} (2 touching pairs, 1 merge in grey)\n".encode("utf-8"), result.stdout)
            self.assertIn('greyscale: water and M\u00e4rsch merge (luma gap 0.00); suggestion for imhof: add "touches": ["M\u00e4rsch"] to symbol.water\n'
                          .encode("utf-8"), result.stdout)
            with open(out, encoding="utf-8") as f:
                self.assertIn('add "touches": ["M\u00e4rsch"]', f.read())

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_not_checked_line_the_touches_error_and_the_opted_out_line_keep_an_umlaut(self):
        import json
        import yaml
        with tempfile.TemporaryDirectory() as tmp:
            sources, tokens = test_greyscale_report.write_project(tmp, test_greyscale_report.marsh_symbol(touches=["Gespenst-\u00e4"]))
            with open(sources, encoding="utf-8") as f:
                ds = yaml.safe_load(f)
            ds["layers"][0]["id"] = "Gew\u00e4sser"
            ds["layers"][0]["crs"] = "EPSG:4326"
            with open(sources, "w", encoding="utf-8") as f:
                yaml.safe_dump(ds, f, allow_unicode=True)
            out = os.path.join(tmp, "Bericht-\u00fc.md")
            result = run(self.SCRIPT, "--data-sources", sources, "--tokens", tokens, "--out", out, env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            self.assertIn("greyscale: not checked: layer Gew\u00e4sser is in EPSG:4326, the project in EPSG:25833\n".encode("utf-8"), result.stdout)
            self.assertIn("greyscale: symbol.marsh: touches 'Gespenst-\u00e4' points at no symbol\n".encode("utf-8"), result.stdout)
            with open(tokens, encoding="utf-8") as f:
                data = json.load(f)
            data["$extensions"]["de.sternprodukt"]["print"] = {"greyscale": False}
            tokens_off = os.path.join(tmp, "Gr\u00fc\u00dfe-aus.json")
            with open(tokens_off, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            off = run(self.SCRIPT, "--data-sources", sources, "--tokens", tokens_off, "--out", out, "--check", env=UTF8_ARGS_ENV)
            self.assertEqual(off.returncode, 0, off.stdout.decode("utf-8", "replace") + off.stderr.decode("utf-8", "replace"))
            self.assertIn(f"greyscale: check off: print.greyscale is false in {tokens_off}\n".encode("utf-8"), off.stdout)
            self.assertNotIn(b"Traceback", result.stderr + off.stderr)

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_error_lines_keep_a_path_with_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            absent = os.path.join(tmp, "fehlt-\u00e4.yaml")
            result = run(self.SCRIPT, "--data-sources", absent, "--tokens", os.path.join(MINI, "tokens.json"), "--out", os.path.join(tmp, "r.md"), env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: cannot read ".encode("utf-8"), result.stdout)
            self.assertIn("fehlt-\u00e4.yaml".encode("utf-8"), result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)

    @unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
    def test_the_error_line_of_a_report_that_cannot_be_written_keeps_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            sources, tokens = test_greyscale_report.write_project(tmp, test_greyscale_report.marsh_symbol())
            out = os.path.join(tmp, "Bericht-\u00fc.md")
            os.mkdir(out)                                            # a folder where the report should go
            result = run(self.SCRIPT, "--data-sources", sources, "--tokens", tokens, "--out", out, env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertTrue(result.stdout.decode("utf-8").startswith(f"error: cannot write {out}: "), result.stdout)       # the OS words the rest
            self.assertNotIn(b"Traceback", result.stderr)


class TokensDiffAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "tokens_diff.py")

    def test_the_lines_the_arrow_and_the_proposals_keep_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            expected = {"tok_role_map_w\u00e4lder": {"token": "role.map.w\u00e4lder", "value": "#8fb8d8", "unit": None},
                        "tok_size_stroke_dick": {"token": "size.stroke.dick", "value": 0.5, "unit": "mm"},
                        "tok_size_type_xs": {"token": "size.type.xs", "value": 8, "unit": "pt"}}
            project = test_tokens_diff.write_qgz(tmp, {"tok_role_map_w\u00e4lder": "#112233", "tok_size_stroke_dick": "0.5",
                                                      "tok_role_map_wiese-\u00fc": "#445566"}, name="K\u00e4rtchen.qgz")
            variables = test_tokens_diff.write_json(tmp, expected, name="Variablen-\u00fc.json")
            result = run(self.SCRIPT, project, "--variables", variables, env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            text = result.stdout.decode("utf-8")
            self.assertIn("tokens_diff: 3 changes in K\u00e4rtchen.qgz\n", text)
            self.assertIn("changed tok_role_map_w\u00e4lder (role.map.w\u00e4lder): #8fb8d8 \u2192 #112233\n", text)
            self.assertIn("missing tok_size_type_xs (size.type.xs): 8pt, not in the project\n", text)
            self.assertIn("extra tok_role_map_wiese-\u00fc: #445566, in the project and not in project-variables.json\n", text)
            self.assertIn('"from": "role.map.w\u00e4lder"', text)
            self.assertIn('"to": "role.map.w\u00e4lder"', text)
            self.assertIn('"reason": "changed in K\u00e4rtchen.qgz"', text)
            self.assertNotIn(b"Traceback", result.stderr)

    def test_the_one_change_the_no_change_and_the_error_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            expected = {"tok_size_stroke_dick": {"token": "size.stroke.dick", "value": 0.5, "unit": "mm"}}
            same = test_tokens_diff.write_qgs(tmp, {"tok_size_stroke_dick": "0.5"}, name="Gr\u00fc\u00dfe.qgs")
            one = test_tokens_diff.write_qgs(tmp, {"tok_size_stroke_dick": "0.9"}, name="Gr\u00fc\u00dfe-2.qgs")
            variables = test_tokens_diff.write_json(tmp, expected)
            nothing = run(self.SCRIPT, same, "--variables", variables, env=UTF8_ARGS_ENV)
            self.assertEqual(nothing.stdout.decode("utf-8"), "tokens_diff: no change in Gr\u00fc\u00dfe.qgs\n")
            changed = run(self.SCRIPT, one, "--variables", variables, "--check", env=UTF8_ARGS_ENV)
            self.assertEqual(changed.returncode, 1)
            self.assertTrue(changed.stdout.decode("utf-8").startswith("tokens_diff: 1 change in Gr\u00fc\u00dfe-2.qgs\n"), changed.stdout)
            absent = os.path.join(tmp, "fehlt-\u00e4.qgz")
            gone = run(self.SCRIPT, absent, "--variables", variables, env=UTF8_ARGS_ENV)
            self.assertEqual(gone.returncode, 1)
            self.assertTrue(gone.stdout.decode("utf-8").startswith(f"error: cannot read {absent}: "), gone.stdout)
            no_variables = os.path.join(tmp, "Variablen-fehlen-\u00fc.json")
            lost = run(self.SCRIPT, same, "--variables", no_variables, env=UTF8_ARGS_ENV)
            self.assertTrue(lost.stdout.decode("utf-8").startswith(f"error: cannot read {no_variables}: "), lost.stdout)
            self.assertNotIn(b"Traceback", nothing.stderr + changed.stderr + gone.stderr + lost.stderr)


@needs_qgis
class AndruckAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "andruck.py")

    def andruck(self, repo: str, *args: str):
        return subprocess.run([sys.executable, self.SCRIPT, *args], capture_output=True, cwd=repo, env={**ASCII_ENV, **UTF8_ARGS_ENV})

    def test_the_lines_of_the_commits_the_pairs_and_the_folder_keep_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, shorts = test_andruck.make_repo(
                tmp, ["40 30 255 255 255", "40 30 255 255 255 10 5 8 6 255 0 0", "40 30 255 255 255 10 5 8 6 255 0 0", "40 31 255 255 255"],
                ["Gr\u00fcn\u00e4nderung", "Gew\u00e4sser", "gleich \u00fc", "Bl\u00e4tter"])
            out = os.path.join(tmp, "Mappe-\u00fc")
            result = self.andruck(repo, "--commits", *shorts, "--build", "python3 make.py", "--png", "export/map.png", "--share", "data/prepared",
                                  "--out", out)
            self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace"))
            a, b, c, d = shorts
            self.assertEqual(result.stdout.decode("utf-8").splitlines(), [
                f"built {a} Gr\u00fcn\u00e4nderung (40x30)", f"built {b} Gew\u00e4sser (40x30)", f"built {c} gleich \u00fc (40x30)",
                f"built {d} Bl\u00e4tter (40x31)",
                f"{a} \u2192 {b}: 48 of 1200 px differ (4.00 %), box 8x6+10+5", f"{b} \u2192 {c}: identical",
                f"{c} \u2192 {d}: sizes differ (40x30, 40x31), no diff",
                f"wrote {os.path.join(out, 'index.html')} and report.json (4 commits, 3 pairs)"])
            with open(os.path.join(out, "index.html"), "rb") as f:
                self.assertIn("Gr\u00fcn\u00e4nderung".encode("utf-8"), f.read())
            self.assertNotIn(b"Traceback", result.stderr)

    def test_the_error_lines_keep_an_umlaut_of_a_log_a_commit_and_a_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, shorts = test_andruck.make_repo(tmp, ["40 30 255 255 255"])
            out = os.path.join(tmp, "m")
            log = ("python3 -c \"import sys; sys.stdout.buffer.write('Gr\\u00fc\\u00dfe im Log\\n'.encode('utf-8')); sys.exit(2)\"")
            failed = self.andruck(repo, "--commits", *shorts, "--build", log, "--png", "export/map.png", "--out", out)
            self.assertEqual(failed.returncode, 1)
            self.assertEqual(failed.stdout.decode("utf-8").splitlines(), [f"error: the build failed for {shorts[0]} (exit 2)", "Gr\u00fc\u00dfe im Log"])
            no_commit = self.andruck(repo, "--commits", "Gr\u00f6\u00dfe", "--build", "true", "--png", "export/map.png", "--out", out)
            self.assertEqual((no_commit.returncode, no_commit.stdout.decode("utf-8").splitlines()), (1, ["error: no commit Gr\u00f6\u00dfe"]))
            no_image = self.andruck(repo, "--commits", *shorts, "--build", "python3 make.py", "--png", "export/Gr\u00fcn.png", "--share", "data/prepared",
                                    "--out", out)
            self.assertEqual(no_image.stdout.decode("utf-8").splitlines(), [f"error: the build of {shorts[0]} wrote no export/Gr\u00fcn.png"])
            no_share = self.andruck(repo, "--commits", *shorts, "--build", "true", "--png", "x.png", "--share", "Daten-\u00fc", "--out", out)
            self.assertTrue(no_share.stdout.decode("utf-8").startswith("error: shared folder Daten-\u00fc not found in "), no_share.stdout)
            outside = self.andruck(repo, "--commits", *shorts, "--build", "true", "--png", "export/map.png", "--share", "../Daten-\u00fc", "--out", out)
            self.assertEqual(outside.stdout.decode("utf-8").splitlines(),
                             ["error: --share ../Daten-\u00fc must stay inside the repository (no .., not absolute)"])
            bad_png = self.andruck(repo, "--commits", *shorts, "--build", "true", "--png", "../Bl\u00e4tter.png", "--out", out)
            self.assertEqual(bad_png.stdout.decode("utf-8").splitlines(),
                             ["error: --png ../Bl\u00e4tter.png must stay inside the repository (no .., not absolute)"])
            linked = self.andruck(repo, "--commits", *shorts, "--build", "mkdir -p export && ln -s /etc/hostname export/Gr\u00fcn.png",
                                  "--png", "export/Gr\u00fcn.png", "--out", out)
            self.assertEqual(linked.stdout.decode("utf-8").splitlines(), ["error: --png export/Gr\u00fcn.png leads outside the checkout"])
            os.symlink("/etc/passwd", os.path.join(repo, "Ged\u00e4chtnis"))
            test_andruck.git(repo, "add", "Ged\u00e4chtnis")
            test_andruck.git(repo, "commit", "-q", "-m", "link")
            unpack = self.andruck(repo, "--commits", "HEAD", "--build", "true", "--png", "x.png", "--out", out)
            self.assertEqual(unpack.returncode, 1)
            self.assertTrue(unpack.stdout.decode("utf-8").startswith(f"error: cannot unpack {test_andruck.git(repo, 'rev-parse', '--short', 'HEAD')}: "),
                            unpack.stdout)
            self.assertNotIn(b"Traceback", failed.stderr + no_commit.stderr + no_image.stderr + no_share.stderr + outside.stderr
                             + bad_png.stderr + linked.stderr + unpack.stderr)

    def test_the_line_of_a_commit_that_holds_files_in_the_shared_folder_keeps_its_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = test_andruck.make_repo(tmp, ["40 30 255 255 255"])
            os.makedirs(os.path.join(repo, "D\u00e4ten"))
            with open(os.path.join(repo, "D\u00e4ten", "README.md"), "w", encoding="utf-8") as f:
                f.write("readme\n")
            test_andruck.git(repo, "add", "D\u00e4ten/README.md")
            test_andruck.git(repo, "commit", "-q", "-m", "readme")
            head = test_andruck.git(repo, "rev-parse", "--short", "HEAD")
            result = self.andruck(repo, "--commits", "HEAD", "--build", "true", "--png", "x.png", "--share", "D\u00e4ten", "--out",
                                  os.path.join(tmp, "m"))
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertEqual(result.stdout.decode("utf-8").splitlines(), [
                f"error: commit {head} holds files in D\u00e4ten/, so it cannot be shared: give --share the folder git ignores "
                f"(data/prepared rather than data)"])

    def test_the_pdf_line_without_pdftoppm(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as home:
            repo, shorts = test_andruck.make_repo(tmp, ["x"], script=test_andruck.MAKE_PDF)
            result = subprocess.run([sys.executable, self.SCRIPT, "--commits", *shorts, "--build", "python3 make.py", "--pdf", "export/map.pdf",
                                     "--out", os.path.join(tmp, "m")], capture_output=True, cwd=repo,
                                    env={**ASCII_ENV, **UTF8_ARGS_ENV, "PATH": "", "HOME": home, "USERPROFILE": home})
            self.assertEqual(result.returncode, 3)
            self.assertEqual(result.stdout.decode("utf-8").splitlines(), [
                "andruck: --pdf needs pdftoppm (poppler), which is not installed; use --png with the PNG your build writes"])
            self.assertNotIn(b"Traceback", result.stderr)

    def test_the_error_line_of_a_folder_that_cannot_be_written_keeps_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, shorts = test_andruck.make_repo(tmp, ["40 30 255 255 255"])
            out = os.path.join(tmp, "Mappe-\u00fc")
            with open(out, "w", encoding="utf-8"):                   # a file where the folder should go
                pass
            result = self.andruck(repo, "--commits", *shorts, "--build", "python3 make.py", "--png", "export/map.png", "--share", "data/prepared",
                                  "--out", out)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertTrue(result.stdout.decode("utf-8").startswith(f"error: cannot write {out}: "), result.stdout)       # the OS words the rest
            self.assertNotIn(b"Traceback", result.stderr)


class TutorialAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "tutorial.py")

    def test_the_picture_lines_keep_a_layer_id_and_a_folder_with_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "Gr\u00f6\u00dfe")
            os.makedirs(os.path.join(folder, "stages"))
            os.makedirs(os.path.join(folder, "tutorial"))
            with open(os.path.join(folder, "data-sources.yaml"), "w", encoding="utf-8") as f:
                f.write('formatVersion: "1.0"\nlayers:\n  - {id: Gew\u00e4sser, use: private}\n')
            with open(os.path.join(folder, "stages", "3.png"), "wb") as f:
                f.write(b"\x89PNG a picture")
            with open(os.path.join(folder, "tutorial", "03-labels.md"), "w", encoding="utf-8") as f:
                f.write("![Stage 3](img/stage-3.png)\n")
            project = os.path.join(folder, "mini.qgz")
            env = {**UTF8_ARGS_ENV, "KANEVAS_NO_QGIS": "1"}
            copied = run(self.SCRIPT, "--project", project, env=env)
            self.assertEqual(copied.returncode, 0, copied.stderr.decode("utf-8", "replace"))
            self.assertIn("stage-3.png: copied from stages/3.png, shows layer Gew\u00e4sser (private): not for a public tutorial "
                          "(make tutorial PUBLIC=1)\n".encode("utf-8"), copied.stdout)
            public = run(self.SCRIPT, "--project", project, "--public", env=env)
            self.assertEqual(public.returncode, 0, public.stderr.decode("utf-8", "replace"))
            self.assertIn("stage-3.png: not rendered without QGIS (it would show layer Gew\u00e4sser (private))\n".encode("utf-8"),
                          public.stdout)
            shutil.rmtree(os.path.join(folder, "tutorial"))
            none = run(self.SCRIPT, "--project", project, env=env)
            self.assertEqual(none.returncode, 1)
            self.assertEqual(none.stdout, f"error: no tutorial/ in {folder}: only the print templates have one\n".encode("utf-8"))
            self.assertNotIn(b"Traceback", none.stderr)

    @needs_qgis
    def test_the_error_line_of_a_picture_that_fails_keeps_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "stages"))
            os.makedirs(os.path.join(tmp, "tutorial"))
            with open(os.path.join(tmp, "data-sources.yaml"), "w", encoding="utf-8") as f:
                f.write('formatVersion: "1.0"\nlayers:\n  - {id: water, use: private}\n')
            with open(os.path.join(tmp, "stages", "3.png"), "wb") as f:
                f.write(b"\x89PNG a picture")
            result = run(self.SCRIPT, "--project", os.path.join(tmp, "Gr\u00f6\u00dfe.qgz"), "--public", env=UTF8_ARGS_ENV)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: stage-3.png: not rendered: cannot read Gr\u00f6\u00dfe.qgz".encode("utf-8"), result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)


class HandoverAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "handover.py")

    def test_the_collection_lines_keep_the_ellipsis_and_the_dash_of_the_rights(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = test_handover.fake_project(os.path.join(tmp, "Gr\u00f6\u00dfe"))
            path = os.path.join(folder, "design", "tokens.json")
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data["$extensions"]["de.sternprodukt"]["source"] = {"rights": "Stadtplan protected \u2014 reference only"}
            data["$extensions"]["de.sternprodukt"]["name"] = "Kieselbach \u00d6l"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            result = subprocess.run([sys.executable, self.SCRIPT, "collection", "--tokens", "design/tokens.json", "--build",
                                     "design/build", "--models", "models", "--out", "handover"], capture_output=True, cwd=folder,
                                    env={**ASCII_ENV, **UTF8_ARGS_ENV, "KANEVAS_NO_QGIS": "1"})
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn("metadata.ini: author unknown, give it before publishing (make handover WHAT=collection AUTHOR=\u2026)\n"
                          .encode("utf-8"), result.stdout)
            verdict = ("publish: no (the source is protected (source.rights: Stadtplan protected \u2014 reference only): "
                       "the style is for this project only)")
            self.assertIn(f"{verdict}\n".encode("utf-8"), result.stdout)
            repository = os.path.join(folder, "handover", "resource-sharing")
            with open(os.path.join(repository, "metadata.ini"), encoding="utf-8") as f:
                self.assertIn("name = Kieselbach \u00d6l\n", f.read())
            with open(os.path.join(repository, "collections", "mini", "LICENSE"), encoding="utf-8") as f:
                self.assertIn(verdict, f.read())
            with open(os.path.join(folder, "handover", "handover.md"), encoding="utf-8") as f:
                self.assertIn(f"file://{repository}", f.read())

    def test_the_qfield_lines_and_readme_keep_an_umlaut_of_a_font_and_a_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "Gr\u00f6\u00dfe")
            project = test_handover.write_project(folder, test_handover.maplayer("water", labels="Br\u00fcnn Sans"), name="Gr\u00f6\u00dfe.qgz")
            env = {**ASCII_ENV, **UTF8_ARGS_ENV}
            result = subprocess.run([sys.executable, self.SCRIPT, "qfield", "--project", project, "--out", "handover"],
                                    capture_output=True, cwd=folder, env=env)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn("fonts to install on the device: Br\u00fcnn Sans\n".encode("utf-8"), result.stdout)
            for path, text in (("qfield/README.md", "# Gr\u00f6\u00dfe.qgz for QField"), ("qfield/README.md", "auf dem Desktop \u00f6ffnen*"),
                               ("handover.md", "Br\u00fcnn Sans"), ("handover.md", "auf dem Desktop \u00f6ffnen*")):
                with open(os.path.join(folder, "handover", *path.split("/")), encoding="utf-8") as f:
                    self.assertIn(text, f.read())
            with open(project, "w", encoding="utf-8") as f:
                f.write("no zip")
            result = subprocess.run([sys.executable, self.SCRIPT, "qfield", "--project", project, "--out", "handover"],
                                    capture_output=True, cwd=folder, env=env)
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: cannot read Gr\u00f6\u00dfe.qgz".encode("utf-8"), result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)

    @needs_qgis
    def test_the_error_line_of_a_project_that_qlr_cannot_read_keeps_an_umlaut(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(os.path.join(MINI, "tokens.json"), os.path.join(tmp, "tokens.json"))
            shutil.copy(os.path.join(MINI, "data-sources.yaml"), os.path.join(tmp, "data-sources.yaml"))
            result = subprocess.run([sys.executable, self.SCRIPT, "qlr", "--project", "Gr\u00f6\u00dfe.qgz", "--data-sources",
                                     "data-sources.yaml", "--tokens", "tokens.json", "--out", "handover"], capture_output=True,
                                    cwd=tmp, env={**ASCII_ENV, **UTF8_ARGS_ENV})
            self.assertEqual(result.returncode, 1, result.stderr.decode("utf-8", "replace"))
            self.assertIn("error: cannot read Gr\u00f6\u00dfe.qgz".encode("utf-8"), result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)


class WebEvidenceAsciiLocaleTest(unittest.TestCase):
    SCRIPT = os.path.join(SCRIPTS, "web_evidence.py")

    @needs_qgis
    @test_web_evidence.posix_only
    def test_the_lines_and_the_report_keep_an_umlaut_of_the_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = test_web_evidence.fake_project(os.path.join(tmp, "Gr\u00f6\u00dfe"), name="Gr\u00f6\u00dfe")
            env = {**ASCII_ENV, **UTF8_ARGS_ENV, "PATH": test_web_evidence.fake_chromium(os.path.join(tmp, "bin")) + os.pathsep + os.environ["PATH"],
                   "FAKE_LOG": os.path.join(tmp, "chromium.log"), "FAKE_BLANK_ZOOM": "none",
                   "FAKE_DRAWN": test_web_evidence.drawn_png(os.path.join(tmp, "drawn.png")), "FAKE_BLANK": "-"}
            result = subprocess.run([sys.executable, self.SCRIPT, folder], capture_output=True, env=env)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertIn(b"wrote evidence/evidence.md: 3 of 3 drawn\n", result.stdout)
            with open(os.path.join(folder, "evidence", "evidence.md"), encoding="utf-8") as f:
                self.assertTrue(f.read().startswith("# Evidence of the web map Gr\u00f6\u00dfe\n"))
            with open(os.path.join(folder, "data-sources.yaml"), "w", encoding="utf-8") as f:
                f.write("project: [Gr\u00f6\u00dfe\n")
            result = subprocess.run([sys.executable, self.SCRIPT, folder], capture_output=True, env=env)
            self.assertEqual(result.returncode, 2, result.stderr.decode("utf-8", "replace"))
            self.assertIn("cannot read data-sources.yaml: ".encode("utf-8"), result.stdout)
            self.assertIn("Gr\u00f6\u00dfe".encode("utf-8"), result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
