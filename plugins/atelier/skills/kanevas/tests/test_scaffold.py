"""scaffold.py and the template sheet-inset: a map project from a template, and its build stages 1 to 3.

Run: python3 -m unittest tests.test_scaffold -v   (from the skill folder)

The scaffold tests need no QGIS: they write into a temp folder and read back what is there. The stage tests scaffold the
mini project (tests/fixtures/mini/), put its GeoPackage next to it (make_fixture.make) and run `build_project.py` the way a
user does, as a subprocess; they skip without QGIS or osgeo. Everything is in /tmp and removed at the end.

For a Ruby reader: unittest is Minitest; `setUpClass` is `before(:all)`; `self.assertEqual(a, b)` is `assert_equal b, a`;
`with tempfile.TemporaryDirectory() as tmp:` is `Dir.mktmpdir { |tmp| … }`; `**{...}` splats a Hash into keyword arguments.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, "scripts")
sys.path[:0] = [SCRIPTS, HERE]
import datasources  # noqa: E402
import make_fixture  # noqa: E402
import scaffold  # noqa: E402
import tokens_io  # noqa: E402
from tokens_io import ext  # noqa: E402
from qgis_test import needs_qgis, run_qgis  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")
TOKENS = os.path.join(MINI, "tokens.json")
SHARED_MAP_STYLE = os.path.join(SKILL, "assets", "templates", "map-style.md")
CHAPTERS = {f"tutorial/{name}" for name in os.listdir(os.path.join(SKILL, "assets", "templates", "tutorial"))}   # in every print project
NAME = "mini-sheet"


def scaffold_into(out: str, tokens: str = TOKENS, product: str = "Sheet", name: str = NAME, template: str = "sheet-inset", **more) -> list:
    return scaffold.scaffold(template, tokens, out, product, name, **more)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def tree(folder: str) -> dict:
    """{relative path: bytes} of every file below `folder`."""
    found = {}
    for here, _, names in os.walk(folder):
        for name in names:
            with open(os.path.join(here, name), "rb") as f:
                found[os.path.relpath(os.path.join(here, name), folder)] = f.read()
    return found


def run_script(*argv: str, cwd: str = None, env: dict = None):
    """Run a script with this Python. PROJ_DEBUG=0 unless set: PROJ would print its grid notes ("hgridshift: could not find
    required grid(s)") to stderr for every transformation that wants a grid the machine lacks (see qgis_test.run_qgis)."""
    return subprocess.run([sys.executable, *argv], capture_output=True, cwd=cwd, env={"PROJ_DEBUG": "0", **os.environ, **(env or {})})


def text(result) -> str:
    return result.stdout.decode("utf-8", "replace") + result.stderr.decode("utf-8", "replace")


class ScaffoldTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-scaffold-")
        self.out = os.path.join(self.tmp, "project")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_slots_filled(self):
        written = scaffold_into(self.out)
        self.assertTrue(written)
        for path in written:
            self.assertNotIn("{{", read(path), path)
        files = {os.path.relpath(path, self.out).replace(os.sep, "/") for path in written}
        self.assertEqual(files, {"build_project.py", "README.md", "Makefile", "data-sources.yaml", ".claude/rules/map-style.md",
                                 "models/prepare_layer.model3", *CHAPTERS})
        build = read(os.path.join(self.out, "build_project.py"))
        self.assertIn(json.dumps(SCRIPTS), build)                       # the absolute path of the skill's scripts/
        self.assertIn(f'"{NAME}"', build)
        readme = read(os.path.join(self.out, "README.md"))
        for value in ("Sheet", "A4 landscape", "1:25000", "EPSG:25833", NAME):
            self.assertIn(value, readme)

    def test_the_python_slots_survive_a_backslash_and_a_quote(self):
        # a Windows path in {{skill_scripts}} must not turn into escapes in build_project.py
        scaffold_into(self.out)
        build = read(os.path.join(self.out, "build_project.py"))
        compile(build, "build_project.py", "exec")                     # a syntax error would be a broken slot
        self.assertEqual(scaffold.fill('x = "{{a}}"', {"a": 'C:\\Users\\a "b"'}, python=True), 'x = "C:\\\\Users\\\\a \\"b\\""')

    def test_scaffold_never_overwrites(self):
        scaffold_into(self.out)
        before = tree(self.out)
        again = run_script(os.path.join(SCRIPTS, "scaffold.py"), "--template", "sheet-inset", "--tokens", TOKENS, "--product", "Sheet",
                           "--name", NAME, "--out", self.out)
        self.assertEqual(again.returncode, 1, text(again))
        listed = text(again)
        for name in ("build_project.py", "README.md", "Makefile", "data-sources.yaml", "map-style.md"):
            self.assertIn(name, listed)
        self.assertEqual(tree(self.out), before)

    def test_one_existing_file_stops_everything_before_the_first_write(self):
        os.makedirs(self.out)
        mine = os.path.join(self.out, "data-sources.yaml")
        with open(mine, "w", encoding="utf-8") as f:
            f.write("my own\n")
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold_into(self.out)
        self.assertIn(mine, "\n".join(raised.exception.lines))
        self.assertEqual(tree(self.out), {"data-sources.yaml": b"my own\n"})       # nothing else was written

    def test_an_existing_file_where_a_folder_is_needed_is_a_conflict(self):
        os.makedirs(self.out)
        with open(os.path.join(self.out, ".claude"), "w", encoding="utf-8") as f:
            f.write("a file, not a folder\n")
        with self.assertRaises(scaffold.Refused):
            scaffold_into(self.out)
        self.assertEqual(sorted(tree(self.out)), [".claude"])

    def test_a_file_that_is_not_scaffolded_stays(self):
        os.makedirs(os.path.join(self.out, "design"))
        for rel in ("meine-mini-sheet.qgz", os.path.join("design", "tokens.json")):
            with open(os.path.join(self.out, rel), "w", encoding="utf-8") as f:
                f.write("hand work\n")
        scaffold_into(self.out)
        self.assertEqual(read(os.path.join(self.out, "meine-mini-sheet.qgz")), "hand work\n")
        self.assertEqual(read(os.path.join(self.out, "design", "tokens.json")), "hand work\n")

    def test_data_sources_stub_per_content_class(self):
        scaffold_into(self.out)
        ds = datasources.load(os.path.join(self.out, "data-sources.yaml"))
        T = tokens_io.load(TOKENS)
        classes = list(datasources.content_classes(T))
        self.assertEqual(sorted(entry["content"] for entry in ds["layers"]), sorted(classes))
        self.assertEqual(sorted(entry["id"] for entry in ds["layers"]), sorted(classes))
        self.assertEqual(ds["formatVersion"], "1.0")
        self.assertEqual({k: ds["project"][k] for k in ("name", "crs", "scale")}, {"name": "Sheet", "crs": "EPSG:25833", "scale": "1:25000"})
        geometry = {entry["id"]: entry["geometry"] for entry in ds["layers"]}
        self.assertEqual(geometry, {"water": "polygon", "wood": "polygon", "heath": "polygon", "road": "line", "track": "line",
                                    "chapel": "point", "place": "point"})
        order = [entry["id"] for entry in ds["layers"]]
        self.assertLess(order.index("heath"), order.index("road"))        # surfaces first, then lines, then points: bottom to top
        self.assertLess(order.index("track"), order.index("chapel"))
        place = next(entry for entry in ds["layers"] if entry["id"] == "place")
        self.assertIn("labels", place)                                     # a label class needs the labels of its layer
        self.assertNotIn("labels", next(entry for entry in ds["layers"] if entry["id"] == "water"))
        for entry in ds["layers"]:
            for key in datasources.LAYER_KEYS:
                self.assertIn(key, entry, f"{entry['id']}: {key}")
            self.assertIn("floor", entry)
        errors, _ = datasources.validate(ds, T)          # what is left is what the user fills in: the extent, the floors, a typography
        self.assertEqual([e for e in errors if "floor." not in e and "project.extent" not in e and "typography" not in e], [])

    def test_data_sources_says_that_fetch_writes_the_layer_and_both_floors_count_it(self):
        scaffold_into(self.out)
        text_ = read(os.path.join(self.out, "data-sources.yaml"))
        self.assertIn("fetch and prepare both work on the one `file` / `layer`", text_)
        self.assertIn("floor", text_)
        readme = read(os.path.join(self.out, "README.md"))
        self.assertRegex(readme, r"`fetch` writes the layer into `file`/`layer`")
        self.assertRegex(readme, r"`prepare` works on it in place")
        self.assertRegex(readme, r"both floors count `file`/`layer`")

    def test_readme_names_the_direction_of_the_sheet_y_axis(self):
        scaffold_into(self.out)
        readme = read(os.path.join(self.out, "README.md"))
        self.assertIn("lower-left corner", readme)
        self.assertIn("without mirroring", readme)
        self.assertIn("large residual", readme)

    def test_map_style_is_the_shared_template_and_not_stored_a_third_time(self):
        scaffold_into(self.out)
        self.assertEqual(read(os.path.join(self.out, ".claude", "rules", "map-style.md")), read(SHARED_MAP_STYLE))
        stored = [os.path.join(here, name) for here, _, names in os.walk(os.path.join(SKILL, "templates")) for name in names
                  if name == "map-style.md"]
        self.assertEqual(stored, [])                                       # R17: one source, no drift

    def tokens_in_design_folder(self) -> tuple:
        """(tokens path, map folder): the tokens copied to <tmp>/map/design/tokens.json."""
        map_folder = os.path.join(self.tmp, "map")
        os.makedirs(os.path.join(map_folder, "design"))
        tokens = os.path.join(map_folder, "design", "tokens.json")
        shutil.copy(TOKENS, tokens)
        return tokens, map_folder

    def test_map_rule_also_in_map_folder(self):                                # E5
        tokens, map_folder = self.tokens_in_design_folder()
        out = os.path.join(map_folder, "sheet")
        written = scaffold_into(out, tokens=tokens)
        in_map = os.path.join(map_folder, ".claude", "rules", "map-style.md")
        self.assertEqual(scaffold.map_rule_target(tokens), in_map)
        self.assertIn(in_map, written)
        with open(in_map, "rb") as a, open(os.path.join(out, ".claude", "rules", "map-style.md"), "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_map_rule_kept_when_present(self):                                # E5: no refusal, a line
        tokens, map_folder = self.tokens_in_design_folder()
        in_map = os.path.join(map_folder, ".claude", "rules", "map-style.md")
        os.makedirs(os.path.dirname(in_map))
        with open(in_map, "wb") as f:
            f.write(b"my own rule\n")
        out = os.path.join(map_folder, "sheet")
        result = run_script(os.path.join(SCRIPTS, "scaffold.py"), "--template", "sheet-inset", "--tokens", tokens, "--product", "Sheet",
                            "--name", NAME, "--out", out)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertIn(f"kept {in_map} (exists)\n", text(result))
        self.assertNotIn("wrote ../.claude", text(result))
        with open(in_map, "rb") as f:
            self.assertEqual(f.read(), b"my own rule\n")
        self.assertTrue(os.path.isfile(os.path.join(out, ".claude", "rules", "map-style.md")))
        self.assertNotIn(in_map, scaffold_into(os.path.join(map_folder, "second"), tokens=tokens))     # kept: not among the paths written

    def test_a_file_where_the_map_rule_needs_a_folder_is_a_conflict(self):
        tokens, map_folder = self.tokens_in_design_folder()
        with open(os.path.join(map_folder, ".claude"), "w", encoding="utf-8") as f:
            f.write("a file, not a folder\n")
        out = os.path.join(map_folder, "sheet")
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold_into(out, tokens=tokens)
        self.assertIn(os.path.join(map_folder, ".claude"), "\n".join(raised.exception.lines))
        self.assertFalse(os.path.exists(out))

    def test_no_map_rule_outside_design_folder(self):                          # E5
        other = os.path.join(self.tmp, "map", "style")
        os.makedirs(other)
        tokens = os.path.join(other, "tokens.json")
        shutil.copy(TOKENS, tokens)
        self.assertIsNone(scaffold.map_rule_target(tokens))
        out = os.path.join(self.tmp, "map", "sheet")
        written = scaffold_into(out, tokens=tokens)
        self.assertEqual(sorted(tree(self.tmp)), sorted(os.path.relpath(p, self.tmp) for p in
                                                        [tokens, *written]))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "map", ".claude")))

    def test_the_map_rule_of_a_project_inside_the_map_folder_is_written_once(self):
        tokens, map_folder = self.tokens_in_design_folder()
        written = scaffold_into(map_folder, tokens=tokens)                      # out is the map folder: one rule, not a conflict
        self.assertEqual(written.count(os.path.join(map_folder, ".claude", "rules", "map-style.md")), 1)

    def test_the_slots_of_a_template_are_the_known_ones(self):
        for here, _, names in os.walk(os.path.join(SKILL, "templates")):
            for name in names:
                if name.endswith(".pyc"):
                    continue
                found = set(re.findall(r"\{\{(\w+)\}\}", read(os.path.join(here, name))))
                self.assertLessEqual(found, set(scaffold.SLOTS), os.path.join(here, name))

    def test_legacy_tokens_are_refused_and_nothing_is_written(self):
        legacy = os.path.join(self.tmp, "legacy.json")
        data = json.loads(read(TOKENS))
        del data["$extensions"]["de.sternprodukt"]["formatVersion"]
        with open(legacy, "w", encoding="utf-8") as f:
            json.dump(data, f)
        result = run_script(os.path.join(SCRIPTS, "scaffold.py"), "--template", "sheet-inset", "--tokens", legacy, "--product", "Sheet",
                            "--name", NAME, "--out", self.out)
        self.assertEqual(result.returncode, 1, text(result))
        self.assertIn("*Migrating a project*", text(result))
        self.assertIn("nothing written", text(result))
        self.assertFalse(os.path.exists(self.out))

    def test_an_unknown_product_lists_the_products(self):
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold_into(self.out, product="Poster")
        message = "\n".join(raised.exception.lines)
        self.assertIn("Sheet", message)
        self.assertIn("Web", message)
        self.assertFalse(os.path.exists(self.out))

    def test_a_screen_product_is_no_sheet(self):
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold_into(self.out, product="Web")
        self.assertIn("print", "\n".join(raised.exception.lines))

    def test_the_medium_of_the_product_is_tied_to_the_template(self):
        T = tokens_io.load(TOKENS)
        self.assertEqual(scaffold.MEDIA, {"sheet-inset": "print", "town-plan": "print", "atlas": "print", "web-map": "screen"})
        self.assertEqual(scaffold.product_named(T, "Sheet", "sheet-inset")["scale"], "1:25000")
        self.assertEqual(scaffold.product_named(T, "Web", "web-map")["scale"], "zoom 12 to 16")
        for name, template, medium in (("Web", "sheet-inset", "print"), ("Sheet", "web-map", "screen")):
            with self.assertRaises(scaffold.Refused, msg=f"{name} for {template}") as raised:
                scaffold.product_named(T, name, template)
            self.assertIn(f"{template} is for a {medium} product", "\n".join(raised.exception.lines))

    def test_a_screen_product_needs_a_format_and_a_zoom_range(self):
        T = tokens_io.load(TOKENS)
        web = next(p for p in ext(T.data)["tailoring"]["brief"]["products"] if p["name"] == "Web")
        for key, value, word in (("format", "", "format"), ("scale", "1:25000", "zoom range"), ("scale", "zoom 16 to 12", "zoom range"),
                                 ("scale", 'zoom 1 to 2"; rm -rf', "zoom range"), ("scale", "zoom 12 to 40", "zoom range")):
            with self.subTest(key=key, value=value):
                changed = dict(web)
                changed[key] = value
                T.data["$extensions"]["de.sternprodukt"]["tailoring"]["brief"]["products"] = [changed]
                with self.assertRaises(scaffold.Refused) as raised:
                    scaffold.product_named(T, "Web", "web-map")
                self.assertIn(word, "\n".join(raised.exception.lines))

    def brief_without_format_and_scale(self) -> str:
        data = json.loads(read(TOKENS))
        for product in data["$extensions"]["de.sternprodukt"]["tailoring"]["brief"]["products"]:
            if product["name"] == "Sheet":
                product.pop("format")
                product["scale"] = "open"                     # as imhof writes what nobody said (probe.md)
        path = os.path.join(self.tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return path

    def test_format_and_scale_from_the_command_line_scaffold_a_product_the_brief_leaves_open(self):    # final review I2
        tokens = self.brief_without_format_and_scale()
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold_into(self.out, tokens=tokens)
        self.assertIn("has no format", "\n".join(raised.exception.lines))
        self.assertFalse(os.path.exists(self.out))
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold_into(self.out, tokens=tokens, format="A3 portrait", scale="25000")
        self.assertIn("scale '25000' is not a scale like 1:25000", "\n".join(raised.exception.lines))
        self.assertFalse(os.path.exists(self.out))
        scaffold_into(self.out, tokens=tokens, format="A3 portrait", scale="1:10000")
        self.assertIn('FORMAT = "A3 portrait"', read(os.path.join(self.out, "build_project.py")))
        self.assertIn("scale: \"1:10000\"", read(os.path.join(self.out, "data-sources.yaml")))
        self.assertIn("A3 portrait, scale 1:10000", read(os.path.join(self.out, "README.md")))
        self.assertNotIn("FORMAT", read(tokens))                        # the tokens stay as they were
        self.assertNotIn("1:10000", read(tokens))

    def test_the_probe_says_what_to_do_with_a_product_without_format_or_scale(self):
        section = read(os.path.join(SKILL, "references", "probe.md")).partition("## A product without format or scale")[2]
        section = section.partition("\n## ")[0]
        for part in ("Ask first", "round-1", "`assumptions`", "--format", "--scale", "not from the brief", "`findings.md`",
                     "`probe: <product> skipped, no format/scale in the brief`"):
            self.assertIn(part, section)

    def test_the_cli_names_a_format_and_a_scale_that_are_not_from_the_brief(self):
        tokens = self.brief_without_format_and_scale()
        result = run_script(os.path.join(SCRIPTS, "scaffold.py"), "--template", "sheet-inset", "--tokens", tokens, "--product", "Sheet",
                            "--name", NAME, "--out", self.out, "--format", "A4 landscape", "--scale", "1:25000")
        self.assertEqual(result.returncode, 0, text(result))
        self.assertIn('format "A4 landscape" from --format, not from the brief: record it as an assumption\n', text(result))
        self.assertIn('scale "1:25000" from --scale, not from the brief: record it as an assumption\n', text(result))
        plain = run_script(os.path.join(SCRIPTS, "scaffold.py"), "--template", "sheet-inset", "--tokens", TOKENS, "--product", "Sheet",
                           "--name", NAME, "--out", os.path.join(self.tmp, "plain"))
        self.assertNotIn("not from the brief", text(plain))

    def test_an_unknown_template_lists_the_templates(self):
        with self.assertRaises(scaffold.Refused) as raised:
            scaffold.scaffold("schematic", TOKENS, self.out, "Sheet", NAME)
        self.assertIn("sheet-inset", "\n".join(raised.exception.lines))

    def test_a_name_that_is_not_a_slug_or_starts_with_meine_is_refused(self):
        for bad in ("two words", "../x", "meine-karte", ""):
            with self.assertRaises(scaffold.Refused, msg=bad):
                scaffold_into(self.out, name=bad)
        self.assertFalse(os.path.exists(self.out))

    def test_a_relative_out_is_checked_like_an_absolute_one(self):
        argv = ("--template", "sheet-inset", "--tokens", TOKENS, "--product", "Sheet", "--name", NAME, "--out", "project")
        first = run_script(os.path.join(SCRIPTS, "scaffold.py"), *argv, cwd=self.tmp)
        self.assertEqual(first.returncode, 0, text(first))
        again = run_script(os.path.join(SCRIPTS, "scaffold.py"), *argv, cwd=self.tmp)
        self.assertEqual(again.returncode, 1, text(again))
        self.assertIn("15 file(s) exist already", text(again))

    def test_the_cli_reports_what_it_wrote(self):
        result = run_script(os.path.join(SCRIPTS, "scaffold.py"), "--template", "sheet-inset", "--tokens", TOKENS, "--product", "Sheet",
                            "--name", NAME, "--out", self.out)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertIn(f"scaffolded sheet-inset for \"Sheet\" into {self.out}: 15 files", text(result))
        self.assertIn("wrote data-sources.yaml", text(result))

    def test_the_tokens_path_in_the_build_is_relative_to_the_project(self):
        os.makedirs(os.path.join(self.out, "design"))
        shutil.copy(TOKENS, os.path.join(self.out, "design", "tokens.json"))
        scaffold_into(self.out, tokens=os.path.join(self.out, "design", "tokens.json"))
        self.assertIn('TOKENS = "design/tokens.json"', read(os.path.join(self.out, "build_project.py")))

    def test_the_build_counts_pages_and_sheets_in_the_singular_and_the_plural(self):
        import importlib.util
        scaffold_into(self.out)
        spec = importlib.util.spec_from_file_location("kanevas_sheet_build", os.path.join(self.out, "build_project.py"))
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)                     # stdlib only until QGIS starts
        self.assertEqual([build.counted(n, "page") for n in (1, 2, 9)], ["1 page", "2 pages", "9 pages"])
        self.assertEqual(build.counted(1, "sheet"), "1 sheet")

    def test_the_build_stops_with_the_one_stop_of_the_skill(self):       # R12: the web map's builds share it too
        import importlib.util
        import qgis_run
        scaffold_into(self.out)
        spec = importlib.util.spec_from_file_location("kanevas_sheet_build_stop", os.path.join(self.out, "build_project.py"))
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        self.assertIs(build.Stop, qgis_run.Stop)


class BuildRefusalTest(unittest.TestCase):
    def test_build_refuses_meine_as_out(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-scaffold-") as tmp:
            out = os.path.join(tmp, "project")
            scaffold_into(out)
            mine = os.path.join(out, "meine-mini-sheet.qgz")
            with open(mine, "w", encoding="utf-8") as f:
                f.write("hand work\n")
            for target in ("meine-mini-sheet.qgz", os.path.join("sub", "Meine-x.qgz"), mine):
                result = run_script(os.path.join(out, "build_project.py"), "--stage", "1", "--out", target, cwd=out)
                self.assertNotEqual(result.returncode, 0, text(result))
                self.assertIn("meine-", text(result))
            self.assertEqual(read(mine), "hand work\n")
            self.assertEqual(sorted(tree(out)), sorted(["build_project.py", "README.md", "Makefile", "data-sources.yaml",
                                                         os.path.join(".claude", "rules", "map-style.md"), os.path.join("models", "prepare_layer.model3"),
                                                         "meine-mini-sheet.qgz", *(os.path.join(*chapter.split("/")) for chapter in CHAPTERS)]))

    def test_build_without_qgis_exits_3_with_the_message(self):            # E7
        import qgis_run
        with tempfile.TemporaryDirectory(prefix="kanevas-scaffold-") as tmp:
            out = os.path.join(tmp, "project")
            scaffold_into(out)
            before = tree(out)
            result = run_script(os.path.join(out, "build_project.py"), "--stage", "1", cwd=out, env={"KANEVAS_NO_QGIS": "1"})
            self.assertEqual(result.returncode, qgis_run.NO_QGIS_EXIT, text(result))
            self.assertIn(qgis_run.missing_message(), text(result).splitlines())
            self.assertNotIn("Traceback", text(result))
            self.assertEqual(tree(out), before)

    def test_a_moved_kanevas_stops_with_one_line_and_kanevas_scripts_finds_it(self):     # final review I1
        import qgis_run
        with tempfile.TemporaryDirectory(prefix="kanevas-scaffold-") as tmp:
            gone = os.path.join(tmp, "cache", "kanevas", "0.10.0", "scripts")
            line = f"kanevas scripts not found at {gone}: set KANEVAS_SCRIPTS to the scripts/ folder of the installed kanevas"
            for template, product, scripts in (("sheet-inset", "Sheet", ("build_project.py",)), ("town-plan", "Sheet", ("build_project.py",)),
                                               ("web-map", "Web", ("build_tiles.py", "build_glyphs.py"))):
                out = os.path.join(tmp, template)
                scaffold.scaffold(template, TOKENS, out, product, NAME)
                for script in scripts:
                    with self.subTest(script=script):
                        moved = run_script(os.path.join(out, script), cwd=out, env={"KANEVAS_SCRIPTS": gone})
                        self.assertEqual(moved.returncode, 3, text(moved))
                        self.assertEqual(text(moved), line + "\n")
                        path = os.path.join(out, script)                      # the baked path is the old version's
                        with open(path, encoding="utf-8") as f:
                            body = f.read()
                        with open(path, "w", encoding="utf-8") as f:
                            f.write(body.replace(json.dumps(SCRIPTS)[1:-1], json.dumps(gone)[1:-1]))
                        self.assertEqual(text(run_script(path, cwd=out)), line + "\n")
                found = run_script(os.path.join(out, scripts[0]), *(("--stage", "1") if template != "web-map" else ("--help",)), cwd=out,
                                   env={"KANEVAS_SCRIPTS": SCRIPTS, "KANEVAS_NO_QGIS": "1"})
                if template != "web-map":
                    self.assertEqual(found.returncode, qgis_run.NO_QGIS_EXIT, text(found))
                self.assertNotIn("kanevas scripts not found", text(found))
                self.assertNotIn("Traceback", text(found))

    @unittest.skipUnless(shutil.which("make"), "make not installed")
    def test_the_makefiles_take_kanevas_scripts_and_quote_the_tokens(self):         # final review I1, minor 4
        with tempfile.TemporaryDirectory(prefix="kanevas-scaffold-") as tmp:
            for template, product in (("sheet-inset", "Sheet"), ("town-plan", "Sheet"), ("web-map", "Web")):
                out = os.path.join(tmp, template)
                scaffold.scaffold(template, TOKENS, out, product, NAME)
                makefile = read(os.path.join(out, "Makefile"))
                self.assertIn(f"ifeq ($(strip $(KANEVAS_SCRIPTS)),)\noverride KANEVAS_SCRIPTS := {SCRIPTS}\nendif\nexport KANEVAS_SCRIPTS\n", makefile)
                self.assertIn('SCRIPTS ?= "$(KANEVAS_SCRIPTS)"\n', makefile)
                self.assertRegex(makefile, r'\nTOKENS +:= "[^"\n]+"\n')
                dry = subprocess.run(["make", "-n", "check"], capture_output=True, cwd=out,
                                     env={**os.environ, "KANEVAS_SCRIPTS": "/new/kanevas/scripts"})
                self.assertEqual(dry.returncode, 0, text(dry))
                self.assertIn('"/new/kanevas/scripts"/qgis_run.py run "/new/kanevas/scripts"/datasources.py', text(dry))


    @unittest.skipUnless(shutil.which("make"), "make not installed")
    def test_empty_kanevas_scripts_uses_baked_path(self):                    # as the Python scripts: empty is unset
        with tempfile.TemporaryDirectory(prefix="kanevas-scaffold-") as tmp:
            for template, product in (("sheet-inset", "Sheet"), ("town-plan", "Sheet"), ("web-map", "Web")):
                out = os.path.join(tmp, template)
                scaffold.scaffold(template, TOKENS, out, product, NAME)
                for how, env, argv in (("environment", {"KANEVAS_SCRIPTS": ""}, []), ("command line", {}, ["KANEVAS_SCRIPTS="])):
                    with self.subTest(template=template, how=how):
                        dry = subprocess.run(["make", "-n", "check", *argv], capture_output=True, cwd=out, env={**os.environ, **env})
                        self.assertEqual(dry.returncode, 0, text(dry))
                        self.assertIn(f'"{SCRIPTS}"/qgis_run.py run "{SCRIPTS}"/datasources.py', text(dry))


    def test_scaffold_copies_model(self):                                      # E6: every project gets the prepare model
        model = os.path.join(SKILL, "assets", "models", "prepare_layer.model3")
        with tempfile.TemporaryDirectory(prefix="kanevas-scaffold-") as tmp:
            for template, product in (("sheet-inset", "Sheet"), ("town-plan", "Sheet"), ("web-map", "Web")):
                out = os.path.join(tmp, template)
                written = scaffold.scaffold(template, TOKENS, out, product, NAME)
                target = os.path.join(out, "models", "prepare_layer.model3")
                self.assertIn(target, written, template)
                with open(model, "rb") as source, open(target, "rb") as copy:
                    self.assertEqual(copy.read(), source.read(), template)         # byte for byte: it is not a template
                self.assertNotIn("{{", read(target))

    def test_the_readmes_name_make_fetch_make_prepare_and_the_model_parameters(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-scaffold-") as tmp:
            for template, product in (("sheet-inset", "Sheet"), ("town-plan", "Sheet"), ("web-map", "Web")):
                out = os.path.join(tmp, template)
                scaffold.scaffold(template, TOKENS, out, product, NAME)
                readme = read(os.path.join(out, "README.md"))
                for text_ in ("make fetch", "make prepare", "LAYER=", "models/prepare_layer.model3", "`CRS`", "`EXTENT`"):
                    self.assertIn(text_, readme, f"{template}: {text_}")

    @unittest.skipUnless(shutil.which("make"), "make not installed")
    def test_make_prepare_target_runs_run_steps(self):
        with tempfile.TemporaryDirectory(prefix="kanevas-scaffold-") as tmp:
            for template, product in (("sheet-inset", "Sheet"), ("town-plan", "Sheet"), ("web-map", "Web")):
                out = os.path.join(tmp, template)
                scaffold.scaffold(template, TOKENS, out, product, NAME)
                for step in ("fetch", "prepare"):
                    with self.subTest(template=template, step=step):
                        every = subprocess.run(["make", "-n", step], capture_output=True, cwd=out)
                        self.assertEqual(every.returncode, 0, text(every))
                        self.assertRegex(text(every), re.escape(f'"{SCRIPTS}"/qgis_run.py run "{SCRIPTS}"/run_steps.py data-sources.yaml {step}') + " ?\n")
                        self.assertNotIn("--layer", text(every))
                        one = subprocess.run(["make", "-n", step, "LAYER=roads"], capture_output=True, cwd=out)
                        self.assertEqual(one.returncode, 0, text(one))
                        self.assertIn(f'run_steps.py data-sources.yaml {step} --layer roads\n', text(one))
                        self.assertRegex(read(os.path.join(out, "Makefile")), rf"(?m)^#   make {step} ")      # listed in the head


def prepare_mini(tmp: str, edit=None, template: str = "sheet-inset") -> str:
    """Scaffold the mini project (from `template`, a print template) into tmp/project, with its tokens in design/, its real
    data-sources.yaml and its GeoPackage. The scaffolded data-sources.yaml is a stub the user fills in; the test fills it with
    the mini one (the user's hand)."""
    out = os.path.join(tmp, "project")
    os.makedirs(os.path.join(out, "design"))
    shutil.copy(TOKENS, os.path.join(out, "design", "tokens.json"))
    shutil.copytree(os.path.join(MINI, "symbols"), os.path.join(out, "design", "symbols"))
    scaffold_into(out, tokens=os.path.join(out, "design", "tokens.json"), template=template)
    shutil.copy(os.path.join(MINI, "data-sources.yaml"), os.path.join(out, "data-sources.yaml"))
    make_fixture.make(out)
    if edit is not None:
        edit(out)
    return out


def build(out: str, stage: int, *more: str, env: dict = None):
    return run_script(os.path.join(out, "build_project.py"), "--stage", str(stage), *more, cwd=out, env=env)


# Reads a built project in a QGIS subprocess → one JSON line. argv[1] is the .qgz
READ = '''
import json, sys
import qgis_run
qgis_run.start()
from qgis.core import QgsProject, QgsExpressionContextUtils, QgsVectorLayer
project = QgsProject()
assert project.read(sys.argv[1]), "cannot read " + sys.argv[1]
layers = {l.customProperty("kanevas/layer"): l for l in project.mapLayers().values()}
view = project.viewSettings().defaultViewExtent()
scope = QgsExpressionContextUtils.projectScope(project)

def labels(layer):
    out = {}
    manager = layer.styleManager()
    for style in manager.styles():
        manager.setCurrentStyle(style)
        out[style] = layer.labelsEnabled()
    manager.setCurrentStyle("default")
    return out

print(json.dumps({
    "crs": project.crs().authid(),
    "extent": [view.xMinimum(), view.yMinimum(), view.xMaximum(), view.yMaximum()],
    "layers": sorted(layers),
    "tree": [n.layer().customProperty("kanevas/layer") for n in project.layerTreeRoot().findLayers()],
    "themes": sorted(project.mapThemeCollection().mapThemes()),
    "variable": scope.variable("tok_role_map_water"),
    "styles": {i: sorted(l.styleManager().styles()) for i, l in layers.items()},
    "labels": {i: labels(l) for i, l in layers.items() if l.labeling() is not None},
    "operations": len(project.transformContext().coordinateOperations()),
    "valid": all(l.isValid() for l in layers.values()),
}))
'''


@needs_qgis
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class StagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="kanevas-stages-")
        cls.out = prepare_mini(cls.tmp)
        cls.qgz = os.path.join(cls.out, f"{NAME}.qgz")
        cls.runs, cls.read, cls.pngs = {}, {}, {}
        for stage in (1, 2, 3):
            cls.runs[stage] = build(cls.out, stage)
            assert cls.runs[stage].returncode == 0, text(cls.runs[stage])
            cls.read[stage] = cls.read_project(cls.qgz)
            with open(os.path.join(cls.out, "stages", f"{stage}.png"), "rb") as f:
                cls.pngs[stage] = f.read()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @staticmethod
    def read_project(path: str) -> dict:
        status, out, err = run_qgis(READ, path)
        assert status == 0, err
        return json.loads(out.strip().splitlines()[-1])

    def test_stage_1_has_the_layers_in_order_the_crs_and_the_extent(self):
        found = self.read[1]
        self.assertEqual(found["crs"], "EPSG:25833")
        self.assertEqual(found["extent"], [400000, 5800000, 406000, 5804000])
        self.assertEqual(found["layers"], sorted(["landcover", "water", "roads", "sights", "places", "streets"]))
        self.assertEqual(found["tree"], ["streets", "places", "sights", "roads", "water", "landcover"])   # the first layer of the file at the bottom
        self.assertTrue(found["valid"])
        self.assertEqual(found["themes"], [])                         # the themes come with stage 2
        self.assertIn("stage 1", text(self.runs[1]))
        self.assertTrue(self.pngs[1].startswith(b"\x89PNG"))

    def test_stage_2_adds_variables_styles_ground_and_themes(self):
        found = self.read[2]
        self.assertEqual(found["themes"], ["greyscale", "print", "screen"])
        self.assertEqual(found["variable"], "#8fb8d8")
        self.assertIn("ground", found["layers"])
        self.assertEqual(found["tree"][-1], "ground")
        self.assertEqual(set(map(tuple, found["styles"].values())), {("default", "greyscale")})
        self.assertNotEqual(self.pngs[2], self.pngs[1])

    def test_stage_2_logs_the_else_count_of_the_landcover(self):
        lines = text(self.runs[2]).splitlines()
        self.assertIn("else: 1 feature(s) in landcover", lines)
        self.assertIn("else: 0 feature(s) in roads", lines)
        self.assertFalse([line for line in lines if line.startswith("else:") and "places" in line])    # one class, no else rule

    def test_stage_2_leaves_the_labels_off_and_stage_3_turns_them_on(self):
        off, on = {"default": False, "greyscale": False}, {"default": True, "greyscale": True}
        self.assertEqual(self.read[2]["labels"], {"places": off, "streets": off})
        self.assertEqual(self.read[3]["labels"], {"places": on, "streets": on})
        self.assertIn("labels: 2 layer(s)", text(self.runs[3]))
        self.assertTrue(self.pngs[3] != self.pngs[2], "stage 3 draws no label")   # a label-only class (place) draws its labels

    def test_each_stage_writes_its_preview_and_the_project_and_the_assets_only(self):
        files = [f.replace(os.sep, "/") for f in tree(self.out)]
        for stage in (1, 2, 3):
            self.assertIn(f"stages/{stage}.png", files)
        self.assertIn("stages/ground.gpkg", files)
        self.assertIn("design/build/project-variables.json", files)
        top = {f for f in files if "/" not in f}
        self.assertEqual(top, {f"{NAME}.qgz", "build_project.py", "README.md", "Makefile", "data-sources.yaml", "mini.gpkg"})
        self.assertEqual({f.split("/")[0] for f in files if "/" in f}, {"stages", "design", ".claude", "models", "tutorial"})


@needs_qgis
@unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
class StageOptionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kanevas-stages-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def png_size(self, path: str) -> tuple:
        import struct
        with open(path, "rb") as f:
            head = f.read(24)
        return struct.unpack(">II", head[16:24])

    def test_bbox_renders_the_probe_and_leaves_the_project_extent(self):
        out = prepare_mini(self.tmp)
        result = build(out, 1, "--bbox", "401000,5801000,402000,5802000")
        self.assertEqual(result.returncode, 0, text(result))
        width, height = self.png_size(os.path.join(out, "stages", "1.png"))      # 1 km at 1:25000 is 40 mm, 157 px at 100 dpi
        self.assertEqual((width, height), (157, 157))
        found = StagesTest.read_project(os.path.join(out, f"{NAME}.qgz"))
        self.assertEqual(found["extent"], [400000, 5800000, 406000, 5804000])

    def test_bbox_is_checked(self):
        out = prepare_mini(self.tmp)
        for bad in ("1,2,3", "5,5,4,4", "a,b,c,d", "nan,0,1,1"):
            result = build(out, 1, "--bbox", bad)
            self.assertNotEqual(result.returncode, 0, bad)
            self.assertIn("--bbox", text(result))
        self.assertFalse(os.path.exists(os.path.join(out, f"{NAME}.qgz")))

    def test_frame_json_sets_the_extent(self):
        out = prepare_mini(self.tmp)
        with open(os.path.join(out, "frame.json"), "w", encoding="utf-8") as f:
            json.dump({"scale": 25000, "extent": [401000, 5801000, 405000, 5803000], "fit": {}}, f)
        result = build(out, 1)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertIn("frame.json", text(result))
        self.assertEqual(StagesTest.read_project(os.path.join(out, f"{NAME}.qgz"))["extent"], [401000, 5801000, 405000, 5803000])

    def test_a_broken_floor_stops_stage_1_and_writes_no_project(self):
        def raise_floor(out):
            path = os.path.join(out, "data-sources.yaml")
            with open(path, encoding="utf-8") as f:
                content = f.read()
            with open(path, "w", encoding="utf-8") as f:
                f.write(content.replace("prepare: 4\n", "prepare: 9\n"))
        out = prepare_mini(self.tmp, raise_floor)
        result = build(out, 1)
        self.assertEqual(result.returncode, 4, text(result))
        self.assertIn("floor roads after prepare: 4 < 9", text(result))
        self.assertFalse(os.path.exists(os.path.join(out, f"{NAME}.qgz")))
        self.assertFalse(os.path.exists(os.path.join(out, "stages", "1.png")))

    def test_a_project_crs_other_than_the_data_pins_the_datum_shift(self):
        from qgis_test import run_qgis as run
        code, out_, err = run('''
import qgis_run
qgis_run.start()
from qgis.core import QgsCoordinateReferenceSystem, QgsDatumTransform
print(len(QgsDatumTransform.operations(QgsCoordinateReferenceSystem("EPSG:25833"), QgsCoordinateReferenceSystem("EPSG:31468"))))
''')
        if code != 0 or int(out_.strip().splitlines()[-1]) < 2:
            self.skipTest("no pair with several transformations in this PROJ")

        def other_crs(out):
            path = os.path.join(out, "data-sources.yaml")
            with open(path, encoding="utf-8") as f:
                content = f.read()
            with open(path, "w", encoding="utf-8") as f:
                f.write(content.replace("project:\n  name: Mini\n  crs: EPSG:25833", "project:\n  name: Mini\n  crs: EPSG:31468"))
        out = prepare_mini(self.tmp, other_crs)
        result = build(out, 1)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertIn("datum shift EPSG:25833 -> EPSG:31468 pinned", text(result))
        found = StagesTest.read_project(os.path.join(out, f"{NAME}.qgz"))
        self.assertEqual(found["crs"], "EPSG:31468")
        self.assertEqual(found["operations"], 1)

    def test_the_stub_and_a_broken_frame_stop_with_a_message_not_a_traceback(self):
        out = os.path.join(self.tmp, "stub")
        scaffold_into(out)                                                 # the stub data-sources.yaml: nothing filled in yet
        stub = build(out, 1)
        self.assertEqual(stub.returncode, 1, text(stub))
        self.assertIn("error: layer ", text(stub))
        self.assertNotIn("Traceback", text(stub))
        mini = prepare_mini(os.path.join(self.tmp, "mini"))
        with open(os.path.join(mini, "frame.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        broken = build(mini, 1)
        self.assertEqual(broken.returncode, 1, text(broken))
        self.assertIn("error: cannot read frame.json", text(broken))
        self.assertNotIn("Traceback", text(broken))

    def test_the_assets_go_into_the_project_when_the_tokens_are_elsewhere(self):
        # tokens (an imhof run's design/) outside the project: stage 2 must not write beside them, build/ is the project's own
        run_folder = os.path.join(self.tmp, "run", "design")
        os.makedirs(run_folder)
        shutil.copy(TOKENS, os.path.join(run_folder, "tokens.json"))
        shutil.copytree(os.path.join(MINI, "symbols"), os.path.join(run_folder, "symbols"))
        out = os.path.join(self.tmp, "project")
        scaffold_into(out, tokens=os.path.join(run_folder, "tokens.json"))
        before = tree(os.path.join(self.tmp, "run"))                                  # the scaffold adds the map rule there (E5): the build adds nothing
        self.assertIn('TOKENS = "../run/design/tokens.json"', read(os.path.join(out, "build_project.py")))
        shutil.copy(os.path.join(MINI, "data-sources.yaml"), os.path.join(out, "data-sources.yaml"))
        make_fixture.make(out)
        result = build(out, 2)
        self.assertEqual(result.returncode, 0, text(result))
        self.assertEqual(tree(os.path.join(self.tmp, "run")), before)                  # nothing appeared beside the tokens
        self.assertTrue(os.path.isfile(os.path.join(out, "design", "build", "project-variables.json")))
        self.assertTrue(os.path.isfile(os.path.join(out, "design", "build", "styles", "landcover.qml")))

    def test_stage_2_stops_on_a_data_sources_error_and_writes_no_project(self):
        def break_class(out):
            path = os.path.join(out, "data-sources.yaml")
            with open(path, encoding="utf-8") as f:
                content = f.read()
            with open(path, "w", encoding="utf-8") as f:
                f.write(content.replace("content: chapel", "content: nowhere"))
        out = prepare_mini(self.tmp, break_class)
        result = build(out, 2)
        self.assertEqual(result.returncode, 1, text(result))
        self.assertIn("nowhere", text(result))
        self.assertFalse(os.path.exists(os.path.join(out, f"{NAME}.qgz")))


if __name__ == "__main__":
    unittest.main()
