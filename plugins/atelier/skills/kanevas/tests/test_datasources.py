"""datasources.py (the data-sources.yaml 1.0 contract) and make_fixture.py (the synthetic mini project).

Run: python3 -m unittest tests.test_datasources -v   (from the skill folder)

The mini project is tests/fixtures/mini/: tokens.json (format 1.0) and data-sources.yaml. make_fixture.make writes the
geodata it points at (needs osgeo, which QGIS's Python brings; those tests skip without it). Every test that
breaks the contract changes its own fresh load of the mini data-sources.yaml in memory.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `self.assertIn(a, b)` is
`assert_includes b, a`; `{x for …}` is a Set built with a block.
"""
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
import datasources  # noqa: E402
import make_fixture  # noqa: E402
import tokens_io  # noqa: E402

needs_osgeo = unittest.skipUnless(make_fixture.OSGEO, "osgeo not installed")


def mini() -> dict:
    return datasources.load(os.path.join(MINI, "data-sources.yaml"))


def layer(ds: dict, layer_id: str) -> dict:
    return next(entry for entry in ds["layers"] if entry["id"] == layer_id)


def tokens() -> "tokens_io.Tokens":
    return tokens_io.load(os.path.join(MINI, "tokens.json"))


class ValidateTest(unittest.TestCase):
    def test_mini_fixture_validates(self):
        errors, warnings = datasources.validate(mini(), tokens())
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_unknown_content_class_is_error(self):
        ds = mini()
        layer(ds, "landcover")["classes"]["map"]["heath"] = "moorland"
        layer(ds, "sights")["content"] = "shrine"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer landcover: classes.map 'heath' names unknown content class 'moorland'", errors)
        self.assertIn("layer sights: content names unknown content class 'shrine'", errors)

    def test_classes_without_else_is_error(self):
        ds = mini()
        del layer(ds, "roads")["classes"]["else"]
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer roads: classes needs an else (the visible class for unknown values)", errors)

    def test_else_with_unknown_class_is_error(self):
        ds = mini()
        layer(ds, "roads")["classes"]["else"] = "path"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer roads: classes.else names unknown content class 'path'", errors)

    def test_missing_licence_is_error(self):
        ds = mini()
        del layer(ds, "water")["licence"]
        layer(ds, "places")["attribution"] = "  "
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer water: licence is required", errors)
        self.assertIn("layer places: attribution is required", errors)

    def test_fields_without_the_class_field_is_error(self):
        ds = mini()
        del layer(ds, "landcover")["fields"]["kind"]
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer landcover: fields lacks 'kind', the field classes works on", errors)

    def test_content_and_classes_together_is_error(self):
        ds = mini()
        layer(ds, "roads")["content"] = "road"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer roads: give either content or classes, not both", errors)

    def test_format_version_other_than_1_0_is_error(self):
        for given in ("0.9", 1.0, None):
            ds = mini()
            if given is None:
                del ds["formatVersion"]
            else:
                ds["formatVersion"] = given
            errors, _ = datasources.validate(ds, tokens())
            self.assertTrue(any(line.startswith("formatVersion") for line in errors), f"{given!r}: {errors}")

    def test_project_extent_must_be_four_numbers(self):
        ds = mini()
        ds["project"]["extent"] = "Kieselbach"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("project.extent must be [xmin, ymin, xmax, ymax] in the project CRS", errors)

    def test_warns_about_a_content_class_no_layer_draws_and_a_missing_floor(self):
        ds = mini()
        ds["layers"] = [entry for entry in ds["layers"] if entry["id"] != "sights"]
        del layer(ds, "water")["floor"]
        _, warnings = datasources.validate(ds, tokens())
        self.assertIn("content class 'chapel' is drawn by no layer", warnings)
        self.assertIn("layer water: floor missing (an empty result would pass unnoticed)", warnings)


class ContractValueTest(unittest.TestCase):
    """The values of the field contract the QML rules and the data steps depend on."""

    def test_field_types_are_string_integer_real(self):
        ds = mini()
        layer(ds, "water")["fields"]["name"] = "Text"
        layer(ds, "places")["fields"]["rank"] = 3
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer water: fields.name has type 'Text'; use String, Integer or Real", errors)
        self.assertIn("layer places: fields.rank has type 3; use String, Integer or Real", errors)

    def test_geometry_is_polygon_line_or_point(self):
        ds = mini()
        layer(ds, "roads")["geometry"] = "linestring"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer roads: geometry 'linestring' is unknown; use polygon, line or point", errors)

    def test_resampling_is_one_of_the_known_methods(self):
        ds = mini()
        layer(ds, "roads")["resampling"] = "smooth"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer roads: resampling 'smooth' is unknown; use nearest, mode, bilinear, cubic or none", errors)

    def test_labels_field_must_be_one_of_the_fields(self):
        ds = mini()
        layer(ds, "places")["labels"]["field"] = "title"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer places: fields lacks 'title', the field labels shows", errors)

    def test_labels_typography_must_exist_in_the_tokens(self):
        ds = mini()
        layer(ds, "places")["labels"]["typography"] = "typography.village"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer places: labels.typography 'typography.village' is no typography token", errors)

    def test_labels_without_typography_is_error(self):
        ds = mini()
        del layer(ds, "places")["labels"]["typography"]
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer places: labels.typography is required", errors)

    def test_a_label_class_as_content_needs_labels_on_the_layer(self):
        ds = mini()
        del layer(ds, "places")["labels"]
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer places: content 'place' is a label class and the layer has no labels: nothing would be drawn", errors)
        self.assertEqual(datasources.validate(mini(), tokens())[0], [])                 # with its labels the same class is fine

    def test_a_content_class_must_name_a_symbol_of_the_tokens(self):
        for broken in ("{symbol.heathh}", "symbol.heath", None):
            with self.subTest(symbol=broken):
                T = tokens()
                entry = tokens_io.ext(T.data)["content"]["heath"]
                if broken is None:
                    del entry["symbol"]
                else:
                    entry["symbol"] = broken
                errors, _ = datasources.validate(mini(), T)
                self.assertIn(f"content class 'heath': symbol {broken!r} names no symbol group of tokens.json", errors)

    def test_a_label_class_as_else_needs_labels_on_the_layer(self):
        ds = mini()
        layer(ds, "roads")["classes"]["else"] = "place"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer roads: classes.else 'place' is a label class and the layer has no labels: "
                      "values without a class would vanish from the map", errors)
        layer(ds, "roads")["labels"] = {"field": "class", "typography": "typography.place"}
        self.assertEqual(datasources.validate(ds, tokens())[0], [])                      # the labels show the unmapped values

    def test_a_label_class_in_the_map_needs_labels_on_the_layer(self):
        ds = mini()
        layer(ds, "roads")["classes"]["map"]["track"] = "place"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer roads: classes.map 'track' is a label class and the layer has no labels: "
                      "its features would vanish from the map", errors)
        layer(ds, "roads")["labels"] = {"field": "class", "typography": "typography.place"}
        self.assertEqual(datasources.validate(ds, tokens())[0], [])

    def test_floor_is_a_mapping_of_whole_numbers_for_fetch_and_prepare(self):
        for broken in ({}, None, [], "5", 5):
            with self.subTest(floor=broken):
                ds = mini()
                layer(ds, "water")["floor"] = broken
                errors, _ = datasources.validate(ds, tokens())
                if broken in ({}, ):
                    self.assertIn("layer water: floor.fetch must be a whole number, 0 or more", errors)
                    self.assertIn("layer water: floor.prepare must be a whole number, 0 or more", errors)
                else:
                    self.assertIn("layer water: floor must be a mapping with fetch and prepare", errors)
        for step, broken in (("fetch", 1.5), ("prepare", -1), ("fetch", "3"), ("prepare", True), ("fetch", None), ("prepare", float("nan"))):
            with self.subTest(step=step, value=broken):
                ds = mini()
                layer(ds, "water")["floor"][step] = broken
                errors, _ = datasources.validate(ds, tokens())
                self.assertIn(f"layer water: floor.{step} must be a whole number, 0 or more", errors)
        ds = mini()
        del layer(ds, "water")["floor"]["prepare"]
        self.assertIn("layer water: floor.prepare must be a whole number, 0 or more", datasources.validate(ds, tokens())[0])
        ds = mini()
        layer(ds, "water")["floor"] = {"fetch": 0, "prepare": 0}
        self.assertEqual(datasources.validate(ds, tokens())[0], [])                         # zero is a floor that anything passes

    def test_fetch_and_prepare_are_required_for_every_layer(self):
        ds = mini()
        del layer(ds, "water")["fetch"]
        layer(ds, "places")["prepare"] = "  "
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer water: fetch is required", errors)
        self.assertIn("layer places: prepare is required", errors)

    def test_the_mini_fetch_and_prepare_are_marked_as_placeholders_that_are_never_run(self):
        # `file:` is resolved against the folder of the YAML; a command that depends on the working directory would only
        # work from the right folder. The mini project's data is written by tests/make_fixture.py instead. The one step that
        # is not a placeholder is the model of the roads (the end-to-end test runs it).
        for entry in mini()["layers"]:
            for step in ("fetch", "prepare"):
                if (entry["id"], step) == ("roads", "prepare"):
                    self.assertEqual(entry[step]["model"], "models/prepare_layer.model3")
                else:
                    self.assertTrue(entry[step].startswith("echo placeholder, never run"), f"{entry['id']}.{step}")

    def test_a_map_key_that_yaml_turned_into_a_bool_or_number_is_warned_about(self):
        import yaml
        ds = yaml.safe_load("""
formatVersion: "1.0"
project: {name: M, crs: "EPSG:25833", extent: [0, 0, 1, 1], scale: "1:25000"}
layers:
  - id: landcover
    file: f.gpkg
    layer: landcover
    geometry: polygon
    fields: {kind: String}
    crs: "EPSG:25833"
    licence: CC0-1.0
    attribution: x
    resampling: none
    fetch: "true"
    prepare: "true"
    floor: {fetch: 1, prepare: 1}
    classes:
      field: kind
      map: {no: wood, yes: heath, 007: wood}
      else: heath
""")
        errors, warnings = datasources.validate(ds, tokens())
        self.assertEqual(errors, [])
        keys = [line for line in warnings if "classes.map key" in line]
        self.assertEqual(len(keys), 3, warnings)
        self.assertIn("layer landcover: classes.map key False is not text; YAML turns no, yes and 007 into other types: write \"False\" in quotes", keys)
        self.assertIn("layer landcover: classes.map key 7 is not text; YAML turns no, yes and 007 into other types: write \"7\" in quotes", keys)

    def test_a_number_key_on_a_number_field_is_fine(self):
        ds = mini()
        entry = layer(ds, "roads")
        entry["fields"] = {"code": "Integer"}
        entry["classes"] = {"field": "code", "map": {1: "road", 2: "track"}, "else": "track"}
        _, warnings = datasources.validate(ds, tokens())
        self.assertEqual([line for line in warnings if "classes.map key" in line], [])

    def test_the_scale_is_one_to_n_as_text(self):
        for given in (25000, 85, "25000", "1:0", "1:"):
            ds = mini()
            ds["project"]["scale"] = given
            errors, _ = datasources.validate(ds, tokens())
            self.assertIn("project.scale must be text like 1:25000", errors, repr(given))


    def test_a_layer_id_is_a_file_name_and_unique(self):
        ds = mini()
        layer(ds, "roads")["id"] = "../roads"
        layer(ds, "places")["id"] = "water"
        errors, _ = datasources.validate(ds, tokens())
        self.assertIn("layer ../roads: id may hold only letters, digits, - and _ (the styles are written to a file of that name)", errors)
        self.assertIn("layer water: id 'water' is used by two layers", errors)


class PrepareModelTest(unittest.TestCase):
    """`prepare` as a processing model ({model, parameters}, E6) and the optional `use` of a layer (E11)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        os.makedirs(os.path.join(self.root, "models"))
        with open(os.path.join(self.root, "models", "prepare_layer.model3"), "w", encoding="utf-8") as f:
            f.write("<!DOCTYPE model>\n")

    def with_model(self, parameters: dict, model: str = "models/prepare_layer.model3") -> dict:
        ds = mini()
        layer(ds, "roads")["prepare"] = {"model": model, "parameters": parameters}
        return ds

    def test_validate_accepts_model_prepare(self):
        ds = self.with_model({"CRS": "EPSG:25833", "EXTENT": "400000,406000,5800000,5804000 [EPSG:25833]",
                              "FILTER": "\"class\" = 'track'", "SIMPLIFY": 2.5})
        self.assertEqual(datasources.validate(ds, tokens(), root=self.root), ([], []))
        layer(ds, "water")["prepare"] = {"model": "models/prepare_layer.model3"}          # parameters may be left out
        self.assertEqual(datasources.validate(ds, tokens(), root=self.root)[0], [])

    def test_validate_rejects_missing_model_file(self):
        errors, _ = datasources.validate(self.with_model({}, model="models/missing.model3"), tokens(), root=self.root)
        self.assertIn("layer roads: prepare model 'models/missing.model3' does not exist "
                      "(the path is relative to the folder of data-sources.yaml)", errors)
        errors, _ = datasources.validate(self.with_model({}, model=""), tokens(), root=self.root)
        self.assertIn("layer roads: prepare needs a model (the path of a .model3)", errors)

    def test_validate_rejects_input_parameter_and_not_output(self):
        ds = self.with_model({"INPUT": "roads.gpkg", "OUTPUT": "out.gpkg", "filter": "true", "EXTENT": [0, 0, 1, 1]})
        errors, _ = datasources.validate(ds, tokens(), root=self.root)
        self.assertIn("layer roads: prepare parameter INPUT is set by run_steps.py; leave it out", errors)
        self.assertFalse([error for error in errors if "parameter OUTPUT" in error],
                         "OUTPUT is a name like any other: the output of a model is named after its description (R17)")
        self.assertIn("layer roads: prepare parameter 'filter' must be an upper-case name like FILTER", errors)
        self.assertIn("layer roads: prepare parameter EXTENT must be text, a number or true/false", errors)

    def test_a_model_prepare_that_is_no_mapping_of_model_and_parameters_is_an_error(self):
        ds = mini()
        layer(ds, "roads")["prepare"] = ["ogr2ogr"]
        layer(ds, "water")["prepare"] = {"model": "models/prepare_layer.model3", "parameters": ["CRS"]}
        layer(ds, "places")["fetch"] = {"model": "models/prepare_layer.model3"}             # fetch stays shell (E6)
        errors, _ = datasources.validate(ds, tokens(), root=self.root)
        self.assertIn("layer roads: prepare must be shell text or a mapping with model and parameters", errors)
        self.assertIn("layer water: prepare parameters must be a mapping (NAME: value)", errors)
        self.assertIn("layer places: fetch must be shell text", errors)

    def test_validate_rejects_unknown_use(self):
        ds = mini()
        layer(ds, "roads")["use"] = "public"
        for given in ("any", "private", "non-commercial"):
            layer(ds, "water")["use"] = given
            self.assertEqual(datasources.validate(ds, tokens())[0],
                             ["layer roads: use 'public' is unknown; use any, private or non-commercial"], given)
        self.assertEqual(datasources.layer_use(layer(ds, "places")), "any")                 # the default
        self.assertEqual(datasources.layer_use(layer(ds, "water")), "non-commercial")


class ClassRulesTest(unittest.TestCase):
    def test_class_rules_put_else_last(self):
        rules = datasources.class_rules(layer(mini(), "landcover"))
        self.assertEqual(rules, [("wood", "\"kind\" = 'wood'"), ("heath", "\"kind\" = 'heath'"), ("heath", "ELSE")])

    def test_else_stays_last_whatever_the_order_in_the_file(self):
        entry = {"fields": {"kind": "String"},
                 "classes": {"else": "track", "field": "kind", "map": {"a": "road", "b": "wood"}}}
        self.assertEqual(datasources.class_rules(entry)[-1], ("track", "ELSE"))

    def test_quotes_are_escaped_and_numbers_stay_bare(self):
        text = {"fields": {"na\"me": "String"}, "classes": {"field": "na\"me", "map": {"it's": "road"}, "else": "track"}}
        self.assertEqual(datasources.class_rules(text)[0], ("road", "\"na\"\"me\" = 'it''s'"))
        number = {"fields": {"code": "Integer"}, "classes": {"field": "code", "map": {1: "road"}, "else": "track"}}
        self.assertEqual(datasources.class_rules(number)[0], ("road", "\"code\" = 1"))

    def test_a_single_class_layer_has_one_rule_for_everything(self):
        self.assertEqual(datasources.class_rules(layer(mini(), "water")), [("water", "TRUE")])


class FixtureDataTest(unittest.TestCase):
    @needs_osgeo
    def test_make_fixture_writes_seven_layers(self):
        from osgeo import ogr
        counts = {"water": 2, "landcover": 5, "roads": 4, "places": 2, "sights": 1, "streets": 7, "empty": 0}
        with tempfile.TemporaryDirectory() as tmp:
            path = make_fixture.make(tmp)
            self.assertEqual(os.path.basename(path), "mini.gpkg")
            source = ogr.Open(path)
            found = {source.GetLayerByIndex(i).GetName(): source.GetLayerByIndex(i) for i in range(source.GetLayerCount())}
            self.assertEqual(sorted(found), sorted(counts))
            self.assertEqual({name: lyr.GetFeatureCount() for name, lyr in found.items()}, counts)
            self.assertEqual(found["water"].GetSpatialRef().GetAuthorityCode(None), "25833")
            kinds = sorted(f["kind"] for f in found["landcover"])
            self.assertEqual(kinds, ["bog", "heath", "heath", "wood", "wood"])
            self.assertEqual(sorted(f["name"] for f in found["places"]), ["Brunnhagen", "Kieselbach"])
            source = None

    @needs_osgeo
    def test_only_bog_has_no_class_and_falls_to_else(self):
        # R4: a later test expects the log line "else: 1 feature(s) in landcover".
        from osgeo import ogr
        entry = layer(mini(), "landcover")
        with tempfile.TemporaryDirectory() as tmp:
            source = ogr.Open(make_fixture.make(tmp))
            kinds = {f["kind"] for f in source.GetLayerByName("landcover")}
            source = None
        self.assertEqual(kinds - set(entry["classes"]["map"]), {"bog"})

    @needs_osgeo
    def test_every_layer_of_the_data_sources_is_in_the_geopackage_with_its_fields(self):
        from osgeo import ogr
        ds = mini()
        with tempfile.TemporaryDirectory() as tmp:
            source = ogr.Open(make_fixture.make(tmp))
            for entry in ds["layers"]:
                lyr = source.GetLayerByName(entry["layer"])
                self.assertIsNotNone(lyr, entry["id"])
                names = [lyr.GetLayerDefn().GetFieldDefn(i).GetName() for i in range(lyr.GetLayerDefn().GetFieldCount())]
                self.assertEqual(sorted(names), sorted(entry["fields"]), entry["id"])
                self.assertEqual(lyr.GetFeatureCount(), entry["floor"]["prepare"], entry["id"])
            source = None


class CliTest(unittest.TestCase):
    def run_cli(self, *args, ds: dict | None = None):
        argv = [sys.executable, os.path.join(SCRIPTS, "datasources.py")]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "data-sources.yaml")          # a copy, with the model of the roads next to it (as scaffold puts it)
            os.makedirs(os.path.join(tmp, "models"))
            shutil.copy(os.path.join(os.path.dirname(HERE), "assets", "models", "prepare_layer.model3"), os.path.join(tmp, "models"))
            if ds is None:
                shutil.copy(os.path.join(MINI, "data-sources.yaml"), path)
            else:
                import yaml
                with open(path, "w", encoding="utf-8") as f:
                    yaml.safe_dump(ds, f, allow_unicode=True)
            return subprocess.run([*argv, path, "--tokens", os.path.join(MINI, "tokens.json"), *args],
                                  capture_output=True, encoding="utf-8")

    def test_check_passes_on_the_mini_project(self):
        result = self.run_cli("--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("6 layers, 0 errors, 0 warnings", result.stdout)

    def test_check_fails_with_exit_1_and_names_the_error(self):
        ds = mini()
        del layer(ds, "roads")["licence"]
        result = self.run_cli("--check", ds=ds)
        self.assertEqual(result.returncode, 1)
        self.assertIn("error: layer roads: licence is required", result.stdout)

    def test_check_fails_on_a_fetch_or_prepare_that_is_a_number_or_a_list(self):         # was: any value but nothing counted as set
        for step in ("fetch", "prepare"):
            for given in (5, ["ogr2ogr", "-f", "GPKG"]):
                with self.subTest(step=step, given=given):
                    ds = mini()
                    layer(ds, "roads")[step] = given
                    result = self.run_cli("--check", ds=ds)
                    self.assertEqual(result.returncode, 1, result.stdout)
                    self.assertIn(f"error: layer roads: {step} must be shell text", result.stdout)

    def test_nothing_to_do_without_check(self):
        self.assertNotEqual(self.run_cli().returncode, 0)


if __name__ == "__main__":
    unittest.main()
