"""tokens_diff.py: read the token variables back from a saved QGIS project and list what the hand changed.

Run: python3 -m unittest tests.test_tokens_diff -v   (from the skill folder)

The project files of most tests are written by hand (a .qgs with the three variable lists of a real one, a .qgz with it
zipped), so they need no QGIS; one test lets QGIS write the project, sets a variable, saves and reads it back. The
expected variables are project-variables.json of the mini project: tok_role_map_water (a colour, role.map.water),
tok_size_stroke_regular (0.5 mm) and a pt step that the tests add. Everything is in /tmp and removed at the end.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; a NamedTuple is a Struct;
`zipfile.ZipFile` is Zip::File; `hashlib.sha256(bytes).hexdigest` is Digest::SHA256.hexdigest.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import SCRIPTS, needs_qgis, run_qgis  # noqa: E402
import map_assets  # noqa: E402
import tokens_diff  # noqa: E402
import tokens_io  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")
SCRIPT = os.path.join(SCRIPTS, "tokens_diff.py")
IMHOF_BUILD_TOKENS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "imhof", "scripts", "build_tokens.py")

EXPECTED = {
    "tok_role_map_water": {"token": "role.map.water", "value": "#8fb8d8", "unit": None},
    "tok_size_stroke_regular": {"token": "size.stroke.regular", "value": 0.5, "unit": "mm"},
    "tok_size_type_xs": {"token": "size.type.xs", "value": 8, "unit": "pt"},
}


def qgs(variables: dict) -> str:
    """The text of a .qgs with `variables` ({name: text}) as QGIS saves them: under properties/Variables, the lists as plain tags and as <properties name="…">."""
    names = "".join(f"<value>{escape(name)}</value>" for name in variables)
    values = "".join(f"<value>{escape(value)}</value>" for value in variables.values())
    return ('<!DOCTYPE qgis PUBLIC \'http://mrcc.com/qgis.dtd\' \'SYSTEM\'>\n<qgis version="4.4.0" projectname="">\n'
            '  <title></title>\n  <properties name="properties">\n'
            '    <properties name="Gui"><properties name="CanvasColorRedPart" type="int">255</properties></properties>\n'
            '    <properties name="Variables">\n'
            f'      <properties name="variableNames" type="QStringList">{names}</properties>\n'
            f'      <variableNames type="QStringList">{names}</variableNames>\n'
            f'      <properties name="variableValues" type="QStringList">{values}</properties>\n'
            f'      <variableValues type="QStringList">{values}</variableValues>\n'
            '    </properties>\n    <Variables>\n'
            f'      <variableNames type="QStringList">{names}</variableNames>\n'
            f'      <variableValues type="QStringList">{values}</variableValues>\n'
            '    </Variables>\n  </properties>\n</qgis>\n')


def write_qgs(folder: str, variables: dict, name: str = "karte.qgs") -> str:
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(qgs(variables))
    return path


def write_qgz(folder: str, variables: dict, name: str = "karte.qgz") -> str:
    path = os.path.join(folder, name)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("karte.qgs", qgs(variables))
        z.writestr("karte_attachments.zip", b"")
    return path


def write_json(folder: str, data: dict, name: str = "project-variables.json") -> str:
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return path


def sha(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class DiffTest(unittest.TestCase):
    def test_diff_lists_changed_missing_extra(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_qgs(tmp, {"tok_role_map_water": "#112233", "tok_size_stroke_regular": "0.5",
                                   "tok_role_map_wood": "#445566", "my_own": "kept"})
            changes = tokens_diff.diff(tokens_diff.read_variables(path), EXPECTED)
        self.assertEqual(
            [tokens_diff.Change("tok_role_map_water", "role.map.water", "#8fb8d8", "#112233", "changed"),
             tokens_diff.Change("tok_size_type_xs", "size.type.xs", "8pt", None, "missing"),
             tokens_diff.Change("tok_role_map_wood", None, None, "#445566", "extra")],
            changes)

    def test_nothing_to_report_when_the_project_has_the_values(self):
        values = {"tok_role_map_water": "#8FB8D8", "tok_size_stroke_regular": "0.50", "tok_size_type_xs": "8"}
        self.assertEqual(tokens_diff.diff(values, EXPECTED), [])

    def test_a_size_keeps_the_unit_of_its_token(self):
        values = {"tok_role_map_water": "#8fb8d8", "tok_size_stroke_regular": "0.7", "tok_size_type_xs": "9.5"}
        by_token = {c.token: c for c in tokens_diff.diff(values, EXPECTED)}
        self.assertEqual((by_token["size.stroke.regular"].old, by_token["size.stroke.regular"].new), ("0.5mm", "0.7mm"))
        self.assertEqual((by_token["size.type.xs"].old, by_token["size.type.xs"].new), ("8pt", "9.5pt"))

    def test_the_change_is_keyed_on_the_token_path(self):
        """Two tokens differ in a dash only in the variable name; the token path is what the proposal names."""
        expected = {"tok_size_a_b": {"token": "size.a-b", "value": 1, "unit": "pt"}}
        change, = tokens_diff.diff({"tok_size_a_b": "2"}, expected)
        self.assertEqual((change.variable, change.token, change.new), ("tok_size_a_b", "size.a-b", "2pt"))
        self.assertEqual(tokens_diff.proposal(change, "karte.qgz")["to"], "size.a-b")

    def test_a_size_that_is_no_number_is_a_change(self):
        change, = tokens_diff.diff({"tok_role_map_water": "#8fb8d8", "tok_size_stroke_regular": "thick", "tok_size_type_xs": "8"}, EXPECTED)
        self.assertEqual((change.kind, change.old, change.new), ("changed", "0.5mm", "thick"))

    def test_the_proposal_is_an_adapt_decision(self):
        change, = tokens_diff.diff({"tok_role_map_water": "#112233", "tok_size_stroke_regular": "0.5", "tok_size_type_xs": "8"}, EXPECTED)
        self.assertEqual(tokens_diff.proposal(change, "karte.qgz"),
                         {"decision": "adapt", "from": "role.map.water", "to": "role.map.water", "value": "#112233", "by": "user",
                          "reason": "changed in karte.qgz"})

    @unittest.skipUnless(os.path.isfile(IMHOF_BUILD_TOKENS), "imhof is not beside kanevas (a packaged skill)")
    def test_the_proposals_pass_imhofs_tailoring_check(self):
        path = sys.path[:]
        try:
            spec = importlib.util.spec_from_file_location("imhof_build_tokens", IMHOF_BUILD_TOKENS)
            imhof = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(imhof)                    # it puts imhof's scripts/ first on sys.path: put it back after
        finally:
            sys.path[:] = path
        changes = tokens_diff.diff({"tok_role_map_water": "#112233", "tok_size_stroke_regular": "0.7", "tok_size_type_xs": "8"}, EXPECTED)
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        imhof.check_tailoring(T, {"decisions": [tokens_diff.proposal(change, "karte.qgz") for change in changes]})
        self.assertEqual(T.errors, [])

    def test_a_missing_or_extra_variable_has_no_proposal(self):
        changes = tokens_diff.diff({"tok_role_map_water": "#8fb8d8", "tok_size_stroke_regular": "0.5", "tok_role_new": "#000000"}, EXPECTED)
        self.assertEqual({c.kind for c in changes}, {"missing", "extra"})
        self.assertEqual([tokens_diff.proposal(c, "karte.qgz") for c in changes], [None, None])


class ReadTest(unittest.TestCase):
    def test_reads_qgs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_qgs(tmp, {"a": "1", "b": "x & <y>", "c": ""})
            self.assertEqual(tokens_diff.read_variables(path), {"a": "1", "b": "x & <y>", "c": ""})

    def test_reads_qgz_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_qgz(tmp, {"tok_role_map_water": "#112233"})
            self.assertEqual(tokens_diff.read_variables(path), {"tok_role_map_water": "#112233"})

    def test_a_project_without_variables_has_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "leer.qgs")
            with open(path, "w", encoding="utf-8") as f:
                f.write('<qgis version="4.4.0"><title/></qgis>')
            self.assertEqual(tokens_diff.read_variables(path), {})

    def test_what_is_no_project_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            html = os.path.join(tmp, "x.qgs")
            with open(html, "w", encoding="utf-8") as f:
                f.write("<html/>")
            empty_zip = os.path.join(tmp, "y.qgz")
            with zipfile.ZipFile(empty_zip, "w") as z:
                z.writestr("readme.txt", "no project in here")
            broken = os.path.join(tmp, "z.qgs")
            with open(broken, "w", encoding="utf-8") as f:
                f.write("<qgis")
            for path in (html, empty_zip, broken, os.path.join(tmp, "absent.qgz")):
                with self.assertRaises(ValueError, msg=path):
                    tokens_diff.read_variables(path)

    def test_names_and_values_that_do_not_match_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "k.qgs")
            with open(path, "w", encoding="utf-8") as f:
                f.write('<qgis><properties name="properties"><Variables><variableNames type="QStringList"><value>a</value><value>b</value></variableNames>'
                        '<variableValues type="QStringList"><value>1</value></variableValues></Variables></properties></qgis>')
            with self.assertRaises(ValueError):
                tokens_diff.read_variables(path)


class CommandTest(unittest.TestCase):
    def run_cli(self, *args: str, cwd: str | None = None):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8", cwd=cwd)

    def test_the_command_prints_the_changes_and_the_proposals(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = write_qgz(tmp, {"tok_role_map_water": "#112233", "tok_size_stroke_regular": "0.7", "tok_size_type_xs": "8",
                                      "tok_role_map_wood": "#445566"})
            variables = write_json(tmp, EXPECTED)
            result = self.run_cli(project, "--variables", variables)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], "tokens_diff: 3 changes in karte.qgz")
        self.assertIn("changed tok_role_map_water (role.map.water): #8fb8d8 → #112233", lines)
        self.assertIn("changed tok_size_stroke_regular (size.stroke.regular): 0.5mm → 0.7mm", lines)
        self.assertIn("extra tok_role_map_wood: #445566, in the project and not in project-variables.json", lines)
        self.assertIn("proposals for imhof (tailoring decisions):", lines)
        proposals = json.loads(result.stdout.split("proposals for imhof (tailoring decisions):\n", 1)[1])
        self.assertEqual(proposals, [
            {"decision": "adapt", "from": "role.map.water", "to": "role.map.water", "value": "#112233", "by": "user",
             "reason": "changed in karte.qgz"},
            {"decision": "adapt", "from": "size.stroke.regular", "to": "size.stroke.regular", "value": "0.7mm", "by": "user",
             "reason": "changed in karte.qgz"}])

    def test_the_command_says_when_nothing_differs(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = write_qgs(tmp, {"tok_role_map_water": "#8fb8d8", "tok_size_stroke_regular": "0.5", "tok_size_type_xs": "8"})
            result = self.run_cli(project, "--variables", write_json(tmp, EXPECTED), "--check")
        self.assertEqual((result.returncode, result.stdout), (0, "tokens_diff: no change in karte.qgs\n"))

    def test_check_exits_1_on_a_change_and_missing_alone_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = write_qgs(tmp, {"tok_role_map_water": "#8fb8d8", "tok_size_stroke_regular": "0.5"})
            variables = write_json(tmp, EXPECTED)
            plain = self.run_cli(project, "--variables", variables)
            checked = self.run_cli(project, "--variables", variables, "--check")
        self.assertEqual(plain.returncode, 0)
        self.assertEqual(checked.returncode, 1)
        self.assertIn("tokens_diff: 1 change in karte.qgs", checked.stdout)
        self.assertIn("missing tok_size_type_xs (size.type.xs): 8pt, not in the project", checked.stdout)
        self.assertNotIn("proposals for imhof", checked.stdout)

    def test_never_writes_tokens(self):
        """The design folder keeps every file as it was, tokens.json first: the command only prints."""
        with tempfile.TemporaryDirectory() as tmp:
            design = os.path.join(tmp, "design")
            os.makedirs(os.path.join(design, "build"))
            shutil.copy(os.path.join(MINI, "tokens.json"), design)
            variables = write_json(os.path.join(design, "build"), EXPECTED)
            project = write_qgz(tmp, {"tok_role_map_water": "#112233"})
            before = {os.path.join(d, f): sha(os.path.join(d, f)) for d, _, files in os.walk(tmp) for f in files}
            for extra in ((), ("--check",)):
                self.run_cli(project, "--variables", variables, *extra)
            after = {os.path.join(d, f): sha(os.path.join(d, f)) for d, _, files in os.walk(tmp) for f in files}
            self.assertEqual(before, after)
            self.assertEqual(sha(os.path.join(design, "tokens.json")), sha(os.path.join(MINI, "tokens.json")))

    def test_errors_are_a_line_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = write_qgs(tmp, {})
            variables = write_json(tmp, EXPECTED)
            absent = self.run_cli(os.path.join(tmp, "weg.qgz"), "--variables", variables)
            no_json = self.run_cli(project, "--variables", os.path.join(tmp, "weg.json"))
            with open(os.path.join(tmp, "kaputt.json"), "w", encoding="utf-8") as f:
                f.write("{")
            broken = self.run_cli(project, "--variables", os.path.join(tmp, "kaputt.json"))
        for result, what in ((absent, "weg.qgz"), (no_json, "weg.json"), (broken, "kaputt.json")):
            self.assertEqual(result.returncode, 1, what)
            self.assertIn(f"error: ", result.stdout)
            self.assertIn(what, result.stdout)
            self.assertNotIn("Traceback", result.stderr)


@needs_qgis
class RoundTripTest(unittest.TestCase):
    def test_round_trip_with_qgis_written_project(self):
        """The variables of the mini project are set in QGIS, one is changed by hand, the project is saved as .qgz: the diff finds it."""
        T = tokens_io.load(os.path.join(MINI, "tokens.json"))
        variables = map_assets.project_variables(T)
        self.assertIn("tok_role_map_water", variables)
        with tempfile.TemporaryDirectory() as tmp:
            path = write_json(tmp, variables)
            project = os.path.join(tmp, "runde.qgz")
            code, out, err = run_qgis(
                "import json, qgis_run\nqgis_run.start()\n"
                "from qgis.core import QgsExpressionContextUtils, QgsProject\nimport qgis_project\n"
                "p = QgsProject()\nqgis_project.apply_variables(p, json.load(open(sys.argv[1], encoding='utf-8')))\n"
                "QgsExpressionContextUtils.setProjectVariable(p, 'tok_role_map_water', '#010203')\n"
                "QgsExpressionContextUtils.setProjectVariable(p, 'tok_size_stroke_regular', 0.75)\n"
                "QgsExpressionContextUtils.setProjectVariable(p, 'my_own', 'x')\n"
                "assert p.write(sys.argv[2])\n", path, project)
            self.assertEqual(code, 0, err)
            self.assertTrue(zipfile.is_zipfile(project))
            changes = tokens_diff.diff(tokens_diff.read_variables(project), variables)
        self.assertEqual({(c.token, c.kind, c.new) for c in changes},
                         {("role.map.water", "changed", "#010203"), ("size.stroke.regular", "changed", "0.75mm")})


if __name__ == "__main__":
    unittest.main()
