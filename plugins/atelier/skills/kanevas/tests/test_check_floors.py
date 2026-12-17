"""check_floors.py: the minimum number of features per layer, after each data step.

Run: python3 -m unittest tests.test_check_floors -v   (from the skill folder)

The tests write the synthetic mini GeoPackage (tests/make_fixture.py; they skip without osgeo) next to a copy of the mini
data-sources.yaml in a temporary folder. The `empty` layer of the GeoPackage is not in the fixture file: the tests that
need it add it to the loaded dict.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `with tempfile.TemporaryDirectory()
as tmp:` is `Dir.mktmpdir { |tmp| … }`; `[*a, b]` splats an Array into a new one.
"""
import copy
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MINI = os.path.join(HERE, "fixtures", "mini")
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path[:0] = [SCRIPTS, HERE]
import check_floors  # noqa: E402
import datasources  # noqa: E402
import make_fixture  # noqa: E402

needs_osgeo = unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")
SCRIPT = os.path.join(SCRIPTS, "check_floors.py")


def mini() -> dict:
    return datasources.load(os.path.join(MINI, "data-sources.yaml"))


def layer(ds: dict, layer_id: str) -> dict:
    return next(entry for entry in ds["layers"] if entry["id"] == layer_id)


def with_empty(ds: dict, fetch: int = 1, prepare: int = 1) -> dict:
    """A copy of the mini data-sources with the `empty` layer of the GeoPackage added (R11: the fixture file lacks it)."""
    ds = copy.deepcopy(ds)
    ds["layers"].append({"id": "empty", "file": "mini.gpkg", "layer": "empty", "floor": {"fetch": fetch, "prepare": prepare}})
    return ds


def write_yaml(path: str, ds: dict) -> None:
    import yaml
    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(ds, f, allow_unicode=True)


@needs_osgeo
class CountTest(unittest.TestCase):
    def test_counts_only_non_empty_geometry(self):
        from osgeo import ogr
        with tempfile.TemporaryDirectory() as tmp:
            path = make_fixture.make(tmp)                       # a copy of the fixture in /tmp: make() itself keeps its counts
            source = ogr.Open(path, 1)
            water = source.GetLayerByName("water")
            for wkt in (None, "POLYGON EMPTY"):                 # no geometry at all, and an empty one
                feature = ogr.Feature(water.GetLayerDefn())
                feature.SetField("name", "Leerstelle")
                if wkt:
                    feature.SetGeometry(ogr.CreateGeometryFromWkt(wkt))
                water.CreateFeature(feature)
            self.assertEqual(water.GetFeatureCount(), 4)
            source = water = feature = None                     # close and flush
            self.assertEqual(check_floors.count_features(path, "water"), 2)
            self.assertEqual(check_floors.count_features(path, "landcover"), 5)
            self.assertEqual(check_floors.count_features(path, "empty"), 0)

    def test_where_counts_a_subset(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_fixture.make(tmp)
            self.assertEqual(check_floors.count_features(path, "landcover", "kind = 'wood'"), 2)
            self.assertEqual(check_floors.count_features(path, "landcover", "kind = 'none'"), 0)

    def test_a_missing_file_layer_or_filter_is_a_value_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_fixture.make(tmp)
            with self.assertRaisesRegex(ValueError, "cannot open"):
                check_floors.count_features(os.path.join(tmp, "nope.gpkg"), "water")
            with self.assertRaisesRegex(ValueError, "no layer 'nope'"):
                check_floors.count_features(path, "nope")
            with self.assertRaisesRegex(ValueError, "filter"):
                check_floors.count_features(path, "water", "no such column = 1")


@needs_osgeo
class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        make_fixture.make(self.tmp.name)
        self.root = self.tmp.name

    def test_the_mini_project_passes_both_steps(self):
        self.assertEqual(check_floors.check(mini(), self.root), [])

    def test_floor_breaks_on_empty_layer(self):
        ds = with_empty(mini())
        self.assertEqual(check_floors.check(ds, self.root), [
            "floor empty after fetch: 0 < 1", "floor empty after prepare: 0 < 1"])

    def test_floor_of_zero_passes_an_empty_layer(self):
        self.assertEqual(check_floors.check(with_empty(mini(), 0, 0), self.root), [])

    def test_filter_by_layer_and_step(self):
        ds = mini()
        layer(ds, "water")["floor"] = {"fetch": 3, "prepare": 2}      # water holds 2: only fetch breaks
        layer(ds, "roads")["floor"] = {"fetch": 4, "prepare": 9}      # roads holds 4: only prepare breaks
        self.assertEqual(check_floors.check(ds, self.root),
                         ["floor water after fetch: 2 < 3", "floor roads after prepare: 4 < 9"])
        self.assertEqual(check_floors.check(ds, self.root, after="fetch"), ["floor water after fetch: 2 < 3"])
        self.assertEqual(check_floors.check(ds, self.root, after="prepare"), ["floor roads after prepare: 4 < 9"])
        self.assertEqual(check_floors.check(ds, self.root, layer_id="roads"), ["floor roads after prepare: 4 < 9"])
        self.assertEqual(check_floors.check(ds, self.root, layer_id="water", after="prepare"), [])
        self.assertEqual(check_floors.check(ds, self.root, layer_id="places"), [])

    def test_the_file_is_resolved_against_the_root(self):
        ds = mini()
        for entry in ds["layers"]:
            entry["file"] = "elsewhere/" + entry["file"]
        os.makedirs(os.path.join(self.root, "elsewhere"))
        shutil.move(os.path.join(self.root, "mini.gpkg"), os.path.join(self.root, "elsewhere", "mini.gpkg"))
        self.assertEqual(check_floors.check(ds, self.root), [])

    def test_bad_input_is_a_value_error(self):
        with self.assertRaisesRegex(ValueError, "no layer 'nope'"):
            check_floors.check(mini(), self.root, layer_id="nope")
        with self.assertRaisesRegex(ValueError, "unknown step"):
            check_floors.check(mini(), self.root, after="build")
        ds = mini()
        layer(ds, "water")["file"] = "gone.gpkg"
        with self.assertRaisesRegex(ValueError, "layer water: cannot open"):
            check_floors.check(ds, self.root)
        ds = mini()
        layer(ds, "water")["floor"] = {"fetch": "many", "prepare": 2}
        with self.assertRaisesRegex(ValueError, "layer water: floor.fetch must be a whole number, 0 or more"):
            check_floors.check(ds, self.root)
        with self.assertRaisesRegex(ValueError, "layers: needs a list"):
            check_floors.check({"layers": "x"}, self.root)

    def test_a_layer_without_a_floor_is_not_checked(self):
        ds = mini()
        del layer(ds, "water")["floor"]
        layer(ds, "water")["file"] = "gone.gpkg"                       # nothing to compare, so nothing is opened
        self.assertEqual(check_floors.check(ds, self.root), [])


@needs_osgeo
class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        make_fixture.make(self.tmp.name)
        self.yaml = os.path.join(self.tmp.name, "data-sources.yaml")

    def run_cli(self, *args: str):
        return subprocess.run([sys.executable, SCRIPT, self.yaml, *args], capture_output=True, encoding="utf-8")

    def test_every_layer_gets_an_ok_line_and_exit_is_0(self):
        write_yaml(self.yaml, mini())
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            "floor ok: landcover 5 ≥ 5", "floor ok: water 2 ≥ 2", "floor ok: roads 4 ≥ 4",
            "floor ok: sights 1 ≥ 1", "floor ok: places 2 ≥ 2", "floor ok: streets 7 ≥ 7"])

    def test_floor_breaks_on_empty_layer(self):
        write_yaml(self.yaml, with_empty(mini()))
        result = self.run_cli()
        self.assertEqual(result.returncode, 4, result.stdout + result.stderr)
        self.assertIn("floor empty after fetch: 0 < 1\n", result.stdout)
        self.assertIn("floor empty after prepare: 0 < 1\n", result.stdout)
        self.assertNotIn("floor ok: empty", result.stdout)
        self.assertIn("floor ok: water 2 ≥ 2\n", result.stdout)

    def test_filter_by_layer_and_step(self):
        ds = mini()
        layer(ds, "water")["floor"] = {"fetch": 3, "prepare": 2}
        write_yaml(self.yaml, ds)
        only_roads = self.run_cli("--layer", "roads")
        self.assertEqual((only_roads.returncode, only_roads.stdout), (0, "floor ok: roads 4 ≥ 4\n"))
        prepare = self.run_cli("--layer", "water", "--after", "prepare")
        self.assertEqual((prepare.returncode, prepare.stdout), (0, "floor ok: water 2 ≥ 2\n"))
        fetch = self.run_cli("--layer", "water", "--after", "fetch")
        self.assertEqual((fetch.returncode, fetch.stdout), (4, "floor water after fetch: 2 < 3\n"))
        self.assertEqual(self.run_cli("--after", "build").returncode, 2)        # argparse: not a step

    def test_a_layer_without_a_floor_is_said_not_checked(self):
        ds = mini()
        del layer(ds, "water")["floor"]
        write_yaml(self.yaml, ds)
        result = self.run_cli("--layer", "water")
        self.assertEqual((result.returncode, result.stdout), (0, "floor not checked: water has no floor\n"))

    def test_bad_input_is_exit_1_with_an_error_line_and_no_traceback(self):
        write_yaml(self.yaml, mini())
        missing = self.run_cli("--layer", "nope")
        ds = mini()
        layer(ds, "water")["file"] = "gone.gpkg"
        write_yaml(self.yaml, ds)
        no_gpkg = self.run_cli()
        with open(self.yaml, "w", encoding="utf-8") as f:
            f.write("layers: [unclosed\n")
        broken = self.run_cli()
        with open(self.yaml, "w", encoding="utf-8") as f:
            f.write("- just\n- a list\n")
        not_a_mapping = self.run_cli()
        absent = subprocess.run([sys.executable, SCRIPT, os.path.join(self.tmp.name, "absent.yaml")], capture_output=True, encoding="utf-8")
        for name, result, text in (("layer", missing, "error: no layer 'nope'"), ("gpkg", no_gpkg, "error: layer water: cannot open"),
                                   ("yaml", broken, f"error: {self.yaml}: not valid YAML"), ("map", not_a_mapping, "not a data-sources.yaml"),
                                   ("file", absent, "error: cannot read")):
            with self.subTest(name):
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(text, result.stdout)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
