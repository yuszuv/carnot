"""run_steps.py: the `fetch` and `prepare` steps of data-sources.yaml, shell text or a processing model (E6, E7).

Run: python3 -m unittest tests.test_run_steps -v   (from the skill folder)

Each test writes a project into a temporary folder: a copy of the mini data-sources.yaml next to the mini GeoPackage
(tests/make_fixture.py), the layers' steps changed in memory. The model tests add a small GeoPackage of their own,
ways.gpkg (a `ways` layer with tracks and a road, inside, across and outside the extent, and a second layer that must
survive), and copy the skill's model into models/ as scaffold does. They skip without osgeo or qgis_process.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `mock.patch.dict(os.environ, …)`
sets environment variables for the block and restores them after; `log=lines.append` passes a bound method, like
`log: lines.method(:push)`.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
SCRIPTS = os.path.join(SKILL, "scripts")
MINI = os.path.join(HERE, "fixtures", "mini")
MODEL = os.path.join(SKILL, "assets", "models", "prepare_layer.model3")
sys.path[:0] = [SCRIPTS, HERE]
import datasources  # noqa: E402
import make_fixture  # noqa: E402
import qgis_run  # noqa: E402
import run_steps  # noqa: E402

needs_osgeo = unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
needs_qgis_process = unittest.skipUnless(make_fixture.OSGEO and qgis_run.qgis_process_command(), "qgis_process not installed")
EXTENT = "400000,402000,5800000,5802000 [EPSG:25833]"       # xmin,xmax,ymin,ymax: the south-west 2 × 2 km of the mini area


def sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def write_ways(path: str) -> None:
    """ways.gpkg: `ways` (kind: track inside, track across the east edge of EXTENT, track outside, road inside) and `other`."""
    from osgeo import ogr, osr
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(make_fixture.EPSG)
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    source = ogr.GetDriverByName("GPKG").CreateDataSource(path)
    ways = source.CreateLayer("ways", srs, ogr.wkbLineString)
    ways.CreateField(ogr.FieldDefn("kind", ogr.OFTString))
    for kind, points in (("track", ((100, 100), (900, 900))), ("track", ((1500, 1000), (2500, 1000))),
                         ("track", ((3000, 3000), (3500, 3500))), ("road", ((200, 1500), (1800, 1500)))):
        feature = ogr.Feature(ways.GetLayerDefn())
        feature.SetField("kind", kind)
        feature.SetGeometry(ogr.CreateGeometryFromWkt(make_fixture.line(*points)))
        ways.CreateFeature(feature)
    other = source.CreateLayer("other", srs, ogr.wkbPoint)
    feature = ogr.Feature(other.GetLayerDefn())
    feature.SetGeometry(ogr.CreateGeometryFromWkt(make_fixture.point(10, 10)))
    other.CreateFeature(feature)
    source = None                                                    # closes and flushes the file


class RunStepsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = os.path.realpath(tmp.name)
        self.path = os.path.join(self.root, "data-sources.yaml")
        self.lines = []
        self.ds = datasources.load(os.path.join(MINI, "data-sources.yaml"))

    def layer(self, layer_id: str) -> dict:
        return next(entry for entry in self.ds["layers"] if entry["id"] == layer_id)

    def run_steps(self, step: str, layer: str | None = None) -> int:
        import yaml
        with open(self.path, "w", encoding="utf-8") as f:
            yaml.safe_dump(self.ds, f, allow_unicode=True)
        return run_steps.run(self.path, step, layer, log=self.lines.append)

    def add_ways(self, filter_expression: str) -> str:
        """The `ways` layer in ways.gpkg with a model prepare; returns the path of ways.gpkg."""
        path = os.path.join(self.root, "data", "ways.gpkg")
        os.makedirs(os.path.dirname(path))
        write_ways(path)
        os.makedirs(os.path.join(self.root, "models"))
        shutil.copy(MODEL, os.path.join(self.root, "models"))
        self.ds["layers"].append({
            "id": "ways", "file": "data/ways.gpkg", "layer": "ways", "fetch": "true",
            "prepare": {"model": "models/prepare_layer.model3",
                        "parameters": {"CRS": "EPSG:25833", "EXTENT": EXTENT, "FILTER": filter_expression}},
            "floor": {"fetch": 4, "prepare": 1}})
        return path

    @needs_osgeo
    def test_shell_prepare_runs_in_yaml_folder(self):
        make_fixture.make(self.root)
        script = "import os; open('where.txt', 'w', encoding='utf-8').write(os.getcwd())"
        self.layer("water")["prepare"] = f'"{sys.executable}" -c "{script}"'
        self.assertNotEqual(os.getcwd(), self.root)
        self.assertEqual(self.run_steps("prepare", "water"), 0, self.lines)
        with open(os.path.join(self.root, "where.txt"), encoding="utf-8") as f:
            self.assertEqual(os.path.realpath(f.read()), self.root)
        self.assertEqual(self.lines, ["prepare water: shell", "floor ok: water 2 ≥ 2"])

    @needs_osgeo
    def test_a_failed_shell_step_stops_with_exit_1(self):
        make_fixture.make(self.root)
        self.layer("landcover")["fetch"] = "exit 7"
        self.layer("water")["fetch"] = "echo never > ran.txt"
        self.assertEqual(self.run_steps("fetch"), 1)
        self.assertEqual(self.lines, ["fetch landcover: shell", "error: layer landcover: fetch failed: exit 7"])
        self.assertFalse(os.path.exists(os.path.join(self.root, "ran.txt")))

    @needs_qgis_process
    def test_model_prepare_clips_and_filters(self):
        from osgeo import ogr
        path = self.add_ways("\"kind\" = 'track'")
        self.assertEqual(self.run_steps("prepare", "ways"), 0, self.lines)
        self.assertEqual(self.lines, ["prepare ways: model models/prepare_layer.model3", "floor ok: ways 2 ≥ 1"])
        source = ogr.Open(path)
        ways = source.GetLayerByName("ways")
        self.assertEqual(sorted(feature.GetField("kind") for feature in ways), ["track", "track"])
        ways.ResetReading()
        lengths = sorted(round(feature.GetGeometryRef().Length(), 3) for feature in ways)
        self.assertEqual(lengths, [500.0, round(800 * 2 ** 0.5, 3)])         # the track across the edge is cut at x = 402000
        xmin, xmax, ymin, ymax = ways.GetExtent()
        self.assertLessEqual(xmax, 402000)
        self.assertEqual(ways.GetSpatialRef().GetAuthorityCode(None), "25833")
        self.assertEqual(source.GetLayerByName("other").GetFeatureCount(), 1)  # the other layer of the file is untouched
        source = None
        self.assertEqual(sorted(os.listdir(os.path.dirname(path))), ["ways.gpkg"])   # the temp folder is gone

    @needs_qgis_process
    def test_model_parameters_go_on_stdin_not_into_the_argv(self):
        # cmd.exe (qgis_process is a .bat on Windows) would read | < > " % in an argument as its own: nothing follows "-"
        path = self.add_ways("\"kind\" = 'track' and \"kind\" > 'a|b' and \"kind\" <> '%PATH%'")
        calls = []
        real_call = run_steps.call

        def spy(argv, **options):
            calls.append((argv, options.get("input")))
            return real_call(argv, **options)

        with mock.patch.object(run_steps, "call", spy):
            self.assertEqual(self.run_steps("prepare", "ways"), 0, self.lines)
        argv, stdin = next((argv, stdin) for argv, stdin in calls if "run" in argv)
        self.assertEqual(argv[-3:], ["run", os.path.join(self.root, "models/prepare_layer.model3"), "-"])
        inputs = json.loads(stdin)["inputs"]
        self.assertEqual(inputs["INPUT"], f"{path}|layername=ways")
        self.assertEqual(inputs["FILTER"], "\"kind\" = 'track' and \"kind\" > 'a|b' and \"kind\" <> '%PATH%'")
        self.assertEqual(sorted(inputs), ["CRS", "EXTENT", "FILTER", "INPUT", "prepared_layer"])
        self.assertEqual(self.lines[-1], "floor ok: ways 2 ≥ 1")

    def test_step_problems_are_error_lines_not_tracebacks(self):
        os.makedirs(os.path.join(self.root, "models"))
        shutil.copy(MODEL, os.path.join(self.root, "models"))
        model = {"model": "models/prepare_layer.model3", "parameters": {"CRS": "EPSG:25833"}}
        cases = (
            ("no data folder yet", {**model}, "data/not-fetched/ways.gpkg", None,
             "error: layer ways: prepare failed: the folder of data/not-fetched/ways.gpkg does not exist; run fetch first"),
            ("parameters no mapping", {**model, "parameters": ["CRS"]}, "ways.gpkg", None,
             "error: layer ways: prepare failed: parameters must be a mapping (NAME: value)"),
            ("no bash", "echo hi", "ways.gpkg", {"PATH": os.path.join(self.root, "empty")},
             "error: layer ways: prepare failed: cannot start bash: No such file or directory"),
        )
        for name, prepare, file, environment, line in cases:
            with self.subTest(name):
                self.lines.clear()
                self.ds["layers"] = [{"id": "ways", "file": file, "layer": "ways", "prepare": prepare}]
                with mock.patch.object(qgis_run, "qgis_process_command", lambda: ["qgis_process"]), \
                        mock.patch.dict(os.environ, environment or {}):
                    self.assertEqual(self.run_steps("prepare"), 1)
                self.assertEqual(self.lines, [f"prepare ways: {'shell' if isinstance(prepare, str) else 'model models/prepare_layer.model3'}", line])

    def run_model_without_qgis(self, output: str = "prepared_layer") -> list:
        """run_steps prepare of `ways` with qgis_process faked: the model's output is `output`, and every call is recorded and
        succeeds without running anything. → the argv of the calls."""
        ran = []

        def recorded(argv, **options):
            ran.append(argv)
            return subprocess.CompletedProcess(argv, 0, b"", b"")

        with mock.patch.object(qgis_run, "qgis_process_command", lambda: ["qgis_process"]), \
                mock.patch.object(run_steps, "model_output", lambda command, model, env: output), \
                mock.patch.object(run_steps, "call", recorded):
            self.assertEqual(self.run_steps("prepare", "ways"), 1)
        return ran

    @needs_osgeo
    def test_a_parameter_named_like_the_models_output_is_refused(self):     # the output name comes from the model (R17)
        path = self.add_ways("true")
        before = sha256(path)
        self.layer("ways")["prepare"]["parameters"]["prepared_layer"] = "elsewhere.gpkg"
        ran = self.run_model_without_qgis()
        self.assertEqual(self.lines[-1], "error: layer ways: prepare failed: parameter prepared_layer is the output of the model, "
                                         "which run_steps.py sets: leave it out")
        self.assertFalse([argv for argv in ran if "run" in argv], "the model does not run")
        self.assertEqual(sha256(path), before)

    @needs_osgeo
    def test_a_parameter_yaml_reads_as_a_date_is_an_error_line(self):
        import datetime
        path = self.add_ways("true")
        before = sha256(path)
        self.layer("ways")["prepare"]["parameters"]["SINCE"] = datetime.date(2026, 12, 17)    # SINCE: 2026-12-17 in the YAML
        ran = self.run_model_without_qgis()
        self.assertEqual(self.lines[-1], "error: layer ways: prepare failed: parameter SINCE: YAML reads 2026-12-17 as a date, "
                                         "which qgis_process cannot take: put it in quotes")
        self.assertFalse([argv for argv in ran if "run" in argv], "the model does not run")
        self.assertEqual(sha256(path), before)

    def test_shell_text_runs_in_bash_with_pipefail(self):
        self.ds["layers"] = [{"id": "ways", "file": "ways.gpkg", "layer": "ways", "prepare": "false | true"}]
        self.assertEqual(self.run_steps("prepare"), 1)
        self.assertEqual(self.lines[-1], "error: layer ways: prepare failed: exit 1")

    def test_windows_runs_the_whole_text_from_a_temporary_cmd_file(self):
        text = "ogr2ogr -f GPKG a.gpkg b.gpkg\nogr2ogr -update a.gpkg c.gpkg\n"
        seen = []

        def runner(argv, **options):
            with open(argv[2], encoding="utf-8", newline="") as f:
                seen.append((argv, options, f.read()))
            return subprocess.CompletedProcess(argv, 0)

        self.assertEqual(run_steps.run_shell(text, self.root, platform="win32", runner=runner), 0)
        (argv, options, content), = seen
        self.assertEqual(argv[:2], ["cmd", "/c"])
        self.assertEqual(os.path.dirname(argv[2]), self.root)
        self.assertTrue(argv[2].endswith(".cmd"))
        self.assertEqual(content, text.replace("\n", "\r\n"))
        self.assertEqual(options, {"cwd": self.root})
        self.assertEqual(os.listdir(self.root), [])                         # the .cmd is gone

    @needs_qgis_process
    def test_failed_model_leaves_file_unchanged(self):
        path = self.add_ways("\"kind\" = = 'track'")
        before = sha256(path)
        self.assertEqual(self.run_steps("prepare", "ways"), 1)
        self.assertEqual(sha256(path), before)
        self.assertEqual(sorted(os.listdir(os.path.dirname(path))), ["ways.gpkg"])
        self.assertEqual(self.lines[0], "prepare ways: model models/prepare_layer.model3")
        self.assertEqual(len(self.lines), 2, self.lines)
        self.assertRegex(self.lines[1], r"^error: layer ways: prepare failed: .*\S")
        self.assertIn("expression", self.lines[1].lower())                 # the first error line of qgis_process

    @needs_osgeo
    def test_floors_checked_after_step(self):
        make_fixture.make(self.root)
        self.layer("water")["prepare"] = "true"
        self.layer("water")["floor"] = {"fetch": 2, "prepare": 99}
        self.assertEqual(self.run_steps("prepare", "water"), run_steps.check_floors.EXIT_BROKEN_FLOOR)
        self.assertEqual(self.lines, ["prepare water: shell", "floor water after prepare: 2 < 99"])
        self.lines.clear()
        self.layer("water")["fetch"] = "true"
        self.assertEqual(self.run_steps("fetch", "water"), 0)                 # the fetch floor holds: only that one is checked
        self.assertEqual(self.lines, ["fetch water: shell", "floor ok: water 2 ≥ 2"])

    @needs_osgeo
    def test_a_layer_without_floor_is_named(self):
        make_fixture.make(self.root)
        self.layer("water")["prepare"] = "true"
        del self.layer("water")["floor"]
        self.assertEqual(self.run_steps("prepare", "water"), 0)
        self.assertEqual(self.lines, ["prepare water: shell", "floor not checked: water has no floor"])

    def test_an_unreadable_yaml_is_exit_2(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("layers: [\n")
        self.assertEqual(run_steps.run(self.path, "prepare", log=self.lines.append), 2)
        self.assertEqual(len(self.lines), 1)
        self.assertTrue(self.lines[0].startswith(f"error: {self.path}: not valid YAML: "), self.lines)
        self.assertEqual(run_steps.run(os.path.join(self.root, "none.yaml"), "fetch", log=self.lines.append), 2)
        self.assertTrue(self.lines[1].startswith("error: cannot read "), self.lines)

    def test_an_unknown_layer_is_exit_2(self):
        self.assertEqual(self.run_steps("prepare", "rivers"), 2)
        self.assertEqual(self.lines, ["error: no layer 'rivers' in the data-sources.yaml"])

    def test_a_model_step_without_qgis_process_is_exit_3_before_anything_runs(self):
        self.layer("landcover")["prepare"] = "echo ran > ran.txt"
        self.layer("roads")["prepare"] = {"model": "models/prepare_layer.model3", "parameters": {}}
        with mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}):
            self.assertEqual(self.run_steps("prepare"), 3)
        self.assertEqual(self.lines, ["error: layer roads: a model step needs qgis_process (QGIS 4), which was not found"])
        self.assertFalse(os.path.exists(os.path.join(self.root, "ran.txt")))

    @needs_qgis_process
    def test_the_model_output_is_named_by_qgis_process(self):
        command, env = qgis_run.qgis_process_command(), qgis_run.disposable_env(os.path.join(self.root, "profile"))
        self.assertEqual(run_steps.model_output(command, MODEL, env), "prepared_layer")   # QGIS names it after its description
        broken = os.path.join(self.root, "broken.model3")
        with open(broken, "w", encoding="utf-8") as f:
            f.write("<!DOCTYPE model>\n")
        with self.assertRaisesRegex(run_steps.StepFailed, "^qgis_process cannot read the model: "):
            run_steps.model_output(command, broken, env)


if __name__ == "__main__":
    unittest.main()
