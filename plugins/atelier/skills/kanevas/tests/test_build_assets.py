"""build_assets.py: the portable assets of a tokens.json (library, palette, MapLibre, Typst, variables, fonts, CRS).

Run: python3 -m unittest tests.test_build_assets -v   (from the skill folder)

The input is the mini project, tests/fixtures/mini/. A test that changes it works on a copy in a temporary folder
(the tile and svg paths of tokens.json are relative to it, so the whole folder is copied). Everything is written to /tmp.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `self.assertIn(a, b)` is
`assert_includes b, a`; `with … as tmp:` is the block form of Dir.mktmpdir; `subprocess.run` is `Open3.capture3`.
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
MINI = os.path.join(HERE, "fixtures", "mini")
SCRIPT = os.path.join(os.path.dirname(HERE), "scripts", "build_assets.py")
sys.path.insert(0, os.path.dirname(SCRIPT))
import build_assets  # noqa: E402
import map_assets  # noqa: E402
import qgis_run  # noqa: E402
import tokens_io  # noqa: E402

HEAD = "generated from tokens.json — do not edit"
PORTABLE = ["qgis-symbols.xml", "palette.gpl", "tokens.typ", "maplibre-colors.json", "maplibre-sizes.json",
            "project-variables.json", "fonts.md"]
NO_QGIS_LINE = "not built without QGIS: styles/*.qml, sprite"          # no QGIS and no rsvg-convert
NO_QGIS_STYLES_LINE = "not built without QGIS: styles/*.qml"           # the sprite was built by rsvg-convert
SPRITE = ["sprite.png", "sprite.json", "sprite@2x.png", "sprite@2x.json"]
SPRITE_HERE = SPRITE if qgis_run.tool("rsvg-convert") else []             # a run without QGIS makes it with rsvg-convert, when there is one
WKT = ('PROJCRS["Invented grid",BASEGEOGCRS["ETRS89",DATUM["European Terrestrial Reference System 1989",'
       'ELLIPSOID["GRS 1980",6378137,298.257222101]]],CONVERSION["UTM zone 33N",METHOD["Transverse Mercator"]],'
       'CS[Cartesian,2],AXIS["easting",east],AXIS["northing",north],LENGTHUNIT["metre",1]]')


def copy_mini(tmp: str, tokens=None, sources=None) -> tuple:
    """A copy of the mini project in tmp/project; `tokens` and `sources` change the loaded dict / text before it is written.
    Returns (tokens.json path, data-sources.yaml path)."""
    folder = os.path.join(tmp, "project")
    shutil.copytree(MINI, folder)
    tokens_path = os.path.join(folder, "tokens.json")
    sources_path = os.path.join(folder, "data-sources.yaml")
    if tokens:
        with open(tokens_path, encoding="utf-8") as f:
            data = json.load(f)
        tokens(data)
        with open(tokens_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    if sources:
        with open(sources_path, encoding="utf-8") as f:
            text = f.read()
        with open(sources_path, "w", encoding="utf-8") as f:
            f.write(sources(text))
    return tokens_path, sources_path


def rule(data: dict) -> dict:
    return data["$extensions"]["de.sternprodukt"]


def run(tokens: str, out: str, *more: str, no_qgis: bool = True, path: str = None):
    """build_assets.py in a subprocess; `path` replaces PATH (an empty folder hides rsvg-convert and every other tool)."""
    env = {**os.environ, **({"KANEVAS_NO_QGIS": "1"} if no_qgis else {}), **({"PATH": path} if path is not None else {})}
    result = subprocess.run([sys.executable, SCRIPT, tokens, "--out", out, *more], capture_output=True, env=env)
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


def tree(folder: str) -> dict:
    """{relative path: bytes} of every file below folder."""
    found = {}
    for root, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(root, name)
            with open(path, "rb") as f:
                found[os.path.relpath(path, folder)] = f.read()
    return found


def read(folder: str, name: str) -> str:
    with open(os.path.join(folder, name), encoding="utf-8") as f:
        return f.read()


class RefusalTest(unittest.TestCase):
    def test_legacy_tokens_refused_and_nothing_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp, lambda data: rule(data).pop("formatVersion"))
            out = os.path.join(tmp, "design", "build")
            code, stdout, _ = run(tokens, out)
            self.assertEqual(code, 1)
            self.assertIn("Migrating a project", stdout)
            self.assertIn("tokens-format.md", stdout)
            self.assertFalse(os.path.exists(os.path.join(tmp, "design")), "not even the out folder is made")

    def test_legacy_tokens_leave_an_existing_out_folder_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp, lambda data: rule(data).pop("formatVersion"))
            out = os.path.join(tmp, "build")
            os.makedirs(out)
            self.assertEqual(run(tokens, out)[0], 1)
            self.assertEqual(os.listdir(out), [])

    def test_unknown_format_version_refused_and_nothing_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp, lambda data: rule(data).update(formatVersion="2.0"))
            out = os.path.join(tmp, "build")
            code, stdout, _ = run(tokens, out)
            self.assertEqual(code, 1)
            self.assertIn("formatVersion '2.0' is unknown", stdout)
            self.assertFalse(os.path.exists(out))

    def test_a_token_error_refuses_and_writes_nothing(self):
        def break_alias(data):
            data["role"]["text"]["primary"]["$value"] = "{palette.nowhere}"
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp, break_alias)
            out = os.path.join(tmp, "build")
            code, stdout, _ = run(tokens, out)
            self.assertEqual(code, 1)
            self.assertIn("alias does not resolve: {palette.nowhere}", stdout)
            self.assertFalse(os.path.exists(out))

    def test_a_palette_error_refuses_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp, lambda data: data["palette"]["water"]["$extensions"]["de.sternprodukt"].update(status="guessed"))
            out = os.path.join(tmp, "build")
            code, stdout, _ = run(tokens, out)
            self.assertEqual(code, 1)
            self.assertIn("palette.water: status missing or unknown (guessed)", stdout)
            self.assertFalse(os.path.exists(out))

    def test_a_broken_symbol_refuses_and_writes_nothing(self):          # final review minor 1: the stage-0 gate
        def broken(edit):
            def change(data):
                edit(rule(data["symbol"]["water"])["symbol"])
            return change
        for edit, line in ((lambda symbol: symbol.update(layers=["glow"]), "symbol.water: unknown layer kind None"),
                           (lambda symbol: symbol["layers"][0].update(kind="glow"), "symbol.water: unknown layer kind glow"),
                           (lambda symbol: symbol["layers"][0].pop("color"), "symbol.water: fill layer needs color"),
                           (lambda symbol: symbol.update(form="blob"), "symbol.water: form 'blob' is not one of"),
                           (lambda symbol: symbol.update(layers="fill"), "symbol.water: layers must be a list")):
            for no_qgis in (True, False):
                with self.subTest(line=line, no_qgis=no_qgis), tempfile.TemporaryDirectory() as tmp:
                    tokens, _ = copy_mini(tmp, broken(edit))
                    out = os.path.join(tmp, "build")
                    code, stdout, stderr = run(tokens, out, no_qgis=no_qgis)
                    self.assertEqual(code, 1, stdout + stderr)
                    self.assertIn(line, stdout)
                    self.assertNotIn("Traceback", stderr)
                    self.assertFalse(os.path.exists(out))

    def test_malformed_tokens_are_an_error_line_not_a_traceback(self):
        def number_role(data):
            data["role"]["map"]["water"]["$value"] = 5
        cases = {"a role whose $value is a number": lambda tmp: copy_mini(tmp, number_role)[0],
                 "a root that is a JSON array": lambda tmp: self.write(tmp, "[1, 2]")}
        for name, make in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                tokens = make(tmp)
                out = os.path.join(tmp, "build")
                code, stdout, stderr = run(tokens, out)
                self.assertEqual(code, 1, stdout + stderr)
                self.assertNotIn("Traceback", stderr)
                lines = stdout.splitlines()
                self.assertTrue(lines[0].startswith(f"error: {tokens} is malformed: "), lines)
                self.assertEqual(lines[-1], "nothing written")
                self.assertFalse(os.path.exists(out))

    @staticmethod
    def write(tmp: str, text: str) -> str:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_an_unreadable_tokens_file_is_an_exit_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, stdout, stderr = run(os.path.join(tmp, "missing.json"), os.path.join(tmp, "build"))
            self.assertEqual(code, 2)
            self.assertIn("cannot read", stdout)
            self.assertNotIn("Traceback", stderr)


class PortableTest(unittest.TestCase):
    def build(self, *more: str, path: str = None):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = os.path.join(self.tmp.name, "build")
        return run(os.path.join(MINI, "tokens.json"), self.out, *more, path=path)

    def test_without_qgis_and_without_rsvg_writes_portable_assets_and_names_the_sprite(self):
        empty = tempfile.TemporaryDirectory()
        self.addCleanup(empty.cleanup)
        code, stdout, stderr = self.build(path=empty.name)             # nothing on PATH: no rsvg-convert, no npx
        self.assertEqual(code, 0, stdout + stderr)
        self.assertEqual(sorted(os.listdir(self.out)), sorted(PORTABLE))
        self.assertIn(NO_QGIS_LINE, stdout.splitlines())
        self.assertNotIn(NO_QGIS_STYLES_LINE, stdout.splitlines())
        self.assertFalse(os.path.exists(os.path.join(self.out, "styles")))
        self.assertFalse(os.path.exists(os.path.join(self.out, "sprite.json")))

    @unittest.skipUnless(qgis_run.tool("rsvg-convert"), "rsvg-convert not installed")
    def test_without_qgis_but_with_rsvg_the_sprite_is_built_and_only_the_styles_are_missing(self):
        code, stdout, stderr = self.build()
        self.assertEqual(code, 0, stdout + stderr)
        self.assertEqual(sorted(os.listdir(self.out)), sorted(PORTABLE + SPRITE))
        self.assertIn(NO_QGIS_STYLES_LINE, stdout.splitlines())
        self.assertNotIn(NO_QGIS_LINE, stdout.splitlines())
        self.assertIn("sprite: 2 images at pixel ratio 1 and 2 (sprite.png, sprite@2x.png)", stdout.splitlines())
        self.assertFalse(os.path.exists(os.path.join(self.out, "styles")))

    def test_the_summary_names_the_files_and_counts(self):
        _, stdout, _ = self.build()
        self.assertIn("qgis-symbols.xml", stdout.splitlines()[0])
        self.assertIn("0 errors", stdout.splitlines()[0])

    def test_rebuild_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = os.path.join(tmp, "one"), os.path.join(tmp, "two")
            tokens = os.path.join(MINI, "tokens.json")
            self.assertEqual(run(tokens, first)[0], 0)
            self.assertEqual(run(tokens, second)[0], 0)
            self.assertEqual(sorted(tree(first)), sorted(PORTABLE + SPRITE_HERE))
            self.assertEqual(tree(first), tree(second), "the sprite PNGs too: no timestamp in them")

    def test_variables_match_tokens(self):
        self.build()
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        with open(os.path.join(self.out, "project-variables.json"), encoding="utf-8") as f:
            written = json.load(f)
        self.assertEqual(written, map_assets.project_variables(T))
        self.assertEqual(written["tok_role_text_primary"]["token"], "role.text.primary")
        for name, entry in written.items():
            self.assertEqual(tokens_io.variable_name(entry["token"]), name)
            self.assertIn(entry["token"], T.flat)
        self.assertEqual(sorted(written["tok_role_surface_ground"]), ["token", "unit", "value"])
        self.assertEqual({e["token"] for e in written.values() if e["token"].startswith("size.")},
                         {p for p in T.flat if p.startswith("size.")})

    def test_colours_match_the_palette(self):
        self.build()
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        with open(os.path.join(self.out, "maplibre-colors.json"), encoding="utf-8") as f:
            colours = json.load(f)
        self.assertEqual(colours["{palette.water}"], "#8fb8d8")
        self.assertEqual(colours["{role.map.water}"], T.resolve("{role.map.water}")[1])
        self.assertEqual(len([k for k in colours if k.startswith("{palette.")]), len(T.of_type("palette.", "color")))
        self.assertIn("rgb(\"#8fb8d8\")", read(self.out, "tokens.typ"))
        self.assertIn("143 184 216\twater", read(self.out, "palette.gpl"))

    def test_files_that_allow_comments_start_with_the_head(self):
        self.build()
        self.assertIn(HEAD, read(self.out, "qgis-symbols.xml"))
        self.assertIn(HEAD, read(self.out, "palette.gpl"))
        self.assertEqual(read(self.out, "tokens.typ").splitlines()[0], "// " + HEAD)
        self.assertEqual(read(self.out, "fonts.md").splitlines()[0], f"<!-- {HEAD} -->")
        ET.parse(os.path.join(self.out, "qgis-symbols.xml"))           # the comment keeps it well-formed
        self.assertEqual(read(self.out, "palette.gpl").splitlines()[0], "GIMP Palette")   # the format wants this line first
        for name in ("maplibre-colors.json", "maplibre-sizes.json", "project-variables.json"):
            json.loads(read(self.out, name))

    def test_head_names_the_tokens_file_as_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp)
            renamed = os.path.join(os.path.dirname(tokens), "my-style.json")
            os.rename(tokens, renamed)
            out = os.path.join(tmp, "build")
            self.assertEqual(run(renamed, out)[0], 0)
            self.assertEqual(read(out, "tokens.typ").splitlines()[0], "// generated from my-style.json — do not edit")

    def test_a_double_hyphen_in_the_tokens_file_name_keeps_the_library_well_formed(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp)
            renamed = os.path.join(os.path.dirname(tokens), "a--b.json")
            os.rename(tokens, renamed)
            out = os.path.join(tmp, "build")
            self.assertEqual(run(renamed, out)[0], 0)
            ET.parse(os.path.join(out, "qgis-symbols.xml"))          # a "--" inside <!-- --> would not parse
            self.assertIn("a- -b.json", read(out, "qgis-symbols.xml"))

    def test_fonts_md_lists_families_with_weights_and_warns_about_silent_replacement(self):
        def second_weight(data):
            data["typography"]["title"] = copy.deepcopy(data["typography"]["place"])
            data["typography"]["title"]["$value"]["fontWeight"] = 700
            data["typography"]["mono"] = copy.deepcopy(data["typography"]["place"])
            data["typography"]["mono"]["$value"]["fontFamily"] = ["Fira Code", "monospace"]
            data["typography"]["mono"]["$value"]["fontWeight"] = 500
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp, second_weight)
            out = os.path.join(tmp, "build")
            self.assertEqual(run(tokens, out)[0], 0)
            text = read(out, "fonts.md")
            self.assertIn("| DejaVu Sans | 400 Regular, 700 Bold | typography.place, typography.title |", text)
            self.assertIn("| Fira Code | 500 Medium | typography.mono |", text)
            self.assertNotIn("monospace", text.replace("typography.mono", ""))      # a generic family is no font to install
            self.assertIn("silently", text)

    def test_zoom_rule_gives_maplibre_sizes(self):
        self.build()
        with open(os.path.join(self.out, "maplibre-sizes.json"), encoding="utf-8") as f:
            sizes = json.load(f)
        self.assertIn("{size.stroke.regular}", sizes)

    def test_no_zoom_rule_no_sizes_file_and_exit_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp, lambda data: rule(data).pop("screen"))
            out = os.path.join(tmp, "build")
            code, stdout, _ = run(tokens, out)
            self.assertEqual(code, 0, stdout)
            self.assertEqual(sorted(os.listdir(out)), sorted(set(PORTABLE) - {"maplibre-sizes.json"} | set(SPRITE_HERE)))

    def test_invalid_zoom_rule_is_an_error_not_a_key_error(self):
        for broken in ({"reference": 14}, {"reference": 30, "pxPerMm": 3.78, "perZoom": 1.41}, "fast"):
            with self.subTest(zoom=broken), tempfile.TemporaryDirectory() as tmp:
                tokens, _ = copy_mini(tmp, lambda data: rule(data)["screen"].update(zoom=broken))
                out = os.path.join(tmp, "build")
                code, stdout, stderr = run(tokens, out)
                self.assertEqual(code, 1, stdout + stderr)
                self.assertIn("screen.zoom", stdout)
                self.assertNotIn("Traceback", stderr)
                self.assertFalse(os.path.exists(out))

    def test_the_two_token_paths_of_one_variable_are_an_error(self):
        def clash(data):
            data["size"]["stroke"]["a-b"] = copy.deepcopy(data["size"]["stroke"]["regular"])
            data["size"]["stroke"]["a"] = {"b": copy.deepcopy(data["size"]["stroke"]["regular"])}
        with tempfile.TemporaryDirectory() as tmp:
            tokens, _ = copy_mini(tmp, clash)
            out = os.path.join(tmp, "build")
            code, stdout, _ = run(tokens, out)
            self.assertEqual(code, 1)
            self.assertIn("tok_size_stroke_a_b", stdout)
            self.assertFalse(os.path.exists(out))

    def test_qgis_found_does_not_print_the_no_qgis_line(self):
        if not build_assets.qgis_run.qgis_available():
            self.skipTest("QGIS not installed")
        tokens = os.path.join(MINI, "tokens.json")
        with tempfile.TemporaryDirectory() as tmp:
            code, stdout, _ = run(tokens, os.path.join(tmp, "build"), no_qgis=False)
        self.assertEqual(code, 0)
        self.assertNotIn("not built without QGIS", stdout)


class BuildPortableTest(unittest.TestCase):
    def test_returns_the_written_paths_in_order(self):
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "a", "b")
            written = build_assets.build_portable(T, out)
            self.assertEqual([os.path.basename(p) for p in written], PORTABLE)
            self.assertTrue(all(os.path.isfile(p) for p in written))
            self.assertEqual(T.errors, [])

    def test_with_errors_it_writes_nothing_and_returns_nothing(self):
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        T.data["$extensions"]["de.sternprodukt"]["screen"]["zoom"] = {"reference": 14}
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            self.assertEqual(build_assets.build_portable(T, out), [])
            self.assertFalse(os.path.exists(out))
            self.assertTrue(T.errors)


class DataSourcesTest(unittest.TestCase):
    def sources(self, edit=None, tokens=None):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tokens_path, sources_path = copy_mini(self.tmp.name, tokens, edit)
        self.out = os.path.join(self.tmp.name, "build")
        return run(tokens_path, self.out, "--data-sources", sources_path)

    def test_a_valid_data_sources_file_builds_without_a_crs_file(self):
        code, stdout, stderr = self.sources()
        self.assertEqual(code, 0, stdout + stderr)
        self.assertNotIn("crs.wkt", os.listdir(self.out))

    def test_without_the_option_there_is_no_crs_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            run(os.path.join(MINI, "tokens.json"), out)
            self.assertNotIn("crs.wkt", os.listdir(out))

    def test_data_sources_errors_refuse_and_write_nothing(self):
        code, stdout, _ = self.sources(lambda text: text.replace("content: chapel", "content: castle"))
        self.assertEqual(code, 1)
        self.assertIn("names unknown content class 'castle'", stdout)
        self.assertFalse(os.path.exists(self.out))

    def test_data_sources_warnings_are_printed_and_do_not_refuse(self):
        def drop_floor(text):
            head, _, rest = text.partition("    floor:\n      fetch: 5\n      prepare: 5\n")
            return head + rest
        code, stdout, _ = self.sources(drop_floor)
        self.assertEqual(code, 0, stdout)
        self.assertIn("floor missing", stdout)
        self.assertTrue(os.path.isdir(self.out))

    def test_a_projected_crs_without_epsg_code_is_written_as_wkt(self):
        code, stdout, _ = self.sources(lambda text: text.replace("  crs: EPSG:25833\n  extent", f"  crs: '{WKT}'\n  extent"))
        self.assertEqual(code, 0, stdout)
        self.assertEqual(read(self.out, "crs.wkt"), WKT + "\n")
        self.assertIn("crs.wkt", stdout.splitlines()[0])

    def test_a_crs_that_is_neither_epsg_nor_wkt_is_refused(self):
        code, stdout, _ = self.sources(lambda text: text.replace("  crs: EPSG:25833\n  extent", "  crs: Gauss-Krueger Zone 4\n  extent"))
        self.assertEqual(code, 1)
        self.assertIn("project.crs", stdout)
        self.assertFalse(os.path.exists(self.out))

    def test_the_epsg_code_is_recognised_in_any_case_and_with_spaces(self):
        for given in ("epsg:25832", " EPSG:4326 "):
            with self.subTest(crs=given):
                code, stdout, _ = self.sources(lambda text: text.replace("  crs: EPSG:25833\n  extent", f"  crs: '{given}'\n  extent"))
                self.assertEqual(code, 0, stdout)
                self.assertNotIn("crs.wkt", os.listdir(self.out))


if __name__ == "__main__":
    unittest.main()
